"""Check the source ZIP and run the shipped installer outside the checkout."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import check_project, package_release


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


class ProjectCheckTest(unittest.TestCase):
    def test_local_links_ignore_titles_and_angle_brackets(self):
        text = (
            "[指南](docs/validation.md \"本地指南\")\n"
            "[图](<docs/images/hero-dark.svg>)\n"
            '<img src="docs/images/hero-light.svg" alt="light">\n'
            "[外部](https://example.org/a.md \"title\")\n"
            "[锚点](#section)\n"
        )
        self.assertEqual(check_project.local_links(text), [
            "docs/validation.md", "docs/images/hero-dark.svg",
            "https://example.org/a.md", "#section", "docs/images/hero-light.svg",
        ])

    def test_workflow_uses_reads_only_parsed_jobs_and_steps(self):
        workflow = {
            "on": "push",
            "jobs": {
                "build": {
                    "uses": "./.github/workflows/reusable.yml",
                    "steps": [
                        {"uses": "actions/checkout@" + "a" * 40},
                        {"run": "# uses: actions/checkout@v4\necho 'uses: unpinned@v1'"},
                        {"name": "comment", "run": "true"},
                    ],
                },
                "other": {"steps": [{"uses": "actions/setup-python@" + "b" * 40}]},
            },
        }
        self.assertEqual(check_project.workflow_uses(workflow), [
            "./.github/workflows/reusable.yml",
            "actions/checkout@" + "a" * 40,
            "actions/setup-python@" + "b" * 40,
        ])
        self.assertEqual(check_project.workflow_uses({"on": "push", "jobs": None}), [])

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "PyYAML is an optional dev dependency")
    def test_check_project_accepts_workflow_comments_and_titled_links(self):
        base = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as td:
            repo = Path(td) / "repo"
            shutil.copytree(base, repo, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
            workflow = repo / ".github/workflows/ci.yml"
            workflow.write_text(workflow.read_text(encoding="utf-8")
                                + "\n# Pin actions, e.g. # uses: actions/checkout@v4\n", encoding="utf-8")
            doc = repo / "docs/interfaces.md"
            doc.write_text(doc.read_text(encoding="utf-8")
                           + '\n[指南](validation.md "本地指南") 与 [图](<images/hero-dark.svg>)。\n',
                           encoding="utf-8")
            with patch.object(check_project, "ROOT", repo):
                check_project.main()
            # A genuinely unpinned step must still be rejected.
            workflow.write_text(workflow.read_text(encoding="utf-8")
                                + "  extra:\n    runs-on: ubuntu-latest\n"
                                + "    steps:\n      - uses: actions/checkout@v4\n", encoding="utf-8")
            with patch.object(check_project, "ROOT", repo), self.assertRaises(ValueError):
                check_project.main()


if __name__ == "__main__":
    unittest.main()
