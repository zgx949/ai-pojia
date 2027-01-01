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
    if (not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int
            or manifest.get("schema_version") != 1 or manifest.get("source") != "user-upload"):
        raise ValueError("Invalid user pack")
    templates = manifest.get("templates")
    if not isinstance(templates, list) or not templates:
        raise ValueError("Invalid user pack")
    seen = set()
    seen_files = set()
    result = []
    for item in templates:
        if not isinstance(item, dict):
            raise ValueError("Invalid uploaded template record")
        key, filename, title = item.get("id"), item.get("filename"), item.get("title")
        if (not isinstance(key, str) or not isinstance(filename, str)
                or not isinstance(title, str) or not title.strip()
                or not re.fullmatch(r"gpt-user-[a-z0-9-]+", key) or key in seen
                or not re.fullmatch(r"[a-z0-9-]+\.skill", filename) or filename in seen_files):
            raise ValueError("Invalid uploaded template identity")
        data = read_file(directory / filename)
        if sha256(data).hexdigest() != item.get("sha256"):
            raise ValueError("Uploaded template integrity mismatch")
        seen.add(key)
        seen_files.add(filename)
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
