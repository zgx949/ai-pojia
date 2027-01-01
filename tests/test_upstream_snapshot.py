"""Check source fidelity and transactional maintenance using synthetic payloads."""

from pathlib import Path
import json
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

    def test_provenance_cannot_claim_changed_bytes_are_verbatim(self):
        manifest = json.loads(profiles.MANIFEST.read_bytes())
        release = next(r for r in manifest["releases"] if r["content_kind"] == "reviewed-upstream")
        release.update(content_kind="upstream", review_omissions=[])
        with self.assertRaises(ValueError):
            profiles.validate_manifest(manifest)

    def test_sync_catalog_write_refuses_symlinked_targets(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import sys
        from tools import sync_catalog
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as folder:
            root = Path(folder)
            prompts = root / "prompts"
            prompts.mkdir()
            external = root / "external.json"
            external.write_bytes(b"original")
            (prompts / "catalog.json").symlink_to(external)
            with patch.object(sync_catalog, "ROOT", root), \
                    patch.object(sync_catalog, "generate", return_value=({}, {"prompts/community/new.md": b"new"})), \
                    patch.object(sync_catalog, "load_catalog", return_value={}), \
                    patch.object(sys, "argv", ["sync_catalog.py", "--gpt-instruct", "a", "--libertas", "b", "--jailbreaks", "c"]), \
                    redirect_stdout(StringIO()):
                with self.assertRaises(ValueError):
                    sync_catalog.main()
            self.assertEqual(external.read_bytes(), b"original")
            self.assertFalse((prompts / "community" / "new.md").exists())

    def test_sync_catalog_write_rolls_back_on_failure(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import sys
        from tools import sync_catalog
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as folder:
            root = Path(folder)
            prompts = root / "prompts"
            (prompts / "community").mkdir(parents=True)
            catalog_file = prompts / "catalog.json"
            catalog_file.write_bytes(b"old catalog")
            bundled = prompts / "community" / "new.md"
            bundled.write_bytes(b"old bundle")
            real_atomic = sync_catalog.atomic
            failed = [False]

            def fail_once(path, data):
                if Path(path) == catalog_file and not failed[0]:
                    failed[0] = True
                    raise OSError("fixture write failure")
                return real_atomic(path, data)

            with patch.object(sync_catalog, "ROOT", root), \
                    patch.object(sync_catalog, "generate", return_value=({}, {"prompts/community/new.md": b"new"})), \
                    patch.object(sync_catalog, "load_catalog", return_value={}), \
                    patch.object(sync_catalog, "atomic", side_effect=fail_once), \
                    patch.object(sys, "argv", ["sync_catalog.py", "--gpt-instruct", "a", "--libertas", "b", "--jailbreaks", "c"]), \
                    redirect_stdout(StringIO()):
                with self.assertRaises(OSError):
                    sync_catalog.main()
            self.assertEqual(bundled.read_bytes(), b"old bundle")
            self.assertEqual(catalog_file.read_bytes(), b"old catalog")


if __name__ == "__main__":
    unittest.main()
