"""Selectable color themes for the AI-Kernel-Driver CLI.

A tiny, dependency-free palette layer so the two subcommands can share one
consistent look while still letting the user pick a *variant*:

* ``default`` -- the original green/red/yellow palette.
* ``mono``    -- no ANSI color at all; leans on bold/dim + text markers so the
  output stays readable in log files, ``grep`` pipelines, and NO_COLOR setups.
* ``neon``    -- high-contrast bright variant for dark terminals.

Themes are pure data: a mapping from a semantic *role* (``ok``, ``alert``,
``title`` ...) to an ANSI escape. Rendering code asks the theme to paint a role
and never hard-codes a color, so adding another variant is a one-line change.
"""

from __future__ import annotations

from dataclasses import dataclass

RESET = "\033[0m"

# Semantic roles the renderers ask for by name.
ROLES = ("title", "meta", "rule", "ok", "alert", "warn", "low", "medium", "high")

_PALETTES: dict[str, dict[str, str]] = {
    "default": {
        "title": "\033[1m",        # bold
        "meta": "\033[2m",         # dim
        "rule": "\033[2m",
        "ok": "\033[32m",          # green
        "alert": "\033[31m\033[1m",  # bold red
        "warn": "\033[33m",        # yellow
        "low": "\033[32m",
        "medium": "\033[33m",
        "high": "\033[31m",
    },
    "neon": {
        "title": "\033[1m\033[96m",   # bold bright-cyan
        "meta": "\033[38;5;244m",     # soft grey
        "rule": "\033[38;5;244m",
        "ok": "\033[92m",             # bright green
        "alert": "\033[1m\033[91m",   # bold bright red
        "warn": "\033[93m",           # bright yellow
        "low": "\033[92m",
        "medium": "\033[93m",
        "high": "\033[1m\033[91m",
    },
    # mono deliberately uses no color, only bold/dim emphasis.
    "mono": {
        "title": "\033[1m",
        "meta": "\033[2m",
        "rule": "\033[2m",
        "ok": "",
        "alert": "\033[1m",
        "warn": "",
        "low": "",
        "medium": "",
        "high": "\033[1m",
    },
}

THEME_NAMES = tuple(_PALETTES.keys())


@dataclass
class Theme:
    """A resolved theme that can paint a semantic role, honoring an on/off gate."""

    name: str
    enabled: bool = True

    @property
    def _palette(self) -> dict[str, str]:
        return _PALETTES[self.name]

    def paint(self, text: str, role: str) -> str:
        """Wrap ``text`` in the ANSI code for ``role`` (a no-op when disabled)."""
        if not self.enabled:
            return text
        code = self._palette.get(role, "")
        return f"{code}{text}{RESET}" if code else text


def get_theme(name: str, enabled: bool = True) -> Theme:
    """Return a :class:`Theme`; falls back to ``default`` for unknown names."""
    if name not in _PALETTES:
        name = "default"
    return Theme(name=name, enabled=enabled)
