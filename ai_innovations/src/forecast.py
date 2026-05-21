"""Predictive trend forecasting -- proactive early-warning for host metrics.

The anomaly monitor is *reactive*: it tells you a reading is bad the moment it
already is. This module is *proactive*. It fits a lightweight least-squares
trend over a trailing window of readings and asks the question ops teams
actually care about: **"if this keeps going, when does it cross the redline?"**

Concretely, for each metric it computes:

* **slope** -- units of change per sample (the direction and speed of drift).
* **r2** -- how well a straight line explains the recent readings, i.e. how
  much you should trust the projection (0 = pure noise, 1 = a clean ramp).
* **projected** -- the value the trend lands on ``horizon`` samples from now.
* **eta_breach** -- estimated samples until the metric hits its threshold, or
  ``None`` when it is flat / falling / too noisy to call.

It is deliberately honest: when the fit is poor (``r2`` below ``min_r2``) it
refuses to guess and reports the trend as ``uncertain`` with no ETA. Pure
standard library, same lean spirit as the rest of the toolkit.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

try:  # Reuse the shared sample type; fall back to a tiny stand-in if imported alone.
    from ai_innovations.src.monitor import METRIC_NAMES, MetricSample
except Exception:  # pragma: no cover - import-path fallback
    from monitor import METRIC_NAMES, MetricSample  # type: ignore


# Sensible "redline" defaults per metric. Percentages for cpu/mem/disk; the
# load default is a conservative absolute figure users will usually override.
DEFAULT_BREACH = {
    "cpu": 90.0,
    "memory": 90.0,
    "disk": 95.0,
    "load": 8.0,
}


def linregress(ys: list[float]) -> tuple[float, float, float]:
    """Least-squares fit of ``ys`` against evenly spaced x = 0, 1, 2, ...

    Returns ``(slope, intercept, r2)``. ``r2`` is the coefficient of
    determination, clamped to ``[0, 1]``; a flat series yields ``r2 == 1.0``
    (a constant line explains it perfectly) with ``slope == 0``.
    """
    n = len(ys)
    if n < 2:
        return 0.0, (ys[0] if ys else 0.0), 0.0

    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n

    sxx = sum((x - mean_x) ** 2 for x in xs)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    syy = sum((y - mean_y) ** 2 for y in ys)

    if sxx == 0.0:  # pragma: no cover - xs are always distinct here
        return 0.0, mean_y, 0.0

    slope = sxy / sxx
    intercept = mean_y - slope * mean_x

    if syy == 0.0:
        # Perfectly flat series: a horizontal line is an exact fit.
        return 0.0, mean_y, 1.0

    r2 = (sxy * sxy) / (sxx * syy)
    return slope, intercept, max(0.0, min(1.0, r2))


@dataclass
class ForecastResult:
    """Projection for a single metric over a trailing window."""

    metric: str
    current: float
    slope: float
    r2: float
    horizon: int
    projected: float
    threshold: float
    trend: str            # "rising" | "falling" | "flat" | "uncertain"
    eta_breach: float | None  # samples until breach, or None
    will_breach: bool

    def as_dict(self) -> dict:
        return {
            "metric": self.metric,
            "current": round(self.current, 3),
            "slope": round(self.slope, 4),
            "r2": round(self.r2, 3),
            "horizon": self.horizon,
            "projected": round(self.projected, 3),
            "threshold": self.threshold,
            "trend": self.trend,
            "eta_breach": (round(self.eta_breach, 2) if self.eta_breach is not None else None),
            "will_breach": self.will_breach,
        }


def forecast_metric(
    values: list[float],
    threshold: float,
    horizon: int = 10,
    metric: str = "metric",
    min_r2: float = 0.25,
    flat_eps: float = 1e-6,
) -> ForecastResult:
    """Fit a trend over ``values`` and project ``horizon`` samples ahead.

    ``min_r2`` is the honesty knob: below it we decline to call a trend and
    return no ETA. ``flat_eps`` is the smallest slope magnitude we treat as a
    real (non-flat) trend.
    """
    if not values:
        raise ValueError("need at least one value to forecast")

    slope, intercept, r2 = linregress(values)
    n = len(values)
    last_x = n - 1
    current = values[-1]
    projected = intercept + slope * (last_x + horizon)

    # Classify the trend honestly.
    if abs(slope) <= flat_eps:
        trend = "flat"
    elif r2 < min_r2:
        trend = "uncertain"
    elif slope > 0:
        trend = "rising"
    else:
        trend = "falling"

    eta_breach: float | None = None
    will_breach = False

    if current >= threshold:
        # Already past the redline right now.
        eta_breach = 0.0
        will_breach = True
    elif trend in ("rising", "falling") and abs(slope) > flat_eps:
        # Solve intercept + slope * x = threshold for x, measured from "now".
        x_cross = (threshold - intercept) / slope
        steps = x_cross - last_x
        if steps > 0:
            eta_breach = steps
            will_breach = steps <= horizon

    return ForecastResult(
        metric=metric,
        current=current,
        slope=slope,
        r2=r2,
        horizon=horizon,
        projected=projected,
        threshold=threshold,
        trend=trend,
        eta_breach=eta_breach,
        will_breach=will_breach,
    )


def forecast_stream(
    samples: list[MetricSample],
    thresholds: dict[str, float] | None = None,
    horizon: int = 10,
    window: int | None = None,
    min_r2: float = 0.25,
) -> dict[str, ForecastResult]:
    """Forecast every metric from a list of collected samples.

    ``window`` limits the fit to the most recent N samples (the recent trend is
    what matters); ``None`` uses the whole stream.
    """
    if not samples:
        raise ValueError("need at least one sample to forecast")

    thresholds = {**DEFAULT_BREACH, **(thresholds or {})}
    results: dict[str, ForecastResult] = {}

    for name in METRIC_NAMES:
        series = [s.as_dict()[name] for s in samples]
        if window is not None and window > 0:
            series = series[-window:]
        results[name] = forecast_metric(
            series,
            threshold=thresholds[name],
            horizon=horizon,
            metric=name,
            min_r2=min_r2,
        )
    return results


def trending_stream(count: int, seed: int = 7) -> list[MetricSample]:
    """A deterministic synthetic stream with *drift*, for demoing forecasts.

    Unlike the monitor's stationary demo stream, here a couple of metrics ramp
    steadily toward their redlines so the forecaster has a real trend to catch:
    CPU climbs, disk creeps up, memory holds flat-ish, load wanders (noisy, so
    the honest forecaster should refuse to call it).
    """
    rng = random.Random(seed)
    out: list[MetricSample] = []
    for i in range(count):
        frac = i / max(1, count - 1)
        cpu = 30.0 + 55.0 * frac + rng.gauss(0, 2.0)      # ramps ~30 -> ~85
        mem = 61.0 + rng.gauss(0, 1.0)                    # steady
        disk = 70.0 + 18.0 * frac + rng.gauss(0, 0.4)     # creeps ~70 -> ~88
        load = 2.0 + rng.gauss(0, 1.6)                    # noisy, trendless
        out.append(
            MetricSample(
                cpu=max(0.0, min(100.0, cpu)),
                memory=max(0.0, min(100.0, mem)),
                disk=max(0.0, min(100.0, disk)),
                load=max(0.0, load),
            )
        )
    return out
