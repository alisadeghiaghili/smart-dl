"""Podcast download fixes: bounded retry, honest success, stale raw cleanup."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"

ORIGINAL = ("Original (no conversion)", "original", "Direct â€” fastest")


class _FakeYDL:
    def __init__(self, opts=None, fail: Exception | None = None, writes: str | None = "new-data"):
        self.opts = opts or {}
        self._fail = fail
        self._writes = writes

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def download(self, urls):
        if self._fail is not None:
            raise self._fail
        if self._writes is not None:
            target = self.opts.get("outtmpl", "podcast_raw")
            Path(str(target) + ".mp3").write_text(self._writes, encoding="utf-8")


def _fake_ytdlp(fail: Exception | None = None, writes: str | None = "new-data"):
    """Module stand-in whose YoutubeDL(opts) honors the passed opts."""

    class _Mod:
        @staticmethod
        def YoutubeDL(opts=None):
            return _FakeYDL(opts=opts, fail=fail, writes=writes)

    return _Mod()


@pytest.fixture
def _no_sleep(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)


def test_download_success_original(tmp_path: Path, monkeypatch) -> None:
    from smart_dl.extractors import podcast

    monkeypatch.setattr(podcast, "yt_dlp", _fake_ytdlp())
    monkeypatch.setattr(podcast, "get_current_proxy", lambda: "")
    ok = podcast.download_podcast_url("https://x/ep.mp3", tmp_path, ORIGINAL)
    assert ok is True
    final = tmp_path / "podcast.mp3"
    assert final.exists()
    assert final.read_text(encoding="utf-8") == "new-data"


def test_stale_raw_file_not_reused(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "podcast_raw.mp3").write_text("STALE", encoding="utf-8")
    from smart_dl.extractors import podcast

    monkeypatch.setattr(podcast, "yt_dlp", _fake_ytdlp())
    monkeypatch.setattr(podcast, "get_current_proxy", lambda: "")
    ok = podcast.download_podcast_url("https://x/ep.mp3", tmp_path, ORIGINAL)
    assert ok is True
    assert (tmp_path / "podcast.mp3").read_text(encoding="utf-8") == "new-data"
    assert not (tmp_path / "podcast_raw.mp3").exists()


def test_persistent_failure_gives_up(tmp_path: Path, monkeypatch, _no_sleep) -> None:
    from smart_dl.extractors import podcast

    monkeypatch.setattr(podcast, "_PODCAST_RETRY_DURATION", 0.02)
    monkeypatch.setattr(podcast, "yt_dlp", _fake_ytdlp(fail=ConnectionError("down")))
    monkeypatch.setattr(podcast, "get_current_proxy", lambda: "")
    ok = podcast.download_podcast_url("https://x/ep.mp3", tmp_path, ORIGINAL)
    assert ok is False  # bounded â€” must return, not loop forever


def test_keyboard_interrupt_returns_false(tmp_path: Path, monkeypatch) -> None:
    from smart_dl.extractors import podcast

    monkeypatch.setattr(podcast, "yt_dlp", _fake_ytdlp(fail=KeyboardInterrupt()))
    monkeypatch.setattr(podcast, "get_current_proxy", lambda: "")
    ok = podcast.download_podcast_url("https://x/ep.mp3", tmp_path, ORIGINAL)
    assert ok is False


def test_download_episodes_honest_counting(tmp_path: Path, monkeypatch) -> None:
    from smart_dl.extractors import podcast

    results = iter([True, False])
    monkeypatch.setattr(podcast, "download_podcast_url", lambda u, o, f=None: next(results))
    eps = [{"title": "E1", "url": "https://x/1"}, {"title": "E2", "url": "https://x/2"}]
    ok = podcast.download_episodes(eps, tmp_path, ORIGINAL)
    assert ok is False  # one failed â†’ overall failure, no success claim


def test_download_episodes_all_ok(tmp_path: Path, monkeypatch) -> None:
    from smart_dl.extractors import podcast

    monkeypatch.setattr(podcast, "download_podcast_url", lambda u, o, f=None: True)
    eps = [{"title": "E1", "url": "https://x/1"}, {"title": "E2", "url": "https://x/2"}]
    ok = podcast.download_episodes(eps, tmp_path, ORIGINAL)
    assert ok is True


def test_download_episodes_cancelled_reports_failure(tmp_path: Path, monkeypatch) -> None:
    from smart_dl.ui.progress import stop_event

    from smart_dl.extractors import podcast

    def _cancel(u, o, f=None):
        stop_event.set()
        return False

    monkeypatch.setattr(podcast, "download_podcast_url", _cancel)
    eps = [{"title": "E1", "url": "https://x/1"}, {"title": "E2", "url": "https://x/2"}]
    try:
        ok = podcast.download_episodes(eps, tmp_path, ORIGINAL)
    finally:
        stop_event.clear()
    assert ok is False

