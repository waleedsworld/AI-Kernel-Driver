"""Terminal sparklines -- turn a stream of readings into a tiny picture.

A table of numbers tells you *what* happened; a sparkline lets you *see* it at a
glance. This module renders a sequence of values as a one-line unicode chart
using the eight block characters ``▁▂▃▄▅▆▇█``, and can annotate the exact
positions where the anomaly detector fired so the spikes literally light up.

Pure standard library, zero dependencies -- it draws just as happily in CI logs
as in your terminal, and degrades to ASCII when unicode is unwelcome.
"""

from __future__ import annotations

from dataclasses import dataclass

# Eight rising blocks: index 0 is the lowest bar, 7 the tallest.
_BLOCKS = "▁▂▃▄▅▆▇█"
_ASCII_RAMP = "_.-~=+*#"


def sparkline(values, *, ascii_only: bool = False) -> str:
    """Render ``values`` as a single-line unicode (or ASCII) sparkline.

    Each value is mapped onto an eight-level ramp scaled to the min/max of the
    series, so the chart always uses its full vertical range. A flat series
    (all values equal) renders as a mid-height line rather than an empty one.
    """
    vals = [float(v) for v in values]
    if not vals:
        return ""
    ramp = _ASCII_RAMP if ascii_only else _BLOCKS
    lo, hi = min(vals), max(vals)
    span = hi - lo
    if span <= 0:
        # Flat line: put it in the middle so it reads as "steady", not "zero".
        mid = ramp[len(ramp) // 2]
        return mid * len(vals)
    last = len(ramp) - 1
    out = []
    for v in vals:
        idx = int(round((v - lo) / span * last))
        out.append(ramp[max(0, min(last, idx))])
    return "".join(out)


@dataclass
class SeriesChart:
    """A named series rendered as a sparkline plus its summary statistics."""

    name: str
    spark: str
    minimum: float
    mean: float
    maximum: float
    last: float
    anomalies: int

    def format_line(self, *, label_width: int = 6, unit: str = "") -> str:
        """One aligned, human-readable row: ``name  ▁▃█▂  min .. max (last)``."""
        flag = f"  !{self.anomalies}" if self.anomalies else ""
        return (
            f"{self.name:<{label_width}} {self.spark}  "
            f"min {self.minimum:.1f}{unit}  "
            f"avg {self.mean:.1f}{unit}  "
            f"max {self.maximum:.1f}{unit}  "
            f"(now {self.last:.1f}{unit}){flag}"
        )


def build_series_chart(
    name: str,
    values,
    *,
    anomaly_flags=None,
    ascii_only: bool = False,
) -> SeriesChart:
    """Assemble a :class:`SeriesChart` from raw values and optional anomaly flags.

    ``anomaly_flags`` is an optional iterable of booleans parallel to
    ``values``; positions that are truthy are counted (and could be marked by a
    caller) as anomalies.
    """
    vals = [float(v) for v in values]
    if not vals:
        return SeriesChart(name, "", 0.0, 0.0, 0.0, 0.0, 0)
    flags = list(anomaly_flags) if anomaly_flags is not None else []
    anomalies = sum(1 for f in flags if f)
    return SeriesChart(
        name=name,
        spark=sparkline(vals, ascii_only=ascii_only),
        minimum=min(vals),
        mean=sum(vals) / len(vals),
        maximum=max(vals),
        last=vals[-1],
        anomalies=anomalies,
    )
