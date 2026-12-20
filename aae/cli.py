"""`aae`: run AAE on your machine with nothing but Python.

    aae init        create ~/.aae/.env and ask for an LLM API key
    aae ingest      load the business-analysis knowledge base (once)
    aae start       start FalkorDB + the AAE server (UI, API and MCP) in the background
    aae stop        stop them
    aae status | restart | logs | open | doctor | mcp | ra ...
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import webbrowser

import typer

from aae import paths

app = typer.Typer(no_args_is_help=True, add_completion=False, rich_markup_mode=None,
                  help="AAE (Agentic Architecture Evolution), local edition. Data lives in ~/.aae (AAE_HOME).")

ENV_TEMPLATE = """# AAE settings (read by `aae start`, the server and the `aae ra` commands). Real environment variables win.
# LLM credentials: at least one is needed to analyse requirements. Keys can also be saved later in the UI (Settings).
ANTHROPIC_API_KEY={anthropic}
GEMINI_API_KEY={gemini}
# auto = whichever key is set (Anthropic first); or anthropic | gemini
RA_LLM_PROVIDER=auto

# Who you are in the UI (default: your git user.name / user.email)
# RA_USER_NAME=
# RA_USER_EMAIL=

# Optional overrides (defaults shown)
# RA_LLM_MODEL=claude-sonnet-5-5
# RA_GEMINI_MODEL=gemini-3.5-flash-lite
# RA_DB_PATH=~/.aae/data/aae.db          SQLite file with all project data
# RA_QDRANT_PATH=~/.aae/qdrant           embedded Qdrant (no server)
# RA_QDRANT_URL=                         set to use a Qdrant server instead, e.g. http://localhost:6333
# RA_FALKORDB_PORT=6379                  embedded FalkorDB started by `aae start`
# RA_TEST_EXECUTION_ENABLED=false        true lets "Run test cases" execute the code of your registered repositories on this machine
# RA_TEST_TIMEOUT_SECONDS=600            limit per repository and test tool
# RA_CGC_COMMAND=cgc                     CodeGraphContext, for repository scans (uv tool install codegraphcontext)
# AAE_PORT=8100                          (environment variable) port of the UI / API / MCP server
"""


def _ok(msg: str) -> None:
    typer.secho(f"  ✓ {msg}", fg="green")


def _warn(msg: str) -> None:
    typer.secho(f"  ! {msg}", fg="yellow")


def _fail(msg: str) -> None:
    typer.secho(f"  ✗ {msg}", fg="red")


def _die(msg: str) -> None:
    typer.secho(msg, fg="red", err=True)
    raise typer.Exit(1)


# ---- setup ----------------------------------------------------------------------------------------------------------------
@app.command()
def init(anthropic_key: str = typer.Option(None, help="Anthropic API key (asked for when omitted)"),
         gemini_key: str = typer.Option(None, help="Google Gemini API key"),
         yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask anything; keys can be added later"),
         force: bool = typer.Option(False, help="Overwrite an existing ~/.aae/.env")):
    """Create ~/.aae and its .env file (your API keys and settings)."""
    paths.ensure()
    if paths.ENV_FILE.exists() and not force:
        _ok(f"{paths.ENV_FILE} already exists (edit it, or run `aae init --force` to recreate it)")
        return
    if not yes and anthropic_key is None and gemini_key is None:
        typer.echo("An LLM API key is needed to analyse requirements (press Enter to skip; you can add it later in the UI → Settings).")
        anthropic_key = typer.prompt("  Anthropic API key", default="", hide_input=True, show_default=False)
        if not anthropic_key:
            gemini_key = typer.prompt("  Gemini API key", default="", hide_input=True, show_default=False)
    paths.ENV_FILE.write_text(ENV_TEMPLATE.format(anthropic=anthropic_key or "", gemini=gemini_key or ""))
    paths.ENV_FILE.chmod(0o600)
    _ok(f"wrote {paths.ENV_FILE}")
    typer.echo("Next: aae ingest && aae start")


@app.command()
def ingest(recreate: bool = typer.Option(False, help="Drop the knowledge collection and load it again"),
           file: str = typer.Option(None, help="Another knowledge-base Markdown file in the same format")):
    """Load the business-analysis knowledge base into Qdrant (once; embeddings are computed locally, no API cost).
    The first run downloads the embedding model (~130 MB)."""
    from aae import runtime

    paths.ensure()
    if runtime.running_pid("server") or runtime.health(timeout=1):
        if file:
            _die("--file needs the server stopped (aae stop): the running server holds the local Qdrant store")
        typer.echo("AAE is running: ingesting through the server ...")
        r = runtime.post("/api/knowledge/ingest", {"recreate": recreate})
    else:
        from pathlib import Path

        from requirements_analysis.ingestion.load import ingest_knowledge

        typer.echo("Embedding the knowledge base locally (the first run downloads the embedding model) ...")
        r = ingest_knowledge(recreate=recreate, file=Path(file) if file else None)
    _ok(f"indexed {r['indexed']} chunks into '{r['collection']}' ({r['total']} in total)")


# ---- run ---------------------------------------------------------------------------------------------------------------------
@app.command()
def start(foreground: bool = typer.Option(False, "--foreground", "-f", help="Run the server in this terminal (Ctrl+C stops it)"),
          open_browser: bool = typer.Option(False, "--open", help="Open the UI in the browser when it is up")):
    """Start AAE: the embedded FalkorDB and the AAE server (web UI, API and MCP) on http://127.0.0.1:8100."""
    from aae import runtime

    paths.ensure()
    if not paths.ENV_FILE.exists():
        _warn(f"no {paths.ENV_FILE} yet: run `aae init` to add your LLM API key (or add it in the UI → Settings)")
    if paths.ui_dir() is None:
        _warn("the web UI is not built (source checkout?): cd aae-ui && npm install && npm run build. The API and MCP still work.")
    try:
        state = runtime.start_falkordb()
        _ok(f"FalkorDB {'started' if state == 'started' else 'already running' if state == 'running' else 'found (not started by aae)'} "
            f"on port {_settings().falkordb_port}")
        if foreground:
            typer.echo(f"Starting the AAE server on {runtime.url()} (Ctrl+C to stop) ...")
            os.execv(sys.executable, runtime.server_args())
        state = runtime.start_server()
    except runtime.StartError as e:
        _die(f"Could not start AAE: {e}")
    _ok(f"AAE server {'started' if state == 'started' else 'already running'}")
    _summary(runtime.health())
    if open_browser:
        webbrowser.open(runtime.url("/"))


@app.command()
def stop():
    """Stop the AAE server and the embedded FalkorDB (your data stays in ~/.aae)."""
    from aae import runtime

    stopped_server = runtime.stop("server")
    stopped_graph = runtime.stop("falkordb")
    (_ok if stopped_server else _warn)("AAE server stopped" if stopped_server else "AAE server was not running")
    (_ok if stopped_graph else _warn)("FalkorDB stopped" if stopped_graph else "FalkorDB was not running (or was not started by aae)")


@app.command()
def restart(open_browser: bool = typer.Option(False, "--open", help="Open the UI in the browser")):
    """Stop and start again (after changing ~/.aae/.env or the embedding model)."""
    stop()
    time.sleep(0.5)
    start(foreground=False, open_browser=open_browser)


@app.command()
def status():
    """Is AAE running, and is everything it needs available?"""
    from aae import runtime

    pid = runtime.running_pid("server")
    h = runtime.health(timeout=2)
    if h is None:
        _fail("AAE server: not running (aae start)" if not pid else f"AAE server: process {pid} is not answering (aae logs)")
    else:
        _ok(f"AAE server: running{f' (pid {pid})' if pid else ''} at {runtime.url()}")
    gpid = runtime.running_pid("falkordb")
    if runtime.falkordb_ping():
        _ok(f"FalkorDB: up on port {_settings().falkordb_port}{f' (pid {gpid})' if gpid else ' (not started by aae)'}")
    else:
        _fail("FalkorDB: down (aae start)")
    if h:
        _summary(h, header=False)


def _summary(h: dict | None, header: bool = True) -> None:
    from aae import runtime

    if not h:
        return
    llm = h.get("llm", {})
    chunks = h.get("knowledgeChunks", 0)
    (_ok if chunks else _warn)(f"knowledge base: {chunks} chunks" if chunks else "knowledge base: empty, run `aae ingest`")
    (_ok if any(llm.values()) else _warn)("LLM key: " + (", ".join(k for k, v in llm.items() if v) or "none in ~/.aae/.env (add one in the UI → Settings)"))
    cgc = h.get("codeGraphContext", "")
    (_ok if cgc == "installed" else _warn)(f"CodeGraphContext: {cgc} (only needed to scan repositories)")
    if header:
        typer.echo("")
        typer.secho(f"  Web UI   {runtime.url('/')}", bold=True)
        typer.echo(f"  API      {runtime.url('/docs')}")
        typer.echo(f"  MCP      {runtime.url('/mcp')}   (aae mcp shows how to connect a coding agent)")
        typer.echo("  Stop     aae stop")


@app.command()
def logs(name: str = typer.Argument("server", help="server | falkordb"),
         follow: bool = typer.Option(False, "--follow", "-f", help="Keep printing new lines"),
         lines: int = typer.Option(60, "--lines", "-n")):
    """Show the log of the AAE server (or FalkorDB)."""
    from aae import runtime

    f = runtime.logfile(name)
    if not f.exists():
        _die(f"no log yet: {f}")
    if shutil.which("tail"):
        os.execvp("tail", ["tail", "-n", str(lines)] + (["-f"] if follow else []) + [str(f)])
    typer.echo("\n".join(f.read_text(errors="replace").splitlines()[-lines:]))


@app.command(name="open")
def open_():
    """Open the web UI in the browser."""
    from aae import runtime

    if runtime.health(timeout=1) is None:
        _die("AAE is not running: aae start")
    webbrowser.open(runtime.url("/"))


@app.command()
def mcp(stdio: bool = typer.Option(False, "--stdio", help="Serve MCP over stdio instead (only while `aae start` is NOT running)")):
    """How to connect Claude Code (or another MCP client) to AAE. The running server serves MCP at /mcp."""
    from aae import runtime

    if stdio:
        if runtime.health(timeout=1) is not None:
            _die("AAE is running and owns the local Qdrant store: connect your client to " + runtime.url("/mcp") + " instead")
        from aae_mcp.server import main as mcp_main

        sys.argv = ["aae-mcp"]
        mcp_main()
        return
    endpoint = runtime.url("/mcp")
    typer.echo(f"AAE serves MCP (streamable HTTP) at {endpoint} while `aae start` is running.\n")
    typer.echo("Claude Code:")
    typer.echo(f"  claude mcp add --transport http aae {endpoint}\n")
    typer.echo("Or add to .mcp.json in your project:")
    typer.echo('  {"mcpServers": {"aae": {"type": "http", "url": "' + endpoint + '"}}}')


@app.command()
def doctor():
    """Check the installation: Python, folders, keys, knowledge base, FalkorDB, CodeGraphContext and the UI."""
    from aae import runtime

    ok = True
    v = sys.version_info
    (_ok if v >= (3, 13) else _fail)(f"Python {v.major}.{v.minor}.{v.micro}" + ("" if v >= (3, 13) else " (3.13 or newer is required)"))
    ok &= v >= (3, 13)
    _ok(f"data folder {paths.HOME}")
    if paths.ENV_FILE.exists():
        _ok(f"settings {paths.ENV_FILE}")
    else:
        _warn(f"no {paths.ENV_FILE}: run `aae init`")
    s = _settings()
    keys = [k for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY") if os.getenv(k)]
    (_ok if keys else _warn)("LLM key: " + (", ".join(keys) if keys else "none (aae init, or the UI → Settings)"))
    (_ok if paths.ui_dir() else _warn)(f"web UI: {paths.ui_dir() or 'not built (cd aae-ui && npm install && npm run build)'}")
    try:
        runtime.falkordb_binaries()
        _ok("embedded FalkorDB available")
    except runtime.StartError as e:
        _warn(str(e))
    from requirements_analysis.repos.cgc import find_cgc

    (_ok if find_cgc() else _warn)("CodeGraphContext: " + (find_cgc() or "not installed; needed only to scan repositories: uv tool install codegraphcontext"))
    h = runtime.health(timeout=1)
    if h:
        _ok(f"AAE is running at {runtime.url()}")
        _summary(h, header=False)
    else:
        typer.echo(f"  - AAE is not running (aae start); SQLite database: {s.db_path}")
    raise typer.Exit(0 if ok else 1)


def _settings():
    from requirements_analysis.config import settings

    return settings


# The requirements-analysis commands (analyze a document from the command line, list / adjust / export runs, search the knowledge base).
def _ra():
    from requirements_analysis.cli import app as ra_app

    return ra_app


app.add_typer(_ra(), name="ra", help="Requirements-analysis commands: analyze, runs, list, adjust, export, search (run while `aae start` is stopped)")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
