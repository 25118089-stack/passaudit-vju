"""Importance-sampling estimates of password guess ranks.

For a target x, let H(x) be the number of passwords strictly more probable
than x. If Y ~ P, then Z_x(Y)=1[P(Y)>P(x)]/P(Y) has expectation H(x).
The sample mean is therefore unbiased. ``guess_number`` is the one-based rank
H(x)+1; ties share the lowest rank of their probability group, as in the
Dell'Amico–Filippone estimator. The sample-based cumulative inverse-probability
sum is equivalent to their sorted-sample estimator. Confidence intervals here
are additional normal-approximation intervals and can be wide/heavy-tailed.
Reference: Dell'Amico & Filippone, CCS 2015, DOI 10.1145/2810103.2813631.
"""
from __future__ import annotations

import bisect
import math
import random
from dataclasses import asdict, dataclass
from typing import Iterable

__all__ = ["GuessEstimate", "MonteCarloGuessEstimator"]


def _logaddexp(a: float, b: float) -> float:
    if a == -math.inf:
        return b
    if b == -math.inf:
        return a
    high, low = (a, b) if a >= b else (b, a)
    return high + math.log1p(math.exp(low - high))


def _exp_finite(log_value: float) -> float:
    if log_value == -math.inf:
        return 0.0
    if log_value > 709.782712893384:
        return math.inf
    if log_value < -745.1332191019411:
        return 0.0
    return math.exp(log_value)


@dataclass(frozen=True)
class GuessEstimate:
    guess_number: float
    log10_guesses: float
    variance: float
    std_err: float
    ci_95_low: float
    ci_95_high: float
    n_samples: int
    variance_of_mean: float

    def to_dict(self) -> dict:
        return asdict(self)


class MonteCarloGuessEstimator:
    """Estimate the probability-ranked guess number for one or more targets."""

    def __init__(self, model):
        if not hasattr(model, "log_prob") or not hasattr(model, "sample_password"):
            raise TypeError("model cần có log_prob() và sample_password()")
        self.model = model

    def estimate(self, password: str, n_samples: int = 10_000, rng=None) -> GuessEstimate:
        return self.estimate_many([password], n_samples=n_samples, rng=rng)[password]

    def estimate_many(
        self,
        passwords: Iterable[str],
        n_samples: int = 10_000,
        rng=None,
    ) -> dict[str, GuessEstimate]:
        """Estimate target ranks sharing one reproducible model sample.

        ``rng`` may be ``random.Random(seed)``. Sharing the samples enables
        efficient evaluation of many thresholds in O((n+m) log n), rather
        than drawing a fresh Monte Carlo population for each target.
        """
        if isinstance(n_samples, bool) or not isinstance(n_samples, int) or n_samples < 2:
            raise ValueError("n_samples phải là số nguyên >= 2")
        targets = list(dict.fromkeys(passwords))
        source = rng if rng is not None else random.SystemRandom()
        if not hasattr(source, "random"):
            raise TypeError("rng phải cung cấp random()")

        sample_log_probs = [
            self.model.log_prob(self.model.sample_password(source))
            for _ in range(n_samples)
        ]
        sample_log_probs.sort()
        # Suffix log sums of inverse weights and squared inverse weights.
        suffix_w = [-math.inf] * (n_samples + 1)
        suffix_w2 = [-math.inf] * (n_samples + 1)
        for i in range(n_samples - 1, -1, -1):
            log_weight = -sample_log_probs[i]
            suffix_w[i] = _logaddexp(suffix_w[i + 1], log_weight)
            suffix_w2[i] = _logaddexp(suffix_w2[i + 1], 2.0 * log_weight)

        result: dict[str, GuessEstimate] = {}
        for password in targets:
            target_logp = self.model.log_prob(password)
            if target_logp == -math.inf:
                raise ValueError(f"Password mục tiêu ngoài alphabet model: {password!r}")
            # Strictly more probable, matching the paper's rank definition;
            # add one to expose a conventional one-based guess number.
            first = bisect.bisect_right(sample_log_probs, target_logp)
            count = n_samples - first
            if count == 0:
                estimate, sample_variance, stderr = 1.0, 0.0, 0.0
                log10_estimate = 0.0
            else:
                log_sum = suffix_w[first]
                log_sum2 = suffix_w2[first]
                log_mean = log_sum - math.log(n_samples)
                more_probable_estimate = _exp_finite(log_mean)
                estimate = 1.0 + more_probable_estimate
                log10_estimate = math.log10(estimate) if math.isfinite(estimate) else log_mean / math.log(10.0)

                # Scale observations by their maximum to avoid overflowing while
                # computing the unbiased sample variance of Z.
                max_log_weight = -sample_log_probs[first]
                scaled_sum = _exp_finite(log_sum - max_log_weight)
                scaled_sum2 = _exp_finite(log_sum2 - 2.0 * max_log_weight)
                numerator = max(0.0, scaled_sum2 - (scaled_sum * scaled_sum / n_samples))
                scaled_variance = numerator / (n_samples - 1)
                sample_variance = _exp_finite(math.log(scaled_variance) + 2.0 * max_log_weight) if scaled_variance else 0.0
                variance_of_mean = sample_variance / n_samples
                stderr = math.sqrt(variance_of_mean) if math.isfinite(variance_of_mean) else math.inf
                # interval uses guess scale; if the estimate overflows, report inf
                # rather than silently presenting a misleading finite bound.
                if not math.isfinite(estimate):
                    lower, upper = 1.0, math.inf
                else:
                    lower = max(1.0, estimate - 1.96 * stderr) if math.isfinite(stderr) else 1.0
                    upper = estimate + 1.96 * stderr
                result[password] = GuessEstimate(
                    guess_number=estimate,
                    log10_guesses=log10_estimate,
                    variance=sample_variance,
                    std_err=stderr,
                    ci_95_low=lower,
                    ci_95_high=upper,
                    n_samples=n_samples,
                    variance_of_mean=variance_of_mean,
                )
                continue
            result[password] = GuessEstimate(
                guess_number=estimate,
                log10_guesses=log10_estimate,
                variance=sample_variance,
                std_err=stderr,
                ci_95_low=1.0,
                ci_95_high=1.0,
                n_samples=n_samples,
                variance_of_mean=0.0,
            )
        return result

    @staticmethod
    def theoretical_entropy_bits(alphabet_size: int, length: int) -> float:
        """Entropy of a uniform fixed-length policy, log2(|Σ|**length)."""
        if isinstance(alphabet_size, bool) or not isinstance(alphabet_size, int) or alphabet_size < 1:
            raise ValueError("alphabet_size phải là số nguyên dương")
        if isinstance(length, bool) or not isinstance(length, int) or length < 0:
            raise ValueError("length phải là số nguyên không âm")
        return length * math.log2(alphabet_size)
