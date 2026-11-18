"""Unit tests for smart_dl.core.proxy — env/registry parse + validation.

Run with: pytest tests/test_proxy.py -v
"""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"

_PROXY_ENV_VARS = (
    "HTTPS_PROXY",
    "https_proxy",
    "HTTP_PROXY",
    "http_proxy",
    "ALL_PROXY",
    "all_proxy",
    "SOCKS5_PROXY",
    "socks5_proxy",
    "SOCKS_PROXY",
    "socks_proxy",
    "SOCKS4_PROXY",
    "socks4_proxy",
)


class TestPeekEnvProxy:
    """env var lookup — no side effects."""

    def setup_method(self):
        for key in _PROXY_ENV_VARS:
            os.environ.pop(key, None)

    def teardown_method(self):
        for key in _PROXY_ENV_VARS:
            os.environ.pop(key, None)

    def test_returns_empty_when_no_env_vars_set(self):
        from smart_dl.core.proxy import _peek_env_proxy

        assert _peek_env_proxy() == ""

    def test_reads_uppercase_https_proxy(self):
        from smart_dl.core.proxy import _peek_env_proxy

        os.environ["HTTPS_PROXY"] = "http://127.0.0.1:8080"
        assert _peek_env_proxy() == "http://127.0.0.1:8080"

    def test_reads_lowercase_http_proxy(self):
        from smart_dl.core.proxy import _peek_env_proxy

        os.environ["http_proxy"] = "http://127.0.0.1:8080"
        assert _peek_env_proxy() == "http://127.0.0.1:8080"

    def test_reads_socks5_proxy(self):
        from smart_dl.core.proxy import _peek_env_proxy

        os.environ["SOCKS5_PROXY"] = "socks5://127.0.0.1:10808"
        assert _peek_env_proxy() == "socks5://127.0.0.1:10808"

    def test_reads_all_proxy(self):
        from smart_dl.core.proxy import _peek_env_proxy

        os.environ["ALL_PROXY"] = "socks5://127.0.0.1:10808"
        assert _peek_env_proxy() == "socks5://127.0.0.1:10808"

    def test_priority_https_then_http(self):
        from smart_dl.core.proxy import _peek_env_proxy

        os.environ["HTTP_PROXY"] = "http://127.0.0.1:8080"
        os.environ["HTTPS_PROXY"] = "http://127.0.0.1:8443"
        assert _peek_env_proxy() == "http://127.0.0.1:8443"


try:
    import winreg  # noqa: F401

    has_winreg = True
except ImportError:
    has_winreg = False


@pytest.mark.skipif(not has_winreg, reason="winreg is only available on Windows")
class TestPeekRegistryProxy:
    """Windows registry parse — three input shapes."""

    def test_disabled_returns_empty(self):
        from smart_dl.core.proxy import _peek_registry_proxy

        with patch("winreg.OpenKey"), patch(
            "winreg.QueryValueEx", side_effect=[(0, ""), ("", "")]
        ):
            assert _peek_registry_proxy() == ""

    def test_simple_host_port_assumes_http(self):
        from smart_dl.core.proxy import _peek_registry_proxy

        with patch("winreg.OpenKey"), patch(
            "winreg.QueryValueEx", side_effect=[(1, ""), ("127.0.0.1:8080", "")]
        ):
            assert _peek_registry_proxy() == "http://127.0.0.1:8080"

    def test_simple_host_port_with_socks_port_gets_socks5(self):
        """If the simple form has a known SOCKS port, prefix socks5h://."""
        from smart_dl.core.proxy import _peek_registry_proxy

        with patch("winreg.OpenKey"), patch(
            "winreg.QueryValueEx", side_effect=[(1, ""), ("127.0.0.1:10808", "")]
        ):
            assert _peek_registry_proxy() == "socks5h://127.0.0.1:10808"

    def test_https_key_wins_in_protocol_specific(self):
        from smart_dl.core.proxy import _peek_registry_proxy

        with patch("winreg.OpenKey"), patch(
            "winreg.QueryValueEx",
            side_effect=[(1, ""), ("http=127.0.0.1:8080;https=127.0.0.1:8443", "")],
        ):
            assert _peek_registry_proxy() == "http://127.0.0.1:8443"

    def test_socks_key_wins_over_http_https(self):
        """v2rayN/Hiddify/Nekoray default — socks= must take priority."""
        from smart_dl.core.proxy import _peek_registry_proxy

        with patch("winreg.OpenKey"), patch(
            "winreg.QueryValueEx",
            side_effect=[
                (1, ""),
                ("socks=127.0.0.1:10808;http=127.0.0.1:8080;https=127.0.0.1:8443", ""),
            ],
        ):
            assert _peek_registry_proxy() == "socks5h://127.0.0.1:10808"

    def test_socks_only_with_no_http_returns_socks5(self):
        """The exact bug case from the report: only socks= set, no http/https.
        Old code returned 'http://socks=127.0.0.1:10808' (broken).
        New code returns 'socks5h://127.0.0.1:10808'."""
        from smart_dl.core.proxy import _peek_registry_proxy

        with patch("winreg.OpenKey"), patch(
            "winreg.QueryValueEx", side_effect=[(1, ""), ("socks=127.0.0.1:10808", "")]
        ):
            assert _peek_registry_proxy() == "socks5h://127.0.0.1:10808"

    def test_handles_missing_registry_key(self):
        from smart_dl.core.proxy import _peek_registry_proxy

        with patch("winreg.OpenKey", side_effect=FileNotFoundError()):
            assert _peek_registry_proxy() == ""


class TestApplyProxyValidation:
    """apply_proxy must reject malformed URLs so bad registry parse can't poison config."""

    def setup_method(self):
        from smart_dl.core.config import set_config_path_for_tests

        self._tmp = Path(tempfile.gettempdir()) / "test_proxy_config.json"
        self._tmp.parent.mkdir(parents=True, exist_ok=True)
        set_config_path_for_tests(self._tmp)
        for key in _PROXY_ENV_VARS:
            os.environ.pop(key, None)

    def teardown_method(self):
        from smart_dl.core.config import set_config_path_for_tests

        set_config_path_for_tests(None)
        for key in _PROXY_ENV_VARS:
            os.environ.pop(key, None)
        try:
            self._tmp.unlink(missing_ok=True)
        except Exception:
            pass

    def test_valid_http_proxy_accepted(self):
        from smart_dl.core.proxy import apply_proxy

        assert apply_proxy("http://127.0.0.1:8080") is True
        assert os.environ.get("HTTP_PROXY") == "http://127.0.0.1:8080"

    def test_valid_socks5_proxy_accepted(self):
        from smart_dl.core.proxy import apply_proxy

        assert apply_proxy("socks5://127.0.0.1:10808") is True
        assert os.environ.get("HTTPS_PROXY") == "socks5://127.0.0.1:10808"

    def test_malformed_url_rejected(self):
        from smart_dl.core.proxy import apply_proxy

        assert apply_proxy("socks=127.0.0.1:10808;http=...") is False
        assert os.environ.get("HTTP_PROXY", "") == ""

    def test_empty_string_rejected(self):
        from smart_dl.core.proxy import apply_proxy

        assert apply_proxy("") is False
        assert apply_proxy("   ") is False

    def test_url_without_port_rejected(self):
        from smart_dl.core.proxy import apply_proxy

        assert apply_proxy("http://127.0.0.1") is False


class TestReadOnlyPeek:
    """peek_current_proxy must not mutate env or config."""

    def test_peek_does_not_set_env_vars(self, tmp_path):
        from smart_dl.core.proxy import peek_current_proxy

        os.environ.pop("HTTP_PROXY", None)
        os.environ.pop("HTTPS_PROXY", None)
        from smart_dl.core.config import set_config_path_for_tests

        set_config_path_for_tests(tmp_path / "peek_config.json")
        try:
            from smart_dl.core.proxy import apply_proxy

            apply_proxy("http://127.0.0.1:8080")
            os.environ.pop("HTTP_PROXY", None)
            os.environ.pop("HTTPS_PROXY", None)
            result = peek_current_proxy()
            assert result == "http://127.0.0.1:8080"
            assert "HTTP_PROXY" not in os.environ
            assert "HTTPS_PROXY" not in os.environ
        finally:
            set_config_path_for_tests(None)


class TestDetectActiveLocalhostProxy:
    """Auto-probing active localhost proxy ports (protocol-aware)."""

    def test_detects_listening_socks_port(self):
        from smart_dl.core.proxy import detect_active_localhost_proxy

        with patch("smart_dl.core.proxy._looks_like_running_proxy",
                   side_effect=lambda host, port: port == 10808):
            found = detect_active_localhost_proxy()
            assert found == "socks5h://127.0.0.1:10808"

    def test_detects_clash_http_port(self):
        from smart_dl.core.proxy import detect_active_localhost_proxy

        with patch("smart_dl.core.proxy._looks_like_running_proxy",
                   side_effect=lambda host, port: port == 7890):
            found = detect_active_localhost_proxy()
            assert found == "http://127.0.0.1:7890"

    def test_returns_empty_when_no_ports_open(self):
        from smart_dl.core.proxy import detect_active_localhost_proxy

        with patch("smart_dl.core.proxy._looks_like_running_proxy", return_value=False):
            found = detect_active_localhost_proxy()
            assert found == ""

    def test_generic_ports_are_not_auto_detected(self):
        """8080/1080 are web-server ports on many machines — manual only."""
        from smart_dl.core.proxy import AUTO_DETECT_PORTS, detect_active_localhost_proxy

        assert all(port not in (8080, 1080) for port, _ in AUTO_DETECT_PORTS)
        # Even if every candidate answered, a generic port must not win.
        with patch("smart_dl.core.proxy._looks_like_running_proxy", return_value=True):
            found = detect_active_localhost_proxy()
            assert found not in ("http://127.0.0.1:8080", "socks5h://127.0.0.1:1080")
            assert found.startswith(("http://", "socks5h://"))

    def test_uses_registry_server_if_port_open_even_if_disabled(self):
        from smart_dl.core.proxy import detect_active_localhost_proxy

        with patch("smart_dl.core.proxy._peek_registry_proxy", return_value="http://127.0.0.1:10811"):
            with patch("smart_dl.core.proxy._looks_like_running_proxy",
                       side_effect=lambda host, port: port == 10811):
                found = detect_active_localhost_proxy()
                assert found == "http://127.0.0.1:10811"


class TestProtocolProbes:
    """Real-socket protocol probes (SOCKS5 greeting / HTTP CONNECT)."""

    @staticmethod
    def _serve(handler, timeout=3):
        import socket
        import threading

        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(timeout)

        def _run():
            try:
                conn, _ = server.accept()
                with conn:
                    handler(conn)
            except OSError:
                pass

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        return server, thread, server.getsockname()[1]

    def test_socks5_greeting_accepted(self):
        import socket

        def handler(conn):
            conn.recv(16)
            conn.sendall(b"\x05\x00")

        server, thread, port = self._serve(handler)
        try:
            from smart_dl.core.proxy import _is_socks5_endpoint

            assert _is_socks5_endpoint("127.0.0.1", port) is True
        finally:
            server.close()
            thread.join(timeout=2)

    def test_plain_tcp_listener_rejected_as_socks(self):
        def handler(conn):
            conn.recv(16)
            conn.sendall(b"HTTP/1.1 200 OK\r\n\r\n")

        server, thread, port = self._serve(handler)
        try:
            from smart_dl.core.proxy import _is_socks5_endpoint

            assert _is_socks5_endpoint("127.0.0.1", port) is False
        finally:
            server.close()
            thread.join(timeout=2)

    def test_http_proxy_connect_accepted(self):
        def handler(conn):
            conn.recv(512)
            conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")

        server, thread, port = self._serve(handler)
        try:
            from smart_dl.core.proxy import _is_http_proxy_endpoint

            assert _is_http_proxy_endpoint("127.0.0.1", port) is True
        finally:
            server.close()
            thread.join(timeout=2)

    def test_plain_web_server_rejected_as_proxy(self):
        """A web server answering CONNECT with 404 must not be a proxy."""

        def handler(conn):
            conn.recv(512)
            conn.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")

        server, thread, port = self._serve(handler)
        try:
            from smart_dl.core.proxy import _is_http_proxy_endpoint

            assert _is_http_proxy_endpoint("127.0.0.1", port) is False
        finally:
            server.close()
            thread.join(timeout=2)

    def test_closed_port_rejected(self):
        from smart_dl.core.proxy import _is_http_proxy_endpoint, _is_socks5_endpoint

        assert _is_socks5_endpoint("127.0.0.1", 1) is False
        assert _is_http_proxy_endpoint("127.0.0.1", 1) is False


class TestApplyProxySession:
    """Session-only apply must not persist to config.json."""

    def test_session_apply_sets_env_only(self, tmp_path, monkeypatch):
        from smart_dl.core.config import set_config_path_for_tests
        from smart_dl.core.proxy import apply_proxy_session

        cfg_path = tmp_path / "config.json"
        set_config_path_for_tests(cfg_path)
        for var in _PROXY_ENV_VARS:
            monkeypatch.delenv(var, raising=False)
        try:
            assert apply_proxy_session("socks5h://127.0.0.1:10808") is True
            assert os.environ["HTTPS_PROXY"] == "socks5h://127.0.0.1:10808"
            # Config must stay clean.
            assert not cfg_path.exists() or "proxy" not in cfg_path.read_text(encoding="utf-8")
        finally:
            set_config_path_for_tests(None)

    def test_session_apply_rejects_garbage(self, monkeypatch):
        from smart_dl.core.proxy import apply_proxy_session

        for var in _PROXY_ENV_VARS:
            monkeypatch.delenv(var, raising=False)
        assert apply_proxy_session("not-a-proxy") is False
        assert "HTTP_PROXY" not in os.environ


class TestProxyStepConsent:
    """A detected proxy must never be applied (let alone persisted) by default."""

    DETECTED = "socks5h://127.0.0.1:10808"

    def _setup(self, tmp_path, monkeypatch, answer: str):
        import rich.prompt
        from smart_dl.core import proxy
        from smart_dl.core.config import set_config_path_for_tests

        cfg_path = tmp_path / "config.json"
        set_config_path_for_tests(cfg_path)
        for var in _PROXY_ENV_VARS:
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setattr(proxy, "get_current_proxy", lambda: "")
        monkeypatch.setattr(proxy, "detect_active_localhost_proxy", lambda: self.DETECTED)
        monkeypatch.setattr(rich.prompt.Prompt, "ask", staticmethod(lambda *a, **k: answer))
        return cfg_path

    def test_default_enter_skips_without_any_change(self, tmp_path, monkeypatch):
        cfg_path = self._setup(tmp_path, monkeypatch, answer="")
        try:
            from smart_dl.core import proxy

            proxy.proxy_step()
            assert "HTTP_PROXY" not in os.environ
            assert "HTTPS_PROXY" not in os.environ
            assert not cfg_path.exists()
        finally:
            from smart_dl.core.config import set_config_path_for_tests

            set_config_path_for_tests(None)

    def test_y_applies_session_only(self, tmp_path, monkeypatch):
        cfg_path = self._setup(tmp_path, monkeypatch, answer="y")
        try:
            from smart_dl.core import proxy

            proxy.proxy_step()
            assert os.environ["HTTPS_PROXY"] == self.DETECTED
            assert not cfg_path.exists()  # heuristic must not persist
        finally:
            from smart_dl.core.config import set_config_path_for_tests

            set_config_path_for_tests(None)

    def test_r_applies_and_persists(self, tmp_path, monkeypatch):
        cfg_path = self._setup(tmp_path, monkeypatch, answer="r")
        try:
            from smart_dl.core import proxy

            proxy.proxy_step()
            assert os.environ["HTTPS_PROXY"] == self.DETECTED
            assert cfg_path.exists()
            assert self.DETECTED in cfg_path.read_text(encoding="utf-8")
        finally:
            from smart_dl.core.config import set_config_path_for_tests

            set_config_path_for_tests(None)

