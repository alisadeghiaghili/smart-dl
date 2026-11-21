"""Streamlit web GUI smoke tests via AppTest (offline, no downloads)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"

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
