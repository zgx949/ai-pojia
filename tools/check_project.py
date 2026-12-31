#!/usr/bin/env python3
"""Check shipped sources, documentation links, manifests, and workflow YAML."""

import ast
import json
from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    import sys
    sys.path.insert(0, str(ROOT))
    from tools.package_release import FILES, release_files
    from tools.profiles import load_profiles
    from tools.catalog import load_catalog
    from tools.user_pack import load_pack

    release_files(ROOT)
    manifest, profiles = load_profiles()
    catalog = load_catalog(ROOT)
    load_pack()
    version = json.loads((ROOT / "plugin.json").read_bytes())["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-z0-9.-]+)?", version):
        raise ValueError("Invalid application version")
    for name in FILES:
        path = ROOT / name
        data = path.read_bytes()
        if path.suffix == ".py":
            ast.parse(data, filename=name)
        elif path.suffix == ".json":
            json.loads(data)
        elif path.suffix in (".yaml", ".yml"):
            yaml.safe_load(data)
        if path.suffix != ".md" or name.startswith("prompts/upstream/"):
            continue
        text = data.decode("utf-8")
        links = re.findall(r"\]\(([^)]+)\)", text)
        links += re.findall(r'(?:src|srcset)="([^" ]+)"', text)
        for link in links:
            if re.match(r"[a-z]+:|#", link):
                continue
            target = link.split("#")[0]
            if target and not (path.parent / target).is_file():
                raise ValueError(f"Broken local link in {name}: {target}")
    workflows = ROOT / ".github/workflows"
    for path in workflows.glob("*.yml"):
        workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        if not isinstance(workflow, dict) or not workflow.get("on") or not workflow.get("jobs"):
            raise ValueError(f"Invalid workflow: {path.name}")
        for reference in re.findall(r"uses:\s*([^\s#]+)", path.read_text(encoding="utf-8")):
            if not reference.startswith("./") and not re.fullmatch(r"[^@]+@[0-9a-f]{40}", reference):
                raise ValueError(f"Unpinned action: {reference}")
    print(f"PASS: {len(FILES)} release files, {len(profiles)} profiles, version {version}")
    print(f"Pinned upstream: {manifest['commit']}")
    print(f"Catalog: {len(catalog['entries'])} unique prompts, {len(catalog['sources'])} pinned sources")


if __name__ == "__main__":
    main()
