"""Download settings — retry count, fragment threads (persisted)."""

from __future__ import annotations

from typing import Any, Dict

from rich import box
from rich.padding import Padding
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from smart_dl.core.config import load_config, save_config
from smart_dl.lang import t
from smart_dl.ui import console, success, warn

__all__ = ["DL_SETTINGS", "load_dl_settings", "save_dl_settings", "settings_menu"]

_DEFAULTS: Dict[str, Any] = {
    "max_retries": 999,
    "fragments": 4,
}

# In-memory mirror of persisted settings; loaded at import and after saves.
DL_SETTINGS: Dict[str, Any] = dict(_DEFAULTS)


def load_dl_settings() -> Dict[str, Any]:
    """Load download settings from config, merging defaults.

    Returns
    -------
    dict
        Keys ``max_retries`` and ``fragments``.
    """
    cfg = load_config()
    stored = cfg.get("download_settings") or {}
    DL_SETTINGS["max_retries"] = int(stored.get("max_retries", _DEFAULTS["max_retries"]))
    DL_SETTINGS["fragments"] = int(stored.get("fragments", _DEFAULTS["fragments"]))
    return dict(DL_SETTINGS)


def save_dl_settings() -> bool:
    """Persist the current in-memory settings to config.

    Returns
    -------
    bool
        ``True`` if the config write succeeded.
    """
    cfg = load_config()
    cfg["download_settings"] = {
        "max_retries": int(DL_SETTINGS["max_retries"]),
        "fragments": int(DL_SETTINGS["fragments"]),
    }
    return save_config(cfg)


# Initialize from disk on import (safe: missing config → defaults).
load_dl_settings()


def settings_menu() -> None:
    """Interactive download settings menu (persisted on exit of each change)."""
    while True:
        console.print()
        retries = DL_SETTINGS["max_retries"]
        fragments = DL_SETTINGS["fragments"]
        retry_label = t("max_retries_infinite") if retries >= 999 else str(retries)
        table = Table(box=box.ROUNDED, show_header=False, border_style="cyan", padding=(0, 2))
        table.add_column(style="bold cyan", width=4, justify="right")
        table.add_column(style="white")
        table.add_row(
            "1",
            t("max_retries") + "      [dim](" + t("settings_current_default")
            + retry_label + "  ·  " + t("settings_default_infinite") + ")[/dim]",
        )
        table.add_row(
            "2",
            t("fragment_threads") + " [dim](" + t("settings_current_default")
            + str(fragments) + "  ·  " + t("settings_default_range", lo=1, hi=16) + ")[/dim]",
        )
        table.add_row("0", t("back"))
        console.print(
            Panel(
                table,
                title="[bold cyan]  " + t("settings_title") + "  [/bold cyan]",
                border_style="cyan",
                padding=(0, 1),
            )
        )
        console.print(
            Padding(
                "[dim]  " + t("settings_tip") + "[/dim]",
                (0, 2),
            )
        )
        ch = Prompt.ask(f"  [bold yellow]{t('select')}[/bold yellow]", default="0").strip()

        if ch == "0":
            break
        if ch == "1":
            console.print(Padding("[dim]  " + t("settings_retries_hint") + "[/dim]", (0, 2)))
            val = Prompt.ask(
                f"  [bold yellow]{t('max_retries')}[/bold yellow] [dim]({t('settings_default_infinite')})[/dim]",
                default="999",
            ).strip()
            if val.isdigit():
                DL_SETTINGS["max_retries"] = min(int(val), 999)
                save_dl_settings()
                label = (
                    t("max_retries_infinite")
                    if DL_SETTINGS["max_retries"] >= 999
                    else str(DL_SETTINGS["max_retries"])
                )
                success(t("settings_retries_set") + " " + label)
            else:
                warn(t("settings_invalid_value"))
        elif ch == "2":
            console.print()
            console.print(
                Panel(
                    t("settings_frags_rec_body"),
                    border_style="yellow",
                    title="[bold yellow]  " + t("fragment_threads") + "  [/bold yellow]",
                    padding=(0, 2),
                )
            )
            val = Prompt.ask(
                f"  [bold yellow]{t('fragment_threads')}[/bold yellow] [dim]({t('settings_default_range', lo=1, hi=16)})[/dim]",
                default="4",
            ).strip()
            if val.isdigit() and 1 <= int(val) <= 16:
                DL_SETTINGS["fragments"] = int(val)
                save_dl_settings()
                if int(val) > 8:
                    warn(t("settings_frags_high", val=val))
                success(t("settings_threads_set") + " " + val)
            else:
                warn(t("settings_frags_invalid"))
        else:
            warn(t("invalid_selection"))
