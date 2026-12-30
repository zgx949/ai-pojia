"""Remember only explicit desktop choices, never the enabled/disabled state."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import locale
import os
import re
from pathlib import Path
import sys

from .manage_prompt import atomic_write_bytes
from .profiles import is_link, VERSION


def _config_base(env_name: str, default: Path) -> Path:
    """Ignore blank or relative base directories so settings never land in cwd."""
    value = os.getenv(env_name)
    if value and value.strip():
        if value.startswith("~") and value != "~" and not value.startswith(("~/", "~\\")):
            return default
        try:
            base = Path(value).expanduser()
        except RuntimeError:
            return default
        if base.is_absolute():
            return base
    return default


def settings_file() -> Path:
    if sys.platform == "win32":
        base = _config_base("LOCALAPPDATA", Path.home() / "AppData/Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = _config_base("XDG_CONFIG_HOME", Path.home() / ".config")
    return base / "ai-pojia" / "desktop.json"


def system_language() -> str:
    try:
        lang = locale.getlocale()[0] or ""
    except (ValueError, locale.Error):
        lang = ""
    return "zh" if lang.lower().startswith(("zh", "chinese")) else "en"


@dataclass
class Preferences:
    language: str
    version: str = ""
    codex: str = ""
    skills: str = ""
    check_updates: bool = True
    client: str = "codex"
    client_directories: dict = field(default_factory=dict)
    client_templates: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> Preferences:
        if is_link(path) or is_link(path.parent):
            raise ValueError("Invalid preferences location")
        if not path.exists():
            return cls(system_language())
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("language") not in ("zh", "en"):
            raise ValueError("Invalid preferences")
        if not isinstance(data.get("check_updates", True), bool):
            raise ValueError("Invalid update preference")
        clients = ("codex", "claude-code", "gemini-cli", "opencode")
        if data.get("client", "codex") not in clients:
            raise ValueError("Invalid client preference")
        for key in ("client_directories", "client_templates"):
            items = data.get(key, {})
            if not isinstance(items, dict) or any(client not in clients for client in items):
                raise ValueError("Invalid client settings")
            for value in items.values():
                if not isinstance(value, str) or not value or "\x00" in value:
                    raise ValueError("Invalid client setting value")
                if key == "client_directories" and not Path(value).is_absolute():
                    raise ValueError("Client directory must be absolute")
                if key == "client_templates" and not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,119}", value):
                    raise ValueError("Invalid client template")
        for key in ("version", "codex", "skills"):
            value = data.get(key, "")
            if not isinstance(value, str) or "\x00" in value:
                raise ValueError("Invalid preference type")
            if value and not (VERSION.fullmatch(value) if key == "version" else Path(value).is_absolute()):
                raise ValueError("Invalid version or directory")
        return cls(**{key: data.get(key, "") for key in ("language", "version", "codex", "skills")},
                   check_updates=data.get("check_updates", True), client=data.get("client", "codex"),
                   client_directories=data.get("client_directories", {}), client_templates=data.get("client_templates", {}))

    def save(self, path: Path) -> None:
        if is_link(path) or is_link(path.parent):
            raise ValueError("Invalid preferences location")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        atomic_write_bytes(path, (json.dumps(asdict(self), ensure_ascii=False) + "\n").encode("utf-8"))
