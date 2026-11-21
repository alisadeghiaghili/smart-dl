"""Diagnostic: show exactly what proxy detection sees, and from where.

Run in the SAME environment you launch SmartDL from:
    python diag_proxy.py
Then paste the output.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["SMARTDL_NO_DEPS"] = "1"

print("=" * 60)
print("1) ENV proxy vars (process environment)")
envs = {k: v for k, v in os.environ.items() if "proxy" in k.lower()}
print("   ", envs or "  <none>")

print("-" * 60)
print("2) CONFIG file")
try:
    from smart_dl.core.paths import get_config_path
    p = get_config_path()
    print("    path   :", p)
    print("    exists :", p.exists())
    if p.exists():
        print("    content:", p.read_text(encoding="utf-8").strip()[:200])
except Exception as e:
    print("    config error:", e)

print("-" * 60)
print("3) WINDOWS REGISTRY (system proxy)")
try:
    import winreg
    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
    vals = {}
    i = 0
    while True:
        try:
            n, d, _ = winreg.EnumValue(k, i); vals[n] = d; i += 1
        except OSError:
            break
    print("    ProxyEnable :", vals.get("ProxyEnable", "<absent>"))
    print("    ProxyServer :", vals.get("ProxyServer", "<absent>"))
    print("    AutoConfigURL:", vals.get("AutoConfigURL", "<absent>"))
except Exception as e:
    print("    registry error:", e)

print("-" * 60)
print("4) WHAT THE APP RESOLVES")
from smart_dl.core.proxy import (
    _peek_env_proxy, _peek_registry_proxy, peek_current_proxy,
)
print("    env       :", repr(_peek_env_proxy()))
print("    registry  :", repr(_peek_registry_proxy()))
print("    FINAL     :", repr(peek_current_proxy()))
print("=" * 60)
if not peek_current_proxy():
    print(">>> The app sees NO proxy. The fix depends on where yours lives:")
    print(">>>   - If you set it in your terminal (HTTPS_PROXY=...): the app's")
    print(">>>     launcher must inherit it, or set it as a Windows USER env var.")
    print(">>>   - If you want auto-detect: enable it in Windows proxy settings")
    print(">>>     (registry ProxyEnable=1) so the app picks it up on start.")
