"""Podcast extractor — RSS parser, direct audio, podcast handler."""
from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET
from typing import Any

import requests
import yt_dlp
from rich import box
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt
from rich.table import Table

from smart_dl.core.installer import has_ffmpeg
from smart_dl.core.proxy import get_current_proxy
from smart_dl.settings import DL_SETTINGS
from smart_dl.ui import console, error, info, print_section, success, warn
from smart_dl.ui.progress import stop_event
from smart_dl.utils import fmt_size

try:
    from smart_dl.lang import t
except ImportError:

    def t(key: str, **kwargs: Any) -> str:
        return key


def _is_rss(text):
    """Check if text is an RSS/Atom feed."""
    return "<rss" in text[:2000] or "<feed" in text[:2000]


def _parse_rss(text):
    """Parse RSS feed and return list of (title, url) tuples."""
    items = []
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        # Fallback to regex if XML is malformed
        return _parse_rss_regex(text)

    # Handle RSS 2.0
    for item in root.iter("item"):
        title = _get_text(item, "title", "Episode")
        url = _get_enclosure_url(item)
        if url:
            items.append((title, url))

    # Handle Atom
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.iter("{http://www.w3.org/2005/Atom}entry"):
        title = _get_text(entry, "{http://www.w3.org/2005/Atom}title", "Episode", ns)
        url = _get_atom_link(entry)
        if url:
            items.append((title, url))

    return items


def _get_text(element, tag, default="", ns=None):
    """Get text content of an XML element."""
    child = element.find(tag, ns) if ns else element.find(tag)
    if child is not None and child.text:
        return child.text.strip()
    return default


def _get_enclosure_url(item):
    """Get URL from RSS enclosure element."""
    enc = item.find("enclosure")
    if enc is not None:
        url = enc.get("url", "")
        if url:
            return url.strip()
    return None


def _get_atom_link(entry):
    """Get URL from Atom link element."""
    for link in entry.findall("{http://www.w3.org/2005/Atom}link"):
        href = link.get("href", "")
        if href:
            return href.strip()
    return None


def _parse_rss_regex(text):
    """Fallback RSS parser using regex (for malformed XML)."""
    items = []
    for block in re.findall(r'<item[^>]*>(.*?)</item>', text, re.DOTALL):
        title_m = re.search(r'<title[^>]*><!\[CDATA\[(.+?)\]\]>|<title[^>]*>([^<]+)<', block)
        enc_m   = re.search(r'<enclosure[^>]+url=["\'"]([^"\']+)["\'"][^>]*/?>|<enclosure[^>]+url=([^\s>]+)', block)
        title   = (title_m.group(1) or title_m.group(2)).strip() if title_m else "Episode"
        url     = (enc_m.group(1) or enc_m.group(2)).strip() if enc_m else None
        if url: items.append((title, url))
    return items


def podcast_quality_menu(raw_sz=None):
    """Show quality selection menu for podcast downloads."""
    print_section("Quality \u2014 podcast", "\u2699")
    rows = [
        ("Original (no conversion)", "original", "Direct \u2014 fastest"),
        ("MP3  192 kbps",            "mp3",      "Good quality \u2014 requires ffmpeg"),
        ("MP3  128 kbps",            "mp3_128",  "Smaller file"),
        ("MP3  320 kbps",            "mp3_320",  "Highest MP3 quality"),
        ("M4A (AAC) 128k",           "m4a",      "Best for Apple"),
        ("OGG  192 kbps",            "ogg",      "Open format"),
    ]
    t = Table(box=box.ROUNDED, show_header=True, border_style="cyan", padding=(0,1))
    t.add_column("#",       style="bold cyan", width=5,  justify="right")
    t.add_column("Quality", style="white",     width=23)
    t.add_column("Format",  style="dim",       width=9)
    t.add_column("Size",    style="dim",       width=14)
    t.add_column("Note",    style="dim",       width=31)
    for i, (label, fmt, note) in enumerate(rows, 1):
        if fmt == "original":
            sz = fmt_size(raw_sz) if raw_sz else "?"
        else:
            sz = ("~" + fmt_size(raw_sz)) if raw_sz else "?"
        t.add_row(str(i), label, fmt.split()[0], sz, note)
    console.print(t)
    if not has_ffmpeg():
        warn("Conversion options require ffmpeg")
        info("Type [bold]i[/bold] at the URL prompt to install ffmpeg from within SmartDL.")
    while True:
        try:
            sel = Prompt.ask("  [bold yellow]Select quality #[/bold yellow]", default="1").strip()
        except (KeyboardInterrupt, EOFError):
            return None
        if sel.isdigit() and 1 <= int(sel) <= len(rows):
            return rows[int(sel)-1]
        warn("Enter a number between 1 and " + str(len(rows)) + ".")


def _convert_audio(raw_path, out_path, fmt_key):
    """Convert audio file using ffmpeg."""
    bitrate_map = {"mp3":"192k","mp3_128":"128k","mp3_320":"320k","m4a":"128k","ogg":"192k"}
    ext_map     = {"mp3":"mp3","mp3_128":"mp3","mp3_320":"mp3","m4a":"m4a","ogg":"ogg"}
    bitrate = bitrate_map.get(fmt_key,"192k")
    ext     = ext_map.get(fmt_key,"mp3")
    final   = out_path.with_suffix("." + ext)
    with Progress(SpinnerColumn(spinner_name="dots"), TextColumn("{task.description}"), BarColumn(complete_style="cyan bold", pulse_style="cyan"),
                  transient=True, console=console) as prog:
        prog.add_task("Converting to " + ext.upper() + "...", total=None)
        subprocess.check_call(
            ["ffmpeg","-y","-i",str(raw_path),"-b:a",bitrate,str(final)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    return final


# Same wall-clock retry budget as core.retry.retry_with_backoff (30 min).
_PODCAST_RETRY_DURATION = 1800.0


def download_podcast_url(url, out_folder, fmt_tuple=None) -> bool:
    """Download a podcast audio file with bounded retry.

    Parameters
    ----------
    url : str
        Direct audio URL.
    out_folder : pathlib.Path
        Destination directory.
    fmt_tuple : tuple, optional
        ``(label, fmt_key, note)`` from :func:`podcast_quality_menu`.
        Defaults to original/no-convert for non-interactive callers.

    Returns
    -------
    bool
        ``True`` only when the file was downloaded (and converted, if a
        conversion format was chosen).
    """
    import time

    stop_event.clear()
    if fmt_tuple is None:
        fmt_tuple = ("Original (no conversion)", "original", "Direct — fastest")
    label, fmt_key, _ = fmt_tuple
    prx = get_current_proxy()
    max_r = DL_SETTINGS["max_retries"]
    frags = DL_SETTINGS["fragments"]
    retry_label = "infinite" if max_r >= 999 else str(max_r)

    print_section("Downloading", "\u2193")
    info("Resume enabled  \u00b7  " + retry_label + " retr" + ("y" if max_r==1 else "ies") +
         "  \u00b7  " + str(frags) + "-thread fragments")

    ydl_opts = {
        "outtmpl":         str(out_folder / "podcast_raw"),
        "quiet":           True,
        "no_warnings":     True,
        "continuedl":      True,
        "retries":         max_r,
        "fragment_retries":max_r,
        "concurrent_fragment_downloads": frags,
        "noprogress":      True,
    }
    if prx: ydl_opts["proxy"] = prx

    # A previous failed run may have left stale raw files behind — they
    # must not be mistaken for this download's output.
    for stale in out_folder.glob("podcast_raw*"):
        try:
            stale.unlink()
        except OSError:
            pass

    start = time.monotonic()
    attempt = 0
    while not stop_event.is_set():
        attempt += 1
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            candidates = list(out_folder.glob("podcast_raw*"))
            if not candidates:
                error("Download finished but no file was produced.")
                return False
            raw = candidates[0]

            if fmt_key == "original":
                suffix = raw.suffix.lstrip(".") or "mp3"
                out = out_folder / ("podcast." + suffix)
                raw.rename(out)
                success("Downloaded: " + out.name)
                return True

            if not has_ffmpeg():
                error("ffmpeg not found. Install it first (type i at URL prompt).")
                warn("Raw file saved: " + str(raw))
                return False
            out = out_folder / "podcast"
            try:
                final = _convert_audio(raw, out, fmt_key)
                raw.unlink(missing_ok=True)
                success("Downloaded: " + final.name)
                return True
            except Exception as e:
                _estr = str(e)
                if "3199971767" in _estr or "BEF00007" in _estr.upper():
                    error("ffmpeg could not convert \u2014 file may be DRM-protected or corrupted.")
                    info("Spotify tracks are DRM-protected and cannot be converted.")
                    info("Try a different source, or use option 1 (Original) to keep the raw file.")
                else:
                    error("ffmpeg error: " + _estr)
                warn("Raw file saved: " + str(raw))
                return False

        except KeyboardInterrupt:
            warn("Stopped by user.")
            return False
        except Exception as e:
            if stop_event.is_set():
                return False
            warn("[" + str(attempt) + "] Error: " + str(e)[:120])
            if time.monotonic() - start >= _PODCAST_RETRY_DURATION:
                error("Gave up after " + str(int(_PODCAST_RETRY_DURATION // 60)) + " min of retries.")
                return False
            time.sleep(min(attempt * 2, 30))

    return False


def download_episodes(
    episodes,
    out_folder,
    fmt_tuple,
    *,
    max_episodes: int | None = None,
) -> bool:
    """Download a sequence of podcast episodes with one shared format.

    Parameters
    ----------
    episodes : Iterable
        Items with ``url`` and optional ``title``.
    out_folder : pathlib.Path
        Destination directory.
    fmt_tuple : tuple
        Quality row from :func:`podcast_quality_menu`.
    max_episodes : int, optional
        Cap on episodes processed.

    Returns
    -------
    bool
        ``True`` when at least one episode succeeded and none failed.
    """
    stop_event.clear()
    out_folder.mkdir(parents=True, exist_ok=True)
    ok = failed = 0
    total = len(list(episodes)) if hasattr(episodes, "__len__") else None
    selected = list(episodes)
    if max_episodes is not None:
        selected = selected[: max(0, int(max_episodes))]

    for index, ep in enumerate(selected, 1):
        if stop_event.is_set():
            break
        url = ep["url"] if isinstance(ep, dict) else getattr(ep, "url", "")
        title = ""
        if isinstance(ep, dict):
            title = ep.get("title") or ""
        elif hasattr(ep, "title"):
            title = ep.title
        info(f"[{index}/{total or len(selected)}] {(title or url)[:70]}")
        try:
            if download_podcast_url(url, out_folder, fmt_tuple):
                ok += 1
            else:
                warn(f"Failed: {title or url[:60]}")
                failed += 1
        except Exception as exc:
            warn("Failed: " + str(exc)[:80])
            failed += 1

    if ok == 0 and failed == 0:
        return False
    if failed:
        warn(f"Downloaded {ok}/{ok + failed} episode(s) — {failed} failed → {out_folder}")
        return False
    success(f"Downloaded {ok}/{ok + failed} episode(s) → {out_folder}")
    return True


def handle_podcast(url, out_folder, *, max_episodes: int | None = None,
                   download_all: bool = False) -> bool:
    """Handle podcast URL — detect type and download.

    Parameters
    ----------
    url : str
        Feed, audio file, or podcast platform page.
    out_folder : pathlib.Path
        Destination directory.
    max_episodes : int, optional
        Cap when downloading multiple episodes.
    download_all : bool, optional
        Skip the episode picker and download every episode in the feed.

    Returns
    -------
    bool
        ``True`` on success.
    """
    print_section("Analyzing podcast link", "\U0001f3a4")
    from smart_dl.extractors.podcast_meta import (
        detect_podcast_platform,
        is_podcast_platform_url,
        parse_rss_episodes,
        rss_from_platform_url,
    )

    platform = detect_podcast_platform(url)
    if platform != "Unknown":
        info("Detected platform: " + platform)

    prx = get_current_proxy()
    try:
        s = requests.Session()
        if prx:
            s.proxies = {"http": prx, "https": prx}
        resp = s.get(url, timeout=15, allow_redirects=True,
                     headers={"User-Agent":"Mozilla/5.0"})
        raw_sz = None
        cl = resp.headers.get("Content-Length", "")
        if cl.isdigit():
            raw_sz = int(cl)
        ct   = resp.headers.get("Content-Type","")
        text = resp.text

        # Platform page → try to discover RSS
        if is_podcast_platform_url(url) and not _is_rss(text) and "xml" not in ct:
            from smart_dl.extractors.castbox import (
                castbox_episode_lessons,
                is_castbox_url,
            )

            if is_castbox_url(url):
                feed = rss_from_platform_url(url, text)
                if feed:
                    info("Found Castbox RSS: " + feed[:80])
                    return handle_podcast(
                        feed,
                        out_folder,
                        max_episodes=max_episodes,
                        download_all=download_all,
                    )
                from smart_dl.extractors.castbox import extract_castbox_audio_urls

                audio_urls = extract_castbox_audio_urls(text)
                if audio_urls:
                    info(f"Found {len(audio_urls)} Castbox audio file(s)")
                    fmt = podcast_quality_menu(raw_sz=raw_sz)
                    if fmt is None:
                        return False
                    eps = [
                        {"title": u.rsplit("/", 1)[-1][:80], "url": u}
                        for u in audio_urls
                    ]
                    return download_episodes(
                        eps, out_folder, fmt, max_episodes=max_episodes
                    )
                raw_eps = castbox_episode_lessons(text, limit=50) or []
                eps = []
                for item in raw_eps:
                    if isinstance(item, dict):
                        item_url = str(item.get("url") or "")
                        item_title = str(item.get("title") or "")
                    else:
                        item_url = str(getattr(item, "url", "") or "")
                        item_title = str(getattr(item, "title", "") or "")
                    if item_url:
                        eps.append(
                            {
                                "title": (item_title or item_url.rsplit("/", 1)[-1])[:80],
                                "url": item_url,
                            }
                        )
                if eps:
                    info(f"Found {len(eps)} Castbox episode link(s)")
                    fmt = podcast_quality_menu(raw_sz=raw_sz)
                    if fmt is None:
                        return False
                    return download_episodes(
                        eps, out_folder, fmt, max_episodes=max_episodes
                    )

            feed = rss_from_platform_url(url, text)
            if feed:
                info("Found RSS feed: " + feed[:80])
                return handle_podcast(
                    feed,
                    out_folder,
                    max_episodes=max_episodes,
                    download_all=download_all,
                )

        # RSS feed
        if "xml" in ct or "rss" in ct or _is_rss(text):
            episodes = parse_rss_episodes(text, limit=50)
            if not episodes:
                error("RSS feed found but no episodes.")
                return False
            t = Table(box=box.ROUNDED, show_header=True, border_style="cyan", padding=(0,1))
            t.add_column("#",     style="bold cyan", width=5, justify="right")
            t.add_column("Title", style="white")
            for i, ep in enumerate(episodes[:20], 1):
                t.add_row(str(i), (ep.title or "Episode")[:70])
            console.print(t)

            fmt = podcast_quality_menu(raw_sz=raw_sz)
            if fmt is None:
                return False

            if download_all:
                return download_episodes(
                    episodes, out_folder, fmt, max_episodes=max_episodes
                )

            while True:
                sel = Prompt.ask(
                    "  [bold yellow]Episode #[/bold yellow] [dim](a = all)[/dim]",
                    default="1",
                ).strip()
                if sel.lower() == "a":
                    return download_episodes(
                        episodes, out_folder, fmt, max_episodes=max_episodes
                    )
                if sel.isdigit() and 1 <= int(sel) <= len(episodes[:20]):
                    ep = episodes[int(sel) - 1]
                    return bool(download_podcast_url(ep.url, out_folder, fmt))
                warn("Invalid selection.")

        # direct audio
        if "audio" in ct or url.lower().endswith((".mp3",".m4a",".ogg",".opus",".flac",".wav")):
            fmt = podcast_quality_menu(raw_sz=raw_sz)
            if fmt is None:
                return False
            return bool(download_podcast_url(url, out_folder, fmt))

    except Exception as fetch_exc:  # noqa: BLE001 — fall back to yt-dlp, but say so
        info("Direct fetch failed (" + str(fetch_exc)[:80] + ") — trying yt-dlp fallback...")

    # fallback: yt-dlp
    from smart_dl.extractors.youtube import download_yt, yt_quality_menu
    try:
        ydl_opts: dict = {"quiet": True, "no_warnings": True}
        if prx:
            ydl_opts["proxy"] = prx
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            media_info = ydl.extract_info(url, download=False)

        fmts = media_info.get("formats", []) if media_info else []
        has_video = any(
            f.get("vcodec", "none") not in (None, "none") for f in fmts
        )

        if has_video and media_info:
            fmt, is_audio = yt_quality_menu(media_info)
            if fmt is not None:
                return download_yt(url, out_folder, fmt, is_audio)
            return False
        fmt = podcast_quality_menu()
        if fmt is None:
            return False
        return bool(download_podcast_url(url, out_folder, fmt))
    except Exception as e:
        error("Cannot handle this URL: " + str(e)[:120])
        return False
