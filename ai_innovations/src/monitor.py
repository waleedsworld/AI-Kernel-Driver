"""System metric sampling for the anomaly monitor.

Reads live host metrics through :mod:`psutil` when it is available, and always
offers a deterministic synthetic stream so the tool (and its screenshots) run
anywhere, CI included. The metrics are deliberately simple and universal:
CPU %, memory %, disk %, and the 1-minute load average.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

try:  # psutil is the real backend; the demo mode works without it.
    import psutil
except Exception:  # pragma: no cover - environment dependent
    psutil = None


METRIC_NAMES = ("cpu", "memory", "disk", "load")


@dataclass
class MetricSample:
    cpu: float
    memory: float
    disk: float
    load: float

    def as_dict(self) -> dict[str, float]:
        return {
            "cpu": self.cpu,
            "memory": self.memory,
            "disk": self.disk,
            "load": self.load,
        }


def psutil_available() -> bool:
    return psutil is not None


def sample_live() -> MetricSample:
    """Take one live reading from the host via psutil."""
    if psutil is None:  # pragma: no cover - guarded by callers
        raise RuntimeError("psutil is not installed; use synthetic mode instead")
    try:
        load = psutil.getloadavg()[0]
    except (AttributeError, OSError):  # Windows / unsupported
        load = psutil.cpu_percent(interval=None) / 100.0
    return MetricSample(
        cpu=float(psutil.cpu_percent(interval=None)),
        memory=float(psutil.virtual_memory().percent),
        disk=float(psutil.disk_usage("/").percent),
        load=float(load),
    )


def synthetic_stream(
    count: int,
    seed: int = 7,
    inject_anomalies: bool = True,
):
    """Yield ``count`` deterministic synthetic samples with a few planted spikes.

    Great for demos and tests: the same seed always produces the same stream,
    and the planted spikes give the anomaly detector something to catch.
    """
    rng = random.Random(seed)
    spike_at = set()
    if inject_anomalies and count >= 10:
        spike_at = {count // 3, (2 * count) // 3, count - 2}

    for i in range(count):
        cpu = rng.gauss(22, 4)
        mem = rng.gauss(58, 2)
        disk = rng.gauss(71, 0.5)
        load = rng.gauss(1.1, 0.2)
        if i in spike_at:
            cpu += rng.uniform(45, 60)
            load += rng.uniform(2.5, 4.0)
        yield MetricSample(
            cpu=max(0.0, min(100.0, cpu)),
            memory=max(0.0, min(100.0, mem)),
            disk=max(0.0, min(100.0, disk)),
            load=max(0.0, load),
        )
