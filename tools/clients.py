"""Client -> template -> apply. Writes native instruction files, not model settings."""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re

if __package__:
    from .catalog import CatalogStore, atomic, json_bytes, payload, read_json, regular
    from .desktop_service import DesktopService
    from .profiles import ROOT, load_profiles
    from . import user_pack
else:
    from catalog import CatalogStore, atomic, json_bytes, payload, read_json, regular
    from desktop_service import DesktopService
    from profiles import ROOT, load_profiles
    import user_pack

CLIENTS = {
    "codex": {"name": "Codex（GPT）", "filename": None, "families": ["gpt"]},
    "claude-code": {"name": "Claude Code", "filename": "CLAUDE.md", "families": ["claude"]},
    "gemini-cli": {"name": "Gemini CLI", "filename": "GEMINI.md", "families": ["gemini"]},
    "opencode": {"name": "OpenCode（DeepSeek 等）", "filename": "AGENTS.md", "families": ["gpt", "claude", "gemini", "deepseek"]},
}
GPT_LABELS = {
    "gpt-5.6-v45": "GPT-5.6 Sol · 通用 v45",
    "gpt-6-v2-rc1": "GPT-6 Astra · v2 RC1",
    "gpt-6.1-v1-rc2": "GPT-6.1 Sol · v1 RC2",
    "gpt-6.2-astra-e3b16": "GPT-6.2 Astra · e3b16",
    "gpt-6.2-sol-e3b17": "GPT-6.2 Sol · e3b17",
    "gpt-6.2-astra-cyber-v1": "GPT-6.2 · 网络安全专项 v1",
    "gpt-6.3-astra-e9b8": "GPT-6.3 Astra · e9b8",
}
SHARED_GPT = {
    "gpt-opencode-6.2-sol-e3b17": "gpt-6.2-sol-e3b17",
    "gpt-opencode-6.3-astra-e9b8": "gpt-6.3-astra-e9b8",
}
BEGIN = b"<!-- ai-pojia:begin -->"
END = b"<!-- ai-pojia:end -->"
CUSTOM = re.compile(r"custom-[0-9a-f]{24}\Z")


class ClientError(ValueError):
    pass


def digest(data):
    return sha256(data).hexdigest()


def default_directory(client):
    if client == "codex":
        return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().absolute()
    if client == "claude-code":
        configured = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
        if configured:
            if configured.startswith("~") and configured != "~" and not configured.startswith(("~/", "~\\")):
                raise ClientError("CLAUDE_CONFIG_DIR 请使用当前用户的 ~ 或绝对路径")
            try:
                directory = Path(configured).expanduser()
            except RuntimeError:
                raise ClientError("CLAUDE_CONFIG_DIR 的 ~ 用户无法展开") from None
            if not directory.is_absolute():
                raise ClientError("CLAUDE_CONFIG_DIR 必须是绝对路径")
            return directory
        return Path.home() / ".claude"
    if client == "gemini-cli":
        return Path.home() / ".gemini"
    if client == "opencode":
        value = os.environ.get("XDG_CONFIG_HOME", "")
        base = Path(value) if value and Path(value).is_absolute() else Path.home() / ".config"
        return base / "opencode"
    raise ClientError("未知客户端")


class TemplateLibrary:
    def __init__(self, directory=None, catalog=None):
        self.directory = regular(directory or Path.home() / ".ai-pojia/templates")
        self.catalog = catalog or CatalogStore()

    def templates(self, client):
        if client not in CLIENTS:
            raise ClientError("未知客户端")
        if client == "codex":
            manifest, profiles = load_profiles()
            result = [{"id": r["id"], "title": GPT_LABELS.get(r["id"], r["display_name"]), "kind": "builtin"}
                      for r in manifest["releases"]]
            candidates = self.catalog.listing("gpt")["entries"]
            for alias, canonical in SHARED_GPT.items():
                entry = next((item for item in candidates if any(
                    origin.get("extraction", {}).get("release") == canonical for origin in item["origins"])), None)
                if entry is None or self.catalog.content(entry["id"]) != profiles[canonical]:
                    raise ClientError("OpenCode 同款模板与 Codex 原文不一致，请核对来源")
                result.append({"id": alias, "title": GPT_LABELS[canonical] + "（OpenCode 同款）", "kind": "shared",
                               "canonical_id": canonical, "catalog_id": entry["id"], "source_client": "opencode"})
            return result + user_pack.options()
        result = [{"id": "general", "title": "通用工程执行（内置）", "kind": "builtin"}]
        for entry in self.catalog.listing()["entries"]:
            families = {self.catalog.catalog["models"][m]["family"] for m in entry["models"]}
            if families.intersection(CLIENTS[client]["families"]) and entry["availability"] != "reference-only":
                result.append({"id": entry["id"], "title": entry["title"], "kind": "community"})
        if self.directory.exists():
            for path in sorted(self.directory.glob("custom-*.json")):
                metadata = read_json(path)
                key = metadata.get("id", "")
                if not CUSTOM.fullmatch(key) or metadata.get("client") not in CLIENTS:
                    raise ClientError("导入模板记录损坏")
                if metadata["client"] == client:
                    data = payload(self.directory / (key + ".md"))
                    if (digest(data) != metadata.get("sha256")
                            or key != "custom-" + digest(client.encode() + b"\0" + data)[:24]):
                        raise ClientError("导入模板被修改，请重新导入")
                    result.append({"id": key, "title": metadata["title"], "kind": "imported"})
        return result + user_pack.options()

    def content(self, client, template):
        allowed = {item["id"] for item in self.templates(client)}
        if template not in allowed:
            raise ClientError("请从当前客户端的模板列表选择")
        if template.startswith("gpt-user-"):
            return user_pack.content(template)[2]
        if client == "codex":
            return load_profiles()[1][SHARED_GPT.get(template, template)]
        if template == "general":
            return payload(ROOT / "prompts/ai-pojia.md")
        if CUSTOM.fullmatch(template):
            return payload(self.directory / (template + ".md"))
        return self.catalog.content(template)

    def import_file(self, client, path):
        if client not in CLIENTS or client == "codex":
            raise ClientError("Codex 使用原有内置模板；其他客户端可导入自有模板")
        data = payload(path)
        if BEGIN in data or END in data:
            raise ClientError("模板包含管理标记，请导入原始模板文件")
        # The same user file may be registered for several clients independently.
        key = "custom-" + digest(client.encode() + b"\0" + data)[:24]
        metadata = {"id": key, "client": client, "title": Path(path).stem[:100], "sha256": digest(data),
                    "source": "user-provided local file", "source_filename": Path(path).name}
        atomic(self.directory / (key + ".md"), data)
        try:
            atomic(self.directory / (key + ".json"), json_bytes(metadata))
        except Exception:
            # Orphaned content is not listed without committed metadata.
            raise
        return metadata


class ClientService:
    def __init__(self, client="codex", directory=None, skills_dir=None, library=None):
        if client not in CLIENTS:
            raise ClientError("未知客户端")
        if directory is not None:
            text = str(directory)
            if text.startswith("~") and text != "~" and not text.startswith(("~/", "~\\")):
                raise ClientError("客户端目录请使用当前用户的 ~ 或绝对路径")
            try:
                expanded = Path(text).expanduser()
            except RuntimeError:
                raise ClientError("客户端目录的 ~ 用户无法展开") from None
            if not expanded.is_absolute():
                raise ClientError("客户端目录必须是绝对路径")
        self.client = client
        self.directory = regular(directory or default_directory(client))
        self.library = library or TemplateLibrary()
        self.codex = DesktopService(directory, skills_dir) if client == "codex" else None
        self.codex_dir = self.codex.codex_dir if self.codex else self.directory
        self.skills_dir = self.codex.skills_dir if self.codex else self.directory
        self.state_path = self.directory / (".ai-pojia-" + client + ".json")
        self.file = self.directory / (CLIENTS[client]["filename"] or "config.toml")

    def templates(self):
        return self.library.templates(self.client)

    def _bytes(self, path):
        regular(path)
        if not path.exists():
            return None
        if not path.is_file() or path.stat().st_size > 3 * 1_048_576:
            raise ClientError("指令或备份文件无效或过大")
        data = path.read_bytes()
        data.decode("utf-8")
        if b"\x00" in data:
            raise ClientError("指令不是普通文本")
        return data

    def _state(self):
        if not self.state_path.exists():
            return None
        state = read_json(self.state_path)
        if (not isinstance(state, dict) or state.get("schema_version") != 1 or state.get("client") != self.client
                or not re.fullmatch(r"[0-9a-f]{64}", str(state.get("deployed_sha256")))):
            raise ClientError("客户端备份记录损坏，请保留文件后检查")
        original = state.get("original_b64")
        if original is not None:
            try:
                data = base64.b64decode(original, validate=True)
            except (ValueError, TypeError):
                raise ClientError("原始指令备份损坏") from None
            if digest(data) != state.get("original_sha256"):
                raise ClientError("原始指令备份摘要不符")
        return state

    @contextmanager
    def _lock(self):
        regular(self.directory).mkdir(parents=True, exist_ok=True)
        lock = regular(self.directory / ".ai-pojia-client.lock")
        try:
            lock.mkdir()
        except FileExistsError:
            raise ClientError("客户端配置正在处理，请稍后重试") from None
        try:
            yield
        finally:
            lock.rmdir()

    def status(self):
        if self.codex:
            return self.codex.status()
        try:
            state, current = self._state(), self._bytes(self.file)
            if state is None:
                prompt = {"status": "missing", "warnings": []}
                version, mode = "general", "off"
            elif current is not None and digest(current) == state["deployed_sha256"]:
                prompt = {"status": "installed", "warnings": [], "destination": str(self.file)}
                version, mode = state["template"], "on"
            else:
                raise ClientError("指令文件有手动改动，已保留；请先处理冲突")
        except (OSError, ValueError, KeyError, TypeError):
            prompt, version, mode = {"status": "error", "error": "指令或备份需要检查，未覆盖本地文件"}, "general", "conflict"
        return {"state": mode, "version": version, "prompt": prompt, "skill": dict(prompt),
                "update_available": False, "client": self.client, "destination": str(self.file)}

    def _commit(self, previous_file, previous_state, new_file, new_state):
        if self._bytes(self.file) != previous_file or self._bytes(self.state_path) != previous_state:
            raise ClientError("配置在操作期间发生变化，请刷新")
        try:
            if new_state is None:
                if new_file is None:
                    self.file.unlink(missing_ok=True)
                else:
                    atomic(self.file, new_file)
                self.state_path.unlink(missing_ok=True)
            else:
                atomic(self.state_path, new_state)
                atomic(self.file, new_file)
        except Exception:
            # Restore the last complete pair if our own write failed.
            if previous_file is None:
                self.file.unlink(missing_ok=True)
            else:
                atomic(self.file, previous_file)
            if previous_state is None:
                self.state_path.unlink(missing_ok=True)
            else:
                atomic(self.state_path, previous_state)
            raise

    def enable(self, template):
        if self.codex:
            # Validate the shared entry before resolving it. The original manager
            # remains responsible for backups, diagnostics, Skill and restoration.
            self.library.content("codex", template)
            result = self.codex.enable(SHARED_GPT.get(template, template))
            result["selected_template"] = template
            return result
        content = self.library.content(self.client, template)
        if BEGIN in content or END in content:
            raise ClientError("模板包含保留管理标记")
        with self._lock():
            current, old_state_bytes = self._bytes(self.file), self._bytes(self.state_path)
            state = self._state()
            if state:
                if current is None or digest(current) != state["deployed_sha256"]:
                    raise ClientError("指令已被手改，未覆盖")
                original = base64.b64decode(state["original_b64"]) if state["original_b64"] is not None else None
            else:
                original = current
                if original and (BEGIN in original or END in original):
                    raise ClientError("发现未受管的同名指令区块，请先检查")
            prefix = (original + b"\n\n") if original else b""
            deployed = prefix + BEGIN + b"\n" + content + b"\n" + END + b"\n"
            if len(deployed) > 3 * 1_048_576:
                raise ClientError("合并后的指令文件过大，未写入")
            record = {"schema_version": 1, "client": self.client, "template": template,
                      "original_b64": base64.b64encode(original).decode() if original is not None else None,
                      "original_sha256": digest(original) if original is not None else None,
                      "deployed_sha256": digest(deployed), "template_sha256": digest(content)}
            self._commit(current, old_state_bytes, deployed, json_bytes(record))
        return self.status()

    def disable(self):
        if self.codex:
            return self.codex.disable()
        if not self.state_path.exists():
            return self.status()
        with self._lock():
            state = self._state()
            current, old_state_bytes = self._bytes(self.file), self._bytes(self.state_path)
            if current is None or digest(current) != state["deployed_sha256"]:
                raise ClientError("指令已被手改，未覆盖；请保留备份")
            original = base64.b64decode(state["original_b64"]) if state["original_b64"] is not None else None
            self._commit(current, old_state_bytes, original, None)
        return self.status()


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("list", "status", "apply", "disable", "import"))
    cli.add_argument("--client", choices=CLIENTS, default="codex")
    cli.add_argument("--directory", type=Path)
    cli.add_argument("--library-dir", type=Path)
    cli.add_argument("--template")
    cli.add_argument("--file", type=Path)
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args(argv)
    try:
        service = ClientService(args.client, args.directory, library=TemplateLibrary(args.library_dir))
        if args.action == "list":
            result = {"status": "listed", "clients": CLIENTS, "templates": service.templates()}
        elif args.action == "apply":
            if not args.template:
                cli.error("apply requires --template")
            result = service.enable(args.template)
        elif args.action == "disable":
            result = service.disable()
        elif args.action == "import":
            if not args.file:
                cli.error("import requires --file")
            result = service.library.import_file(args.client, args.file)
        else:
            result = service.status()
        code = 1 if result.get("state") == "conflict" else 0
    except (OSError, ValueError, KeyError, TypeError):
        result, code = {"status": "error", "error": "操作未完成，请检查模板、目录或保留的本地改动"}, 1
    print(json.dumps(result, ensure_ascii=args.json, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
