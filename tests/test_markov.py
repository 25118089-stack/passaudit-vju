import math
import random

import pytest

from core.markov import BOS, EOS, MarkovModel
from experiments.eval_strength import load_split, spearman_rho
from core.monte_carlo import MonteCarloGuessEstimator


class FiniteDistribution:
    """Tiny enumerable password distribution used to verify unbiased ranking."""

    def __init__(self):
        self.probabilities = {"a": 0.4, "b": 0.3, "c": 0.2, "d": 0.1}
        self.cumulative = []
        total = 0.0
        for password, probability in self.probabilities.items():
            total += probability
            self.cumulative.append((total, password))

    def log_prob(self, password):
        probability = self.probabilities.get(password, 0.0)
        return math.log(probability) if probability else -math.inf

    def sample_password(self, rng):
        point = rng.random()
        for cumulative, password in self.cumulative:
            if point < cumulative:
                return password
        return self.cumulative[-1][1]


def test_all_markov_conditionals_sum_to_one_with_backoff():
    model = MarkovModel.fit(["aab", "aba", "baa", "abb"], order=2, alpha=0.5, alphabet="ab")
    contexts = [(), ("a",), ("b",), ("a", "a"), ("a", "b"), ("b", "a"), ("b", "b")]
    for context in contexts:
        total = sum(model.conditional_probability(context, token) for token in model.vocabulary)
        assert total == pytest.approx(1.0, abs=1e-12)


def test_markov_password_probabilities_sum_to_one_over_finite_strings():
    model = MarkovModel.fit(["a", "ab", "baa", "b"], order=1, alpha=0.8, alphabet="ab")
    # The model has EOS at every context. Exhaustively sum all strings up to
    # length 40; residual probability is the probability of not terminating.
    mass = 0.0
    live = {(BOS,): 1.0}  # model's initial order-1 state
    for _length in range(41):
        next_live = {(char,): 0.0 for char in model.alphabet}
        for context, prefix_probability in live.items():
            eos = model.conditional_probability(context, EOS)
            mass += prefix_probability * eos
            for char in model.alphabet:
                next_live[(char,)] += prefix_probability * model.conditional_probability(context, char)
        live = next_live
    assert mass == pytest.approx(1.0, abs=1e-10)


def test_exact_probability_and_seeded_sampling_reproducibility():
    model = MarkovModel.fit(["aba", "abb", "baa", "bab"], order=2, alpha=0.25)
    assert 0.0 < model.probability("aba") < 1.0
    assert model.log_prob("not-in-training-alphabet") == -math.inf
    rng_a, rng_b = random.Random(2026), random.Random(2026)
    assert [model.sample_password(rng_a) for _ in range(30)] == [model.sample_password(rng_b) for _ in range(30)]


def test_sampling_cache_is_rebuilt_after_training_again():
    model = MarkovModel.fit(["aaa"], order=1, alpha=0.5)
    model.sample_password(random.Random(2))
    old_initial_cdf = model._cdf_cache[(BOS,)][0]

    model.train(["bbb"])
    assert model._cdf_cache == {}
    model.sample_password(random.Random(2))
    assert model._cdf_cache[(BOS,)][0] != old_initial_cdf


def test_json_round_trip_preserves_probabilities(tmp_path):
    model = MarkovModel.fit(["aa", "ab", "b"], order=2, alpha=0.3)
    path = tmp_path / "model.json"
    model.save(path)
    restored = MarkovModel.load(path)
    assert restored.order == model.order
    assert restored.alpha == model.alpha
    for password in ("", "a", "ab", "bbb"):
        assert restored.log_prob(password) == pytest.approx(model.log_prob(password))


def test_monte_carlo_rank_is_unbiased_on_enumerable_small_space():
    distribution = FiniteDistribution()
    estimator = MonteCarloGuessEstimator(distribution)
    target = "c"  # Exact rank is three: a, b and c (ties count as guesses).
    runs = [estimator.estimate(target, n_samples=20_000, rng=random.Random(seed)) for seed in range(12)]
    average = sum(item.guess_number for item in runs) / len(runs)
    assert average == pytest.approx(3.0, abs=0.08)
    assert all(item.n_samples == 20_000 for item in runs)
    assert all(item.variance >= 0 and item.std_err >= 0 for item in runs)
    assert all(item.ci_95_low <= item.guess_number <= item.ci_95_high for item in runs)


def test_monte_carlo_zero_count_returns_rank_one_ci():
    estimate = MonteCarloGuessEstimator(FiniteDistribution()).estimate(
        "a", n_samples=100, rng=random.Random(12)
    )
    assert estimate.guess_number == 1.0
    assert estimate.ci_95_low == 1.0
    assert estimate.ci_95_high == 1.0
    assert estimate.ci_95_low <= estimate.guess_number <= estimate.ci_95_high


def test_monte_carlo_reproducible_and_many_targets_share_result():
    model = FiniteDistribution()
    estimator = MonteCarloGuessEstimator(model)
    one = estimator.estimate("b", 5000, random.Random(77))
    two = estimator.estimate("b", 5000, random.Random(77))
    assert one == two
    many = estimator.estimate_many(["a", "b", "c"], 5000, random.Random(77))
    assert many["b"] == one
    assert many["a"].guess_number <= many["b"].guess_number <= many["c"].guess_number


def test_seeded_split_never_leaks_same_password_between_partitions(tmp_path):
    from experiments.eval_strength import _seed_bucket

    seed = 41
    values = [f"unique-password-{index}" for index in range(2500)]
    selected = next(value for value in values if _seed_bucket(value, seed) == 0)
    values.extend([selected, selected])
    source = tmp_path / "corpus.txt"
    source.write_text("\n".join(values), encoding="utf-8")
    train, test, skipped = load_split(source, seed=seed, test_size=20)
    assert skipped == 0
    assert len(test) == len(set(test)) == 20
    assert not (set(train) & set(test))
    assert (selected in train) != (selected in test)


def test_spearman_handles_ties_and_perfect_order():
    assert spearman_rho([1, 2, 2, 4], [10, 20, 20, 40]) == pytest.approx(1.0)
    assert spearman_rho([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)


def test_monte_carlo_validation_and_theoretical_entropy():
    estimator = MonteCarloGuessEstimator(FiniteDistribution())
    with pytest.raises(ValueError):
        estimator.estimate("a", n_samples=1, rng=random.Random(1))
    with pytest.raises(ValueError):
        estimator.estimate("missing", n_samples=10, rng=random.Random(1))
    assert estimator.theoretical_entropy_bits(4, 3) == pytest.approx(6.0)
