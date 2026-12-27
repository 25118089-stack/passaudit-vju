"""DFA tích (lớp bắt buộc, Aho–Corasick, run length) + Hopcroft + đại số ma trận.

Các thành phần chính:
- :class:`PolicyDFA`: gộp ký tự tương đương theo ``(lớp ký tự, có xuất hiện
  trong mẫu cấm hay không)``, xây DFA tích, tối thiểu hóa bằng Hopcroft có
  trọng số cạnh, rồi đếm bằng DP hoặc lũy thừa ma trận trên số nguyên lớn.
- :func:`mat_mul`, :func:`mat_pow`: nhân / lũy thừa ma trận số nguyên lớn, bỏ
  qua các phần tử 0 để tận dụng ma trận thưa.
"""
import string
import secrets

from core.aho_corasick import AhoCorasick

__all__ = [
    "DEFAULT_CLASSES",
    "PolicyDFA",
    "mat_mul",
    "mat_pow",
]

DEFAULT_CLASSES = [
    string.ascii_lowercase,
    string.ascii_uppercase,
    string.digits,
    string.punctuation + " ",
]


def mat_mul(a, b):
    """Nhân hai ma trận số nguyên, bỏ qua phần tử 0 (tối ưu ma trận thưa)."""
    if not a or not b:
        return []
    rows_a = len(a)
    inner = len(a[0])
    if len(b) != inner:
        raise ValueError("Kích thước ma trận không khớp để nhân")
    cols_b = len(b[0]) if b[0] else 0
    if any(len(row) != inner for row in a) or any(len(row) != cols_b for row in b):
        raise ValueError("Ma trận không phải hình chữ nhật")
    # Lưu các phần tử khác 0 của B theo hàng để vòng lặp trong chỉ chạy trên
    # phần thực sự khác 0.
    b_sparse = [
        [(j, val) for j, val in enumerate(row) if val]
        for row in b
    ]
    out = [[0] * cols_b for _ in range(rows_a)]
    for i, row_a in enumerate(a):
        out_row = out[i]
        for k, av in enumerate(row_a):
            if not av:
                continue
            for j, bv in b_sparse[k]:
                out_row[j] += av * bv
    return out


def _identity(n):
    out = [[0] * n for _ in range(n)]
    for i in range(n):
        out[i][i] = 1
    return out


def mat_pow(matrix, exponent):
    """Lũy thừa ma trận vuông ``matrix ** exponent`` (``exponent ≥ 0``)."""
    if isinstance(exponent, bool) or not isinstance(exponent, int) or exponent < 0:
        raise ValueError("Số mũ phải là số nguyên không âm")
    n = len(matrix)
    if n == 0:
        if exponent == 0:
            return []
        raise ValueError("Ma trận rỗng chỉ lũy thừa 0 được")
    if any(len(row) != n for row in matrix):
        raise ValueError("Ma trận không vuông")
    result = None
    base = [list(row) for row in matrix]
    e = exponent
    while e:
        if e & 1:
            result = base if result is None else mat_mul(result, base)
        e >>= 1
        if e:
            base = mat_mul(base, base)
    if result is None:
        return _identity(n)
    return result


def _randbelow(rng, n):
    if n <= 0:
        raise ValueError("n phải dương")
    if rng is None:
        return secrets.randbelow(n)
    if hasattr(rng, "randbelow"):
        return rng.randbelow(n)
    if hasattr(rng, "randrange"):
        return rng.randrange(n)
    raise TypeError("rng phải có randbelow(n) hoặc randrange(n)")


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


def _count_dp_rows(rows, accepting, start, lo, hi):
    n = len(rows)
    v = [0] * n
    v[start] = 1
    acc = [i for i, ok in enumerate(accepting) if ok]
    total = 0
    for length in range(hi + 1):
        if length >= lo and acc:
            total += sum(v[i] for i in acc)
        if length == hi:
            break
        nxt = [0] * n
        for i, vi in enumerate(v):
            if not vi:
                continue
            for j, w in rows[i]:
                nxt[j] += vi * w
        v = nxt
    return total


def _hopcroft_minimize(n, accepting, trans, start):
    """Tối thiểu hóa DFA có trọng số cạnh bằng Hopcroft.

    ``trans[s]`` là ``dict {action: (weight, target)}``, mỗi action từ một
    trạng thái có tối đa một cạnh (trọng số dương). Hai trạng thái tương đương
    khi cùng trạng thái chấp nhận và với mọi action có cùng trọng số + đích
    tương đương. Trả về ``(accepting_min, trans_min, start_min)`` với
    ``start_min == 0``.
    """
    if n == 0:
        return [False], [{}], 0
    preds = [[] for _ in range(n)]
    for p, edges in enumerate(trans):
        for action, (weight, target) in edges.items():
            preds[target].append((action, weight, p))

    blocks = {}
    block_of = [0] * n
    next_id = 0
    non_accept = [s for s in range(n) if not accepting[s]]
    accept = [s for s in range(n) if accepting[s]]
    for init in (non_accept, accept):
        if init:
            bid = next_id
            next_id += 1
            blocks[bid] = set(init)
            for s in init:
                block_of[s] = bid

    from collections import deque
    worklist = deque(blocks.keys())
    while worklist:
        bid = worklist.popleft()
        splitter = blocks[bid]
        # Gom toàn bộ cạnh đi vào splitter theo (action, weight) -> tiền đỉnh.
        touched = {}
        for target in splitter:
            for action, weight, src in preds[target]:
                key = (action, weight)
                bucket = touched.get(key)
                if bucket is None:
                    touched[key] = [src]
                else:
                    bucket.append(src)

        for sources in touched.values():
            by_block = {}
            for src in sources:
                yid = block_of[src]
                bucket = by_block.get(yid)
                if bucket is None:
                    by_block[yid] = [src]
                else:
                    bucket.append(src)
            for yid, part in by_block.items():
                yset = blocks[yid]
                if len(part) == len(yset):
                    continue
                if len(part) <= len(yset) - len(part):
                    small = set(part)
                    big = yset - small
                else:
                    big = set(part)
                    small = yset - big
                new_id = next_id
                next_id += 1
                blocks[yid] = big
                blocks[new_id] = small
                for s in small:
                    block_of[s] = new_id
                # Giữ khối lớn ở id cũ; nếu id cũ đang trong worklist thì nó
                # vẫn ở đó, còn nếu không thì chỉ cần thêm khối nhỏ.
                worklist.append(new_id)

    start_block = block_of[start]
    ordered = [start_block] + sorted(
        (bid for bid in blocks if bid != start_block),
        key=lambda bid: min(blocks[bid]),
    )
    index_of = {bid: i for i, bid in enumerate(ordered)}
    accepting_min = []
    trans_min = []
    for bid in ordered:
        rep = min(blocks[bid])
        accepting_min.append(bool(accepting[rep]))
        edges = {}
        for action, (weight, target) in trans[rep].items():
            edges[action] = (weight, index_of[block_of[target]])
        trans_min.append(edges)
    return accepting_min, trans_min, 0


class PolicyDFA:
    """DFA tích cho chính sách ``(required_classes, max_run, bans)``.

    Tham số:
    - ``req``: dãy chỉ số lớp ký tự bắt buộc (mỗi lớp phải xuất hiện ít nhất
      một lần);
    - ``r``: độ dài lặp liên tiếp tối đa (``0`` = không hạn chế);
    - ``bans``: dãy chuỗi cấm (chuỗi rỗng bị bỏ qua);
    - ``classes``: dãy lớp ký tự đôi một rời nhau (mặc định 4 lớp ASCII 95).

    Thuộc tính công khai sau khi dựng:
    - ``num_states``, ``raw_num_states``, ``pruned_num_states``;
    - ``accepting`` (list bool), ``trans`` (list ``{action: (weight, target)}``),
      ``matrix``, ``rows`` (cạnh khác 0 dạng ``(target, weight)``);
    - ``groups``, ``char_to_group``, ``start``, ``empty``.
    """

    def __init__(self, req=(), r=0, bans=(), classes=None):
        if isinstance(r, bool) or not isinstance(r, int):
            raise ValueError("r phải là số nguyên")
        if not 0 <= r <= 10:
            raise ValueError("r phải từ 0–10")

        if classes is None:
            classes = DEFAULT_CLASSES
        norm_classes = []
        used_chars = set()
        for cl in classes:
            if not isinstance(cl, str):
                raise TypeError("Mỗi lớp ký tự phải là chuỗi")
            chars = []
            local = set()
            for ch in cl:
                if ch in used_chars:
                    raise ValueError("Các lớp ký tự phải đôi một rời nhau")
                if ch not in local:
                    local.add(ch)
                    chars.append(ch)
            used_chars.update(local)
            norm_classes.append("".join(chars))
        self.classes = tuple(norm_classes)

        req_unique = []
        seen_req = set()
        for i in req:
            if isinstance(i, bool) or not isinstance(i, int):
                raise ValueError("Chỉ số lớp bắt buộc phải là số nguyên")
            if not 0 <= i < len(self.classes):
                raise ValueError("Chỉ số lớp bắt buộc nằm ngoài phạm vi")
            if i not in seen_req:
                seen_req.add(i)
                req_unique.append(i)
        self.req = tuple(req_unique)
        class_bit = {idx: 1 << pos for pos, idx in enumerate(self.req)}
        need_mask = (1 << len(self.req)) - 1

        if bans is None:
            ban_items = []
        elif isinstance(bans, str):
            ban_items = [bans] if bans else []
        else:
            ban_items = []
            for b in bans:
                if not isinstance(b, str):
                    raise TypeError("Mẫu cấm phải là chuỗi")
                if b:
                    ban_items.append(b)
        seen_bans = set()
        uniq_bans = []
        for b in ban_items:
            if b not in seen_bans:
                seen_bans.add(b)
                uniq_bans.append(b)
        self.bans = tuple(uniq_bans)
        self.ac = AhoCorasick(self.bans)

        # Gộp ký tự tương đương: (lớp ký tự, ký tự có trong mẫu cấm hay không).
        ban_chars = set("".join(self.bans))
        groups = []
        char_to_group = {}
        for cls_idx, cl in enumerate(self.classes):
            rest = []
            for ch in cl:
                if ch in ban_chars:
                    gid = len(groups)
                    groups.append((cls_idx, (ch,)))
                    char_to_group[ch] = gid
                else:
                    rest.append(ch)
            if rest:
                gid = len(groups)
                chars = tuple(rest)
                groups.append((cls_idx, chars))
                for ch in chars:
                    char_to_group[ch] = gid
        self.groups = tuple(groups)
        self.char_to_group = char_to_group
        self.G = len(groups)
        self.r = r

        # BFS các trạng thái tích (mask, ac_state, last_group, run).
        state_id = {(0, 0, -1, 0): 0}
        states = [(0, 0, -1, 0)]
        raw_trans = []
        head = 0
        while head < len(states):
            mask, ac_state, last_g, run = states[head]
            edges = {}
            for g, (cls_idx, chars) in enumerate(groups):
                nk = self.ac.step(ac_state, chars[0])
                if self.ac.is_forbidden(nk):
                    continue
                nm = mask | class_bit.get(cls_idx, 0)

                def add(action, weight, target):
                    tid = state_id.get(target)
                    if tid is None:
                        tid = len(states)
                        state_id[target] = tid
                        states.append(target)
                    edges[action] = (weight, tid)

                if r == 0:
                    add(g, len(chars), (nm, nk, -1, 0))
                elif g == last_g:
                    if run < r:
                        add(self.G + g, 1, (nm, nk, g, run + 1))
                    if len(chars) > 1:
                        add(g, len(chars) - 1, (nm, nk, g, 1))
                else:
                    add(g, len(chars), (nm, nk, g, 1))
            raw_trans.append(edges)
            head += 1

        raw_accept = [((mask & need_mask) == need_mask) for mask, _, _, _ in states]
        self.raw_num_states = len(states)
        raw_rows = []
        for edges in raw_trans:
            agg = {}
            for weight, target in edges.values():
                agg[target] = agg.get(target, 0) + weight
            raw_rows.append(tuple(agg.items()))
        self._raw_rows = raw_rows
        self._raw_accept = raw_accept
        self._raw_start = 0

        # Loại bỏ trạng thái không thể dẫn tới chấp nhận (ngôn ngữ tương lai 0).
        rev = [[] for _ in range(self.raw_num_states)]
        for s, row in enumerate(raw_rows):
            for t, _ in row:
                rev[t].append(s)
        good = [False] * self.raw_num_states
        stack = [s for s, ok in enumerate(raw_accept) if ok]
        for s in stack:
            good[s] = True
        while stack:
            t = stack.pop()
            for p in rev[t]:
                if not good[p]:
                    good[p] = True
                    stack.append(p)

        if not good[0]:
            self.pruned_num_states = 0
            self.num_states = 1
            self.accepting = (False,)
            self.trans = ({},)
            self.start = 0
            self.matrix = [[0]]
            self.rows = ((),)
            self._num_edges = 0
            self._ways_cache = [[0]]
            self.empty = True
            return

        keep = [s for s in range(self.raw_num_states) if good[s]]
        remap = {old: new for new, old in enumerate(keep)}
        self.pruned_num_states = len(keep)
        keep_accept = [raw_accept[old] for old in keep]
        keep_trans = []
        for old in keep:
            edges = {}
            for action, (weight, target) in raw_trans[old].items():
                nt = remap.get(target)
                if nt is not None:
                    edges[action] = (weight, nt)
            keep_trans.append(edges)

        acc_min, trans_min, start_min = _hopcroft_minimize(
            len(keep), keep_accept, keep_trans, remap[0]
        )
        self.accepting = tuple(acc_min)
        self.trans = tuple(trans_min)
        self.start = start_min
        self.num_states = len(acc_min)
        self.empty = not any(acc_min)

        q = self.num_states
        matrix = [[0] * q for _ in range(q)]
        for s, edges in enumerate(self.trans):
            row = matrix[s]
            for weight, target in edges.values():
                row[target] += weight
        self.matrix = matrix
        self.rows = tuple(
            tuple((j, w) for j, w in enumerate(row) if w) for row in matrix
        )
        self._num_edges = sum(len(row) for row in self.rows)
        self._ways_cache = [[1 if ok else 0 for ok in self.accepting]]

    def count_unminimized(self, lo, hi):
        """Đếm trên DFA tích gốc (trước khi prune/Hopcroft), dùng để đối chiếu."""
        _validate_range(lo, hi)
        return _count_dp_rows(
            self._raw_rows, self._raw_accept, self._raw_start, lo, hi
        )

    def count_dp(self, lo, hi):
        """Đếm bằng DP nhân vector theo từng bước độ dài ``lo..hi``."""
        _validate_range(lo, hi)
        return _count_dp_rows(
            self.rows, self.accepting, self.start, lo, hi
        )

    def _prefix_matrix(self, n):
        """``sum_{l=0}^{n} e_start^T A^l f`` bằng ma trận tích lũy (n+1 chiều)."""
        if n < 0:
            return 0
        q = self.num_states
        m = [[0] * (q + 1) for _ in range(q + 1)]
        for i in range(q):
            row = m[i]
            for j, w in self.rows[i]:
                row[j] = w
            if self.accepting[i]:
                row[q] = 1
        m[q][q] = 1
        power = mat_pow(m, n + 1)
        return power[self.start][q]

    def count_matrix(self, lo, hi):
        """Đếm bằng lũy thừa ma trận nhanh (trạng thái tích lũy phụ)."""
        _validate_range(lo, hi)
        return self._prefix_matrix(hi) - self._prefix_matrix(lo - 1)

    def count(self, lo, hi, method="auto"):
        """Đếm số xâu chấp nhận có độ dài trong ``lo..hi``.

        ``method``: ``"auto"`` (DP nếu khoảng ngắn/rẻ hơn, ma trận nếu dài),
        ``"dp"`` hoặc ``"matrix"``.
        """
        _validate_range(lo, hi)
        if method == "dp":
            return self.count_dp(lo, hi)
        if method == "matrix":
            return self.count_matrix(lo, hi)
        if method != "auto":
            raise ValueError("method phải là 'auto', 'dp' hoặc 'matrix'")
        if self.empty:
            return 0
        q = self.num_states
        nnz = max(1, self._num_edges)
        # Both paths use sparse transitions. Estimate matrix squaring as
        # O(q * nnz * log(hi)) rather than dense O(q^3): mat_mul skips zeros,
        # and a fixed hi threshold can force DP even when measured sparse
        # exponentiation is substantially cheaper for small minimized DFAs.
        dp_cost = hi * nnz + q
        matrix_cost = q * nnz * max(1, hi.bit_length()) * 2
        if dp_cost <= matrix_cost:
            return self.count_dp(lo, hi)
        return self.count_matrix(lo, hi)

    def ways_table(self, max_len):
        """Bảng ``ways[k][q]`` = số xâu độ dài đúng ``k`` được chấp nhận từ ``q``."""
        if isinstance(max_len, bool) or not isinstance(max_len, int) or max_len < 0:
            raise ValueError("max_len phải là số nguyên không âm")
        cache = self._ways_cache
        while len(cache) <= max_len:
            prev = cache[-1]
            cur = [0] * self.num_states
            for q, row in enumerate(self.rows):
                s = 0
                for t, w in row:
                    s += w * prev[t]
                cur[q] = s
            cache.append(cur)
        return cache

    def sample(self, lo, hi, rng=None):
        """Lấy mẫu đều một xâu chấp nhận có độ dài trong ``lo..hi``."""
        _validate_range(lo, hi)
        ways = self.ways_table(hi)
        counts = [(n, ways[n][self.start]) for n in range(lo, hi + 1)]
        total = sum(c for _, c in counts)
        if total == 0:
            raise ValueError("Không có mật khẩu nào thỏa chính sách")
        x = _randbelow(rng, total)
        chosen_n = lo
        for n, c in counts:
            if x < c:
                chosen_n = n
                break
            x -= c

        q = self.start
        last_char = None
        last_group = -1
        out = []
        for pos in range(chosen_n):
            left = chosen_n - pos - 1
            picked = False
            for action in sorted(self.trans[q]):
                weight, target = self.trans[q][action]
                cnt = ways[left][target]
                if not cnt:
                    continue
                span = weight * cnt
                if x < span:
                    if action >= self.G:
                        g = action - self.G
                        ch = last_char
                        _, x = divmod(x, cnt)
                    else:
                        g = action
                        chars = self.groups[g][1]
                        if self.r and g == last_group:
                            allowed = [c for c in chars if c != last_char]
                        else:
                            allowed = chars
                        idx, x = divmod(x, cnt)
                        ch = allowed[idx]
                    out.append(ch)
                    last_char = ch
                    last_group = g
                    q = target
                    picked = True
                    break
                x -= span
            if not picked:
                raise RuntimeError("Lỗi nội bộ khi lấy mẫu trên PolicyDFA")
        return "".join(out)
