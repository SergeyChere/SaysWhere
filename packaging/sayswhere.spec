# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
# How PyInstaller puts SaysWhere, Python and the one library into a single program; packaging/build.py calls it.

import sys
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

ROOT = Path(SPECPATH).parent  # noqa: F821 (PyInstaller sets it, as it does Analysis, PYZ, EXE, COLLECT and BUNDLE)
sys.path.insert(0, str(ROOT))
from sayswhere import __version__  # noqa: E402

found = Analysis([str(ROOT / "packaging" / "start.py")], pathex=[str(ROOT)],  # noqa: F821
                 datas=[*((str(ROOT / "sayswhere" / "window" / name), "sayswhere/window") for name in ("window.html", "logo.png")), (str(ROOT / "LICENSE"), "."), *copy_metadata("pypdfium2")],
                 excludes=["tkinter", "PIL", "numpy", "unittest", "pydoc", "lib2to3"])  # the library can do without them
code, look = PYZ(found.pure), {"name": "SaysWhere", "console": False, "upx": False, "icon": str(ROOT / "packaging" / "sayswhere.png")}  # noqa: F821
if sys.platform == "darwin":  # an application there is a folder; it stands in no Dock, for its window is the browser's
    program = EXE(code, found.scripts, exclude_binaries=True, **look)  # noqa: F821
    BUNDLE(COLLECT(program, found.binaries, found.datas, name="SaysWhere", upx=False), name="SaysWhere.app", icon=look["icon"], version=__version__,  # noqa: F821
           bundle_identifier="io.github.sergeychere.sayswhere", info_plist={"LSUIElement": True, "NSHighResolutionCapable": True})
else:
    EXE(code, found.scripts, found.binaries, found.datas, **look)  # noqa: F821
