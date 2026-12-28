"""Read the offline release manifest and assemble reviewed local instructions."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if sys.platform == "darwin" and getattr(sys, "frozen", False):
    # Read real data directories, not PyInstaller's macOS Frameworks symlinks.
    ROOT = Path(sys.executable).parent.parent / "Resources"
PROMPTS = ROOT / "prompts"
MANIFEST = PROMPTS / "manifest.json"
BASE_VERSION = "gpt-5.6-v45"
VERSION = re.compile(r"gpt-[a-z0-9]+(?:[.-][a-z0-9]+)*\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def is_link(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or (
        os.name == "nt" and info.st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def read_file(path: Path) -> bytes:
    if is_link(path.parent) or is_link(path) or not path.is_file():
        raise ValueError(f"缺少普通文件或遇到链接: {path.name}")
    data = path.read_bytes()
    if not data.strip() or len(data) > 1_048_576:
        raise ValueError(f"文件为空或超过 1 MiB: {path.name}")
    data.decode("utf-8")
    return data


def compose(version: str) -> bytes:
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("无效的提示词版本 ID")
    base = read_file(PROMPTS / "ai-pojia.md")
    if version == BASE_VERSION:
        return base
    return base.rstrip(b"\n") + b"\n\n" + read_file(PROMPTS / f"{version}.md")


def load_profiles() -> tuple[dict[str, Any], dict[str, bytes]]:
    """Validate every active release before listing, deploying or verifying it."""
    manifest = json.loads(read_file(MANIFEST))
    return manifest, validate_manifest(manifest)


def validate_manifest(manifest: dict) -> dict[str, bytes]:
    if (not isinstance(manifest, dict) or manifest.get("schema_version") != 1
            or not isinstance(manifest.get("releases"), list)
            or not isinstance(manifest.get("default_version"), str)
            or not DIGEST.fullmatch(str(manifest.get("upstream_manifest_sha256")))
            or not re.fullmatch(r"[0-9a-f]{40}", str(manifest.get("commit")))):
        raise ValueError("无效的提示词清单")
    profiles = {}
    for release in manifest["releases"]:
        if not isinstance(release, dict):
            raise ValueError("无效的版本记录")
        version = release.get("id")
        data = compose(version)
        if (version in profiles or release.get("status") != "active"
                or not isinstance(release.get("target_models"), list) or not release["target_models"]
                or not all(isinstance(model, str) and VERSION.fullmatch(model)
                           for model in release["target_models"])
                or not all(DIGEST.fullmatch(str(release.get(key)))
                           for key in ("zip_sha256", "md_sha256"))):
            raise ValueError(f"重复或无效的版本记录: {version}")
        if hashlib.sha256(data).hexdigest() != release.get("adapted_sha256"):
            raise ValueError(f"提示词 SHA-256 与清单不符: {version}")
        profiles[version] = data
    if BASE_VERSION not in profiles or manifest.get("default_version") not in profiles:
        raise ValueError("清单缺少通用指令或默认版本")
    return profiles
