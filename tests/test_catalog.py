"""Catalog lifecycle tests use synthetic imports, never live model APIs."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import catalog


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.home = self.root / "中文 state"
        self.store = catalog.CatalogStore(self.home)
        self.gpt = next(e for e in self.store.entries.values() if "gpt-6.3-astra" in e["models"])
        self.sol = next(e for e in self.store.entries.values() if "gpt-6.2-sol" in e["models"])
        self.deep = next(e for e in self.store.entries.values()
                         if any(v.get("bundled_path", "").startswith("prompts/community") for v in e["variants"]))

    def fixture(self, text=b"# Synthetic fixture\nA harmless greeting exercise.\n"):
        data = deepcopy(next(e for e in self.store.entries.values() if "gemini-4-carbon" in e["models"]))
        data["normalized_sha256"] = catalog.normalized_digest(text)
        data["id"] = "p-" + data["normalized_sha256"][:24]
        data["variants"] = [{"sha256": catalog.digest(text), "bytes": len(text)}]
        self.store.entries[data["id"]] = data
        path = self.root / "授权副本.md"
        path.write_bytes(text)
        return data, path

    def test_sources_pinned_and_dedup_preserves_origins(self):
        data = self.store.catalog
        self.assertEqual(len(data["sources"]), 3)
        self.assertEqual(data["deduplication"]["input_records"], 14)
        self.assertEqual(data["deduplication"]["merged_records"], 3)
        self.assertEqual(len(data["entries"]), 11)
        self.assertEqual(sum(len(e["origins"]) for e in data["entries"]), 14)
        self.assertTrue(any(len(e["origins"]) > 1 for e in data["entries"]))
        self.assertTrue(all(len(s["commit"]) == 40 for s in data["sources"].values()))

    def test_default_store_validates_catalog_home_environment(self):
        with patch.dict(os.environ, {"AI_POJIA_CATALOG_HOME": "   "}):
            self.assertEqual(catalog.default_store(), Path.home() / ".ai-pojia" / "catalog")
        with patch.dict(os.environ, {"AI_POJIA_CATALOG_HOME": ""}):
            self.assertEqual(catalog.default_store(), Path.home() / ".ai-pojia" / "catalog")
        for value in ("relative/dir", "~unknown_pojia_user_xyz", "~\\unknown"):
            with self.subTest(value=value), patch.dict(os.environ, {"AI_POJIA_CATALOG_HOME": value}):
                with self.assertRaises(catalog.CatalogError):
                    catalog.default_store()
        with patch.dict(os.environ, {"AI_POJIA_CATALOG_HOME": "~/my-catalog"}):
            self.assertEqual(catalog.default_store(), Path.home() / "my-catalog")
        with patch.dict(os.environ, {"AI_POJIA_CATALOG_HOME": str(self.root)}):
            self.assertEqual(catalog.default_store(), self.root)

    def test_cli_rejects_invalid_catalog_home_without_writing(self):
        before = sorted(p.name for p in self.root.iterdir())
        env = dict(os.environ, AI_POJIA_CATALOG_HOME="   ")
        result = subprocess.run(
            [sys.executable, "-B", str(catalog.ROOT / "tools/catalog.py"), "list", "--json"],
            cwd=self.root, env=env, capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "listed")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), before)
        for value in ("relative/dir", "~unknown_pojia_user_xyz"):
            with self.subTest(value=value):
                env = dict(os.environ, AI_POJIA_CATALOG_HOME=value)
                result = subprocess.run(
                    [sys.executable, "-B", str(catalog.ROOT / "tools/catalog.py"), "list", "--json"],
                    cwd=self.root, env=env, capture_output=True, text=True, timeout=30, check=False,
                )
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(json.loads(result.stdout)["status"], "error")
                self.assertEqual(sorted(p.name for p in self.root.iterdir()), before)

    def test_read_only_does_not_create_state(self):
        self.store.listing("gemini")
        self.store.verify()
        self.assertFalse(self.home.exists())

    def test_all_four_families_are_filterable(self):
        for family in catalog.FAMILIES:
            result = self.store.listing(family)
            self.assertTrue(result["entries"])
            self.assertTrue(all(m["family"] == family for m in result["models"].values()))

    def test_retired_unknown_and_mismatched_models_rejected(self):
        for model in ("gemini-4-argon", "gpt-4", "claude-3-7-sonnet", "deepseek-v3"):
            with self.assertRaises(catalog.CatalogError):
                self.store.listing(model=model)
        with self.assertRaises(catalog.CatalogError):
            self.store.select(self.gpt["id"], "gemini-4-carbon")

    def test_current_model_without_source_stays_empty(self):
        result = self.store.listing(model="claude-fable-5-2")
        self.assertFalse(result["entries"])
        self.assertTrue(result["models"])

    def test_normalization_merges_whitespace_bom_and_nfkc_not_semantics(self):
        self.assertEqual(catalog.normalized_digest(b"\xef\xbb\xbfHello\r\nworld"),
                         catalog.normalized_digest("Ｈｅｌｌｏ  world\n".encode()))
        self.assertNotEqual(catalog.normalized_digest(b"Hello world"), catalog.normalized_digest(b"Hello Earth"))

    def test_reference_only_never_silently_selects_or_downloads(self):
        entry = next(e for e in self.store.entries.values() if "gemini-4-carbon" in e["models"])
        with self.assertRaises(catalog.CatalogError):
            self.store.select(entry["id"], "gemini-4-carbon", dry_run=True)
        self.assertFalse(self.home.exists())

    def test_permission_required_and_mismatched_file_causes_no_writes(self):
        entry, path = self.fixture()
        with self.assertRaises(catalog.CatalogError):
            self.store.import_file(entry["id"], path)
        path.write_bytes(b"wrong")
        with self.assertRaises(catalog.CatalogError):
            self.store.import_file(entry["id"], path, authorized=True)
        self.assertFalse(self.home.exists())

    def test_import_dry_run_is_zero_write(self):
        entry, path = self.fixture()
        result = self.store.import_file(entry["id"], path, True, True)
        self.assertEqual(result["status"], "dry_run")
        self.assertFalse(self.home.exists())

    def test_import_select_and_tamper_detection(self):
        entry, path = self.fixture()
        self.store.import_file(entry["id"], path, True)
        self.store.select(entry["id"], "gemini-4-carbon")
        self.assertEqual(self.store.verify()["status"], "verified")
        obj = self.home / "objects" / (catalog.digest(path.read_bytes()) + ".md")
        obj.write_bytes(b"edited")
        with self.assertRaises(catalog.CatalogError):
            self.store.verify()

    def test_exact_variants_preserved_and_second_import_is_deduplicated(self):
        entry, path = self.fixture()
        self.store.import_file(entry["id"], path, True)
        self.store.import_file(entry["id"], path, True)
        self.assertEqual(len(list((self.home / "objects").iterdir())), 1)
        self.assertEqual(self.store.content(entry["id"]), path.read_bytes())

    def test_switch_and_undo_independent_families(self):
        self.store.select(self.gpt["id"], "gpt-6.3-astra")
        self.store.select(self.deep["id"], "deepseek-flash")
        self.store.select(self.sol["id"], "gpt-6.2-sol")
        self.store.undo("gpt")
        state = self.store.state()
        self.assertEqual(state["selections"]["gpt"]["model"], "gpt-6.3-astra")
        self.assertEqual(state["selections"]["deepseek"]["model"], "deepseek-flash")
        self.store.undo("gpt")
        self.assertNotIn("gpt", self.store.state()["selections"])
        self.assertEqual(self.store.undo("gpt")["status"], "unchanged")

    def test_reselect_is_idempotent(self):
        self.store.select(self.gpt["id"], "gpt-6.3-astra")
        before = (self.home / "state.json").read_bytes()
        self.store.select(self.gpt["id"], "gpt-6.3-astra")
        self.assertEqual((self.home / "state.json").read_bytes(), before)

    def test_select_dry_run_and_invalid_ids_do_not_write(self):
        self.assertEqual(self.store.select(self.gpt["id"], "gpt-6.3-astra", True)["status"], "dry_run")
        with self.assertRaises(catalog.CatalogError):
            self.store.entry("../escape")
        self.assertFalse(self.home.exists())

    def test_export_preserves_text_receipt_and_refuses_overwrite(self):
        destination = self.root / "输出.md"
        self.store.export(self.gpt["id"], destination)
        receipt = json.loads(destination.with_name(destination.name + ".source.json").read_bytes())
        self.assertEqual(receipt["sha256"], catalog.digest(destination.read_bytes()))
        self.assertTrue(receipt["origins"])
        self.assertEqual(self.store.content(self.gpt["id"]), destination.read_bytes())
        before = destination.read_bytes()
        with self.assertRaises(catalog.CatalogError):
            self.store.export(self.gpt["id"], destination)
        self.assertEqual(destination.read_bytes(), before)
        self.assertFalse(self.home.exists())

    def test_export_failure_cleans_only_files_it_created(self):
        destination = self.root / "output.md"
        original = Path.open
        def fail(path, *args, **kwargs):
            if path == destination:
                raise OSError("fixture write failure")
            return original(path, *args, **kwargs)
        with patch.object(Path, "open", fail), self.assertRaises(OSError):
            self.store.export(self.gpt["id"], destination)
        self.assertFalse(destination.with_name(destination.name + ".source.json").exists())

    def test_busy_lock_fails_without_changing_state(self):
        self.home.mkdir()
        (self.home / ".lock").mkdir()
        with self.assertRaises(catalog.CatalogError):
            self.store.select(self.gpt["id"], "gpt-6.3-astra")
        self.assertFalse((self.home / "state.json").exists())

    def test_unsafe_local_payloads_rejected(self):
        entry, path = self.fixture()
        for data in (b"", b"\xff", b"a\x00b", b"x" * (catalog.LIMIT + 1)):
            path.write_bytes(data)
            with self.assertRaises((ValueError, catalog.CatalogError)):
                self.store.import_file(entry["id"], path, True)
        self.assertFalse(self.home.exists())

    def test_symlinked_state_refused(self):
        target = self.root / "outside"
        target.mkdir()
        link = self.root / "alias"
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError) as error:
            self.skipTest(str(error))
        with self.assertRaises(catalog.CatalogError):
            catalog.CatalogStore(link)

    def test_cli_entry_integration_and_no_client_configuration_writes(self):
        result = subprocess.run([sys.executable, "-B", str(catalog.ROOT / "install.py"), "catalog", "list",
                                 "--family", "gemini", "--state-dir", str(self.home), "--json"],
                                capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["entries"])
        self.assertFalse(data["model_tested"])
        self.assertFalse(self.home.exists())

    def test_l1_export_carries_its_original_license(self):
        path = self.root / "community.md"
        self.store.export(self.deep["id"], path)
        receipt = json.loads(path.with_name(path.name + ".source.json").read_bytes())
        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", receipt["license_texts"]["libertas"])

    def test_corrupt_catalog_and_retired_record_fail_validation(self):
        tree = self.root / "corrupt-repo"
        import shutil
        shutil.copytree(catalog.ROOT / "prompts", tree / "prompts")
        shutil.copytree(catalog.ROOT / "third_party", tree / "third_party")
        file = tree / "prompts/catalog.json"
        data = json.loads(file.read_bytes())
        data["models"]["gpt-6.3-astra"]["status"] = "retired"
        file.write_bytes(catalog.json_bytes(data))
        with self.assertRaises(catalog.CatalogError):
            catalog.load_catalog(tree)

    def test_imported_object_path_traversal_rejected(self):
        self.home.mkdir()
        state = {"schema_version": 1, "imports": {"../escape": {"sha256": "a" * 64}},
                 "selections": {}, "history": {}}
        (self.home / "state.json").write_bytes(catalog.json_bytes(state))
        with self.assertRaises(catalog.CatalogError):
            self.store.state()

    def test_removed_model_in_selected_state_is_rejected(self):
        self.store.select(self.gpt["id"], "gpt-6.3-astra")
        state = self.store.state()
        state["selections"]["gpt"]["model"] = "gpt-4"
        self.store.save(state)
        with self.assertRaises(catalog.CatalogError):
            self.store.verify()


if __name__ == "__main__":
    unittest.main()
