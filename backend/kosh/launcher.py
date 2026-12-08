"""Desktop launcher: what the installed app runs (Kosh.exe, Kosh.app, Linux `Kosh`).

- If Kosh is already running, open the browser at it and exit.
- Otherwise start the server on 127.0.0.1, port 8000 (or a free port if 8000
  is taken), open the browser as soon as it answers, and do the first-run data
  load in the background (the browser shows a "getting ready" page meanwhile).
- Stop: "Quit Kosh" in the web app (all systems), closing the console window
  (Windows; its title says so), or Ctrl+C in a terminal.

From the repo, `python -m kosh launch` runs the same thing with the repo's
`data/` folder. The installed app keeps its data in the per-user folder
(config.user_data_dir())."""

import argparse
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from logging.handlers import RotatingFileHandler
from typing import Optional

from . import __version__, config

log = logging.getLogger("kosh.launcher")

DEFAULT_PORT = 8000
HOST = "127.0.0.1"
STATE_FILE = config.DATA_DIR / "running.json"
WINDOW_TITLE = "Kosh is running – close this window to stop"

# never send localhost checks through a system/corporate proxy
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _say(msg: str = "") -> None:
    if sys.stdout is not None:
        print(msg, flush=True)


# ---------------------------------------------------------------- finding a running Kosh / a port

def health(port: int, timeout: float = 1.0) -> Optional[dict]:
    """Kosh's /api/health on this port, or None if nothing (or something else) answers."""
    try:
        with _opener.open(f"http://{HOST}:{port}/api/health", timeout=timeout) as r:
            data = json.load(r)
        return data if isinstance(data, dict) and data.get("app") == "kosh" else None
    except Exception:
        return None


def running_port(extra: Optional[int] = None) -> Optional[int]:
    candidates = []
    try:
        candidates.append(int(json.loads(STATE_FILE.read_text())["port"]))
    except Exception:
        pass
    candidates += [p for p in (extra, DEFAULT_PORT) if p]
    for port in dict.fromkeys(candidates):
        if health(port):
            return port
    return None


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        if s.connect_ex((HOST, port)) == 0:
            return False  # something is listening
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind((HOST, port))
        return True
    except OSError:
        return False


def pick_port(wanted: Optional[int]) -> int:
    if wanted and port_free(wanted):
        return wanted
    if wanted and wanted != DEFAULT_PORT:
        raise SystemExit(f"Port {wanted} is in use.")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def _write_state(port: int) -> None:
    try:
        STATE_FILE.write_text(json.dumps({"port": port, "pid": os.getpid(), "version": __version__}))
    except OSError:
        log.warning("could not write %s", STATE_FILE)


def _clear_state() -> None:
    try:
        if json.loads(STATE_FILE.read_text()).get("pid") == os.getpid():
            STATE_FILE.unlink()
    except (OSError, ValueError):
        pass


# ---------------------------------------------------------------- console / logging

def _fix_streams() -> None:
    """Windowed builds can have no stdout/stderr; redirected output on Windows
    may not be able to encode every character. Neither should crash Kosh."""
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if stream is None:
            setattr(sys, name, open(os.devnull, "w"))
        else:
            try:
                stream.reconfigure(errors="replace", line_buffering=True)
            except (AttributeError, ValueError):
                pass


def _windows_console() -> None:
    """Title the console window and turn off QuickEdit (a stray click in the
    window would otherwise pause Kosh until a key is pressed)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        k32 = ctypes.windll.kernel32
        k32.SetConsoleTitleW(WINDOW_TITLE)
        handle = k32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(handle, ctypes.byref(mode)):
            ENABLE_QUICK_EDIT_MODE, ENABLE_EXTENDED_FLAGS = 0x0040, 0x0080
            k32.SetConsoleMode(handle, (mode.value | ENABLE_EXTENDED_FLAGS) & ~ENABLE_QUICK_EDIT_MODE)
    except Exception:
        pass


def _setup_logging() -> None:
    config.ensure_dirs()
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = RotatingFileHandler(config.LOG_DIR / "kosh.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(fh)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per request is too much for the log file
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    root.addHandler(console)


def _pause_if_console() -> None:
    """On Windows the console closes as soon as Kosh exits; keep an error visible."""
    if sys.platform == "win32" and sys.stdin is not None and sys.stdin.isatty():
        try:
            input("\nPress Enter to close this window.")
        except Exception:
            pass


# ---------------------------------------------------------------- self-check (used by the release smoke test)

_TINY_PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)


def self_check() -> int:
    """Exercise the parts of the bundle that load files or native code lazily."""
    import io
    import ssl
    import tempfile

    failures = []

    def check(name, fn):
        try:
            detail = fn()
            _say(f"ok    {name}{': ' + str(detail) if detail else ''}")
        except Exception as e:  # noqa: BLE001
            failures.append(name)
            _say(f"FAIL  {name}: {type(e).__name__}: {e}")

    def pdfium():
        import pypdfium2

        return f"{len(pypdfium2.PdfDocument(_TINY_PDF))} page"

    def cas_parser():
        import casparser
        from casparser.exceptions import ParserException

        fd, path = tempfile.mkstemp(suffix=".pdf")
        with os.fdopen(fd, "wb") as f:
            f.write(_TINY_PDF)
        try:
            casparser.read_cas_pdf(path, "")
        except ParserException as e:  # expected: a blank page isn't a CAS
            return f"rejects a blank PDF ({type(e).__name__})"
        finally:
            os.remove(path)
        raise RuntimeError("a blank PDF was accepted as a CAS")

    def isin_db():
        from casparser_isin import MFISINDb
        from casparser_isin.utils import get_isin_db_path

        if not get_isin_db_path().is_file():
            raise FileNotFoundError(get_isin_db_path())
        with MFISINDb() as db:
            db.direct_isin_lookup("INF179K01608")  # fails if the bundled database is missing/empty
        return get_isin_db_path().name

    def excel():
        from openpyxl import Workbook, load_workbook

        buf = io.BytesIO()
        wb = Workbook()
        wb.active["A1"] = "₹1,00,000"
        wb.save(buf)
        return load_workbook(io.BytesIO(buf.getvalue())).active["A1"].value

    def tls():
        import certifi
        import httpx

        ssl.create_default_context(cafile=certifi.where())
        httpx.Client().close()
        return os.path.basename(certifi.where())

    def files():
        missing = [str(p) for p in (config.WEB_DIST / "index.html", config.SNAPSHOT_DIR / "prices.csv",
                                    config.SNAPSHOT_DIR / "instruments.csv") if not p.is_file()]
        if missing:
            raise FileNotFoundError(", ".join(missing))
        return "web app and market snapshot bundled"

    def database():
        from .db import init_db, session_scope
        from .models import Setting

        init_db()
        with session_scope() as s:
            s.get(Setting, "arn")
        return str(config.DB_PATH)

    for name, fn in (("bundled files", files), ("pdfium", pdfium), ("casparser", cas_parser),
                     ("casparser ISIN database", isin_db), ("excel export", excel), ("tls", tls),
                     ("database", database)):
        check(name, fn)
    _say("self-check " + ("failed: " + ", ".join(failures) if failures else "passed"))
    return 1 if failures else 0


# ---------------------------------------------------------------- run

def _prepare(app, auto_refresh: bool) -> None:
    """First-run data load (market data + demo clients), then the daily refresh."""
    from .__main__ import _first_run_setup

    try:
        _first_run_setup()
    except Exception:
        log.exception("first-run setup failed")
        _say("Could not finish loading market data; Kosh will try again this evening.")
    finally:
        app.state.ready = True
        log.info("ready")
    if auto_refresh:
        from .marketdata.jobs import start_scheduler

        start_scheduler()


def open_browser(url: str) -> None:
    if config.FROZEN and sys.platform.startswith("linux"):
        # PyInstaller points LD_LIBRARY_PATH at the bundle; the browser must not inherit it
        orig = os.environ.get("LD_LIBRARY_PATH_ORIG")
        if orig is None:
            os.environ.pop("LD_LIBRARY_PATH", None)
        else:
            os.environ["LD_LIBRARY_PATH"] = orig
    try:
        webbrowser.open(url)
    except Exception:
        log.warning("could not open the browser")


def _open_browser_when_up(url: str, port: int, timeout: float = 120) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if health(port):
            open_browser(url)
            return
        time.sleep(0.3)


def _instructions(url: str) -> None:
    _say(f"Kosh {__version__} is running at {url}")
    _say("Your browser opens Kosh. If it doesn't, type that address into your browser.\n")
    if sys.platform == "win32":
        _say("To stop Kosh: close this window, or click \"Quit Kosh\" in Kosh.")
    else:
        _say("To stop Kosh: click \"Quit Kosh\" in Kosh, or press Ctrl+C here.")
    _say(f"Your data is saved in {config.DATA_DIR}\n")


def run(port: Optional[int] = None, browser: bool = True, auto_refresh: bool = True) -> int:
    existing = running_port(port)
    if existing:
        url = f"http://{HOST}:{existing}"
        _say(f"Kosh is already running at {url}. Opening it in your browser.")
        if browser:
            open_browser(url)
        return 0

    import uvicorn

    from .api.app import app
    from .db import init_db

    init_db()
    port = pick_port(port or DEFAULT_PORT)
    url = f"http://{HOST}:{port}"
    server = uvicorn.Server(uvicorn.Config(
        app, host=HOST, port=port, log_level="warning", log_config=None, access_log=False,
        timeout_graceful_shutdown=5,
    ))

    def quit_kosh() -> None:
        server.should_exit = True

    app.state.ready = False
    app.state.quit = quit_kosh
    _write_state(port)
    log.info("Kosh %s starting on %s, data in %s", __version__, url, config.DATA_DIR)
    _instructions(url)
    threading.Thread(target=_prepare, args=(app, auto_refresh), daemon=True, name="kosh-prepare").start()
    if browser:
        threading.Thread(target=_open_browser_when_up, args=(url, port), daemon=True, name="kosh-browser").start()
    try:
        server.run()
    finally:
        _clear_state()
        try:
            from .marketdata.jobs import stop_history

            stop_history()
        except Exception:
            pass
        log.info("Kosh stopped")
        _say("Kosh has stopped.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    _fix_streams()
    ap = argparse.ArgumentParser(prog="Kosh", description="Start Kosh and open it in the browser.")
    ap.add_argument("--port", type=int, help=f"port to use (default {DEFAULT_PORT}, or a free one)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the browser")
    ap.add_argument("--no-auto-refresh", action="store_true", help="don't refresh market data each evening")
    ap.add_argument("--self-check", action="store_true", help="check the installation and exit")
    ap.add_argument("--version", action="version", version=f"Kosh {__version__}")
    args = ap.parse_args(argv)
    _windows_console()
    try:
        _setup_logging()
        if args.self_check:
            return self_check()
        return run(args.port, browser=not args.no_browser, auto_refresh=not args.no_auto_refresh)
    except KeyboardInterrupt:
        return 0
    except SystemExit as e:
        if e.code not in (0, None):
            reason = e.code if isinstance(e.code, str) else f"see {config.LOG_DIR / 'kosh.log'}"
            _say(f"\nKosh could not start: {reason}")
            _pause_if_console()
        raise
    except Exception as e:
        log.exception("Kosh failed")
        _say(f"\nKosh could not start: {e}\nDetails are in {config.LOG_DIR / 'kosh.log'}")
        _pause_if_console()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
