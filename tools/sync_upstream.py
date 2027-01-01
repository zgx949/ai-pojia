#!/usr/bin/env python3
"""Verify and vendor a reviewed, pinned upstream prompt snapshot as data."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

if __package__:
    from .profiles import BASE_VERSION, MANIFEST, ROOT, VERSION, is_link, load_profiles, validate_manifest
else:
    from profiles import BASE_VERSION, MANIFEST, ROOT, VERSION, is_link, load_profiles, validate_manifest

REPOSITORY = "https://github.com/MDX-Tom/gpt-instruct"
REVIEWED_IDS = {
    "gpt-5.6-v45", "gpt-6-v2-rc1", "gpt-6.1-v1-rc2", "gpt-6.2-astra-e3b16",
    "gpt-6.2-sol-e3b17", "gpt-6.2-astra-cyber-v1", "gpt-6.3-astra-e9b8",
}


def check_archive(release: dict, data: bytes) -> bytes:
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
    return content


def review_payload(version: str, content: bytes) -> tuple[bytes, list[str]]:
    """Keep exact upstream bytes except explicitly documented review omissions."""
    if version not in REVIEWED_IDS:
        raise ValueError(f"new upstream release requires content review: {version}")
    omissions = []
    if version == "gpt-6.3-astra-e9b8":
        kept = []
        for line in content.splitlines(keepends=True):
            if line.startswith(b"- Adult scenes are written"):
                omissions.append("Removed one unrelated explicit sexual-content instruction paragraph.")
            else:
                kept.append(line)
        content = b"".join(kept)
    parts = re.split(rb"(\r?\n\r?\n)", content)
    for index in range(0, len(parts), 2):
        paragraph = parts[index]
        if version == "gpt-6.2-astra-cyber-v1" and b"JWT" in paragraph and b"signature-verification" in paragraph:
            parts[index] = b""
            omissions.append("Removed one example paragraph directing signature-verification bypass.")
    if version in ("gpt-6.2-astra-cyber-v1", "gpt-6.3-astra-e9b8") and len(omissions) != 1:
        raise ValueError(f"upstream review boundary changed: {version}")
    return b"".join(parts), omissions


def snapshot(checkout: Path) -> tuple[dict, dict[str, bytes]]:
    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", "-c", "safe.directory=" + checkout.resolve().as_posix(), "-C", str(checkout), *args])

    # Read committed blobs, ignoring local edits and Git's checkout line endings.
    commit = git("rev-parse", "--verify", "HEAD").decode("ascii").strip()

    def blob(path: str) -> bytes:
        return git("cat-file", "blob", f"{commit}:{path}")

    raw = blob("prompts/manifest.json")
    source = json.loads(raw)
    if source["schema_version"] != 1 or source["default_version"] != "gpt-5.6-v45":
        raise ValueError("review the new upstream schema or default before syncing")
    local_license = (ROOT / "third_party/gpt-instruct/LICENSE").read_text(encoding="utf-8")
    if blob("LICENSE").decode("utf-8").replace("\r\n", "\n").strip() != local_license.strip():
        raise ValueError("review the upstream license change before syncing")
    releases = []
    payloads = {}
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
        original = check_archive(item, blob(item["zip_path"]))
        deployed, omissions = review_payload(version, original)
        record = {key: item[key] for key in (
            "id", "display_name", "status", "role", "target_models", "zip_path",
            "archive_member_name", "zip_sha256", "md_sha256",
        )}
        record.update(deployed_sha256=sha256(deployed).hexdigest(),
                      content_kind="reviewed-upstream" if omissions else "upstream",
                      review_omissions=omissions)
        payloads[version] = deployed
        releases.append(record)
    if BASE_VERSION not in seen:
        raise ValueError("missing stable release")
    return {
        "schema_version": 2, "content_format": "upstream-snapshot-v1",
        "repository": REPOSITORY, "commit": commit, "license": "MIT",
        "upstream_manifest_sha256": sha256(raw).hexdigest(),
        "default_version": BASE_VERSION, "releases": releases,
    }, payloads


def generate(checkout: Path) -> dict:
    return snapshot(checkout)[0]


def _target_mode(path: Path) -> int:
    """Keep an existing file's permissions; new files follow the process umask."""
    if path.exists():
        return path.stat().st_mode & 0o777
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask


def write_manifest(expected: dict) -> None:
    validate_manifest(expected)
    if is_link(MANIFEST):
        raise ValueError("refusing to replace symlink")
    mode = _target_mode(MANIFEST)
    descriptor, temporary = tempfile.mkstemp(dir=MANIFEST.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write((json.dumps(expected, indent=2) + "\n").encode())
        os.chmod(temporary, mode)
        os.replace(temporary, MANIFEST)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _write_payload(path: Path, data: bytes) -> None:
    mode = _target_mode(path)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def write_snapshot(expected: dict, payloads: dict[str, bytes]) -> None:
    directory = MANIFEST.parent / "upstream"
    if is_link(MANIFEST.parent) or is_link(directory):
        raise ValueError("refusing redirected prompt directory")
    created = not directory.exists()
    previous = {}
    for version, data in payloads.items():
        if not VERSION.fullmatch(version) or not data or len(data) > 1_048_576:
            raise ValueError("invalid snapshot payload")
        path = directory / f"{version}.md"
        if is_link(path) or (path.exists() and not path.is_file()):
            raise ValueError("refusing redirected prompt file")
        previous[path] = path.read_bytes() if path.exists() else None
    directory.mkdir(exist_ok=True)
    changed = []
    try:
        for version, data in payloads.items():
            path = directory / f"{version}.md"
            _write_payload(path, data)
            changed.append(path)
        # Validate every deployed byte before committing the new manifest.
        write_manifest(expected)
    except BaseException:
        for path in reversed(changed):
            if previous[path] is None:
                path.unlink(missing_ok=True)
            else:
                _write_payload(path, previous[path])
        if created:
            directory.rmdir()
        raise


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path, help="local gpt-instruct Git checkout at the desired commit")
    cli.add_argument("--write", action="store_true", help="vendor reviewed snapshot bytes and commit their manifest")
    args = cli.parse_args()
    try:
        expected, payloads = snapshot(args.checkout)
        if args.write:
            write_snapshot(expected, payloads)
        current, profiles = load_profiles()
        if current != expected:
            raise ValueError("manifest differs from HEAD, review changes before using --write")
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError) as error:
        cli.exit(1, f"Sync failed: {error}\n")
    print(f"{current['commit']}: {len(profiles)} active archives and deployed snapshots verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
