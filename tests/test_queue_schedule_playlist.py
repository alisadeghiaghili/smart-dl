"""Regression tests: queue flags, scheduler --once, non-interactive playlists.

Covers the fixes for:
- ``--queue add`` dropping ``-q`` / ``--audio-only`` (B4)
- ``--queue start`` ignoring ``-o`` (B4)
- ``--schedule start --once`` enqueuing but never downloading (B2)
- schedule jobs losing their stored format/is_audio (B2)
- YouTube playlists crashing (EOFError) or opening menus on CLI/queue runs (B3)
"""

from __future__ import annotations

import io
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"


@pytest.fixture
def dbs(tmp_path, monkeypatch: pytest.MonkeyPatch):
    from smart_dl.core import queue as queue_store
    from smart_dl.core.config import set_config_path_for_tests
    from smart_dl.core.scheduler import set_schedule_db_path_for_tests

    set_schedule_db_path_for_tests(tmp_path / "sched.db")
    queue_store.set_queue_db_path_for_tests(tmp_path / "queue.db")
    queue_store.init_db()
    set_config_path_for_tests(tmp_path / "config.json")
    yield tmp_path
    set_schedule_db_path_for_tests(None)
    queue_store.set_queue_db_path_for_tests(None)
    set_config_path_for_tests(None)


# ─── Queue add/start flags ─────────────────────────────────────────────────

class TestQueueAddFlags:
    def test_add_stores_quality_token(self, dbs) -> None:
        from smart_dl.commands.queue_cmds import handle_queue
        from smart_dl.core import queue as queue_store

        handle_queue(
            ["add", "https://www.youtube.com/watch?v=abc"],
            lambda item, out: True,
            default_fmt="720",
        )
        rows = queue_store.get_queue()
        assert rows[0]["format_str"] == "720"
        assert rows[0]["is_audio"] == 0

    def test_add_stores_audio_only(self, dbs) -> None:
        from smart_dl.commands.queue_cmds import handle_queue
        from smart_dl.core import queue as queue_store

        handle_queue(
            ["add", "https://www.youtube.com/watch?v=abc"],
            lambda item, out: True,
            is_audio=True,
        )
        rows = queue_store.get_queue()
        assert rows[0]["is_audio"] == 1

    def test_add_default_best(self, dbs) -> None:
        from smart_dl.commands.queue_cmds import handle_queue
        from smart_dl.core import queue as queue_store

        handle_queue(["add", "https://www.youtube.com/watch?v=abc"], lambda item, out: True)
        rows = queue_store.get_queue()
        assert rows[0]["format_str"] == "best"


class TestQueueStartOutFolder:
    def test_start_honors_out_folder(self, dbs, tmp_path) -> None:
        from smart_dl.commands.queue_cmds import handle_queue
        from smart_dl.core import queue as queue_store

        out_dir = tmp_path / "out"
        queue_store.add_to_queue(["https://www.youtube.com/watch?v=abc"])
        seen = []

        def fake_item(item, out_folder):
            seen.append(Path(out_folder))
            return True

        handle_queue(["start"], fake_item, out_folder=out_dir)
        assert seen and seen[0] == out_dir


# ─── Queue routing for playlists (B4) ──────────────────────────────────────

class _FakeYDL:
    def __init__(self, opts=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=False):
        return {
            "title": "PL",
            "entries": [
                {"id": "a1", "title": "A", "url": "https://www.youtube.com/watch?v=a1"},
                {"id": "a2", "title": "B", "url": "https://www.youtube.com/watch?v=a2"},
            ],
        }


class _FakeYTDLModule:
    """Module stand-in: handle_playlist calls ``yt_dlp.YoutubeDL(...)``."""

    YoutubeDL = _FakeYDL


class TestQueueItemRouting:
    def test_youtube_playlist_routes_noninteractive(self, dbs, monkeypatch) -> None:
        from smart_dl.commands.downloads import queue_download_item
        from smart_dl.extractors import youtube as yt

        calls = []
        monkeypatch.setattr(yt, "yt_dlp", _FakeYTDLModule())
        monkeypatch.setattr(yt, "get_current_proxy", lambda: "")
        monkeypatch.setattr(yt, "download_yt", lambda u, out, fmt, is_audio=False: calls.append(u) or True)
        monkeypatch.setattr(sys, "stdin", io.StringIO(""))  # EOF if any prompt is reached

        item = {"id": 1, "url": "https://www.youtube.com/playlist?list=PL123",
                "format_str": "best", "is_audio": 0}
        ok = queue_download_item(item, dbs / "out")
        assert ok is True
        assert calls == ["https://www.youtube.com/watch?v=a1", "https://www.youtube.com/watch?v=a2"]

    def test_aparat_playlist_routes_to_aparat_handler(self, dbs, monkeypatch) -> None:
        from smart_dl.commands.downloads import queue_download_item
        from smart_dl.extractors import aparat

        calls = []
        monkeypatch.setattr(aparat, "handle_aparat_playlist", lambda u, out: calls.append(u) or True)

        item = {"id": 1, "url": "https://aparat.com/playlist/abc", "format_str": "best", "is_audio": 0}
        ok = queue_download_item(item, dbs / "out")
        assert ok is True
        assert calls == ["https://aparat.com/playlist/abc"]

    def test_row_quality_token_reaches_download(self, dbs, monkeypatch) -> None:
        from smart_dl.commands.downloads import queue_download_item

        seen = {}

        def fake_download_yt(url, out, fmt, is_audio):
            seen["fmt"] = fmt
            seen["is_audio"] = is_audio
            return True

        from smart_dl.extractors import youtube as yt

        monkeypatch.setattr(yt, "download_yt", fake_download_yt)
        item = {"id": 1, "url": "https://www.youtube.com/watch?v=abc",
                "format_str": "720", "is_audio": 1}
        queue_download_item(item, dbs / "out")
        from smart_dl.utils import quality_to_format

        assert seen["fmt"] == quality_to_format("720")
        assert seen["is_audio"] is True


# ─── Scheduler --once (B2) ─────────────────────────────────────────────────

class TestProcessDue:
    def test_returns_ids_of_new_queue_rows(self, dbs) -> None:
        from smart_dl.core import queue as queue_store
        from smart_dl.core.scheduler import add_scheduled_url, process_due

        now = time.time()
        add_scheduled_url("https://example.com/past", now - 10)
        add_scheduled_url("https://example.com/future", now + 3600)
        result = process_due(now=now)
        assert result["due"] == 1
        assert result["enqueued"] == 1
        assert len(result["ids"]) == 1
        rows = queue_store.get_queue()
        assert result["ids"] == [rows[0]["id"]]
        assert rows[0]["url"] == "https://example.com/past"

    def test_keeps_stored_format_and_audio(self, dbs) -> None:
        from smart_dl.core import queue as queue_store
        from smart_dl.core.scheduler import add_scheduled_url, process_due

        now = time.time()
        add_scheduled_url("https://example.com/q1", now - 1, fmt="720", is_audio=True)
        add_scheduled_url("https://example.com/q2", now - 1, fmt="1080", is_audio=False)
        process_due(now=now)

        rows = {r["url"]: r for r in queue_store.get_queue()}
        assert rows["https://example.com/q1"]["format_str"] == "720"
        assert rows["https://example.com/q1"]["is_audio"] == 1
        assert rows["https://example.com/q2"]["format_str"] == "1080"
        assert rows["https://example.com/q2"]["is_audio"] == 0


class TestProcessQueueIds:
    def test_only_given_ids_processed(self, dbs) -> None:
        from smart_dl.core import queue as queue_store
        from smart_dl.core.queue import add_to_queue, process_queue

        # add three items, process only the middle one
        added = add_to_queue([
            "https://example.com/1",
            "https://example.com/2",
            "https://example.com/3",
        ])
        assert added == 3
        all_rows = queue_store.get_queue()
        target = {all_rows[1]["id"]}

        processed = []
        res = process_queue(lambda item: (processed.append(item["id"]), True)[1], ids=target)

        assert res["processed"] == 1
        assert processed == sorted(target)
        remaining = {r["url"] for r in queue_store.get_queue("pending")}
        assert "https://example.com/2" not in remaining
        assert remaining == {"https://example.com/1", "https://example.com/3"}


class TestHandleScheduleStartOnce:
    def test_once_downloads_due_jobs(self, dbs, monkeypatch) -> None:
        from smart_dl.commands import downloads as dl_cmds
        from smart_dl.commands.schedule_cmds import handle_schedule
        from smart_dl.core import paths
        from smart_dl.core import queue as queue_store
        from smart_dl.core.scheduler import add_scheduled_url

        monkeypatch.setattr(paths, "get_default_download_dir", lambda: dbs / "dl")
        now = time.time()
        add_scheduled_url("https://example.com/due", now - 1)
        # A pre-existing queue item that must NOT be touched by --once
        queue_store.add_to_queue(["https://example.com/preexisting"])

        called_with = []

        def fake_download_item(item, out_folder):
            called_with.append(item["url"])
            return True

        monkeypatch.setattr(dl_cmds, "queue_download_item", fake_download_item)
        handle_schedule(["start", "--once"])

        assert called_with == ["https://example.com/due"]
        statuses = {r["url"]: r["status"] for r in queue_store.get_queue()}
        assert statuses["https://example.com/due"] == "completed"
        assert statuses["https://example.com/preexisting"] == "pending"


# ─── handle_playlist non-interactive (B3) ─────────────────────────────────

class TestHandlePlaylistNonInteractive:
    def _patch_yt(self, monkeypatch):
        from smart_dl.extractors import youtube as yt

        monkeypatch.setattr(yt, "yt_dlp", _FakeYTDLModule())
        monkeypatch.setattr(yt, "get_current_proxy", lambda: "")
        return yt

    def test_no_prompts_and_all_download(self, dbs, monkeypatch) -> None:
        yt = self._patch_yt(monkeypatch)
        calls = []
        monkeypatch.setattr(yt, "download_yt", lambda u, out, fmt, is_audio=False: calls.append((u, fmt)) or True)
        monkeypatch.setattr(sys, "stdin", io.StringIO(""))  # EOF if a prompt is reached

        ok = yt.handle_playlist(
            "https://www.youtube.com/playlist?list=PL123",
            dbs / "out",
            quality="720",
            interactive=False,
        )
        assert ok is True
        from smart_dl.utils import quality_to_format

        assert len(calls) == 2
        assert all(fmt == quality_to_format("720") for _, fmt in calls)

    def test_failure_reports_false(self, dbs, monkeypatch) -> None:
        yt = self._patch_yt(monkeypatch)
        monkeypatch.setattr(yt, "download_yt", lambda u, out, fmt, is_audio=False: u.endswith("a2") or False)
        monkeypatch.setattr(sys, "stdin", io.StringIO(""))

        ok = yt.handle_playlist(
            "https://www.youtube.com/playlist?list=PL123",
            dbs / "out",
            interactive=False,
        )
        assert ok is False  # one video failed → overall failure, no success claim
