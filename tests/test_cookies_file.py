"""Unit tests for Netscape cookies.txt helpers."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"

NETSCAPE = (
    "# Netscape HTTP Cookie File\n"
    ".youtube.com\tTRUE\t/\tFALSE\t1893456000\tSID\tabc123\n"
    ".youtube.com\tTRUE\t/\tFALSE\t1893456000\tHSID\tdef456\n"
    "example.com\tFALSE\t/\tFALSE\t1893456000\tx\ty\n"
)


class TestNetscapeCookies:
    def test_load_and_count(self, tmp_path: Path) -> None:
        from smart_dl.core.cookies_file import (
            count_cookies_for_domain,
            load_netscape_cookies,
        )

        path = tmp_path / "cookies.txt"
        path.write_text(NETSCAPE, encoding="utf-8")
        ok, msg = load_netscape_cookies(str(path))
        assert ok is True
        assert "3" in msg or "2" in msg
        assert count_cookies_for_domain(str(path), "youtube.com") == 2

    def test_missing_file(self, tmp_path: Path) -> None:
        from smart_dl.core.cookies_file import load_netscape_cookies

        ok, msg = load_netscape_cookies(str(tmp_path / "nope.txt"))
        assert ok is False
        assert "not found" in msg

    def test_no_config(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core import cookies_file as cf

        monkeypatch.setattr(cf, "get_cookies_file", lambda: "")
        ok, msg = cf.load_netscape_cookies()
        assert ok is False
        assert "cookies-file" in msg

    def test_zero_cookie_file_rejected(self, tmp_path: Path) -> None:
        """A parseable-but-empty file (HTML page, CSV, wrong export) is invalid."""
        from smart_dl.core.cookies_file import load_netscape_cookies

        path = tmp_path / "empty.txt"
        path.write_text("# Netscape HTTP Cookie File\n\n# no cookies here\n", encoding="utf-8")
        ok, msg = load_netscape_cookies(str(path))
        assert ok is False
        assert "no cookies parsed" in msg


class TestCliCookiesFileOrdering:
    """--cookies-file must validate before persisting (no config poisoning)."""

    def _run_cli(self, argv, monkeypatch):
        import sys as _sys

        monkeypatch.setattr(_sys, "argv", ["smart-dl"] + argv)
        from smart_dl.cli import run_cli

        run_cli()

    def test_invalid_path_exits_1_and_persists_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from smart_dl.core.config import set_config_path_for_tests

        cfg = tmp_path / "config.json"
        set_config_path_for_tests(cfg)
        try:
            missing = tmp_path / "missing.txt"
            with pytest.raises(SystemExit) as exc:
                self._run_cli(["--cookies-file", str(missing)], monkeypatch)
            assert exc.value.code == 1
            assert not cfg.exists()  # must not be created by a failed validation
        finally:
            set_config_path_for_tests(None)

    def test_valid_path_persists(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core.config import set_config_path_for_tests

        cfg = tmp_path / "config.json"
        cookie_file = tmp_path / "cookies.txt"
        cookie_file.write_text(
            "# Netscape HTTP Cookie File\n"
            ".youtube.com\tTRUE\t/\tFALSE\t0\tSID\tabc\n",
            encoding="utf-8",
        )
        set_config_path_for_tests(cfg)
        try:
            with pytest.raises(SystemExit) as exc:
                self._run_cli(["--cookies-file", str(cookie_file)], monkeypatch)
            assert exc.value.code == 0  # no URLs → help + exit 0
            import json as _json

            data = _json.loads(cfg.read_text(encoding="utf-8"))
            assert data["cookies_file"] == str(cookie_file)
        finally:
            set_config_path_for_tests(None)
