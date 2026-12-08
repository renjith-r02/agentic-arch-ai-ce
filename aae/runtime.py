"""Start, stop and inspect the two local processes `aae start` runs: the embedded FalkorDB (code graph) and the AAE server (API + MCP + UI).
Each has a pid file in ~/.aae/run and a log in ~/.aae/logs. Qdrant and SQLite need no process: they live inside the AAE server."""
from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from aae import paths


class StartError(RuntimeError):
    pass


# ---- helpers ----------------------------------------------------------------------------------------------------------
def pidfile(name: str) -> Path:
    return paths.RUN / f"{name}.pid"


def logfile(name: str) -> Path:
    return paths.LOGS / f"{name}.log"


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def running_pid(name: str) -> int | None:
    """The pid of a process `aae start` launched, if it is still running (a stale pid file is removed)."""
    f = pidfile(name)
    try:
        pid = int(f.read_text().strip())
    except (OSError, ValueError):
        return None
    if alive(pid):
        return pid
    f.unlink(missing_ok=True)
    return None


def port_open(host: str, port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def _spawn(name: str, args: list[str], env: dict | None = None) -> int:
    paths.ensure()
    log = open(logfile(name), "ab")
    log.write(f"\n---- {time.strftime('%Y-%m-%d %H:%M:%S')} starting: {' '.join(args)}\n".encode())
    log.flush()
    proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, start_new_session=True)
    pidfile(name).write_text(str(proc.pid))
    return proc.pid


def _wait(check, seconds: float, pid: int | None = None) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        if pid is not None and not alive(pid):
            return False
        time.sleep(0.3)
    return False


def stop(name: str, timeout: float = 15) -> bool:
    """Stop a process started by `aae start` (SIGTERM, then SIGKILL). False when it was not running."""
    pid = running_pid(name)
    if pid is None:
        return False
    try:
        os.killpg(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        os.kill(pid, signal.SIGTERM)
    if not _wait(lambda: not alive(pid), timeout):
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    pidfile(name).unlink(missing_ok=True)
    return True


# ---- FalkorDB -------------------------------------------------------------------------------------------------------
def falkordb_binaries() -> tuple[str, str]:
    """redis-server and the FalkorDB module shipped by the `falkordblite` package."""
    try:
        import redislite
    except ImportError as e:
        raise StartError("the embedded FalkorDB is missing: pip install falkordblite") from e
    exe, module = redislite.__redis_executable__, redislite.__falkordb_module__
    if not (exe and Path(exe).is_file() and module and Path(module).is_file()):
        raise StartError("falkordblite has no FalkorDB server for this platform (it supports Linux and macOS). "
                         "Run FalkorDB yourself (docker run -p 6379:6379 falkordb/falkordb) and set RA_FALKORDB_HOST / RA_FALKORDB_PORT.")
    return exe, module


def falkordb_ping() -> bool:
    from requirements_analysis.config import settings

    try:
        from falkordb import FalkorDB

        FalkorDB(host=settings.falkordb_host, port=settings.falkordb_port, password=settings.falkordb_password, socket_timeout=2).list_graphs()
        return True
    except Exception:
        return False


def start_falkordb() -> str:
    """-> 'started' | 'running' (ours, already up) | 'external' (a FalkorDB we did not start answers on the port)."""
    from requirements_analysis.config import settings

    if running_pid("falkordb"):
        return "running"
    host, port = settings.falkordb_host, settings.falkordb_port
    if port_open(host, port):
        if falkordb_ping():
            return "external"
        raise StartError(f"port {port} is in use by something that is not FalkorDB. Free it or set RA_FALKORDB_PORT in {paths.ENV_FILE}.")
    exe, module = falkordb_binaries()
    data = settings.falkordb_dir
    data.mkdir(parents=True, exist_ok=True)
    args = [exe, "--port", str(port), "--bind", "127.0.0.1" if host in ("127.0.0.1", "localhost") else host, "--loadmodule", module,
            "--dir", str(data), "--dbfilename", "graph.rdb", "--save", "60 1", "--appendonly", "no", "--daemonize", "no"]
    if settings.falkordb_password:
        args += ["--requirepass", settings.falkordb_password]
    pid = _spawn("falkordb", args)
    if not _wait(falkordb_ping, 20, pid):
        stop("falkordb")
        raise StartError(f"FalkorDB did not start; see {logfile('falkordb')}")
    return "started"


# ---- AAE server (API + MCP + UI) ----------------------------------------------------------------------------------------
def server_address() -> tuple[str, int]:
    return os.environ.get("AAE_HOST", "127.0.0.1"), int(os.environ.get("AAE_PORT", "8100"))


def url(path: str = "") -> str:
    host, port = server_address()
    return f"http://{'127.0.0.1' if host in ('0.0.0.0', '') else host}:{port}{path}"


def health(timeout: float = 3) -> dict | None:
    try:
        with urllib.request.urlopen(url("/api/health"), timeout=timeout) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, OSError, ValueError):
        return None


def server_args() -> list[str]:
    host, port = server_address()
    return [sys.executable, "-m", "uvicorn", "aae.server:app", "--host", host, "--port", str(port), "--log-level", "info"]


def start_server() -> str:
    """-> 'started' | 'running'."""
    if running_pid("server"):
        return "running"
    host, port = server_address()
    if port_open("127.0.0.1" if host in ("0.0.0.0", "") else host, port):
        raise StartError(f"port {port} is already in use. Stop what uses it or start AAE on another port: AAE_PORT=8200 aae start")
    pid = _spawn("server", server_args())
    if not _wait(lambda: health() is not None, 90, pid):
        stop("server")
        raise StartError(f"the AAE server did not start; see {logfile('server')} (aae logs)")
    return "started"


def post(path: str, body: dict | None = None, timeout: float = 600) -> dict:
    req = urllib.request.Request(url(path), data=json.dumps(body or {}).encode(), method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read()).get("detail")
        except Exception:
            detail = e.reason
        raise StartError(f"{path}: {detail}") from e
