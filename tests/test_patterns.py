"""Kiểm thử thống kê mẫu mở khóa Android và mã PIN có ràng buộc."""
import itertools
import math
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.advanced import patterns  # noqa: E402
from core.patterns import (  # noqa: E402
    count_pins,
    unlock_pattern_brute_check,
    unlock_pattern_counts,
)


def _brute_pins(length, *, no_repeat=False, no_adj_repeat=False, no_sequential=False, ban_years=False):
    count = 0
    for digits in itertools.product("0123456789", repeat=length):
        pin = "".join(digits)
        if no_repeat and len(set(pin)) != length:
            continue
        if no_adj_repeat and any(a == b for a, b in zip(pin, pin[1:])):
            continue
        if no_sequential and any(abs(int(a) - int(b)) == 1 for a, b in zip(pin, pin[1:])):
            continue
        if ban_years and any(1900 <= int(pin[i:i + 4]) <= 2099 for i in range(length - 3)):
            continue
        count += 1
    return count


def test_unlock_pattern_known_distribution_and_entropy():
    result = unlock_pattern_counts()
    assert result["by_length"] == [9, 56, 320, 1624, 7152, 26016, 72912, 140704, 140704]
    assert result["total_4_to_9"] == sum(result["by_length"][3:]) == 389112
    assert result["entropy_by_length"][0] == pytest.approx(math.log2(9))
    assert result["entropy_by_length"][3] == pytest.approx(math.log2(1624))
    assert result["entropy_4_to_9"] == pytest.approx(math.log2(389112))


def test_unlock_pattern_dp_matches_full_dfs_and_legacy_api():
    result = unlock_pattern_counts()
    assert unlock_pattern_brute_check(max_len=9) == result["by_length"]
    assert patterns() == result["by_length"]
    assert sum(patterns()[3:]) == 389112


def test_unlock_pattern_brute_check_validation():
    with pytest.raises(ValueError):
        unlock_pattern_brute_check(0)
    with pytest.raises(ValueError):
        unlock_pattern_brute_check(10)
    with pytest.raises(TypeError):
        unlock_pattern_brute_check(2.5)


def test_pin_unconstrained_counts_entropy_and_leading_zeroes():
    result = count_pins(1, 4)
    assert result["by_length"] == {1: 10, 2: 100, 3: 1000, 4: 10000}
    assert result["total"] == 11110
    assert result["unrestricted_total"] == 11110
    assert result["entropy_loss_bits"] == pytest.approx(0.0)
    assert result["entropy_bits"] == pytest.approx(math.log2(11110))


def test_pin_max_length_128_no_overflow_and_fast():
    unrestricted = count_pins(1, 128)
    expected_unrestricted = sum(10**length for length in range(1, 129))
    assert unrestricted["total"] == expected_unrestricted
    assert unrestricted["entropy_loss_bits"] == pytest.approx(0.0)
    assert math.isfinite(unrestricted["entropy_bits"])

    start = time.perf_counter()
    year_banned = count_pins(4, 128, ban_years=True)
    elapsed = time.perf_counter() - start
    assert elapsed < 2.0, f"count_pins(..., ban_years=True) mất {elapsed:.3f}s"
    assert year_banned["total"] < year_banned["unrestricted_total"]
    assert year_banned["entropy_loss_bits"] > 0
    assert math.isfinite(year_banned["entropy_bits"])

    no_repeat = count_pins(1, 128, no_repeat=True)
    assert no_repeat["total"] == sum(
        no_repeat["by_length"][length] for length in range(1, 11)
    )
    assert no_repeat["by_length"][11] == 0
    assert no_repeat["by_length"][128] == 0


def test_pin_no_repeat_constraint():
    result = count_pins(4, 4, no_repeat=True)
    assert result["by_length"][4] == 10 * 9 * 8 * 7 == 5040
    assert result["total"] == _brute_pins(4, no_repeat=True)
    assert result["entropy_loss_bits"] > 0
    assert count_pins(11, 12, no_repeat=True)["total"] == 0


def test_pin_no_adjacent_repeat_constraint():
    result = count_pins(2, 4, no_adj_repeat=True)
    assert result["by_length"] == {2: 90, 3: 810, 4: 7290}
    assert all(result["by_length"][n] == _brute_pins(n, no_adj_repeat=True) for n in range(2, 5))


def test_pin_no_sequential_constraint():
    result = count_pins(2, 4, no_sequential=True)
    assert result["by_length"][2] == 82
    assert all(result["by_length"][n] == _brute_pins(n, no_sequential=True) for n in range(2, 5))


def test_pin_ban_years_constraint():
    result = count_pins(4, 5, ban_years=True)
    assert result["by_length"][4] == 9800
    assert all(result["by_length"][n] == _brute_pins(n, ban_years=True) for n in (4, 5))


def test_pin_constraints_combine_and_monotonically_reduce_count():
    baseline = count_pins(1, 6)["total"]
    constrained = count_pins(
        1, 6, no_repeat=True, no_adj_repeat=True, no_sequential=True, ban_years=True
    )
    assert constrained["total"] == sum(
        _brute_pins(
            length,
            no_repeat=True,
            no_adj_repeat=True,
            no_sequential=True,
            ban_years=True,
        )
        for length in range(1, 7)
    )
    assert constrained["total"] <= baseline
    assert constrained["entropy_bits"] < math.log2(baseline)
    assert constrained["entropy_loss_bits"] > 0


def test_pin_input_validation():
    with pytest.raises(ValueError):
        count_pins(0, 4)
    with pytest.raises(ValueError):
        count_pins(5, 4)
    with pytest.raises(ValueError):
        count_pins(1, 129)
    with pytest.raises(TypeError):
        count_pins(True, 4)
    with pytest.raises(TypeError):
        count_pins(1, 4, no_repeat=1)
