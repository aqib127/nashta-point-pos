"""Helper script to package Nashta Point POS using PyInstaller.

Usage:
    python3 scripts/build_exe.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    spec_file = project_root / "nashta_point.spec"
    assets_dir = project_root / "assets"
    assets_dir.mkdir(exist_ok=True)

    pyinstaller = shutil.which("pyinstaller")
    if not pyinstaller:
        print(
            "PyInstaller is not installed in this environment.\n"
            "To install inside a virtual environment:\n"
            "  python3 -m venv .venv\n"
            "  .venv/bin/pip install pyinstaller\n"
            "  .venv/bin/python scripts/build_exe.py",
            file=sys.stderr,
        )
        return 1

    cmd = [pyinstaller, "--noconfirm", "--clean", str(spec_file)]
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(project_root))


if __name__ == "__main__":
    raise SystemExit(main())
