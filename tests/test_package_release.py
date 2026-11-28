"""Verify the release builder detects allowlist drift and stays reproducible."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BUILDER = PROJECT_ROOT / "tools" / "package_release.py"


def load_builder():
    spec = importlib.util.spec_from_file_location("package_release", BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PackageReleaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="ai-pojia-release-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repository"
        self.module = load_builder()
        for name in self.module.FILES:
            source = PROJECT_ROOT / name
            destination = self.repo / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        self.output = self.root / "out"

    def run_builder(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.repo / "tools" / "package_release.py"),
             "--output-dir", str(self.output)],
            cwd=self.repo, capture_output=True, text=True, timeout=60, check=False,
        )

    def archive_names(self, archive: Path) -> set[str]:
        with zipfile.ZipFile(archive) as bundle:
            return {name.split("/", 1)[1] for name in bundle.namelist()}

    def test_complete_repository_builds_reproducible_archive(self) -> None:
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info = json.loads(result.stdout)
        self.assertEqual(info["files"], len(self.module.FILES))
        archive = Path(info["archive"])
        self.assertTrue(archive.is_file())
        self.assertEqual(self.archive_names(archive), set(self.module.FILES))
        checksum = Path(info["archive"]).with_suffix(".zip.sha256")
        self.assertEqual(checksum.read_text(encoding="utf-8"), f"{info['sha256']}  {archive.name}\n")
        second = self.run_builder()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(json.loads(second.stdout)["sha256"], info["sha256"])

    def test_unlisted_repository_file_fails_the_build(self) -> None:
        (self.repo / "tools" / "new_helper.py").write_text("# forgotten by the maintainer\n", encoding="utf-8")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        combined = result.stdout + result.stderr
        self.assertIn("new_helper.py", combined)
        self.assertIn("release allowlist", combined)
        self.assertFalse(self.output.exists())

    def test_nested_unlisted_repository_file_fails_the_build(self) -> None:
        nested = self.repo / "tools" / "extra" / "late.md"
        nested.parent.mkdir(parents=True)
        nested.write_text("Added later without updating FILES.\n", encoding="utf-8")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("tools/extra/late.md", result.stdout + result.stderr)

    def test_ignored_artifacts_do_not_fail_the_build(self) -> None:
        (self.repo / "dist").mkdir()
        (self.repo / "dist" / "stale.zip").write_bytes(b"previous build")
        pycache = self.repo / "tools" / "__pycache__"
        pycache.mkdir()
        (pycache / "manage_prompt.cpython-313.pyc").write_bytes(b"bytecode")
        (self.repo / ".DS_Store").write_bytes(b"finder noise")
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        info = json.loads(result.stdout)
        self.assertEqual(info["files"], len(self.module.FILES))


if __name__ == "__main__":
    unittest.main()
