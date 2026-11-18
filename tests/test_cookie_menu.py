"""Tests for the interactive cookie settings menu (numbered flow)."""

from __future__ import annotations

import json
import os
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"

NETSCAPE = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tFALSE\t0\tSID\tabc\n"


@pytest.fixture
def isolated_config(tmp_path, monkeypatch: pytest.MonkeyPatch):
    from smart_dl.core.config import set_config_path_for_tests

    cfg = tmp_path / "config.json"
    set_config_path_for_tests(cfg)
    yield cfg
    set_config_path_for_tests(None)


def _answers(*values):
    """Iterator-based fake Prompt.ask returning each value once, then the last."""
    it = iter(list(values))
    last = values[-1]

    def _ask(*a, **k):
        try:
            return next(it)
        except StopIteration:
            return last

    return _ask


class TestCookieSettingsMenu:
    def test_clear_all_resets_both(self, isolated_config) -> None:
        from smart_dl.core import cookies
        from smart_dl.core.cookies_file import set_cookies_file

        cookies.set_cookie_browser("firefox")
        set_cookies_file("whatever.txt")

        with patch("rich.prompt.Prompt.ask", staticmethod(_answers("4"))):
            cookies.cookie_settings_menu()

        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["cookie_browser"] == ""
        assert data["cookies_file"] == ""

    def test_invalid_input_loops_then_back(self, isolated_config) -> None:
        """'9' is not a valid option — menu must warn, not crash, and return at '0'."""
        from smart_dl.core import cookies

        cookies.set_cookie_browser("chrome")

        with patch("rich.prompt.Prompt.ask", staticmethod(_answers("9", "0"))):
            cookies.cookie_settings_menu()  # must not raise

        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["cookie_browser"] == "chrome"  # untouched

    def test_set_browser_persists(self, isolated_config) -> None:
        from smart_dl.core import cookies

        with patch("rich.prompt.Prompt.ask", staticmethod(_answers("1", "2", "0"))):
            cookies.cookie_settings_menu()

        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["cookie_browser"] == "edge"

    def test_set_valid_cookies_file(self, isolated_config, tmp_path) -> None:
        from smart_dl.core import cookies

        cookie_file = tmp_path / "cookies.txt"
        cookie_file.write_text(NETSCAPE, encoding="utf-8")

        with patch("rich.prompt.Prompt.ask", staticmethod(_answers("2", str(cookie_file), "0"))):
            cookies.cookie_settings_menu()

        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data["cookies_file"] == str(cookie_file)

    def test_invalid_cookies_file_not_saved(self, isolated_config, tmp_path) -> None:
        from smart_dl.core import cookies

        cookies.set_cookie_browser("chrome")  # pre-existing state
        missing = tmp_path / "nope.txt"

        with patch("rich.prompt.Prompt.ask", staticmethod(_answers("2", str(missing), "0"))):
            cookies.cookie_settings_menu()

        data = json.loads(isolated_config.read_text(encoding="utf-8"))
        assert data.get("cookie_browser") == "chrome"
        assert data.get("cookies_file", "") == ""

    def test_eof_exits_cleanly(self, isolated_config) -> None:
        from smart_dl.core import cookies

        def _eof(*a, **k):
            raise EOFError

        with patch("rich.prompt.Prompt.ask", staticmethod(_eof)):
            cookies.cookie_settings_menu()  # must not raise
