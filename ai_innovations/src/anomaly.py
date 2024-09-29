"""Rolling statistical anomaly detection.

A small, dependency-free anomaly detector built around a sliding window and
the classic z-score. It keeps a bounded history of recent values, and for
every new sample it asks a simple question: "how many standard deviations away
from the recent normal is this?" If that distance crosses a threshold (and we
have seen enough history to trust the baseline), the sample is flagged.

Pure standard library on purpose -- this is the piece that could one day live
close to the metal, so it stays lean and portable.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass


@dataclass
class AnomalyResult:
    """Outcome of scoring a single value against the rolling baseline."""

    value: float
    mean: float
    std: float
    zscore: float
    is_anomaly: bool
    warming_up: bool

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        tag = "ANOMALY" if self.is_anomaly else ("warmup" if self.warming_up else "ok")
        return (
            f"value={self.value:7.2f}  mean={self.mean:7.2f}  "
            f"std={self.std:6.2f}  z={self.zscore:+6.2f}  [{tag}]"
        )


class RollingAnomalyDetector:
    """Flag values that stray too far from a rolling window baseline.

    Parameters
    ----------
    window:
        How many recent samples define "normal". Older samples fall off the end.
    threshold:
        Absolute z-score at or above which a sample is considered anomalous.
    min_samples:
        We refuse to cry wolf until the baseline has at least this many samples.
    """

    def __init__(self, window: int = 30, threshold: float = 3.0, min_samples: int = 8):
        if window < 2:
            raise ValueError("window must be >= 2")
        if threshold <= 0:
            raise ValueError("threshold must be > 0")
        if min_samples < 2:
            raise ValueError("min_samples must be >= 2")
        self.window = window
        self.threshold = threshold
        self.min_samples = min_samples
        self._history: deque[float] = deque(maxlen=window)

    def _stats(self) -> tuple[float, float]:
        n = len(self._history)
        if n == 0:
            return 0.0, 0.0
        mean = sum(self._history) / n
        var = sum((x - mean) ** 2 for x in self._history) / n
        return mean, math.sqrt(var)

    def update(self, value: float) -> AnomalyResult:
        """Score ``value`` against the current baseline, then absorb it."""
        value = float(value)
        mean, std = self._stats()
        warming_up = len(self._history) < self.min_samples

        if std == 0.0:
            zscore = 0.0
        else:
            zscore = (value - mean) / std

        is_anomaly = (not warming_up) and abs(zscore) >= self.threshold

        # The new value only becomes part of "normal" after we have judged it.
        self._history.append(value)
        return AnomalyResult(
            value=value,
            mean=mean,
            std=std,
            zscore=zscore,
            is_anomaly=is_anomaly,
            warming_up=warming_up,
        )

    def reset(self) -> None:
        self._history.clear()

    def __len__(self) -> int:
        return len(self._history)
