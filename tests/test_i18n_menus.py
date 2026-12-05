"""Interactive menus render localized strings (FA/EN parity in practice)."""

from __future__ import annotations

import os
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SMARTDL_NO_DEPS"] = "1"


def _capture(capsys):
    return capsys.readouterr()


class TestSettingsMenuI18n:
    def test_settings_menu_fa_strings(self, tmp_path, monkeypatch, capsys) -> None:
        from smart_dl.core.config import set_config_path_for_tests
        from smart_dl.lang import set_lang

        set_config_path_for_tests(tmp_path / "config.json")
        monkeypatch.setattr("smart_dl.settings.DL_SETTINGS", {"max_retries": 999, "fragments": 4})
        try:
            set_lang("fa")
            # Select "0" (back) immediately — exercises the rendered table.
            with patch("rich.prompt.Prompt.ask", staticmethod(lambda *a, **k: "0")):
                from smart_dl.settings import settings_menu

                settings_menu()
            out = capsys.readouterr().out
            assert "تنظیمات دانلود" in out
            assert "رشته" in out
            assert "بازگشت" in out
        finally:
            set_lang(None)
            set_config_path_for_tests(None)


class TestSmartModeMenuI18n:
    def test_smart_mode_menu_fa_strings(self, tmp_path, monkeypatch, capsys) -> None:
        from smart_dl.core.config import set_config_path_for_tests
        from smart_dl.lang import set_lang

        set_config_path_for_tests(tmp_path / "config.json")
        try:
            set_lang("fa")
            with patch("rich.prompt.Prompt.ask", staticmethod(lambda *a, **k: "0")):
                from smart_dl.core.downloader import interactive_smart_mode

                interactive_smart_mode()
            out = capsys.readouterr().out
            assert "تنظیمات حالت هوشمند" in out
            assert "بازگشت" in out
        finally:
            set_lang(None)
            set_config_path_for_tests(None)
