"""Proxy detection, menu, apply/clear."""
from __future__ import annotations

import os
import re
import socket
from urllib.parse import urlparse

from rich import box
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from smart_dl.core.config import load_config, save_config
from smart_dl.lang import t
from smart_dl.ui import console, info, success, warn

LOCALHOST_PORTS = [
    (10809, "v2rayN / Xray / Nekoray     (HTTP)"),
    (10808, "v2rayN / Xray / Nekoray     (SOCKS5)"),
    (7890,  "Clash / ClashX / MahsaNG   (HTTP)"),
    (7891,  "Clash / ClashX / MahsaNG   (SOCKS5)"),
    (2081,  "Hiddify                    (HTTP)"),
    (2080,  "Hiddify                    (SOCKS5)"),
    (1080,  "Generic SOCKS5"),
    (8080,  "Generic HTTP"),
]

_PROXY_ENV_VARS = (
    "HTTPS_PROXY", "https_proxy",
    "HTTP_PROXY",  "http_proxy",
    "ALL_PROXY",   "all_proxy",
    "SOCKS5_PROXY", "socks5_proxy",
    "SOCKS_PROXY",  "socks_proxy",
    "SOCKS4_PROXY", "socks4_proxy",
)

_SOCKS5_HINT_PORTS = {10808, 1080, 9050, 9150}


def _is_socks_port(addr: str) -> bool:
    m = re.search(r':(\d+)$', addr)
    if not m:
        return False
    try:
        return int(m.group(1)) in _SOCKS5_HINT_PORTS
    except ValueError:
        return False


def _proxy_kind(port: int) -> str:
    """Classify a localhost port as a SOCKS5 or HTTP proxy endpoint.

    Mirrors the protocol choice in :func:`_localhost_url` so probing uses
    the same expectation as the URL it would produce.
    """
    if port in _SOCKS5_HINT_PORTS or port in {7891, 2080}:
        return "socks5"
    return "http"


def _is_socks5_endpoint(host: str, port: int, timeout: float = 0.3) -> bool:
    """Verify a listener speaks SOCKS5 by checking its greeting reply."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.sendall(b"\x05\x01\x00")  # version 5, 1 method: no-auth
            reply = sock.recv(2)
    except (OSError, socket.error):
        return False
    return len(reply) >= 1 and reply[0] == 0x05


def _is_http_proxy_endpoint(host: str, port: int, timeout: float = 0.5) -> bool:
    """Verify a listener behaves like an HTTP proxy via CONNECT.

    A real proxy answers ``200`` to CONNECT; a plain web server on the
    same port answers 4xx/5xx (or never), which must NOT count as a
    proxy — otherwise auto-detect poisons the config with a bogus proxy.
    """
    request = (
        b"CONNECT example.com:443 HTTP/1.1\r\n"
        b"Host: example.com:443\r\n\r\n"
    )
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.sendall(request)
            reply = sock.recv(256)
    except (OSError, socket.error):
        return False
    if not reply.startswith(b"HTTP/1."):
        return False
    try:
        status = int(reply.split(None, 2)[1])
    except (ValueError, IndexError):
        return False
    return 200 <= status < 300


def _looks_like_running_proxy(host: str, port: int) -> bool:
    """Protocol-aware check that a localhost port is a live proxy client."""
    if _proxy_kind(port) == "socks5":
        return _is_socks5_endpoint(host, port)
    return _is_http_proxy_endpoint(host, port)


# Ports probed by auto-detection. The generic 8080/1080 entries stay in
# LOCALHOST_PORTS (manual menu) but are excluded here: on a dev machine
# they are usually a web server, not a proxy, and a TCP-only probe
# cannot tell the difference.
AUTO_DETECT_PORTS = [(port, label) for port, label in LOCALHOST_PORTS if port not in (8080, 1080)]


def _parse_proxy_server_string(server: str) -> str:
    """Parse Windows ProxyServer string into a standard proxy URL."""
    if not server:
        return ""

    if "=" not in server:
        if _is_socks_port(server):
            return f"socks5h://{server}"
        return f"http://{server}"

    parts: dict[str, str] = {}
    for segment in server.split(";"):
        if "=" in segment:
            k, v = segment.split("=", 1)
            parts[k.strip().lower()] = v.strip()

    socks = parts.get("socks") or parts.get("socks5")
    if socks:
        return f"socks5h://{socks}"

    https_p = parts.get("https")
    if https_p:
        return f"http://{https_p}"

    http_p = parts.get("http")
    if http_p:
        return f"http://{http_p}"

    return ""


def _peek_env_proxy() -> str:
    """Read proxy from environment variables only. No side effects."""
    for var in _PROXY_ENV_VARS:
        v = os.environ.get(var, "").strip()
        if v:
            return v
    return ""


def _peek_registry_proxy(enabled_only: bool = True) -> str:
    """Read proxy from Windows registry. Returns "" if unavailable or invalid.

    Handles the three shapes Windows uses:
      - host:port
      - http=host:port;https=host:port
      - socks=host:port;http=host:port;https=host:port (v2rayN/Hiddify/Nekoray)
    Prefers SOCKS when present (Iranian proxy clients), falls back to https/http.
    """
    try:
        import winreg as _wr  # Windows-only; guarded above.
    except ImportError:
        return ""

    try:
        key = _wr.OpenKey(_wr.HKEY_CURRENT_USER,  # type: ignore[attr-defined]
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        enabled, _ = _wr.QueryValueEx(key, "ProxyEnable")  # type: ignore[attr-defined]
        if enabled_only and not enabled:
            return ""
        server, _ = _wr.QueryValueEx(key, "ProxyServer")  # type: ignore[attr-defined]
    except (OSError, FileNotFoundError):
        return ""

    return _parse_proxy_server_string(server)


def detect_active_localhost_proxy() -> str:
    """Probe standard proxy ports on localhost to find a running proxy client.

    Probes are protocol-aware (SOCKS5 greeting / HTTP CONNECT) so a plain
    web server on a candidate port is never mistaken for a proxy.

    Returns the first live proxy URL or empty string if none are alive.
    """
    # 1. If Windows registry has a configured ProxyServer whose port is alive
    reg_cand = _peek_registry_proxy(enabled_only=False)
    if reg_cand:
        try:
            parsed = urlparse(reg_cand)
            if parsed.hostname in ("127.0.0.1", "localhost") and parsed.port:
                if _looks_like_running_proxy(parsed.hostname, parsed.port):
                    return reg_cand
        except Exception:
            pass

    # 2. Probe well-known Iranian proxy client ports (SOCKS5/HTTP)
    for port, _ in AUTO_DETECT_PORTS:
        if _looks_like_running_proxy("127.0.0.1", port):
            return _localhost_url(port)

    return ""


def peek_current_proxy() -> str:
    """Read the currently active proxy from env / config / registry. Read-only.

    Order: env vars → saved config → Windows registry. Does NOT mutate config
    or env vars. Returns "" if no proxy is set anywhere.
    """
    env = _peek_env_proxy()
    if env:
        return env

    cfg_proxy = str(load_config().get("proxy") or "").strip()
    if cfg_proxy:
        return cfg_proxy

    reg = _peek_registry_proxy()
    return str(reg or "")


def get_current_proxy() -> str:
    """Backwards-compatible read of the current proxy.

    Same as peek_current_proxy() — kept as an alias for existing callers.
    """
    return peek_current_proxy()


def _looks_like_proxy_url(addr: str) -> bool:
    """Return True if addr parses as a URL with host + port."""
    if not addr:
        return False
    try:
        parsed = urlparse(addr)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https", "socks4", "socks5", "socks", "socks5h", "socks4a"):
        return False
    if not parsed.hostname:
        return False
    if parsed.port is None:
        return False
    return True


def _localhost_url(port: int) -> str:
    """Build the correct proxy URL for a localhost port.

    SOCKS5 ports use ``socks5h://`` (DNS through proxy) which is
    required in censored networks where target domains are
    DNS-poisoned.

    Args:
        port: Local port number.

    Returns:
        Proxy URL string.
    """
    if port in _SOCKS5_HINT_PORTS or port in {7891, 2080}:
        return f"socks5h://127.0.0.1:{port}"
    return f"http://127.0.0.1:{port}"


def apply_proxy(addr: str) -> bool:
    """Set proxy in env vars and persist to config.

    Returns True on success, False if `addr` does not look like a valid proxy URL.
    Rejects malformed input so a bad registry parse can't poison config.json.
    """
    addr = (addr or "").strip()
    if not addr:
        return False
    if not _looks_like_proxy_url(addr):
        warn("Not a valid proxy URL: " + addr)
        return False
    # Suggest socks5h for better DNS-through-proxy support
    if addr.startswith("socks5://") and not addr.startswith("socks5h://"):
        info("Tip: socks5h:// routes DNS through the proxy too — "
             "recommended for censored networks.")
    os.environ["HTTP_PROXY"]  = addr
    os.environ["HTTPS_PROXY"] = addr
    cfg = load_config()
    cfg["proxy"] = addr
    save_config(cfg)
    return True


def apply_proxy_session(addr: str) -> bool:
    """Set the proxy for this session only (env vars, no config persistence).

    Used for auto-detected proxies: the detection is a heuristic, so the
    result must not poison config.json until the user confirms via the
    menu (``apply_proxy``) or explicitly chooses "remember".

    Returns
    -------
    bool
        ``True`` when the env vars were set.
    """
    addr = (addr or "").strip()
    if not addr:
        return False
    if not _looks_like_proxy_url(addr):
        warn("Not a valid proxy URL: " + addr)
        return False
    os.environ["HTTP_PROXY"] = addr
    os.environ["HTTPS_PROXY"] = addr
    return True


def clear_proxy():
    """Remove proxy from env vars and config."""
    for k in _PROXY_ENV_VARS:
        os.environ.pop(k, None)
    cfg = load_config()
    cfg["proxy"] = ""
    save_config(cfg)


def hint_proxy_port(addr):
    """Warn if port suggests wrong protocol (e.g. SOCKS5 port with HTTP)."""
    if not addr:
        return
    m = re.search(r':(\d+)$', addr)
    if not m:
        return
    try:
        port = int(m.group(1))
    except ValueError:
        return
    if port in _SOCKS5_HINT_PORTS:
        warn("Port " + str(port) + " is typically used for SOCKS5, not HTTP.")
        info("If the connection fails, try: socks5h://" + addr.split("://", 1)[-1])



def proxy_menu():
    """Interactive proxy configuration menu."""
    while True:
        console.print()
        t = Table(box=box.ROUNDED, show_header=False, border_style="cyan", padding=(0,2))
        t.add_column(style="bold cyan", width=4, justify="right")
        t.add_column(style="white")
        t.add_column(style="dim")
        t.add_row("1", "Enter proxy address manually", "(http://host:port or socks5://host:port)")
        t.add_row("2", "Use localhost port", "(v2rayN \u00b7 Clash \u00b7 Hiddify \u00b7 Nekoray)")
        t.add_row("3", "I'm using a VPN", "(WireGuard \u00b7 OpenVPN \u00b7 AnyConnect)")
        t.add_row("4", "Clear proxy", "(none)")
        t.add_row("0", "Cancel / back", "")
        console.print(Panel(t, title="[bold cyan]  Proxy Setup[/bold cyan]",
                            border_style="cyan", padding=(0,1)))
        ch = Prompt.ask("  [bold yellow]Select[/bold yellow]", default="0").strip()

        if ch == "0":
            break
        elif ch == "1":
            addr = Prompt.ask("  [bold yellow]Proxy address[/bold yellow]").strip()
            if addr:
                if not addr.startswith(("http://", "https://", "socks5://", "socks5h://", "socks4://", "socks4a://")):
                    addr = "http://" + addr
                apply_proxy(addr)
                hint_proxy_port(addr)
                success("Proxy set: " + addr)
            break
        elif ch == "2":
            t2 = Table(box=box.ROUNDED, show_header=True, border_style="cyan", padding=(0,1))
            t2.add_column("#",       style="bold cyan", width=5,  justify="right")
            t2.add_column("Port",    style="white",     width=9)
            t2.add_column("Common use", style="dim",    width=32)
            t2.add_column("Address", style="cyan")
            for idx,(port,label) in enumerate(LOCALHOST_PORTS,1):
                t2.add_row(str(idx), str(port), label, _localhost_url(port))
            t2.add_row("C", "custom", "Enter a custom port", "")
            t2.add_row("0", "back", "Return to proxy menu", "")
            console.print(t2)
            sel = Prompt.ask("  [bold yellow]Select[/bold yellow]", default="2").strip().lower()
            if sel == "0":
                continue
            if sel == "c":
                p = Prompt.ask("  [bold yellow]Port[/bold yellow]").strip()
                if p.isdigit():
                    addr = _localhost_url(int(p))
                    apply_proxy(addr); hint_proxy_port(addr); success("Proxy set: " + addr)
            elif sel.isdigit() and 1 <= int(sel) <= len(LOCALHOST_PORTS):
                port, _ = LOCALHOST_PORTS[int(sel)-1]
                addr = _localhost_url(port)
                apply_proxy(addr); hint_proxy_port(addr); success("Proxy set: " + addr)
            break
        elif ch == "3":
            clear_proxy()
            console.print(Panel(
                "[bold green]  Proxy cleared.[/bold green]\n\n"
                "  [dim]WireGuard, OpenVPN, and AnyConnect route traffic at the system\n"
                "  level \u2014 no local proxy needed. SmartDL will use your VPN directly.\n\n"
                "  If downloads were failing with a proxy set, this should fix it.[/dim]",
                border_style="green", title="[bold green]  VPN Mode[/bold green]", padding=(0, 2)
            ))
            break
        elif ch == "4":
            clear_proxy(); success("Proxy cleared.")
            break
        else:
            warn("Invalid selection.")


def proxy_step():
    """Prompt user to configure proxy at startup."""
    current = get_current_proxy()
    if current:
        console.print()
        body = (
            "[bold green]  " + t("proxy_active") + "[/bold green] [cyan]" + current + "[/cyan]\n"
            "  [dim]" + t("proxy_press_p_change") + "[/dim]"
        )
        console.print(Panel(body, border_style="green", padding=(0, 2)))
        while True:
            ch = Prompt.ask("  [bold yellow]> (Enter / p)[/bold yellow]", default="").strip().lower()
            if ch in ("", "p"):
                break
            warn("Invalid input — press Enter to continue or P to change proxy.")
        if ch == "p":
            proxy_menu()
        return

    # No proxy configured in env/config/registry(enabled). Probe listening ports:
    detected = detect_active_localhost_proxy()
    if detected:
        console.print()
        body = (
            "[bold yellow]  " + t("proxy_auto_detected") + "[/bold yellow] [bold cyan]" + detected + "[/bold cyan]\n\n"
            "  [dim]" + t("proxy_detected_desc") + "[/dim]"
        )
        console.print(Panel(body, border_style="yellow", title="[bold yellow]  " + t("proxy_setup") + "[/bold yellow]", padding=(0, 2)))
        while True:
            ch = Prompt.ask("  [bold yellow]> (Enter / y / r / p)[/bold yellow]", default="").strip().lower()
            if ch in ("", "y", "r", "p"):
                break
            warn(t("proxy_detected_invalid"))
        if ch == "y":
            # Session-only: detection is a heuristic, do not persist it.
            apply_proxy_session(detected)
            success(t("proxy_set") + " " + detected + "  " + t("proxy_session_only"))
        elif ch == "r":
            apply_proxy(detected)
            success(t("proxy_set") + " " + detected)
        elif ch == "p":
            proxy_menu()
        # "" = skip: continue without a proxy
    else:
        console.print()
        console.print(
            Panel(
                "[dim]" + t("proxy_none") + "[/dim]\n  " + t("proxy_press_p"),
                border_style="dim",
                title="[dim]Proxy[/dim]",
                padding=(0, 2),
            )
        )
        while True:
            ch = Prompt.ask("  [bold yellow]> (Enter / p)[/bold yellow]", default="").strip().lower()
            if ch in ("", "p"):
                break
            warn("Invalid input — press Enter to skip or P to set proxy.")
        if ch == "p":
            proxy_menu()

