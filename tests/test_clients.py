"""Native client adapters and the restored GPT set, using isolated fixture homes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import clients
from tools.desktop_settings import Preferences


class ClientsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.library = clients.TemplateLibrary(self.root / "library")

    def service(self, client):
        return clients.ClientService(client, self.root / client, library=self.library)

    def test_original_seven_gpt_profiles_are_available(self):
        options = self.service("codex").templates()
        self.assertEqual({o["id"] for o in options if o["kind"] == "builtin"}, set(clients.GPT_LABELS))
        self.assertEqual(len(options), 9)
        self.assertTrue(all(o["title"].startswith("GPT-") for o in options))

    def test_shared_gpt_entries_match_opencode_and_original_bytes(self):
        options = self.service("codex").templates()
        shared = [item for item in options if item["kind"] == "shared"]
        self.assertEqual(len(shared), 2)
        for item in shared:
            self.assertIn("OpenCode 同款", item["title"])
            body = self.library.content("codex", item["id"])
            self.assertEqual(body, self.library.content("opencode", item["catalog_id"]))
            self.assertEqual(body, self.library.content("codex", item["canonical_id"]))

    def test_shared_gpt_apply_switch_verify_and_restore_original_config(self):
        service = self.service("codex")
        service.codex_dir.mkdir()
        config = service.codex_dir / "config.toml"
        original = b'model_instructions_file = "personal.md"\r\nmodel = "fixture"\r\n'
        config.write_bytes(original)
        for alias, canonical in clients.SHARED_GPT.items():
            report = service.enable(alias)
            self.assertEqual(report["state"], "on")
            self.assertEqual(report["version"], canonical)
            self.assertEqual(report["selected_template"], alias)
            self.assertEqual((service.codex_dir / "ai-pojia-instructions.md").read_bytes(),
                             self.library.content("codex", canonical))
        service.disable()
        self.assertEqual(config.read_bytes(), original)

    def test_shared_gpt_selection_roundtrips_preferences(self):
        alias = next(iter(clients.SHARED_GPT))
        path = self.root / "settings.json"
        prefs = Preferences("zh", version=alias)
        prefs.save(path)
        self.assertEqual(Preferences.load(path).version, alias)

    def test_shared_alias_refresh_keeps_selection_and_external_change_is_visible(self):
        import importlib.util
        if importlib.util.find_spec("PIL") is None:
            self.skipTest("Optional desktop dependencies")
        from desktop import SwitchWindow
        from unittest.mock import MagicMock
        ui = SwitchWindow.__new__(SwitchWindow)
        ui.busy = False
        ui.versions = [item["id"] for item in self.library.templates("codex")]
        ui.template_options = self.library.templates("codex")
        ui.selected = "gpt-opencode-6.2-sol-e3b17"
        ui.service = MagicMock()
        ui.service.status.return_value = {"prompt": {"status": "installed"}, "version": "gpt-6.2-sol-e3b17"}
        ui.draw = MagicMock()
        ui.refresh()
        self.assertEqual(ui.selected, "gpt-opencode-6.2-sol-e3b17")
        ui.service.status.return_value["version"] = "gpt-6.3-astra-e9b8"
        ui.refresh()
        self.assertEqual(ui.selected, "gpt-6.3-astra-e9b8")

    def test_every_supported_client_has_a_ready_template(self):
        for key in clients.CLIENTS:
            service = self.service(key)
            self.assertTrue(service.templates())
            self.assertFalse(service.directory.exists())
            self.assertTrue(self.library.content(key, service.templates()[0]["id"]))

    def test_native_files_preserve_existing_bytes_and_restore_exactly(self):
        for client in ("claude-code", "gemini-cli", "opencode"):
            with self.subTest(client=client):
                service = self.service(client)
                service.directory.mkdir()
                original = b"# Personal rules\r\nKeep these bytes."
                service.file.write_bytes(original)
                self.assertEqual(service.status()["state"], "off")
                self.assertEqual(service.enable("general")["state"], "on")
                self.assertTrue(service.file.read_bytes().startswith(original))
                self.assertIn(clients.BEGIN, service.file.read_bytes())
                self.assertEqual(service.disable()["state"], "off")
                self.assertEqual(service.file.read_bytes(), original)
                self.assertFalse(service.state_path.exists())

    def test_original_empty_file_restored_not_deleted(self):
        service = self.service("claude-code")
        service.directory.mkdir()
        service.file.write_bytes(b"")
        service.enable("general")
        service.disable()
        self.assertTrue(service.file.exists())
        self.assertEqual(service.file.read_bytes(), b"")

    def test_new_instruction_file_is_removed_on_disable(self):
        service = self.service("gemini-cli")
        service.enable("general")
        service.disable()
        self.assertFalse(service.file.exists())

    def test_switching_native_template_keeps_initial_backup(self):
        service = self.service("claude-code")
        service.directory.mkdir()
        original = b"Original instruction\n"
        service.file.write_bytes(original)
        service.enable("general")
        baseline = json.loads(service.state_path.read_bytes())["original_b64"]
        source = self.root / "My template.md"
        source.write_bytes(b"# New custom template\nReply with a greeting.\n")
        imported = self.library.import_file("claude-code", source)
        self.assertEqual(service.enable(imported["id"])["state"], "on")
        self.assertIn(source.read_bytes(), service.file.read_bytes())
        self.assertEqual(json.loads(service.state_path.read_bytes())["original_b64"], baseline)
        service.disable()
        self.assertEqual(service.file.read_bytes(), original)

    def test_custom_import_deduplicates_and_remembers_client(self):
        path = self.root / "template.md"
        path.write_bytes(b"# A harmless custom instruction\n")
        first = self.library.import_file("claude-code", path)
        second = self.library.import_file("claude-code", path)
        other = self.library.import_file("gemini-cli", path)
        self.assertEqual(first["id"], second["id"])
        self.assertNotEqual(first["id"], other["id"])
        self.assertEqual(self.library.content("claude-code", first["id"]), path.read_bytes())
        with self.assertRaises(clients.ClientError):
            self.library.content("gemini-cli", first["id"])

    def test_custom_file_edits_are_detected(self):
        path = self.root / "template.md"
        path.write_bytes(b"# Greeting\n")
        item = self.library.import_file("claude-code", path)
        (self.library.directory / (item["id"] + ".md")).write_bytes(b"modified")
        with self.assertRaises(clients.ClientError):
            self.library.templates("claude-code")

    def test_user_edit_is_not_overwritten_on_switch_or_restore(self):
        service = self.service("gemini-cli")
        service.enable("general")
        service.file.write_bytes(b"Manual edit")
        for operation in (lambda: service.enable("general"), service.disable):
            with self.assertRaises(clients.ClientError):
                operation()
        self.assertEqual(service.file.read_bytes(), b"Manual edit")
        self.assertEqual(service.status()["state"], "conflict")

    def test_failed_write_rolls_back_instruction_and_backup_pair(self):
        service = self.service("claude-code")
        service.directory.mkdir()
        service.file.write_bytes(b"Original")
        original = clients.atomic
        failed = False
        def fail_once(path, data):
            nonlocal failed
            if path == service.file and not failed:
                failed = True
                raise OSError("fixture")
            return original(path, data)
        with patch.object(clients, "atomic", side_effect=fail_once), self.assertRaises(OSError):
            service.enable("general")
        self.assertEqual(service.file.read_bytes(), b"Original")
        self.assertFalse(service.state_path.exists())

    def test_lock_conflict_is_not_ignored(self):
        service = self.service("opencode")
        service.directory.mkdir()
        (service.directory / ".ai-pojia-client.lock").mkdir()
        with self.assertRaises(clients.ClientError):
            service.enable("general")
        self.assertFalse(service.file.exists())

    def test_invalid_client_and_unknown_template_rejected(self):
        with self.assertRaises(clients.ClientError):
            self.service("../unknown")
        service = self.service("claude-code")
        with self.assertRaises(clients.ClientError):
            service.enable("../../secret")
        self.assertFalse(service.directory.exists())

    def test_unmanaged_marker_protected(self):
        service = self.service("gemini-cli")
        service.directory.mkdir()
        original = clients.BEGIN + b"\nUnknown\n" + clients.END
        service.file.write_bytes(original)
        with self.assertRaises(clients.ClientError):
            service.enable("general")
        self.assertEqual(service.file.read_bytes(), original)

    def test_symlinked_target_not_followed(self):
        service = self.service("claude-code")
        service.directory.mkdir()
        external = self.root / "external.md"
        external.write_bytes(b"Untouched")
        try:
            service.file.symlink_to(external)
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaises(ValueError):
            service.enable("general")
        self.assertEqual(external.read_bytes(), b"Untouched")

    def test_clients_have_independent_settings_and_native_files(self):
        claude, gemini = self.service("claude-code"), self.service("gemini-cli")
        claude.enable("general")
        gemini.enable("general")
        claude.disable()
        self.assertEqual(claude.status()["state"], "off")
        self.assertEqual(gemini.status()["state"], "on")

    def test_deleted_deployed_instruction_can_be_reapplied_or_restored(self):
        original = b"# My own instructions\n"
        for client in ("claude-code", "gemini-cli", "opencode"):
            with self.subTest(client=client):
                root = self.root / ("deleted-" + client)
                service = self.service(client)
                service.directory = root
                service.state_path = root / (".ai-pojia-" + client + ".json")
                service.file = root / clients.CLIENTS[client]["filename"]
                root.mkdir()
                service.file.write_bytes(original)
                service.enable("general")
                service.file.unlink()
                report = service.status()
                self.assertEqual(report["state"], "off")
                self.assertEqual(report["prompt"]["status"], "missing")
                self.assertTrue(report["prompt"]["warnings"])
                restored = service.disable()
                self.assertEqual(restored["state"], "off")
                self.assertEqual(service.file.read_bytes(), original)
                self.assertFalse(service.state_path.exists())
                # Re-enable, delete again, then recover by re-applying.
                service.enable("general")
                service.file.unlink()
                self.assertEqual(service.enable("general")["state"], "on")
                self.assertIn(clients.BEGIN, service.file.read_bytes())

    def test_manually_edited_instruction_still_blocks_overwrite(self):
        service = self.service("claude-code")
        service.enable("general")
        service.file.write_bytes(b"# Hand-edited\n")
        self.assertEqual(service.status()["state"], "conflict")
        with self.assertRaises(clients.ClientError):
            service.enable("general")
        with self.assertRaises(clients.ClientError):
            service.disable()

    def test_client_preferences_roundtrip_and_legacy_defaults(self):
        path = self.root / "prefs.json"
        path.write_bytes(b'{"language":"zh"}')
        self.assertEqual(Preferences.load(path).client, "codex")
        prefs = Preferences("zh", client="gemini-cli", client_directories={"gemini-cli": str(self.root)},
                            client_templates={"gemini-cli": "general"})
        prefs.save(path)
        self.assertEqual(Preferences.load(path), prefs)
        for extra in ({"client": "bad"}, {"client_directories": {"gemini-cli": "relative"}},
                      {"client_templates": {"gemini-cli": "../../secret"}}):
            path.write_text(json.dumps({"language": "zh", **extra}), encoding="utf-8")
            with self.assertRaises(ValueError):
                Preferences.load(path)

    def test_cli_lists_templates_without_creating_client_directory(self):
        home = self.root / "client"
        result = subprocess.run([sys.executable, "-B", str(clients.ROOT / "install.py"), "clients", "list",
                                 "--client", "codex", "--directory", str(home), "--json"], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)["templates"]), 9)
        self.assertFalse(home.exists())


if __name__ == "__main__":
    unittest.main()
