#!/usr/bin/env python3
from __future__ import annotations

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
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in folder.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(folder).as_posix())


def install_deps(target: Path) -> None:
    req = ROOT / "requirements.txt"
    run([sys.executable, "-m", "pip", "install", "-r", str(req), "-t", str(target), "--upgrade", "--no-cache-dir"])
    unused = target / "elasticsearch"
    if unused.exists():
        shutil.rmtree(unused)


def package() -> Path:
    work = DIST / "dashboard"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    install_deps(work)
    copy_tree(SRC / "web_panel", work / "web_panel")
    copy_tree(SRC / "dashboard", work / "dashboard")
    shutil.copy2(SRC / "dashboard_handler.py", work / "dashboard_handler.py")
    archive = DIST / "dashboard.zip"
    zip_dir(work, archive)
    print(f"packed {archive} ({archive.stat().st_size} bytes)")
    return archive


def main() -> None:
    DIST.mkdir(exist_ok=True)
    package()


if __name__ == "__main__":
    main()
