"""System metric sampling for the anomaly monitor.

Reads live host metrics through :mod:`psutil` when it is available, and always
offers a deterministic synthetic stream so the tool (and its screenshots) run
anywhere, CI included. The metrics are deliberately simple and universal:
CPU %, memory %, disk %, and the 1-minute load average.
"""

from __future__ import annotations

import os
import random
from dataclasses import dataclass

# psutil is a C-extension backend used only for *live* host sampling. Demo mode,
# the consistency command, and CI never touch the host, so we defer the import
# until it is actually needed -- this keeps ``--demo`` and ``consistency`` cold
# starts free of psutil's load cost and works fine when psutil is absent.
_psutil = None
_psutil_probed = False


def _load_psutil():
    """Import psutil at most once, caching both success and failure."""
    global _psutil, _psutil_probed
    if not _psutil_probed:
        try:
            import psutil as _mod
        except Exception:  # pragma: no cover - environment dependent
            _mod = None
        _psutil = _mod
        _psutil_probed = True
    return _psutil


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
    return _load_psutil() is not None


def sample_live() -> MetricSample:
    """Take one live reading from the host via psutil."""
    psutil = _load_psutil()
    if psutil is None:  # pragma: no cover - guarded by callers
        raise RuntimeError("psutil is not installed; use synthetic mode instead")
    try:
        load = psutil.getloadavg()[0]
    except (AttributeError, OSError):  # Windows / unsupported
        load = psutil.cpu_percent(interval=None) / 100.0
    # Use the filesystem root of the current drive so this works on Windows
    # (``C:\``) as well as POSIX (``/``); fall back gracefully if it is missing.
    disk_root = os.path.abspath(os.sep)
    try:
        disk_pct = float(psutil.disk_usage(disk_root).percent)
    except (OSError, ValueError):  # pragma: no cover - exotic/unmounted roots
        disk_pct = 0.0
    return MetricSample(
        cpu=float(psutil.cpu_percent(interval=None)),
        memory=float(psutil.virtual_memory().percent),
        disk=disk_pct,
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
