"""Unit tests for browser cookie session helpers (incl. cookies.txt fallback)."""

from __future__ import annotations

import os
import sys
from http.cookiejar import Cookie
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"


def _cookie(domain: str, name: str, value: str = "1") -> Cookie:
    return Cookie(
        version=0,
        name=name,
        value=value,
        port=None,
        port_specified=False,
        domain=domain,
        domain_specified=bool(domain),
        domain_initial_dot=domain.startswith("."),
        path="/",
        path_specified=True,
        secure=False,
        expires=None,
        discard=True,
        comment=None,
        comment_url=None,
        rest={},
        rfc2109=False,
    )


@pytest.fixture
def isolated_config(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """Point config at a tmp file so tests never read the dev machine's settings."""
    from smart_dl.core.config import set_config_path_for_tests

    set_config_path_for_tests(tmp_path / "config.json")
    yield tmp_path / "config.json"
    set_config_path_for_tests(None)


class TestBrowserCookieSession:
    def test_no_browser_no_file_returns_empty_session(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core import browser_cookies as bc

        monkeypatch.setattr(bc, "get_cookie_browser", lambda: "")
        session = bc.session_with_browser_cookies()
        assert len(session.cookies) == 0

    def test_import_error_no_file_returns_empty(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core import browser_cookies as bc

        monkeypatch.setattr(bc, "get_cookie_browser", lambda: "firefox")

        import builtins

        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "yt_dlp.cookies":
                raise ImportError("no cookies module")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", fake_import)
        session = bc.session_with_browser_cookies()
        assert len(session.cookies) == 0

    def test_filters_domains(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core import browser_cookies as bc

        monkeypatch.setattr(bc, "get_cookie_browser", lambda: "chrome")

        jar = MagicMock()
        jar.__iter__ = lambda self: iter(
            [
                _cookie(".coursera.org", "CAUTH"),
                _cookie(".example.com", "other"),
            ]
        )
        with patch("yt_dlp.cookies.extract_cookies_from_browser", return_value=jar):
            session = bc.session_with_browser_cookies("chrome", domains=["coursera.org"])
        names = {c.name for c in session.cookies}
        assert "CAUTH" in names
        assert "other" not in names

    def test_cookies_file_fallback_when_no_browser(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core import browser_cookies as bc

        monkeypatch.setattr(bc, "get_cookie_browser", lambda: "")
        mock_jar = [_cookie(".youtube.com", "LOGIN_INFO")]
        with patch("smart_dl.core.cookies_file.netscape_cookiejar", return_value=mock_jar):
            session = bc.session_with_browser_cookies(domains=["youtube.com"])
            names = {c.name for c in session.cookies}
            assert "LOGIN_INFO" in names

    def test_file_fallback_when_browser_extraction_fails(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        """Browser configured but locked/encrypted → fall back to cookies.txt."""
        from smart_dl.core import browser_cookies as bc

        monkeypatch.setattr(bc, "get_cookie_browser", lambda: "chrome")
        with patch(
            "yt_dlp.cookies.extract_cookies_from_browser",
            side_effect=RuntimeError("database is locked"),
        ):
            mock_jar = [_cookie(".maktabkhooneh.org", "MKT_AUTH")]
            with patch("smart_dl.core.cookies_file.netscape_cookiejar", return_value=mock_jar):
                session = bc.session_with_browser_cookies(domains=["maktabkhooneh.org"])
                names = {c.name for c in session.cookies}
                assert "MKT_AUTH" in names

    def test_file_fallback_respects_domain_filter(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core import browser_cookies as bc

        monkeypatch.setattr(bc, "get_cookie_browser", lambda: "")
        mock_jar = [
            _cookie(".coursera.org", "CAUTH"),
            _cookie(".example.com", "other"),
        ]
        with patch("smart_dl.core.cookies_file.netscape_cookiejar", return_value=mock_jar):
            session = bc.session_with_browser_cookies(domains=["coursera.org"])
            names = {c.name for c in session.cookies}
            assert "CAUTH" in names
            assert "other" not in names


class TestNetscapeCookieJar:
    def test_none_when_unconfigured(self, isolated_config) -> None:
        from smart_dl.core.cookies_file import netscape_cookiejar

        assert netscape_cookiejar() is None

    def test_none_when_file_missing(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core.cookies_file import netscape_cookiejar, set_cookies_file

        set_cookies_file(str(isolated_config.parent / "nope.txt"))
        assert netscape_cookiejar() is None

    def test_loads_real_netscape_file(self, isolated_config, monkeypatch: pytest.MonkeyPatch) -> None:
        from smart_dl.core.cookies_file import netscape_cookiejar, set_cookies_file

        cookie_file = isolated_config.parent / "cookies.txt"
        cookie_file.write_text(
            "# Netscape HTTP Cookie File\n"
            ".coursera.org\tTRUE\t/\tFALSE\t0\tCAUTH\tabc123\n",
            encoding="utf-8",
        )
        set_cookies_file(str(cookie_file))
        jar = netscape_cookiejar()
        assert jar is not None
        assert any(c.name == "CAUTH" for c in jar)
