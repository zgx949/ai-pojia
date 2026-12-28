#!/usr/bin/env python3
"""Check a gpt-instruct Git revision and pin metadata for reviewed adaptations."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

if __package__:
    from .profiles import BASE_VERSION, MANIFEST, ROOT, VERSION, compose, is_link, load_profiles, validate_manifest
else:
    from profiles import BASE_VERSION, MANIFEST, ROOT, VERSION, compose, is_link, load_profiles, validate_manifest

REPOSITORY = "https://github.com/MDX-Tom/gpt-instruct"


def check_archive(release: dict, data: bytes) -> None:
    name = release["zip_path"]
    if sha256(data).hexdigest() != release["zip_sha256"]:
        raise ValueError(f"ZIP hash mismatch: {name}")
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) != 1 or entries[0].filename != release["archive_member_name"]:
            raise ValueError(f"unexpected ZIP members: {name}")
        if not 0 < entries[0].file_size <= 1_048_576:
            raise ValueError(f"invalid member size: {name}")
        content = archive.read(entries[0])
    content.decode("utf-8")
    if len(content) != release["md_bytes"] or sha256(content).hexdigest() != release["md_sha256"]:
        raise ValueError(f"Markdown size or hash mismatch: {name}")


def generate(checkout: Path) -> dict:
    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", "-C", str(checkout), *args])

    # Read committed blobs, ignoring local edits and Git's checkout line endings.
    commit = git("rev-parse", "--verify", "HEAD").decode("ascii").strip()

    def blob(path: str) -> bytes:
        return git("cat-file", "blob", f"{commit}:{path}")

    raw = blob("prompts/manifest.json")
    source = json.loads(raw)
    if source["schema_version"] != 1 or source["default_version"] != BASE_VERSION:
        raise ValueError("review the new upstream schema or default before syncing")
    local_license = (ROOT / "third_party/gpt-instruct/LICENSE").read_text(encoding="utf-8")
    if blob("LICENSE").decode("utf-8").replace("\r\n", "\n").strip() != local_license.strip():
        raise ValueError("review the upstream license change before syncing")
    releases = []
    seen = set()
    for item in source["releases"]:
        if item["status"] != "active":
            continue
        version = item["id"]
        if version in seen or not VERSION.fullmatch(version) or item["zip_path"] != item["display_name"] + ".zip":
            raise ValueError(f"invalid release: {version}")
        if not VERSION.fullmatch(item["display_name"]):
            raise ValueError(f"unexpected archive name: {item['zip_path']}")
        seen.add(version)
        check_archive(item, blob(item["zip_path"]))
        # A new release requires an explicit, locally reviewed Markdown adaptation.
        record = {key: item[key] for key in (
            "id", "display_name", "status", "role", "target_models", "zip_path",
            "archive_member_name", "zip_sha256", "md_sha256",
        )}
        record["adapted_sha256"] = sha256(compose(version)).hexdigest()
        releases.append(record)
    if BASE_VERSION not in seen:
        raise ValueError("missing stable release")
    return {
        "schema_version": 1, "repository": REPOSITORY, "commit": commit, "license": "MIT",
        "upstream_manifest_sha256": sha256(raw).hexdigest(),
        "default_version": source["default_version"], "releases": releases,
    }


def write_manifest(expected: dict) -> None:
    validate_manifest(expected)
    if is_link(MANIFEST):
        raise ValueError("refusing to replace symlink")
    descriptor, temporary = tempfile.mkstemp(dir=MANIFEST.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write((json.dumps(expected, indent=2) + "\n").encode())
        os.replace(temporary, MANIFEST)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path, help="local gpt-instruct Git checkout at the desired commit")
    cli.add_argument("--write", action="store_true", help="update prompts/manifest.json after review")
    args = cli.parse_args()
    try:
        expected = generate(args.checkout)
        if args.write:
            write_manifest(expected)
        current, profiles = load_profiles()
        if current != expected:
            raise ValueError("manifest differs from HEAD, review changes before using --write")
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError) as error:
        cli.exit(1, f"Sync failed: {error}\n")
    print(f"{current['commit']}: {len(profiles)} active archives and local adaptations verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
