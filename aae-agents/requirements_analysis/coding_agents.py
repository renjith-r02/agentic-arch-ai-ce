"""Coding agents of a project: which of them it supports, and the files to copy into a repository to set one up."""

from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .agent_setup import DEFAULT_MCP_URL, McpConnection, ProjectInfo, RepositoryInfo, SetupInputError, generate_setup
from .errors import NotFound, ServiceError
from .tickets import CODING_CLIENTS, Agent

if TYPE_CHECKING:
    from .service import AnalysisService

logger = logging.getLogger(__name__)

# aae-agents/requirements_analysis/coding_agents.py -> the repository root holds aae-mcp next to aae-agents
DEFAULT_MCP_DIRECTORY = str(Path(__file__).resolve().parents[2] / "aae-mcp")


class CodingAgents:
    """Supported coding agents per project, and the generated setup files."""

    def __init__(self, host: AnalysisService) -> None:
        self._host = host

    def _coding_agents(self) -> list[Agent]:
        return [a for a in self._host.tickets.agents() if a.is_coding_agent]

    def overview(self, project_id: str) -> dict[str, Any]:
        """Every coding agent with `supported`: enabled and chosen for the project (all enabled ones by default)."""
        self._host.project(project_id)
        chosen = self._host.projects.coding_agents(project_id)
        agents = [
            {**a.model_dump(), "supported": a.enabled and (chosen is None or a.id in chosen)}
            for a in self._coding_agents()
        ]
        return {"configured": chosen is not None, "agents": agents}

    def set_supported(self, project_id: str, agent_ids: list[str] | None, by: str) -> dict[str, Any]:
        """Choose the coding agents a project supports (None goes back to "every enabled coding agent").

        Raises:
            ServiceError: An id is not a coding agent.
        """
        self._host.project(project_id)
        if agent_ids is not None:
            known = {a.id for a in self._coding_agents()}
            unknown = [i for i in agent_ids if i not in known]
            if unknown:
                raise ServiceError(f"not coding agents: {', '.join(unknown)}")
            agent_ids = list(dict.fromkeys(agent_ids))
        self._host.projects.set_coding_agents(project_id, agent_ids, by)
        return self.overview(project_id)

    def setup_files(
        self,
        project_id: str,
        client: str,
        *,
        repository_id: str | None = None,
        transport: str = "http",
        mcp_url: str | None = None,
        mcp_dir: str | None = None,
    ) -> dict[str, Any]:
        """The files to copy into a repository so a coding tool works with AAE on this project.

        Args:
            project_id: The AAE project.
            client: The coding tool: one of `CODING_CLIENTS`.
            repository_id: A repository of the project to make the files specific to, or None.
            transport: ``http`` (default: it connects to the MCP endpoint of the running `aae start` server) or ``stdio`` (the tool starts aae-mcp from a source checkout while AAE is not running).
            mcp_url: The URL of the running MCP server (``http`` only); a local default when omitted.
            mcp_dir: The aae-mcp directory (``stdio`` only); this installation's when omitted.

        Raises:
            NotFound: The project or the repository does not exist.
            ServiceError: The tool or the connection is not acceptable.
        """
        project = self._host.project(project_id)
        if client not in CODING_CLIENTS:
            raise ServiceError(f"client must be one of {list(CODING_CLIENTS)}")
        if transport not in ("stdio", "http"):
            raise ServiceError("transport must be 'stdio' or 'http'")
        connection = McpConnection(
            "http" if transport == "http" else "stdio", mcp_dir or DEFAULT_MCP_DIRECTORY, mcp_url or DEFAULT_MCP_URL
        )
        repository = self._repository(project_id, repository_id)
        supported = [a for a in self.overview(project_id)["agents"] if a["supported"]]
        own = next((a["name"] for a in supported if a["client"] == client), client.capitalize())
        try:
            files = generate_setup(
                client,
                ProjectInfo(project.id, project.name, project.acronym, project.description),
                repository,
                connection,
                (own, [a["name"] for a in supported]),
            )
        except SetupInputError as exc:
            raise ServiceError(str(exc)) from exc
        return {
            "client": client,
            "agent": own,
            "files": [asdict(f) for f in files],
            "notes": self._notes(client, supported),
        }

    def _repository(self, project_id: str, repository_id: str | None) -> RepositoryInfo | None:
        if not repository_id:
            return None
        try:
            repo = self._host.repos.get(project_id, repository_id)
        except Exception as exc:  # noqa: BLE001 -- the repository layer raises its own error types; they all mean "not found" here
            raise NotFound(str(exc)) from exc
        return RepositoryInfo(repo.name, repo.path, repo.remote_url, repo.branch, tuple(repo.stacks), repo.description)

    @staticmethod
    def _notes(client: str, supported: list[dict[str, Any]]) -> list[str]:
        notes = [
            "Copy each file to the path shown, in the root of the repository. "
            "The MCP server reads the AAE keys from aae-agents/.env."
        ]
        if client in ("antigravity", "other"):
            notes.append(
                "This tool's MCP configuration is not generated in its own format: "
                "paste the entry into its MCP settings and adapt the keys if needed."
            )
        if not any(a["client"] == client for a in supported):
            notes.append(
                f"No supported agent uses the '{client}' tool in this project: add one in Settings > Coding agents."
            )
        return notes


__all__ = ["CodingAgents", "DEFAULT_MCP_DIRECTORY"]
