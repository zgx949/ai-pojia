"""Exercise the desktop switch with disposable, deliberately isolated clients."""

import importlib.util
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from tools import manage_prompt, manage_skill
from tools.desktop_service import DesktopError, DesktopService
from tools.profiles import BASE_VERSION, compose


OTHER_VERSION = "gpt-6.2-sol-e3b17"
ORIGINAL = b'model_instructions_file = "prior.md" # keep\r\nmodel = "before"\r\n'


class DesktopServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="ai-pojia-desktop-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "测试 client"
        self.config = self.home / "config.toml"
        self.service = DesktopService(self.home)
        self.skills = self.home / "skills"
        self.skill = self.skills / manage_skill.SKILL_NAME / "SKILL.md"

    def test_directories_follow_cli_defaults_and_explicit_overrides(self):
        with patch.object(Path, "home", return_value=self.root), patch.dict(os.environ, CODEX_HOME=""):
            self.assertEqual(DesktopService().codex_dir, self.root / ".codex")
            self.assertEqual(DesktopService().skills_dir, self.root / ".agents" / "skills")
            legacy = self.root / ".codex" / "skills"
            (legacy / manage_skill.SKILL_NAME).mkdir(parents=True)
            self.assertEqual(DesktopService().skills_dir, legacy)
            os.environ["CODEX_HOME"] = str(self.home)
            self.assertEqual(DesktopService().codex_dir, self.home)
            self.assertEqual(DesktopService().skills_dir, self.skills)
            override = self.root / "custom"
            self.assertEqual(DesktopService(override).skills_dir, override / "skills")
            self.assertEqual(DesktopService(self.home, override).skills_dir, override)

    def test_empty_status_and_disable_do_not_create_directories(self):
        for status in (self.service.status(), self.service.disable()):
            self.assertEqual(status["state"], "off")
            self.assertEqual(status["version"], BASE_VERSION)
            self.assertFalse(status["update_available"])
            self.assertEqual(status["prompt"], manage_prompt.doctor(self.home))
            self.assertEqual(status["skill"], manage_skill.doctor(self.skills))
        self.assertFalse(self.home.exists())

    def test_in_process_switch_preserves_edits_and_auth(self):
        self.home.mkdir()
        self.config.write_bytes(ORIGINAL)
        auth = self.home / "auth.json"
        auth.write_bytes(b"do-not-change")
        service = DesktopService(self.home, self.root / "separate skills")
        with patch("subprocess.Popen", side_effect=AssertionError("must run in-process")):
            self.assertEqual(service.enable(BASE_VERSION)["state"], "on")
            first = manage_prompt.snapshot(self.home)
            self.assertEqual(service.enable(BASE_VERSION)["state"], "on")
            self.assertEqual(manage_prompt.snapshot(self.home), first)
            self.config.write_bytes(self.config.read_bytes().replace(b"before", b"later"))
            report = service.enable(OTHER_VERSION)
            self.assertEqual(report["state"], "on")
            self.assertEqual(report["version"], OTHER_VERSION)
            self.assertEqual((self.home / manage_prompt.PROFILE).read_bytes(), compose(OTHER_VERSION))
            self.assertFalse(self.skills.exists())
            self.assertEqual(service.disable()["state"], "off")
        self.assertEqual(self.config.read_bytes(), ORIGINAL.replace(b"before", b"later"))
        self.assertEqual(auth.read_bytes(), b"do-not-change")

    def test_partial_installations_and_available_skill_update(self):
        manage_skill.install(self.skills, dry_run=False)
        self.assertEqual(self.service.status()["state"], "partial")
        self.service.enable(BASE_VERSION)
        source = self.root / "updated"
        shutil.copytree(manage_skill.SOURCE, source)
        (source / "SKILL.md").write_bytes(b"Updated skill.\n")
        with patch.object(manage_skill, "SOURCE", source):
            self.assertTrue(self.service.status()["update_available"])
            self.assertFalse(self.service.enable(BASE_VERSION)["update_available"])
        manage_skill.uninstall(self.skills, dry_run=False)
        self.assertEqual(self.service.status()["state"], "partial")
        self.assertEqual(self.service.disable()["state"], "off")

    def test_invalid_version_and_unmanaged_skill_are_blocked_before_writes(self):
        with self.assertRaises(DesktopError):
            self.service.enable("unknown")
        self.assertFalse(self.home.exists())
        self.skill.parent.mkdir(parents=True)
        self.skill.write_bytes(b"my unrelated file")
        with self.assertRaises(DesktopError):
            self.service.enable(BASE_VERSION)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.home / manage_prompt.BACKUPS).exists())
        self.assertEqual(self.skill.read_bytes(), b"my unrelated file")

    def test_edited_managed_files_block_both_actions(self):
        self.service.enable(BASE_VERSION)
        for path in (self.skill, self.home / manage_prompt.PROFILE, self.config):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(b'model_instructions_file = "edited"\n')
                before = manage_prompt.snapshot(self.home)
                self.assertEqual(self.service.status()["state"], "conflict")
                with self.assertRaises(DesktopError):
                    self.service.enable(OTHER_VERSION)
                with self.assertRaises(DesktopError):
                    self.service.disable()
                self.assertEqual(manage_prompt.snapshot(self.home), before)
                self.assertEqual(path.read_bytes(), b'model_instructions_file = "edited"\n')
                path.write_bytes(original)

    def test_missing_managed_file_can_be_recovered_by_disabling(self):
        self.home.mkdir()
        self.config.write_bytes(ORIGINAL)
        for path in (self.home / manage_prompt.PROFILE, self.config):
            with self.subTest(path=path):
                self.service.enable(BASE_VERSION)
                path.unlink()
                self.assertEqual(self.service.status()["state"], "conflict")
                self.assertEqual(self.service.disable()["state"], "off")
                if path == self.config:
                    self.assertFalse(self.config.exists())
                else:
                    self.assertEqual(self.config.read_bytes(), ORIGINAL)

    def test_invalid_config_does_not_leak_values_or_hide_skill_status(self):
        self.home.mkdir()
        self.config.write_bytes(b'model_instructions_file = "PRIVATE')
        report = self.service.status()
        self.assertEqual(report["state"], "conflict")
        self.assertEqual(report["prompt"]["status"], "error")
        self.assertEqual(report["skill"]["status"], "missing")
        with self.assertRaises(DesktopError) as failure:
            self.service.enable(BASE_VERSION)
        self.assertNotIn("PRIVATE", str(failure.exception) + str(report))

    def fail_skill_write(self, operation, *, edit=False):
        original = getattr(manage_skill, operation)

        def fail(target, dry_run):
            if dry_run:
                return original(target, dry_run=True)
            if edit:
                self.config.write_bytes(b'model = "concurrent"\n')
            raise PermissionError("PRIVATE")

        return patch.object(manage_skill, operation, side_effect=fail)

    def test_failed_skill_write_rolls_back_install_upgrade_and_disable(self):
        self.home.mkdir()
        self.config.write_bytes(ORIGINAL)
        for operation, initial in (("install", "off"), ("install", "on"), ("uninstall", "on")):
            with self.subTest(operation=operation, initial=initial):
                if initial == "on":
                    self.service.enable(BASE_VERSION)
                before = manage_prompt.snapshot(self.home)
                with self.fail_skill_write(operation), self.assertRaises(DesktopError) as failure:
                    if operation == "install":
                        self.service.enable(OTHER_VERSION)
                    else:
                        self.service.disable()
                self.assertNotIn("PRIVATE", str(failure.exception))
                self.assertEqual(manage_prompt.snapshot(self.home), before)
                self.assertEqual(self.service.status()["state"], initial)
                self.assertFalse((self.home / manage_prompt.LOCK).exists())

    def test_failed_skill_write_never_rolls_back_a_concurrent_edit(self):
        with self.fail_skill_write("install", edit=True), self.assertRaises(DesktopError):
            self.service.enable(BASE_VERSION)
        self.assertEqual(self.config.read_bytes(), b'model = "concurrent"\n')
        self.assertEqual(self.service.status()["state"], "conflict")

    def test_prompt_lock_covers_each_skill_write_after_a_prompt_change(self):
        install = manage_skill.install
        observations = []

        def observe(target, dry_run):
            if not dry_run:
                observations.append((self.home / manage_prompt.LOCK).is_file())
            return install(target, dry_run)

        with patch.object(manage_skill, "install", side_effect=observe):
            self.service.enable(BASE_VERSION)
            self.service.enable(OTHER_VERSION)
        self.assertEqual(observations, [True, True])
        self.assertFalse((self.home / manage_prompt.LOCK).exists())

    def test_edit_between_managers_is_never_mistaken_for_installer_output(self):
        apply = manage_prompt.apply_transaction

        def edit_after_prompt_write(root, before, after):
            apply(root, before, after)
            if after[manage_prompt.STATE] is not None:
                self.config.write_bytes(self.config.read_bytes() + b'model = "concurrent"\n')

        with patch.object(manage_prompt, "apply_transaction", side_effect=edit_after_prompt_write):
            with self.fail_skill_write("install"), self.assertRaises(DesktopError):
                self.service.enable(BASE_VERSION)
        self.assertIn(b'model = "concurrent"', self.config.read_bytes())


    def test_blank_or_relative_directory_settings_never_target_cwd(self):
        with patch.object(Path, "home", return_value=self.root):
            for blank in ("   ", "\t"):
                with self.subTest(blank=blank), patch.dict(os.environ, CODEX_HOME=blank):
                    service = DesktopService()
                    self.assertEqual(service.codex_dir, self.root / ".codex")
                    self.assertEqual(service.skills_dir, self.root / ".agents" / "skills")
                    self.assertEqual(service.status()["state"], "off")
            for bad in ("relative/dir", "~nonexistent-user/codex"):
                with self.subTest(env=bad), patch.dict(os.environ, CODEX_HOME=bad):
                    with self.assertRaises(DesktopError):
                        DesktopService()
            for bad in ("", "   ", "relative/dir", "~nonexistent-user/codex"):
                with self.subTest(explicit=bad):
                    with self.assertRaises(DesktopError):
                        DesktopService(Path(bad))
                    with self.assertRaises(DesktopError):
                        DesktopService(self.home, Path(bad))
        self.assertNotIn("   ", [path.name for path in self.root.iterdir()])
        self.assertFalse((self.root / "relative").exists())


class BuildDesktopTargetTest(unittest.TestCase):
    @staticmethod
    def load_build_desktop():
        """Import build_desktop without requiring the optional desktop dependencies."""
        root = Path(__file__).resolve().parents[1]
        art = types.ModuleType("desktop_art")
        art.app_icon = lambda size: None
        release = types.ModuleType("package_release")
        release.FILES = ()
        profiles = types.ModuleType("profiles")
        profiles.ROOT = root
        profiles.is_link = lambda path: False
        profiles.load_profiles = lambda: ({}, {})
        stubs = {"desktop_art": art, "package_release": release, "profiles": profiles}
        with patch.dict(sys.modules, stubs):
            spec = importlib.util.spec_from_file_location(
                "build_desktop_under_test", root / "tools" / "build_desktop.py"
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

    def test_target_maps_supported_platforms_and_architectures(self):
        module = self.load_build_desktop()
        cases = (
            ("win32", "AMD64", "windows-x64"),
            ("linux", "x86_64", "linux-x64"),
            ("linux", "aarch64", "linux-arm64"),
            ("darwin", "arm64", "macos-arm64"),
        )
        for system, machine, expected in cases:
            with self.subTest(system=system, machine=machine), \
                 patch.object(sys, "platform", system), \
                 patch.object(platform, "machine", return_value=machine):
                self.assertEqual(module.target(), expected)

    def test_target_rejects_unsupported_platform_or_architecture(self):
        module = self.load_build_desktop()
        cases = (("linux", "riscv64"), ("freebsd", "x86_64"), ("win32", "i386"))
        for system, machine in cases:
            with self.subTest(system=system, machine=machine), \
                 patch.object(sys, "platform", system), \
                 patch.object(platform, "machine", return_value=machine):
                with self.assertRaises(ValueError) as failure:
                    module.target()
                self.assertIn(machine, str(failure.exception))


if __name__ == "__main__":
    unittest.main()
