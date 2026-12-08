"""Where AAE keeps its files. Everything lives under AAE_HOME (default ~/.aae); delete that folder to start from scratch."""
from __future__ import annotations

import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("AAE_HOME") or Path.home() / ".aae").expanduser()
ENV_FILE = HOME / ".env"
RUN = HOME / "run"  # pid files
LOGS = HOME / "logs"


def ui_dir() -> Path | None:
    """The built web UI: bundled in the package (pip install), else aae-ui/dist in a source checkout."""
    for d in (PACKAGE / "ui", PACKAGE.parent / "aae-ui" / "dist"):
        if (d / "index.html").is_file():
            return d.resolve()
    return None


def ensure() -> None:
    for d in (HOME, RUN, LOGS):
        d.mkdir(parents=True, exist_ok=True)
