"""Release checks are deterministic and offline unless explicitly live-tested."""
from copy import deepcopy
from io import BytesIO
import json
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Event
import time
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from tools import updates
from tools.desktop_settings import Preferences


def release(tag="v0.7.0", **fields):
    return {"tag_name": tag, "draft": False, "prerelease": False, "name": "Fixture " + tag,
            "body": "## Changes\n- A fixture update", "html_url": updates.release_url(tag),
            "published_at": "2026-12-30T00:00:00Z", **fields}


class UpdatesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_numeric_version_order_not_lexicographic(self):
        self.assertGreater(updates.version_key("v0.10.0"), updates.version_key("0.9.9"))
        self.assertGreater(updates.version_key("1.0.10"), updates.version_key("1.0.2"))

    def test_semver_prerelease_and_build_order(self):
        versions = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
                    "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"]
        self.assertEqual(versions, sorted(versions, key=updates.version_key))
        self.assertEqual(updates.version_key("1.0.0+build.2"), updates.version_key("v1.0.0"))

    def test_bad_versions_rejected(self):
        for value in (None, True, "", "v1", "1.2", "01.2.3", "1.2.3-01", "1.2.3-a..b",
                      "1.2.3+..x", "1.2.3-", "1.2.3/command", "$(command)", "1." * 100):
            with self.subTest(value=value), self.assertRaises(updates.UpdateError):
                updates.version_key(value)

    def test_new_equal_older_and_prerelease_local(self):
        for current, tag, status in (("0.6.0", "v0.7.0", "update_available"),
                                     ("0.6.0", "v0.6.0", "up_to_date"),
                                     ("0.6.0", "v0.5.0", "ahead"),
                                     ("0.6.0-rc.1", "v0.6.0", "update_available")):
            with self.subTest(status=status):
                result = updates.check_latest(current, lambda: release(tag))
                self.assertEqual(result["status"], status)
                self.assertEqual(result["update_available"], status == "update_available")

    def test_draft_prerelease_and_malformed_release_rejected(self):
        for data in ([], {}, release(draft=True), release(prerelease=True), release(draft="false"),
                     release("v0.7.0-rc.1"), release(body=17), release(name=[]), release(html_url=None)):
            result = updates.check_latest("0.6.0", lambda: data)
            self.assertEqual(result["status"], "unavailable")
            self.assertIsNone(result["update_available"])

    def test_release_urls_fixed_to_this_repository(self):
        for url in ("http://github.com/zgx949/ai-pojia/releases/tag/v0.7.0",
                    "https://example.org/zgx949/ai-pojia/releases/tag/v0.7.0",
                    "https://github.com/other/repo/releases/tag/v0.7.0",
                    "https://github.com@evil.example/zgx949/ai-pojia/releases/tag/v0.7.0",
                    "https://github.com/zgx949/ai-pojia/releases/tag/v0.7.0?run=1",
                    "file:///etc/passwd"):
            result = updates.check_latest("0.6.0", lambda: release(html_url=url))
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["release_url"], updates.RELEASES_URL)

    def test_missing_notes_allowed_and_nul_not_rendered(self):
        self.assertEqual(updates.parse_release(release(body=None), "0.6.0")["release_notes"], "")
        self.assertNotIn("\x00", updates.parse_release(release(body="a\x00b"), "0.6.0")["release_notes"])

    def test_network_failure_is_not_up_to_date(self):
        def fail():
            raise URLError("PRIVATE_PROXY_OR_NETWORK_VALUE")
        result = updates.check_latest("0.6.0", fail)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["error_kind"], "network_error")
        self.assertIsNone(result["update_available"])
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_timeout_and_invalid_json(self):
        for error, kind in ((TimeoutError(), "timeout"), (ValueError("json"), "invalid_response")):
            def fail():
                raise error
            self.assertEqual(updates.check_latest("0.6.0", fail)["error_kind"], kind)

    def test_rate_limit_and_no_release_and_server_failure(self):
        for code, kind, state in ((403, "rate_limited", "unavailable"),
                                  (429, "rate_limited", "unavailable"),
                                  (404, "no_release", "no_release"), (500, "http_error", "unavailable")):
            def fail():
                raise HTTPError(updates.API_URL, code, "PRIVATE MESSAGE", {}, None)
            result = updates.check_latest("0.6.0", fail)
            self.assertEqual((result["error_kind"], result["status"]), (kind, state))
            self.assertIsNone(result["update_available"])

    def test_public_get_uses_timeout_and_no_authentication(self):
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = BytesIO(json.dumps(release()).encode())
        with patch.object(updates, "build_opener", return_value=opener):
            self.assertEqual(updates.fetch_release()["tag_name"], "v0.7.0")
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, updates.API_URL)
        self.assertEqual(request.get_method(), "GET")
        self.assertIsNone(request.data)
        self.assertIsNone(request.get_header("Authorization"))
        self.assertEqual(opener.open.call_args.kwargs["timeout"], updates.TIMEOUT)

    def test_oversized_response_fails_without_parsing(self):
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = BytesIO(b"x" * (updates.MAX_BYTES + 1))
        with patch.object(updates, "build_opener", return_value=opener), self.assertRaises(updates.UpdateError):
            updates.fetch_release()

    def test_redirects_not_followed(self):
        with self.assertRaises(updates.UpdateError):
            updates.NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://example.org/")

    def test_background_check_nonblocking_and_deduplicates_inflight_requests(self):
        unblock = Event()
        self.addCleanup(unblock.set)
        def fetch():
            unblock.wait(3)
            return release()
        checker = updates.BackgroundCheck(fetch)
        start = time.monotonic()
        self.assertTrue(checker.start("0.6.0"))
        self.assertLess(time.monotonic() - start, 0.5)
        self.assertFalse(checker.start("0.6.0"))
        self.assertIsNone(checker.poll())
        unblock.set()
        result = self.wait(checker)
        self.assertEqual(result["status"], "update_available")
        self.assertFalse(checker.running)
        self.assertTrue(checker.start("0.6.0"))
        self.wait(checker)

    def wait(self, checker):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            result = checker.poll()
            if result is not None:
                return result
            time.sleep(0.01)
        self.fail("worker did not finish")

    def test_worker_unexpected_failure_does_not_wedge_ui(self):
        def fail():
            raise RuntimeError("PRIVATE")
        checker = updates.BackgroundCheck(fail)
        checker.start("0.6.0")
        result = self.wait(checker)
        self.assertEqual(result["status"], "unavailable")
        self.assertFalse(checker.running)
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_legacy_preferences_enable_checks_without_writing_on_read(self):
        path = self.root / "prefs.json"
        original = b'{"language":"zh"}'
        path.write_bytes(original)
        prefs = Preferences.load(path)
        self.assertTrue(prefs.check_updates)
        self.assertEqual(path.read_bytes(), original)
        prefs.check_updates = False
        prefs.save(path)
        self.assertFalse(Preferences.load(path).check_updates)

    def test_invalid_update_preference_rejected(self):
        path = self.root / "prefs.json"
        for value in ("false", 0, 1, [], None):
            path.write_text(json.dumps({"language": "zh", "check_updates": value}), encoding="utf-8")
            with self.assertRaises(ValueError):
                Preferences.load(path)

    def test_cli_offline_release_and_local_notes(self):
        fixture = self.root / "fixture.json"
        fixture.write_text(json.dumps(release()), encoding="utf-8")
        command = [sys.executable, "-B", str(updates.ROOT / "install.py"), "updates"]
        result = subprocess.run(command + ["check", "--release-json", str(fixture), "--json"], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "update_available")
        result = subprocess.run(command + ["notes", "--json"], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0.6.0", json.loads(result.stdout)["release_notes"])

    def test_cli_error_does_not_print_raw_network_values(self):
        from contextlib import redirect_stdout
        from io import StringIO
        output = StringIO()
        with patch.object(updates, "fetch_release", side_effect=URLError("PRIVATE")), redirect_stdout(output):
            self.assertEqual(updates.main(["check", "--json"]), 1)
        self.assertNotIn("PRIVATE", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["status"], "unavailable")

    def test_cli_offline_fixture_io_errors_are_invalid_response(self):
        from contextlib import redirect_stdout
        from io import StringIO
        for target in (self.root / "missing.json", self.root):
            with self.subTest(target=target.name):
                output = StringIO()
                with redirect_stdout(output):
                    code = updates.main(["check", "--release-json", str(target), "--json"])
                self.assertEqual(code, 1)
                result = json.loads(output.getvalue())
                self.assertEqual(result["status"], "unavailable")
                self.assertEqual(result["error_kind"], "invalid_response")

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Optional desktop dependencies; covered in desktop smoke tests")
    def test_automatic_checks_honor_preference_and_reschedule(self):
        from types import SimpleNamespace
        from desktop import SwitchWindow
        ui = SwitchWindow.__new__(SwitchWindow)
        ui.closed = False
        ui.root = MagicMock()
        ui.prefs = SimpleNamespace(check_updates=False)
        ui.check_updates = MagicMock()
        ui.automatic_update_check()
        ui.check_updates.assert_not_called()
        self.assertEqual(ui.root.after.call_args.args[0], updates.INTERVAL_MS)
        ui.prefs.check_updates = True
        ui.automatic_update_check()
        ui.check_updates.assert_called_once_with()
        ui.closed = True
        ui.root.after.reset_mock()
        ui.automatic_update_check()
        ui.root.after.assert_not_called()

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Optional desktop dependencies; covered in desktop smoke tests")
    def test_update_popup_shown_once_per_version(self):
        from desktop import SwitchWindow
        ui = SwitchWindow.__new__(SwitchWindow)
        ui.closed = False
        ui.release_checker = MagicMock()
        ui.release_checker.poll.return_value = updates.check_latest("0.6.0", lambda: release())
        ui.release_status = MagicMock()
        ui.release_window = None
        ui.notified_releases = set()
        ui.show_updates = MagicMock()
        ui.poll_updates()
        ui.poll_updates()
        ui.show_updates.assert_called_once_with()

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Optional desktop dependencies; covered in desktop smoke tests")
    def test_toggle_auto_preference_rolls_back_if_save_fails(self):
        from desktop import SwitchWindow
        from types import SimpleNamespace
        ui = SwitchWindow.__new__(SwitchWindow)
        ui.prefs = SimpleNamespace(check_updates=False)
        ui.auto_updates = MagicMock()
        ui.auto_updates.get.return_value = True
        ui.save = MagicMock(return_value=False)
        ui.check_updates = MagicMock()
        ui.toggle_update_checks()
        self.assertFalse(ui.prefs.check_updates)
        ui.check_updates.assert_not_called()
        ui.auto_updates.set.assert_called_once_with(False)
        ui.save.return_value = True
        ui.toggle_update_checks()
        ui.check_updates.assert_called_once_with()

    def test_remote_surrogates_cannot_break_tk_text(self):
        result = updates.parse_release(release(body="a\ud800b", name="x\ud800"), "0.6.0")
        result["release_notes"].encode("utf-8")
        result["release_name"].encode("utf-8")

    def test_notes_never_execute_markdown_links_or_html(self):
        body = '<script>alert(1)</script> [click](file:///secret)'
        result = updates.check_latest("0.6.0", lambda: release(body=body))
        self.assertEqual(result["release_notes"], body)
        self.assertTrue(result["release_url"].startswith(updates.RELEASES_URL + "/tag/"))


if __name__ == "__main__":
    unittest.main()
