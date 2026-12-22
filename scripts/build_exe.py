"""Build the platform-specific standalone app with PyInstaller.

Usage:
    python scripts/build_exe.py

PyInstaller does not cross-compile: run this on the operating system you want
to package for. The Windows client installer is built with
``scripts/build_windows_release.py`` on Windows.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    spec_file = project_root / "nashta_point.spec"

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print(
            "PyInstaller is not installed in this environment.\n"
            "To install inside a virtual environment:\n"
            "  python -m pip install pyinstaller\n"
            "  python scripts/build_exe.py",
            file=sys.stderr,
        )
        return 1

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        str(spec_file),
    ]
    print(f"Building for {sys.platform} (PyInstaller does not cross-compile).")
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(project_root))


if __name__ == "__main__":
    raise SystemExit(main())
