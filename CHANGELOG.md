# Changelog

All notable changes to **AI-Kernel-Driver** are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- **Core install is now dependency-free.** `psutil` moved to an optional `live` extra
  (`pip install "ai-kernel-driver[live]"`). Installing the base package gives you the full
  CLI and the deterministic `--demo` stream with zero third-party dependencies.

### Added
- PyPI-ready packaging metadata: trove classifiers, project URLs, and expanded keywords.
- README badges, a `pipx` one-liner install path, and a Homebrew formula
  (`packaging/homebrew/ai-kernel-driver.rb`).
- `CITATION.cff` so the self-consistency tooling is easy to cite.

## [0.2.0]

### Added
- `monitor` subcommand — samples host metrics (CPU, memory, disk, load) and flags anomalies
  with a rolling z-score detector. Live mode via `psutil`; dependency-free synthetic `--demo`
  stream.
- `consistency` subcommand — scores LLM answer self-agreement (agreement, mean Jaccard,
  entropy) into a `LOW`/`MEDIUM`/`HIGH` hallucination-risk bucket.
- `aikd` console entry point.
- `unittest` suite (12 tests) covering warmup, spike detection, divide-by-zero safety,
  window bounds, and the full range of consistency outcomes.

[Unreleased]: https://github.com/waleedsworld/AI-Kernel-Driver/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/waleedsworld/AI-Kernel-Driver/releases/tag/v0.2.0
