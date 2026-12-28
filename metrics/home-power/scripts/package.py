#!/usr/bin/env python3
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SRC = ROOT / "src"


def run(cmd: list[str], cwd: Path | None = None) -> None:
    subprocess.check_call(cmd, cwd=cwd)


def copy_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def zip_dir(folder: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in folder.rglob("*"):
            if path.is_file():
                arcname = path.relative_to(folder).as_posix()
                info = zipfile.ZipInfo.from_file(path, arcname)
                info.compress_type = zipfile.ZIP_DEFLATED
                if path.name == "sgcc-power" or path.suffix == "":
                    info.external_attr = 0o755 << 16
                zf.writestr(info, path.read_bytes())


def prune_unused(target: Path) -> None:
    for pattern in ("elasticsearch", "elasticsearch-*.dist-info", "elastic_transport", "elastic_transport-*.dist-info"):
        for path in target.glob(pattern):
            if path.is_dir():
                shutil.rmtree(path)
            elif path.is_file():
                path.unlink()
    for path in list(target.rglob("__pycache__")):
        if path.is_dir():
            shutil.rmtree(path)
    for pattern in ("*.pyc", "*.pyo", "*.pyi"):
        for path in target.rglob(pattern):
            if path.is_file():
                path.unlink()


def install_deps(target: Path) -> None:
    req = ROOT / "requirements.txt"
    run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-r",
            str(req),
            "-t",
            str(target),
            "--upgrade",
            "--no-cache-dir",
        ]
    )
    # The SLS SDK pulls elasticsearch, which the collector never imports.
    prune_unused(target)
    # oss2 may pull a newer cryptography wheel that needs GLIBC_2.33.
    run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "cryptography==42.0.8",
            "-t",
            str(target),
            "--upgrade",
            "--force-reinstall",
            "--no-cache-dir",
            "--no-deps",
            "--python-version",
            "312",
            "--platform",
            "manylinux2014_x86_64",
            "--only-binary=:all:",
        ]
    )


def build_binary() -> Path:
    binary = ROOT / "bin" / "sgcc-power"
    if not binary.exists():
        run(["bash", str(ROOT / "scripts" / "build_sgcc_power.sh")])
    return binary


def package(name: str, handler_file: str) -> Path:
    work = DIST / name
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    install_deps(work)
    copy_tree(SRC / "home_monitor", work / "home_monitor")
    shutil.copy2(SRC / handler_file, work / handler_file)
    binary = build_binary()
    bin_dir = work / "bin"
    bin_dir.mkdir(exist_ok=True)
    shutil.copy2(binary, bin_dir / "sgcc-power")
    os.chmod(bin_dir / "sgcc-power", 0o755)
    archive = DIST / f"{name}.zip"
    zip_dir(work, archive)
    print(f"packed {archive} ({archive.stat().st_size} bytes)")
    return archive


def main() -> None:
    DIST.mkdir(exist_ok=True)
    package("collector", "collector_handler.py")


if __name__ == "__main__":
    main()
