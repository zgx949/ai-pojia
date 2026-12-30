"""Desktop preferences must stay isolated from the managed files."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import desktop_settings
from tools.desktop_settings import Preferences


class PreferencesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "settings" / "desktop.json"

    def test_first_read_is_read_only(self):
        self.assertIn(Preferences.load(self.path).language, ("zh", "en"))
        self.assertFalse(self.path.parent.exists())

    def test_custom_directories_round_trip_without_a_cached_switch(self):
        prefs = Preferences("zh", "gpt-5.6-v45", str(self.root / "配置"), str(self.root / "my skills"))
        prefs.save(self.path)
        self.assertEqual(Preferences.load(self.path), prefs)
        self.assertNotIn("enabled", json.loads(self.path.read_bytes()))

    def test_damaged_settings_do_not_silently_redirect_an_operation(self):
        self.path.parent.mkdir()
        for bad in ([], {"language": "en", "codex": "../other"}, {"language": "zh", "version": 3}):
            self.path.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ValueError):
                Preferences.load(self.path)

    def test_settings_file_ignores_blank_or_relative_config_env(self):
        with patch.object(Path, "home", return_value=self.root):
            for platform, env_name, default in (
                ("linux", "XDG_CONFIG_HOME", self.root / ".config"),
                ("win32", "LOCALAPPDATA", self.root / "AppData/Local"),
            ):
                with self.subTest(platform=platform), patch.object(desktop_settings.sys, "platform", platform):
                    for bad in ("", "   ", "relative/config", "~unknown-user/config"):
                        with self.subTest(env=bad), patch.dict(os.environ, {env_name: bad}):
                            self.assertEqual(desktop_settings.settings_file(),
                                             default / "ai-pojia" / "desktop.json")
                    custom = self.root / "custom config"
                    with patch.dict(os.environ, {env_name: str(custom)}):
                        self.assertEqual(desktop_settings.settings_file(),
                                         custom / "ai-pojia" / "desktop.json")
