"""Terminal-awareness helpers for robust CLI output.

Small, dependency-free utilities that make the command-line tools behave well
outside a friendly interactive shell: piped into ``head``, redirected to a file,
run inside CI with no TTY, on a narrow window, or on Windows. Everything here
degrades gracefully and never raises on a missing terminal.
"""

from __future__ import annotations

import os
import sys
from typing import IO

# Minimum sensible width; below this we still print but stop padding wide.
_MIN_WIDTH = 20
_DEFAULT_WIDTH = 80


def _env_flag(name: str) -> bool:
    """True when an env var is set to a non-empty, non-"0"/"false" value."""
    val = os.environ.get(name)
    if val is None:
        return False
    return val.strip().lower() not in ("", "0", "false", "no", "off")


def should_colorize(stream: IO[str] | None = None, no_color_flag: bool = False) -> bool:
    """Decide whether ANSI color is appropriate for ``stream``.

    Resolution order (first match wins):

    1. ``--no-color`` flag or the ``NO_COLOR`` convention (https://no-color.org)
       -> never color.
    2. ``FORCE_COLOR`` -> always color (useful for piping into a pager that
       understands ANSI).
    3. Otherwise color only when the stream is a real, connected TTY.
    """
    stream = stream if stream is not None else sys.stdout
    if no_color_flag or _env_flag("NO_COLOR"):
        return False
    if _env_flag("FORCE_COLOR"):
        return True
    try:
        return bool(stream.isatty())
    except (ValueError, AttributeError):  # closed stream / non-stream object
        return False


def terminal_width(default: int = _DEFAULT_WIDTH) -> int:
    """Best-effort terminal column count, clamped to a sane minimum.

    Honours ``COLUMNS`` and falls back to ``default`` when there is no TTY
    (pipes, CI, redirected output) instead of raising.
    """
    try:
        cols = os.get_terminal_size(sys.__stdout__.fileno()).columns
    except Exception:
        try:
            import shutil

            cols = shutil.get_terminal_size((default, 24)).columns
        except Exception:
            cols = default
    if not cols or cols < _MIN_WIDTH:
        # A width of 0 shows up when output is not a terminal; prefer the default.
        cols = default if (not cols or cols == 0) else _MIN_WIDTH
    return cols


def rule(width: int | None = None, char: str = "-", cap: int = 48) -> str:
    """A horizontal divider that never overflows a narrow terminal."""
    w = width if width is not None else terminal_width()
    return char * max(1, min(cap, w))
