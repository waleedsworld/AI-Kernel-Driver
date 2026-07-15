# AI-Kernel-Driver

<p align="center">
  <a href="https://github.com/waleedsworld/AI-Kernel-Driver/blob/main/LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-green.svg"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-blue.svg">
  <img alt="Dependencies: zero (core)" src="https://img.shields.io/badge/dependencies-zero%20(core)-brightgreen.svg">
  <img alt="Tests: 80 passing" src="https://img.shields.io/badge/tests-80%20passing-brightgreen.svg">
  <img alt="Platform: Linux | macOS | Windows" src="https://img.shields.io/badge/platform-linux%20%7C%20macOS%20%7C%20windows-lightgrey.svg">
  <img alt="Type: CLI + TUI" src="https://img.shields.io/badge/type-CLI%20%2B%20TUI-informational.svg">
</p>

> **Trust, but verify — your metrics *and* your models.**
> A tiny, dependency-light toolkit that watches your machine for the moment it starts
> misbehaving, and watches your language models for the moment *they* start making things up.

<p align="center">
  <img src="docs/media/demo.gif" alt="AI-Kernel-Driver running its live anomaly dashboard, breach forecaster, sparkline charts, and consistency scorer" width="100%">
</p>

<p align="center"><em>Live anomaly dashboard → breach forecasting → sparkline charts → hallucination scoring, all in one CLI.</em></p>

---

## Why this exists

Systems fail loudly *after* they've already been quietly drifting for a while. And LLMs
sound most confident right at the moment they've gone off the rails. Both problems have the
same shape: **you have a stream of readings, and you want to know which ones you can trust.**

`AI-Kernel-Driver` ships four small, honest tools for exactly that — no black boxes, no cloud,
no telemetry, just plain statistics you can read in an afternoon, running on your own metal.

---

## What's new in this release ✨

The core anomaly detector and self-consistency scorer are still here — but they've grown a
whole workshop of new tools around them:

| 🆕 Feature | What it does |
|-----------|--------------|
| 🔮 **`forecast`** | *Predicts* breaches before they happen — fits a rolling least-squares trend per metric and estimates how many samples until it crosses a redline. Wire `--fail-on-breach` into cron/CI to exit non-zero *before* the disk fills up. |
| 📈 **`chart`** | Draws every metric stream as a one-line terminal **sparkline** (`--ascii` for old terminals), with anomalies tinted red. |
| 🖥️ **Rich TUI** | On an interactive terminal (with `rich` installed) `monitor` becomes a **live dashboard** — animated gauges, rolling sparklines, a scrolling event stream, a progress bar, and a verdict panel. `aikd menu` gives you a keyboard-driven launcher. |
| 🎨 **Output variants** | `--json` (pipe into `jq`), `--plain` (grep/tail-friendly), and `--theme {default,neon,mono}` for the color table. |
| 🛡️ **Hardened CLI** | Honors `NO_COLOR`/`FORCE_COLOR`, degrades gracefully with no TTY, survives narrow terminals and broken pipes (`| head`), and prints clear errors instead of tracebacks. |
| 📦 **Zero-dep core** | `pip install ai-kernel-driver` now pulls **nothing**. `psutil` (live sampling) and `rich` (TUI) are opt-in extras. |
| ✅ **80 tests + CI** | A full unittest suite and a GitHub Actions workflow across Python 3.9–3.12. |

---

## The four tools

- 🩺 **`monitor`** — samples host metrics (CPU, memory, disk, load) and flags anomalies with a
  rolling **z-score** detector. It learns "normal" from a sliding window and shouts only when a
  reading strays past your sigma threshold — no training runs, no models to babysit.
- 🔮 **`forecast`** — the monitor tells you a reading is *already* bad; the forecaster tells you
  *when it's going to be*. It stays honest by refusing to call a trend it can't fit (low R² →
  `uncertain`, no ETA).
- 📈 **`chart`** — a bird's-eye sparkline view of every metric stream at once.
- 🧠 **`consistency`** — scores how much a set of LLM answers agree with *themselves*. Sample the
  same prompt a few times; if the answers collapse onto one, the model is confident — if they
  scatter, you've probably caught a hallucination in the wild.

> The name is aspirational — the anomaly engine is designed to be lean enough to one day sit
> close to the kernel. Today it lives comfortably in userspace where it's easy to run and easy
> to trust. What's in this repo *actually runs*; nothing here is a stub.

---

## Quickstart (zero to anomalies in ~60 seconds)

**Prerequisites:** Python 3.9+ and git. That's it — the core is dependency-free and the
self-contained `--demo` mode needs nothing installed.

```bash
git clone https://github.com/waleedsworld/AI-Kernel-Driver.git
cd AI-Kernel-Driver

# Run it right now — no install, no dependencies:
python3 -m ai_innovations.src.main monitor --demo
```

You'll see a table scroll by with a couple of planted spikes lighting up in red. 🚨

Prefer a real console command? Install the package (and pick your extras):

```bash
pip install -e .            # zero-dep core → the `aikd` command
pip install -e ".[live]"    # + psutil, for real host metrics
pip install -e ".[tui]"     # + rich, for the live dashboard & menu
pip install -e ".[all]"     # the works
```

Then:

```bash
aikd monitor --demo         # live dashboard (with the [tui] extra)
aikd menu                   # interactive launcher
```

---

## A picture of each tool

### 🖥️ The live monitor dashboard (`aikd monitor`)

With the `[tui]` extra on an interactive terminal, `monitor` renders a self-updating dashboard —
gauges, sparklines, a color-coded event stream, a progress bar, and a final verdict:

<p align="center">
  <img src="docs/media/dashboard.png" alt="The rich live monitor dashboard" width="90%">
</p>

Piped, redirected, `--plain`, or no `rich` installed? It falls straight back to the classic
plain table. Nothing breaks.

### 🔮 & 📈 Forecasting and sparklines (`aikd forecast`, `aikd chart`)

<p align="center">
  <img src="docs/media/forecast-chart.png" alt="The forecast table and sparkline charts" width="90%">
</p>

```console
$ aikd forecast --demo --samples 30
 metric      now        trend     r2     proj  redline   eta
    cpu     87.8     ^ rising   0.99    103.8     90.0   ~2.8 samples
 memory     60.0  ? uncertain   0.00     60.9     90.0   safe
   disk     88.5     ^ rising   1.00     94.5     95.0   ~10.9 samples
   load      0.0  ? uncertain   0.00      1.7      8.0   safe
summary: early warning: cpu projected to breach within 10 samples
```

---

## Output modes (pick your surface)

The same run renders however you need it — a glance, a log, or a script:

| Flag | Output | Good for |
|------|--------|----------|
| *(none)* | Rich TUI (if available) or themed color table | Watching interactively |
| `--plain` | Compact, uncolored one-line-per-sample | `grep`, `tail -f`, log files |
| `--json`  | Structured document | Piping into `jq`, dashboards, alerting |
| `--theme {default,neon,mono}` | Swaps the table palette | Matching your terminal |

```bash
# count flagged windows straight from the machine-readable stream
aikd monitor --demo --json | jq '.anomaly_windows'

# high-contrast theme for dark terminals
aikd monitor --demo --theme neon

# forecast as a CI gate — exits non-zero if a breach is projected
aikd forecast --demo --fail-on-breach || echo "heads up: a breach is coming"
```

---

## How the magic works (no magic, just stats)

**Anomalies (`monitor`).** For each new reading, the detector compares it to the mean and
standard deviation of the recent window. If it's more than `--threshold` sigma away — and we've
seen at least `--min-samples` readings to trust the baseline — it's an anomaly. A reading only
joins the "normal" baseline *after* it's been judged, so a spike can't quietly poison its own verdict.

**Forecasts (`forecast`).** It fits `value = slope · sample + intercept` over a window, then solves
for the sample index where that line crosses the redline. A metric is only called `rising`/`falling`
when the fit is trustworthy (`r² ≥ 0.25`); noisier series are reported `uncertain` with no ETA — the
tool would rather say "I don't know" than cry wolf.

**Consistency (`consistency`).** It normalizes a batch of answers, then combines exact-match
**agreement**, mean pairwise **Jaccard** overlap, and answer **entropy** into a single low/medium/high
hallucination-risk verdict. Unanimous answers score low; scattered ones score high.

```bash
aikd consistency --answer "Paris" --answer "Paris" --answer "Lyon"
# hallucination : MEDIUM
```

---

## Running the tests

The engines are pure standard library, so the suite needs nothing extra:

```bash
python3 -m unittest discover -s ai_innovations/tests -v
```

**80 tests** cover warmup behaviour, spike detection, divide-by-zero safety, window bounds, the
full range of consistency outcomes, the forecaster's trend classification / breach-ETA maths /
honesty gating, the sparkline renderer, the selectable themes, terminal robustness, and an
end-to-end CLI pass. CI runs them across Python 3.9–3.12 on every push.

---

## Project layout

```
AI-Kernel-Driver/
├── ai_innovations/
│   ├── src/
│   │   ├── main.py          # the CLI (monitor + forecast + chart + consistency + menu)
│   │   ├── monitor.py       # metric sampling (psutil + deterministic synthetic stream)
│   │   ├── anomaly.py       # rolling z-score anomaly detector (pure stdlib)
│   │   ├── forecast.py      # least-squares trend + breach-ETA forecasting (pure stdlib)
│   │   ├── sparkline.py     # terminal sparkline rendering (pure stdlib)
│   │   ├── consistency.py   # LLM self-consistency scoring (pure stdlib)
│   │   ├── themes.py        # selectable color themes (default/neon/mono)
│   │   ├── terminal.py      # TTY / NO_COLOR / width / broken-pipe helpers
│   │   └── tui.py           # the optional rich dashboard, report & menu
│   └── tests/               # 80-test unittest suite
├── scripts/run_monitor.sh   # convenience launcher
├── packaging/homebrew/      # a Homebrew formula
├── docs/media/              # the demo GIF, tape & stills
├── pyproject.toml           # installable → the `aikd` command
├── CHANGELOG.md · CITATION.cff
└── README.md
```

---

## Live demo

No hosted instance yet — **deploying soon**. In the meantime the `--demo` mode is a complete,
deterministic tour of every feature with zero setup:

```bash
python3 -m ai_innovations.src.main monitor --demo
```

The GIF at the top of this README is a real recording of that session (regenerate it any time with
[`vhs docs/media/demo.tape`](https://github.com/charmbracelet/vhs)).

---

## License

MIT — see [LICENSE](LICENSE). Watch your metrics. Watch your models. Trust the numbers you can read. 🩺
