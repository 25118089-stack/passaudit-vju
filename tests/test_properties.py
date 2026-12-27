"""Hypothesis checks for the mathematical invariants in T1–T6.

All reference implementations here are deliberately small and independent of
core's inclusion-exclusion, automaton, sampler, Bloom, and PIN implementations.
"""
from __future__ import annotations

from itertools import product
import math
import random

from hypothesis import assume, given, settings, strategies as st
import pytest

from core.advanced import Policy
from core.aho_corasick import AhoCorasick
from core.bloom import BloomFilter
from core.counting import count_len, count_len_steps
from core.dfa import PolicyDFA
from core.patterns import count_pins, unlock_pattern_brute_check, unlock_pattern_counts
from core.monte_carlo import MonteCarloGuessEstimator
from core.sampling import sample_uniform


SMALL = settings(max_examples=45, deadline=None)


def _brute_required(sigma: int, req: list[int], length: int) -> int:
    """Independent enumeration of words over sigma labelled symbols."""
    classes = []
    start = 0
    for size in req:
        classes.append(set(range(start, start + size)))
        start += size
    return sum(
        all(any(symbol in required for symbol in word) for required in classes)
        for word in product(range(sigma), repeat=length)
    )


def _valid_policy_word(classes, req, max_run, bans, word):
    if any(not any(ch in classes[index] for ch in word) for index in req):
        return False
    if any(ban in word for ban in bans if ban):
        return False
    if max_run:
        run = 1
        for index in range(1, len(word)):
            run = run + 1 if word[index] == word[index - 1] else 1
            if run > max_run:
                return False
    return True


def _brute_pins(length, flags):
    no_repeat, no_adj_repeat, no_sequential, ban_years = flags
    total = 0
    for digits in product("0123456789", repeat=length):
        pin = "".join(digits)
        if no_repeat and len(set(pin)) != length:
            continue
        if no_adj_repeat and any(a == b for a, b in zip(pin, pin[1:])):
            continue
        if no_sequential and any(abs(int(a) - int(b)) == 1 for a, b in zip(pin, pin[1:])):
            continue
        if ban_years and any(
            1900 <= int(pin[index:index + 4]) <= 2099
            for index in range(length - 3)
        ):
            continue
        total += 1
    return total


@SMALL
@given(
    sigma=st.integers(min_value=0, max_value=6),
    req=st.lists(st.integers(min_value=1, max_value=6), min_size=0, max_size=6),
    length=st.integers(min_value=0, max_value=6),
)
def test_t1_inclusion_exclusion_matches_brute_and_steps(sigma, req, length):
    assume(sum(req) <= sigma)
    actual = count_len(sigma, req, length)
    assert actual == _brute_required(sigma, req, length)
    assert sum(count_len_steps(sigma, req, length)) == actual
    unrestricted = sigma ** length
    assert actual <= unrestricted

    # Equality occurs exactly when there are no requirements, or when one
    # required class is all of Sigma and the word is non-empty. For m >= 2,
    # words using symbols from only one required class are always excluded,
    # even if the required classes together cover Sigma.
    if not req or (len(req) == 1 and req[0] == sigma and length >= 1):
        assert actual == unrestricted
    else:
        assert actual < unrestricted


@SMALL
@given(
    sigma=st.integers(min_value=0, max_value=6),
    req=st.lists(st.integers(min_value=1, max_value=6), min_size=0, max_size=6),
    length=st.integers(min_value=0, max_value=6),
)
def test_t1_required_class_order_does_not_change_count(sigma, req, length):
    assume(sum(req) <= sigma)
    assert count_len(sigma, req, length) == count_len(sigma, list(reversed(req)), length)


@SMALL
@given(
    bans=st.lists(st.text(alphabet="abc", min_size=0, max_size=3), max_size=5),
    word=st.text(alphabet="abc", min_size=0, max_size=6),
)
def test_t2_aho_corasick_agrees_with_naive_substring_checker(bans, word):
    automaton = AhoCorasick(bans)
    naive_match = any(ban in word for ban in bans)
    assert automaton.contains(word) == naive_match
    assert automaton.accepts(word) == (not naive_match)


@SMALL
@given(
    req=st.lists(st.integers(min_value=0, max_value=1), unique=True, max_size=2),
    max_run=st.integers(min_value=0, max_value=2),
    bans=st.lists(st.text(alphabet="ab12", min_size=1, max_size=2), max_size=2),
    lo=st.integers(min_value=0, max_value=3),
    span=st.integers(min_value=0, max_value=2),
)
def test_t2_hopcroft_matrix_and_dp_preserve_counts(req, max_run, bans, lo, span):
    hi = lo + span
    dfa = PolicyDFA(req, max_run, bans, ["ab", "12"])
    assert dfa.count_unminimized(lo, hi) == dfa.count_dp(lo, hi)
    assert dfa.count_matrix(lo, hi) == dfa.count_dp(lo, hi)
    assert dfa.num_states <= dfa.raw_num_states


@SMALL
@given(
    req=st.lists(st.integers(min_value=0, max_value=1), unique=True, max_size=2),
    max_run=st.integers(min_value=0, max_value=2),
    bans=st.lists(st.text(alphabet="ab12", min_size=1, max_size=2), max_size=2),
    additional=st.text(alphabet="ab12", min_size=1, max_size=2),
    lo=st.integers(min_value=0, max_value=3),
    span=st.integers(min_value=0, max_value=2),
)
def test_t2_adding_a_forbidden_word_never_increases_count(
    req, max_run, bans, additional, lo, span
):
    hi = lo + span
    before = Policy(req, max_run, bans=bans, classes=["ab", "12"]).count(lo, hi)
    after = Policy(
        req, max_run, bans=[*bans, additional], classes=["ab", "12"]
    ).count(lo, hi)
    assert after <= before


@SMALL
@given(
    req=st.lists(st.integers(min_value=0, max_value=1), unique=True, max_size=2),
    max_run=st.integers(min_value=0, max_value=2),
    bans=st.lists(st.text(alphabet="ab12", min_size=1, max_size=2), max_size=2),
    lo=st.integers(min_value=0, max_value=3),
    span=st.integers(min_value=0, max_value=2),
    seed=st.integers(min_value=0, max_value=2**32 - 1),
)
def test_t3_every_uniform_sample_is_independently_valid(
    req, max_run, bans, lo, span, seed
):
    hi = lo + span
    classes = ["ab", "12"]
    policy = Policy(req, max_run, bans=bans, classes=classes)
    assume(policy.count(lo, hi) > 0)
    rng = random.Random(seed)
    for _ in range(4):
        sample = sample_uniform(policy, lo, hi, rng=rng)
        assert lo <= len(sample) <= hi
        assert _valid_policy_word(classes, req, max_run, bans, sample)


@SMALL
@given(
    items=st.lists(
        st.text(alphabet="abcXYZ012-🙂", min_size=0, max_size=12),
        max_size=30,
    ),
    m_bits=st.integers(min_value=1, max_value=257),
    k_hashes=st.integers(min_value=1, max_value=8),
)
def test_t4_bloom_filter_has_no_false_negatives(items, m_bits, k_hashes):
    bloom = BloomFilter(m_bits, k_hashes)
    added = set(items)
    bloom.add_many(items)
    assert all(item in bloom for item in added)


@SMALL
@given(max_len=st.integers(min_value=1, max_value=6))
def test_t6_unlock_pattern_dp_matches_independent_dfs(max_len):
    actual = unlock_pattern_counts()["by_length"][:max_len]
    assert actual == unlock_pattern_brute_check(max_len)


@SMALL
@given(
    length=st.integers(min_value=1, max_value=4),
    flags=st.tuples(st.booleans(), st.booleans(), st.booleans(), st.booleans()),
)
def test_t6_pin_count_matches_brute_force(length, flags):
    result = count_pins(
        length, length,
        no_repeat=flags[0],
        no_adj_repeat=flags[1],
        no_sequential=flags[2],
        ban_years=flags[3],
    )
    assert result["by_length"][length] == _brute_pins(length, flags)


@SMALL
@given(
    length=st.integers(min_value=1, max_value=5),
    flags=st.tuples(st.booleans(), st.booleans(), st.booleans(), st.booleans()),
)
def test_t6_adding_any_pin_constraint_is_monotone(length, flags):
    base = count_pins(
        length, length,
        no_repeat=flags[0],
        no_adj_repeat=flags[1],
        no_sequential=flags[2],
        ban_years=flags[3],
    )["total"]
    for index in range(4):
        stricter = list(flags)
        stricter[index] = True
        constrained = count_pins(
            length, length,
            no_repeat=stricter[0],
            no_adj_repeat=stricter[1],
            no_sequential=stricter[2],
            ban_years=stricter[3],
        )["total"]
        assert constrained <= base


@SMALL
@given(
    more_probable_weight=st.integers(min_value=3, max_value=4),
    n_samples=st.integers(min_value=2, max_value=4),
)
def test_t5_importance_sampling_estimator_is_unbiased_on_tiny_model(
    more_probable_weight, n_samples
):
    """Exhaustively average the estimator over every finite sample sequence."""
    outcomes = ("a", "b")
    probabilities = {
        "a": more_probable_weight / 5,
        "b": (5 - more_probable_weight) / 5,
    }

    class TinyModel:
        def __init__(self, sequence):
            self.sequence = iter(sequence)

        def log_prob(self, password):
            if password not in probabilities:
                return -math.inf
            return math.log(probabilities[password])

        def sample_password(self, rng):
            return next(self.sequence)

    expected_estimate = 0.0
    for sequence in product(outcomes, repeat=n_samples):
        sequence_probability = math.prod(probabilities[item] for item in sequence)
        estimate = MonteCarloGuessEstimator(TinyModel(sequence)).estimate(
            "b", n_samples=n_samples, rng=random.Random(0)
        )
        assert estimate.variance >= 0.0
        expected_estimate += sequence_probability * estimate.guess_number

    # Only outcome 'a' ranks ahead of target 'b', hence the one-based rank is 2.
    assert expected_estimate == pytest.approx(2.0, abs=1e-12)
