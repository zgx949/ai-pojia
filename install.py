#!/usr/bin/env python3
"""Install ai-pojia's instruction profile and Skill through their managed CLIs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Any, Optional


ROOT = Path(__file__).resolve().parent
COMPONENTS = ("prompt", "skill")
LABELS = {"prompt": "提示词", "skill": "Skill"}


def child_command(component: str, action: str, directory: Path, *, dry_run: bool = False,
                  version: Optional[str] = None, profile: Optional[str] = None) -> list[str]:
    command = [sys.executable, str(ROOT / "tools" / ("manage_" + component + ".py")), action]
    if component == "prompt":
        command.extend(["--codex-dir", str(directory)])
        if action == "install" and version is not None:
            command.extend(["--version", version])
        if action == "doctor" and profile is not None:
            command.extend(["--profile", profile])
    else:
        command.extend(["--skills-dir", str(directory)])
    command.append("--json")
    if dry_run and action != "doctor":
        command.append("--dry-run")
    return command


def invoke(component: str, action: str, directory: Path, *, dry_run: bool = False,
           version: Optional[str] = None, profile: Optional[str] = None) -> tuple[dict[str, Any], bool]:
    """Never echo a child traceback, raw stdout, stderr, or configuration contents."""
    try:
        completed = subprocess.run(
            child_command(component, action, directory, dry_run=dry_run, version=version, profile=profile),
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
    except (OSError, UnicodeError):
        return {"status": "error", "error": "无法运行{}管理工具，请检查 Python 和工具文件。".format(LABELS[component])}, False
    try:
        output = json.loads(completed.stdout)
        if not isinstance(output, dict) or not isinstance(output.get("status"), str):
            raise ValueError("invalid tool result")
    except (ValueError, UnicodeError):
        return {"status": "error", "error": "{}管理工具未返回有效 JSON；未输出工具原文。".format(LABELS[component]),
                "exit_code": completed.returncode}, False
    output["exit_code"] = completed.returncode
    valid = {"installed", "updated", "unchanged", "dry_run", "removed", "missing", "listed"}
    return output, completed.returncode == 0 and output["status"] in valid


def recovery_actions(targets: dict[str, Path], action: str, version: Optional[str]) -> list[dict[str, Any]]:
    base = [sys.executable, str(ROOT / "install.py"), "--codex-dir", str(targets["prompt"]),
            "--skills-dir", str(targets["skill"])]
    return [
        {"description": "先只读检查当前状态", "argv": base + ["--doctor"]},
        {"description": "处理冲突后继续{}".format("安装" if action == "install" else "卸载"),
         "argv": base + ["--" + action] + (["--version", version] if version else [])},
    ]


def skill_source_hashes() -> dict[str, str]:
    """Hash only packaged source files; child doctor already validates this tree."""
    source = ROOT / "skills" / "ai-pojia"
    hashes: dict[str, str] = {}
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise OSError("source link")
        if path.is_file():
            hashes[path.relative_to(source).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def execute(action: str, codex_dir: Path, dry_run: bool = False,
            version: Optional[str] = None, skills_dir: Optional[Path] = None,
            profile: Optional[str] = None) -> tuple[dict[str, Any], int]:
    targets = {"prompt": codex_dir, "skill": skills_dir or codex_dir / "skills"}
    output: dict[str, Any] = {
        "action": action, "codex_dir": str(codex_dir), "dry_run": dry_run,
        "components": {}, "completed_components": [], "changed_components": [],
        "model_tested": False,
    }
    if action == "list":
        data, success = invoke("prompt", "list", codex_dir)
        return data, 0 if success else 1
    if action in ("doctor", "verify"):
        okay = True
        for component in COMPONENTS:
            data, success = invoke(component, "doctor", targets[component], profile=profile)
            output["components"][component] = data
            okay = okay and success
        output["source_hashes"] = {"prompt_sha256": output["components"]["prompt"].get("source_sha256")}
        if output["components"]["skill"].get("exit_code") == 0:
            try:
                output["source_hashes"]["skill_files_sha256"] = skill_source_hashes()
            except OSError:
                okay = False
                output["error"] = "检查期间 Skill 源文件发生变化，请重新检查。"
        enabled = bool(output["components"]["prompt"].get("configured", output["components"]["prompt"].get("loaded", False)))
        skill_installed = output["components"]["skill"].get("status") == "installed"
        reference_matches = output["components"]["prompt"].get("effective_reference_matches")
        output.update(status="checked" if okay else "error", prompt_enabled=enabled, skill_installed=skill_installed,
                      effective_reference_matches=reference_matches, runtime_loaded=None,
                      message="只检查本地文件、配置与源文件摘要；未调用模型。")
        if action == "verify":
            stale = any(data.get("update_available") for data in output["components"].values())
            okay = okay and enabled and skill_installed and not stale and reference_matches is not False
            if profile is not None:
                okay = okay and reference_matches is True
            output.update(ok=okay, status="verified" if okay else "error",
                          message="本地组件与配置校验通过；会话加载状态待确认。" if okay else "校验未通过，请检查组件、profile 覆盖和可用更新。")
        return output, 0 if okay else 1

    if action == "install":
        preflight: dict[str, Any] = {}
        passed = True
        for component in COMPONENTS:
            data, success = invoke(component, action, targets[component], dry_run=True, version=version)
            preflight[component] = data
            passed = passed and success
        output["preflight"] = preflight
        if not passed:
            output.update(status="error", components=preflight, message="安装预检未通过，未执行安装写入。",
                          recovery_commands=recovery_actions(targets, action, version))
            return output, 1
        if dry_run:
            output.update(status="dry_run", components=preflight, message="预检通过；仅预览，未写入。")
            return output, 0

    # Uninstall intentionally closes the prompt before checking/removing the Skill.
    # An edited Skill must not keep an otherwise removable prompt enabled.
    for component in COMPONENTS:
        data, success = invoke(component, action, targets[component], dry_run=dry_run, version=version)
        output["components"][component] = data
        if not success:
            output.update(status="partial" if output["completed_components"] else "error",
                          failed_component=component, recovery_commands=recovery_actions(targets, action, version),
                          message="{}处理失败；已完成的组件保持当前状态，未自动回滚。".format(LABELS[component]))
            if action == "install" and "prompt" in output["completed_components"]:
                output["recovery_commands"].append({
                    "description": "如需关闭已加载提示词，恢复最初记录的指令字段（不会回到本次更新前的提示词版本）",
                    "argv": child_command("prompt", "uninstall", codex_dir),
                })
            return output, 1
        if not dry_run:
            output["completed_components"].append(component)
            if data["status"] in {"installed", "updated", "removed"}:
                output["changed_components"].append(component)
    if dry_run:
        output.update(status="dry_run", message="仅预览，未写入。")
    elif action == "uninstall":
        output.update(status="removed" if output["changed_components"] else "unchanged",
                      message="提示词已关闭，Skill 已卸载。")
    else:
        statuses = {data["status"] for data in output["components"].values()}
        output.update(status="unchanged" if statuses == {"unchanged"} else "updated" if "updated" in statuses else "installed",
                      message="提示词和 Skill 已安装。请重启 Codex 或新开会话。")
    return output, 0


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description="一键安装 AI破甲提示词与 Skill；默认执行安装。")
    actions = cli.add_mutually_exclusive_group()
    actions.add_argument("--install", "--apply", dest="action", action="store_const", const="install", help="安装或更新两项组件（默认）")
    actions.add_argument("--uninstall", "--reset", dest="action", action="store_const", const="uninstall", help="先关闭提示词，再卸载 Skill")
    actions.add_argument("--doctor", "--status", dest="action", action="store_const", const="doctor", help="只读检查安装状态与源文件摘要")
    actions.add_argument("--verify", dest="action", action="store_const", const="verify", help="校验清单和已安装的两个组件，缺失或过期时失败")
    actions.add_argument("--list-versions", dest="action", action="store_const", const="list", help="列出内置改写版及上游目标模型")
    cli.add_argument("--version", metavar="ID", help="选择提示词版本，省略时沿用已选版本，首次安装用上游默认版")
    cli.set_defaults(action="install")
    cli.add_argument("--codex-dir", default=os.environ.get("CODEX_HOME") or None, help="Codex 目录（默认 CODEX_HOME 或 ~/.codex）")
    cli.add_argument("--skills-dir", help="指定 Skill 的父目录，默认随 --codex-dir 或采用用户 Skill 目录")
    cli.add_argument("--profile", help="用于 --doctor/--verify 的命名 profile，只读解析配置")
    cli.add_argument("--dry-run", action="store_true", help="仅预览，零写入")
    cli.add_argument("--json", action="store_true", help="输出 JSON，供脚本与测试读取")
    return cli


def main(argv: Optional[list[str]] = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] == ["catalog"]:
        from tools.catalog import main as catalog_main
        return catalog_main(arguments[1:])
    if arguments[:1] == ["updates"]:
        from tools.updates import main as updates_main
        return updates_main(arguments[1:])
    if arguments[:1] == ["clients"]:
        from tools.clients import main as clients_main
        return clients_main(arguments[1:])
    sys.stdout.reconfigure(errors="backslashreplace")
    cli = parser()
    args = cli.parse_args(argv)
    if args.version is not None and args.action != "install":
        cli.error("--version 只能用于安装或预览安装")
    if args.dry_run and args.action not in ("install", "uninstall"):
        cli.error("--dry-run 只能用于安装或卸载")
    if args.profile is not None and args.action not in ("doctor", "verify"):
        cli.error("--profile 只能用于 --doctor 或 --verify")
    codex_dir = Path(args.codex_dir).expanduser().absolute() if args.codex_dir else Path.home() / ".codex"
    skills_dir = None
    if args.skills_dir:
        skills_dir = Path(args.skills_dir).expanduser().absolute()
    elif not args.codex_dir and args.action != "list":
        sys.dont_write_bytecode = True
        from tools.manage_skill import default_skills_dir
        skills_dir = default_skills_dir()
    output, code = execute(args.action, codex_dir, args.dry_run, args.version, skills_dir, args.profile)
    if args.json:
        print(json.dumps(output, sort_keys=True))
    elif args.action == "list":
        if code:
            print(output["error"])
        else:
            print("版本 ID (* 默认)               上游目标模型")
            for item in output["releases"]:
                marker = "*" if item["id"] == output["default_version"] else " "
                print(f"{marker} {item['id']:<28} {', '.join(item['target_models'])}")
    else:
        print(output["message"])
        for component, data in output["components"].items():
            print("{}：{}".format(LABELS[component], data.get("error", data.get("message", data["status"]))))
            location = data.get("destination") or data.get("profile")
            if location:
                print("  " + location)
        prompt = output["components"].get("prompt", {})
        if "version" in prompt:
            print(f"提示词版本：{prompt['version']}（已校验 {prompt['verified_versions']} 个内置版本）")
        for warning in prompt.get("warnings", []):
            print("提示：" + warning)
        if args.action in ("doctor", "verify"):
            print("提示词启用：{}；Skill 已安装：{}。".format("是" if output["prompt_enabled"] else "否", "是" if output["skill_installed"] else "否"))
            for component in COMPONENTS:
                if output["components"][component].get("update_available"):
                    print("{}：检测到可用更新，重新运行 python3 install.py 更新。".format(LABELS[component]))
            print("源文件摘要：" + json.dumps(output["source_hashes"], ensure_ascii=False, sort_keys=True))
        if code:
            for recovery in output.get("recovery_commands", []):
                print(recovery["description"] + "：")
                print(subprocess.list2cmdline(recovery["argv"]) if os.name == "nt" else shlex.join(recovery["argv"]))
    return code


def option_value(arguments: list[str], flag: str) -> Optional[str]:
    value = None
    for index, item in enumerate(arguments):
        if item == flag and index + 1 < len(arguments):
            value = arguments[index + 1]
        elif item.startswith(flag + "="):
            value = item[len(flag) + 1:]
    return value


def cli_main(argv: Optional[list[str]] = None) -> int:
    """Report an unresolvable home directory as a controlled error instead of a traceback."""
    try:
        return main(argv)
    except RuntimeError:
        arguments = list(sys.argv[1:] if argv is None else argv)
        action = "uninstall" if "--uninstall" in arguments else "doctor" if "--doctor" in arguments else "install"
        directory = option_value(arguments, "--codex-dir")
        if directory is None:
            directory = os.environ.get("CODEX_HOME") or "~/.codex"
        output = {
            "action": action, "codex_dir": directory, "dry_run": "--dry-run" in arguments,
            "components": {}, "completed_components": [], "changed_components": [],
            "model_tested": False, "status": "error",
            "message": "无法展开 Codex 目录（无法确定主目录）: {}".format(directory),
        }
        if "--json" in arguments:
            print(json.dumps(output, ensure_ascii=False, sort_keys=True))
        else:
            print(output["message"])
        return 1


if __name__ == "__main__":
    raise SystemExit(cli_main())
