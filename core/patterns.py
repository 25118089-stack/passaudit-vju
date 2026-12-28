"""Thống kê mẫu mở khóa Android 3×3 và mã PIN có ràng buộc.

Mẫu lưới tuân theo quy tắc Android: một nút chỉ được chọn khi chưa dùng, và
nếu đoạn thẳng đi qua một nút lưới ở chính giữa thì nút giữa phải được dùng
trước đó. Chỉ đếm các chuỗi nút (không tính hình dạng/đường vẽ trùng lặp).
"""
from __future__ import annotations

from collections import defaultdict

from core.counting import entropy_big

__all__ = [
    "unlock_pattern_counts",
    "unlock_pattern_brute_check",
    "count_pins",
]


def _can_move(used_mask: int, start: int, end: int) -> bool:
    """Kiểm tra nước đi theo ràng buộc nút trung gian của lưới 3×3."""
    row_sum = start // 3 + end // 3
    col_sum = start % 3 + end % 3
    if row_sum % 2 or col_sum % 2:
        return True
    middle = (row_sum // 2) * 3 + col_sum // 2
    return bool(used_mask & (1 << middle))


def _pattern_result(by_length: list[int]) -> dict:
    total = sum(by_length[3:])
    entropy_by_length = [entropy_big(count) for count in by_length]
    return {
        # Index 0 ứng với độ dài 1, giống list trả về bởi patterns() cũ.
        "by_length": list(by_length),
        "entropy_by_length": entropy_by_length,
        "total_4_to_9": total,
        "entropy_4_to_9": entropy_big(total),
    }


def unlock_pattern_counts() -> dict:
    """Đếm chính xác số mẫu hợp lệ độ dài 1..9 bằng QHĐ.

    ``by_length[i - 1]`` và ``entropy_by_length[i - 1]`` tương ứng độ dài i.
    Entropy là log2 của số mẫu ở độ dài đó; entropy tổng 4..9 là log2 của
    tổng số mẫu trong toàn dải, không phải tổng entropy các độ dài.
    """
    layer = {(1 << node, node): 1 for node in range(9)}
    by_length: list[int] = []

    for length in range(1, 10):
        by_length.append(sum(layer.values()))
        if length == 9:
            break
        next_layer: dict[tuple[int, int], int] = defaultdict(int)
        for (used_mask, last_node), ways in layer.items():
            for node in range(9):
                bit = 1 << node
                if not used_mask & bit and _can_move(used_mask, last_node, node):
                    next_layer[(used_mask | bit, node)] += ways
        layer = next_layer

    return _pattern_result(by_length)


def unlock_pattern_brute_check(max_len: int = 9) -> list[int]:
    """Đếm bằng DFS vét cạn, dùng làm đối chứng độc lập cho QHĐ.

    Trả về list có ``max_len`` phần tử; index 0 là độ dài 1. Mỗi nút cuối
    được cộng đúng một lần khi DFS chạm độ dài tương ứng.
    """
    if isinstance(max_len, bool) or not isinstance(max_len, int):
        raise TypeError("max_len phải là số nguyên")
    if not 1 <= max_len <= 9:
        raise ValueError("max_len phải nằm trong khoảng 1..9")

    counts = [0] * max_len

    def visit(used_mask: int, last_node: int, length: int) -> None:
        counts[length - 1] += 1
        if length == max_len:
            return
        for node in range(9):
            bit = 1 << node
            if not used_mask & bit and _can_move(used_mask, last_node, node):
                visit(used_mask | bit, node, length + 1)

    for node in range(9):
        visit(1 << node, node, 1)
    return counts


def _validate_pin_lengths(min_len: int, max_len: int) -> None:
    if any(isinstance(value, bool) or not isinstance(value, int) for value in (min_len, max_len)):
        raise TypeError("min_len và max_len phải là số nguyên")
    if not 1 <= min_len <= max_len <= 128:
        raise ValueError("Cần 1 ≤ min_len ≤ max_len ≤ 128")


def count_pins(
    min_len: int,
    max_len: int,
    no_repeat: bool = False,
    no_adj_repeat: bool = False,
    no_sequential: bool = False,
    ban_years: bool = False,
) -> dict:
    """Đếm PIN thập phân theo độ dài và các ràng buộc tùy chọn.

    PIN được xem là chuỗi chữ số nên số 0 ở đầu được giữ. ``no_adj_repeat``
    cấm hai chữ số kề nhau giống nhau; ``no_sequential`` cấm hai chữ số kề
    nhau có hiệu tuyệt đối 1 (ví dụ 12 và 43). ``ban_years`` loại mọi PIN có
    cửa sổ 4 chữ số thuộc [1900, 2099].

    Kết quả gồm số đếm chính xác dạng int (không tràn), entropy cho từng độ
    dài và toàn dải, cùng entropy giảm so với mọi PIN không ràng buộc trong
    cùng dải.
    """
    _validate_pin_lengths(min_len, max_len)
    for name, value in (
        ("no_repeat", no_repeat),
        ("no_adj_repeat", no_adj_repeat),
        ("no_sequential", no_sequential),
        ("ban_years", ban_years),
    ):
        if not isinstance(value, bool):
            raise TypeError(f"{name} phải là bool")

    # State: (digits-used mask, previous digit, last-at-most-3-digit suffix).
    # Suffix dùng để kiểm tra năm mà không phải lưu toàn bộ PIN.
    by_length: dict[int, int] = {}
    if ban_years and not no_repeat and not no_adj_repeat and not no_sequential:
        suffix_counts = [0] * 1000
        for digit in range(10):
            suffix_counts[digit] = 1

        for length in range(1, max_len + 1):
            if length >= min_len:
                by_length[length] = sum(suffix_counts)
            if length == max_len:
                break

            next_length = length + 1
            next_suffix_counts = [0] * 1000
            for suffix in range(1000):
                prefix = suffix // 10
                ways = sum(suffix_counts[hundreds * 100 + prefix] for hundreds in range(10))
                if next_length >= 4:
                    if 90 <= prefix <= 99:
                        ways -= suffix_counts[100 + prefix]
                    elif prefix <= 9:
                        ways -= suffix_counts[200 + prefix]
                next_suffix_counts[suffix] = ways
            suffix_counts = next_suffix_counts
    else:
        states: dict[tuple[int, int, int], int] = {(0, -1, 0): 1}
        for length in range(1, max_len + 1):
            next_states: dict[tuple[int, int, int], int] = defaultdict(int)
            for (used_mask, previous, suffix), ways in states.items():
                for digit in range(10):
                    bit = 1 << digit
                    if no_repeat and used_mask & bit:
                        continue
                    if no_adj_repeat and digit == previous:
                        continue
                    if no_sequential and previous >= 0 and abs(digit - previous) == 1:
                        continue
                    if ban_years and length >= 4 and 1900 <= suffix * 10 + digit <= 2099:
                        continue

                    next_mask = used_mask | bit if no_repeat else 0
                    next_suffix = (suffix * 10 + digit) % 1000 if ban_years else 0
                    next_previous = digit if (no_adj_repeat or no_sequential) else -1
                    next_states[(next_mask, next_previous, next_suffix)] += ways
            states = next_states
            if length >= min_len:
                by_length[length] = sum(states.values())

    total = sum(by_length.values())
    unrestricted_total = sum(10 ** length for length in range(min_len, max_len + 1))
    entropy_bits = entropy_big(total)
    unrestricted_entropy_bits = entropy_big(unrestricted_total)
    entropy_loss_bits = (
        unrestricted_entropy_bits - entropy_bits if entropy_bits is not None else None
    )
    entropy_by_length = {length: entropy_big(count) for length, count in by_length.items()}

    return {
        "by_length": by_length,
        "entropy_by_length": entropy_by_length,
        "total": total,
        "entropy_bits": entropy_bits,
        "unrestricted_total": unrestricted_total,
        "unrestricted_entropy_bits": unrestricted_entropy_bits,
        "entropy_loss_bits": entropy_loss_bits,
    }
