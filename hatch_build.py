"""Build hook: put the built React UI into the package (aae/ui) so `pip install aae` needs no Node.js.

Uses aae-ui/dist when it is there, otherwise runs `npm ci && npm run build` (needs Node.js 20+ on the machine that builds the package).
An editable install (`pip install -e .`) skips this: the server then serves aae-ui/dist directly. Set AAE_SKIP_UI_BUILD=1 to build without the UI."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class UiBuildHook(BuildHookInterface):
    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict) -> None:
        if version == "editable" or os.environ.get("AAE_SKIP_UI_BUILD") == "1":
            return
        root = Path(self.root)
        target = root / "aae" / "ui"
        if (target / "index.html").is_file():
            return  # already bundled (e.g. building the wheel from an sdist)
        ui, dist = root / "aae-ui", root / "aae-ui" / "dist"
        if not (dist / "index.html").is_file():
            npm = shutil.which("npm")
            if not npm:
                raise RuntimeError("Building the AAE package needs the web UI: install Node.js 20+ (npm), or build it first: cd aae-ui && npm ci && npm run build")
            subprocess.run([npm, "ci" if (ui / "package-lock.json").exists() else "install"], cwd=ui, check=True)
            subprocess.run([npm, "run", "build"], cwd=ui, check=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(dist, target)
