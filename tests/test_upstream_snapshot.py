"""Check source fidelity and transactional maintenance using synthetic payloads."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import profiles, sync_upstream


class UpstreamSnapshotTest(unittest.TestCase):
    def test_every_snapshot_matches_deployment_and_declared_provenance(self):
        manifest, payloads = profiles.load_profiles()
        self.assertEqual(manifest["schema_version"], 2)
        counts = {"upstream": 0, "reviewed-upstream": 0}
        for release in manifest["releases"]:
            counts[release["content_kind"]] += 1
            self.assertEqual(payloads[release["id"]], profiles.compose(release["id"]))
            if release["content_kind"] == "upstream":
                self.assertEqual(release["deployed_sha256"], release["md_sha256"])
        self.assertEqual(counts, {"upstream": 5, "reviewed-upstream": 2})

    def test_verbatim_review_preserves_original_newlines(self):
        source = b"# Fixture\r\n\r\nKeep the original bytes.\r\n"
        self.assertEqual(sync_upstream.review_payload("gpt-5.6-v45", source), (source, []))
        with self.assertRaises(ValueError):
            sync_upstream.review_payload("gpt-99-new", source)

    def test_review_boundary_changes_require_new_review(self):
        for version in ("gpt-6.2-astra-cyber-v1", "gpt-6.3-astra-e9b8"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                sync_upstream.review_payload(version, b"Changed upstream boundary\n")

    def test_failed_manifest_validation_restores_previous_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            manifest = base / "manifest.json"
            manifest.write_bytes(b"previous manifest")
            directory = base / "upstream"
            directory.mkdir()
            existing = directory / "gpt-5.6-v45.md"
            existing.write_bytes(b"previous text")
            payloads = {"gpt-5.6-v45": b"new text", "gpt-6-v2-rc1": b"new version"}
            with patch.object(sync_upstream, "MANIFEST", manifest), \
                    patch.object(sync_upstream, "write_manifest", side_effect=ValueError("fixture")):
                with self.assertRaises(ValueError):
                    sync_upstream.write_snapshot({}, payloads)
            self.assertEqual(manifest.read_bytes(), b"previous manifest")
            self.assertEqual(existing.read_bytes(), b"previous text")
            self.assertFalse((directory / "gpt-6-v2-rc1.md").exists())

    def test_sync_catalog_cli_reports_controlled_failure(self):
        script = Path(__file__).resolve().parents[1] / "tools" / "sync_catalog.py"
        with tempfile.TemporaryDirectory() as folder:
            missing = str(Path(folder) / "missing-checkout")
            result = subprocess.run(
                [sys.executable, "-B", str(script), "--gpt-instruct", missing,
                 "--libertas", missing, "--jailbreaks", missing],
                capture_output=True, text=True, timeout=30, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("Catalog sync failed", result.stderr)

    def test_provenance_cannot_claim_changed_bytes_are_verbatim(self):
        manifest = json.loads(profiles.MANIFEST.read_bytes())
        release = next(r for r in manifest["releases"] if r["content_kind"] == "reviewed-upstream")
        release.update(content_kind="upstream", review_omissions=[])
        with self.assertRaises(ValueError):
            profiles.validate_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
