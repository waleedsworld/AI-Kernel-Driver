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
    from ai_innovations.src.monitor import (
        METRIC_NAMES,
        psutil_available,
        sample_live,
        synthetic_stream,
    )
except ImportError:  # pragma: no cover - direct-script fallback
    import os

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from ai_innovations.src.anomaly import RollingAnomalyDetector
    from ai_innovations.src.consistency import self_consistency
    from ai_innovations.src.monitor import (
        METRIC_NAMES,
        psutil_available,
        sample_live,
        synthetic_stream,
    )

__version__ = "0.2.0"

# ----------------------------- pretty printing ------------------------------

RESET = "\033[0m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BOLD = "\033[1m"


def _c(text: str, color: str, enabled: bool) -> str:
    return f"{color}{text}{RESET}" if enabled else text


# ------------------------------- monitor cmd --------------------------------


def cmd_monitor(args: argparse.Namespace) -> int:
    color = sys.stdout.isatty() and not args.no_color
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

    print(_c(f"AI-Kernel-Driver monitor  v{__version__}", BOLD, color))
    print(_c(f"source: {source}  |  window={args.window}  threshold={args.threshold}sigma", DIM, color))
    print(_c(f"{'#':>3}  {'cpu%':>7} {'mem%':>7} {'disk%':>7} {'load':>7}   flags", DIM, color))

    anomalies = 0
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
                flags.append(f"{name}(z{result.zscore:+.1f})")

        line = (
            f"{i:>3}  {values['cpu']:>7.1f} {values['memory']:>7.1f} "
            f"{values['disk']:>7.1f} {values['load']:>7.2f}   "
        )
        if flags:
            anomalies += 1
            line += _c("!! " + " ".join(flags), RED + BOLD, color)
        else:
            line += _c("ok", GREEN, color)
        print(line)

    verdict = _c(
        f"{anomalies} anomaly window(s) flagged",
        YELLOW if anomalies else GREEN,
        color,
    )
    print(_c("-" * 48, DIM, color))
    print(f"summary: {args.samples} samples, {verdict}")
    return 0


# ----------------------------- consistency cmd ------------------------------


def cmd_consistency(args: argparse.Namespace) -> int:
    color = sys.stdout.isatty() and not args.no_color

    answers: list[str] = []
    if args.file:
        with open(args.file, "r", encoding="utf-8") as fh:
            answers = [line.rstrip("\n") for line in fh if line.strip()]
    if args.answer:
        answers.extend(args.answer)
    if not answers:
        print("error: provide answers with --answer (repeatable) or --file", file=sys.stderr)
        return 2

    result = self_consistency(answers)

    if args.json:
        print(json.dumps(result.__dict__, indent=2))
        return 0

    risk_color = {"low": GREEN, "medium": YELLOW, "high": RED}[result.risk]
    print(_c(f"AI-Kernel-Driver consistency  v{__version__}", BOLD, color))
    print(f"  samples        : {result.n}  ({result.unique} unique)")
    print(f"  agreement      : {result.agreement:.0%}")
    print(f"  mean jaccard   : {result.mean_jaccard:.2f}")
    print(f"  answer entropy : {result.entropy:.2f}")
    print(f"  majority answer: {result.majority_answer!r}")
    print("  hallucination  : " + _c(result.risk.upper(), risk_color + BOLD, color))
    return 0


# --------------------------------- parser -----------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aikd",
        description="AI-Enhanced Kernel Monitoring -- anomaly detection + LLM self-consistency.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    m = sub.add_parser("monitor", help="watch system metrics and flag anomalies")
    m.add_argument("--samples", type=int, default=40, help="number of samples to read")
    m.add_argument("--interval", type=float, default=1.0, help="seconds between live samples")
    m.add_argument("--window", type=int, default=20, help="rolling baseline window size")
    m.add_argument("--threshold", type=float, default=3.0, help="z-score anomaly threshold")
    m.add_argument("--min-samples", type=int, default=8, help="warmup samples before flagging")
    m.add_argument("--demo", action="store_true", help="use the deterministic synthetic stream")
    m.add_argument("--seed", type=int, default=7, help="seed for the synthetic stream")
    m.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    m.set_defaults(func=cmd_monitor)

    c = sub.add_parser("consistency", help="score LLM answer agreement (hallucination signal)")
    c.add_argument("--answer", action="append", help="one candidate answer (repeatable)")
    c.add_argument("--file", help="read one answer per line from a file")
    c.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    c.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    c.set_defaults(func=cmd_consistency)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
