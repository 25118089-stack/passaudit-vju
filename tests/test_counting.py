"""Unit test cho lõi đếm & bù trừ M1 (F1, T1, R6)."""
import math
import sys
import time
from itertools import product
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.counting import (  # noqa: E402
    CountStep,
    CountSteps,
    _format_big_sci,
    count_len,
    count_len_steps,
    count_policy,
    entropy,
    entropy_big,
    format_duration,
    policy_reduction,
)


def brute(sigma, req, length):
    """Đếm vét bừa các xâu thỏa đủ lớp (chỉ dùng cho sigma, length nhỏ)."""
    classes, start = [], 0
    for c in req:
        classes.append(set(range(start, start + c)))
        start += c
    return sum(
        all(C.intersection(w) for C in classes)
        for w in product(range(sigma), repeat=length)
    )


def test_count_len_steps_example_terms_and_total():
    steps = count_len_steps(3, [2, 1], 3)
    assert isinstance(steps, CountSteps)
    assert isinstance(steps, list)
    assert len(steps) == 3  # k = 0, 1, 2
    assert [s["k"] for s in steps] == [0, 1, 2]
    assert [s["sign"] for s in steps] == [1, -1, 1]

    # k = 0: 3^3 = 27
    assert steps[0]["subtotal"] == 27
    assert len(steps[0]["terms"]) == 1
    assert steps[0]["terms"][0]["base"] == 3
    assert steps[0]["terms"][0]["value"] == 27

    # k = 1: -(3-2)^3 - (3-1)^3 = -1 - 8 = -9
    assert [t["value"] for t in steps[1]["terms"]] == [-1, -8]
    assert [t["excluded"] for t in steps[1]["terms"]] == [2, 1]
    assert steps[1]["subtotal"] == -9

    # k = 2: (3-2-1)^3 = 0
    assert steps[2]["subtotal"] == 0
    assert steps[2]["terms"][0]["indices"] == (0, 1)

    # Tổng cuối khớp count_len và sum(steps)
    assert steps.total == 18
    assert steps["total"] == 18
    assert sum(steps) == 18
    assert sum(s["subtotal"] for s in steps) == 18
    assert sum(count_len_steps(3, [2, 1], 3)) == count_len(3, [2, 1], 3)
    assert all(isinstance(s, CountStep) for s in steps)

    d = steps.as_dict()
    assert d["total"] == 18
    assert d["feasible"] is True
    assert d["explanation"] == ""
    assert len(d["steps"]) == 3


def test_count_len_steps_general_identity_small():
    # Đối chiếu vét cạn trên các bộ nhỏ
    for sigma in range(1, 5):
        for req in ([], [1], [2], [1, 1], [2, 1], [1, 1, 1]):
            if sum(req) > sigma:
                continue
            for length in range(0, 5):
                steps = count_len_steps(sigma, req, length)
                assert steps.total == sum(steps)
                assert steps.total == count_len(sigma, req, length)
                assert steps.total == brute(sigma, req, length)
                if length < len(req):
                    assert steps.feasible is False
                    assert steps.total == 0
                    assert "Không khả thi" in steps.explanation
                else:
                    assert steps.feasible is True


def test_count_len_infeasible_m_greater_than_l():
    # m = 4 lớp, l = 2 -> không thể có đủ 4 lớp trong xâu dài 2
    req = [26, 26, 10, 32]
    assert count_len(94, req, 2) == 0
    steps = count_len_steps(94, req, 2)
    assert steps.feasible is False
    assert steps.total == 0
    assert sum(steps) == 0
    assert "4 lớp" in steps.explanation and "dài 2" in steps.explanation

    # m = 1, l = 0 cũng không khả thi
    assert count_len(10, [3], 0) == 0
    assert count_len_steps(10, [3], 0).feasible is False


def test_policy_reduction_single_length():
    r = policy_reduction(3, [2, 1], 3)
    assert r["unrestricted"] == 27
    assert r["restricted"] == 18
    assert r["lost"] == 9
    assert r["ratio"] == pytest.approx(9 / 27)
    assert r["entropy_loss_bits"] == pytest.approx(math.log2(27) - math.log2(18))

    r2 = policy_reduction(3, [2, 1], 2)
    assert (r2["unrestricted"], r2["restricted"], r2["lost"]) == (9, 4, 5)
    assert r2["ratio"] == pytest.approx(5 / 9)


def test_policy_reduction_range_lo_hi():
    r = policy_reduction(3, [2, 1], 2, 3)
    assert r["unrestricted"] == 9 + 27
    assert r["restricted"] == 4 + 18
    assert r["lost"] == 36 - 22
    assert r["ratio"] == pytest.approx(14 / 36)
    assert r["entropy_loss_bits"] == pytest.approx(math.log2(36) - math.log2(22))

    # Khoảng chỉ chứa độ dài không khả thi
    r0 = policy_reduction(3, [2, 1], 0, 1)
    assert r0["unrestricted"] == 1 + 3
    assert r0["restricted"] == 0
    assert r0["lost"] == 4
    assert r0["ratio"] == 1.0
    assert r0["entropy_loss_bits"] is None


def test_policy_reduction_no_requirements_and_empty():
    r = policy_reduction(10, [], 4)
    assert r["unrestricted"] == 10 ** 4
    assert r["restricted"] == 10 ** 4
    assert r["lost"] == 0
    assert r["ratio"] == 0.0
    assert r["entropy_loss_bits"] == pytest.approx(0.0)

    # l = 0, có lớp bắt buộc -> N(0) = 0
    r0 = policy_reduction(10, [3], 0)
    assert r0["unrestricted"] == 1
    assert r0["restricted"] == 0
    assert r0["lost"] == 1
    assert r0["ratio"] == 1.0
    assert r0["entropy_loss_bits"] is None


def test_policy_reduction_validation():
    with pytest.raises(ValueError):
        count_len(3, [4], 2)
    with pytest.raises(ValueError):
        count_len(3, [0], 2)
    with pytest.raises(ValueError):
        count_len(3, [], -1)
    with pytest.raises(ValueError):
        count_len(-1, [], 2)
    with pytest.raises(ValueError):
        count_policy(3, [2], 5, 4)
    with pytest.raises(ValueError):
        count_policy(3, [2], 0, 129)
    with pytest.raises(ValueError):
        policy_reduction(3, [2], -1)
    with pytest.raises(ValueError):
        policy_reduction(3, [2], 0, 129)
    with pytest.raises(ValueError):
        policy_reduction(3, [2], 4, 3)
    with pytest.raises(ValueError):
        policy_reduction(3, [4], 3)


def test_count_policy_lo_to_128_under_one_second():
    t0 = time.perf_counter()
    total = count_policy(94, [26, 26, 10, 32], 0, 128)
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.0, f"count_policy(0..128) mất {elapsed:.3f}s"
    assert total > 0
    # Tính theo từng độ dài cũng phải khớp và cũng phải chạy dưới 1 giây
    t1 = time.perf_counter()
    r = policy_reduction(94, [26, 26, 10, 32], 0, 128)
    elapsed_policy = time.perf_counter() - t1
    assert elapsed_policy < 1.0, f"policy_reduction(0..128) mất {elapsed_policy:.3f}s"
    assert r["restricted"] == total
    assert r["unrestricted"] == sum(94 ** l for l in range(129))
    assert r["lost"] == r["unrestricted"] - total


def test_policy_reduction_large_sigma_no_overflow():
    r = policy_reduction(1000, [200, 200], 128)
    assert r["unrestricted"] == 1000 ** 128
    assert r["restricted"] == count_len(1000, [200, 200], 128)
    assert r["lost"] == r["unrestricted"] - r["restricted"]
    assert 0.0 <= r["ratio"] <= 1.0
    assert r["ratio"] > 0.0
    assert r["entropy_loss_bits"] is not None


def test_entropy_big_safe_for_huge_integers():
    assert entropy(0) is None
    assert entropy(-5) is None
    assert entropy_big(0) is None
    assert entropy_big(-1) is None
    assert entropy_big(1) == 0.0
    assert entropy_big(2 ** 2000) == pytest.approx(2000.0, abs=1e-9)
    huge = 10 ** 400
    assert entropy_big(huge) == pytest.approx(400 * math.log2(10), abs=1e-9)
    huge2 = 10 ** 5000
    assert entropy_big(huge2) == pytest.approx(5000 * math.log2(10), abs=1e-9)
    assert entropy(huge2) == entropy_big(huge2)
    # Sát lũy thừa 2, kiểm tra sai số tương đối nhỏ
    n = 2 ** 1000 + 12345
    assert abs(entropy_big(n) - 1000.0) < 1e-9


def test_format_duration_small_units():
    assert format_duration(0) == "0 giây"
    assert format_duration(59) == "59 giây"
    assert format_duration(60) == "1 phút"
    assert format_duration(90) == "1.5 phút"
    assert format_duration(3600) == "1 giờ"
    assert format_duration(86_400) == "1 ngày"
    assert format_duration(31_536_000) == "1 năm"
    assert format_duration(1.5) == "1.5 giây"
    assert "giờ" in format_duration(7200.0)


def test_format_big_sci_rounding_to_ten_rolls_over():
    # 10**393 - 10**380 ≈ 9.999×10^392: làm tròn 2 chữ số thập phân sẽ thành
    # 10.00×10^392, phải cuộn lên 1.00×10^393 thay vì in "10.00×10^...".
    for n in (10 ** 393 - 10 ** 380, 10 ** 393 - 10 ** 381, 10 ** 30 - 1):
        out = _format_big_sci(n)
        assert "10.00×10^" not in out
        mant, exp = out.split("×10^")
        assert 1.0 <= float(mant) < 10.0
        assert len(exp) > 0 and exp.lstrip("-").isdigit()


def test_format_duration_tiny_positive_float():
    out = format_duration(1e-6)
    assert out != "0 giây"
    assert out == "< 0.0001 giây"
    assert format_duration(1e-12) == "< 0.0001 giây"
    # 0 thực sự vẫn định dạng là 0 giây
    assert format_duration(0.0) == "0 giây"


def test_format_duration_huge_integer_no_overflow():
    out = format_duration(10 ** 400)
    assert isinstance(out, str)
    assert out.endswith(" năm")
    assert "×10^" in out
    # 10**400 / 31_536_000 ~ 3.17e392
    mant, exp = out[:-4].split("×10^")
    assert float(mant) == pytest.approx(3.17, abs=0.05)
    assert int(exp) == 392

    out2 = format_duration(2 ** 2000)
    assert out2.endswith(" năm") and "×10^" in out2

    # Số nằm ngay dưới ngưỡng lớn vẫn định dạng được
    assert format_duration(10 ** 14).endswith(" năm")


def test_count_step_and_count_steps_numeric_and_mapping_protocols():
    step = CountStep(k=0, subtotal=7)
    assert step.subtotal == 7
    assert step + 3 == 10
    assert 3 + step == 10
    assert int(step) == 7

    steps = CountSteps([step], total=7, feasible=False, explanation="test")
    assert steps["steps"] == [step]
    assert steps["feasible"] is False
    assert steps["explanation"] == "test"
    with pytest.raises(KeyError):
        _ = steps["missing"]


def test_policy_reduction_keyword_and_zero_unrestricted_edges():
    assert policy_reduction(3, [1], lo=2, hi=2) == policy_reduction(3, [1], 2, 2)
    with pytest.raises(TypeError):
        policy_reduction(3, [], l=1, lo=1)
    with pytest.raises(TypeError):
        policy_reduction(3, [])

    empty_alphabet = policy_reduction(0, [], 1)
    assert empty_alphabet["unrestricted"] == 0
    assert empty_alphabet["restricted"] == 0
    assert empty_alphabet["ratio"] == 0.0
    assert empty_alphabet["entropy_loss_bits"] == 0.0


def test_policy_reduction_extremely_small_positive_ratio():
    # The lost count is positive but too small to survive the shared 53-bit
    # shift used by the overflow-safe ratio calculation.
    result = policy_reduction(10**100, [1], 128)
    assert result["lost"] > 0
    assert result["ratio"] > 0.0


def test_counting_private_format_helpers_cover_small_and_float_units():
    from core.counting import _format_small, _format_big_sci

    assert _format_small(0) == "0"
    assert _format_small(0.125) == "0.125"
    assert _format_small(12.0) == "12"
    assert _format_big_sci(0) == "0"
    assert _format_big_sci(1234) == "1234"
    assert format_duration(60.0) == "1 phút"
    assert format_duration(3600.0) == "1 giờ"
    assert format_duration(86_400.0) == "1 ngày"
    assert format_duration(31_536_000.0) == "1 năm"


def test_format_duration_errors():
    with pytest.raises(ValueError):
        format_duration(-1)
    with pytest.raises(ValueError):
        format_duration(-0.5)
    with pytest.raises(ValueError):
        format_duration(float("inf"))
    with pytest.raises(ValueError):
        format_duration(float("nan"))
    with pytest.raises(TypeError):
        format_duration("10")
    with pytest.raises(TypeError):
        format_duration(True)
