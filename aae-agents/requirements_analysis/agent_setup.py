"""Files a developer copies into a repository so a coding agent works with AAE.

For one project (and optionally one of its repositories) and one coding tool this builds the instruction file the
tool reads
(``CLAUDE.md``, ``AGENTS.md`` or ``.github/copilot-instructions.md``) and the MCP configuration that connects the
tool to the AAE MCP server. Everything is pure text generation: nothing is written to disk.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Final, Literal

Transport = Literal["stdio", "http"]

DEFAULT_MCP_URL: Final = f"http://127.0.0.1:{os.environ.get('AAE_PORT', '8100')}/mcp"  # the MCP endpoint of `aae start`
SERVER_NAME: Final = "aae"
MAX_FIELD_LENGTH: Final = 500
_URL = re.compile(r"https?://\S+")

# client -> (instruction file, its description, MCP configuration file, its description)
_FILES: Final[dict[str, tuple[str, str, str, str]]] = {
    "claude": (
        "CLAUDE.md",
        "Instructions Claude Code reads in this repository.",
        ".mcp.json",
        "Connects Claude Code to the AAE MCP server.",
    ),
    "copilot": (
        ".github/copilot-instructions.md",
        "Instructions GitHub Copilot reads in this repository.",
        ".vscode/mcp.json",
        "Connects GitHub Copilot (VS Code) to the AAE MCP server.",
    ),
    "antigravity": (
        "AGENTS.md",
        "Instructions for coding agents, read by Antigravity and other tools.",
        "mcp_config.json",
        "MCP server entry to paste into Antigravity's MCP settings (raw config).",
    ),
    "other": (
        "AGENTS.md",
        "Instructions for coding agents, read by most tools.",
        "mcp.json",
        "MCP server entry: adapt the keys to your tool's MCP configuration.",
    ),
}


class SetupInputError(ValueError):
    """The URL, directory or tool asked for is not acceptable."""


@dataclass(frozen=True, slots=True)
class SetupFile:
    """One file to copy into the repository."""

    path: str
    description: str
    content: str


@dataclass(frozen=True, slots=True)
class ProjectInfo:
    """What the files say about the project."""

    id: str
    name: str
    acronym: str
    description: str = ""


@dataclass(frozen=True, slots=True)
class RepositoryInfo:
    """What the files say about the repository (optional)."""

    name: str
    path: str = ""
    remote_url: str = ""
    branch: str = ""
    stacks: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True, slots=True)
class McpConnection:
    """How the tool reaches the AAE MCP server: over HTTP at the running `aae start` server (default), or started over stdio from a source checkout."""

    transport: Transport = "http"
    directory: str = ""
    url: str = DEFAULT_MCP_URL

    def validate(self) -> None:
        """Raise `SetupInputError` for a URL that is not http(s) or a directory that is not one plain line."""
        if self.transport not in ("stdio", "http"):
            raise SetupInputError("transport must be 'stdio' or 'http'")
        if self.transport == "http" and not _URL.fullmatch(self.url):
            raise SetupInputError("the MCP URL must start with http:// or https:// and contain no spaces")
        if self.transport == "stdio" and (
            not self.directory.strip() or "\n" in self.directory or len(self.directory) > MAX_FIELD_LENGTH
        ):
            raise SetupInputError("the aae-mcp directory must be one line of at most 500 characters")


def _inline(text: str) -> str:
    """Text safe to put inside one line of Markdown: whitespace collapsed, backticks removed."""
    return " ".join(text.replace("`", "'").split())[:MAX_FIELD_LENGTH]


def _server_entry(client: str, connection: McpConnection) -> dict[str, object]:
    if connection.transport == "http":
        return {"type": "http", "url": connection.url} if client in ("claude", "copilot") else {"url": connection.url}
    args = ["--directory", connection.directory, "run", "aae-mcp"]
    entry: dict[str, object] = {"command": "uv", "args": args}
    return {"type": "stdio", **entry} if client in ("claude", "copilot") else entry


def mcp_config(client: str, connection: McpConnection) -> str:
    """The MCP configuration file for a tool, as JSON text."""
    connection.validate()
    key = "servers" if client == "copilot" else "mcpServers"
    return json.dumps({key: {SERVER_NAME: _server_entry(client, connection)}}, indent=2) + "\n"


def _repository_section(repository: RepositoryInfo | None) -> list[str]:
    if repository is None:
        return []
    lines = ["", "## This repository", "", f"- Name: **{_inline(repository.name)}**"]
    if repository.description:
        lines.append(f"- Purpose: {_inline(repository.description)}")
    if repository.remote_url:
        lines.append(f"- Remote: `{_inline(repository.remote_url)}`")
    if repository.branch:
        lines.append(f"- Branch: `{_inline(repository.branch)}`")
    if repository.stacks:
        lines.append(
            f"- Stacks: {', '.join(_inline(s) for s in repository.stacks)}. Their coding standards are binding."
        )
    return lines


def instructions(project: ProjectInfo, repository: RepositoryInfo | None, agent_name: str, supported: list[str]) -> str:
    """The instruction file text: how this agent works with AAE on this project (and repository)."""
    pid, acr, who = _inline(project.id), _inline(project.acronym), _inline(agent_name)
    lines = [
        f"# AAE: working on {_inline(project.name)}",
        "",
        f"This repository belongs to the AAE project **{_inline(project.name)}**",
        f'(`project_id="{pid}"`, id prefix `{acr}`).',
        "AAE manages the project's requirements, tasks, architect decisions, change plans, standards and mock-ups, and",
        f"serves them through its **MCP server `{SERVER_NAME}`** (configured in this repository).",
        "Prefer the MCP tools over guessing or reading its database.",
    ]
    if project.description:
        lines += ["", f"Project: {_inline(project.description)}"]
    lines += _repository_section(repository)
    lines += [
        "",
        "## Working a ticket",
        "",
        f'1. Your queue: `get_agent_work(project_id="{pid}", agent="{who}")`. Or work the ticket you are given',
        f"   (`TSK-{acr}-01`, `BUG-{acr}-01`).",
        f'2. `get_ticket(project_id="{pid}", key=...)`: the description, the **standards to follow**',
        "   (binding, at their tagged version) and its saved `analysis` (what implementing it changes: related code,",
        "   endpoints, steps, risks). Do not add behaviour the ticket does not ask for.",
        "3. For a requirement, call `get_requirement_context` first: the acceptance criteria, task and test-case",
        "   ids, the architect's decisions (binding), the change plan, matching code and the attached mock-ups.",
        f'4. `update_ticket(project_id="{pid}", key=..., status="in-progress", by="{who}")` when you start;',
        '   `status="done"` with a short `comment` when the work is finished and its tests pass.',
        f'5. When all tasks of a requirement are done: `set_requirement_status(project_id="{pid}", requirement_id=...,',
        f'   status="Implemented", by="{who}")`.',
        "6. Where the context says the brief is out of date, say so instead of working around it.",
        "",
        "## Working a whole requirement",
        "",
        "When a requirement is assigned to you, or you are asked to implement one, implement all of it, not one task:",
        "",
        f'1. `get_agent_requirements(project_id="{pid}", agent="{who}")` lists the requirements assigned to you.',
        "   Their tasks are also in your `get_agent_work` queue (`assigned_via` is `requirement`).",
        f'2. `get_requirement_work(project_id="{pid}", requirement_id=...)`: its tasks, quality tasks, test cases',
        f"   (`TC-{acr}-01`) and progress. Then `get_requirement_context` for the acceptance criteria, architect",
        "   decisions (binding), change plan and standards.",
        "3. Implement ALL the tasks, in order. Set a task `in-progress` (`update_ticket`) when you start it.",
        "4. Implement every test case and the quality tasks, and run the tests.",
        "5. As soon as a task's code and tests are done, mark it done:",
        f'   `complete_requirement_tasks(project_id="{pid}", requirement_id=..., keys=[...], by="{who}",',
        "   comment=...)`.",
        "   Never mark a task that is unfinished or untested.",
        "6. When it answers `requirement_ready: true`, set the requirement to `Implemented`",
        "   (`set_requirement_status`).",
        "   Leave a task you could not finish open and say why in a comment.",
        "",
        "## Ids",
        "",
        f"`REQ-{acr}-01` requirements, `TSK-{acr}-01` tasks, `BUG-{acr}-01` bugs, `TC-{acr}-01` test cases.",
        "Use these ids in commits and pull requests.",
        "",
        "## Never, unless the user explicitly asks in this conversation",
        "",
        "`delete_project`, `analyze_requirements` / `add_requirement` / `analyze_ticket` (they call an LLM and cost",
        "money), `scan_repository`, `refine_class_purposes` (LLM cost). Anything that changes data asks first.",
    ]
    if supported:
        lines += ["", f"Coding agents this project supports: {', '.join(_inline(n) for n in supported)}."]
    return "\n".join(lines) + "\n"


def generate_setup(
    client: str,
    project: ProjectInfo,
    repository: RepositoryInfo | None,
    connection: McpConnection,
    agents: tuple[str, list[str]],
) -> list[SetupFile]:
    """The files to copy into a repository for one coding tool.

    Args:
        client: The coding tool: ``claude``, ``copilot``, ``antigravity`` or ``other``.
        project: The AAE project the repository belongs to.
        repository: The repository the files are for, or None for the project in general.
        connection: How the tool reaches the AAE MCP server.
        agents: The agent's own name (its work queue, the author of its updates) and all supported coding agent names.

    Returns:
        The instruction file and the MCP configuration file.

    Raises:
        SetupInputError: The tool is unknown or the connection is not acceptable.
    """
    if client not in _FILES:
        raise SetupInputError(f"client must be one of {list(_FILES)}")
    instruction_path, instruction_note, mcp_path, mcp_note = _FILES[client]
    agent_name, supported = agents
    return [
        SetupFile(instruction_path, instruction_note, instructions(project, repository, agent_name, supported)),
        SetupFile(mcp_path, mcp_note, mcp_config(client, connection)),
    ]
