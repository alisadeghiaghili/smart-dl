"""Unit tests for SmartDL core modules."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"


class TestConfigPersistence:
    def test_load_empty(self):
        from smart_dl.core.config import load_config
        # Should not crash even if file doesn't exist
        cfg = load_config()
        assert isinstance(cfg, dict)

    def test_save_and_load(self, tmp_path):
        from smart_dl.core.config import load_config, save_config, set_config_path_for_tests

        test_config = tmp_path / "config.json"
        set_config_path_for_tests(test_config)
        try:
            assert save_config({"test": "value", "nested": {"key": 123}}) is True
            loaded = load_config()
            assert loaded["test"] == "value"
            assert loaded["nested"]["key"] == 123
        finally:
            set_config_path_for_tests(None)

    def test_save_permission_error(self, tmp_path):
        from smart_dl.core.config import load_config, save_config, set_config_path_for_tests

        blocker = tmp_path / "not-a-dir"
        blocker.write_text("x", encoding="utf-8")
        set_config_path_for_tests(blocker / "config.json")
        try:
            assert save_config({"test": "value"}) is False
            assert load_config() == {}
        finally:
            set_config_path_for_tests(None)


class TestRetryLogic:
    def test_is_network_error(self):
        from smart_dl.core.retry import is_network_error
        assert is_network_error("Connection reset by peer") is True
        assert is_network_error("timeout error") is True
        assert is_network_error("ssl certificate error") is True
        assert is_network_error("Video unavailable") is False
        assert is_network_error("ffmpeg not found") is False

    def test_diagnose_error(self):
        from smart_dl.core.retry import diagnose_error
        assert diagnose_error(Exception("ffmpeg is not installed")) != ""
        assert diagnose_error(Exception("private video")) != ""
        assert diagnose_error(Exception("age-restricted")) != ""
        assert diagnose_error(Exception("random error")) == ""

    def test_fatal_errors_list(self):
        from smart_dl.core.retry import FATAL_ERRORS
        assert len(FATAL_ERRORS) > 0
        assert "private video" in [e.lower() for e in FATAL_ERRORS]

    def test_dns_keywords(self):
        from smart_dl.core.retry import DNS_KEYWORDS
        assert len(DNS_KEYWORDS) > 0
        assert "getaddrinfo" in DNS_KEYWORDS


class TestDownloader:
    def test_smart_mode_defaults(self):
        from smart_dl.core.downloader import get_smart_mode
        prefs = get_smart_mode()
        assert isinstance(prefs, dict)
        assert "quality" in prefs
        assert "format" in prefs

    def test_build_download_opts_basic(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(fmt="bestvideo+bestaudio/best")
        assert opts["format"] == "bestvideo+bestaudio/best"
        assert opts["continuedl"] is True
        assert "retries" in opts

    def test_build_download_opts_audio(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(is_audio=True, audio_format="flac", audio_quality="320")
        assert opts["postprocessors"]
        assert opts["postprocessors"][0]["preferredcodec"] == "flac"
        assert opts["postprocessors"][0]["preferredquality"] == "320"

    def test_build_download_opts_clip(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(clip="00:01:30-00:05:00")
        assert opts["download_sections"] == {"*": "00:01:30-00:05:00"}

    def test_build_download_opts_sponsorblock(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(sponsorblock=True)
        # Must be wired through postprocessors — the sponsorblock_* params
        # are CLI-only in yt-dlp and silently ignored on the Python API.
        keys = [pp["key"] for pp in opts["postprocessors"]]
        assert "SponsorBlock" in keys
        assert "ModifyChapters" in keys

    def test_sponsorblock_before_metadata_pps(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(sponsorblock=True, embed_metadata=True, embed_thumbnail=True)
        keys = [pp["key"] for pp in opts["postprocessors"]]
        assert keys.index("ModifyChapters") < keys.index("FFmpegMetadata")
        assert keys.index("ModifyChapters") < keys.index("EmbedThumbnail")

    def test_sponsorblock_audio_skips_cut(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(sponsorblock=True, is_audio=True)
        keys = [pp["key"] for pp in opts["postprocessors"]]
        assert "ModifyChapters" not in keys
        assert "FFmpegExtractAudio" in keys

    def test_sponsorblock_pp_segments_are_sets(self):
        from smart_dl.core.downloader import sponsorblock_postprocessors
        pps = sponsorblock_postprocessors()
        mark = next(pp for pp in pps if pp["key"] == "SponsorBlock")
        cut = next(pp for pp in pps if pp["key"] == "ModifyChapters")
        assert mark["categories"] == {"all"}
        assert mark["when"] == "after_filter"
        assert cut["remove_sponsor_segments"] == {"all"}


    def test_unified_builder_host_and_outtmpl(self, tmp_path):
        """engine and downloader share one builder; host/outtmpl flow through."""
        from smart_dl.core.downloader import build_download_opts
        from smart_dl.core.engine import YTLogger

        opts = build_download_opts(
            fmt="bestvideo+bestaudio/best",
            outtmpl=str(tmp_path / "%(title)s.%(ext)s"),
            host="www.example.com",
        )
        assert opts["outtmpl"] == str(tmp_path / "%(title)s.%(ext)s")
        assert isinstance(opts["logger"], YTLogger)
        assert opts["logger"].host == "www.example.com"
        # yt-dlp always runs quiet under SmartDL's own progress UI
        assert opts["quiet"] is True and opts["no_progress"] is True
        assert opts["progress_hooks"]

    def test_quiet_mode_has_no_progress_hook(self):
        """--quiet means no UI output: no rich progress hook, quiet logger."""
        from smart_dl.core.downloader import _QuietLogger, build_download_opts

        opts = build_download_opts(fmt="best", quiet=True)
        assert opts["progress_hooks"] == []
        assert isinstance(opts["logger"], _QuietLogger)


class TestSmartModeApplication:
    """Smart Mode prefs must actually reach the download opts (was dead code)."""

    def test_quality_fills_default_only(self):
        from smart_dl.core.downloader import smart_mode_kwargs
        prefs = {"enabled": True, "quality": "720"}
        from smart_dl.utils import quality_to_format

        fmt, kw = smart_mode_kwargs(prefs, "bestvideo+bestaudio/best", {})
        assert fmt == quality_to_format("720")
        # Explicit quality wins
        fmt2, _ = smart_mode_kwargs(prefs, "bestvideo[height<=1080]+bestaudio/best", {})
        assert fmt2 == "bestvideo[height<=1080]+bestaudio/best"

    def test_disabled_prefs_untouched(self):
        from smart_dl.core.downloader import smart_mode_kwargs
        prefs = {"enabled": False, "quality": "720", "sponsorblock": True}
        fmt, kw = smart_mode_kwargs(prefs, "bestvideo+bestaudio/best", {})
        assert fmt == "bestvideo+bestaudio/best"
        assert kw == {}

    def test_flags_or_in(self):
        from smart_dl.core.downloader import smart_mode_kwargs
        prefs = {"enabled": True, "sponsorblock": True, "embed_metadata": True, "format": "mkv"}
        fmt, kw = smart_mode_kwargs(prefs, "bestvideo+bestaudio/best", {})
        assert kw["sponsorblock"] is True
        assert kw["embed_metadata"] is True
        assert kw["output_format"] == "mkv"
        # Explicit flags are not double-processed
        _, kw2 = smart_mode_kwargs(prefs, "bestvideo+bestaudio/best", {"sponsorblock": True})
        assert kw2["sponsorblock"] is True

    def test_build_download_opts_format(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(output_format="mkv")
        assert opts["merge_output_format"] == "mkv"

    def test_build_download_opts_geo_bypass_country(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(geo_bypass="US")
        assert opts["geo_bypass"] is True
        assert opts["geo_bypass_country"] == "US"

    def test_build_download_opts_geo_bypass_flag_only(self):
        from smart_dl.core.downloader import build_download_opts
        opts = build_download_opts(geo_bypass="true")
        assert opts["geo_bypass"] is True
        assert "geo_bypass_country" not in opts


class TestThemes:
    def test_themes_exist(self):
        from smart_dl.ui.themes import THEMES
        assert len(THEMES) >= 10

    def test_theme_structure(self):
        from smart_dl.ui.themes import THEMES
        for name, theme in THEMES.items():
            assert "border" in theme, f"Theme {name} missing border"
            assert "success" in theme, f"Theme {name} missing success"
            assert "error" in theme, f"Theme {name} missing error"

    def test_set_theme(self):
        from smart_dl.ui.themes import get_theme, set_theme
        set_theme("dracula")
        assert get_theme()["name"] == "Dracula"
        set_theme("default")
        assert get_theme()["name"] == "Default"


class TestI18n:
    def test_english(self):
        from smart_dl.lang import set_lang, t
        set_lang("en")
        assert t("download_complete") == "Download complete!"
        assert t("proxy_set") == "Proxy set:"

    def test_persian(self):
        from smart_dl.lang import set_lang, t
        set_lang("fa")
        assert t("download_complete") != "Download complete!"
        assert len(t("download_complete")) > 0

    def test_fallback(self):
        from smart_dl.lang import set_lang, t
        set_lang("en")
        result = t("nonexistent_key")
        assert result == "nonexistent_key"


class TestQueue:
    def test_init_db(self, tmp_path):
        from smart_dl.core import queue as queue_mod

        queue_mod.set_queue_db_path_for_tests(tmp_path / "queue.db")
        queue_mod.init_db()
        queue_mod.set_queue_db_path_for_tests(None)

    def test_add_and_get(self, tmp_path):
        from smart_dl.core import queue as queue_mod

        queue_mod.set_queue_db_path_for_tests(tmp_path / "queue.db")
        try:
            queue_mod.init_db()
            count = queue_mod.add_to_queue(
                ["https://example.com/test1", "https://example.com/test2"]
            )
            assert count == 2
            assert len(queue_mod.get_queue()) == 2
        finally:
            queue_mod.set_queue_db_path_for_tests(None)

    def test_process_queue_marks_completed(self, tmp_path):
        from smart_dl.core import queue as queue_mod

        queue_mod.set_queue_db_path_for_tests(tmp_path / "queue.db")
        try:
            queue_mod.init_db()
            queue_mod.add_to_queue(["https://example.com/a"])
            result = queue_mod.process_queue(lambda item: True)
            assert result["completed"] == 1
            assert result["failed"] == 0
            assert queue_mod.get_queue_stats()["completed"] == 1
        finally:
            queue_mod.set_queue_db_path_for_tests(None)


class TestHistory:
    def test_init_db(self, tmp_path):
        from smart_dl.core import history as history_mod

        history_mod.set_history_db_path_for_tests(tmp_path / "history.db")
        history_mod.init_db()
        history_mod.set_history_db_path_for_tests(None)

    def test_add_and_get(self, tmp_path):
        from smart_dl.core import history as history_mod

        history_mod.set_history_db_path_for_tests(tmp_path / "history.db")
        try:
            history_mod.init_db()
            hist_id = history_mod.add_to_history(
                url="https://example.com/test",
                title="Test Video",
                platform="youtube",
            )
            assert hist_id > 0
            assert len(history_mod.get_history()) >= 1
        finally:
            history_mod.set_history_db_path_for_tests(None)

    def test_stats(self, tmp_path):
        from smart_dl.core import history as history_mod

        history_mod.set_history_db_path_for_tests(tmp_path / "history.db")
        try:
            history_mod.init_db()
            stats = history_mod.get_history_stats()
            assert "total_downloads" in stats
            assert "total_size" in stats
        finally:
            history_mod.set_history_db_path_for_tests(None)
