"""Đếm mật khẩu bắt buộc đủ lớp ký tự bằng bù trừ (số nguyên lớn)."""
from itertools import combinations
from math import log2

def count_len(sigma, req, l):
    """sigma=|Σ|; req=cỡ các lớp bắt buộc (rời nhau); l=độ dài. O(2^m) số hạng."""
    if l < 0 or any(c <= 0 for c in req) or sum(req) > sigma:
        raise ValueError("Tham số không hợp lệ")
    return sum((-1) ** k * (sigma - sum(J)) ** l
               for k in range(len(req) + 1) for J in combinations(req, k))

def count_policy(sigma, req, lo, hi):
    if not 0 <= lo <= hi <= 128:
        raise ValueError("Cần 0 ≤ tối thiểu ≤ tối đa ≤ 128")
    return sum(count_len(sigma, req, l) for l in range(lo, hi + 1))

def entropy(n):
    """Bit, giả thiết chọn đều; None nếu không có mật khẩu nào."""
    return log2(n) if n > 0 else None
