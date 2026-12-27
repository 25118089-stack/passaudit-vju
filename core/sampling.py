"""Sinh mật khẩu ngẫu nhiên đều (T3), rejection sampling và cụm từ tiếng Việt (F4).

Các thành phần chính:
- :func:`sample_uniform`: lấy mẫu **đều** trên toàn bộ tập mật khẩu hợp lệ có
  độ dài trong ``lo..hi`` bằng bảng DP ``ways[k][q]`` của :class:`PolicyDFA`.
  Thuật toán lặp hoàn toàn (không đệ quy), độ phức tạp
  ``O(hi * (|Q| * |Σ| + |Q| * G))``; mỗi bước chọn ký tự với xác suất tỷ lệ
  thuận với số cách hoàn thành phần còn lại.
- :func:`rejection_sample` và :func:`expected_rejection_tries`: bộ sinh đối
  chứng bằng cách lấy ngẫu nhiên đều các xâu trên ``Σ`` rồi loại cho đến khi
  thỏa chính sách. Số lần thử lý thuyết là ``|Σ|^ℓ / N(ℓ)`` cho một độ dài và
  ``L / Σ_ℓ (N(ℓ) / |Σ|^ℓ)`` khi chọn độ dài đều trong ``lo..hi`` (``L = hi-lo+1``).
- :func:`generate_passphrase`: sinh cụm mật khẩu từ ``data/vi_wordlist.txt``
  bằng ``secrets.randbelow`` (không thiên lệch modulo), trả kèm entropy.

Quy ước vàng (R1): mọi logic lấy mẫu/đếm nằm trong ``core/``; ``scipy`` chỉ
được dùng trong test như một kiểm định thống kê độc lập.
"""
from __future__ import annotations

import math
import re
import secrets
from functools import lru_cache
from pathlib import Path

from core.dfa import PolicyDFA

__all__ = [
    "DEFAULT_WORDLIST_PATH",
    "PassphraseResult",
    "expected_rejection_tries",
    "generate_passphrase",
    "load_wordlist",
    "rejection_sample",
    "sample_uniform",
]

MAX_LENGTH = 128
DEFAULT_WORDLIST_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "vi_wordlist.txt"
)
_WORD_RE = re.compile(r"[a-z]+")


# ---------------------------------------------------------------------------
# Tiện ích nội bộ
# ---------------------------------------------------------------------------

def _randbelow(rng, n):
    """Số nguyên ngẫu nhiên đều trong ``[0, n)`` không thiên lệch modulo.

    ``rng is None`` dùng :mod:`secrets` (môi trường sản xuất). Với test tái
    lập, truyền ``random.Random(seed)`` (có ``randrange``) hoặc đối tượng có
    ``randbelow``.
    """
    if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
        raise ValueError("n phải là số nguyên dương")
    if rng is None:
        return secrets.randbelow(n)
    if hasattr(rng, "randbelow"):
        return rng.randbelow(n)
    if hasattr(rng, "randrange"):
        return rng.randrange(n)
    raise TypeError("rng phải có randbelow(n) hoặc randrange(n)")


def _as_dfa(policy):
    """Chấp nhận ``PolicyDFA`` hoặc ``Policy`` (có thuộc tính ``.dfa``)."""
    if isinstance(policy, PolicyDFA):
        return policy
    dfa = getattr(policy, "dfa", None)
    if isinstance(dfa, PolicyDFA):
        return dfa
    raise TypeError("policy phải là PolicyDFA hoặc Policy có thuộc tính .dfa")


def _validate_range(lo, hi):
    if (
        isinstance(lo, bool)
        or isinstance(hi, bool)
        or not isinstance(lo, int)
        or not isinstance(hi, int)
    ):
        raise ValueError("Độ dài phải là số nguyên")
    if lo < 0 or hi < lo:
        raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa")
    if hi > MAX_LENGTH:
        raise ValueError(f"Cần tối đa ≤ {MAX_LENGTH}")


def _sigma(dfa):
    return sum(len(cl) for cl in dfa.classes)


def _ratio_to_float(num, den):
    """``num / den`` an toàn với số nguyên lớn (không ``OverflowError``).

    Trả về ``inf`` nếu ``den == 0`` và ``num > 0``; trả về ``inf`` nếu kết quả
    vượt quá miền biểu diễn của ``float``.
    """
    if den == 0:
        return math.inf if num > 0 else 0.0
    if num == 0:
        return 0.0
    if num.bit_length() <= 53 and den.bit_length() <= 53:
        return num / den
    # Giữ đủ 53 bit có nghĩa cho RIÊNG từng bên (kể cả khi một bên nhỏ còn
    # bên kia lớn), rồi bù lại thừa số 2^(ns - ds).
    nb = num.bit_length()
    db = den.bit_length()
    ns = max(0, nb - 53)
    ds = max(0, db - 53)
    n_top = num >> ns
    d_top = den >> ds
    if d_top == 0:
        d_top = 1
    try:
        return math.ldexp(n_top / d_top, ns - ds)
    except OverflowError:
        return math.inf


def _accepts_dfa(dfa, text):
    """Kiểm tra ``text`` có được ``dfa`` chấp nhận hay không."""
    state = dfa.start
    trans = dfa.trans
    last_char = None
    last_group = -1
    for ch in text:
        g = dfa.char_to_group.get(ch)
        if g is None:
            return False
        if dfa.r and g == last_group:
            action = dfa.G + g if ch == last_char else g
        else:
            action = g
        edge = trans[state].get(action)
        if edge is None:
            return False
        state = edge[1]
        last_char = ch
        last_group = g
    return bool(dfa.accepting[state])


# ---------------------------------------------------------------------------
# Lấy mẫu đều theo số đếm (T3)
# ---------------------------------------------------------------------------

def sample_uniform(policy, lo, hi, rng=None):
    """Lấy mẫu **đều** một mật khẩu hợp lệ có độ dài trong ``lo..hi``.

    Chứng minh tóm tắt (T3): gọi ``N`` là tổng số mật khẩu hợp lệ trong
    ``lo..hi``. Đầu tiên chọn độ dài ``ℓ`` với xác suất ``N(ℓ) / N``, rồi chọn
    mật khẩu độ dài ``ℓ`` với xác suất ``1 / N(ℓ)``. Ở mỗi vị trí, từ trạng
    thái ``q``, ký tự ``c`` dẫn tới ``q'`` được chọn với xác suất
    ``ways[left][q'] / ways[left+1][q]``; do mỗi ký tự hợp lệ có trọng số 1,
    phân bố cuối cùng trên mọi mật khẩu là ``1 / N``.

    Tham số:
    - ``policy``: ``Policy`` hoặc ``PolicyDFA``;
    - ``lo``, ``hi``: độ dài nhỏ nhất/lớn nhất (``0 ≤ lo ≤ hi ≤ 128``);
    - ``rng``: ``None`` dùng :mod:`secrets`; truyền ``random.Random(seed)``
      hoặc đối tượng có ``randbelow`` để tái lập.

    Ném ``ValueError`` nếu khoảng không hợp lệ hoặc không có mật khẩu nào thỏa.
    Không dùng đệ quy (an toàn với ``hi = 128``).
    """
    dfa = _as_dfa(policy)
    _validate_range(lo, hi)
    ways = dfa.ways_table(hi)
    start = dfa.start

    # 1) Chọn độ dài theo trọng số N(ℓ) = ways[ℓ][start].
    counts = [(n, ways[n][start]) for n in range(lo, hi + 1)]
    total = sum(c for _, c in counts)
    if total <= 0:
        raise ValueError("Không có mật khẩu nào thỏa chính sách")

    x = _randbelow(rng, total)
    chosen_n = lo
    for n, c in counts:
        if x < c:
            chosen_n = n
            break
        x -= c

    # 2) Dựng xâu từng ký tự từ trái sang phải, không đệ quy.
    q = start
    last_char = None
    last_group = -1
    out = []
    groups = dfa.groups
    trans = dfa.trans
    char_to_group = dfa.char_to_group
    r = dfa.r
    G = dfa.G

    for pos in range(chosen_n):
        left = chosen_n - pos - 1
        left_ways = ways[left]
        q_trans = trans[q]

        # Liệt kê từng ký tự hợp lệ và số cách hoàn thành phần còn lại.
        options = []
        option_total = 0
        for g, (_, chars) in enumerate(groups):
            if r and g == last_group:
                repeat_target = q_trans.get(G + g)
                switch_target = q_trans.get(g)
                for ch in chars:
                    if ch == last_char:
                        edge = repeat_target
                    else:
                        edge = switch_target
                    if edge is None:
                        continue
                    target = edge[1]
                    cnt = left_ways[target]
                    if cnt:
                        options.append((ch, target, cnt))
                        option_total += cnt
            else:
                edge = q_trans.get(g)
                if edge is None:
                    continue
                target = edge[1]
                cnt = left_ways[target]
                if cnt:
                    for ch in chars:
                        options.append((ch, target, cnt))
                    option_total += cnt * len(chars)

        if option_total <= 0 or x >= option_total:
            raise RuntimeError("Lỗi nội bộ khi lấy mẫu trên PolicyDFA")

        for ch, target, cnt in options:
            if x < cnt:
                out.append(ch)
                last_char = ch
                last_group = char_to_group[ch]
                q = target
                break
            x -= cnt
        else:  # pragma: no cover - bảo vệ bất biến, không xảy ra
            raise RuntimeError("Lỗi nội bộ khi chọn ký tự trên PolicyDFA")

    if not dfa.accepting[q]:  # pragma: no cover - bảo vệ bất biến
        raise RuntimeError("Trạng thái kết thúc không chấp nhận")
    return "".join(out)


# ---------------------------------------------------------------------------
# Rejection sampling đối chứng (T3)
# ---------------------------------------------------------------------------

def expected_rejection_tries(policy, lo, hi=None):
    """Số lần thử kỳ vọng của rejection sampling.

    - Nếu ``hi`` bỏ trống hoặc ``hi == lo``: trả về ``|Σ|^ℓ / N(ℓ)``.
    - Nếu ``lo < hi`` (mỗi lần thử chọn độ dài đều trong ``lo..hi`` rồi lấy
      đều xâu trên ``Σ``): trả về
      ``L / Σ_{ℓ=lo}^{hi} (N(ℓ) / |Σ|^ℓ)`` với ``L = hi - lo + 1``.

    Trả về ``math.inf`` nếu không có mật khẩu hợp lệ nào (xác suất chấp nhận
    bằng 0). Không bao giờ ``OverflowError`` với số nguyên lớn.
    """
    dfa = _as_dfa(policy)
    if hi is None:
        hi = lo
    _validate_range(lo, hi)
    sigma = _sigma(dfa)

    if sigma == 0:
        n0 = dfa.count(0, 0) if lo == 0 else 0
        if lo == 0 and hi == 0 and n0:
            return 1.0
        return math.inf

    ways = dfa.ways_table(hi)
    start = dfa.start
    if lo == hi:
        n_l = ways[lo][start]
        if n_l <= 0:
            return math.inf
        return _ratio_to_float(sigma ** lo, n_l)

    # S = Σ N(ℓ) * |Σ|^(hi-ℓ); E = L * |Σ|^hi / S.
    total = 0
    for length in range(lo, hi + 1):
        n_l = ways[length][start]
        if n_l:
            total += n_l * (sigma ** (hi - length))
    if total <= 0:
        return math.inf
    return _ratio_to_float((hi - lo + 1) * (sigma ** hi), total)


def rejection_sample(
    policy,
    lo,
    hi=None,
    rng=None,
    *,
    length=None,
    return_tries=False,
    max_tries=None,
):
    """Sinh mật khẩu bằng rejection sampling (đối chứng với T3).

    Mỗi lần thử: chọn độ dài đều trong ``lo..hi`` (hoặc dùng đúng ``length``
    nếu được truyền), lấy đều từng ký tự trên toàn bộ bảng chữ cái ``Σ`` (có
    hoàn lại), rồi kiểm tra bằng DFA. Lặp đến khi hợp lệ. Không thiên lệch
    modulo nhờ :func:`_randbelow`.

    Lưu ý cho báo cáo T3: khi ``lo < hi``, hàm chọn độ dài **đều** trong
    ``[lo, hi]`` nên xác suất sinh xâu ngắn cao hơn xâu dài (theo ``1/|Σ|^ℓ``);
    điều này khác :func:`sample_uniform` vốn lấy đều trên toàn bộ tập mật khẩu
    hợp lệ theo trọng số ``N(ℓ) / N``.

    Trả về xâu mật khẩu, hoặc ``(password, tries)`` nếu ``return_tries=True``.
    ``max_tries`` giới hạn số lần thử (``None`` = không giới hạn; vượt giới hạn
    ném ``RuntimeError``). Nếu không có mật khẩu hợp lệ nào, ném ``ValueError``
    ngay thay vì lặp vô hạn.
    """
    dfa = _as_dfa(policy)
    if hi is None:
        hi = lo
    _validate_range(lo, hi)
    if length is not None:
        if isinstance(length, bool) or not isinstance(length, int):
            raise ValueError("length phải là số nguyên")
        if not lo <= length <= hi:
            raise ValueError("length phải nằm trong [lo, hi]")
        sample_lo = sample_hi = length
    else:
        sample_lo, sample_hi = lo, hi
    if max_tries is not None:
        if isinstance(max_tries, bool) or not isinstance(max_tries, int) or max_tries < 1:
            raise ValueError("max_tries phải là số nguyên dương hoặc None")

    valid_total = dfa.count(sample_lo, sample_hi)
    if valid_total <= 0:
        raise ValueError("Không có mật khẩu nào thỏa chính sách")

    alphabet = "".join(dfa.classes)
    sigma = len(alphabet)
    if sigma == 0:
        # Bảng chữ cái rỗng: chỉ có thể sinh xâu rỗng độ dài 0.
        if sample_lo == 0 and _accepts_dfa(dfa, ""):
            return ("", 1) if return_tries else ""
        raise ValueError("Không có mật khẩu nào thỏa chính sách")

    span = sample_hi - sample_lo + 1
    tries = 0
    while True:
        tries += 1
        if length is not None:
            n = length
        elif span == 1:
            n = sample_lo
        else:
            n = sample_lo + _randbelow(rng, span)
        candidate = "".join(
            alphabet[_randbelow(rng, sigma)] for _ in range(n)
        )
        if _accepts_dfa(dfa, candidate):
            if return_tries:
                return candidate, tries
            return candidate
        if max_tries is not None and tries >= max_tries:
            raise RuntimeError(
                f"Rejection sampling thất bại sau {tries} lần thử"
            )


# ---------------------------------------------------------------------------
# Cụm mật khẩu tiếng Việt (F4)
# ---------------------------------------------------------------------------

class PassphraseResult(dict):
    """Kết quả :func:`generate_passphrase`: vừa như ``dict`` vừa truy cập thuộc tính."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError as exc:  # pragma: no cover - hành vi dict chuẩn
            raise AttributeError(name) from exc


@lru_cache(maxsize=8)
def _read_wordlist_cached(path_str, mtime_ns, size):
    del mtime_ns, size  # chỉ dùng làm khóa cache
    path = Path(path_str)
    words = []
    seen = set()
    with path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            word = raw_line.strip()
            if not word or word.startswith("#"):
                continue
            if not _WORD_RE.fullmatch(word):
                raise ValueError(
                    f"{path}:{line_no}: từ phải gồm chỉ chữ thường a-z không dấu: {word!r}"
                )
            if word in seen:
                raise ValueError(f"{path}:{line_no}: từ trùng lặp: {word!r}")
            seen.add(word)
            words.append(word)
    if not words:
        raise ValueError(f"Wordlist rỗng: {path}")
    return tuple(words)


def load_wordlist(path=None):
    """Đọc file wordlist (mặc định ``data/vi_wordlist.txt``), trả về ``tuple``.

    Mỗi dòng là một từ tiếng Việt không dấu chỉ gồm ``a-z``; bỏ qua dòng trống
    và dòng chú thích ``#``. Ném ``ValueError`` nếu có từ sai định dạng hoặc
    trùng lặp (để không làm lệch phân bố lấy mẫu).
    """
    target = Path(path) if path is not None else DEFAULT_WORDLIST_PATH
    target = target.resolve()
    stat = target.stat()
    return _read_wordlist_cached(str(target), stat.st_mtime_ns, stat.st_size)


def generate_passphrase(
    num_words=6,
    separator="-",
    add_digit=False,
    *,
    rng=None,
    wordlist_path=None,
):
    """Sinh cụm mật khẩu tiếng Việt bằng ``secrets.randbelow`` (không bias).

    Mỗi từ được chọn độc lập, có hoàn lại, đều trên ``|W|`` từ của wordlist
    (``W = get_wordlist``). Nếu ``add_digit=True``, thêm một chữ số ``0..9``
    ngẫu nhiên đều vào cuối cụm.

    Trả về :class:`PassphraseResult` (là ``dict``) gồm:
    - ``passphrase``: chuỗi cụm mật khẩu;
    - ``words``: danh sách các từ đã chọn;
    - ``num_words``, ``wordlist_size``, ``separator``, ``add_digit``, ``digit``;
    - ``base_entropy_bits``: ``log2(|W|^num_words)`` (chính xác theo công thức);
    - ``entropy_bits`` (và alias ``entropy``): ``base_entropy_bits`` cộng thêm
      ``log2(10)`` nếu ``add_digit=True``;
    - ``entropy_per_word_bits``: ``log2(|W|)``.

    ``rng`` mặc định ``None`` (dùng :mod:`secrets`); có thể truyền
    ``random.Random(seed)`` để tái lập trong test.
    """
    if isinstance(num_words, bool) or not isinstance(num_words, int):
        raise ValueError("num_words phải là số nguyên dương")
    if num_words < 1:
        raise ValueError("num_words phải ≥ 1")
    if not isinstance(separator, str):
        raise TypeError("separator phải là chuỗi")
    if not isinstance(add_digit, bool):
        raise TypeError("add_digit phải là bool")

    words = load_wordlist(wordlist_path)
    word_count = len(words)
    if word_count < 1:  # pragma: no cover - load_wordlist đã chặn
        raise ValueError("Wordlist rỗng")

    chosen = [words[_randbelow(rng, word_count)] for _ in range(num_words)]
    phrase = separator.join(chosen)

    digit = None
    if add_digit:
        digit = str(_randbelow(rng, 10))
        phrase += digit

    entropy_per_word = math.log2(word_count)
    base_entropy = num_words * entropy_per_word
    total_entropy = base_entropy + (math.log2(10) if add_digit else 0.0)

    return PassphraseResult(
        passphrase=phrase,
        words=chosen,
        num_words=num_words,
        wordlist_size=word_count,
        separator=separator,
        add_digit=add_digit,
        digit=digit,
        entropy_bits=total_entropy,
        entropy=total_entropy,
        base_entropy_bits=base_entropy,
        entropy_per_word_bits=entropy_per_word,
    )
