"""Đếm/sinh bằng ô-tô-mát (lớp bắt buộc, lặp tối đa r, cấm chuỗi con), đếm mẫu mở khóa."""
import secrets, string
from functools import lru_cache

CLASSES = [string.ascii_lowercase, string.ascii_uppercase, string.digits, string.punctuation + " "]
ALPHA = "".join(CLASSES)  # 95 ký tự

class Policy:
    def __init__(self, req, r=0, ban="", classes=CLASSES):
        if not 0 <= r <= 10 or len(ban) > 20:
            raise ValueError("r phải từ 0–10, chuỗi cấm tối đa 20 ký tự")
        need = sum(1 << i for i in req)
        # ký tự trong chuỗi cấm xét riêng; các ký tự còn lại cùng lớp là tương đương
        groups = [(i, c) for i, cl in enumerate(classes) for c in cl if c in ban]
        groups += [(i, "".join(c for c in cl if c not in ban)) for i, cl in enumerate(classes)]
        groups = [g for g in groups if g[1]]

        def step(k, c):
            s = ban[:k] + c
            return next(j for j in range(min(len(s), len(ban)), -1, -1) if s.endswith(ban[:j]))

        @lru_cache(None)
        def edges(mask, k, last, run):
            out = []
            for g, (i, chars) in enumerate(groups):
                nk = step(k, chars[0]) if ban else 0
                if ban and nk == len(ban):
                    continue
                m = mask | 1 << i
                if not r:
                    out.append((len(chars), chars, (m, nk, -1, 0)))
                    continue
                if g == last:
                    if run < r:  # lặp đúng ký tự vừa chọn
                        out.append((1, None, (m, nk, g, run + 1)))
                    rest = len(chars) - 1
                else:
                    rest = len(chars)
                if rest:
                    out.append((rest, chars, (m, nk, g, 1)))
            return out

        @lru_cache(None)
        def ways(state, n):
            if n == 0:
                return int(state[0] & need == need)
            return sum(w * ways(t, n - 1) for w, _, t in edges(*state))
        self.edges, self.ways, self.start = edges, ways, (0, 0, -1, 0)

    def count(self, lo, hi):
        if not 0 <= lo <= hi <= 128:
            raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa ≤ 128")
        return sum(self.ways(self.start, n) for n in range(lo, hi + 1))

    def sample(self, lo, hi):
        total = self.count(lo, hi)
        if not total:
            raise ValueError("Không có mật khẩu nào thỏa chính sách")
        x = secrets.randbelow(total)
        for n in range(lo, hi + 1):
            c = self.ways(self.start, n)
            if x < c:
                break
            x -= c
        state, out = self.start, ""
        for left in range(n, 0, -1):
            for w, chars, t in self.edges(*state):
                c = self.ways(t, left - 1)
                if x < w * c:
                    q, x = divmod(x, c)
                    if chars is None:
                        out += out[-1]
                    else:
                        pool = chars.replace(out[-1], "") if w < len(chars) else chars
                        out += pool[q]
                    state = t
                    break
                x -= w * c
        return out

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
