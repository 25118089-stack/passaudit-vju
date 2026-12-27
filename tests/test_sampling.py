"""Kiểm thử M3: lấy mẫu đều (T3), rejection sampling, χ² (N1), cụm từ tiếng Việt (F4).

Ghi chú R1: ``scipy.stats.chisquare`` chỉ được dùng như kiểm định thống kê độc
lập trong test; toàn bộ thuật toán lấy mẫu/đếm nằm trong ``core/``.
"""
import math
import random
import re
import sys
from itertools import product
from pathlib import Path

import pytest
from scipy.stats import chisquare

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import sampling  # noqa: E402
from core.advanced import Policy  # noqa: E402
from core.dfa import PolicyDFA  # noqa: E402
from core.sampling import (  # noqa: E402
    DEFAULT_WORDLIST_PATH,
    PassphraseResult,
    _ratio_to_float,
    expected_rejection_tries,
    generate_passphrase,
    load_wordlist,
    rejection_sample,
    sample_uniform,
)


# ---------------------------------------------------------------------------
# Bộ kiểm tra độc lập + duyệt vét cạn
# ---------------------------------------------------------------------------

def valid_word(classes, req, r, bans, w):
    """Kiểm tra độc lập một xâu theo đặc tả chính sách (không dùng DFA)."""
    if any(not any(ch in classes[i] for ch in w) for i in req):
        return False
    if any(b in w for b in bans if b):
        return False
    if r:
        run = 1
        for i in range(1, len(w)):
            if w[i] == w[i - 1]:
                run += 1
                if run > r:
                    return False
            else:
                run = 1
    return True


def all_valid_words(classes, req, r, bans, lo, hi):
    """Liệt kê vét cạn mọi mật khẩu hợp lệ có độ dài trong ``lo..hi``."""
    alphabet = "".join(classes)
    out = []
    for n in range(lo, hi + 1):
        for tup in product(alphabet, repeat=n):
            w = "".join(tup)
            if valid_word(classes, req, r, bans, w):
                out.append(w)
    return out


def policy_count_via_brute(policy, lo, hi):
    classes = list(policy.classes)
    return len(all_valid_words(classes, policy.req, policy.r, policy.bans, lo, hi))


# ---------------------------------------------------------------------------
# sample_uniform: đúng hỗ trợ, hợp lệ, tái lập, secrets/Random, hi=128
# ---------------------------------------------------------------------------

SMALL_POLICIES = [
    (["abc"], [], 0, [], 0, 2),
    (["abc", "12"], [0, 1], 0, [], 2, 3),
    (["abc", "12"], [], 1, ["aa", "12"], 2, 3),
    (["abc", "12"], [0], 0, ["ab"], 2, 3),
    (["abcd", "12"], [], 2, ["aa", "ab", "ba", "1"], 3, 4),
    (["abc", "12"], [0, 1], 2, ["aa", "ab", "ba"], 2, 4),
    (["abcd", "12"], [1], 1, ["12", "21", "a1"], 2, 4),
    (["abc", "12"], [0, 1], 2, ["a", "b", "c", "1", "2"], 0, 3),
]


def test_sample_uniform_valid_support_and_reproducible():
    for idx, (classes, req, r, bans, lo, hi) in enumerate(SMALL_POLICIES):
        p = Policy(req, r, bans=bans, classes=classes)
        valid = set(all_valid_words(classes, req, r, bans, lo, hi))
        assert len(valid) == p.count(lo, hi)
        if not valid:
            with pytest.raises(ValueError):
                sample_uniform(p, lo, hi, rng=random.Random(idx))
            continue
        rng1 = random.Random(1000 + idx)
        rng2 = random.Random(1000 + idx)
        samples1 = [sample_uniform(p, lo, hi, rng=rng1) for _ in range(40)]
        samples2 = [sample_uniform(p, lo, hi, rng=rng2) for _ in range(40)]
        assert samples1 == samples2  # cùng seed → tái lập hoàn toàn
        for w in samples1:
            assert w in valid, (classes, req, r, bans, w)
            assert lo <= len(w) <= hi
            assert valid_word(classes, req, r, bans, w)

        # Cùng kết quả khi truyền thẳng PolicyDFA.
        rng_dfa = random.Random(1000 + idx)
        dfa_samples = [
            sample_uniform(p.dfa, lo, hi, rng=rng_dfa)
            for _ in range(40)
        ]
        assert dfa_samples == samples1


def test_sample_uniform_uses_secrets_by_default_and_custom_randbelow(monkeypatch):
    p = Policy([0, 1], 1, bans=["aa", "12"], classes=["abc", "12"])
    calls = []
    real_randbelow = sampling.secrets.randbelow

    def spy(n):
        calls.append(n)
        return 0

    monkeypatch.setattr(sampling.secrets, "randbelow", spy)
    w = sample_uniform(p, 2, 3)  # rng=None → production dùng secrets.randbelow
    assert calls and all(n > 0 for n in calls)
    assert valid_word(p.classes, p.req, p.r, p.bans, w)
    assert 2 <= len(w) <= 3

    # Khôi phục để không ảnh hưởng các test khác (monkeypatch cũng tự khôi phục).
    monkeypatch.setattr(sampling.secrets, "randbelow", real_randbelow)

    # Đối tượng rng tùy biến chỉ cần có randbelow(n).
    class DeterministicRng:
        def __init__(self):
            self.seen = []

        def randbelow(self, n):
            self.seen.append(n)
            return 0

    rng = DeterministicRng()
    w2 = sample_uniform(p, 2, 2, rng=rng)
    assert rng.seen and all(n > 0 for n in rng.seen)
    assert valid_word(p.classes, p.req, p.r, p.bans, w2)
    assert len(w2) == 2

    with pytest.raises(TypeError):
        sample_uniform(p, 0, 2, rng=object())


def test_sample_uniform_validation_errors():
    p = Policy([], 0, classes=["abc"])
    with pytest.raises(ValueError):
        sample_uniform(p, -1, 2)
    with pytest.raises(ValueError):
        sample_uniform(p, 3, 2)
    with pytest.raises(ValueError):
        sample_uniform(p, 0, 129)
    with pytest.raises(ValueError):
        sample_uniform(p, 0, 2.5)
    with pytest.raises(ValueError):
        sample_uniform(p, True, 2)
    with pytest.raises(TypeError):
        sample_uniform("không phải policy", 0, 2)

    empty = Policy([0], 0, classes=["", "ab"])
    assert empty.count(0, 5) == 0
    with pytest.raises(ValueError):
        sample_uniform(empty, 0, 5)


def test_sample_uniform_hi_128_not_recursive_and_many_bans_run_limit():
    # 1) Bảng chữ cái mặc định 95 ký tự, đủ 4 lớp, r=2, nhiều chuỗi cấm.
    bans = [
        "admin", "1234", "qwerty", "password", "abc", "xyz", "000", "111",
        "@@", "??", "!!", "--", "  ", "aa", "11", "$$", "**", "++",
    ]
    p = Policy([0, 1, 2, 3], r=2, bans=bans)
    rng = random.Random(20261228)
    for _ in range(5):
        w = sample_uniform(p, 0, 128, rng=rng)
        assert len(w) <= 128
        assert valid_word(p.classes, p.req, p.r, p.bans, w)
    w128 = sample_uniform(p, 128, 128, rng=rng)
    assert len(w128) == 128
    assert valid_word(p.classes, p.req, p.r, p.bans, w128)

    # 2) Nhiều nhóm ký tự bị tách nhỏ do chuỗi cấm + r > 0 + độ dài 128.
    classes = ["abcde", "12345"]
    bans2 = [
        "aa", "ab", "ba", "de", "ed", "11", "22", "12", "21",
        "a1", "1a", "eee", "dddd", "bb", "cc", "a2", "2a",
    ]
    p2 = Policy([0, 1], 2, bans=bans2, classes=classes)
    rng2 = random.Random(424242)
    for _ in range(20):
        w = sample_uniform(p2, 0, 128, rng=rng2)
        assert len(w) <= 128
        assert valid_word(classes, [0, 1], 2, bans2, w)

    # 3) Tập ký tự nhỏ, lớp 1 ký tự, nhiều chuỗi cấm, r=2: các metric
    #    (nhóm 1 ký tự) và cạnh lặp/đổi ký tự đều được kích hoạt.
    classes3 = ["ab", "12"]
    bans3 = ["aa", "bb", "ab", "ba", "11", "22", "12", "21", "a1", "1a"]
    p3 = Policy([0, 1], 2, bans=bans3, classes=classes3)
    assert p3.count(0, 6) > 0
    rng3 = random.Random(7)
    for _ in range(30):
        w = sample_uniform(p3, 0, 6, rng=rng3)
        assert valid_word(classes3, [0, 1], 2, bans3, w)


# ---------------------------------------------------------------------------
# Kiểm định χ² (N1): ít nhất 5 chính sách, N ≤ 10^4, seed cố định
# ---------------------------------------------------------------------------

# (mô tả, classes, req, r, bans, lo, hi, seed)
CHI2_CASES = [
    ("không ràng buộc, một độ dài", ["abc"], [], 0, [], 2, 2, 101),
    ("bắt buộc 2 lớp, không r/bans", ["abc", "12"], [0, 1], 0, [], 3, 3, 102),
    (
        "có r và nhiều bans, lo < hi",
        ["abc", "12"], [], 1, ["aa", "12"], 2, 3, 103,
    ),
    (
        "bắt buộc lớp + ban + lo < hi",
        ["abc", "12"], [0], 0, ["ab"], 2, 3, 104,
    ),
    (
        "r=2, nhiều bans, lo < hi",
        ["abcd", "12"], [], 2, ["aa", "ab", "ba", "1"], 3, 4, 105,
    ),
    (
        "bắt buộc 2 lớp + r=2 + bans, lo < hi",
        ["abc", "12"], [0, 1], 2, ["aa", "ab", "ba"], 3, 4, 106,
    ),
    (
        "bắt buộc + r=1 + bans chứa ký tự đơn, lo < hi",
        ["abcd", "12"], [1], 1, ["12", "21", "a1"], 2, 4, 107,
    ),
]


def test_chi_square_uniformity_on_multiple_policies():
    assert len(CHI2_CASES) >= 5
    for desc, classes, req, r, bans, lo, hi, seed in CHI2_CASES:
        p = Policy(req, r, bans=bans, classes=classes)
        words = all_valid_words(classes, req, r, bans, lo, hi)
        n_words = len(words)
        assert n_words == p.count(lo, hi), desc
        assert 0 < n_words <= 10_000, (desc, n_words)

        draws = max(6000, n_words * 20)
        rng = random.Random(seed)
        freq = {w: 0 for w in words}
        for _ in range(draws):
            w = sample_uniform(p, lo, hi, rng=rng)
            assert w in freq, (desc, w)
            freq[w] += 1

        observed = [freq[w] for w in words]
        expected = [draws / n_words] * n_words
        stat, pvalue = chisquare(observed, expected)
        assert math.isfinite(stat)
        assert pvalue > 0.01, f"{desc}: χ²={stat:.2f}, p={pvalue:.4f}"


def test_chi_square_lo_equal_hi_range_sampling_differs_from_fixed_length():
    # Đảm bảo lo < hi thực sự trộn nhiều độ dài (không chỉ tình cờ một độ dài).
    classes, req, r, bans, lo, hi = ["abc", "12"], [], 1, ["aa", "12"], 2, 3
    p = Policy(req, r, bans=bans, classes=classes)
    rng = random.Random(555)
    lengths = {len(sample_uniform(p, lo, hi, rng=rng)) for _ in range(300)}
    expected_lengths = {
        n for n in range(lo, hi + 1) if p.count(n, n) > 0
    }
    assert lengths == expected_lengths


# ---------------------------------------------------------------------------
# Rejection sampling: công thức kỳ vọng + đối chiếu thực nghiệm
# ---------------------------------------------------------------------------

def test_ratio_to_float_precision_and_overflow_edges():
    # Một bên nhỏ (3) còn bên kia lớn (~3 * 2^499): vẫn giữ đủ 53 bit cho tử
    # và mẫu, kết quả ≈ 2^-499 thay vì mất độ chính xác do dịch cả hai theo nb.
    tiny = _ratio_to_float(3, 3 * 2 ** 499 - 1)
    assert tiny == pytest.approx(2.0 ** -499, rel=1e-12)
    assert tiny > 0.0

    # 2^1000 vẫn nằm trong miền float (~1.07e301) nên phải hữu hạn và đúng;
    # chỉ từ 2^1024 trở lên mới vượt miền float → inf, không OverflowError.
    assert _ratio_to_float(2 ** 1000, 1) == pytest.approx(2.0 ** 1000, rel=1e-12)
    assert _ratio_to_float(2 ** 1024, 1) == math.inf
    assert _ratio_to_float(2 ** 10000, 1) == math.inf

    # Tử bằng 0 → 0.0; mẫu bằng 0 với tử dương → inf.
    assert _ratio_to_float(0, 7) == 0.0
    assert _ratio_to_float(0, 3 * 2 ** 499 - 1) == 0.0
    assert _ratio_to_float(5, 0) == math.inf

    # Giá trị thường và số lớn còn trong miền float vẫn đúng tương đối.
    assert _ratio_to_float(6, 3) == pytest.approx(2.0)
    assert _ratio_to_float(2 ** 2000, 2 ** 1000) == pytest.approx(2.0 ** 1000, rel=1e-12)


def test_expected_rejection_tries_formulas():
    # Một độ dài: E = |Σ|^ℓ / N(ℓ)
    p = Policy([0, 1], 1, bans=["aa", "12"], classes=["abc", "12"])
    sigma = 5
    n3 = p.count(3, 3)
    assert n3 == 60
    expected_single = sigma ** 3 / n3
    assert expected_rejection_tries(p, 3, 3) == pytest.approx(expected_single)
    assert expected_rejection_tries(p, 3) == pytest.approx(expected_single)
    assert expected_rejection_tries(p.dfa, 3, 3) == pytest.approx(expected_single)

    # Khoảng lo..hi (chọn độ dài đều): E = L / Σ N(ℓ)/|Σ|^ℓ
    p2 = Policy([0], 0, bans=["ab"], classes=["abc", "12"])
    n2, n3b = p2.count(2, 2), p2.count(3, 3)
    expected_range = 2 / (n2 / 5 ** 2 + n3b / 5 ** 3)
    assert expected_rejection_tries(p2, 2, 3) == pytest.approx(expected_range)

    # Không ràng buộc: mọi xâu đều hợp lệ → đúng 1 lần thử.
    p3 = Policy([], 0, classes=["abc"])
    assert expected_rejection_tries(p3, 2, 2) == pytest.approx(1.0)
    assert expected_rejection_tries(p3, 0, 128) == pytest.approx(1.0)
    assert expected_rejection_tries(p3, 128, 128) == pytest.approx(1.0)

    # Không có mật khẩu hợp lệ → vô hạn lần thử.
    empty = Policy([0], 0, classes=["", "ab"])
    assert expected_rejection_tries(empty, 0, 5) == math.inf
    assert expected_rejection_tries(empty, 2, 2) == math.inf

    # Số lớn không OverflowError.
    p4 = Policy([0, 1, 2, 3], r=2, bans=["admin", "1234", "qwerty"])
    val = expected_rejection_tries(p4, 128, 128)
    assert val >= 1.0 and math.isfinite(val)

    with pytest.raises(ValueError):
        expected_rejection_tries(p3, 3, 2)
    with pytest.raises(ValueError):
        expected_rejection_tries(p3, 0, 129)


REJECTION_CASES = [
    # classes, req, r, bans, lo, hi, seed, trials
    (["abc", "12"], [0, 1], 1, ["aa", "12"], 3, 3, 201, 20000),
    (["abc", "12"], [0], 0, ["ab"], 2, 3, 202, 20000),
    (["abcd", "12"], [], 2, ["aa", "ab", "ba", "1"], 3, 4, 203, 20000),
]


def test_rejection_sample_empirical_mean_matches_theory():
    for classes, req, r, bans, lo, hi, seed, trials in REJECTION_CASES:
        p = Policy(req, r, bans=bans, classes=classes)
        expected = expected_rejection_tries(p, lo, hi)
        assert 1.0 < expected < 20.0  # ca kiểm thử có xác suất chấp nhận vừa phải
        rng = random.Random(seed)
        total_tries = 0
        for _ in range(trials):
            w, tries = rejection_sample(
                p, lo, hi, rng=rng, return_tries=True
            )
            assert lo <= len(w) <= hi
            assert valid_word(classes, req, r, bans, w)
            assert tries >= 1
            total_tries += tries
        empirical = total_tries / trials
        rel_err = abs(empirical - expected) / expected
        assert rel_err < 0.05, (
            f"E lý thuyết={expected:.4f}, thực nghiệm={empirical:.4f}, "
            f"sai số tương đối={rel_err:.3f}"
        )


def test_rejection_sample_distribution_fixed_length_is_uniform():
    classes, req, r, bans = ["abc", "12"], [0], 0, ["ab"]
    p = Policy(req, r, bans=bans, classes=classes)
    words = all_valid_words(classes, req, r, bans, 2, 2)
    n_words = len(words)
    assert n_words == 20
    draws = 6000
    rng = random.Random(999)
    freq = {w: 0 for w in words}
    for _ in range(draws):
        w = rejection_sample(p, 2, 2, rng=rng)
        assert w in freq
        freq[w] += 1
    _, pvalue = chisquare(
        [freq[w] for w in words], [draws / n_words] * n_words
    )
    assert pvalue > 0.01


def test_rejection_sample_edge_cases_and_validation():
    p = Policy([0, 1], 1, bans=["aa", "12"], classes=["abc", "12"])
    r1 = rejection_sample(p, 3, 3, rng=random.Random(77), return_tries=True)
    r2 = rejection_sample(p, 3, 3, rng=random.Random(77), return_tries=True)
    assert r1 == r2
    w = rejection_sample(p, 2, 3, rng=random.Random(78))
    assert valid_word(p.classes, p.req, p.r, p.bans, w)
    assert 2 <= len(w) <= 3
    w_len3 = rejection_sample(p, 2, 3, rng=random.Random(78), length=3)
    assert len(w_len3) == 3
    assert valid_word(p.classes, p.req, p.r, p.bans, w_len3)

    # seed 0: lần thử đầu không hợp lệ → max_tries=1 phải ném RuntimeError.
    with pytest.raises(RuntimeError):
        rejection_sample(p, 3, 3, rng=random.Random(0), max_tries=1)

    with pytest.raises(ValueError):
        rejection_sample(p, 3, 2, rng=random.Random(1))
    with pytest.raises(ValueError):
        rejection_sample(p, 0, 129, rng=random.Random(1))
    with pytest.raises(ValueError):
        rejection_sample(p, 2, 3, rng=random.Random(1), length=1)
    with pytest.raises(ValueError):
        rejection_sample(p, 2, 3, rng=random.Random(1), length=4)
    with pytest.raises(ValueError):
        rejection_sample(p, 2, 3, rng=random.Random(1), max_tries=0)
    with pytest.raises(TypeError):
        rejection_sample("bad", 2, 3)

    empty = Policy([0], 0, classes=["", "ab"])
    with pytest.raises(ValueError):
        rejection_sample(empty, 0, 5)

    # Bảng chữ cái rỗng: chỉ xâu rỗng độ dài 0 hợp lệ.
    zero_alpha = Policy([], 0, bans=[], classes=[])
    assert sample_uniform(zero_alpha, 0, 0, rng=random.Random(1)) == ""
    assert rejection_sample(zero_alpha, 0, 0, rng=random.Random(1)) == ""
    assert expected_rejection_tries(zero_alpha, 0, 0) == 1.0
    with pytest.raises(ValueError):
        sample_uniform(zero_alpha, 1, 1, rng=random.Random(1))
    with pytest.raises(ValueError):
        rejection_sample(zero_alpha, 1, 1, rng=random.Random(1))
    assert expected_rejection_tries(zero_alpha, 1, 1) == math.inf
    assert expected_rejection_tries(zero_alpha, 0, 1) == math.inf


# ---------------------------------------------------------------------------
# Wordlist tiếng Việt + generate_passphrase (F4)
# ---------------------------------------------------------------------------

def test_vietnamese_wordlist_quality():
    assert DEFAULT_WORDLIST_PATH.exists()
    words = load_wordlist()
    assert isinstance(words, tuple)
    assert len(words) >= 2048
    assert len(words) == len(set(words))  # không trùng lặp
    assert len(words) == 2583  # khớp data/README.md
    assert all(re.fullmatch(r"[a-z]+", w) for w in words)
    assert math.log2(len(words)) >= 11.0
    # Chỉ gồm ASCII thường, không dấu tiếng Việt.
    raw = DEFAULT_WORDLIST_PATH.read_bytes()
    assert all(b < 128 for b in raw)
    assert b"\r" not in raw
    # Một vài âm tiết tiếng Việt không dấu tiêu biểu phải có mặt.
    for sample_word in ("nguoi", "viet", "nam", "mat", "khau", "hoa", "sen", "mua", "thu"):
        assert sample_word in words


def test_generate_passphrase_default_format_and_entropy():
    words = load_wordlist()
    w_count = len(words)
    result = generate_passphrase()
    assert isinstance(result, dict)
    assert isinstance(result, PassphraseResult)
    assert result.passphrase == result["passphrase"]
    assert result.num_words == 6
    assert result.separator == "-"
    assert result.add_digit is False
    assert result.digit is None
    parts = result.passphrase.split("-")
    assert len(parts) == 6
    assert result.words == parts
    assert all(word in words for word in parts)
    assert re.fullmatch(r"[a-z]+(?:-[a-z]+){5}", result.passphrase)

    expected_base = math.log2(w_count ** 6)
    assert result.base_entropy_bits == pytest.approx(expected_base, rel=0, abs=1e-9)
    assert result.entropy_bits == pytest.approx(expected_base, rel=0, abs=1e-9)
    assert result.entropy == pytest.approx(expected_base, rel=0, abs=1e-9)
    assert result.entropy_per_word_bits == pytest.approx(math.log2(w_count))
    assert result["wordlist_size"] == w_count


def test_generate_passphrase_add_digit_separator_and_rng_reproducible():
    words = load_wordlist()
    w_count = len(words)
    r1 = generate_passphrase(
        4, separator=" ", add_digit=True, rng=random.Random(31415)
    )
    r2 = generate_passphrase(
        4, separator=" ", add_digit=True, rng=random.Random(31415)
    )
    assert r1 == r2
    assert r1.add_digit is True
    assert len(r1.digit) == 1 and r1.digit.isdigit()
    assert r1.passphrase == " ".join(r1.words) + r1.digit
    assert all(w in words for w in r1.words)
    expected = 4 * math.log2(w_count) + math.log2(10)
    assert r1.base_entropy_bits == pytest.approx(4 * math.log2(w_count))
    assert r1.entropy_bits == pytest.approx(expected)
    assert r1.entropy == pytest.approx(expected)

    r3 = generate_passphrase(1, separator="", add_digit=False, rng=random.Random(1))
    assert r3.passphrase == r3.words[0]
    assert len(r3.words) == 1
    assert r3.entropy_bits == pytest.approx(math.log2(w_count))

    # Qua nhiều lần sinh với seed cố định, đủ 10 chữ số xuất hiện.
    digits = {
        generate_passphrase(
            2, add_digit=True, rng=random.Random(seed)
        ).digit
        for seed in range(200)
    }
    assert digits == set("0123456789")


def test_generate_passphrase_uses_secrets_randbelow_without_modulo_bias(monkeypatch):
    words = load_wordlist()
    w_count = len(words)

    def run_with_values(values):
        seq = iter(values)
        calls = []

        def fake_randbelow(n):
            calls.append(n)
            return next(seq)

        monkeypatch.setattr(sampling.secrets, "randbelow", fake_randbelow)
        result = generate_passphrase(3, add_digit=True)
        return result, calls

    result, calls = run_with_values([5, 7, 11, 9])
    # Mỗi từ gọi randbelow(|W|), chữ số gọi randbelow(10) — không modulo thủ công.
    assert calls == [w_count, w_count, w_count, 10]
    assert result.words == [words[5], words[7], words[11]]
    assert result.digit == "9"
    assert result.passphrase == f"{words[5]}-{words[7]}-{words[11]}9"

    # Không thêm chữ số → chỉ 3 lần gọi, tất cả với n = |W|.
    seq = iter([0, 1, 2])
    calls2 = []

    def fake_randbelow2(n):
        calls2.append(n)
        return next(seq)

    monkeypatch.setattr(sampling.secrets, "randbelow", fake_randbelow2)
    result2 = generate_passphrase(3)
    assert calls2 == [w_count, w_count, w_count]
    assert result2.words == [words[0], words[1], words[2]]
    assert result2.digit is None


def test_generate_passphrase_validation_and_custom_wordlist(tmp_path):
    with pytest.raises(ValueError):
        generate_passphrase(num_words=0)
    with pytest.raises(ValueError):
        generate_passphrase(num_words=-2)
    with pytest.raises(ValueError):
        generate_passphrase(num_words=1.5)
    with pytest.raises(ValueError):
        generate_passphrase(num_words=True)
    with pytest.raises(TypeError):
        generate_passphrase(num_words=2, separator=123)
    with pytest.raises(TypeError):
        generate_passphrase(num_words=2, add_digit=1)

    wl = tmp_path / "wl.txt"
    wl.write_text("# chú thích\n\nab\ncd\nef\n", encoding="utf-8")
    assert load_wordlist(wl) == ("ab", "cd", "ef")
    res = generate_passphrase(3, wordlist_path=wl, rng=random.Random(5))
    assert res.wordlist_size == 3
    assert set(res.words) <= {"ab", "cd", "ef"}
    assert res.entropy_bits == pytest.approx(math.log2(3 ** 3))

    with pytest.raises(FileNotFoundError):
        load_wordlist(tmp_path / "khong_ton_tai.txt")

    for name, content in [
        ("empty.txt", "\n# chỉ chú thích\n"),
        ("dup.txt", "ab\ncd\nab\n"),
        ("upper.txt", "Ab\n"),
        ("accent.txt", "đắng\n"),
        ("punct.txt", "a-b\n"),
    ]:
        bad = tmp_path / name
        bad.write_text(content, encoding="utf-8")
        with pytest.raises(ValueError):
            load_wordlist(bad)
