"""Startup must survive legacy Windows console code pages (cp1252/cp1256).

Regression guard for the ``UnicodeEncodeError`` crash on ``☕`` (logo.py)
and the same class of bug in every rich print (✓/⚠/→/Persian text).
"""

from __future__ import annotations

import io
import sys

import pytest


def _legacy_stdout(encoding: str = "cp1252") -> io.TextIOWrapper:
    return io.TextIOWrapper(io.BytesIO(), encoding=encoding, newline="")


class TestEnsureUtf8Stdio:
    def test_reconfigures_cp1252_stdout(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.ui import stdio

        cp1252 = _legacy_stdout("cp1252")
        monkeypatch.setattr(sys, "stdout", cp1252)
        monkeypatch.setattr(stdio, "_initialized", False)
        try:
            stdio.ensure_utf8_stdio()
            assert cp1252.encoding.lower() == "utf-8"
            # The exact glyph that used to crash the banner.
            cp1252.write("\u2615 \u00b7 \u2713 \u2717 \u2192 \n")
        finally:
            cp1252.flush()
            cp1252.close()

    def test_utf8_stdout_left_alone(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.ui import stdio

        utf8 = _legacy_stdout("utf-8")
        monkeypatch.setattr(sys, "stdout", utf8)
        monkeypatch.setattr(stdio, "_initialized", False)
        try:
            stdio.ensure_utf8_stdio()
            assert utf8.encoding.lower() == "utf-8"
        finally:
            utf8.close()

    def test_non_text_stream_is_skipped(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.ui import stdio

        monkeypatch.setattr(sys, "stdout", 12345)  # type: ignore[assignment]
        monkeypatch.setattr(stdio, "_initialized", False)
        stdio.ensure_utf8_stdio()  # must not raise
        monkeypatch.setattr(stdio, "_initialized", True)

    def test_idempotent(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.ui import stdio

        monkeypatch.setattr(stdio, "_initialized", False)
        stdio.ensure_utf8_stdio()
        assert stdio._initialized is True
        # Second call is a no-op and must not raise.
        stdio.ensure_utf8_stdio()
        monkeypatch.setattr(stdio, "_initialized", True)


class TestHeaderSurvivesLegacyConsole:
    def test_print_header_cp1252(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Entry-point sequence: reconfigure first, then rich prints."""
        from smart_dl.ui import stdio

        cp1252 = _legacy_stdout("cp1252")
        monkeypatch.setattr(sys, "stdout", cp1252)
        monkeypatch.setattr(stdio, "_initialized", False)
        try:
            stdio.ensure_utf8_stdio()
            from smart_dl.ui.logo import bye, print_header

            # Rich resolves sys.stdout at print time, so the fixed
            # stream is the one the banner writes to.
            print_header()
            bye()
            cp1252.flush()
            data = cp1252.buffer.getvalue().decode("utf-8", errors="strict")
            assert "buymeacoffee.com" in data
        finally:
            cp1252.close()

    def test_ui_helpers_cp1256(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Persian-Windows code page (cp1256) must also survive."""
        from smart_dl.ui import stdio

        cp1256 = _legacy_stdout("cp1256")
        monkeypatch.setattr(sys, "stdout", cp1256)
        monkeypatch.setattr(stdio, "_initialized", False)
        try:
            stdio.ensure_utf8_stdio()
            from smart_dl.ui import error, info, success, warn

            success("دانلود کامل شد!")
            warn("اتصال قطع شد")
            error("خطا")
            info("در حال تلاش...")
            cp1256.flush()
            cp1256.buffer.getvalue().decode("utf-8", errors="strict")
        finally:
            cp1256.close()
