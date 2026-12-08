"""The single local AAE server: the HTTP API (/api), the MCP server for coding agents (/mcp) and the web UI (/), in one process.

One process matters: the embedded Qdrant store can be opened by one process only, so the API and the MCP tools share one AnalysisService.
Run it with `aae start` (background) or `aae start --foreground`; uvicorn target: ``aae.server:app``."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from aae.paths import ui_dir

RESERVED = ("api/", "mcp", "docs", "redoc", "openapi.json")


def create() -> FastAPI:
    from aae_api.main import create_app
    from aae_mcp import server as mcp_server
    from requirements_analysis.service import AnalysisService

    api = create_app(auto_sync=os.getenv("AAE_AUTO_SYNC", "1") != "0")
    inner_lifespan = api.router.lifespan_context

    # ---- MCP (streamable HTTP) at /mcp, served by the same process and the same service -------------------------------
    mcp = mcp_server.mcp
    mcp_app = mcp.streamable_http_app(streamable_http_path="/mcp", host=os.getenv("AAE_HOST", "127.0.0.1"))
    api.router.routes.extend(r for r in mcp_app.routes if getattr(r, "path", "") == "/mcp")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        svc = AnalysisService()  # opens SQLite, the embedded Qdrant store and (lazily) FalkorDB
        app.state.service = svc
        mcp_server.set_service(svc)
        async with mcp.session_manager.run(), inner_lifespan(app):
            yield

    api.router.lifespan_context = lifespan

    # ---- the web UI (the built React app) -----------------------------------------------------------------------------
    ui = ui_dir()

    @api.get("/{path:path}", include_in_schema=False)
    def web_ui(path: str):
        if path.startswith(RESERVED):
            raise HTTPException(404)
        if ui is None:
            raise HTTPException(404, "The web UI is not built. In a source checkout run: cd aae-ui && npm install && npm run build")
        file = (ui / path).resolve()
        if path and file.is_file() and ui in file.parents:
            return FileResponse(file)
        return FileResponse(ui / "index.html")  # client-side routes (/projects, /requirements/...)

    return api


app = create()
