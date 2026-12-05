"""History command fixes: re-download routing/exit code, list sort/filter."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"


@pytest.fixture
def history_db(tmp_path, monkeypatch):
    from smart_dl.core import history as history_store

    db = tmp_path / "history.db"
    history_store.set_history_db_path_for_tests(db)
    history_store.init_db()
    yield db
    history_store.set_history_db_path_for_tests(None)


def _add_row(url, title="T", status="completed", format_str="best", is_audio=False):
    from smart_dl.core import history as history_store

    history_store.add_to_history(
        url=url,
        title=title,
        platform="test",
        file_path="",
        file_size=0,
        format_str=format_str,
        is_audio=is_audio,
        status=status,
        error="",
    )


class TestReusableQualityToken:
    def test_presets_and_heights(self) -> None:
        from smart_dl.commands.history_cmds import _reusable_quality_token

        assert _reusable_quality_token("720") == "720"
        assert _reusable_quality_token("4k") == "4k"
        assert _reusable_quality_token("best") == "best"

    def test_ambiguous_or_raw_falls_back_to_best(self) -> None:
        from smart_dl.commands.history_cmds import _reusable_quality_token

        assert _reusable_quality_token("22") == "best"  # raw format id
        assert _reusable_quality_token("bestvideo+bestaudio/best") == "best"
        assert _reusable_quality_token("") == "best"


class TestRedownload:
    def test_routes_via_registry_and_reports_failure(
        self, history_db, tmp_path, monkeypatch
    ) -> None:
        from smart_dl.commands.history_cmds import handle_history

        _add_row("https://aparat.com/v/xyz", title="Aparat video")
        entry_id = None
        from smart_dl.core import history as history_store

        rows = history_store.get_history(limit=1)
        entry_id = rows[0]["id"]

        calls = []
        from smart_dl.extractors import dispatch

        def fake_dispatch(url, args, out_folder):
            calls.append({"url": url, "quality": args.quality, "out": str(out_folder)})
            return False  # simulate failure

        monkeypatch.setattr(dispatch, "dispatch_url_download", fake_dispatch)

        with pytest.raises(SystemExit) as exc:
            handle_history(["re-download", str(entry_id)], out_folder=tmp_path / "dl")
        assert exc.value.code == 1
        assert calls[0]["url"] == "https://aparat.com/v/xyz"
        assert calls[0]["out"] == str(tmp_path / "dl")

    def test_reuses_stored_audio_flag(self, history_db, tmp_path, monkeypatch) -> None:
        from smart_dl.commands.history_cmds import handle_history

        _add_row("https://www.youtube.com/watch?v=aud", is_audio=True)
        from smart_dl.core import history as history_store

        entry_id = history_store.get_history(limit=1)[0]["id"]

        seen = {}

        def fake_dispatch(url, args, out_folder):
            seen["is_audio"] = args.audio_only
            seen["quality"] = args.quality
            return True

        from smart_dl.extractors import dispatch

        monkeypatch.setattr(dispatch, "dispatch_url_download", fake_dispatch)
        handle_history(["re-download", str(entry_id)], out_folder=tmp_path / "dl")
        assert seen["is_audio"] is True
        assert seen["quality"] == "best"

    def test_missing_id_no_crash(self, history_db) -> None:
        from smart_dl.commands.history_cmds import handle_history

        handle_history(["re-download", "9999"])  # must not raise


class TestListFlags:
    def test_list_passes_sort_and_filter(self, history_db, monkeypatch) -> None:
        from smart_dl.commands.history_cmds import handle_history

        calls = []
        from smart_dl.core import manager

        def fake_list(**kwargs):
            calls.append(kwargs)

        monkeypatch.setattr(manager, "list_downloads", fake_list)
        handle_history(["list"], sort_by="size", filter_by="youtube")
        assert calls[0]["sort_by"] == "size"
        assert calls[0]["filter_by"] == "youtube"
