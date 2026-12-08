"""Run CodeGraphContext (`cgc`) against FalkorDB. CGC is installed as an isolated tool (its dependencies pin
protobuf/redis/mcp versions that must not leak into this environment): `uv tool install codegraphcontext`."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Callable

from ..config import settings
from .graph import graph_name


class CgcError(Exception):
    pass


def find_cgc() -> str | None:
    """Path of the cgc executable (PATH, ~/.local/bin, or RA_CGC_COMMAND)."""
    cmd = settings.cgc_command
    if os.path.sep in cmd:
        return cmd if Path(cmd).exists() else None
    return shutil.which(cmd) or (str(p) if (p := Path.home() / ".local" / "bin" / cmd).exists() else None)


def cgc_env(project_id: str) -> dict[str, str]:
    env = dict(os.environ)
    env.update(FALKORDB_HOST=settings.falkordb_host, FALKORDB_PORT=str(settings.falkordb_port),
               FALKORDB_GRAPH_NAME=graph_name(project_id), CGC_RUNTIME_DB_TYPE="falkordb-remote")
    if settings.falkordb_password:
        env["FALKORDB_PASSWORD"] = settings.falkordb_password
    env.setdefault("NO_COLOR", "1")
    return env


_ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*(.*?)\s*\|\s*$")


def parse_summary(output: str) -> dict:
    """The 'CGC Index Execution Summary' table -> {metric: value} (wrapped values are joined)."""
    out: dict[str, str] = {}
    last = None
    for line in output.splitlines():
        m = _ROW.match(line)
        if not m or set(line) <= set("|-+ "):
            continue
        k, v = m.group(1).strip(), m.group(2)
        if k == "Metric":
            continue
        if k:
            out[k] = v
            last = k
        elif last:
            out[last] += " " + v
    return out


def index_repository(project_id: str, path: Path, on_line: Callable[[str], None] = lambda _: None,
                     force: bool = False) -> dict:
    """`cgc index <path>` into the project's graph. Returns the parsed summary table + timing."""
    exe = find_cgc()
    if not exe:
        raise CgcError("CodeGraphContext (cgc) is not installed. Run: uv tool install codegraphcontext")
    args = [exe, "--database", "falkordb-remote", "index", str(path), "--no-progress"] + (["--force"] if force else [])
    start = time.monotonic()
    try:
        proc = subprocess.Popen(args, env=cgc_env(project_id), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                cwd=str(path) if Path(path).is_dir() else None)
    except OSError as e:
        raise CgcError(f"could not start cgc: {e}") from e
    lines: list[str] = []
    try:
        assert proc.stdout is not None
        deadline = start + settings.cgc_timeout_seconds
        for line in proc.stdout:
            line = line.rstrip()
            lines.append(line)
            if line.strip():
                on_line(line)
            if time.monotonic() > deadline:
                proc.kill()
                raise CgcError(f"cgc timed out after {settings.cgc_timeout_seconds}s")
        code = proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()
    text = "\n".join(lines)
    if code != 0 or "Successfully finished indexing" not in text and "Error" in text:
        tail = "\n".join(l for l in lines[-12:] if l.strip())
        raise CgcError(f"cgc exited with code {code}:\n{tail}")
    return {"seconds": round(time.monotonic() - start, 2), "table": parse_summary(text)}
