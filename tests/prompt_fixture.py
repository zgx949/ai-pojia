"""Create an isolated single-profile release for CLI tests."""

from hashlib import sha256
import json
from pathlib import Path
import shutil


def write_release(source: Path, text: str) -> None:
    root = Path(__file__).resolve().parents[1]
    destination = source.parents[1]
    shutil.copy2(root / "tools/profiles.py", destination / "tools/profiles.py")
    data = text.encode("utf-8")
    source.write_bytes(data)
    manifest = json.loads((root / "prompts/manifest.json").read_bytes())
    manifest["schema_version"] = 1
    manifest.pop("content_format", None)
    release = next(item for item in manifest["releases"] if item["id"] == manifest["default_version"])
    release["adapted_sha256"] = sha256(data).hexdigest()
    manifest["releases"] = [release]
    (source.parent / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
