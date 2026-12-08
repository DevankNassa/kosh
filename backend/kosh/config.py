"""Paths and runtime settings."""

import os
import sys
from pathlib import Path

# True inside the installed app (PyInstaller build), False when run from the repo.
FROZEN = bool(getattr(sys, "frozen", False))


def user_data_dir() -> Path:
    """Per-user data folder used by the installed app."""
    home = Path.home()
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local") / "Kosh"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Kosh"
    return Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share") / "kosh"


REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("KOSH_DATA_DIR") or (user_data_dir() if FROZEN else REPO_ROOT / "data"))
DB_PATH = Path(os.environ.get("KOSH_DB", DATA_DIR / "kosh.db"))
CACHE_DIR = DATA_DIR / "cache"
LOG_DIR = DATA_DIR / "logs"
WEB_DIST = Path(__file__).resolve().parent / "web_dist"
SNAPSHOT_DIR = Path(__file__).resolve().parent / "marketdata" / "snapshot"

AUTH_USER = os.environ.get("KOSH_AUTH_USER")
AUTH_PASS = os.environ.get("KOSH_AUTH_PASS")

HTTP_TIMEOUT = 45.0
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
