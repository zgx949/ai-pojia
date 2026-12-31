"""In-process desktop switch using the same managers as the command line."""

from __future__ import annotations

from functools import partial
import os
from pathlib import Path
from typing import Callable, Optional

if __package__:
    from . import manage_prompt, manage_skill
    from .profiles import BASE_VERSION
else:
    import manage_prompt, manage_skill
    from profiles import BASE_VERSION


class DesktopError(Exception):
    """An operation failed. The message is safe to display in the GUI."""


def _message(error: Exception) -> str:
    if isinstance(error, (manage_prompt.PromptError, manage_skill.InstallError)):
        return str(error)
    if isinstance(error, PermissionError):
        return "无法访问文件，请检查目录权限或文件是否被占用。"
    if isinstance(error, OSError):
        return "读写文件失败，请检查目标目录、磁盘空间和访问权限。"
    if isinstance(error, UnicodeError):
        return "文件编码无效，请检查 config.toml 和安装文件是否为 UTF-8。"
    if isinstance(error, ValueError):
        return "无法校验内置提示词，请检查安装包是否完整。"
    # Never forward raw exceptions that could include configuration values.
    return "操作遇到意外错误，请刷新状态后重试。"


def _inspect(doctor: Callable, directory: Path) -> dict:
    try:
        return doctor(directory)
    except Exception as error:
        return {"status": "error", "error": _message(error)}


def _resolve_directory(value: object, label: str) -> Path:
    """Require an absolute, resolvable directory instead of silently using cwd."""
    text = str(value)
    if not text.strip():
        raise DesktopError(f"{label}目录为空，请检查目录设置。")
    if text.startswith("~") and text != "~" and not text.startswith(("~/", "~\\")):
        raise DesktopError(f"{label}目录请使用当前用户的 ~ 或绝对路径。")
    try:
        path = Path(text).expanduser()
    except RuntimeError as error:
        raise DesktopError(f"{label}目录的 ~ 用户无法展开，请检查目录设置。") from None
    if not path.is_absolute():
        raise DesktopError(f"{label}目录必须是绝对路径或可展开的 ~ 路径，请检查目录设置。")
    return path.absolute()


class DesktopService:
    def __init__(self, codex_dir: Optional[Path] = None, skills_dir: Optional[Path] = None):
        env = os.environ.get("CODEX_HOME") or ""
        blank_env = not env.strip()
        if codex_dir is None:
            root = Path.home() / ".codex" if blank_env else env
            self.codex_dir = _resolve_directory(root, "CODEX_HOME ")
        else:
            self.codex_dir = _resolve_directory(codex_dir, "Codex ")
        if skills_dir is None:
            if codex_dir is not None:
                skills_dir = self.codex_dir / "skills"
            elif blank_env:
                # A blank CODEX_HOME must not redirect the CLI's legacy-layout
                # detection into a relative whitespace-named directory.
                legacy = Path.home() / ".codex" / "skills"
                skills_dir = (legacy if os.path.lexists(legacy / manage_skill.SKILL_NAME)
                              else Path.home() / ".agents" / "skills")
            else:
                skills_dir = manage_skill.default_skills_dir()
        self.skills_dir = _resolve_directory(skills_dir, "Skill ")

    def status(self) -> dict:
        prompt = _inspect(manage_prompt.doctor, self.codex_dir)
        skill = _inspect(manage_skill.doctor, self.skills_dir)
        states = {prompt["status"], skill["status"]}
        if states == {"installed"}:
            state = "attention" if prompt.get("effective_reference_matches") is False else "on"
        elif states == {"missing"}:
            state = "off"
        elif states == {"installed", "missing"}:
            state = "partial"
        else:
            state = "conflict"
        return {
            "prompt": prompt, "skill": skill, "state": state,
            "version": prompt.get("version", BASE_VERSION),
            "update_available": bool(prompt.get("update_available") or skill.get("update_available")),
        }

    def enable(self, version: str) -> dict:
        if not isinstance(version, str) or not version:
            raise DesktopError("请先选择一个提示词版本。")
        return self._apply(
            partial(manage_prompt.install, self.codex_dir, version=version),
            partial(manage_skill.install, self.skills_dir),
        )

    def disable(self) -> dict:
        # The manager can still restore a missing managed prompt. A doctor
        # conflict alone must not hide this recovery path.
        return self._apply(
            partial(manage_prompt.uninstall, self.codex_dir),
            partial(manage_skill.uninstall, self.skills_dir),
        )

    def _apply(self, prompt_action: Callable, skill_action: Callable) -> dict:
        try:
            prompt_action(dry_run=True)
            skill_action(dry_run=True)
            result = prompt_action(dry_run=False, on_change=partial(self._finish_change, skill_action))
            if result["status"] in ("unchanged", "missing"):
                # No prompt write means the callback did not run.
                skill_action(dry_run=False)
        except DesktopError:
            raise
        except Exception as error:
            raise DesktopError(_message(error)) from None
        return self.status()

    def _finish_change(self, skill_action: Callable, before: manage_prompt.Snapshot,
                       after: manage_prompt.Snapshot) -> None:
        # Called under the prompt manager's lock. Never reacquire it here.
        if manage_prompt.snapshot(self.codex_dir) != after:
            raise DesktopError("操作期间配置发生变化，已保留备份，请刷新状态。")
        try:
            skill_action(dry_run=False)
        except Exception as error:
            try:
                # Roll back only if the current files still match the exact
                # bytes written by this operation, including during upgrades.
                manage_prompt.apply_transaction(self.codex_dir, after, before)
            except Exception:
                raise DesktopError(
                    "Skill 操作失败，提示词无法安全回滚。已保留备份，请刷新并检查配置。"
                ) from None
            raise DesktopError(f"Skill 操作失败，已恢复操作前的提示词和配置。{_message(error)}") from None
