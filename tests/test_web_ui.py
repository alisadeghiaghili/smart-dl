"""Streamlit web GUI smoke tests via AppTest (offline, no downloads)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"

# streamlit is an optional extra; CI installs only [dev]. Skip, don't fail,
# when it is not installed (same reason best_thumbnail moved to utils in 3.17).
pytest.importorskip("streamlit", reason="streamlit (web extra) not installed")

WEB_PATH = Path(__file__).resolve().parent.parent / "smart_dl" / "web.py"


@pytest.fixture
def hermetic_dbs(tmp_path, monkeypatch):
    """Keep the web app's queue/history DBs out of the real data dir."""
    from smart_dl.core import history as history_store
    from smart_dl.core import queue as queue_store

    history_store.set_history_db_path_for_tests(tmp_path / "history.db")
    history_store.init_db()
    queue_store.set_queue_db_path_for_tests(tmp_path / "queue.db")
    queue_store.init_db()
    yield tmp_path
    history_store.set_history_db_path_for_tests(None)
    queue_store.set_queue_db_path_for_tests(None)


def _app():
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(WEB_PATH), default_timeout=60)


def test_web_app_runs_without_exceptions(hermetic_dbs):
    at = _app()
    at.run()
    assert not at.exception


def test_web_app_detects_platforms(hermetic_dbs):
    at = _app()
    at.run()

    url_input = next(ti for ti in at.text_input if "Paste URL" in ti.label)
    url_input.set_value("https://aparat.com/v/some-video").run()
    assert not at.exception
    info_texts = " ".join(i.value for i in at.info)
    assert "Aparat" in info_texts

    url_input.set_value("https://www.youtube.com/watch?v=abc123").run()
    assert not at.exception
    info_texts = " ".join(i.value for i in at.info)
    assert "YouTube" in info_texts

    url_input.set_value("https://example.com/playlist/abc").run()
    assert not at.exception
    info_texts = " ".join(i.value for i in at.info)
    assert "Playlist" in info_texts


def test_queue_button_disabled_when_empty(hermetic_dbs):
    at = _app()
    at.run()
    start_btn = next(b for b in at.button if "Start Queue" in b.label)
    assert start_btn.disabled is True


class TestWebPlaylistRouting:
    """do_download must route playlist URLs to handle_playlist (non-interactive)."""

    def test_playlist_routes_to_handle_playlist(self, hermetic_dbs, monkeypatch):
        import smart_dl.web as web

        seen = {}

        def fake_handle_playlist(url, out_folder, audio_only=False, quality="best",
                                 audio_format="mp3", interactive=True):
            seen.update(url=url, audio_only=audio_only, interactive=interactive, quality=quality)
            return True

        monkeypatch.setattr("smart_dl.extractors.youtube.handle_playlist", fake_handle_playlist)
        monkeypatch.setattr(web, "get_current_proxy", lambda: "")

        ok = web.do_download(
            "https://www.youtube.com/playlist?list=PL123",
            str(hermetic_dbs / "out"),
            "bestvideo+bestaudio/best",
            False,
        )
        assert ok is True
        assert seen["interactive"] is False
        assert seen["url"].endswith("list=PL123")

    def test_single_video_does_not_route_to_playlist(self, hermetic_dbs, monkeypatch):
        import smart_dl.web as web

        # A non-playlist URL must go to download_with_features, not handle_playlist.
        monkeypatch.setattr(
            "smart_dl.extractors.youtube.handle_playlist",
            lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not be called")),
        )
        monkeypatch.setattr(web, "get_current_proxy", lambda: "")
        monkeypatch.setattr(
            "smart_dl.core.downloader.download_with_features",
            lambda *a, **k: True,
        )
        ok = web.do_download(
            "https://www.youtube.com/watch?v=abc",
            str(hermetic_dbs / "out"),
            "best",
            False,
        )
        assert ok is True
