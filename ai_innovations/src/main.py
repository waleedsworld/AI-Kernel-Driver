#!/usr/bin/env python3
"""AI-Kernel-Driver -- command line entry point.

Two small tools under one roof:

* ``monitor``      -- watch host metrics and flag statistical anomalies.
* ``consistency``  -- score how much a set of LLM answers agree (a hallucination signal).

Run ``python -m ai_innovations.src.main --help`` to see it all.
"""

from __future__ import annotations

import argparse
import json
import sys
import time

try:  # Support both "python -m ai_innovations.src.main" and direct execution.
    from ai_innovations.src.anomaly import RollingAnomalyDetector
    from ai_innovations.src.consistency import self_consistency
    from ai_innovations.src.forecast import DEFAULT_BREACH, forecast_stream, trending_stream
    from ai_innovations.src.monitor import (
        METRIC_NAMES,
        MetricSample,
        psutil_available,
        sample_live,
        synthetic_stream,
    )
    from ai_innovations.src.sparkline import build_series_chart
    from ai_innovations.src.terminal import rule, should_colorize, terminal_width
    from ai_innovations.src.themes import THEME_NAMES, get_theme
except ImportError:  # pragma: no cover - direct-script fallback
    import os

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from ai_innovations.src.anomaly import RollingAnomalyDetector
    from ai_innovations.src.consistency import self_consistency
    from ai_innovations.src.forecast import DEFAULT_BREACH, forecast_stream, trending_stream
    from ai_innovations.src.monitor import (
        METRIC_NAMES,
        MetricSample,
        psutil_available,
        sample_live,
        synthetic_stream,
    )
    from ai_innovations.src.sparkline import build_series_chart
    from ai_innovations.src.terminal import rule, should_colorize, terminal_width
    from ai_innovations.src.themes import THEME_NAMES, get_theme

__version__ = "0.2.0"

# ----------------------------- pretty printing ------------------------------
# Low-level ANSI helpers used by the forecast/chart renderers. The monitor and
# consistency commands render through the richer ``themes`` module instead.

RESET = "\033[0m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BOLD = "\033[1m"


def _c(text: str, color: str, enabled: bool) -> str:
    return f"{color}{text}{RESET}" if enabled else text


def _want_rich(args: argparse.Namespace) -> bool:
    """Decide whether to use the rich TUI: opt-out via --plain, needs a TTY + rich."""
    if getattr(args, "plain", False):
        return False
    if not sys.stdout.isatty():
        return False
    try:
        from ai_innovations.src.tui import rich_available
    except Exception:
        return False
    return rich_available()


# ------------------------------- monitor cmd --------------------------------


def _iter_monitor_rows(args: argparse.Namespace, use_demo: bool):
    """Yield ``(index, values, flags)`` for each sample of a monitor run.

    Shared by every output variant so the detection logic lives in exactly one
    place regardless of how the run is finally rendered.
    """
    detectors = {
        name: RollingAnomalyDetector(
            window=args.window, threshold=args.threshold, min_samples=args.min_samples
        )
        for name in METRIC_NAMES
    }
    stream = synthetic_stream(args.samples, seed=args.seed) if use_demo else None

    for i in range(args.samples):
        if use_demo:
            sample = next(stream)
        else:
            sample = sample_live()
            if i < args.samples - 1:
                time.sleep(args.interval)

        values = sample.as_dict()
        flags = []
        for name in METRIC_NAMES:
            result = detectors[name].update(values[name])
            if result.is_anomaly:
                flags.append({"metric": name, "zscore": round(result.zscore, 2)})
        yield i, values, flags


def cmd_monitor(args: argparse.Namespace) -> int:
    # Rich TUI takes precedence on an interactive TTY (unless --json/--plain).
    if not args.json and _want_rich(args):
        from ai_innovations.src.tui import monitor_dashboard

        return monitor_dashboard(args)

    use_demo = args.demo or not psutil_available()

    if args.demo:
        source = "synthetic (--demo)"
    elif not psutil_available():
        source = "synthetic (psutil not installed)"
    else:
        source = "live host (psutil)"

    # --------------------- json variant (machine-readable) ---------------------
    if args.json:
        rows = []
        anomalies = 0
        for i, values, flags in _iter_monitor_rows(args, use_demo):
            if flags:
                anomalies += 1
            rows.append({"index": i, "metrics": values, "flags": flags})
        payload = {
            "tool": "monitor",
            "version": __version__,
            "source": source,
            "window": args.window,
            "threshold": args.threshold,
            "samples": args.samples,
            "anomaly_windows": anomalies,
            "rows": rows,
        }
        print(json.dumps(payload, indent=2))
        return 0

    # ----------------------- plain variant (compact, no color) -----------------
    if args.plain:
        anomalies = 0
        for i, values, flags in _iter_monitor_rows(args, use_demo):
            status = "ok"
            if flags:
                anomalies += 1
                status = "ANOMALY " + " ".join(
                    f"{f['metric']}(z{f['zscore']:+.1f})" for f in flags
                )
            print(
                f"{i} cpu={values['cpu']:.1f} mem={values['memory']:.1f} "
                f"disk={values['disk']:.1f} load={values['load']:.2f} {status}"
            )
        print(f"summary samples={args.samples} anomaly_windows={anomalies}")
        return 0

    # -------------------------- rich variant (themed table) --------------------
    theme = get_theme(args.theme, enabled=should_colorize(sys.stdout, args.no_color))
    print(theme.paint(f"AI-Kernel-Driver monitor  v{__version__}", "title"))
    print(theme.paint(
        f"source: {source}  |  window={args.window}  threshold={args.threshold}sigma"
        f"  |  theme={theme.name}",
        "meta",
    ))
    print(theme.paint(
        f"{'#':>3}  {'cpu%':>7} {'mem%':>7} {'disk%':>7} {'load':>7}   flags", "meta"
    ))

    anomalies = 0
    for i, values, flags in _iter_monitor_rows(args, use_demo):
        line = (
            f"{i:>3}  {values['cpu']:>7.1f} {values['memory']:>7.1f} "
            f"{values['disk']:>7.1f} {values['load']:>7.2f}   "
        )
        if flags:
            anomalies += 1
            marks = " ".join(f"{f['metric']}(z{f['zscore']:+.1f})" for f in flags)
            line += theme.paint("!! " + marks, "alert")
        else:
            line += theme.paint("ok", "ok")
        print(line)

    verdict = theme.paint(
        f"{anomalies} anomaly window(s) flagged",
        "warn" if anomalies else "ok",
    )
    print(theme.paint(rule(terminal_width()), "rule"))
    print(f"summary: {args.samples} samples, {verdict}")
    return 0


# ------------------------------- forecast cmd -------------------------------


def _parse_breach_overrides(items: list[str] | None) -> dict[str, float]:
    """Parse repeatable ``--breach metric=value`` flags into a dict."""
    overrides: dict[str, float] = {}
    for raw in items or []:
        if "=" not in raw:
            raise SystemExit(f"error: --breach expects metric=value, got {raw!r}")
        key, _, val = raw.partition("=")
        key = key.strip().lower()
        if key not in METRIC_NAMES:
            raise SystemExit(f"error: unknown metric {key!r} (choose from {', '.join(METRIC_NAMES)})")
        try:
            overrides[key] = float(val)
        except ValueError:
            raise SystemExit(f"error: --breach value for {key!r} must be a number, got {val!r}")
    return overrides


def _trend_glyph(trend: str, enabled: bool) -> str:
    glyphs = {"rising": ("^ rising", RED), "falling": ("v falling", GREEN),
              "flat": ("- flat", DIM), "uncertain": ("? uncertain", YELLOW)}
    text, col = glyphs[trend]
    return _c(f"{text:>11}", col, enabled)


def cmd_forecast(args: argparse.Namespace) -> int:
    color = should_colorize(sys.stdout, args.no_color)
    overrides = _parse_breach_overrides(args.breach)
    thresholds = {**DEFAULT_BREACH, **overrides}

    # Gather samples: from a file, the trending demo, or the live host.
    if args.file:
        samples = _load_samples_file(args.file)
        source = f"file ({args.file})"
    elif args.demo or not psutil_available():
        samples = trending_stream(args.samples, seed=args.seed)
        source = "synthetic drift (--demo)" if args.demo else "synthetic drift (psutil not installed)"
    else:
        samples = []
        for i in range(args.samples):
            samples.append(sample_live())
            if i < args.samples - 1:
                time.sleep(args.interval)
        source = "live host (psutil)"

    if not samples:
        print("error: no samples to forecast", file=sys.stderr)
        return 2

    results = forecast_stream(
        samples, thresholds=thresholds, horizon=args.horizon, window=args.window
    )

    if args.json:
        payload = {
            "source": source,
            "samples": len(samples),
            "horizon": args.horizon,
            "metrics": {name: r.as_dict() for name, r in results.items()},
            "breach_imminent": sorted(n for n, r in results.items() if r.will_breach),
        }
        print(json.dumps(payload, indent=2))
        breaching = payload["breach_imminent"]
        return 1 if (breaching and args.fail_on_breach) else 0

    print(_c(f"AI-Kernel-Driver forecast  v{__version__}", BOLD, color))
    print(_c(f"source: {source}  |  samples={len(samples)}  window={args.window or 'all'}  horizon=+{args.horizon}", DIM, color))
    header = f"{'metric':>7}  {'now':>7}  {'trend':>11}  {'r2':>5} {'proj':>8} {'redline':>8}   eta"
    print(_c(header, DIM, color))

    breaching = []
    for name in METRIC_NAMES:
        r = results[name]
        if r.eta_breach is None:
            eta = _c("safe", GREEN, color)
        elif r.eta_breach == 0.0:
            eta = _c("BREACHED", RED + BOLD, color)
        else:
            tag = f"~{r.eta_breach:.1f} samples"
            eta = _c(tag, (RED + BOLD) if r.will_breach else YELLOW, color)
        if r.will_breach:
            breaching.append(name)
        print(
            f"{name:>7}  {r.current:>7.1f}  {_trend_glyph(r.trend, color)}  "
            f"{r.r2:>5.2f} {r.projected:>8.1f} {r.threshold:>8.1f}   {eta}"
        )

    print(_c("-" * 60, DIM, color))
    if breaching:
        verdict = _c(
            f"early warning: {', '.join(breaching)} projected to breach within {args.horizon} samples",
            RED + BOLD, color,
        )
    else:
        verdict = _c("no breaches projected within horizon", GREEN, color)
    print(f"summary: {verdict}")
    return 1 if (breaching and args.fail_on_breach) else 0


def _load_samples_file(path: str) -> list[MetricSample]:
    """Load metric samples from a CSV or JSONL file.

    CSV: a header row naming columns (any of cpu, memory/mem, disk, load).
    JSONL: one JSON object per line with the same keys. Missing metrics
    default to 0.0. Auto-detected by extension, then by content sniffing.
    """
    import csv
    import os

    def _row_to_sample(row: dict) -> MetricSample:
        def g(*names):
            for k in names:
                if k in row and str(row[k]).strip() != "":
                    return float(row[k])
            return 0.0
        return MetricSample(
            cpu=g("cpu", "cpu%", "cpu_percent"),
            memory=g("memory", "mem", "mem%", "memory_percent"),
            disk=g("disk", "disk%", "disk_percent"),
            load=g("load", "load1", "loadavg"),
        )

    ext = os.path.splitext(path)[1].lower()
    samples: list[MetricSample] = []
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()

    is_jsonl = ext in (".jsonl", ".ndjson", ".json")
    if not is_jsonl and ext not in (".csv", ".tsv"):
        # Sniff: does the first non-blank line look like JSON?
        for line in text.splitlines():
            if line.strip():
                is_jsonl = line.lstrip().startswith("{")
                break

    if is_jsonl:
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            samples.append(_row_to_sample(json.loads(line)))
    else:
        reader = csv.DictReader(text.splitlines())
        for row in reader:
            samples.append(_row_to_sample({k.strip().lower(): v for k, v in row.items()}))
    return samples


# ----------------------------- consistency cmd ------------------------------


def cmd_consistency(args: argparse.Namespace) -> int:
    answers: list[str] = []
    if args.file:
        try:
            with open(args.file, "r", encoding="utf-8") as fh:
                answers = [line.rstrip("\n") for line in fh if line.strip()]
        except FileNotFoundError:
            print(f"error: no such file: {args.file}", file=sys.stderr)
            return 2
        except IsADirectoryError:
            print(f"error: {args.file} is a directory, not a file", file=sys.stderr)
            return 2
        except UnicodeDecodeError:
            print(f"error: {args.file} is not valid UTF-8 text", file=sys.stderr)
            return 2
        except OSError as exc:
            print(f"error: could not read {args.file}: {exc.strerror or exc}", file=sys.stderr)
            return 2
    if args.answer:
        answers.extend(args.answer)
    if not answers:
        print("error: provide answers with --answer (repeatable) or --file", file=sys.stderr)
        return 2

    result = self_consistency(answers)

    if args.json:
        print(json.dumps(result.__dict__, indent=2))
        return 0

    if args.plain:
        # Compact one-liner, ideal for logs and shell pipelines.
        print(
            f"consistency n={result.n} unique={result.unique} "
            f"agreement={result.agreement:.2f} jaccard={result.mean_jaccard:.2f} "
            f"entropy={result.entropy:.2f} risk={result.risk.upper()}"
        )
        return 0

    if _want_rich(args):
        from ai_innovations.src.tui import consistency_report

        return consistency_report(result)

    theme = get_theme(args.theme, enabled=should_colorize(sys.stdout, args.no_color))
    print(theme.paint(f"AI-Kernel-Driver consistency  v{__version__}", "title"))
    print(f"  samples        : {result.n}  ({result.unique} unique)")
    print(f"  agreement      : {result.agreement:.0%}")
    print(f"  mean jaccard   : {result.mean_jaccard:.2f}")
    print(f"  answer entropy : {result.entropy:.2f}")
    print(f"  majority answer: {result.majority_answer!r}")
    print("  hallucination  : " + theme.paint(result.risk.upper(), result.risk))
    return 0


# ------------------------------- chart cmd ----------------------------------


def cmd_chart(args: argparse.Namespace) -> int:
    """Collect a stream and draw each metric as a one-line sparkline."""
    color = should_colorize(sys.stdout, args.no_color)
    use_demo = args.demo or not psutil_available()

    if args.demo:
        source = "synthetic (--demo)"
    elif not psutil_available():
        source = "synthetic (psutil not installed)"
    else:
        source = "live host (psutil)"

    detectors = {
        name: RollingAnomalyDetector(
            window=args.window, threshold=args.threshold, min_samples=args.min_samples
        )
        for name in METRIC_NAMES
    }
    series: dict[str, list[float]] = {name: [] for name in METRIC_NAMES}
    flags: dict[str, list[bool]] = {name: [] for name in METRIC_NAMES}

    stream = synthetic_stream(args.samples, seed=args.seed) if use_demo else None
    for i in range(args.samples):
        if use_demo:
            sample = next(stream)
        else:
            sample = sample_live()
            if i < args.samples - 1:
                time.sleep(args.interval)
        values = sample.as_dict()
        for name in METRIC_NAMES:
            series[name].append(values[name])
            flags[name].append(detectors[name].update(values[name]).is_anomaly)

    units = {"cpu": "%", "memory": "%", "disk": "%", "load": ""}
    total_anomalies = 0

    print(_c(f"AI-Kernel-Driver chart  v{__version__}", BOLD, color))
    print(_c(f"source: {source}  |  {args.samples} samples  |  threshold={args.threshold}sigma", DIM, color))
    for name in METRIC_NAMES:
        chart = build_series_chart(
            name, series[name], anomaly_flags=flags[name], ascii_only=args.ascii
        )
        total_anomalies += chart.anomalies
        line = chart.format_line(unit=units[name])
        tint = (RED + BOLD) if chart.anomalies else GREEN
        # Colorize just the sparkline glyphs, leaving the stats readable.
        line = line.replace(chart.spark, _c(chart.spark, tint, color), 1)
        print(line)

    print(_c(rule(terminal_width()), DIM, color))
    verdict = _c(
        f"{total_anomalies} anomalous reading(s) across all metrics",
        YELLOW if total_anomalies else GREEN,
        color,
    )
    print(f"summary: {verdict}")
    return 0


# --------------------------------- parser -----------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aikd",
        description="AI-Enhanced Kernel Monitoring -- anomaly detection + LLM self-consistency.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=False)

    m = sub.add_parser("monitor", help="watch system metrics and flag anomalies")
    m.add_argument("--samples", type=int, default=40, help="number of samples to read")
    m.add_argument("--interval", type=float, default=1.0, help="seconds between live samples")
    m.add_argument("--window", type=int, default=20, help="rolling baseline window size")
    m.add_argument("--threshold", type=float, default=3.0, help="z-score anomaly threshold")
    m.add_argument("--min-samples", type=int, default=8, help="warmup samples before flagging")
    m.add_argument("--demo", action="store_true", help="use the deterministic synthetic stream")
    m.add_argument("--seed", type=int, default=7, help="seed for the synthetic stream")
    m.add_argument("--json", action="store_true", help="emit machine-readable JSON instead of the table")
    m.add_argument("--plain", action="store_true", help="compact, uncolored one-line-per-sample output")
    m.add_argument("--theme", choices=THEME_NAMES, default="default", help="color theme for the rich table")
    m.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    m.set_defaults(func=cmd_monitor)

    f = sub.add_parser("forecast", help="predict when a metric will breach its redline")
    f.add_argument("--samples", type=int, default=40, help="number of samples to gather")
    f.add_argument("--interval", type=float, default=1.0, help="seconds between live samples")
    f.add_argument("--window", type=int, default=0, help="trailing samples to fit (0 = all)")
    f.add_argument("--horizon", type=int, default=10, help="samples ahead to project")
    f.add_argument("--breach", action="append", metavar="METRIC=VALUE",
                   help="override a redline, e.g. --breach cpu=80 (repeatable)")
    f.add_argument("--file", help="forecast from a recorded CSV/JSONL metrics file")
    f.add_argument("--fail-on-breach", action="store_true",
                   help="exit non-zero if any metric is projected to breach (for CI/cron)")
    f.add_argument("--demo", action="store_true", help="use the deterministic drift stream")
    f.add_argument("--seed", type=int, default=7, help="seed for the synthetic drift stream")
    f.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    f.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    f.set_defaults(func=cmd_forecast)

    ch = sub.add_parser("chart", help="draw metric streams as terminal sparklines")
    ch.add_argument("--samples", type=int, default=40, help="number of samples to read")
    ch.add_argument("--interval", type=float, default=1.0, help="seconds between live samples")
    ch.add_argument("--window", type=int, default=20, help="rolling baseline window size")
    ch.add_argument("--threshold", type=float, default=3.0, help="z-score anomaly threshold")
    ch.add_argument("--min-samples", type=int, default=8, help="warmup samples before flagging")
    ch.add_argument("--demo", action="store_true", help="use the deterministic synthetic stream")
    ch.add_argument("--seed", type=int, default=7, help="seed for the synthetic stream")
    ch.add_argument("--ascii", action="store_true", help="use ASCII instead of unicode blocks")
    ch.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    ch.set_defaults(func=cmd_chart)

    c = sub.add_parser("consistency", help="score LLM answer agreement (hallucination signal)")
    c.add_argument("--answer", action="append", help="one candidate answer (repeatable)")
    c.add_argument("--file", help="read one answer per line from a file")
    c.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    c.add_argument("--plain", action="store_true", help="compact single-line summary for logs/pipelines")
    c.add_argument("--theme", choices=THEME_NAMES, default="default", help="color theme for the rich output")
    c.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    c.set_defaults(func=cmd_consistency)

    sub.add_parser("menu", help="interactive launcher (rich TUI)")

    return parser


def cmd_menu(argv: list[str] | None) -> int:
    """Interactive launcher: pick an action, then dispatch back into main."""
    try:
        from ai_innovations.src.tui import main_menu, rich_available
    except Exception:
        rich_available = lambda: False  # noqa: E731
    if not (sys.stdout.isatty() and rich_available()):
        print("menu needs an interactive terminal with 'rich' installed "
              "(pip install rich). Try: aikd monitor --demo", file=sys.stderr)
        return 2
    picked = main_menu()
    if picked is None:
        return 0
    return main(picked)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        # No command, or explicit `menu`, opens the interactive launcher when possible.
        if args.command is None or args.command == "menu":
            if args.command is None and not sys.stdout.isatty():
                parser.print_help()
                return 0
            return cmd_menu(argv)
        return args.func(args)
    except KeyboardInterrupt:
        # Ctrl-C during a live monitor loop: exit cleanly, no traceback.
        print("\ninterrupted", file=sys.stderr)
        return 130
    except BrokenPipeError:
        # Downstream consumer (e.g. `| head`) closed the pipe early.
        _silence_broken_pipe()
        return 0


def _silence_broken_pipe() -> None:
    """Swallow the follow-up BrokenPipeError Python raises at interpreter exit.

    Redirect the remaining stdout to /dev/null so the flush during shutdown does
    not print "Exception ignored in: ..." to stderr.
    """
    import os

    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except (OSError, ValueError):  # pragma: no cover - best effort
        pass


if __name__ == "__main__":
    raise SystemExit(main())
