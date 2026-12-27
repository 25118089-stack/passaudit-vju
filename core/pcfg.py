"""A smoothed password-structure PCFG-style model (Weir et al., 2009).

Passwords are segmented into runs of lowercase (L), uppercase (U), digits (D),
and symbols (S). The model factors each password into a base structure and
its terminal strings::

    P(password) = P(type/length structure) * product P(segment | type, length)

The base structure is an order-1 model over segment classes, including EOS,
with additive smoothing. Run lengths use a smoothed geometric backoff, so
unseen lengths remain possible. Segment strings use an additive uniform prior
over each fixed ASCII class alphabet; non-ASCII characters back off to a
representative character of their class. All factors are proper normalized
distributions over this documented effective alphabet.
"""
from __future__ import annotations

import bisect
import math
import random
import string
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable, TypeVar

from core.monte_carlo import GuessEstimate, MonteCarloGuessEstimator

__all__ = ["PCFGModel", "Segment", "parse_password", "parse_structure", "structure_string"]

TYPES = ("L", "U", "D", "S")
_EOS: None = None
_ALPHABETS = {
    "L": string.ascii_lowercase,
    "U": string.ascii_uppercase,
    "D": string.digits,
    "S": string.punctuation + " ",
}
_FALLBACK = {"L": "a", "U": "A", "D": "0", "S": "!"}
_START = "^"
_T = TypeVar("_T")


def _char_type(char: str) -> str:
    if char.islower():
        return "L"
    if char.isupper():
        return "U"
    if char.isdigit():
        return "D"
    return "S"


@dataclass(frozen=True)
class Segment:
    """One maximal same-class run in a password."""

    kind: str
    text: str

    @property
    def length(self) -> int:
        return len(self.text)


def parse_password(password: str) -> tuple[Segment, ...]:
    """Split a password into maximal L/U/D/S runs without changing its text."""
    if not isinstance(password, str):
        raise TypeError("password phải là str")
    if not password:
        return ()
    segments: list[Segment] = []
    current_kind = _char_type(password[0])
    current: list[str] = []
    for char in password:
        kind = _char_type(char)
        if kind != current_kind:
            segments.append(Segment(current_kind, "".join(current)))
            current_kind, current = kind, []
        current.append(char)
    segments.append(Segment(current_kind, "".join(current)))
    return tuple(segments)


def parse_structure(password: str) -> tuple[tuple[str, int], ...]:
    """Return the base structure as ``((class, run_length), ...)``."""
    return tuple((segment.kind, segment.length) for segment in parse_password(password))


def structure_string(password: str) -> str:
    """Readable structure notation, e.g. ``Pass123!`` -> ``U1 L3 D3 S1``."""
    return " ".join(f"{kind}{length}" for kind, length in parse_structure(password))


def _logaddexp(left: float, right: float) -> float:
    if left == -math.inf:
        return right
    if right == -math.inf:
        return left
    high, low = (left, right) if left >= right else (right, left)
    return high + math.log1p(math.exp(low - high))


def _weighted_choice(values: Iterable[_T], weights: Iterable[float], rng) -> _T:
    items = list(values)
    probabilities = list(weights)
    total = sum(probabilities)
    point = rng.random() * total
    for item, weight in zip(items, probabilities):
        point -= weight
        if point < 0:
            return item
    return items[-1]


class PCFGModel:
    """Smoothed PCFG-style model of password structures and terminal segments.

    Args:
        alpha: Positive Dirichlet mass used by class transitions, run lengths,
            and segment strings.
        length_prior_p: Stop parameter for the geometric run-length backoff.
            The prior probability of length ``n`` is ``p * (1-p)**(n-1)``.
    """

    def __init__(self, alpha: float = 0.1, length_prior_p: float = 0.5):
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(alpha) or alpha <= 0:
            raise ValueError("alpha phải là số hữu hạn dương")
        if isinstance(length_prior_p, bool) or not isinstance(length_prior_p, (int, float)) or not math.isfinite(length_prior_p) or not 0 < length_prior_p < 1:
            raise ValueError("length_prior_p phải nằm trong khoảng mở (0, 1)")
        self.alpha = float(alpha)
        self.length_prior_p = float(length_prior_p)
        self._structure_counts: dict[str | None, Counter[str | None]] = {}
        self._length_counts: dict[str, Counter[int]] = {}
        self._segment_counts: dict[tuple[str, int], Counter[str]] = {}
        self._segment_totals: dict[tuple[str, int], int] = {}
        self._length_totals: dict[str, int] = {}
        self._segment_cdf: dict[tuple[str, int], tuple[tuple[int, ...], tuple[str, ...]]] = {}
        self._length_cdf: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {}
        self.train(())

    @classmethod
    def fit(cls, passwords: Iterable[str], alpha: float = 0.1, length_prior_p: float = 0.5) -> "PCFGModel":
        return cls(alpha=alpha, length_prior_p=length_prior_p).train(passwords)

    @staticmethod
    def analyze(password: str) -> tuple[Segment, ...]:
        return parse_password(password)

    @staticmethod
    def structure(password: str) -> str:
        return structure_string(password)

    @staticmethod
    def _canonical_segment(kind: str, text: str) -> str:
        alphabet = _ALPHABETS[kind]
        fallback = _FALLBACK[kind]
        return "".join(char if char in alphabet else fallback for char in text)

    def train(self, passwords: Iterable[str]) -> "PCFGModel":
        structure_counts: defaultdict[str | None, Counter[str | None]] = defaultdict(Counter)
        length_counts: defaultdict[str, Counter[int]] = defaultdict(Counter)
        segment_counts: defaultdict[tuple[str, int], Counter[str]] = defaultdict(Counter)
        for password in passwords:
            segments = parse_password(password)
            previous: str | None = _START
            for segment in segments:
                structure_counts[previous][segment.kind] += 1
                previous = segment.kind
                length_counts[segment.kind][segment.length] += 1
                segment_counts[(segment.kind, segment.length)][self._canonical_segment(segment.kind, segment.text)] += 1
            structure_counts[previous][_EOS] += 1
        self._structure_counts = dict(structure_counts)
        self._length_counts = dict(length_counts)
        self._segment_counts = dict(segment_counts)
        self._segment_totals = {key: sum(counts.values()) for key, counts in self._segment_counts.items()}
        self._length_totals = {kind: sum(counts.values()) for kind, counts in self._length_counts.items()}
        self._segment_cdf.clear()
        for key, segment_counts_for_cdf in self._segment_counts.items():
            cumulative: list[int] = []
            total = 0
            values: list[str] = []
            for value, count in sorted(segment_counts_for_cdf.items()):
                total += count
                values.append(value)
                cumulative.append(total)
            self._segment_cdf[key] = (tuple(cumulative), tuple(values))
        self._length_cdf.clear()
        for kind, length_counts_for_cdf in self._length_counts.items():
            length_cumulative: list[int] = []
            length_total = 0
            length_values: list[int] = []
            for length_value, count in sorted(length_counts_for_cdf.items()):
                length_total += count
                length_values.append(length_value)
                length_cumulative.append(length_total)
            self._length_cdf[kind] = (tuple(length_cumulative), tuple(length_values))
        return self

    def type_transition_probability(self, previous: str | None, next_type: str | None) -> float:
        """Probability of the next run class (or ``None`` for EOS)."""
        if previous is not None and previous not in TYPES:
            raise ValueError("previous phải là L/U/D/S hoặc None (BOS)")
        if next_type is not None and next_type not in TYPES:
            raise ValueError("next_type phải là L/U/D/S hoặc None (EOS)")
        if previous is not None and next_type == previous:
            return 0.0
        context = _START if previous is None else previous
        counts = self._structure_counts.get(context, Counter())
        vocabulary = (*TYPES, _EOS) if previous is None else tuple(kind for kind in (*TYPES, _EOS) if kind != previous)
        return (counts[next_type] + self.alpha) / (sum(counts.values()) + self.alpha * len(vocabulary))

    def length_probability(self, kind: str, length: int) -> float:
        """Smoothed probability of a positive run length, with geometric backoff."""
        if kind not in TYPES:
            raise ValueError("kind phải là L/U/D/S")
        if isinstance(length, bool) or not isinstance(length, int) or length < 1:
            raise ValueError("length phải là số nguyên dương")
        counts = self._length_counts.get(kind, Counter())
        p = self.length_prior_p
        log_prior = math.log(p) + (length - 1) * math.log1p(-p)
        log_numerator = _logaddexp(math.log(counts[length]) if counts[length] else -math.inf, math.log(self.alpha) + log_prior)
        return math.exp(log_numerator - math.log(self._length_totals.get(kind, 0) + self.alpha))

    def log_segment_probability(self, kind: str, text: str) -> float:
        """Log ``P(text | kind, len(text))`` with uniform-additive smoothing."""
        if kind not in TYPES:
            raise ValueError("kind phải là L/U/D/S")
        if not isinstance(text, str) or not text:
            raise ValueError("segment phải là chuỗi không rỗng")
        if any(_char_type(char) != kind for char in text):
            raise ValueError("mọi ký tự trong segment phải cùng lớp với kind")
        key = (kind, len(text))
        encoded = self._canonical_segment(kind, text)
        counts = self._segment_counts.get(key, Counter())
        count = counts[encoded]
        alphabet_size = len(_ALPHABETS[kind])
        log_prior_mass_per_string = math.log(self.alpha) - len(text) * math.log(alphabet_size)
        log_numerator = _logaddexp(math.log(count) if count else -math.inf, log_prior_mass_per_string)
        return log_numerator - math.log(self._segment_totals.get(key, 0) + self.alpha)

    def segment_probability(self, kind: str, text: str) -> float:
        log_probability = self.log_segment_probability(kind, text)
        return math.exp(log_probability) if log_probability > -746 else 0.0

    def log_structure_probability(self, password: str) -> float:
        """Log probability of its class/length base structure, including EOS."""
        segments = parse_password(password)
        previous: str | None = None
        result = 0.0
        for segment in segments:
            result += math.log(self.type_transition_probability(previous, segment.kind))
            result += math.log(self.length_probability(segment.kind, segment.length))
            previous = segment.kind
        result += math.log(self.type_transition_probability(previous, None))
        return result

    def log_prob(self, password: str) -> float:
        """Natural log of the smoothed PCFG probability for a password."""
        segments = parse_password(password)
        previous: str | None = None
        result = 0.0
        for segment in segments:
            result += math.log(self.type_transition_probability(previous, segment.kind))
            result += math.log(self.length_probability(segment.kind, segment.length))
            result += self.log_segment_probability(segment.kind, segment.text)
            previous = segment.kind
        return result + math.log(self.type_transition_probability(previous, None))

    def probability(self, password: str) -> float:
        log_probability = self.log_prob(password)
        return math.exp(log_probability) if log_probability > -746 else 0.0

    def log10_probability(self, password: str) -> float:
        return self.log_prob(password) / math.log(10.0)

    def _sample_next_type(self, previous: str | None, rng) -> str | None:
        context = _START if previous is None else previous
        counts = self._structure_counts.get(context, Counter())
        vocabulary: tuple[str | None, ...] = (*TYPES, _EOS) if previous is None else tuple(kind for kind in (*TYPES, _EOS) if kind != previous)
        return _weighted_choice(vocabulary, (counts[token] + self.alpha for token in vocabulary), rng)

    def _sample_length(self, kind: str, rng) -> int:
        counts = self._length_counts.get(kind, Counter())
        total = self._length_totals.get(kind, 0)
        if total and rng.random() < total / (total + self.alpha):
            cumulative, values = self._length_cdf[kind]
            point = rng.randrange(total)
            return values[bisect.bisect_right(cumulative, point)]
        uniform = rng.random()
        return max(1, math.floor(math.log1p(-uniform) / math.log1p(-self.length_prior_p)) + 1)

    def _sample_segment(self, kind: str, length: int, rng) -> str:
        key = (kind, length)
        counts = self._segment_counts.get(key, Counter())
        total = self._segment_totals.get(key, 0)
        if total and rng.random() < total / (total + self.alpha):
            cumulative, values = self._segment_cdf[key]
            point = rng.randrange(total)
            return values[bisect.bisect_right(cumulative, point)]
        alphabet = _ALPHABETS[kind]
        return "".join(rng.choice(alphabet) for _ in range(length))

    def sample_password(self, rng=None, *, max_segments: int = 10_000) -> str:
        """Sample one password from the fitted distribution (seedable RNG)."""
        if isinstance(max_segments, bool) or not isinstance(max_segments, int) or max_segments < 1:
            raise ValueError("max_segments phải là số nguyên dương")
        source = rng if rng is not None else random.SystemRandom()
        if not all(hasattr(source, name) for name in ("random", "randrange", "choice")):
            raise TypeError("rng phải cung cấp random(), randrange() và choice()")
        output: list[str] = []
        previous: str | None = None
        for _ in range(max_segments):
            next_type = self._sample_next_type(previous, source)
            if next_type is None:
                return "".join(output)
            length = self._sample_length(next_type, source)
            output.append(self._sample_segment(next_type, length, source))
            previous = next_type
        raise RuntimeError("PCFG không phát EOS trong giới hạn số đoạn")

    def estimate_guess_number(self, password: str, n_samples: int = 10_000, rng=None) -> GuessEstimate:
        """Estimate one-based guess rank by importance-sampling Monte Carlo."""
        return MonteCarloGuessEstimator(self).estimate(password, n_samples=n_samples, rng=rng)

    def estimate_many(self, passwords: Iterable[str], n_samples: int = 10_000, rng=None) -> dict[str, GuessEstimate]:
        """Estimate multiple ranks against the same seeded sample population."""
        return MonteCarloGuessEstimator(self).estimate_many(passwords, n_samples=n_samples, rng=rng)
