#!/usr/bin/env python3
"""Build and launch the self-contained desktop app on the target OS."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

from desktop_art import app_icon
from package_release import FILES
from profiles import ROOT, is_link, load_profiles


def target() -> str:
    machine = platform.machine().lower()
    cpu = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine)
    system = {"win32": "windows", "linux": "linux", "darwin": "macos"}.get(sys.platform)
    if not cpu or not system:
        raise ValueError(f"不支持的构建平台或架构: {sys.platform} / {machine}")
    return f"{system}-{cpu}"


def data_files() -> list[str]:
    """Use the same public allowlist as the source ZIP, never a whole local tree."""
    files = []
    for item in FILES:
        if (item.startswith(("prompts/", "skills/ai-pojia/", "third_party/"))
                or item in ("plugin.json", "LICENSE", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md")):
            source = ROOT / item
            if not source.is_file() or source.resolve() != source or is_link(source):
                raise ValueError(f"Missing or redirected runtime file: {item}")
            files.extend(["--add-data", f"{source}:{Path(item).parent}"])
    return files


def freeze(work: Path) -> Path:
    name = "ai-pojia"
    args = [
        sys.executable, "-m", "PyInstaller", "--name", name, "--noconfirm", "--noupx",
        "--log-level", "WARN", "--windowed", "--specpath", str(work),
        "--workpath", str(work / "build"), "--distpath", str(work / "output"),
        "--onedir" if sys.platform == "darwin" else "--onefile",
    ]
    if sys.platform in ("win32", "darwin"):
        icon = work / ("app.ico" if sys.platform == "win32" else "app.icns")
        app_icon(1024).save(icon)
        args.extend(["--icon", str(icon)])
    if sys.platform == "darwin":
        args += ["--osx-bundle-identifier", "io.github.zgx949.ai-pojia"]
    subprocess.run([*args, *data_files(), str(ROOT / "desktop.py")], check=True, cwd=ROOT)
    output = work / "output"
    if sys.platform == "darwin":
        return output / f"{name}.app"
    return output / (name + ".exe" if sys.platform == "win32" else name)


def smoke_test(program: Path, work: Path) -> None:
    print("Checking packaged switch, version selection and restoration in a temporary home", flush=True)
    report = work / "smoke-report.txt"
    result = subprocess.run([str(program), "--smoke-test"], cwd=work, timeout=90, check=False,
                            env=dict(os.environ, AI_POJIA_SMOKE_REPORT=str(report)))
    if result.returncode:
        details = report.read_text(encoding="utf-8") if report.exists() else "No Python smoke-test report was produced"
        raise RuntimeError(f"Packaged smoke test exited {result.returncode}: {details}")


def publish(artifact: Path, output: Path) -> Path:
    """Copy a built artifact and checksum into dist without following links."""
    if is_link(output) or (output.exists() and not output.is_dir()):
        raise ValueError(f"Unsafe build output directory: {output.name}")
    output.mkdir(parents=True, exist_ok=True)
    destination = output / artifact.name
    checksum = destination.with_name(destination.name + ".sha256")
    for target in (destination, checksum):
        if is_link(target) or (target.exists() and not target.is_file()):
            raise ValueError(f"Unsafe build output target: {target.name}")
    shutil.copy2(artifact, destination)
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    checksum.write_bytes(f"{digest}  {destination.name}\n".encode("ascii"))
    return destination


def build() -> Path:
    load_profiles()
    version = json.loads((ROOT / "plugin.json").read_bytes())["version"]
    name = f"ai-pojia-v{version}-{target()}"
    output = ROOT / "dist"
    with tempfile.TemporaryDirectory(prefix="pojia-") as folder:
        work = Path(folder).resolve()
        program = freeze(work)
        if sys.platform == "darwin":
            # ditto retains permissions, symbolic links and the macOS app bundle structure.
            artifact = work / (name + ".zip")
            subprocess.run(["ditto", "-c", "-k", "--keepParent", str(program), str(artifact)], check=True)
            unpacked = work / "unpacked"
            subprocess.run(["ditto", "-x", "-k", str(artifact), str(unpacked)], check=True)
            smoke_test(unpacked / "ai-pojia.app/Contents/MacOS/ai-pojia", work)
        elif sys.platform == "linux":
            artifact = work / (name + ".tar.gz")
            with tarfile.open(artifact, "w:gz") as bundle:
                bundle.add(program, arcname="ai-pojia", recursive=False)
            with tarfile.open(artifact, "r:gz") as bundle:
                bundle.extract("ai-pojia", work, filter="data")
            smoke_test(work / "ai-pojia", work)
        else:
            artifact = work / (name + ".exe")
            program.rename(artifact)
            smoke_test(artifact, work)
        destination = publish(artifact, output)
    print(destination.name, destination.stat().st_size, "bytes", hashlib.sha256(destination.read_bytes()).hexdigest())
    return destination


if __name__ == "__main__":
    try:
        build()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Desktop build failed: {error}")
