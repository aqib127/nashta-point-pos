"""Build the standalone app and Windows installer for client delivery.

Run on Windows after installing PyInstaller and Inno Setup 6:
    python scripts/build_windows_release.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_inno_setup_compiler() -> Path | None:
    """Find ISCC.exe on PATH or in its standard Windows installation folders."""
    compiler = shutil.which("ISCC.exe") or shutil.which("iscc")
    if compiler:
        return Path(compiler)

    program_dirs = {
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
    }
    for program_dir in filter(None, program_dirs):
        candidate = Path(program_dir) / "Inno Setup 6" / "ISCC.exe"
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    if sys.platform != "win32":
        print(
            "A Windows release must be built on Windows; PyInstaller cannot "
            "cross-compile this app.",
            file=sys.stderr,
        )
        return 1

    project_root = Path(__file__).resolve().parent.parent
    compiler = find_inno_setup_compiler()
    if compiler is None:
        print(
            "Inno Setup 6 was not found. Install it from https://jrsoftware.org/isinfo.php "
            "and run this script again.",
            file=sys.stderr,
        )
        return 1

    pyinstaller = subprocess.run(
        [sys.executable, str(project_root / "scripts" / "build_exe.py")],
        cwd=project_root,
        check=False,
    )
    if pyinstaller.returncode:
        return pyinstaller.returncode

    installer_script = project_root / "installer" / "nashta_point.iss"
    installer_output = project_root / "dist" / "installer"
    installer_output.mkdir(parents=True, exist_ok=True)
    setup_build = subprocess.run(
        [str(compiler), "/Qp", str(installer_script)],
        cwd=project_root,
        check=False,
    )
    if setup_build.returncode:
        return setup_build.returncode

    installer = project_root / "dist" / "installer" / "NashtaPointPOS_Setup.exe"
    if not installer.is_file():
        print(f"Installer build completed but output was not found: {installer}", file=sys.stderr)
        return 1

    print(f"Windows client installer created: {installer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
