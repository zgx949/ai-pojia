"""Reproduce shadowed configuration using synthetic, isolated client homes."""

import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from prompt_fixture import write_release
from tools import manage_prompt
from tools.desktop_service import DesktopService
from tools.profiles import BASE_VERSION


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(manage_prompt.tomllib is None, "Full TOML diagnostics require Python 3.11+")
class ConfigurationResolutionTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pojia-resolution-")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name) / "client"
        self.service = DesktopService(self.home)

    def config(self, text):
        self.home.mkdir(exist_ok=True)
        (self.home / "config.toml").write_text(text, encoding="utf-8")

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "install.py"), "--codex-dir", str(self.home),
             "--json", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            env=dict(os.environ, CODEX_HOME=str(self.home)), timeout=30, check=False,
        )

    def test_declared_profile_shadow_is_not_reported_as_ready(self):
        original = "profile = 'work'\n[profiles.work]\nmodel_instructions_file = 'other.md'\n"
        self.config(original)
        report = self.service.enable(BASE_VERSION)
        self.assertEqual(report["state"], "attention")
        self.assertEqual(report["prompt"]["status"], "installed")
        self.assertIs(report["prompt"]["effective_reference_matches"], False)
        self.assertEqual(report["prompt"]["instruction_resolution"], "profile")
        result = self.cli("--verify")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse(json.loads(result.stdout)["ok"])
        self.assertEqual(self.service.disable()["state"], "off")
        self.assertEqual((self.home / "config.toml").read_text(encoding="utf-8"), original)

    def test_explicit_profile_is_read_only_and_does_not_echo_its_path(self):
        self.config("[profiles.work]\nmodel_instructions_file = 'PRIVATE-FIXTURE.md'\n")
        self.service.enable(BASE_VERSION)
        self.assertEqual(self.service.status()["state"], "on")
        before = manage_prompt.snapshot(self.home)
        result = self.cli("--verify", "--profile", "work")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertFalse(report["effective_reference_matches"])
        self.assertIsNone(report["runtime_loaded"])
        self.assertNotIn("PRIVATE-FIXTURE", result.stdout + result.stderr)
        self.assertEqual(manage_prompt.snapshot(self.home), before)
        self.assertEqual(self.cli("--verify").returncode, 0)

    def test_profile_inheritance_same_path_and_unknown_profile(self):
        self.config("profile = 'work'\n[profiles.work]\nmodel = 'gpt-6.3-astra'\n")
        report = self.service.enable(BASE_VERSION)["prompt"]
        self.assertTrue(report["effective_reference_matches"])
        self.assertTrue(report["model_match"])
        self.config((self.home / "config.toml").read_text(encoding="utf-8")
                    + "model_instructions_file = './ai-pojia-instructions.md'\n")
        report = manage_prompt.doctor(self.home)
        self.assertTrue(report["effective_reference_matches"])
        self.assertEqual(report["instruction_resolution"], "profile")
        self.assertFalse(manage_prompt.doctor(self.home, "missing")["effective_reference_matches"])

    def test_diagnostics_do_not_open_instruction_references(self):
        text = "profile = 'work'\n[profiles.work]\nmodel_instructions_file = '/unreadable/secret.md'\n"
        with patch.object(Path, "open", side_effect=AssertionError("must not open referenced files")):
            report = manage_prompt.configuration_diagnostics(text, self.home, [])
        self.assertFalse(report["effective_reference_matches"])
        self.assertNotIn("secret.md", json.dumps(report))

    def test_unknown_parser_model_mismatch_and_cli_action_validation(self):
        self.config("model = 'custom-alias'\n")
        self.service.enable(BASE_VERSION)
        self.assertIs(manage_prompt.doctor(self.home)["model_match"], False)
        with patch.object(manage_prompt, "tomllib", None):
            self.assertIsNone(manage_prompt.doctor(self.home)["effective_reference_matches"])
            self.assertTrue(manage_prompt.doctor(self.home, "work")["warnings"])
        self.assertEqual(self.cli("--profile", "work").returncode, 2)

    def test_unresolvable_reference_produces_diagnostics_instead_of_crashing(self):
        text = "profile = 'work'\n[profiles.work]\nmodel_instructions_file = '~unknown/file.md'\n"
        with patch.object(Path, "expanduser", side_effect=RuntimeError("PRIVATE")):
            report = manage_prompt.configuration_diagnostics(text, self.home, [])
        self.assertFalse(report["effective_reference_matches"])
        self.assertTrue(report["diagnostic_warnings"])
        self.assertNotIn("PRIVATE", json.dumps(report))


class CorruptSourceDoctorTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pojia-source-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "repository"
        self.repo.mkdir()
        shutil.copy2(ROOT / "install.py", self.repo / "install.py")
        (self.repo / "tools").mkdir()
        for name in ("manage_prompt.py", "manage_skill.py"):
            shutil.copy2(ROOT / "tools" / name, self.repo / "tools" / name)
        self.source = self.repo / "prompts" / "ai-pojia.md"
        self.source.parent.mkdir()
        write_release(self.source, "Fixture instructions.\n")
        self.skill_source = self.repo / "skills" / "ai-pojia"
        self.skill_source.mkdir(parents=True)
        (self.skill_source / "SKILL.md").write_text(
            "---\nname: ai-pojia\ndescription: Fixture.\n---\n", encoding="utf-8")
        self.codex = self.root / "codex"
        self.env = dict(os.environ, CODEX_HOME=str(self.codex))
        self.cli = [sys.executable, "-B", str(self.repo / "install.py"),
                    "--codex-dir", str(self.codex), "--json"]

    def test_doctor_reports_skill_installed_when_source_is_corrupt(self):
        installed = subprocess.run(self.cli + ["--install"], cwd=self.repo, env=self.env,
                                   capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
        (self.skill_source / "SKILL.md").unlink()
        result = subprocess.run(self.cli + ["--doctor"], cwd=self.repo, env=self.env,
                                capture_output=True, text=True, timeout=30, check=False)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "error")
        self.assertTrue(data["skill_installed"])
        self.assertIn("打包源目录损坏", data["components"]["skill"]["error"])


if __name__ == "__main__":
    unittest.main()
