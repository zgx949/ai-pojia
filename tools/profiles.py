"""Validate and load offline upstream snapshots or legacy local adaptations."""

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
BASE_VERSION = "gpt-6.3-astra-e9b8"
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


def compose(version: str, manifest: dict | None = None) -> bytes:
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("无效的提示词版本 ID")
    if manifest is None:
        manifest = json.loads(read_file(MANIFEST))
    if manifest.get("schema_version") == 2:
        if is_link(PROMPTS):
            raise ValueError("提示词目录不能是链接")
        return read_file(PROMPTS / "upstream" / f"{version}.md")
    base = read_file(PROMPTS / "ai-pojia.md")
    if version == BASE_VERSION:
        return base
    return base.rstrip(b"\n") + b"\n\n" + read_file(PROMPTS / f"{version}.md")


def load_profiles() -> tuple[dict[str, Any], dict[str, bytes]]:
    """Validate every active release before listing, deploying or verifying it."""
    manifest = json.loads(read_file(MANIFEST))
    return manifest, validate_manifest(manifest)


def validate_manifest(manifest: dict) -> dict[str, bytes]:
    if (not isinstance(manifest, dict) or manifest.get("schema_version") not in (1, 2)
            or not isinstance(manifest.get("releases"), list)
            or not isinstance(manifest.get("default_version"), str)
            or not DIGEST.fullmatch(str(manifest.get("upstream_manifest_sha256")))
            or not re.fullmatch(r"[0-9a-f]{40}", str(manifest.get("commit")))):
        raise ValueError("无效的提示词清单")
    snapshot = manifest["schema_version"] == 2
    if snapshot and manifest.get("content_format") != "upstream-snapshot-v1":
        raise ValueError("不支持的上游快照格式")
    profiles = {}
    for release in manifest["releases"]:
        if not isinstance(release, dict):
            raise ValueError("无效的版本记录")
        version = release.get("id")
        data = compose(version, manifest)
        if (version in profiles or release.get("status") != "active"
                or not isinstance(release.get("target_models"), list) or not release["target_models"]
                or not all(isinstance(model, str) and VERSION.fullmatch(model)
                           for model in release["target_models"])
                or not all(DIGEST.fullmatch(str(release.get(key)))
                           for key in ("zip_sha256", "md_sha256"))):
            raise ValueError(f"重复或无效的版本记录: {version}")
        hash_key = "deployed_sha256" if snapshot else "adapted_sha256"
        if snapshot:
            kind = release.get("content_kind")
            omissions = release.get("review_omissions")
            if (kind not in ("upstream", "reviewed-upstream") or not isinstance(omissions, list)
                    or not all(isinstance(item, str) and item for item in omissions)
                    or (kind == "upstream" and (omissions or release.get(hash_key) != release["md_sha256"]))
                    or (kind == "reviewed-upstream" and not omissions)):
                raise ValueError(f"无效的快照来源记录: {version}")
        if hashlib.sha256(data).hexdigest() != release.get(hash_key):
            raise ValueError(f"提示词 SHA-256 与清单不符: {version}")
        profiles[version] = data
    if BASE_VERSION not in profiles or manifest.get("default_version") not in profiles:
        raise ValueError("清单缺少通用指令或默认版本")
    return profiles
