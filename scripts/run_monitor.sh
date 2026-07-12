#!/usr/bin/env bash
# Convenience launcher for the anomaly monitor.
# Usage: ./scripts/run_monitor.sh [--demo] [extra args...]
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -m ai_innovations.src.main monitor "$@"
