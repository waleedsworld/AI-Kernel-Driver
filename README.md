# AI-Kernel-Driver

**AI-Enhanced Kernel Monitoring** — a tiny, dependency-light toolkit that watches your
machine for the moments it starts misbehaving, and watches your language models for the
moments *they* start making things up. Two flavours of "is this reading actually trustworthy?",
one little CLI.

No black boxes, no cloud, no telemetry. Just plain statistics you can read in an afternoon,
running on your own metal.

![AI-Kernel-Driver in action](docs/media/demo.png)

---

## Why this exists

Systems fail loudly *after* they've already been quietly drifting for a while. And LLMs
sound most confident right at the moment they've gone off the rails. Both problems have the
same shape: **you have a stream of readings, and you want to know which ones you can trust.**

`AI-Kernel-Driver` ships two small, honest tools for exactly that:

- 🩺 **`monitor`** — samples host metrics (CPU, memory, disk, load) and flags anomalies with a
  rolling **z-score** detector. It learns "normal" from a sliding window and shouts only when a
  reading strays past your sigma threshold — no training runs, no models to babysit.
- 🧠 **`consistency`** — scores how much a set of LLM answers agree with *themselves*. Sample the
  same prompt a few times; if the answers collapse onto one, the model is confident, and if they
  scatter, you've probably caught a hallucination in the wild. This is the classic
  **self-consistency** idea turned into three numbers you can act on.

> The name is aspirational — the anomaly engine is designed to be lean enough to one day sit
> close to the kernel. Today it lives comfortably in userspace where it's easy to run and easy
> to trust. What's in this repo *actually runs*; nothing here is a stub.

---

## Quickstart (zero to anomalies in ~60 seconds)

### Prerequisites

- **Python 3.9 or newer** — check with `python3 --version`. ([Download here](https://www.python.org/downloads/) if you need it.)
- **git** — to grab the code.
- That's it. Live monitoring uses [`psutil`](https://pypi.org/project/psutil/); everything also
  runs in a self-contained `--demo` mode with **no dependencies at all**.

### 1. Get the code

```bash
git clone https://github.com/waleedsworld/AI-Kernel-Driver.git
cd AI-Kernel-Driver
```

### 2. (Recommended) make a virtual environment

Keeps this project's packages from tangling with the rest of your system.

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
```

### 3. Install

```bash
pip install -r requirements.txt   # just psutil
```

Prefer a real console command? Install the package itself and get the `aikd` command:

```bash
pip install -e .
aikd --help
```

### 4. Run it

No install, no dependencies — the demo stream works out of the box:

```bash
python3 -m ai_innovations.src.main monitor --demo
```

You'll see a live table scroll by with a couple of planted spikes lighting up in red. 🚨

---

## Using the monitor

Watch your **actual machine** (needs `psutil`):

```bash
python3 -m ai_innovations.src.main monitor --samples 60 --interval 1.0
```

Or via the helper script:

```bash
./scripts/run_monitor.sh --samples 60
```

Handy knobs:

| Flag | Default | What it does |
|------|---------|--------------|
| `--samples`      | `40`  | How many readings to take |
| `--interval`     | `1.0` | Seconds between **live** samples |
| `--window`       | `20`  | Size of the rolling "what's normal" window |
| `--threshold`    | `3.0` | Z-score at which a reading is called an anomaly |
| `--min-samples`  | `8`   | Warmup readings before it's allowed to flag anything |
| `--demo`         | off   | Use the deterministic synthetic stream (no psutil needed) |
| `--seed`         | `7`   | Seed for the synthetic stream |

**How the flagging works:** for each new reading, the detector compares it to the mean and
standard deviation of the recent window. If it's more than `threshold` standard deviations away —
and we've seen at least `min-samples` readings to trust the baseline — it's an anomaly. A reading
only joins the "normal" baseline *after* it's been judged, so a spike can't quietly poison its
own verdict.

---

## Using the consistency scorer

Feed it a handful of answers the same prompt produced:

```bash
python3 -m ai_innovations.src.main consistency \
  --answer "The capital of France is Paris" \
  --answer "the capital of france is paris" \
  --answer "It is Paris" \
  --answer "The capital is Lyon"
```

Or point it at a file (one answer per line) and ask for JSON:

```bash
python3 -m ai_innovations.src.main consistency --file answers.txt --json
```

You get back:

- **agreement** — share of samples matching the majority answer.
- **mean jaccard** — average token overlap across every pair (catches "same idea, different words").
- **entropy** — normalised spread of the answer distribution (`0` = unanimous, `1` = chaos).
- **hallucination risk** — a friendly `LOW` / `MEDIUM` / `HIGH` bucket combining the above.

Unanimous, confident answers score `LOW`. A pile of contradictory ones scores `HIGH`. 🎯

---

## Project layout

```
AI-Kernel-Driver/
├── ai_innovations/
│   ├── src/
│   │   ├── main.py          # the CLI (monitor + consistency subcommands)
│   │   ├── monitor.py       # metric sampling (psutil + deterministic synthetic stream)
│   │   ├── anomaly.py       # rolling z-score anomaly detector (pure stdlib)
│   │   └── consistency.py   # LLM self-consistency scoring (pure stdlib)
│   └── tests/               # unittest suite for the two engines
├── scripts/run_monitor.sh   # convenience launcher
├── requirements.txt
├── pyproject.toml           # installable, gives you the `aikd` command
└── README.md
```

---

## Running the tests

The two engines are pure standard library, so the suite needs nothing extra:

```bash
python3 -m unittest discover -s ai_innovations/tests -v
```

Twelve tests cover warmup behaviour, spike detection, divide-by-zero safety, window bounds,
and the full range of consistency outcomes from unanimous to total disagreement.

---

## Live demo

Live demo — deploying soon. In the meantime, `--demo` mode gives you the full experience
locally with zero setup.

---

## License

[MIT](LICENSE) — do cool things with it.
