#!/usr/bin/env python3
"""Build a reproducible source ZIP using an explicit, public-file allowlist."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile

if __package__:
    from .profiles import is_link, load_profiles
else:
    from profiles import is_link, load_profiles


ROOT = Path(__file__).resolve().parents[1]
FILES = (
    'prompts/user-pack/personality-pojia.skill',
    'tools/user_pack.py',
    'tests/test_user_pack.py',
    'prompts/user-pack/manifest.json',
    'prompts/user-pack/seagull-reverse.skill',
    'prompts/user-pack/seagull-game-hack.skill',
    'prompts/user-pack/seagull-exploit.skill',
    'docs/images/simple-client-zh.png',
    'tools/clients.py',
    'tests/test_clients.py',
    'prompts/upstream/gpt-5.6-v45.md',
    'prompts/upstream/gpt-6-v2-rc1.md',
    'prompts/upstream/gpt-6.1-v1-rc2.md',
    'prompts/upstream/gpt-6.2-astra-e3b16.md',
    'prompts/upstream/gpt-6.2-astra-cyber-v1.md',

    'tools/updates.py',
    'tools/update_window.py',
    'tests/test_updates.py',
    'docs/images/model-catalog-zh.png',
    '.gitattributes',
    '.github/ISSUE_TEMPLATE/bug_report.yml',
    '.github/ISSUE_TEMPLATE/config.yml',
    '.github/ISSUE_TEMPLATE/feature_request.yml',
    '.github/PULL_REQUEST_TEMPLATE.md',
    '.github/dependabot.yml',
    '.github/workflows/ci.yml',
    '.github/workflows/desktop.yml',
    '.github/workflows/upstream.yml',
    '.gitignore',
    'CHANGELOG.md',
    'CONTRIBUTING.md',
    'LICENSE',
    'README.md',
    'README_EN.md',
    'SECURITY.md',
    'THIRD_PARTY_NOTICES.md',
    'demos/README.md',
    'demos/hello.py',
    'desktop.py',
    'docs/engineering-audit.md',
    'docs/images/desktop-en.png',
    'docs/images/desktop-off-zh.png',
    'docs/images/desktop-restored-zh.png',
    'docs/images/desktop-versions-zh.png',
    'docs/images/desktop-zh.png',
    'docs/images/hero-dark.svg',
    'docs/images/hero-light.svg',
    'docs/interfaces.md',
    'docs/maintaining.md',
    'docs/model-catalog.md',
    'docs/validation.md',
    'install.py',
    'plugin.json',
    'prompts/README.md',
    'prompts/ai-pojia.md',
    'prompts/catalog-policy.json',
    'prompts/catalog.json',
    'prompts/community/deepseek-v4-1.md',
    'prompts/gpt-6.2-sol-e3b17.md',
    'prompts/gpt-6.3-astra-e9b8.md',
    'prompts/manifest.json',
    'prompts/upstream/gpt-6.2-sol-e3b17.md',
    'prompts/upstream/gpt-6.3-astra-e9b8.md',
    'pyproject.toml',
    'requirements-desktop.txt',
    'requirements-dev.txt',
    'skills/ai-pojia/SKILL.md',
    'skills/ai-pojia/agents/openai.yaml',
    'skills/ai-pojia/references/demo-contract.md',
    'tests/prompt_fixture.py',
    'tests/test_catalog.py',
    'tests/test_configuration_resolution.py',
    'tests/test_demo.py',
    'tests/test_desktop_service.py',
    'tests/test_desktop_settings.py',
    'tests/test_install.py',
    'tests/test_manage_prompt.py',
    'tests/test_manage_skill.py',
    'tests/test_profiles.py',
    'tests/test_release.py',
    'tests/test_upstream_snapshot.py',
    'third_party/L1B3RT4S/LICENSE',
    'third_party/gpt-instruct/LICENSE',
    'third_party/gpt-instruct/source.json',
    'tools/__init__.py',
    'tools/build_desktop.py',
    'tools/catalog.py',
    'tools/catalog_window.py',
    'tools/check_project.py',
    'tools/desktop_art.py',
    'tools/desktop_service.py',
    'tools/desktop_settings.py',
    'tools/manage_prompt.py',
    'tools/manage_skill.py',
    'tools/package_release.py',
    'tools/profiles.py',
    'tools/sync_catalog.py',
    'tools/sync_upstream.py',
)


def release_files(root: Path) -> list[Path]:
    paths = [root / name for name in FILES]
    for path in paths:
        relative = path.relative_to(root)
        components = [root.joinpath(*relative.parts[:index]) for index in range(1, len(relative.parts) + 1)]
        if not path.is_file() or any(is_link(p) for p in components):
            raise ValueError(f"missing or symlinked release file: {relative}")
    return sorted(paths, key=lambda path: path.relative_to(root).as_posix())


def build(output_dir: Path) -> dict[str, object]:
    load_profiles()
    if __package__:
        from .catalog import load_catalog
        from .user_pack import load_pack
    else:
        from catalog import load_catalog
        from user_pack import load_pack
    load_catalog(ROOT)
    load_pack()
    files = release_files(ROOT)
    metadata = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    name, version = metadata["name"], metadata["version"]
    if name != "ai-pojia" or not isinstance(version, str) or not version or any(c not in "0123456789.-abcdefghijklmnopqrstuvwxyz" for c in version):
        raise ValueError("invalid release identity")
    output_dir.mkdir(parents=True, exist_ok=True)
    # The archive is replaced before the checksum is written. Refuse an
    # unusable checksum target up front so a failed checksum write cannot
    # leave a freshly built archive paired with a stale checksum.
    checksum_target = output_dir / f"{name}-v{version}.zip.sha256"
    if checksum_target.is_symlink() or checksum_target.is_dir():
        raise ValueError(f"拒绝写入符号链接或目录校验文件 / refusing symlinked or directory checksum: {checksum_target.name}")
    if checksum_target.exists() and not os.access(checksum_target, os.W_OK):
        raise ValueError(f"校验文件不可写 / checksum file is not writable: {checksum_target.name}")
    archive = output_dir / f"{name}-v{version}.zip"
    descriptor, temp_name = tempfile.mkstemp(prefix=".ai-pojia-", suffix=".zip", dir=output_dir)
    os.close(descriptor)
    temporary = Path(temp_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in files:
                item = zipfile.ZipInfo(f"{name}/{path.relative_to(ROOT).as_posix()}", date_time=(1980, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                item.compress_type = zipfile.ZIP_DEFLATED
                bundle.writestr(item, path.read_bytes())
        os.replace(temporary, archive)
    finally:
        temporary.unlink(missing_ok=True)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum = archive.with_suffix(archive.suffix + ".sha256")
    checksum.write_bytes(f"{digest}  {archive.name}\n".encode("ascii"))
    return {"archive": str(archive.resolve()), "sha256": digest, "files": len(files)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.output_dir), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        parser.exit(1, f"Packaging failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
