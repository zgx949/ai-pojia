"""Check the source ZIP and run the shipped installer outside the checkout."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import package_release


class ReleaseTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="ai-pojia-release-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_reproducible_zip_and_published_checksum(self) -> None:
        first = package_release.build(self.root / "first")
        second = package_release.build(self.root / "second")
        archive = Path(first["archive"])
        self.assertEqual(archive.read_bytes(), Path(second["archive"]).read_bytes())
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.assertEqual(first["sha256"], digest)
        self.assertEqual(
            archive.with_suffix(".zip.sha256").read_text(encoding="utf-8"),
            f"{digest}  {archive.name}\n",
        )
        with zipfile.ZipFile(archive) as bundle:
            self.assertIsNone(bundle.testzip())
            names = bundle.namelist()
            self.assertEqual(names, sorted(f"ai-pojia/{name}" for name in package_release.FILES))
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(first["files"], len(names))
            metadata = json.loads(bundle.read("ai-pojia/plugin.json"))
            self.assertEqual(archive.name, f"ai-pojia-v{metadata['version']}.zip")
            for name in names:
                self.assertNotIn("\\", name)
                self.assertFalse(set(name.split("/")) & {"", ".", "..", ".git", ".env", "auth.json", "config.toml"})

    def test_allowlist_excludes_unrelated_files_and_requires_every_entry(self) -> None:
        public = self.root / "README.md"
        public.write_bytes(b"Hello")
        (self.root / "auth.json").write_bytes(b"fixture")
        with patch.object(package_release, "FILES", ("README.md",)):
            self.assertEqual(package_release.release_files(self.root), [public])
            public.unlink()
            with self.assertRaises(ValueError):
                package_release.release_files(self.root)

    def test_build_desktop_publish_refuses_symlinked_outputs(self) -> None:
        import importlib.util
        import types
        root = Path(__file__).resolve().parents[1]
        art = types.ModuleType("desktop_art")
        art.app_icon = lambda size: None
        release = types.ModuleType("package_release")
        release.FILES = ()
        profiles = types.ModuleType("profiles")
        profiles.ROOT = root
        profiles.is_link = lambda path: path.is_symlink()
        profiles.load_profiles = lambda: ({}, {})
        stubs = {"desktop_art": art, "package_release": release, "profiles": profiles}
        with patch.dict(sys.modules, stubs):
            spec = importlib.util.spec_from_file_location(
                "build_desktop_publish_test", root / "tools" / "build_desktop.py"
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            artifact = self.root / "ai-pojia-v0.0.0-linux-x64.tar.gz"
            artifact.write_bytes(b"artifact bytes")
            output = self.root / "dist"
            output.mkdir()
            published = module.publish(artifact, output)
            self.assertEqual(published.read_bytes(), b"artifact bytes")
            self.assertTrue((output / (artifact.name + ".sha256")).is_file())
            external = self.root / "external.txt"
            external.write_bytes(b"untouched")
            for name in (artifact.name, artifact.name + ".sha256"):
                target = output / name
                try:
                    if target.exists():
                        target.unlink()
                    target.symlink_to(external)
                except (OSError, NotImplementedError) as error:
                    self.skipTest(f"Symlinks unavailable: {error}")
                with self.subTest(name=name), self.assertRaises(ValueError):
                    module.publish(artifact, output)
                self.assertEqual(external.read_bytes(), b"untouched")
                target.unlink()
            linked_output = self.root / "linked-dist"
            try:
                linked_output.symlink_to(output, target_is_directory=True)
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"Symlinks unavailable: {error}")
            with self.assertRaises(ValueError):
                module.publish(artifact, linked_output)
            self.assertEqual(external.read_bytes(), b"untouched")

    def test_allowlist_rejects_symlinked_parent(self) -> None:
        external = self.root / "elsewhere"
        external.mkdir()
        (external / "README.md").write_bytes(b"private")
        try:
            (self.root / "docs").symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        with patch.object(package_release, "FILES", ("docs/README.md",)):
            with self.assertRaises(ValueError):
                package_release.release_files(self.root)

    def test_extracted_installer_preserves_user_settings(self) -> None:
        archive = package_release.build(self.root / "dist")
        with zipfile.ZipFile(archive["archive"]) as bundle:
            bundle.extractall(self.root)
        script = self.root / "ai-pojia" / "install.py"
        home = self.root / "客户端 profile"
        home.mkdir()
        config = home / "config.toml"
        original = (
            b'model_instructions_file = "personal.md" # keep\r\n'
            b'model = "fixture"\r\n[model_providers.local]\r\nname = "Before"\r\n'
        )
        config.write_bytes(original)
        auth = home / "auth.json"
        auth.write_bytes(b'{"fixture":true}')

        def run_installer(*args: str) -> dict:
            result = subprocess.run(
                [sys.executable, str(script), "--codex-dir", str(home), "--json", *args],
                cwd=self.root,
                env=dict(os.environ, CODEX_HOME=str(home), PYTHONPATH="", PYTHONUTF8="1"),
                capture_output=True, encoding="utf-8", timeout=30, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return json.loads(result.stdout)

        self.assertEqual(run_installer()["status"], "installed")
        doctor = run_installer("--doctor")
        self.assertTrue(doctor["prompt_enabled"])
        self.assertTrue(doctor["skill_installed"])
        self.assertFalse(doctor["model_tested"])
        config.write_bytes(config.read_bytes().replace(b"Before", b"After"))
        self.assertEqual(run_installer("--uninstall")["status"], "removed")
        self.assertEqual(config.read_bytes(), original.replace(b"Before", b"After"))
        self.assertEqual(auth.read_bytes(), b'{"fixture":true}')
        self.assertFalse((home / "ai-pojia-instructions.md").exists())
        self.assertFalse((home / "skills" / "ai-pojia").exists())


if __name__ == "__main__":
    unittest.main()
