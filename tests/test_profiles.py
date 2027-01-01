"""End-to-end profile selection and offline integrity checks."""

from __future__ import annotations

import hashlib
from io import BytesIO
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

from tools import profiles, sync_upstream


ROOT = Path(__file__).resolve().parents[1]
BASE = "gpt-6.3-astra-e9b8"
SOL = "gpt-6.2-sol-e3b17"


class ProfilesTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / "用户 data"
        self.config = self.home / "config.toml"
        self.profile = self.home / "ai-pojia-instructions.md"
        self.state = self.home / ".ai-pojia-prompt-state.json"

    def cli(self, *args: str, code: int = 0, repo: Path = ROOT, custom_home: bool = True) -> dict:
        env = dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root), PYTHONIOENCODING="cp1252")
        env.pop("CODEX_HOME", None)
        target = ["--codex-dir", str(self.home)] if custom_home else []
        result = subprocess.run(
            [sys.executable, str(repo / "install.py"), "--json", *target, *args],
            cwd=self.root, env=env, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertFalse(result.stderr, result.stderr)
        return json.loads(result.stdout)

    def test_all_versions_switch_verify_and_restore_exact_config(self) -> None:
        catalog = self.cli("--list-versions")
        self.assertFalse(self.home.exists())
        self.assertEqual(catalog["default_version"], BASE)
        self.assertEqual(len(catalog["releases"]), 7)
        self.home.mkdir()
        original = b"model_instructions_file = 'prior.md' # keep\r\nmodel = 'local'"
        self.config.write_bytes(original)
        hashes = set()
        for release in catalog["releases"]:
            version = release["id"]
            with self.subTest(version=version):
                data = self.cli("--apply", "--version", version)
                self.assertEqual(data["components"]["prompt"]["version"], version)
                digest = hashlib.sha256(self.profile.read_bytes()).hexdigest()
                self.assertEqual(digest, release["deployed_sha256"])
                self.assertNotIn(digest, hashes)
                hashes.add(digest)
                report = self.cli("--verify")
                self.assertTrue(report["ok"])
                self.assertEqual(report["components"]["prompt"]["version"], version)
                self.assertFalse(report["model_tested"])
        self.assertEqual(self.cli()["status"], "unchanged")
        self.assertEqual(self.cli("--status")["components"]["prompt"]["version"], version)
        self.cli("--reset")
        self.assertEqual(self.config.read_bytes(), original)
        self.assertFalse(self.profile.exists())

    def test_list_versions_includes_uploaded_templates_and_installs_them(self) -> None:
        catalog = self.cli("--list-versions")
        uploaded = {item["id"]: item for item in catalog["user_templates"]}
        self.assertEqual(set(uploaded), {"gpt-user-seagull-reverse", "gpt-user-seagull-game-hack",
                                         "gpt-user-seagull-exploit", "gpt-user-personality-pojia"})
        self.assertEqual(uploaded["gpt-user-personality-pojia"]["title"], "人格婆家")
        self.assertTrue(all(item["content_kind"] == "user-upload" and item["target_models"] == []
                            for item in uploaded.values()))
        self.assertEqual(len(catalog["releases"]), 7)
        human = subprocess.run(
            [sys.executable, str(ROOT / "install.py"), "--codex-dir", str(self.home), "--list-versions"],
            capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
        )
        self.assertEqual(human.returncode, 0, human.stdout + human.stderr)
        self.assertIn("gpt-user-personality-pojia", human.stdout)
        self.assertFalse(self.home.exists())
        applied = self.cli("--apply", "--version", "gpt-user-personality-pojia")
        self.assertEqual(applied["components"]["prompt"]["version"], "gpt-user-personality-pojia")
        self.assertEqual(applied["components"]["prompt"]["content_kind"], "user-upload")
        self.assertTrue(self.cli("--verify")["ok"])
        self.cli("--uninstall")
        self.assertFalse(self.profile.exists())

    def test_version_one_state_updates_in_place_and_keeps_baseline(self) -> None:
        self.home.mkdir()
        original = b"model_instructions_file = 'legacy.md'\nmodel = 'custom'\n"
        self.config.write_bytes(original)
        self.cli()
        legacy = json.loads(self.state.read_bytes())
        legacy.pop("prompt_version")
        legacy["schema_version"] = 1
        self.profile.write_bytes(b"fixture from version 0.2\n")
        legacy["prompt_sha256"] = hashlib.sha256(self.profile.read_bytes()).hexdigest()
        self.state.write_text(json.dumps(legacy), encoding="utf-8")
        self.assertTrue(self.cli("--status")["components"]["prompt"]["update_available"])
        self.assertFalse(self.cli("--verify", code=1)["ok"])
        self.assertEqual(self.cli()["status"], "updated")
        current = json.loads(self.state.read_bytes())
        self.assertEqual(current["baseline_backup"], legacy["baseline_backup"])
        self.assertEqual(current["prompt_version"], BASE)
        self.cli("--reset")
        self.assertEqual(self.config.read_bytes(), original)

    def test_removed_profile_can_upgrade_explicitly_and_restore_original(self):
        self.home.mkdir()
        original = b"model_instructions_file = 'personal.md'\nmodel = 'gpt-6.3-astra'\n"
        self.config.write_bytes(original)
        self.cli()
        old = json.loads(self.state.read_bytes())
        old["prompt_version"] = "gpt-0-removed"
        self.state.write_text(json.dumps(old), encoding="utf-8")
        self.cli("--doctor", code=1)
        self.cli("--version", BASE)
        self.assertTrue(self.cli("--verify")["ok"])
        self.cli("--uninstall")
        self.assertEqual(self.config.read_bytes(), original)

    def test_preview_invalid_selection_and_strict_check_do_not_create_directories(self) -> None:
        self.assertEqual(self.cli("--apply", "--version", SOL, "--dry-run")["status"], "dry_run")
        self.assertFalse(self.cli("--verify", code=1)["ok"])
        self.assertEqual(self.cli("--status")["status"], "checked")
        self.assertEqual(self.cli("--version", "../escape", code=1)["completed_components"], [])
        self.assertFalse(self.home.exists())

    def test_new_user_uses_agents_and_legacy_install_stays_in_place(self) -> None:
        modern = self.root / ".agents/skills/ai-pojia"
        legacy = self.root / ".codex/skills/ai-pojia"
        self.cli(custom_home=False)
        self.assertTrue((modern / "SKILL.md").is_file())
        legacy.parent.mkdir()
        modern.rename(legacy)
        self.assertEqual(self.cli(custom_home=False)["status"], "unchanged")
        self.assertFalse(modern.exists())
        self.cli("--uninstall", custom_home=False)
        self.assertFalse(legacy.exists())

    def test_explicit_skill_location_and_changed_skill_fail_verification(self) -> None:
        parent = self.root / "local skills"
        options = ("--skills-dir", str(parent))
        self.cli(*options)
        self.assertTrue(self.cli("--verify", *options)["ok"])
        self.assertFalse((self.home / "skills").exists())
        skill = parent / "ai-pojia/SKILL.md"
        skill.write_bytes(b"My changes")
        self.assertFalse(self.cli("--verify", *options, code=1)["ok"])
        self.assertEqual(skill.read_bytes(), b"My changes")

    def test_same_directory_via_alias_can_update_and_restore(self) -> None:
        self.cli()
        (self.home / "sub").mkdir()
        alias = self.home / "sub" / ".."
        self.cli("--version", SOL, "--codex-dir", str(alias))
        self.cli("--verify")
        self.cli("--reset", "--codex-dir", str(alias))
        self.assertFalse(self.profile.exists())

    def test_tampered_unused_profile_blocks_deployment_but_not_uninstall(self) -> None:
        repo = self.root / "repository"
        for folder in ("tools", "skills", "prompts"):
            shutil.copytree(ROOT / folder, repo / folder, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(ROOT / "install.py", repo / "install.py")
        self.cli(repo=repo)
        original = self.profile.read_bytes()
        (repo / "prompts" / "upstream" / f"{SOL}.md").write_bytes(b"modified")
        self.cli("--list-versions", code=1, repo=repo)
        self.cli("--verify", code=1, repo=repo)
        self.assertEqual(self.cli(code=1, repo=repo)["completed_components"], [])
        self.assertEqual(self.profile.read_bytes(), original)
        self.cli("--reset", repo=repo)
        self.assertFalse(self.profile.exists())

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib is in Python 3.11+")
    def test_toml_syntax_errors_and_shadowing_diagnostics_are_private(self) -> None:
        self.home.mkdir()
        self.config.write_bytes(b"model = invalid-secret-token\n")
        error = self.cli("--dry-run", code=1)
        self.assertNotIn("invalid-secret-token", json.dumps(error))
        self.assertFalse(self.profile.exists())
        self.config.write_bytes(b"[profiles.fixture]\nmodel_instructions_file = 'secret-path'\n")
        data = self.cli("--dry-run")
        self.assertTrue(data["components"]["prompt"]["warnings"])
        self.assertNotIn("secret-path", json.dumps(data))

    def test_invalid_sync_never_replaces_a_valid_file(self) -> None:
        output = self.root / "manifest.json"
        output.write_bytes(b"previous")
        source = json.loads(profiles.MANIFEST.read_bytes())
        source["releases"][0]["target_models"] = []
        with patch.object(sync_upstream, "MANIFEST", output), self.assertRaises(ValueError):
            sync_upstream.write_manifest(source)
        self.assertEqual(output.read_bytes(), b"previous")

    def test_duplicate_id_and_path_traversal_rejected(self) -> None:
        manifest = json.loads(profiles.MANIFEST.read_bytes())
        manifest["releases"].append(manifest["releases"][0])
        with self.assertRaises(ValueError):
            profiles.validate_manifest(manifest)
        with self.assertRaises(ValueError):
            profiles.compose("gpt-6/../../fixture")

    def test_archive_requires_matching_zip_member_size_and_hash(self) -> None:
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("member.md", b"sample")
        data = buffer.getvalue()
        release = dict(zip_path="fixture.zip", archive_member_name="member.md",
                       zip_sha256=hashlib.sha256(data).hexdigest(), md_bytes=6,
                       md_sha256=hashlib.sha256(b"sample").hexdigest())
        sync_upstream.check_archive(release, data)
        for key, value in (("zip_sha256", "0" * 64), ("md_sha256", "0" * 64),
                           ("md_bytes", 7), ("archive_member_name", "other.md")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                sync_upstream.check_archive({**release, key: value}, data)


if __name__ == "__main__":
    unittest.main()
