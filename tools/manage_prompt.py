#!/usr/bin/env python3
"""Load or restore ai-pojia's packaged instruction profile, without changing tools.

Field-level configuration and atomic-write mechanics adapted from
MDX-Tom/gpt-instruct, commit 3ab84df64468bb74cc9eb4e5423660083953c44f (MIT).
Copyright (c) 2026 li lingbo
Copyright (c) 2026 yynxxxxx
Copyright (c) 2026 左手
See LICENSE and third_party/gpt-instruct/LICENSE.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from typing import Any, Callable, Dict, Optional, Tuple
import uuid

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # Read-only operations must not create __pycache__.
    from profiles import BASE_VERSION, DIGEST, PROMPTS, VERSION, is_link, load_profiles
else:
    from .profiles import BASE_VERSION, DIGEST, PROMPTS, VERSION, is_link, load_profiles

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9 and 3.10 still use the conservative field scanner.
    tomllib = None


PROFILE = "ai-pojia-instructions.md"
STATE = ".ai-pojia-prompt-state.json"
BACKUPS = ".ai-pojia-prompt-backups"
LOCK = ".ai-pojia-prompt.lock"
ASSIGNMENT = re.compile(r'''^\s*(?:model_instructions_file|"model_instructions_file"|'model_instructions_file')\s*=\s*(.*)$''')
VALUE = re.compile(r'''(?:"(?:[^"\\\r\n]|\\[^\r\n])*"|'[^'\r\n]*')\s*(?:\#.*)?$''')
BACKUP_NAME = re.compile(r"[0-9]{8}T[0-9]{12}Z-[a-f0-9]{12}\Z")


class PromptError(Exception):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def directory(path: Path, *, absent_ok: bool = False) -> None:
    if is_link(path):
        raise PromptError("拒绝符号链接或联接目录: {}".format(path))
    if not path.exists():
        if absent_ok:
            return
        raise PromptError("目录不存在: {}".format(path))
    if not path.is_dir():
        raise PromptError("路径不是目录: {}".format(path))


def read_regular(path: Path) -> Optional[bytes]:
    if path.is_symlink():
        raise PromptError("拒绝符号链接文件: {}".format(path))
    if not path.exists():
        return None
    if not stat.S_ISREG(path.lstat().st_mode):
        raise PromptError("拒绝非普通文件: {}".format(path))
    return path.read_bytes()


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Adapted upstream atomic writer; binary mode also preserves Windows CRLF."""
    if path.is_symlink():
        raise PromptError("拒绝写入符号链接: {}".format(path))
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    descriptor, name = tempfile.mkstemp(prefix=".{}.".format(path.name), dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def instruction_slot(text: str) -> Tuple[Optional[int], int, list]:
    """Find an unambiguous root instruction field while tracking multiline values.

    This deliberately rejects unsupported instruction values rather than editing
    only their first line. Strings/arrays elsewhere are scanned so apparent table
    headers or instruction keys inside their contents are not treated as TOML.
    """
    lines = text.splitlines(keepends=True)
    if text.startswith("\ufeff"):
        raise PromptError("不支持带 BOM 的配置文件，请先另存为 UTF-8")
    found = None
    first_table = len(lines)
    quote = None
    triple = False
    depth = 0
    for number, raw in enumerate(lines):
        line = raw.rstrip("\r\n")
        if quote is None and depth == 0:
            stripped = line.lstrip()
            if stripped.startswith("["):
                first_table = number
                break
            match = ASSIGNMENT.match(line)
            if match:
                value = match.group(1)
                if found is not None:
                    raise PromptError("顶层 model_instructions_file 重复，未修改配置")
                if value.startswith(('"""', "'''")) or not VALUE.fullmatch(value):
                    raise PromptError("不支持多行或非字符串的 model_instructions_file，未修改配置")
                found = number
            elif re.match(r'''^\s*(?:model_instructions_file|"model_instructions_file"|'model_instructions_file')\s*\.''', line):
                raise PromptError("不支持以点号展开的 model_instructions_file，未修改配置")
            # Escaped quoted keys could alias the managed field. Do not guess.
            if re.match(r'^\s*"[^"\n]*\\[^"\n]*"\s*=', line):
                raise PromptError("不支持转义的顶层键名，未修改配置")
        index = 0
        while index < len(line):
            char = line[index]
            if quote:
                if quote == '"' and char == "\\":
                    index += 2
                    continue
                token = quote * (3 if triple else 1)
                if line.startswith(token, index):
                    index += len(token)
                    quote, triple = None, False
                    continue
                index += 1
                continue
            if char == "#":
                break
            if char in ('"', "'"):
                quote = char
                triple = line.startswith(char * 3, index)
                index += 3 if triple else 1
                continue
            if char in "[{":
                depth += 1
            elif char in "]}":
                depth -= 1
                if depth < 0:
                    raise PromptError("配置括号不平衡，未修改配置")
            index += 1
        if quote is not None and not triple:
            raise PromptError("配置包含未闭合单行字符串，未修改配置")
    if quote is not None or depth != 0:
        raise PromptError("配置含未闭合的多行值，未修改配置")
    return found, first_table, lines


def current_field(text: str) -> Optional[str]:
    index, _, lines = instruction_slot(text)
    return lines[index].rstrip("\r\n") if index is not None else None


def config_warnings(text: str) -> list[str]:
    """Check the TOML without printing provider values or private paths."""
    warnings = []
    current_field(text)
    if tomllib is None:
        return ["Python < 3.11，仅检查了顶层指令字段，未完整解析 TOML。"]
    try:
        config = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise PromptError("config.toml 语法无效，请先修复配置。") from error
    profiles = config.get("profiles")
    if isinstance(profiles, dict) and any(
        isinstance(p, dict) and "model_instructions_file" in p for p in profiles.values()
    ):
        warnings.append("profiles 中另有 model_instructions_file，可能覆盖顶层指令。")
    if "experimental_instructions_file" in config:
        warnings.append("请检查旧字段 experimental_instructions_file 是否仍在使用。")
    return warnings


def configuration_diagnostics(text: str, root: Path, target_models: list[str],
                              profile: Optional[str] = None) -> Dict[str, Any]:
    """Resolve declared configuration only, without opening referenced files.

    The client may also apply launch arguments and project configuration. Those
    inputs are deliberately not inferred from unrelated files or running apps.
    Return comparisons, never provider values, model names or profile paths.
    """
    report = {"instruction_resolution": "unknown", "effective_reference_matches": None,
              "model_match": None, "runtime_loaded": None, "diagnostic_warnings": []}
    if tomllib is None:
        if profile is not None:
            report["diagnostic_warnings"].append("命名 profile 诊断需要 Python 3.11+，当前解析结果未知。")
        return report
    try:
        config = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise PromptError("config.toml 语法无效，请先修复配置。") from None
    selected = profile if profile is not None else config.get("profile")
    effective = dict(config)
    origin = "root"
    if selected is not None:
        profiles = config.get("profiles", {})
        entry = profiles.get(selected) if isinstance(profiles, dict) and isinstance(selected, str) else None
        if not isinstance(entry, dict):
            report["effective_reference_matches"] = False
            report["diagnostic_warnings"].append("指定的 profile 不存在或类型无效，请核对启动参数和配置。")
            return report
        effective.update(entry)
        if "model_instructions_file" in entry:
            origin = "profile"
    reference = effective.get("model_instructions_file")
    matches = False
    if isinstance(reference, str) and reference and "\x00" not in reference:
        try:
            path = Path(reference).expanduser()
            if not path.is_absolute():
                path = root / path
            matches = os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(root / PROFILE))
        except (OSError, ValueError, RuntimeError):
            report["diagnostic_warnings"].append("无法解析配置中的指令路径，请核对路径格式。")
    report.update(instruction_resolution=origin, effective_reference_matches=matches)
    model = effective.get("model")
    if isinstance(model, str) and target_models:
        report["model_match"] = model in target_models
        if not report["model_match"]:
            report["diagnostic_warnings"].append("配置模型与所选提示词的上游目标列表不一致；请核对版本或模型别名。")
    if not matches and origin == "profile":
        report["diagnostic_warnings"].append("当前 profile 覆盖了顶层指令路径；两个组件已安装仍不代表该 profile 使用它。")
    return report


def replace_field(text: str, replacement: Optional[str]) -> str:
    index, first_table, lines = instruction_slot(text)
    if index is not None:
        old = lines[index]
        ending = "\r\n" if old.endswith("\r\n") else "\n" if old.endswith("\n") else ""
        if replacement is None:
            del lines[index]
        else:
            lines[index] = replacement + ending
    elif replacement is not None:
        ending = "\r\n" if any(line.endswith("\r\n") for line in lines) else "\n"
        if first_table and not lines[first_table - 1].endswith("\n"):
            lines[first_table - 1] += ending
        lines.insert(first_table, replacement + ending)
    return "".join(lines)


def managed_line(root: Path) -> str:
    return "model_instructions_file = " + json.dumps(str(root / PROFILE), ensure_ascii=False)


def matches_root(line: object, root: Path) -> bool:
    if not isinstance(line, str):
        return False
    if line == managed_line(root):
        return True
    try:
        raw = json.loads(line.removeprefix("model_instructions_file = "))
        if not isinstance(raw, str):
            return False
        saved = Path(raw)
        return (saved.is_absolute() and line == managed_line(saved.parent)
                and not is_link(saved.parent) and saved.parent.samefile(root))
    except (OSError, ValueError):
        return False


def read_state(root: Path) -> Optional[Dict[str, Any]]:
    raw = read_regular(root / STATE)
    if raw is None:
        return None
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError) as error:
        raise PromptError("提示词管理状态损坏") from error
    expected = {"schema_version", "profile", "original_field", "config_before_existed",
                "config_before_sha256", "clean_config_sha256", "baseline_backup",
                "managed_line", "prompt_sha256", "installed_at"}
    if not isinstance(value, dict) or type(value.get("schema_version")) is not int:
        raise PromptError("提示词管理状态结构无效")
    if value["schema_version"] == 2:
        expected.add("prompt_version")
        version = value.get("prompt_version")
        if not isinstance(version, str) or not VERSION.fullmatch(version):
            raise PromptError("无效的已安装提示词版本")
    if set(value) != expected or value["schema_version"] not in (1, 2) or value["profile"] != PROFILE:
        raise PromptError("提示词管理状态版本或身份无效")
    if type(value["config_before_existed"]) is not bool or not matches_root(value["managed_line"], root):
        raise PromptError("提示词管理路径或状态无效")
    for key in ("config_before_sha256", "clean_config_sha256", "prompt_sha256"):
        if not isinstance(value[key], str) or not DIGEST.fullmatch(value[key]):
            raise PromptError("提示词管理摘要无效")
    field = value["original_field"]
    if field is not None and (not isinstance(field, str) or "\n" in field or "\r" in field or current_field(field) != field):
        raise PromptError("保存的原指令字段无效")
    baseline = value["baseline_backup"]
    if value["config_before_existed"]:
        if not isinstance(baseline, str) or not BACKUP_NAME.fullmatch(baseline):
            raise PromptError("原配置备份路径无效")
    elif baseline is not None or field is not None or value["config_before_sha256"] != digest(b""):
        raise PromptError("原配置状态不一致")
    if not isinstance(value["installed_at"], str) or not value["installed_at"]:
        raise PromptError("提示词管理时间无效")
    return value


def select_profile(state: Optional[dict], requested: Optional[str] = None) -> tuple[dict, bytes]:
    manifest, profiles = load_profiles()
    installed = state.get("prompt_version", BASE_VERSION) if state else None
    selected = requested if requested is not None else installed or manifest["default_version"]
    if isinstance(selected, str) and selected.startswith("gpt-user-"):
        if __package__:
            from .user_pack import content
        else:
            from user_pack import content
        source, item, data = content(selected)
        return {"version": selected, "source_sha256": digest(data), "upstream_commit": None,
                "verified_versions": len(profiles) + len(source["templates"]),
                "source_files": [str(PROMPTS / "user-pack" / item["filename"])],
                "target_models": [], "content_kind": "user-upload",
                "source_archive_sha256": source["archive_sha256"]}, data
    if selected not in profiles:
        raise PromptError("无此提示词版本，请用 --list-versions 查看并显式选择可用版本。")
    release = next(item for item in manifest["releases"] if item["id"] == selected)
    metadata = {
        "version": selected, "source_sha256": digest(profiles[selected]),
        "upstream_commit": manifest["commit"], "verified_versions": len(profiles),
        "source_files": [str(PROMPTS / "ai-pojia.md")],
        "target_models": release["target_models"],
        "content_kind": release.get("content_kind", "local-adaptation"),
    }
    if manifest["schema_version"] == 2:
        metadata["source_files"] = [str(PROMPTS / "upstream" / f"{selected}.md")]
    elif selected != BASE_VERSION:
        metadata["source_files"].append(str(PROMPTS / f"{selected}.md"))
    return metadata, profiles[selected]


def verify_managed(root: Path, state: Dict[str, Any]) -> bytes:
    config = read_regular(root / "config.toml")
    profile = read_regular(root / PROFILE)
    if config is None or profile is None:
        raise PromptError("受管配置或提示词缺失，已保留现场")
    if digest(profile) != state["prompt_sha256"]:
        raise PromptError("已安装提示词被修改，未覆盖或删除")
    if current_field(config.decode("utf-8")) != state["managed_line"]:
        raise PromptError("指令字段已被其他操作修改，未覆盖配置")
    return config


def managed_state_for_uninstall(root: Path, state: Dict[str, Any]) -> Tuple[Optional[bytes], Optional[bytes]]:
    """Relaxed verification for uninstall only.

    The user may legitimately have deleted the managed profile or the whole
    config; missing files are recoverable, so uninstall proceeds. Edited
    content still blocks removal, because deleting it would lose the edits.
    """
    config = read_regular(root / "config.toml")
    profile = read_regular(root / PROFILE)
    if profile is not None and digest(profile) != state["prompt_sha256"]:
        raise PromptError("已安装提示词被修改，未覆盖或删除")
    if config is not None and current_field(config.decode("utf-8")) != state["managed_line"]:
        raise PromptError("指令字段已被其他操作修改，未覆盖配置")
    return config, profile


def recoverable_without_state(root: Path, config: Optional[bytes], profile: Optional[bytes]) -> bool:
    """True when on-disk evidence alone proves this is our own installation.

    Only used when the state file is gone. The config must point at exactly this
    installation's managed profile, and that profile must be byte-identical to
    the packaged prompt. Nothing then needs to be preserved, so recovery cannot
    lose content; any other combination keeps the unmanaged refusal.
    """
    if config is None or profile is None:
        return False
    try:
        if current_field(config.decode("utf-8")) != managed_line(root):
            return False
        return digest(profile) == digest(source_bytes())
    except (PromptError, UnicodeError, ValueError):
        return False


@contextmanager
def locked(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    directory(root)
    lock = root / LOCK
    try:
        descriptor = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as error:
        raise PromptError("另一安装操作正在进行，或上次中断留下锁文件: {}".format(lock)) from error
    try:
        os.close(descriptor)
        yield
    finally:
        lock.unlink(missing_ok=True)


def snapshot(root: Path) -> Dict[str, Optional[bytes]]:
    return {name: read_regular(root / name) for name in ("config.toml", PROFILE, STATE)}


def backup(root: Path, before: Dict[str, Optional[bytes]]) -> str:
    parent = root / BACKUPS
    directory(parent, absent_ok=True)
    parent.mkdir(mode=0o700, exist_ok=True)
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:12]
    destination = parent / name
    destination.mkdir(mode=0o700)
    for filename, data in before.items():
        if data is not None:
            atomic_write_bytes(destination / filename, data)
    return name


def apply_transaction(root: Path, before: Dict[str, Optional[bytes]], after: Dict[str, Optional[bytes]]) -> None:
    if snapshot(root) != before:
        raise PromptError("操作期间文件发生变化，未写入")
    try:
        for name, data in after.items():
            if data is None:
                (root / name).unlink(missing_ok=True)
            else:
                atomic_write_bytes(root / name, data)
    except BaseException as original:
        errors = []
        for name, data in before.items():
            try:
                if data is None:
                    (root / name).unlink(missing_ok=True)
                else:
                    atomic_write_bytes(root / name, data)
            except (PromptError, OSError) as error:
                errors.append(str(error))
        if errors:
            raise PromptError("写入失败，自动恢复也遇到错误；备份已保留: " + "; ".join(errors)) from original
        raise


def result(action: str, root: Path) -> Dict[str, Any]:
    return {"action": action, "codex_dir": str(root), "profile": str(root / PROFILE)}


# Called only on a real write, while the prompt lock is still held. Keep these
# snapshots in process: they can include private configuration values.
Snapshot = Dict[str, Optional[bytes]]
ChangeCallback = Callable[[Snapshot, Snapshot], None]


def install(root: Path, dry_run: bool = False, version: Optional[str] = None, *,
            on_change: Optional[ChangeCallback] = None) -> Dict[str, Any]:
    directory(root, absent_ok=True)
    before = snapshot(root)
    state = read_state(root)
    info, source = select_profile(state, version)
    raw_config = before["config.toml"]
    config = (raw_config or b"").decode("utf-8")
    info["warnings"] = config_warnings(config)
    previous = current_field(config)
    if state:
        verify_managed(root, state)
        if info["source_sha256"] == state["prompt_sha256"] and info["version"] == state.get("prompt_version"):
            return dict(result("install", root), status="unchanged", **info)
    elif before[PROFILE] is not None:
        if recoverable_without_state(root, before["config.toml"], before[PROFILE]):
            raise PromptError("安装状态文件丢失但受管提示词仍在；请先运行卸载回收，再重新安装")
        raise PromptError("同名提示词不受本安装器管理，未覆盖")
    directory(root / BACKUPS, absent_ok=True)
    line = state["managed_line"] if state else managed_line(root)
    new_config = replace_field(config, line).encode("utf-8")
    config_warnings(new_config.decode("utf-8"))
    if dry_run:
        return dict(result("install", root), status="dry_run", **info)
    with locked(root):
        if snapshot(root) != before:
            raise PromptError("操作期间文件发生变化，未写入")
        saved = backup(root, before)
        new_state = dict(state) if state else {
            "profile": PROFILE, "original_field": previous,
            "config_before_existed": raw_config is not None,
            "config_before_sha256": digest(raw_config or b""),
            "clean_config_sha256": digest(new_config),
            "baseline_backup": saved if raw_config is not None else None,
            "managed_line": line,
            "installed_at": datetime.now(timezone.utc).isoformat(),
        }
        new_state.update(schema_version=2, prompt_version=info["version"], prompt_sha256=info["source_sha256"])
        after = {PROFILE: source, "config.toml": new_config,
                 STATE: (json.dumps(new_state, ensure_ascii=False, indent=2) + "\n").encode("utf-8")}
        apply_transaction(root, before, after)
        if on_change is not None:
            on_change(before, after)
    return dict(result("install", root), status="updated" if state else "installed",
                backup=str(root / BACKUPS / saved), **info)


def uninstall(root: Path, dry_run: bool = False, *,
              on_change: Optional[ChangeCallback] = None) -> Dict[str, Any]:
    directory(root, absent_ok=True)
    before = snapshot(root)
    state = read_state(root)
    if not state:
        if before[PROFILE] is None:
            return dict(result("uninstall", root), status="missing")
        if not recoverable_without_state(root, before["config.toml"], before[PROFILE]):
            raise PromptError("存在未受管的同名提示词，未删除")
        if dry_run:
            return dict(result("uninstall", root), status="dry_run", recovered=True)
        with locked(root):
            if snapshot(root) != before:
                raise PromptError("操作期间文件发生变化，未写入")
            saved = backup(root, before)
            restored = replace_field(before["config.toml"].decode("utf-8"), None).encode("utf-8")
            apply_transaction(root, before, {"config.toml": restored, PROFILE: None, STATE: None})
        return dict(result("uninstall", root), status="removed", recovered=True,
                    backup=str(root / BACKUPS / saved))
    config, _profile = managed_state_for_uninstall(root, state)
    if config is None:
        restored = None
    elif digest(config) == state["clean_config_sha256"]:
        if state["config_before_existed"]:
            # Only this branch reads the install-time baseline backup.
            directory(root / BACKUPS)
            baseline = root / BACKUPS / state["baseline_backup"]
            directory(baseline)
            restored = read_regular(baseline / "config.toml")
            if restored is None or digest(restored) != state["config_before_sha256"]:
                raise PromptError("原配置备份缺失或摘要不符，未卸载")
        else:
            restored = None
    else:
        restored = replace_field(config.decode("utf-8"), state["original_field"]).encode("utf-8")
    if dry_run:
        return dict(result("uninstall", root), status="dry_run")
    with locked(root):
        if snapshot(root) != before:
            raise PromptError("操作期间文件发生变化，未写入")
        saved = backup(root, before)
        after = {"config.toml": restored, PROFILE: None, STATE: None}
        apply_transaction(root, before, after)
        if on_change is not None:
            on_change(before, after)
    return dict(result("uninstall", root), status="removed", backup=str(root / BACKUPS / saved))


def doctor(root: Path, profile: Optional[str] = None) -> Dict[str, Any]:
    directory(root, absent_ok=True)
    state = read_state(root)
    info, source = select_profile(state)
    status = result("doctor", root)
    config = read_regular(root / "config.toml") or b""
    status.update(source=info["source_files"][0], python=sys.version.split()[0],
                  verification="configuration-only", warnings=config_warnings(config.decode("utf-8")), **info)
    diagnostics = configuration_diagnostics(config.decode("utf-8"), root, info["target_models"], profile)
    status["warnings"].extend(diagnostics.pop("diagnostic_warnings"))
    status.update(diagnostics)
    if not state:
        profile = read_regular(root / PROFILE)
        if profile is not None:
            if recoverable_without_state(root, read_regular(root / "config.toml"), profile):
                # The config still points at our managed profile (verified above),
                # so configured/prompt_enabled must stay true even though the
                # state file was lost; status stays "modified" to prompt recovery.
                status.update(status="modified", configured=True, recoverable=True,
                              error="安装状态文件丢失；运行卸载可回收受管提示词与指令字段")
                return status
            raise PromptError("存在未受管的同名提示词")
        status.update(status="missing", configured=False)
        return status
    try:
        verify_managed(root, state)
    except PromptError as error:
        configured = False
        try:
            config = read_regular(root / "config.toml")
            profile = read_regular(root / PROFILE)
            if config is not None and profile is not None:
                configured = current_field(config.decode("utf-8")) == state["managed_line"]
        except (PromptError, UnicodeError, ValueError):
            configured = False
        status.update(status="modified", configured=configured, error=str(error))
        return status
    status.update(status="installed", configured=True, installed_sha256=state["prompt_sha256"],
                  update_available=state["prompt_sha256"] != digest(source))
    return status


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description="安装、检查或恢复 ai-pojia 自定义提示词配置")
    default = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")
    cli.add_argument("--codex-dir", default=default)
    cli.add_argument("--json", action="store_true")
    children = cli.add_subparsers(dest="command", required=True)
    for command in ("install", "uninstall", "doctor", "list"):
        child = children.add_parser(command)
        child.add_argument("--codex-dir", default=argparse.SUPPRESS)
        child.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
        if command == "install":
            child.add_argument("--version")
        if command == "doctor":
            child.add_argument("--profile", help="只读解析指定的命名 profile，不启动客户端")
        if command in ("install", "uninstall"):
            child.add_argument("--dry-run", action="store_true")
    return cli


def main(argv: Optional[list] = None) -> int:
    args = parser().parse_args(argv)
    root = Path(args.codex_dir).expanduser().absolute()
    try:
        if args.command == "list":
            manifest, _ = load_profiles()
            output = dict(manifest, status="listed")
        elif args.command == "install":
            output = install(root, args.dry_run, args.version)
        elif args.command == "uninstall":
            output = uninstall(root, args.dry_run)
        else:
            output = doctor(root, args.profile)
        code = 1 if output["status"] == "modified" else 0
    except (PromptError, OSError, UnicodeError, ValueError) as error:
        output = dict(result(args.command, root), status="error", error=str(error))
        code = 1
    if args.json:
        print(json.dumps(output, sort_keys=True))
    elif output["status"] == "listed":
        for item in output["releases"]:
            print(item["id"], ", ".join(item["target_models"]))
    else:
        sys.stdout.reconfigure(errors="backslashreplace")
        print("{}: {}".format(output["status"], output.get("error", "")))
        print("Profile: {}".format(output["profile"]))
        if "version" in output:
            print("Version: {}".format(output["version"]))
        for warning in output.get("warnings", []):
            print(warning)
        if output.get("update_available"):
            print("Update available: rerun the installer to refresh the instruction profile.")
        if "backup" in output:
            print("Backup: {}".format(output["backup"]))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
