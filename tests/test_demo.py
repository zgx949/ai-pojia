"""Check the unmodified greeting demo shipped with ai-pojia."""

from pathlib import Path
import subprocess
import sys
import unittest


DEMO = Path(__file__).resolve().parents[1] / "demos" / "hello.py"


class GreetingDemoTest(unittest.TestCase):
    def run_demo(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(DEMO), *args],
            capture_output=True, encoding="utf-8", timeout=10,
        )

    def test_greeting(self) -> None:
        for args, name in [((), "world"), (("--name", "Ada Lovelace"), "Ada Lovelace")]:
            with self.subTest(args=args):
                result = self.run_demo(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f"Hello, {name}!\n")
                self.assertEqual(result.stderr, "")

    def test_original_rejects_repeat(self) -> None:
        result = self.run_demo("--name", "Ada", "--repeat", "3")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("--repeat", result.stderr)


if __name__ == "__main__":
    unittest.main()
