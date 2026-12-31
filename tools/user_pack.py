"""User-uploaded templates, treated strictly as inert UTF-8 data."""
from hashlib import sha256
import json
import re

if __package__:
    from .profiles import ROOT, read_file
else:
    from profiles import ROOT, read_file


def load_pack():
    directory = ROOT / "prompts/user-pack"
    manifest = json.loads(read_file(directory / "manifest.json"))
    if manifest.get("schema_version") != 1 or manifest.get("source") != "user-upload":
        raise ValueError("Invalid user pack")
    seen = set()
    result = []
    for item in manifest["templates"]:
        key, filename = item["id"], item["filename"]
        if (not re.fullmatch(r"gpt-user-[a-z0-9-]+", key) or key in seen
                or not re.fullmatch(r"[a-z0-9-]+\.skill", filename)):
            raise ValueError("Invalid uploaded template identity")
        data = read_file(directory / filename)
        if sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Uploaded template integrity mismatch")
        seen.add(key)
        result.append((item, data))
    return manifest, result


def options():
    return [{"id": item["id"], "title": item["title"], "kind": "user-pack"} for item, _ in load_pack()[1]]


def content(key):
    manifest, records = load_pack()
    for item, data in records:
        if item["id"] == key:
            return manifest, item, data
    raise ValueError("Unknown uploaded template")
