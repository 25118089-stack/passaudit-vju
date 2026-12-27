"""N-gram Markov password model with BOS/EOS, interpolation and JSON persistence.

The model is deliberately self-contained: it uses only the Python standard
library and is intended for offline password-strength research, not password
storage or authentication.
"""
from __future__ import annotations

import bisect
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Mapping

__all__ = ["BOS", "EOS", "MarkovModel"]

BOS = "<BOS>"
EOS = "<EOS>"


class MarkovModel:
    """Character n-gram model trained on strings.

    ``alpha`` is the Dirichlet interpolation mass. Contexts are backed off by
    suffix to shorter contexts; the empty-context distribution uses a uniform
    prior over characters plus EOS. Thus every context is normalized and
    ``probability(password)`` is its exact probability under this model.
    """

    FORMAT_VERSION = 1

    def __init__(self, order: int = 2, alpha: float = 0.1, alphabet: str | None = None):
        if isinstance(order, bool) or not isinstance(order, int) or order < 0:
            raise ValueError("order phải là số nguyên không âm")
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(alpha) or alpha <= 0:
            raise ValueError("alpha phải là số hữu hạn dương")
        if alphabet is not None and (not isinstance(alphabet, str) or len(set(alphabet)) != len(alphabet)):
            raise ValueError("alphabet phải là chuỗi ký tự không trùng")
        self.order = order
        self.alpha = float(alpha)
        self.alphabet = tuple(alphabet) if alphabet is not None else ()
        self._counts: dict[tuple[str, ...], Counter[str]] = {}
        self._cdf_cache: dict[tuple[str, ...], tuple[tuple[float, ...], tuple[str, ...]]] = {}
        self._trained = False

    @classmethod
    def fit(
        cls,
        passwords: Iterable[str],
        order: int = 2,
        alpha: float = 0.1,
        alphabet: str | None = None,
    ) -> "MarkovModel":
        model = cls(order=order, alpha=alpha, alphabet=alphabet)
        model.train(passwords)
        return model

    def train(self, passwords: Iterable[str]) -> "MarkovModel":
        self._cdf_cache.clear()
        discovered = set(self.alphabet)
        counts: dict[tuple[str, ...], Counter[str]] = defaultdict(Counter)
        for password in passwords:
            if not isinstance(password, str):
                raise TypeError("mọi mật khẩu huấn luyện phải là str")
            # BOS/EOS are multi-character sentinels, so neither can equal a
            # single character in a password.
            discovered.update(password)
            history = (BOS,) * self.order
            for token in (*password, EOS):
                for context_size in range(self.order + 1):
                    context = history[-context_size:] if context_size else ()
                    counts[context][token] += 1
                if self.order:
                    history = (*history, token)
        self.alphabet = tuple(sorted(discovered))
        self._counts = dict(counts)
        self._trained = True
        return self

    @property
    def vocabulary(self) -> tuple[str, ...]:
        return (*self.alphabet, EOS)

    def _conditional_probability(self, context: tuple[str, ...], token: str) -> float:
        vocab = self.vocabulary
        if token not in vocab:
            return 0.0
        if not context:
            row = self._counts.get((), Counter())
            total = sum(row.values())
            return (row[token] + self.alpha / len(vocab)) / (total + self.alpha)
        row = self._counts.get(context, Counter())
        total = sum(row.values())
        lower = self._conditional_probability(context[1:], token)
        return (row[token] + self.alpha * lower) / (total + self.alpha)

    def conditional_probability(self, context: str | Iterable[str], token: str) -> float:
        """Return smoothed ``P(token | context)`` (context is suffix-truncated)."""
        if isinstance(context, str):
            context_tuple = tuple(context)
        else:
            context_tuple = tuple(context)
        if self.order == 0:
            context_tuple = ()
        else:
            context_tuple = context_tuple[-self.order:]
        return self._conditional_probability(context_tuple, token)

    def log_prob(self, password: str) -> float:
        """Natural log of the exact probability including the terminating EOS."""
        if not isinstance(password, str):
            raise TypeError("password phải là str")
        if any(ch not in self.alphabet for ch in password):
            return -math.inf
        history = (BOS,) * self.order
        result = 0.0
        for token in (*password, EOS):
            context = history[-self.order:] if self.order else ()
            probability = self._conditional_probability(context, token)
            if probability <= 0.0:
                return -math.inf
            result += math.log(probability)
            if self.order:
                history = (*history, token)
        return result

    def probability(self, password: str) -> float:
        """Exact model probability as a float (may underflow for long strings)."""
        log_probability = self.log_prob(password)
        return math.exp(log_probability) if log_probability > -746 else 0.0

    def sample_password(self, rng=None, *, max_length: int = 128) -> str:
        """Draw one string from the model; ``rng`` should provide ``random()``."""
        if isinstance(max_length, bool) or not isinstance(max_length, int) or max_length < 0:
            raise ValueError("max_length phải là số nguyên không âm")
        source = rng if rng is not None else random.SystemRandom()
        if not hasattr(source, "random"):
            raise TypeError("rng phải cung cấp random()")
        history = (BOS,) * self.order
        output: list[str] = []
        for _ in range(max_length + 1):
            context = history[-self.order:] if self.order else ()
            cached = self._cdf_cache.get(context)
            if cached is None:
                tokens = self.vocabulary
                cumulative_values: list[float] = []
                total = 0.0
                for candidate in tokens:
                    total += self._conditional_probability(context, candidate)
                    cumulative_values.append(total)
                cached = (tuple(cumulative_values), tokens)
                self._cdf_cache[context] = cached
            cumulative, tokens = cached
            point = source.random() * cumulative[-1]
            token_index = bisect.bisect_right(cumulative, point)
            token = tokens[min(token_index, len(tokens) - 1)]
            if token == EOS:
                return "".join(output)
            output.append(token)
            if self.order:
                history = (*history, token)
        # EOS is still sampled on the next loop, but max_length bounds output.
        raise RuntimeError("Không lấy được EOS trong giới hạn độ dài")

    def to_dict(self) -> dict:
        contexts = []
        for context, row in sorted(self._counts.items()):
            contexts.append({"context": list(context), "counts": dict(sorted(row.items()))})
        return {
            "format_version": self.FORMAT_VERSION,
            "order": self.order,
            "alpha": self.alpha,
            "alphabet": list(self.alphabet),
            "contexts": contexts,
        }

    def save(self, path: str | Path) -> None:
        """Write a compact UTF-8 JSON model."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    @classmethod
    def from_dict(cls, data: Mapping) -> "MarkovModel":
        if data.get("format_version") != cls.FORMAT_VERSION:
            raise ValueError("Phiên bản file Markov không được hỗ trợ")
        model = cls(order=data["order"], alpha=data["alpha"], alphabet="".join(data["alphabet"]))
        counts: dict[tuple[str, ...], Counter[str]] = {}
        for item in data["contexts"]:
            context = tuple(item["context"])
            row = Counter({str(token): int(value) for token, value in item["counts"].items()})
            if len(context) > model.order or any(value < 0 for value in row.values()):
                raise ValueError("Dữ liệu context/count trong model không hợp lệ")
            counts[context] = row
        model._counts = counts
        model._trained = True
        return model

    @classmethod
    def load(cls, path: str | Path) -> "MarkovModel":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
