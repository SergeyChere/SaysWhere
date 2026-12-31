# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""SaysWhere as one file that needs no Python and no terminal, built on the system that it is for:

    python -m pip install "pyinstaller>=6.11,<7" "pypdfium2>=5,<6" pillow
    python packaging/build.py

In dist/ stands then SaysWhere-VERSION-windows-x64.exe, or SaysWhere-VERSION-macos-arm64.dmg, a disk image with
SaysWhere.app, or SaysWhere-VERSION-linux-x64.tar.gz. `python -m tests.end_to_end.built` tries the program. The files
are not signed: see RELEASE.md."""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT))

from sayswhere import __version__  # noqa: E402


def program() -> Path:
    """Where the program itself stands once it is built."""
    return DIST / {"win32": "SaysWhere.exe", "darwin": "SaysWhere.app/Contents/MacOS/SaysWhere"}.get(
        sys.platform, "SaysWhere"
    )


def main() -> int:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(DIST),
            "--workpath",
            str(ROOT / "build"),
            str(ROOT / "packaging" / "sayswhere.spec"),
        ],
        check=True,
    )
    chip = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64"}.get(
        platform.machine().lower(), platform.machine().lower()
    )
    system = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    file = DIST / f"SaysWhere-{__version__}-{system}-{chip}"
    if system == "windows":
        file = file.with_name(file.name + ".exe")
        shutil.copyfile(program(), file)
    elif system == "macos":
        file = file.with_name(file.name + ".dmg")
        image = ROOT / "build" / "image"
        shutil.rmtree(image, ignore_errors=True)
        shutil.copytree(DIST / "SaysWhere.app", image / "SaysWhere.app", symlinks=True)
        shutil.copyfile(ROOT / "LICENSE", image / "LICENSE.txt")
        (image / "Applications").symlink_to("/Applications")  # to drag it there
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-volname",
                "SaysWhere",
                "-srcfolder",
                str(image),
                "-ov",
                "-format",
                "UDZO",
                str(file),
            ],
            check=True,
        )
    else:
        file = file.with_name(file.name + ".tar.gz")
        with tarfile.open(file, "w:gz") as archive:
            archive.add(program(), "sayswhere/sayswhere")
            archive.add(ROOT / "LICENSE", "sayswhere/LICENSE")
    print(f"{file.relative_to(ROOT)}: {file.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
