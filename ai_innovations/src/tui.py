"""Rich terminal UI for AI-Kernel-Driver.

An optional, premium-feeling TUI layer built on top of `rich`. Everything in
here is best-effort eye candy: if `rich` is not installed the callers fall back
to the plain ANSI renderers in :mod:`main`, so this module never becomes a hard
dependency.

It provides three surfaces:

* :func:`monitor_dashboard`   -- a live, self-updating monitoring dashboard with
  metric gauges, sparklines, a rolling event table, and a run progress bar.
* :func:`consistency_report`  -- a scored panel for LLM self-consistency with an
  agreement meter, risk badge, and answer distribution.
* :func:`main_menu`           -- an interactive launcher menu.

All colors and layout are self-contained; no assets, no network.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

try:  # rich is optional -- the whole module degrades gracefully without it.
    from rich.align import Align
    from rich.box import HEAVY, ROUNDED
    from rich.console import Console, Group
    from rich.live import Live
    from rich.panel import Panel
    from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.text import Text

    _RICH = True
except Exception:  # pragma: no cover - environment dependent
    _RICH = False

if TYPE_CHECKING:  # pragma: no cover
    from ai_innovations.src.consistency import ConsistencyResult

# Import the domain logic lazily-safe (these have zero third-party deps).
try:
    from ai_innovations.src.anomaly import RollingAnomalyDetector
    from ai_innovations.src.monitor import (
        METRIC_NAMES,
        psutil_available,
        sample_live,
        synthetic_stream,
    )
except ImportError:  # pragma: no cover - direct-script fallback
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from ai_innovations.src.anomaly import RollingAnomalyDetector
    from ai_innovations.src.monitor import (
        METRIC_NAMES,
        psutil_available,
        sample_live,
        synthetic_stream,
    )


# --------------------------------------------------------------------------- #
#  Palette + small helpers
# --------------------------------------------------------------------------- #

BRAND = "#7c9cf5"       # periwinkle -- the product accent
BRAND_DIM = "#4a5a8a"
GOOD = "#5fd7a7"        # mint
WARN = "#f5c26b"        # amber
BAD = "#ff6b7a"         # coral
MUTED = "#6b7280"       # slate
INK = "#c9d3e8"         # soft foreground

_SPARK = "▁▂▃▄▅▆▇█"
_BAR_FULL = "█"
_BAR_PARTIAL = "▉▊▋▌▍▎▏"

# Per-metric display config: label, unit, "hot" threshold used for gauge color.
_METRIC_META = {
    "cpu": ("CPU", "%", 100.0, 85.0),
    "memory": ("Memory", "%", 100.0, 90.0),
    "disk": ("Disk", "%", 100.0, 92.0),
    "load": ("Load", "", 8.0, 4.0),  # load has no fixed ceiling; scale to 8 for the bar
}


def rich_available() -> bool:
    """True when the `rich` library imported successfully."""
    return _RICH


def _sparkline(values, width: int = 24) -> str:
    """Render a compact unicode sparkline for the last ``width`` values."""
    if not values:
        return " " * width
    tail = list(values)[-width:]
    lo = min(tail)
    hi = max(tail)
    span = (hi - lo) or 1.0
    out = []
    for v in tail:
        idx = int((v - lo) / span * (len(_SPARK) - 1))
        out.append(_SPARK[max(0, min(len(_SPARK) - 1, idx))])
    return "".join(out).rjust(width)


def _gauge(fraction: float, width: int = 18) -> str:
    """A smooth horizontal bar using sub-cell block characters."""
    fraction = max(0.0, min(1.0, fraction))
    filled = fraction * width
    full = int(filled)
    rem = filled - full
    bar = _BAR_FULL * full
    if full < width and rem > 0:
        bar += _BAR_PARTIAL[min(len(_BAR_PARTIAL) - 1, int(rem * len(_BAR_PARTIAL)))]
    return bar.ljust(width, "░")


def _metric_color(name: str, value: float) -> str:
    _, _, ceiling, hot = _METRIC_META[name]
    if value >= hot:
        return BAD
    if value >= hot * 0.75:
        return WARN
    return GOOD


# --------------------------------------------------------------------------- #
#  Monitor dashboard
# --------------------------------------------------------------------------- #


def _banner(source: str, window: int, threshold: float) -> Panel:
    title = Text()
    title.append("  ◆ ", style=f"bold {BRAND}")
    title.append("AI-KERNEL-DRIVER", style="bold white")
    title.append("  live monitor", style=f"italic {MUTED}")
    meta = Text(justify="right")
    meta.append(f"source {source}", style=INK)
    meta.append("   ")
    meta.append(f"window {window}", style=MUTED)
    meta.append("   ")
    meta.append(f"threshold {threshold:g}σ", style=MUTED)
    grid = Table.grid(expand=True)
    grid.add_column(justify="left", ratio=1)
    grid.add_column(justify="right", ratio=1)
    grid.add_row(title, meta)
    return Panel(grid, box=HEAVY, border_style=BRAND, padding=(0, 1))


def _gauges_panel(latest, history) -> Panel:
    tbl = Table.grid(expand=True, padding=(0, 1))
    tbl.add_column(justify="left", width=8)
    tbl.add_column(justify="left", width=20)
    tbl.add_column(justify="right", width=9)
    tbl.add_column(justify="left", ratio=1)
    for name in METRIC_NAMES:
        label, unit, ceiling, _ = _METRIC_META[name]
        value = latest[name]
        frac = value / ceiling if ceiling else 0.0
        color = _metric_color(name, value)
        bar = Text(_gauge(frac), style=color)
        reading = Text(f"{value:6.1f}{unit}", style=f"bold {color}")
        spark = Text(_sparkline(history[name], 26), style=BRAND)
        tbl.add_row(Text(label, style=INK), bar, reading, spark)
    return Panel(tbl, title="[bold]metrics[/bold]", title_align="left",
                 box=ROUNDED, border_style=BRAND_DIM, padding=(1, 1))


def _events_panel(rows, anomalies: int) -> Panel:
    tbl = Table(box=ROUNDED, expand=True, border_style=BRAND_DIM, header_style=f"bold {BRAND}")
    tbl.add_column("#", justify="right", width=4, style=MUTED)
    tbl.add_column("cpu", justify="right", width=7)
    tbl.add_column("mem", justify="right", width=7)
    tbl.add_column("disk", justify="right", width=7)
    tbl.add_column("load", justify="right", width=7)
    tbl.add_column("status", justify="left", ratio=1)
    for r in rows[-11:]:
        if r["flags"]:
            status = Text("● " + "  ".join(r["flags"]), style=f"bold {BAD}")
        else:
            status = Text("● ok", style=GOOD)
        tbl.add_row(
            str(r["i"]),
            f"{r['cpu']:.1f}",
            f"{r['memory']:.1f}",
            f"{r['disk']:.1f}",
            f"{r['load']:.2f}",
            status,
        )
    subtitle = Text()
    subtitle.append(f" {anomalies} ", style=f"bold white on {BAD}" if anomalies else f"bold white on {GOOD}")
    subtitle.append(" anomaly window(s) flagged", style=MUTED)
    return Panel(tbl, title="[bold]event stream[/bold]", title_align="left",
                 subtitle=subtitle, subtitle_align="right",
                 box=ROUNDED, border_style=BRAND_DIM, padding=(0, 1))


def monitor_dashboard(args) -> int:
    """Run the monitor loop inside a live, self-updating rich dashboard."""
    console = Console()
    use_demo = args.demo or not psutil_available()
    if args.demo:
        source = "synthetic"
    elif not psutil_available():
        source = "synthetic (no psutil)"
    else:
        source = "live host"

    detectors = {
        name: RollingAnomalyDetector(
            window=args.window, threshold=args.threshold, min_samples=args.min_samples
        )
        for name in METRIC_NAMES
    }
    history = {name: [] for name in METRIC_NAMES}
    rows = []
    anomalies = 0
    stream = synthetic_stream(args.samples, seed=args.seed) if use_demo else None

    progress = Progress(
        SpinnerColumn(style=BRAND),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=None, complete_style=BRAND, finished_style=GOOD),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        expand=True,
    )
    task = progress.add_task("sampling", total=args.samples)

    def render():
        latest = {n: (history[n][-1] if history[n] else 0.0) for n in METRIC_NAMES}
        return Group(
            _banner(source, args.window, args.threshold),
            _gauges_panel(latest, history),
            _events_panel(rows, anomalies),
            Panel(progress, box=ROUNDED, border_style=BRAND_DIM, padding=(0, 1)),
        )

    with Live(render(), console=console, refresh_per_second=30, screen=False) as live:
        for i in range(args.samples):
            if use_demo:
                sample = next(stream)
            else:
                sample = sample_live()
            values = sample.as_dict()
            flags = []
            for name in METRIC_NAMES:
                history[name].append(values[name])
                result = detectors[name].update(values[name])
                if result.is_anomaly:
                    flags.append(f"{name}·z{result.zscore:+.1f}")
            if flags:
                anomalies += 1
            rows.append({"i": i, "flags": flags, **values})
            progress.update(task, completed=i + 1)
            live.update(render())
            if use_demo:
                time.sleep(min(0.06, 1.5 / max(1, args.samples)))
            elif i < args.samples - 1:
                time.sleep(args.interval)

    verdict = Text()
    if anomalies:
        verdict.append(" ⚠ ", style=f"bold white on {WARN}")
        verdict.append(f"  {anomalies} anomaly window(s) flagged", style=WARN)
    else:
        verdict.append(" ✓ ", style=f"bold white on {GOOD}")
        verdict.append("  all clear, no anomalies", style=GOOD)
    console.print(Panel(
        Align.center(verdict),
        title=f"[bold {BRAND}]summary[/]",
        subtitle=f"[dim]{args.samples} samples analysed[/dim]",
        box=HEAVY, border_style=BRAND, padding=(0, 2),
    ))
    return 0


# --------------------------------------------------------------------------- #
#  Consistency report
# --------------------------------------------------------------------------- #

_RISK_STYLE = {"low": GOOD, "medium": WARN, "high": BAD}
_RISK_LABEL = {"low": "LOW RISK", "medium": "MEDIUM RISK", "high": "HIGH RISK"}


def consistency_report(result: "ConsistencyResult") -> int:
    """Render an LLM self-consistency result as a scored rich report."""
    console = Console()
    risk_color = _RISK_STYLE[result.risk]

    # Header + risk badge.
    head = Table.grid(expand=True)
    head.add_column(justify="left", ratio=1)
    head.add_column(justify="right")
    title = Text()
    title.append("◆ ", style=f"bold {BRAND}")
    title.append("self-consistency", style="bold white")
    title.append("  hallucination signal", style=f"italic {MUTED}")
    badge = Text(f" {_RISK_LABEL[result.risk]} ", style=f"bold white on {risk_color}")
    head.add_row(title, badge)

    # Meters for the two headline scores.
    meters = Table.grid(expand=True, padding=(0, 1))
    meters.add_column(width=14, justify="left")
    meters.add_column(width=24, justify="left")
    meters.add_column(justify="right", width=8)

    def meter(label, frac, color):
        meters.add_row(
            Text(label, style=INK),
            Text(_gauge(frac, 22), style=color),
            Text(f"{frac:.0%}", style=f"bold {color}"),
        )

    agree_c = GOOD if result.agreement >= 0.75 else WARN if result.agreement >= 0.45 else BAD
    jac_c = GOOD if result.mean_jaccard >= 0.6 else WARN if result.mean_jaccard >= 0.3 else BAD
    meter("agreement", result.agreement, agree_c)
    meter("mean jaccard", result.mean_jaccard, jac_c)
    ent_c = GOOD if result.entropy <= 0.3 else WARN if result.entropy <= 0.6 else BAD
    meter("entropy", result.entropy, ent_c)

    stats = Text()
    stats.append(f"  {result.n} samples", style=INK)
    stats.append(f"  ·  {result.unique} unique", style=MUTED)
    stats.append("\n  majority: ", style=MUTED)
    maj = result.majority_answer
    stats.append((maj[:60] + "…") if len(maj) > 60 else maj, style=f"bold {INK}")

    # Distribution table.
    dist = Table(box=ROUNDED, expand=True, border_style=BRAND_DIM, header_style=f"bold {BRAND}")
    dist.add_column("answer", justify="left", ratio=1)
    dist.add_column("count", justify="right", width=6)
    dist.add_column("share", justify="left", width=16)
    total = result.n or 1
    for ans, cnt in sorted(result.distribution.items(), key=lambda kv: -kv[1]):
        frac = cnt / total
        shown = (ans[:44] + "…") if len(ans) > 44 else (ans or "∅")
        dist.add_row(
            Text(shown, style=INK),
            str(cnt),
            Text(_gauge(frac, 12), style=BRAND),
        )

    body = Group(
        Panel(head, box=HEAVY, border_style=BRAND, padding=(0, 1)),
        Panel(Group(meters, stats), title="[bold]scores[/bold]", title_align="left",
              box=ROUNDED, border_style=BRAND_DIM, padding=(1, 1)),
        Panel(dist, title="[bold]answer distribution[/bold]", title_align="left",
              box=ROUNDED, border_style=BRAND_DIM, padding=(0, 1)),
    )
    console.print(body)
    return 0


# --------------------------------------------------------------------------- #
#  Interactive menu
# --------------------------------------------------------------------------- #


def main_menu() -> "list[str] | None":
    """Show an interactive launcher; return an argv list for :func:`main.main`.

    Returns ``None`` if the user chose to quit.
    """
    console = Console()
    logo = Text()
    logo.append("\n   ◆ AI-KERNEL-DRIVER\n", style=f"bold {BRAND}")
    logo.append("   AI-enhanced kernel monitoring & LLM self-consistency\n", style=MUTED)
    console.print(Panel(logo, box=HEAVY, border_style=BRAND, padding=(0, 2)))

    menu = Table(box=ROUNDED, expand=False, border_style=BRAND_DIM, show_header=False, padding=(0, 2))
    menu.add_column(justify="right", style=f"bold {BRAND}", width=3)
    menu.add_column(justify="left")
    menu.add_row("1", Text("Monitor  ", style="bold white") + Text("live anomaly dashboard (demo)", style=MUTED))
    menu.add_row("2", Text("Monitor  ", style="bold white") + Text("live host metrics (psutil)", style=MUTED))
    menu.add_row("3", Text("Consistency  ", style="bold white") + Text("score a set of LLM answers", style=MUTED))
    menu.add_row("q", Text("Quit", style=MUTED))
    console.print(menu)

    choice = Prompt.ask(
        Text("  select", style=f"bold {BRAND}"),
        choices=["1", "2", "3", "q"],
        default="1",
        console=console,
    )
    if choice == "q":
        return None
    if choice == "1":
        return ["monitor", "--demo", "--samples", "24"]
    if choice == "2":
        return ["monitor", "--samples", "20"]
    # consistency -- collect answers interactively.
    console.print(Text("  enter candidate answers, blank line to finish:", style=MUTED))
    answers = []
    while True:
        line = Prompt.ask(Text(f"  answer {len(answers) + 1}", style=BRAND), default="", console=console)
        if not line.strip():
            break
        answers.append(line)
    if not answers:
        console.print(Text("  no answers given.", style=WARN))
        return None
    argv = ["consistency"]
    for a in answers:
        argv += ["--answer", a]
    return argv
