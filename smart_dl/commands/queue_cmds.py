"""CLI queue command handlers."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional, Sequence

__all__ = ["handle_queue"]


def handle_queue(
    cmds: Optional[Sequence[str]],
    download_item: Callable[..., bool],
    out_folder: Optional[Path] = None,
    default_fmt: str = "best",
    is_audio: bool = False,
) -> None:
    """Handle ``--queue`` subcommands.

    Parameters
    ----------
    cmds : sequence of str or None
        Subcommand tokens, e.g. ``["add", url1, url2]``.
    download_item : Callable
        Function ``(item, out_folder) -> bool`` used by ``start``.
    out_folder : Path, optional
        Destination for ``start`` (and the default for ``add`` when the
        caller has an explicit ``-o``); falls back to the default
        download directory.
    default_fmt : str, optional
        Format selector stored with ``add``ed rows (from ``-q``).
    is_audio : bool, optional
        Audio-only flag stored with ``add``ed rows (from ``--audio-only``).

    Returns
    -------
    None
    """
    from smart_dl.core.queue import (
        add_to_queue,
        clear_queue,
        get_queue,
        get_queue_stats,
        init_db,
        pause_queue,
        process_queue,
        resume_queue,
    )

    init_db()

    if not cmds:
        from smart_dl.ui import warn

        warn("Usage: --queue add URL... | start | pause | resume | list | stats | clear")
        return

    action = cmds[0].lower()

    if action == "add":
        urls = list(cmds[1:])
        if not urls:
            from smart_dl.ui import warn

            warn("Usage: --queue add URL1 URL2 ...")
            return
        # Store the quality *token* ("best", "720", "4k", ...) — the
        # download path maps it to a yt-dlp format selector once.
        count = add_to_queue(urls, fmt=default_fmt or "best", is_audio=is_audio)
        from smart_dl.lang import t
        from smart_dl.ui import success

        success(t("cli_queue_added", n=count))
        return

    if action == "start":
        from smart_dl.core.paths import get_default_download_dir
        from smart_dl.lang import t as _t
        from smart_dl.ui import info, success
        from smart_dl.ui.progress import stop_event

        out_folder = out_folder or get_default_download_dir()
        out_folder = Path(out_folder)
        out_folder.mkdir(parents=True, exist_ok=True)
        info(_t("cli_queue_processing") + " " + str(out_folder))

        result = process_queue(
            lambda item: download_item(item, out_folder),
            should_stop=stop_event.is_set,
        )
        success(
            _t("cli_queue_done", ok=result["completed"], failed=result["failed"])
            + (", " + _t("cli_queue_stopped") if result["stopped"] else "")
        )
        return

    from smart_dl.lang import t as _t

    if action == "pause":
        from smart_dl.ui import info
        from smart_dl.ui.progress import stop_event

        stop_event.set()
        paused = pause_queue()
        info(_t("cli_queue_paused", n=paused))
        return

    if action == "resume":
        from smart_dl.ui import info
        from smart_dl.ui.progress import stop_event

        stop_event.clear()
        resumed = resume_queue()
        info(_t("cli_queue_resumed", n=resumed))
        return

    if action == "list":
        items = get_queue()
        if not items:
            from smart_dl.ui import info

            info(_t("cli_queue_empty"))
            return
        from rich import box
        from rich.table import Table

        from smart_dl.ui import console

        table = Table(box=box.ROUNDED, show_header=True, border_style="cyan")
        table.add_column("#", width=5)
        table.add_column("URL", max_width=50)
        table.add_column(_t("cli_queue_status"), width=10)
        table.add_column(_t("cli_queue_priority"), width=8)
        for item in items:
            status_style = {
                "pending": "[yellow]",
                "active": "[cyan]",
                "completed": "[green]",
                "failed": "[red]",
                "paused": "[magenta]",
            }.get(item["status"], "")
            table.add_row(
                str(item["id"]),
                item["url"][:50],
                status_style + item["status"] + "[/]",
                str(item["priority"]),
            )
        console.print(table)
        return

    if action == "clear":
        clear_queue()
        from smart_dl.ui import success

        success(_t("cli_queue_cleared"))
        return

    if action == "stats":
        stats = get_queue_stats()
        from smart_dl.ui import console

        console.print(
            "📊 [bold cyan]" + _t("cli_queue_stats") + ":[/bold cyan] "
            + _t("cli_queue_total", n=stats["total"]) + ", "
            + "[yellow]" + _t("cli_queue_pending", n=stats["pending"]) + "[/yellow], "
            + "[blue]" + _t("cli_queue_active", n=stats["active"]) + "[/blue], "
            + "[green]" + _t("cli_queue_completed", n=stats["completed"]) + "[/green], "
            + "[red]" + _t("cli_queue_failed", n=stats["failed"]) + "[/red], "
            + "[magenta]" + _t("cli_queue_paused", n=stats.get("paused", 0)) + "[/magenta]"
        )
        return

    from smart_dl.ui import warn

    warn("Unknown queue command. Usage: --queue add|start|pause|resume|list|stats|clear")
