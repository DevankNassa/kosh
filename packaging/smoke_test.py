"""Release smoke test for the packaged app.

Runs the built Kosh executable with a throwaway data folder and no browser:
self-check, start, wait until the server answers and the first-run data load
is done, check the web app and a few API routes, check that a second launch
finds the running copy, then stop it the way "Quit Kosh" does.

    python packaging/smoke_test.py dist/Kosh/Kosh              # Linux
    python packaging/smoke_test.py dist/Kosh.app/Contents/MacOS/Kosh
    python packaging/smoke_test.py "C:/.../Kosh/Kosh.exe"

Standard library only, so it runs on any CI runner."""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(url: str, method: str = "GET", headers: dict | None = None, timeout: float = 10):
    req = urllib.request.Request(url, method=method, headers=headers or {})
    with _opener.open(req, timeout=timeout) as r:
        return r.status, r.read()


def get_json(url: str):
    return json.loads(request(url)[1])


def health(base: str):
    try:
        return get_json(f"{base}/api/health")
    except Exception:
        return None


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("exe", type=Path)
    ap.add_argument("--start-timeout", type=float, default=120, help="seconds until the server answers")
    ap.add_argument("--ready-timeout", type=float, default=900, help="seconds until the first-run data load is done")
    args = ap.parse_args()

    exe = args.exe.resolve()
    if not exe.is_file():
        print(f"not found: {exe}")
        return 1
    data = Path(tempfile.mkdtemp(prefix="kosh-smoke-"))
    env = {**os.environ, "KOSH_DATA_DIR": str(data)}
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    console = data.parent / f"{data.name}.log"
    proc = None
    t0 = time.monotonic()

    def step(msg: str) -> None:
        print(f"[{time.monotonic() - t0:6.1f}s] {msg}", flush=True)

    try:
        step(f"self-check: {exe}")
        r = subprocess.run([str(exe), "--self-check"], env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=180)
        print(r.stdout + r.stderr)
        assert r.returncode == 0, f"self-check exited {r.returncode}"

        step(f"start on port {port}")
        with open(console, "wb") as out:
            proc = subprocess.Popen([str(exe), "--no-browser", "--no-auto-refresh", "--port", str(port)],
                                    env=env, stdout=out, stderr=subprocess.STDOUT)

        end = time.monotonic() + args.start_timeout
        while not health(base):
            assert proc.poll() is None, f"Kosh exited with {proc.returncode} before answering"
            assert time.monotonic() < end, "server did not answer in time"
            time.sleep(0.5)
        step(f"server answers: {health(base)}")

        if not health(base)["ready"]:
            try:
                request(f"{base}/")
            except urllib.error.HTTPError as e:
                assert e.code == 503 and b"getting ready" in e.read(), f"unexpected HTTP {e.code} while starting"
                step("'getting ready' page shown during the first-run data load")
        end = time.monotonic() + args.ready_timeout
        while not (health(base) or {}).get("ready"):
            assert proc.poll() is None, f"Kosh exited with {proc.returncode} during first-run setup"
            assert time.monotonic() < end, "first-run setup did not finish in time"
            time.sleep(2)
        step("first-run data load done")

        status, body = request(f"{base}/")
        assert status == 200 and b'id="root"' in body, f"web app not served (HTTP {status})"
        st = get_json(f"{base}/api/status")
        assert st["clients"] >= 1, f"no demo clients: {st['clients']}"
        assert st["app"]["can_quit"], "quit not available"
        assert Path(st["app"]["data_dir"]).resolve() == data.resolve(), st["app"]["data_dir"]
        market = st.get("market") or {}
        step(f"status ok: {st['clients']} clients; market data: "
             + ", ".join(f"{k}={'ok' if (market.get(k) or {}).get('ok') else 'failed'}"
                         for k in ("amfi", "nse", "snapshot") if k in market))
        clients = get_json(f"{base}/api/clients")
        assert len(clients) == st["clients"], "client list mismatch"
        dash = get_json(f"{base}/api/dashboard")
        assert dash, "empty dashboard"
        step("dashboard and client list ok")

        r = subprocess.run([str(exe), "--no-browser", "--port", str(port)], env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=60)
        assert r.returncode == 0 and "already running" in r.stdout, f"second launch: {r.returncode} {r.stdout}{r.stderr}"
        step("second launch found the running copy")

        status, _ = request(f"{base}/api/shutdown", method="POST", headers={"X-Kosh-Quit": "1"})
        assert status == 200
        code = proc.wait(timeout=60)
        assert code == 0, f"Kosh exited with {code} after quit"
        assert health(base) is None, "server still answering after quit"
        assert not (data / "running.json").exists(), "running.json left behind"
        step("quit ok")
        print("SMOKE TEST PASSED")
        return 0
    except AssertionError as e:
        print(f"SMOKE TEST FAILED: {e}")
        return 1
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=30)
        if console.exists():
            print("---- Kosh console output ----")
            print(console.read_text(encoding="utf-8", errors="replace"))
        log = data / "logs" / "kosh.log"
        if log.exists():
            print("---- kosh.log (last 40 lines) ----")
            print("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]))
        shutil.rmtree(data, ignore_errors=True)
        try:
            console.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
