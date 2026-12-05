"""Download engine — Smart Mode, clipping, SponsorBlock, format selection."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

import yt_dlp

from smart_dl.core.config import load_config, save_config
from smart_dl.core.cookies import get_cookie_browser
from smart_dl.core.proxy import get_current_proxy
from smart_dl.core.retry import retry_with_backoff
from smart_dl.settings import DL_SETTINGS
from smart_dl.ui import console, error, success, warn
from smart_dl.ui.progress import _progress_ctx, make_progress, stop_event, yt_hook

try:
    from smart_dl.lang import t
except ImportError:

    def t(key: str, **kwargs: Any) -> str:
        return key


# ─── Smart Mode ──────────────────────────────────────────────────────────────
def get_smart_mode() -> Dict[str, Any]:
    """Load smart mode preferences from config.

    Returns
    -------
    dict
        Preference mapping with defaults when unset or non-dict.
    """
    cfg = load_config()
    value = cfg.get("smart_mode")
    if isinstance(value, dict):
        return value
    return {
        "enabled": False,
        "quality": "best",
        "format": "mp4",
        "audio_format": "mp3",
        "audio_quality": "192",
        "embed_metadata": False,
        "embed_thumbnail": False,
        "embed_subs": False,
        "sponsorblock": False,
    }


def save_smart_mode(prefs: dict):
    """Save smart mode preferences to config."""
    cfg = load_config()
    cfg["smart_mode"] = prefs
    save_config(cfg)


def sponsorblock_postprocessors() -> list:
    """Postprocessors that fetch and cut SponsorBlock segments.

    yt-dlp's Python API does not consume ``sponsorblock_mark`` /
    ``sponsorblock_remove`` params (only the CLI ``parseOpts`` does); the
    segments must be requested and applied through postprocessors:
    ``SponsorBlock`` (fetch, ``when=after_filter``) then ``ModifyChapters``
    (cut).  ``ModifyChapters`` must run before ``FFmpegMetadata``/
    ``EmbedThumbnail``, so callers insert these at the front of the list.
    """
    return [
        {
            "key": "SponsorBlock",
            "categories": {"all"},
            "when": "after_filter",
        },
        {
            "key": "ModifyChapters",
            "remove_sponsor_segments": {"all"},
            "sponsorblock_chapter_title": "[SponsorBlock] %(category_list)s",
        },
    ]


def smart_mode_kwargs(prefs: dict, fmt: str, kwargs: dict) -> tuple:
    """Map enabled Smart Mode prefs onto CLI *defaults* for one download.

    Explicit non-default flags win over saved preferences.  Returns a
    ``(fmt, kwargs)`` pair — the same kwargs dict, updated in place, with
    *fmt* possibly replaced by the preferred quality.
    """
    if not prefs.get("enabled"):
        return fmt, kwargs

    if fmt == "bestvideo+bestaudio/best":
        q = str(prefs.get("quality") or "best")
        if q not in ("", "best"):
            from smart_dl.utils import quality_to_format

            fmt = quality_to_format(q)

    if kwargs.get("audio_format", "mp3") == "mp3":
        kwargs["audio_format"] = str(prefs.get("audio_format") or "mp3")
    if kwargs.get("audio_quality", "192") == "192":
        kwargs["audio_quality"] = str(prefs.get("audio_quality") or "192")
    if not kwargs.get("output_format"):
        pf = str(prefs.get("format") or "")
        if pf in ("mp4", "mkv", "webm", "avi", "mov"):
            kwargs["output_format"] = pf
    for flag in ("sponsorblock", "embed_metadata", "embed_thumbnail", "embed_subs"):
        if prefs.get(flag) and not kwargs.get(flag):
            kwargs[flag] = True

    return fmt, kwargs


def interactive_smart_mode():
    """Interactive menu to configure Smart Mode."""
    from rich import box
    from rich.panel import Panel
    from rich.prompt import Prompt
    from rich.table import Table

    prefs = get_smart_mode()

    while True:
        console.print()
        status = "[green]" + t("smart_on") + "[/green]" if prefs.get("enabled") else "[red]" + t("smart_off") + "[/red]"
        tbl = Table(box=box.ROUNDED, show_header=False, border_style="cyan", padding=(0,2))
        tbl.add_column(style="bold cyan", width=4, justify="right")
        tbl.add_column(style="white")
        tbl.add_column(style="dim")
        tbl.add_row("1", t("smart_toggle") + ": " + status, t("smart_toggle_desc"))
        tbl.add_row("2", t("smart_quality") + ": " + prefs.get("quality", "best"), t("smart_quality_desc"))
        tbl.add_row("3", t("smart_format") + ": " + prefs.get("format", "mp4"), t("smart_format_desc"))
        tbl.add_row("4", t("smart_audio_format") + ": " + prefs.get("audio_format", "mp3"), t("smart_audio_format_desc"))
        tbl.add_row("5", t("smart_audio_quality") + ": " + prefs.get("audio_quality", "192") + " kbps", t("smart_audio_quality_desc"))
        tbl.add_row("6", "SponsorBlock: " + (t("smart_on") if prefs.get("sponsorblock") else t("smart_off")), t("smart_sponsorblock_desc"))
        tbl.add_row("7", t("smart_embed_metadata") + ": " + (t("smart_on") if prefs.get("embed_metadata") else t("smart_off")), t("smart_embed_metadata_desc"))
        tbl.add_row("8", t("smart_embed_thumbnail") + ": " + (t("smart_on") if prefs.get("embed_thumbnail") else t("smart_off")), t("smart_embed_thumbnail_desc"))
        tbl.add_row("0", t("back"), "")
        console.print(Panel(tbl, title="[bold cyan]  " + t("smart_title") + "  [/bold cyan]",
                            border_style="cyan", padding=(0,1)))
        ch = Prompt.ask(f"  [bold yellow]{t('select')}[/bold yellow]", default="0").strip()

        if ch == "0":
            break
        elif ch == "1":
            prefs["enabled"] = not prefs.get("enabled", False)
            state = t("smart_on") if prefs["enabled"] else t("smart_off")
            success(t("smart_mode_state") + " " + state)
        elif ch == "2":
            val = Prompt.ask(f"  [bold yellow]{t('smart_quality')}[/bold yellow]", default=prefs.get("quality", "best")).strip()
            prefs["quality"] = val
        elif ch == "3":
            val = Prompt.ask(f"  [bold yellow]{t('smart_format')}[/bold yellow]", default=prefs.get("format", "mp4")).strip()
            prefs["format"] = val
        elif ch == "4":
            val = Prompt.ask(f"  [bold yellow]{t('smart_audio_format')}[/bold yellow]", default=prefs.get("audio_format", "mp3")).strip()
            prefs["audio_format"] = val
        elif ch == "5":
            val = Prompt.ask(f"  [bold yellow]{t('smart_audio_quality')}[/bold yellow]", default=prefs.get("audio_quality", "192")).strip()
            prefs["audio_quality"] = val
        elif ch == "6":
            prefs["sponsorblock"] = not prefs.get("sponsorblock", False)
        elif ch == "7":
            prefs["embed_metadata"] = not prefs.get("embed_metadata", False)
        elif ch == "8":
            prefs["embed_thumbnail"] = not prefs.get("embed_thumbnail", False)

    save_smart_mode(prefs)


# ─── Enhanced Download ──────────────────────────────────────────────────────
def build_download_opts(
    fmt="bestvideo+bestaudio/best",
    is_audio=False,
    clip=None,
    sponsorblock=False,
    audio_format="mp3",
    audio_quality="192",
    output_format=None,
    embed_metadata=False,
    embed_thumbnail=False,
    embed_subs=False,
    geo_bypass=None,
    impersonate=None,
    output_template=None,
    quiet=False,
    rate_limit=None,
    outtmpl=None,
    host="",
    logger=None,
):
    """Build yt-dlp options dict with all features — the single download
    options builder for every path (CLI dispatch, engine, web).

    Parameters
    ----------
    rate_limit : str or int or None, optional
        Human rate (``2M``) or bytes/second. Applied as yt-dlp ``ratelimit``.
    outtmpl : str, optional
        Output template; defaults to ``~/Downloads/SmartDL``.
    host : str, optional
        Host of the download in flight (used by the logger's DNS panel).
    logger : object, optional
        yt-dlp logger; defaults to ``_QuietLogger`` when *quiet* else
        ``engine.YTLogger(host=host)``.
    """
    from smart_dl.core.rate_limit import parse_limit_rate

    prx = get_current_proxy()
    maxr = DL_SETTINGS["max_retries"]
    frags = DL_SETTINGS["fragments"]

    if logger is None:
        from smart_dl.core.engine import YTLogger

        logger = _QuietLogger() if quiet else YTLogger(host=host)

    # SmartDL always drives its own progress UI: yt-dlp runs quiet and
    # reports through our logger (+ rich hook unless quiet mode).
    opts = {
        "format": fmt,
        "outtmpl": outtmpl or str(Path.home() / "Downloads" / "SmartDL" / "%(title)s [%(format_id)s].%(ext)s"),
        "continuedl": True,
        "retries": maxr,
        "fragment_retries": maxr,
        "skip_unavailable_fragments": False,
        "concurrent_fragment_downloads": frags,
        "socket_timeout": 30,
        "http_chunk_size": 10 * 1024 * 1024,
        "logger": logger,
        "progress_hooks": [] if quiet else [yt_hook],
        "quiet": True,
        "no_progress": True,
        "file_access_retries": 10,
        "extractor_retries": 10,
    }

    if rate_limit is not None:
        if isinstance(rate_limit, int):
            opts["ratelimit"] = rate_limit
        else:
            parsed = parse_limit_rate(rate_limit)
            if parsed:
                opts["ratelimit"] = parsed

    # Output format
    if output_format:
        opts["merge_output_format"] = output_format
    elif not is_audio:
        opts["merge_output_format"] = "mp4"

    # Audio extraction
    if is_audio:
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": audio_format,
            "preferredquality": audio_quality,
        }]

    # Video clipping
    if clip:
        opts["download_sections"] = {"*": clip}

    # SponsorBlock — via postprocessors (the sponsorblock_* params are
    # CLI-only in yt-dlp and silently ignored on the Python API path).
    if sponsorblock:
        if is_audio:
            warn("SponsorBlock is ignored for audio-only downloads.")
        else:
            from smart_dl.core.installer import has_ffmpeg

            pps = opts.setdefault("postprocessors", [])
            pps[0:0] = sponsorblock_postprocessors()
            if not has_ffmpeg():
                warn(
                    "ffmpeg not found — sponsor segments can be marked but not cut. "
                    "Type [bold]i[/bold] at the URL prompt to install."
                )

    # Embedding
    if embed_metadata:
        opts.setdefault("postprocessors", []).append({"key": "FFmpegMetadata"})
    if embed_thumbnail:
        opts.setdefault("postprocessors", []).append({"key": "EmbedThumbnail"})
    if embed_subs:
        opts["writesubtitles"] = True
        opts["subtitlesformat"] = "srt/best"

    # Geo-bypass (yt-dlp: boolean geo_bypass + optional country code)
    if geo_bypass:
        opts["geo_bypass"] = True
        token = str(geo_bypass).strip().upper()
        if token and token not in ("1", "TRUE", "YES", "ON"):
            opts["geo_bypass_country"] = token

    # Impersonate
    if impersonate:
        opts["impersonate"] = impersonate

    # Output template
    if output_template:
        opts["outtmpl"] = output_template

    # Proxy
    if prx:
        opts["proxy"] = prx

    # Browser cookies
    saved_b = get_cookie_browser()
    if saved_b:
        opts["cookiesfrombrowser"] = (saved_b, None, None, None)
    else:
        from smart_dl.core.cookies_file import get_cookies_file

        cookie_file = get_cookies_file()
        if cookie_file:
            opts["cookiefile"] = cookie_file

    return opts


def download_with_features(url, out_folder, fmt="bestvideo+bestaudio/best",
                           is_audio=False, **kwargs) -> bool:
    """Download with feature flags and history recording.

    Parameters
    ----------
    url : str
        Source URL.
    out_folder : pathlib.Path
        Destination directory.
    fmt : str, optional
        yt-dlp format selector.
    is_audio : bool, optional
        Audio-only extraction.
    **kwargs
        Passed to :func:`build_download_opts`.

    Returns
    -------
    bool
        ``True`` only when the download completed successfully.
    """
    from pathlib import Path

    from smart_dl.core.recorder import record_download
    from smart_dl.core.retry import RetryGaveUp

    stop_event.clear()
    maxr = DL_SETTINGS["max_retries"]

    # Smart Mode: saved preferences fill in CLI *defaults*; any explicit
    # non-default flag still wins. (Was dead code before — prefs were saved
    # but never applied to any download path.)
    fmt, kwargs = smart_mode_kwargs(get_smart_mode(), fmt, dict(kwargs))
    kwargs.setdefault("outtmpl", str(Path(out_folder) / "%(title)s [%(format_id)s].%(ext)s"))
    kwargs.setdefault("host", urlparse(url).netloc or "")

    opts = build_download_opts(fmt=fmt, is_audio=is_audio, **kwargs)
    # The outer retry_with_backoff is the retry authority
    # (yt-dlp internal retries capped at 3).
    opts["retries"] = min(maxr, 3) if maxr < 999 else 3
    opts["fragment_retries"] = opts["retries"]

    def _do_download() -> None:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])

    ok = False
    with make_progress() as prog:
        _progress_ctx["last"] = 0
        _progress_ctx["task"] = prog.add_task("[cyan]Downloading...[/cyan]", total=None)
        _progress_ctx["obj"] = prog
        try:
            retry_with_backoff(_do_download, max_retries=maxr)
            ok = True
        except KeyboardInterrupt:
            warn("Stopped by user.")
            ok = False
        except RetryGaveUp as give_up:
            if not stop_event.is_set():
                error(str(give_up)[:200])
            ok = False
        except Exception as exc:
            if not stop_event.is_set():
                error(str(exc)[:200])
            ok = False
        finally:
            _progress_ctx["task"] = None
            _progress_ctx["obj"] = None

    out_path = _progress_ctx.pop("outfile", None)
    record_download(
        url,
        success=ok,
        title=Path(str(out_path)).name if out_path else "",
        file_path=Path(str(out_path)) if out_path else None,
        format_str=fmt,
        is_audio=is_audio,
        error="" if ok else "download failed",
    )
    if ok:
        success("Download complete!  →  " + str(out_folder))
    return ok


class _QuietLogger:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass
