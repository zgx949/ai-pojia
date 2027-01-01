"""Rebuild the curated catalog from pinned Git blobs, never from working-tree prompts."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
from urllib.parse import quote

if __package__:
    from .catalog import ROOT, atomic, digest, json_bytes, load_catalog, normalized_digest, regular
else:
    from catalog import ROOT, atomic, digest, json_bytes, load_catalog, normalized_digest, regular


def git(checkout, *args):
    # Command-local trust for the explicitly supplied checkout; no global Git edits.
    return subprocess.check_output(["git", "-c", "safe.directory=" + checkout.resolve().as_posix(),
                                    "-C", str(checkout), *args])


def generate(checkouts, root=ROOT):
    policy = json.loads((root / "prompts/catalog-policy.json").read_bytes())
    sources = policy["sources"]
    for name, source in sources.items():
        checkout = checkouts[name]
        if git(checkout, "rev-parse", "HEAD").decode().strip() != source["commit"]:
            raise ValueError("Checkout is not the reviewed pinned commit: " + name)
        if source["license"] != "NOASSERTION":
            data = git(checkout, "show", source["commit"] + ":LICENSE")
            if digest(data) != source["license_sha256"]:
                raise ValueError("License changed: " + name)
    entries = {}
    output_files = {}
    input_count = 0
    for spec in policy["include"]:
        source = sources[spec["source"]]
        blob = git(checkouts[spec["source"]], "show", source["commit"] + ":" + spec["path"])
        if spec.get("release"):
            # Reuse the project's reviewed upstream snapshot and its omissions ledger.
            manifest = json.loads((root / "prompts/manifest.json").read_bytes())
            record = next(r for r in manifest["releases"] if r["id"] == spec["release"])
            body = (root / spec["bundled_path"]).read_bytes()
            extraction = {"release": spec["release"], "original_sha256": record["md_sha256"],
                          "archive_path": record["zip_path"], "archive_sha256": record["zip_sha256"],
                          "archive_member": record["archive_member_name"],
                          "review_omissions": record["review_omissions"]}
        elif spec.get("start"):
            start = blob.index(spec["start"].encode())
            end = blob.index(spec["end"].encode(), start)
            body = blob[start:end]
            extraction = {"start_byte": start, "end_byte_exclusive": end,
                          "description": "Extracted current-family template; omitted unrelated historical sections and example response"}
            output_files[spec["bundled_path"]] = body
        else:
            body, extraction = blob, {"description": "Whole committed file; reference-only, not redistributed"}
        norm = normalized_digest(body)
        if spec.get("bundled_path") and source["redistribution"] == "reference-only":
            raise ValueError("Unlicensed reference may not become a bundled payload")
        sha = digest(body)
        key = "p-" + norm[:24]
        origin = {"source": spec["source"], "path": spec["path"], "blob_sha256": digest(blob),
                  "url": source["repository"] + "/blob/" + source["commit"] + "/" + quote(spec["path"], safe="/"),
                  "upstream_label": spec["upstream_label"], "extraction": extraction,
                  "compatibility": spec["compatibility"]}
        entry = entries.setdefault(norm, {"id": key, "title": spec["title"], "normalized_sha256": norm,
                                          "models": [], "origins": [], "variants": [],
                                          "compatibility": [], "model_tested": False})
        entry["origins"].append(origin)
        variant = {"sha256": sha, "bytes": len(body)}
        if spec.get("bundled_path"):
            variant["bundled_path"] = spec["bundled_path"]
        if variant not in entry["variants"]:
            entry["variants"].append(variant)
        entry["models"] = sorted(set(entry["models"]) | set(spec["models"]))
        entry["compatibility"] = sorted(set(entry["compatibility"]) | {spec["compatibility"]})
        input_count += 1
    result = {"schema_version": 1, "checked_at": policy["checked_at"], "families": policy["families"],
              "sources": sources, "models": policy["models"], "excluded": policy["excluded"],
              "entries": sorted(entries.values(), key=lambda e: e["id"]),
              "deduplication": {"algorithm": "UTF-8 BOM removal + NFKC + whitespace collapse + SHA-256",
                                "input_records": input_count, "unique_prompts": len(entries),
                                "merged_records": input_count - len(entries),
                                "semantic_deduplication": False}, "model_tested": False}
    return result, output_files


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("gpt-instruct", "libertas", "jailbreaks"):
        cli.add_argument("--" + name, type=Path, required=True)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    current, files = generate({name: getattr(args, name.replace("-", "_"))
                               for name in ("gpt-instruct", "libertas", "jailbreaks")})
    target = ROOT / "prompts/catalog.json"
    if args.check:
        if read_bytes(target) != json_bytes(current):
            raise SystemExit("Catalog differs from pinned source review")
        for name, data in files.items():
            if read_bytes(ROOT / name) != data:
                raise SystemExit("Bundled excerpt differs: " + name)
    else:
        outputs = [(ROOT / name, data) for name, data in files.items()]
        outputs.append((target, json_bytes(current)))
        previous = {}
        for path, _ in outputs:
            checked = regular(path)
            if checked.exists() and not checked.is_file():
                raise ValueError("Output path is not a regular file: " + str(checked))
            previous[path] = checked.read_bytes() if checked.exists() else None
        try:
            for path, data in outputs:
                atomic(path, data)
        except BaseException:
            for path, old in reversed(list(previous.items())):
                if old is None:
                    path.unlink(missing_ok=True)
                else:
                    atomic(path, old)
            raise
    load_catalog()
    print(json.dumps(current["deduplication"], sort_keys=True))


def read_bytes(path):
    return path.read_bytes()


if __name__ == "__main__":
    main()
