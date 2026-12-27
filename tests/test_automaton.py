"""Unit test cho M2: Aho–Corasick, DFA tích, Hopcroft và lũy thừa ma trận."""
import random
import re
import sys
import time
from itertools import product
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.advanced import Policy, patterns  # noqa: E402
from core.aho_corasick import AhoCorasick  # noqa: E402
from core.dfa import PolicyDFA, _hopcroft_minimize, _randbelow, mat_mul, mat_pow  # noqa: E402


def naive_contains(patterns_list, text):
    return any(p in text for p in patterns_list)


def brute_count(classes, req, r, bans, length):
    """Đếm vét cạn các xâu độ dài đúng ``length`` thỏa mọi ràng buộc."""
    alphabet = "".join(classes)
    total = 0
    for tup in product(alphabet, repeat=length):
        w = "".join(tup)
        if any(not any(ch in classes[i] for ch in w) for i in req):
            continue
        if any(b in w for b in bans if b):
            continue
        if r:
            run = 1
            bad = False
            for i in range(1, length):
                if w[i] == w[i - 1]:
                    run += 1
                    if run > r:
                        bad = True
                        break
                else:
                    run = 1
            if bad:
                continue
        total += 1
    return total


def valid_word(classes, req, r, bans, w):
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


# ---------------------------------------------------------------------------
# Aho–Corasick
# ---------------------------------------------------------------------------

def test_aho_corasick_edge_cases():
    # Danh sách rỗng: không cấm gì.
    empty = AhoCorasick([])
    assert empty.num_states == 1
    assert empty.accepts("")
    assert empty.accepts("bất kỳ")
    assert not empty.contains("abc")

    # Mẫu rỗng khớp mọi xâu (kể cả xâu rỗng).
    has_empty = AhoCorasick(["", "ab"])
    for text in ("", "a", "ab", "xyz"):
        assert has_empty.contains(text)
        assert not has_empty.accepts(text)
    assert has_empty.is_forbidden(0)

    # Chuỗi trùng, tiền tố, chuỗi con và ký tự ngoài bảng chữ cái mặc định.
    pats = ["aa", "ab", "ba", "aa", "a", "bc", "xyz", "đắng", "ắ"]
    ac = AhoCorasick(pats)
    texts = [
        "", "a", "b", "aa", "ab", "ba", "bb", "cab", "abc", "xbc",
        "xyz", "wxyz", "đắng", "tiếng đắng", "ắ", "bắ", "αβγ", "🙂a",
    ]
    for text in texts:
        assert ac.contains(text) is naive_contains(pats, text), text
        assert ac.accepts(text) is (not naive_contains(pats, text)), text

    # advance trả None đúng lúc vừa khớp mẫu.
    ac2 = AhoCorasick(["ab", "bc"])
    s = 0
    assert ac2.advance(s, "x") == 0
    s = ac2.advance(0, "c")  # trạng thái tiền tố "c" của "bc"
    assert s is not None and ac2.step(0, "a") != 0
    assert ac2.advance(0, "a") is not None
    s = ac2.advance(0, "a")
    assert ac2.advance(s, "b") is None
    # Ký tự ngoài alphabet của mẫu luôn quay về gốc.
    s = ac2.advance(0, "a")
    assert ac2.advance(s, "🙂") == 0

    # Mẫu chứa ký tự không có trong bảng chữ cái của Policy: không bao giờ khớp
    # nếu ký tự đó không thể nhập, nhưng AC vẫn xử lý đúng khi gọi trực tiếp.
    ac3 = AhoCorasick(["αβ"])
    assert ac3.contains("xαβy")
    assert not ac3.contains("αxβ")


def test_aho_corasick_string_input_and_type_validation():
    single = AhoCorasick("aba")
    assert single.patterns == ("aba",)
    assert single.contains("xxabaxx")
    with pytest.raises(TypeError):
        AhoCorasick(["valid", None])


def test_aho_step_matches_contains_from_root():
    pats = ["he", "she", "his", "hers", "aa", "ab", "ba"]
    ac = AhoCorasick(pats)
    for text in ("", "he", "she", "his", "hers", "ushers", "aaab", "baba", "zzz"):
        state = 0
        hit = False
        for ch in text:
            state = ac.step(state, ch)
            if ac.is_forbidden(state):
                hit = True
                break
        assert hit is naive_contains(pats, text), text


# ---------------------------------------------------------------------------
# Gộp ký tự tương đương + DFA tích
# ---------------------------------------------------------------------------

def test_equivalent_char_grouping_and_weights():
    classes = ["abcd", "12"]
    bans = ["ab", "1"]
    dfa = PolicyDFA([], 0, bans, classes)
    # a, b (thuộc mẫu cấm) tách riêng; c, d còn lại gộp chung;
    # 1 tách riêng; 2 gộp chung.
    summary = [(cls, len(chars)) for cls, chars in dfa.groups]
    assert summary == [(0, 1), (0, 1), (0, 2), (1, 1), (1, 1)]
    assert len(dfa.char_to_group) == 6
    group_chars = [set(chars) for _, chars in dfa.groups]
    assert {"c", "d"} in group_chars
    assert {"a"} in group_chars and {"b"} in group_chars
    assert {"1"} in group_chars and {"2"} in group_chars
    # Tổng trọng số các cạnh từ trạng thái đầu = |Σ| trừ ký tự bị cấm ngay
    # ('1' trong mẫu cấm), nên còn 6 - 1 = 5.
    assert sum(w for _, w in dfa.rows[dfa.start]) == 5

    # Với r > 0: trạng thái sau khi chọn 'c' trong nhóm {c,d} phải có cạnh lặp
    # đúng ký tự cũ trọng số 1 và cạnh đổi ký tự trong nhóm trọng số 1.
    dfa_r = PolicyDFA([], 1, bans, classes)
    # Từ trạng thái đầu chọn S_{group {c,d}} (trọng số 2) rồi xem các cạnh tiếp.
    c_group = next(i for i, (_, chars) in enumerate(dfa_r.groups) if set(chars) == {"c", "d"})
    start_group_ids = dfa_r.char_to_group
    target = None
    for action, (weight, t) in dfa_r.trans[dfa_r.start].items():
        if action == c_group and weight == 2:
            target = t
            break
    assert target is not None
    # Hành động đổi ký tự khác trong cùng nhóm có trọng số len-1 = 1.
    assert dfa_r.trans[target][c_group] == (1, target)
    # Hành động lặp đúng ký tự cũ không được phép khi r=1 (nhóm {c,d} có 2 ký tự
    # nhưng run đã chạm 1; S_{c,d} ở trên chỉ là đổi sang ký tự khác).
    assert dfa_r.G + c_group not in dfa_r.trans[target]
    # Với Onhóm 1 ký tự {a}, trạng thái sau khi chọn 'a' không thể tự lặp vì r=1.
    a_group = start_group_ids["a"]
    for action, (weight, t) in dfa_r.trans[dfa_r.start].items():
        if action == a_group:
            assert weight == 1
            assert dfa_r.G + a_group not in dfa_r.trans[t]
            assert a_group not in dfa_r.trans[t]  # len-1 = 0
            break
    else:
        pytest.fail("Không tìm thấy nhóm ký tự 'a'")

    # r=2: nhóm {a} được lặp ký tự cũ trọng số 1 ở run=1.
    dfa_r2 = PolicyDFA([], 2, bans, classes)
    a_group = dfa_r2.char_to_group["a"]
    t1 = dfa_r2.trans[dfa_r2.start][a_group][1]
    assert dfa_r2.trans[t1][dfa_r2.G + a_group][0] == 1


# ---------------------------------------------------------------------------
# Đối chiếu vét cạn + trước/sau Hopcroft + matrix == DP
# ---------------------------------------------------------------------------

BRUTE_CASES = [
    (["abc", "12"], [], 0, []),
    (["abc", "12"], [], 1, ["aa", "ab", "ba"]),
    (["abc", "12"], [], 2, ["aa", "ab", "ba"]),
    (["abc", "12"], [], 0, ["aa", "ab", "ba", "a", "b"]),
    (["abc", "12"], [0], 2, ["aa", "ab", "ba"]),
    (["abc", "12"], [0], 2, ["aa", "ab", "ba", "1"]),
    (["abc", "12"], [0, 1], 0, ["a", "1"]),
    (["abc", "12"], [0, 1], 1, ["aa", "ab", "ba"]),
    (["abc", "12"], [0, 1], 2, ["a", "b", "c", "1", "2"]),
    (["abc", "12"], [0, 1], 2, ["ab", "bc", "22", "12"]),
    (["abc", "12"], [0], 3, ["aaa", "12"]),
    (["abc", "12"], [1], 2, ["aba", "b"]),
    (["abc", "12"], [0, 1], 1, ["a", "aa", "2"]),
]


def test_brute_force_many_bans_and_hopcroft_before_after():
    for classes, req, r, bans in BRUTE_CASES:
        p = Policy(req, r, bans=bans, classes=classes)
        dfa = p.dfa
        raw_total = 0
        for n in range(6):
            expected = brute_count(classes, req, r, bans, n)
            raw_total += expected
            assert p.count(n, n) == expected, (classes, req, r, bans, n)
            assert p.count_dp(n, n) == expected
            assert p.count_matrix(n, n) == expected
            assert dfa.count_unminimized(n, n) == expected
        assert p.count(0, 5) == raw_total
        assert p.count_dp(0, 5) == raw_total
        assert p.count_matrix(0, 5) == raw_total
        # Trước Hopcroft (DFA tích gốc) và sau Hopcroft phải luôn bằng nhau.
        for lo, hi in ((0, 0), (1, 4), (2, 5)):
            before = dfa.count_unminimized(lo, hi)
            after = dfa.count(lo, hi)
            assert before == after, (classes, req, r, bans, lo, hi)
        assert dfa.num_states <= dfa.raw_num_states


def test_hopcroft_actually_minimizes_and_preserves_counts():
    # Vài ca có trạng thái dư để Hopcroft thực sự gộp.
    reduced = 0
    for req, r, bans in [
        ([], 1, ["aa", "ab", "ba"]),
        ([0, 1], 1, ["aa", "ab", "ba"]),
        ([], 2, ["aa", "ab", "ba"]),
    ]:
        dfa = PolicyDFA(req, r, bans, ["abc", "12"])
        assert dfa.num_states <= dfa.raw_num_states
        if dfa.num_states < dfa.raw_num_states:
            reduced += 1
        for n in range(6):
            assert dfa.count(n, n) == dfa.count_unminimized(n, n)
        for lo, hi in ((0, 5), (1, 3), (2, 4)):
            assert dfa.count_dp(lo, hi) == dfa.count_unminimized(lo, hi)
            assert dfa.count_matrix(lo, hi) == dfa.count_unminimized(lo, hi)
    assert reduced >= 1


def test_brute_force_multiple_bans_aa_ab_ba():
    # Đúng ví dụ "[aa, ab, ba]" trong plan, kèm yêu cầu lớp và run.
    classes = ["abc", "12"]
    bans = ["aa", "ab", "ba"]
    for req in ([], [0], [0, 1]):
        for r in (0, 1, 2):
            p = Policy(req, r, bans=bans, classes=classes)
            dfa = p.dfa
            for n in range(6):
                expected = brute_count(classes, req, r, bans, n)
                assert p.count(n, n) == expected, (req, r, n)
                assert dfa.count_dp(n, n) == expected
                assert dfa.count_matrix(n, n) == expected
                assert dfa.count_unminimized(n, n) == expected
            assert p.count(0, 5) == sum(
                brute_count(classes, req, r, bans, n) for n in range(6)
            )
            # Mẫu thử luôn hợp lệ (nếu có mật khẩu).
            if p.count(0, 4):
                for _ in range(5):
                    w = p.sample(0, 4)
                    assert valid_word(classes, req, r, bans, w), (req, r, w)


def test_brute_force_duplicate_prefix_substring_bans():
    classes = ["abcd", "12"]
    # Trùng lặp, tiền tố của nhau, chuỗi con của nhau.
    bans = ["a", "aa", "ab", "b", "ba", "abc", "bc", "1", "12", "12"]
    for req in ([], [0], [1], [0, 1]):
        for r in (0, 2):
            p = Policy(req, r, bans=bans, classes=classes)
            for n in range(5):
                expected = brute_count(classes, req, r, bans, n)
                assert p.count(n, n) == expected, (req, r, n)
                assert p.dfa.count_matrix(n, n) == expected


def test_bans_outside_alphabet_and_unicode():
    classes = ["aăâ", "12"]
    bans = ["ă1", "â", "😀", "xyz"]
    for req in ([], [0], [0, 1]):
        for r in (0, 2):
            p = Policy(req, r, bans=bans, classes=classes)
            for n in range(5):
                expected = brute_count(classes, req, r, bans, n)
                assert p.count(n, n) == expected, (req, r, bans, n)
                assert p.dfa.count_unminimized(n, n) == expected


def test_random_small_policies_dp_matrix_raw_agree():
    rng = random.Random(20261228)
    alphabet_chars = "abcd123"
    for _ in range(40):
        k = rng.randint(1, 3)
        chars = list(alphabet_chars)
        rng.shuffle(chars)
        classes = [""] * k
        for ch in chars:
            classes[rng.randrange(k)] += ch
        classes = [c for c in classes if c]
        req = [i for i in range(len(classes)) if rng.random() < 0.5]
        r = rng.choice([0, 0, 1, 2, 3])
        bans = []
        for _ in range(rng.randint(0, 3)):
            length = rng.randint(1, 3)
            bans.append("".join(rng.choice(alphabet_chars) for _ in range(length)))
        dfa = PolicyDFA(req, r, bans, classes)
        for lo, hi in ((0, 0), (1, 1), (0, 3), (2, 4)):
            expected = sum(
                brute_count(classes, req, r, bans, n)
                for n in range(lo, hi + 1)
            )
            assert dfa.count(lo, hi) == expected
            assert dfa.count_dp(lo, hi) == expected
            assert dfa.count_matrix(lo, hi) == expected
            assert dfa.count_unminimized(lo, hi) == expected


# ---------------------------------------------------------------------------
# Ma trận: mat_mul, mat_pow và đối chiếu với DP
# ---------------------------------------------------------------------------

def test_matrix_helpers_empty_ragged_and_randbelow_paths():
    assert mat_mul([], [[1]]) == []
    assert mat_mul([[1]], []) == []
    assert mat_pow([], 0) == []
    with pytest.raises(ValueError):
        mat_pow([], 1)
    with pytest.raises(ValueError):
        mat_mul([[1], [2, 3]], [[1], [2]])

    rng = random.Random(7)
    assert 0 <= _randbelow(rng, 3) < 3
    with pytest.raises(ValueError):
        _randbelow(rng, 0)
    with pytest.raises(TypeError):
        _randbelow(object(), 3)


def test_mat_mul_and_mat_pow_known_values():
    a = [[1, 2], [3, 4]]
    b = [[5, 6], [7, 8]]
    assert mat_mul(a, b) == [[19, 22], [43, 50]]

    fib = [[1, 1], [1, 0]]
    assert mat_pow(fib, 0) == [[1, 0], [0, 1]]
    assert mat_pow(fib, 1) == fib
    assert mat_pow(fib, 10) == [[89, 55], [55, 34]]

    # Ma trận thưa và số nguyên lớn.
    sparse = [[0, 0, 5], [0, 0, 0], [2, 0, 0]]
    assert mat_pow(sparse, 2) == [[10, 0, 0], [0, 0, 0], [0, 0, 10]]
    huge = 10 ** 40 + 7
    sq = mat_pow([[huge, 0], [0, 1]], 5)
    assert sq == [[huge ** 5, 0], [0, 1]]

    # Khớp với nhân lặp.
    a3 = [[1, 1, 0], [0, 1, 1], [1, 0, 1]]
    p = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    for _ in range(7):
        p = mat_mul(p, a3)
    assert mat_pow(a3, 7) == p
    with pytest.raises(ValueError):
        mat_pow([[1, 2]], 2)
    with pytest.raises(ValueError):
        mat_pow([[1, 0], [0, 1]], -1)
    with pytest.raises(ValueError):
        mat_mul([[1, 2]], [[1, 2]])


def test_policy_dfa_matrix_equals_dp_for_ranges():
    cases = [
        (["abc", "12"], [], 0, []),
        (["abc", "12"], [0, 1], 2, ["aa", "ab", "ba"]),
        (["abc", "12"], [0], 1, ["ab", "1"]),
        (["abc", "12"], [], 2, ["aa", "ab", "ba"]),
    ]
    for classes, req, r, bans in cases:
        dfa = PolicyDFA(req, r, bans, classes)
        for lo in range(5):
            for hi in range(lo, 6):
                dp = dfa.count_dp(lo, hi)
                mt = dfa.count_matrix(lo, hi)
                auto = dfa.count(lo, hi)
                assert dp == mt == auto, (req, r, bans, lo, hi, dp, mt, auto)
                assert dfa.count(lo, hi, method="dp") == dp
                assert dfa.count(lo, hi, method="matrix") == mt

    # Khoảng dài hơn: ma trận vẫn khớp DP (DFA nhỏ).
    dfa = PolicyDFA([], 1, ["aa", "ab", "ba"], ["abc", "12"])
    for n in (10, 25, 40):
        assert dfa.count_matrix(n, n) == dfa.count_dp(n, n)
        assert dfa.count_matrix(3, n) == dfa.count_dp(3, n)


def test_policy_dfa_auto_uses_sparse_matrix_when_estimated_cheaper(monkeypatch):
    dfa = PolicyDFA([0, 1], 1, ["aa", "ab", "ba"], ["ab", "12"])
    expected = dfa.count_matrix(0, 128)
    matrix_calls = []
    matrix_count = dfa.count_matrix

    def counted_matrix(lo, hi):
        matrix_calls.append((lo, hi))
        return matrix_count(lo, hi)

    monkeypatch.setattr(dfa, "count_matrix", counted_matrix)
    monkeypatch.setattr(dfa, "count_dp", lambda *_args: pytest.fail("auto should select sparse matrix"))
    assert dfa.count(0, 128) == expected
    assert matrix_calls == [(0, 128)]


def test_policy_dfa_auto_uses_correct_result_for_long_range():
    dfa = PolicyDFA([], 0, ["aa"], ["ab"])
    # Với alphabet {"a","b"} cấm "aa": dãy Fibonacci; kiểm tra khoảng dài.
    for n in range(0, 12):
        # Số xâu độ dài n tránh "aa": F_{n+2}.
        fib = [1, 2]
        while len(fib) <= n + 1:
            fib.append(fib[-1] + fib[-2])
        assert dfa.count(n, n) == fib[n]
    # count(method="auto") và matrix/dp đồng nhất cho khoảng dài.
    assert dfa.count(0, 100) == dfa.count_dp(0, 100)
    assert dfa.count(0, 100) == dfa.count_matrix(0, 100)


# ---------------------------------------------------------------------------
# Policy: tương thích ngược + nhiều bans + kiểm tra lỗi
# ---------------------------------------------------------------------------

def test_policy_ban_string_backward_compatible_and_bans_list():
    classes = ["abc", "12"]
    for req in ([], [0], [1], [0, 1]):
        for r in (0, 1, 2):
            for ban in ("", "a", "ab", "aa1"):
                old = Policy(req, r, ban, classes)
                kw = Policy(req, r, ban=ban, classes=classes, bans=[])
                as_list = Policy(req, r, bans=[ban] if ban else [], classes=classes)
                for n in range(5):
                    expected = brute_count(classes, req, r, [ban], n)
                    assert old.count(n, n) == expected
                    assert kw.count(n, n) == expected
                    assert as_list.count(n, n) == expected

    p = Policy([0, 1], 2, ban="aa", bans=["ab", "ba", "aa", ""], classes=classes)
    assert p.bans == ["aa", "ab", "ba"]
    exact = Policy([0, 1], 2, bans=["aa", "ab", "ba"], classes=classes)
    for n in range(5):
        assert p.count(n, n) == exact.count(n, n)

    # Truyền list vào tham số ban cũ cũng hoạt động.
    p2 = Policy([0, 1], 2, ["aa", "ab", "ba"], classes)
    for n in range(5):
        assert p2.count(n, n) == exact.count(n, n)

    # Mẫu rỗng trong danh sách bị bỏ qua (không cấm gì).
    p_empty = Policy([], 0, ban="", bans=[""], classes=classes)
    assert p_empty.count(0, 3) == sum(5 ** n for n in range(4))


def test_policy_and_dfa_validation_errors():
    with pytest.raises(ValueError):
        Policy([], r=-1)
    with pytest.raises(ValueError):
        Policy([], r=11)
    with pytest.raises(ValueError):
        Policy([2], 0, classes=["ab", "12"])
    with pytest.raises(ValueError):
        Policy([], 0, ban="x" * 21)
    with pytest.raises(ValueError):
        Policy([], 0, bans=["x" * 21])
    with pytest.raises(TypeError):
        Policy([], 0, bans=[123])
    with pytest.raises(ValueError):
        PolicyDFA([], 0, classes=["ab", "bc"])  # lớp chồng nhau
    with pytest.raises(ValueError):
        PolicyDFA([2], 0, classes=["ab", "12"])

    p = Policy([], 0, classes=["abc", "12"])
    with pytest.raises(ValueError):
        p.count_dp(-1, 0)
    with pytest.raises(ValueError):
        p.count_matrix(0, 129)
    with pytest.raises(ValueError):
        p.count(3, 2)
    with pytest.raises(ValueError):
        p.count(-1, 2)
    with pytest.raises(ValueError):
        p.count(0, 129)
    with pytest.raises(ValueError):
        p.sample(2, 1)
    with pytest.raises(ValueError):
        PolicyDFA([], 0, classes=["abc"]).count_matrix(2, 1)
    with pytest.raises(ValueError):
        PolicyDFA([], 0, classes=["abc"]).count_dp(-1, 2)


def test_empty_language_policies():
    # Lớp bắt buộc rỗng -> không có xâu nào thỏa.
    dfa = PolicyDFA([0], 0, [], ["", "ab"])
    assert dfa.empty
    assert dfa.trans == ({},)
    assert dfa.rows == ((),)
    assert all(isinstance(t, dict) for t in dfa.trans)
    assert dfa.count(0, 5) == 0
    assert dfa.count_dp(0, 5) == 0
    assert dfa.count_matrix(0, 5) == 0
    assert dfa.count_unminimized(0, 5) == 0
    p = Policy([0], 0, classes=["", "ab"])
    assert p.count(0, 3) == 0
    with pytest.raises(ValueError):
        p.sample(0, 3)

    # Mọi ký tự đều bị cấm -> chỉ còn xâu rỗng độ dài 0.
    p2 = Policy([], 0, bans=["a", "b", "1", "2"], classes=["ab", "12"])
    assert p2.count(0, 0) == 1
    assert p2.count(1, 5) == 0
    assert p2.sample(0, 0) == ""
    with pytest.raises(ValueError):
        p2.sample(1, 5)


def test_sampling_many_bans_is_valid():
    classes = ["abc", "12"]
    bans = ["aa", "ab", "ba"]
    for req in ([], [0], [0, 1]):
        for r in (0, 1, 2):
            p = Policy(req, r, bans=bans, classes=classes)
            total = p.count(0, 4)
            if not total:
                continue
            rng = random.Random(12345 + r + 10 * len(req))
            for _ in range(20):
                w = p.sample(0, 4, rng=rng)
                assert len(w) <= 4
                assert valid_word(classes, req, r, bans, w)


def test_benchmark_count_0_to_128_under_one_second():
    t_build0 = time.perf_counter()
    p = Policy([0, 1, 2, 3], r=2, bans=["admin", "1234", "qwerty"])
    t_build = time.perf_counter() - t_build0
    t0 = time.perf_counter()
    total = p.count(0, 128)
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.0, f"Policy.count(0..128) mất {elapsed:.3f}s"
    assert t_build < 1.0, f"khởi tạo PolicyDFA mất {t_build:.3f}s"
    assert total > 0
    assert total < 95 ** 129
    # Cùng kết quả khi gọi thẳng PolicyDFA.
    assert p.dfa.count(0, 128) == total
    # Chính sách không req cũng phải nhanh.
    t1 = time.perf_counter()
    p2 = Policy([], r=2, bans=["admin", "1234", "qwerty"])
    n2 = p2.count(0, 128)
    elapsed2 = time.perf_counter() - t1
    assert elapsed2 < 1.0
    assert n2 > 0


def test_patterns_still_389k_series():
    # Giữ tương thích hàm patterns() cũ (tổng độ dài 4..9 = 389112).
    assert sum(patterns()[3:]) == 389112


def test_hopcroft_minimize_empty_dfa_returns_triple():
    result = _hopcroft_minimize(0, [], [], 0)
    assert result == ([False], [{}], 0)
    assert isinstance(result, tuple) and len(result) == 3


def test_matrix_and_dp_agree_beyond_256_on_small_dfa():
    # DFA nhỏ tránh "aa" trên {"a","b"}: chạy vùng độ dài > 256 để kiểm chứng
    # nhánh ma trận thực sự khớp DP (và method="auto" có thể chọn ma trận).
    dfa = PolicyDFA([], 0, ["aa"], ["ab"])
    dp = dfa.count(0, 512, method="dp")
    mt = dfa.count(0, 512, method="matrix")
    assert dp == mt
    assert dfa.count(0, 512) == dp
    assert dfa.count(256, 512, method="matrix") == dfa.count(256, 512, method="dp")
