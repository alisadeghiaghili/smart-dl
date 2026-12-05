"""CLI history command handlers."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

__all__ = ["handle_history"]

# Quality tokens that can be re-applied verbatim on re-download. Raw
# format ids (e.g. "22") and full selectors are intentionally NOT reused:
# they are ambiguous (a number can be a height or a format id) and
# re-downloading at "best" is the safe, predictable fallback.
_HEIGHTS = {144, 240, 360, 480, 720, 1080, 1440, 2160, 4320}
_PRESET_NAMES = {"best", "worst", "4k", "8k"}


def _reusable_quality_token(format_str: str) -> str:
    token = (format_str or "").strip()
    if token in _PRESET_NAMES:
        return token
    if token.isdigit() and int(token) in _HEIGHTS:
        return token
    return "best"


def handle_history(
    cmds: Optional[Sequence[str]],
    *,
    sort_by: str = "date",
    filter_by: Optional[str] = None,
    out_folder: Optional[Path] = None,
) -> None:
    """Handle ``--history`` subcommands.

    Parameters
    ----------
    cmds : sequence of str or None
        Subcommand tokens, e.g. ``["search", "keyword"]``.
    sort_by : str, optional
        Sort order for ``list`` (``--sort``).
    filter_by : str, optional
        Platform filter for ``list`` (``--filter``).
    out_folder : Path, optional
        Destination for ``re-download`` (``-o``); default download dir.

    Returns
    -------
    None
    """
    from smart_dl.core.history import init_db

    init_db()

    if not cmds:
        from smart_dl.ui import warn

        warn("Usage: --history list | search QUERY | stats | re-download ID")
        return

    action = cmds[0].lower()

    if action == "list":
        from smart_dl.core.manager import list_downloads

        list_downloads(sort_by=sort_by, filter_by=filter_by)
        return

    if action == "search":
        query = " ".join(cmds[1:])
        if not query:
            print("Usage: --history search KEYWORD")
            return
        from smart_dl.core.manager import list_downloads

        list_downloads(search=query)
        return

    if action == "stats":
        from smart_dl.core.manager import show_stats

        show_stats()
        return

    if action == "re-download":
        if len(cmds) < 2:
            print("Usage: --history re-download ID")
            return
        try:
            hist_id = int(cmds[1])
        except ValueError:
            print("Invalid ID.")
            return
        from smart_dl.core.history import get_history_by_id
        from smart_dl.core.paths import get_default_download_dir
        from smart_dl.extractors.dispatch import dispatch_url_download
        from smart_dl.ui import error, info

        entry = get_history_by_id(hist_id)
        if not entry:
            error(f"History entry {hist_id} not found.")
            return

        out = Path(out_folder or get_default_download_dir())
        out.mkdir(parents=True, exist_ok=True)
        info(f"Re-downloading: {entry.get('title') or entry['url']}")

        # Route through the registry like any other CLI download; reuse the
        # stored audio flag and quality only when it is a known token.
        ns = argparse.Namespace(
            gallery=False,
            audio_only=bool(entry.get("is_audio")),
            quality=_reusable_quality_token(str(entry.get("format_str") or "")),
            audio_format="mp3",
            audio_quality="192",
            clip=None,
            sponsorblock=False,
            format=None,
            embed_metadata=False,
            embed_thumbnail=False,
            embed_subs=False,
            geo_bypass=None,
            impersonate=None,
            output_template=None,
            quiet=False,
            limit_rate=None,
            max_episodes=None,
            all_episodes=False,
            all=False,
            max_lessons=None,
        )
        ok = dispatch_url_download(entry["url"], ns, out)
        if not ok:
            error("Re-download failed.")
            sys.exit(1)
        return

    from smart_dl.ui import warn

    warn("Unknown history command. Usage: --history list|search|stats|re-download")
