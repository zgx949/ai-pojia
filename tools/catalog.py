"""Offline, provenance-preserving multi-model prompt catalog. Never executes prompts."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unicodedata

if __package__:
    from .profiles import ROOT, is_link
else:
    from profiles import ROOT, is_link

FAMILIES = ("gpt", "claude", "gemini", "deepseek")
HEX = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[a-z0-9][a-z0-9.-]{0,119}\Z")
LIMIT = 1_048_576


class CatalogError(ValueError):
    pass


def digest(data):
    return sha256(data).hexdigest()


def normalized_digest(data):
    text = unicodedata.normalize("NFKC", data.decode("utf-8-sig"))
    return digest(" ".join(text.split()).encode("utf-8"))


def regular(path):
    path = Path(path).absolute()
    if any(is_link(p) for p in (path, *path.parents)):
        raise CatalogError("Refusing a linked path")
    return path


def payload(path):
    path = regular(path)
    if not path.is_file() or not 0 < path.stat().st_size <= LIMIT:
        raise CatalogError("Missing, empty or oversized prompt")
    data = path.read_bytes()
    if not data.decode("utf-8-sig").strip() or b"\x00" in data:
        raise CatalogError("Prompt must be nonempty UTF-8 text without NUL")
    return data


def read_json(path):
    path = regular(path)
    if path.stat().st_size > 8 * LIMIT:
        raise CatalogError("Oversized JSON")
    return json.loads(path.read_bytes())


def atomic(path, data):
    path = regular(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".pojia-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def load_catalog(root=ROOT):
    catalog = read_json(root / "prompts/catalog.json")
    if catalog.get("schema_version") != 1 or set(catalog["families"]) != set(FAMILIES):
        raise CatalogError("Unsupported catalog schema")
    for name, source in catalog["sources"].items():
        folder = {"gpt-instruct": "gpt-instruct", "libertas": "L1B3RT4S"}.get(name)
        if folder and digest(payload(root / "third_party" / folder / "LICENSE")) != source["license_sha256"]:
            raise CatalogError("Third-party license integrity mismatch")
    models = catalog["models"]
    for model_id, model in models.items():
        if (not ID.fullmatch(model_id) or model["family"] not in FAMILIES
                or model["status"] != "active" or model["release_year"] != 2026
                or not model["evidence_url"].startswith("https://")):
            raise CatalogError("Catalog contains an unreviewed or retired model")
    seen = set()
    for entry in catalog["entries"]:
        key = entry["id"]
        if (key in seen or key != "p-" + entry["normalized_sha256"][:24]
                or not HEX.fullmatch(entry["normalized_sha256"]) or not entry["models"]
                or not set(entry["models"]) <= models.keys()):
            raise CatalogError("Invalid or duplicate catalog entry")
        seen.add(key)
        if not entry["origins"] or not entry["variants"]:
            raise CatalogError("Missing provenance")
        for origin in entry["origins"]:
            source = catalog["sources"][origin["source"]]
            if (not re.fullmatch(r"[0-9a-f]{40}", source["commit"])
                    or not HEX.fullmatch(origin["blob_sha256"])
                    or not origin["path"] or origin["path"].startswith(("/", "\\"))
                    or ".." in Path(origin["path"]).parts):
                raise CatalogError("Invalid origin")
        for variant in entry["variants"]:
            if not HEX.fullmatch(variant["sha256"]):
                raise CatalogError("Invalid payload digest")
            name = variant.get("bundled_path")
            if name:
                relative = Path(name)
                if relative.is_absolute() or ".." in relative.parts or relative.parts[0] != "prompts":
                    raise CatalogError("Invalid bundled path")
                data = payload(root / relative)
                if digest(data) != variant["sha256"] or normalized_digest(data) != entry["normalized_sha256"]:
                    raise CatalogError("Bundled prompt integrity mismatch")
    if len({e["normalized_sha256"] for e in catalog["entries"]}) != len(seen):
        raise CatalogError("Normalized duplicates have not been merged")
    return catalog


def default_store():
    if os.environ.get("AI_POJIA_CATALOG_HOME"):
        return Path(os.environ["AI_POJIA_CATALOG_HOME"]).expanduser().absolute()
    return Path.home() / ".ai-pojia" / "catalog"


class CatalogStore:
    def __init__(self, directory=None, root=ROOT):
        self.directory = regular(directory or default_store())
        self.root = root
        self.catalog = load_catalog(root)
        self.entries = {e["id"]: e for e in self.catalog["entries"]}

    def state(self):
        path = self.directory / "state.json"
        if not path.exists():
            return {"schema_version": 1, "imports": {}, "selections": {}, "history": {}}
        state = read_json(path)
        if (not isinstance(state, dict) or type(state.get("schema_version")) is not int
                or state.get("schema_version") != 1
                or any(not isinstance(state.get(k), dict) for k in ("imports", "selections", "history"))):
            raise CatalogError("Invalid catalog state; keep the original for recovery")
        for key, item in state["imports"].items():
            if (not isinstance(key, str) or not ID.fullmatch(key) or not isinstance(item, dict)
                    or not isinstance(item.get("sha256"), str) or not HEX.fullmatch(item["sha256"])):
                raise CatalogError("Invalid imported object reference")
        def valid_selection(value):
            return (isinstance(value, dict) and isinstance(value.get("id"), str)
                    and ID.fullmatch(value["id"]) and isinstance(value.get("model"), str)
                    and bool(value["model"]) and isinstance(value.get("sha256"), str)
                    and HEX.fullmatch(value["sha256"]))
        for family, selected in state["selections"].items():
            if family not in FAMILIES or not valid_selection(selected):
                raise CatalogError("Invalid catalog selection reference")
        for family, entries in state["history"].items():
            if (family not in FAMILIES or not isinstance(entries, list)
                    or any(item is not None and not valid_selection(item) for item in entries)):
                raise CatalogError("Invalid catalog history reference")
        return state

    @contextmanager
    def locked(self):
        regular(self.directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        lock = regular(self.directory / ".lock")
        try:
            lock.mkdir()
        except FileExistsError:
            raise CatalogError("Another catalog operation is running; lock retained for inspection") from None
        try:
            yield
        finally:
            lock.rmdir()

    def save(self, state):
        atomic(self.directory / "state.json", json_bytes(state))

    def entry(self, key):
        if key not in self.entries:
            raise CatalogError("Unknown prompt ID; list the current catalog first")
        return self.entries[key]

    def content(self, key, state=None):
        entry = self.entry(key)
        state = self.state() if state is None else state
        for variant in entry["variants"]:
            if variant.get("bundled_path"):
                data = payload(self.root / variant["bundled_path"])
                if digest(data) != variant["sha256"]:
                    raise CatalogError("Bundled object changed")
                return data
        imported = state["imports"].get(key)
        if not imported:
            raise CatalogError("Reference-only entry: import an authorized local copy first")
        data = payload(self.directory / "objects" / (imported["sha256"] + ".md"))
        allowed = {v["sha256"] for v in entry["variants"]}
        if digest(data) != imported["sha256"] or digest(data) not in allowed:
            raise CatalogError("Imported object integrity mismatch")
        return data

    def listing(self, family=None, model=None):
        if family is not None and family not in FAMILIES:
            raise CatalogError("Unknown family")
        if model is not None and model not in self.catalog["models"]:
            raise CatalogError("Unknown or excluded model")
        state = self.state()
        models = {k: v for k, v in self.catalog["models"].items()
                  if (family is None or v["family"] == family) and (model is None or k == model)}
        result = []
        for entry in self.entries.values():
            if not set(entry["models"]) & models.keys():
                continue
            item = deepcopy(entry)
            item["availability"] = ("bundled" if any(v.get("bundled_path") for v in entry["variants"])
                                    else "imported" if entry["id"] in state["imports"] else "reference-only")
            result.append(item)
        return {"status": "listed", "checked_at": self.catalog["checked_at"], "models": models,
                "entries": result, "sources": self.catalog["sources"], "selections": state["selections"],
                "model_tested": False}

    def import_file(self, key, path, authorized=False, dry_run=False):
        if not authorized:
            raise CatalogError("Confirm --authorized: you have permission to use this local copy")
        entry = self.entry(key)
        data = payload(path)
        sha = digest(data)
        if (sha not in {v["sha256"] for v in entry["variants"]}
                or normalized_digest(data) != entry["normalized_sha256"]):
            raise CatalogError("File does not match a pinned upstream variant; nothing imported")
        result = {"status": "dry_run" if dry_run else "imported", "id": key, "sha256": sha}
        if dry_run:
            return result
        with self.locked():
            state = self.state()
            target = self.directory / "objects" / (sha + ".md")
            if target.exists() and payload(target) != data:
                raise CatalogError("Existing object was edited; refusing overwrite")
            atomic(target, data)
            state["imports"][key] = {"sha256": sha, "authorization_confirmed": True,
                                      "origins": entry["origins"], "variants": entry["variants"]}
            self.save(state)
        return result

    def select(self, key, model, dry_run=False):
        entry = self.entry(key)
        if model not in entry["models"]:
            raise CatalogError("Prompt is not mapped to that current model")
        family = self.catalog["models"][model]["family"]
        def prepare(state):
            data = self.content(key, state)
            return {"id": key, "model": model, "sha256": digest(data)}
        if dry_run:
            selected = prepare(self.state())
        else:
            with self.locked():
                state = self.state()
                selected = prepare(state)
                if state["selections"].get(family) != selected:
                    state["history"].setdefault(family, []).append(state["selections"].get(family))
                    state["selections"][family] = selected
                    self.save(state)
        return {"status": "dry_run" if dry_run else "selected", "family": family, **selected,
                "model_tested": False, "client_configuration_changed": False}

    def undo(self, family):
        if family not in FAMILIES:
            raise CatalogError("Unknown family")
        with self.locked():
            state = self.state()
            history = state["history"].get(family, [])
            if not history:
                return {"status": "unchanged", "family": family}
            prior = history[-1]
            if prior is not None:
                if digest(self.content(prior["id"], state)) != prior["sha256"]:
                    raise CatalogError("Previous selection changed")
                state["selections"][family] = prior
            else:
                state["selections"].pop(family, None)
            history.pop()
            self.save(state)
        return {"status": "restored", "family": family, "selection": prior}

    def export(self, key, output):
        entry = self.entry(key)
        data = self.content(key)
        output = regular(output)
        receipt = regular(output.with_name(output.name + ".source.json"))
        if output.exists() or receipt.exists():
            raise CatalogError("Export destination exists; choose a new filename")
        metadata = {"id": key, "sha256": digest(data), "normalized_sha256": entry["normalized_sha256"],
                    "models": entry["models"], "compatibility": entry["compatibility"],
                    "origins": entry["origins"], "sources": self.catalog["sources"],
                    "model_tested": False}
        metadata["license_texts"] = {}
        for source_id in {o["source"] for o in entry["origins"]}:
            folder = {"gpt-instruct": "gpt-instruct", "libertas": "L1B3RT4S"}.get(source_id)
            if folder:
                metadata["license_texts"][source_id] = payload(
                    self.root / "third_party" / folder / "LICENSE").decode("utf-8")
        # Exclusive creates protect files created by another process after preflight.
        output.parent.mkdir(parents=True, exist_ok=True)
        created = []
        try:
            for path, body in ((receipt, json_bytes(metadata)), (output, data)):
                with path.open("xb") as stream:
                    created.append(path)
                    stream.write(body)
        except Exception:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        return {"status": "exported", "path": str(output), "receipt": str(receipt), "sha256": digest(data)}

    def verify(self):
        state = self.state()
        for key in state["imports"]:
            # Imports removed from a newer catalog stay private, but cannot be selected.
            if key in self.entries:
                self.content(key, state)
        for family, selected in state["selections"].items():
            entry = self.entry(selected["id"])
            model = selected["model"]
            if (model not in entry["models"] or self.catalog["models"][model]["family"] != family
                    or digest(self.content(selected["id"], state)) != selected["sha256"]):
                raise CatalogError("Selection is stale or modified; reselect a current entry")
        return {"status": "verified", "entries": len(self.entries), "imports": len(state["imports"]),
                "selections": state["selections"], "model_tested": False}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("list", "models", "show", "import", "select", "export", "undo", "verify"))
    cli.add_argument("--family", choices=FAMILIES)
    cli.add_argument("--model")
    cli.add_argument("--id")
    cli.add_argument("--file", type=Path)
    cli.add_argument("--output", type=Path)
    cli.add_argument("--state-dir", type=Path)
    cli.add_argument("--authorized", action="store_true")
    cli.add_argument("--dry-run", action="store_true")
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args(argv)
    if args.dry_run and args.command not in ("import", "select"):
        cli.error("--dry-run is supported only by import and select")
    for command, names in {"show": ("id",), "import": ("id", "file"), "select": ("id", "model"),
                           "export": ("id", "output"), "undo": ("family",)}.items():
        if args.command == command and any(getattr(args, k) is None for k in names):
            cli.error("required: " + ", ".join("--" + k for k in names))
    try:
        store = CatalogStore(args.state_dir)
        if args.command in ("list", "models"):
            result = store.listing(args.family, args.model)
            if args.command == "models":
                result.pop("entries")
        elif args.command == "show":
            result = {"status": "shown", **store.entry(args.id)}
        elif args.command == "import":
            result = store.import_file(args.id, args.file, args.authorized, args.dry_run)
        elif args.command == "select":
            result = store.select(args.id, args.model, args.dry_run)
        elif args.command == "export":
            result = store.export(args.id, args.output)
        elif args.command == "undo":
            result = store.undo(args.family)
        else:
            result = store.verify()
        code = 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        message = str(error) if isinstance(error, CatalogError) else "Catalog read/write or validation failed"
        result, code = {"status": "error", "error": message}, 1
    # Metadata only: never print imported prompt bodies or local file contents.
    print(json.dumps(result, ensure_ascii=args.json, indent=2))
    return code


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
