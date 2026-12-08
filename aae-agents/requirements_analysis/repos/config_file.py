""".aae-repo.config: a small JSON file at the root of an onboarded repository that ties it to its AAE project."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from ..agent.models import now

FILENAME = ".aae-repo.config"
SCHEMA_VERSION = 1


class RepoConfigError(Exception):
    pass


@dataclass
class RepoConfig:
    project_id: str
    project_name: str = ""
    repository_id: str = ""
    repository_name: str = ""
    graph: str = ""
    created_at: str = ""
    schema_version: int = SCHEMA_VERSION

    def to_json(self) -> str:
        return json.dumps({"schemaVersion": self.schema_version, "projectId": self.project_id,
                           "projectName": self.project_name, "repositoryId": self.repository_id,
                           "repositoryName": self.repository_name, "graph": self.graph, "createdAt": self.created_at},
                          indent=2) + "\n"


def config_path(repo: Path) -> Path:
    return Path(repo) / FILENAME


def read_config(repo: Path) -> RepoConfig | None:
    p = config_path(repo)
    if not p.is_file():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return RepoConfig(project_id=d["projectId"], project_name=d.get("projectName", ""),
                          repository_id=d.get("repositoryId", ""), repository_name=d.get("repositoryName", ""),
                          graph=d.get("graph", ""), created_at=d.get("createdAt", ""),
                          schema_version=int(d.get("schemaVersion", SCHEMA_VERSION)))
    except (OSError, ValueError, KeyError) as e:
        raise RepoConfigError(f"{p} is not a valid {FILENAME}: {e}") from e


def write_config(repo: Path, cfg: RepoConfig) -> Path:
    """Write the file. Refuses to bind a repository that already belongs to a different project."""
    existing = read_config(repo)
    if existing and existing.project_id != cfg.project_id:
        raise RepoConfigError(f"{repo} already belongs to project '{existing.project_id}' (see {FILENAME}); "
                              "remove the file or onboard it to that project")
    cfg.created_at = existing.created_at if existing and existing.created_at else (cfg.created_at or now())
    p = config_path(repo)
    try:
        p.write_text(cfg.to_json(), encoding="utf-8")
    except OSError as e:
        raise RepoConfigError(f"cannot write {p}: {e}") from e
    return p
