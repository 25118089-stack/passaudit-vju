"""Đếm/sinh bằng ô-tô-mát (lớp bắt buộc, lặp tối đa r, cấm chuỗi con), đếm mẫu mở khóa."""
from core.dfa import DEFAULT_CLASSES, PolicyDFA

CLASSES = list(DEFAULT_CLASSES)
ALPHA = "".join(CLASSES)  # 95 ký tự


def _normalize_ban_inputs(ban, bans):
    """Chuẩn hóa ``ban`` (str, tương thích ngược) và ``bans`` (list[str])."""
    items = []

    def add(value):
        if value is None:
            return
        if isinstance(value, str):
            if value:
                items.append(value)
            return
        # Cho phép truyền thẳng danh sách vào tham số ban cũ.
        if isinstance(value, (list, tuple, set, frozenset)):
            for v in value:
                add(v)
            return
        raise TypeError("Chuỗi cấm phải là str hoặc danh sách str")

    add(ban)
    add(bans)

    unique = []
    seen = set()
    for b in items:
        if len(b) > 20:
            raise ValueError("r phải từ 0–10, chuỗi cấm tối đa 20 ký tự")
        if b not in seen:
            seen.add(b)
            unique.append(b)
    return unique


class Policy:
    def __init__(self, req, r=0, ban="", classes=CLASSES, bans=None):
        if isinstance(r, bool) or not isinstance(r, int) or not 0 <= r <= 10:
            raise ValueError("r phải từ 0–10, chuỗi cấm tối đa 20 ký tự")
        self.req = list(req)
        self.r = r
        self.classes = list(classes)
        self.bans = _normalize_ban_inputs(ban, bans)
        self.dfa = PolicyDFA(self.req, r, bans=self.bans, classes=self.classes)

    def count(self, lo, hi):
        if not 0 <= lo <= hi <= 128:
            raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa ≤ 128")
        return self.dfa.count(lo, hi)

    def count_dp(self, lo, hi):
        if not 0 <= lo <= hi <= 128:
            raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa ≤ 128")
        return self.dfa.count_dp(lo, hi)

    def count_matrix(self, lo, hi):
        if not 0 <= lo <= hi <= 128:
            raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa ≤ 128")
        return self.dfa.count_matrix(lo, hi)

    def sample(self, lo, hi, rng=None):
        if not 0 <= lo <= hi <= 128:
            raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa ≤ 128")
        return self.dfa.sample(lo, hi, rng=rng)


def patterns():
    """Số mẫu mở khóa độ dài 1..9."""
    def ok(used, a, b):
        r, c = a // 3 + b // 3, a % 3 + b % 3
        return r % 2 or c % 2 or used >> (r // 2 * 3 + c // 2) & 1
    layer, res = {(1 << i, i): 1 for i in range(9)}, []
    for _ in range(9):
        res.append(sum(layer.values()))
        nxt = {}
        for (u, a), v in layer.items():
            for b in range(9):
                if not u >> b & 1 and ok(u, a, b):
                    key = (u | 1 << b, b)
                    nxt[key] = nxt.get(key, 0) + v
        layer = nxt
    return res
