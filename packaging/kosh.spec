# -*- mode: python -*-
# PyInstaller spec for the Kosh desktop app (one-folder build).
#
# From the repo root, after building the web app (cd frontend && npm ci && npm run build)
# and installing the backend (pip install -e backend pyinstaller):
#
#     pyinstaller packaging/kosh.spec --noconfirm
#
# Output: dist/Kosh/ (Windows, Linux) or dist/Kosh.app (macOS). The installers
# are made from that folder; see .github/workflows/release.yml.

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
BACKEND = ROOT / "backend"
KOSH = BACKEND / "kosh"
ICONS = ROOT / "packaging" / "icons"

sys.path.insert(0, str(BACKEND))
from kosh import __version__  # noqa: E402

if not (KOSH / "web_dist" / "index.html").is_file():
    raise SystemExit("Build the web app first: cd frontend && npm ci && npm run build")

datas = [
    (str(KOSH / "web_dist"), "kosh/web_dist"),
    (str(KOSH / "marketdata" / "snapshot"), "kosh/marketdata/snapshot"),
]
datas += collect_data_files("casparser_isin")  # isin.db, the scheme/ISIN lookup casparser uses
datas += collect_data_files("casparser")

hiddenimports = (
    collect_submodules("kosh")          # routes import modules lazily
    + collect_submodules("uvicorn")     # loops/protocols are picked by name at runtime
    + collect_submodules("casparser")   # parsers are chosen per statement type
)

a = Analysis(
    [str(ROOT / "packaging" / "kosh_app.py")],
    pathex=[str(BACKEND)],
    datas=datas,
    hiddenimports=hiddenimports,
    # PIL: only optional extras of openpyxl/pypdfium2 use it; Kosh doesn't
    excludes=["tkinter", "pytest", "_pytest", "IPython", "PIL"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Kosh",
    # Windows/Linux: a console window shows Kosh is running (closing it stops Kosh).
    # macOS: no Terminal window; quit from the web app.
    console=sys.platform != "darwin",
    icon={"win32": str(ICONS / "kosh.ico"), "darwin": str(ICONS / "kosh.icns")}.get(sys.platform),
    upx=False,
    argv_emulation=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="Kosh", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Kosh.app",
        icon=str(ICONS / "kosh.icns"),
        bundle_identifier="dev.devank.kosh",
        version=__version__,
        info_plist={
            "CFBundleDisplayName": "Kosh",
            "CFBundleShortVersionString": __version__,
            "CFBundleVersion": __version__,
            # No Dock icon: Kosh has no window of its own, it lives in the browser.
            "LSUIElement": True,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
        },
    )
