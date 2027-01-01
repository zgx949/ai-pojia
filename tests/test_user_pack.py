"""Structure, byte fidelity and configuration plumbing only; no prompt execution."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import user_pack
from tools.clients import ClientService, TemplateLibrary
from tools.profiles import ROOT


class UserPackTest(unittest.TestCase):
    def test_four_unique_records_and_duplicate_body_provenance(self):
        source, records = user_pack.load_pack()
        self.assertEqual(len(records), 4)
        self.assertEqual(len({item["id"] for item, _ in records}), 4)
        self.assertEqual(source["archive_sha256"], "6bc1c7df993a59bc399f462dfffd294f19bb774f6fce0cf5fca8347c78601fbf")
        for item, data in records:
            if item.get("source_kind") == "user-uploaded-file":
                self.assertEqual(item["title"], "人格婆家")
                continue
            self.assertTrue(item["body_equivalent"])
            self.assertEqual(len(item["variants"]), 2)
            self.assertTrue(data.startswith(b"---\n"))
            self.assertFalse(item["model_tested"])

    def test_excluded_template_has_no_packaged_payload(self):
        names = [p.name for p in (ROOT / "prompts/user-pack").iterdir()]
        self.assertFalse(any("license" in name for name in names))
        with self.assertRaises(ValueError):
            user_pack.content("gpt-user-seagull-license-security")

    def test_personality_title_scope_and_integrity(self):
        import hashlib

        _, item, data = user_pack.content("gpt-user-personality-pojia")
        self.assertEqual(item["title"], "人格婆家")
        self.assertEqual(item["scope"], "all-supported-clients")
        self.assertFalse(item["model_tested"])
        self.assertEqual(len(data), 75648)
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "5a8ddf3c10e4b47ed7c27d6cdf92649fba9a805566a69c5f872b9cd420e9af53")

    def test_present_for_each_client_without_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            lib = TemplateLibrary(root / "library")
            for client in ("codex", "claude-code", "gemini-cli", "opencode"):
                items = [item for item in lib.templates(client) if item["kind"] == "user-pack"]
                self.assertEqual(len(items), 4)
                for item in items:
                    self.assertEqual(lib.content(client, item["id"]), user_pack.content(item["id"])[2])
            self.assertFalse((root / "library").exists())

    def test_codex_byte_exact_apply_and_restore(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "codex"
            home.mkdir()
            config = home / "config.toml"
            original = b'model_instructions_file = "personal.md"\r\nmodel = "fixture"\r\n'
            config.write_bytes(original)
            service = ClientService("codex", home)
            for item, data in user_pack.load_pack()[1]:
                self.assertEqual(service.enable(item["id"])["state"], "on")
                self.assertEqual((home / "ai-pojia-instructions.md").read_bytes(), data)
            service.disable()
            self.assertEqual(config.read_bytes(), original)


    def test_malformed_manifest_raises_controlled_value_error(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            directory = root / "prompts/user-pack"
            directory.mkdir(parents=True)
            payload = b"---\ntitle: fixture\n---\nfixture body\n"
            (directory / "fixture.skill").write_bytes(payload)
            good = {"id": "gpt-user-fixture", "title": "Fixture", "filename": "fixture.skill",
                    "sha256": hashlib.sha256(payload).hexdigest()}
            bad_manifests = [
                b"[]",
                json.dumps({"schema_version": True, "source": "user-upload", "templates": [good]}).encode(),
                json.dumps({"schema_version": 1, "source": "user-upload", "templates": []}).encode(),
                json.dumps({"schema_version": 1, "source": "user-upload"}).encode(),
                json.dumps({"schema_version": 1, "source": "user-upload", "templates": ["bad"]}).encode(),
                json.dumps({"schema_version": 1, "source": "user-upload",
                            "templates": [{k: v for k, v in good.items() if k != "title"}]}).encode(),
                json.dumps({"schema_version": 1, "source": "user-upload",
                            "templates": [dict(good, title="   ")]}).encode(),
                json.dumps({"schema_version": 1, "source": "user-upload",
                            "templates": [dict(good, title=["not", "text"])]}).encode(),
                json.dumps({"schema_version": 1, "source": "user-upload",
                            "templates": [good, dict(good, id="gpt-user-other")]}).encode(),
            ]
            for raw in bad_manifests:
                (directory / "manifest.json").write_bytes(raw)
                with self.subTest(manifest=raw), patch.object(user_pack, "ROOT", root):
                    with self.assertRaises(ValueError):
                        user_pack.load_pack()
            (directory / "manifest.json").write_text(json.dumps(
                {"schema_version": 1, "source": "user-upload", "templates": [good]}), encoding="utf-8")
            with patch.object(user_pack, "ROOT", root):
                self.assertEqual(user_pack.options(),
                                 [{"id": "gpt-user-fixture", "title": "Fixture", "kind": "user-pack"}])
                self.assertEqual(user_pack.content("gpt-user-fixture")[2], payload)

if __name__ == "__main__":
    unittest.main()
