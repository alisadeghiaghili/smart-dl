"""Console encoding hardening.

Windows consoles default to the ANSI code page (cp1252 on English
Windows, cp1256 on Persian Windows).  SmartDL prints glyphs that those
pages cannot encode — ``☕``, ``·``, ``✓``, emoji, and Persian text — so
the first rich write raises ``UnicodeEncodeError`` and the app dies at
startup (the frozen EXE already guarded against this in
``packaging/windows/entry.py``; this module makes the guard shared and
applies it to every entry point: ``python smart_dl.py``,
``python -m smart_dl``, ``smart-dl``, and the PyInstaller build).

Call :func:`ensure_utf8_stdio` before any console output.  It is a
no-op when the streams already encode UTF-8 and never raises.
"""

from __future__ import annotations

import sys

__all__ = ["ensure_utf8_stdio"]

_initialized = False


def ensure_utf8_stdio() -> None:
    """Reconfigure stdout/stderr to UTF-8 so non-ASCII output never raises.

    Only streams that are not already UTF-8 are touched; streams without
    a :meth:`~io.TextIOWrapper.reconfigure` method (e.g. captured test
    buffers) are left alone.  On Windows the console output code page is
    additionally switched to 65001 best-effort so legacy conhost renders
    the bytes correctly.

    Returns
    -------
    None
    """
    global _initialized
    if _initialized:
        return
    _initialized = True

    for stream in (sys.stdout, sys.stderr):
        encoding = getattr(stream, "encoding", None)
        if not encoding or str(encoding).lower().replace("-", "") == "utf8":
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            continue

    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.kernel32.SetConsoleOutputCP(65001)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 — redirected / headless consoles
            pass


def _reset_for_tests() -> None:
    """Clear the initialization flag (tests only)."""
    global _initialized
    _initialized = False
