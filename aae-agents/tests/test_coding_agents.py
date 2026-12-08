"""TSK-AAE-106: coding agents of a project and the files to set a repository up for them."""
from __future__ import annotations

import json

import pytest

from requirements_analysis.agent_setup import McpConnection, ProjectInfo, SetupInputError, generate_setup, mcp_config
from requirements_analysis.errors import NotFound, ServiceError
from requirements_analysis.tickets import TicketError, TicketStore


class TestCodingAgentsInTheTicketStore:
    def test_the_default_coding_agents_know_their_tool_and_the_internal_agents_do_not(self) -> None:
        agents = {a.id: a for a in TicketStore(":memory:").agents()}
        assert [agents[i].client for i in ("claude", "github-copilot", "antigravity")] == ["claude", "copilot", "antigravity"]
        assert all(agents[i].is_coding_agent for i in ("claude", "github-copilot", "antigravity"))
        assert not agents["code-generation"].is_coding_agent and not agents["impact-analyst"].is_coding_agent

    def test_a_coding_agent_can_be_added_and_changed(self) -> None:
        store = TicketStore(":memory:")
        added = store.create_agent("Cursor", "Cursor agent", ["task"], client="other")
        assert added.client == "other" and added.is_coding_agent and added.id == "cursor"
        assert store.update_agent("cursor", client="copilot").client == "copilot"
        assert store.update_agent("cursor", enabled=False).client == "copilot"  # other edits keep the tool

    def test_an_unknown_tool_is_refused(self) -> None:
        store = TicketStore(":memory:")
        with pytest.raises(TicketError, match="client must be one of"):
            store.create_agent("Cursor", client="vim")
        with pytest.raises(TicketError, match="client must be one of"):
            store.update_agent("claude", client="vim")

    def test_a_database_from_before_the_tool_was_recorded_is_upgraded(self, tmp_path) -> None:
        path = tmp_path / "old.db"
        old = TicketStore(path)
        old._db.execute("UPDATE agents SET client=NULL")  # what an older database looks like
        old._db.commit()
        agents = {a.id: a for a in TicketStore(path).agents()}
        assert agents["claude"].client == "claude" and agents["github-copilot"].client == "copilot"


class TestSupportedAgentsPerProject:
    def test_until_a_project_chooses_every_enabled_coding_agent_is_supported(self, svc) -> None:
        overview = svc.project_coding_agents("aae")
        assert overview["configured"] is False
        assert {a["id"] for a in overview["agents"]} == {"claude", "github-copilot", "antigravity"}  # internal agents are not listed
        assert all(a["supported"] for a in overview["agents"])

    def test_a_disabled_agent_is_never_supported(self, svc) -> None:
        svc.tickets.update_agent("antigravity", enabled=False)
        by_id = {a["id"]: a for a in svc.project_coding_agents("aae")["agents"]}
        assert by_id["antigravity"]["supported"] is False and by_id["claude"]["supported"] is True

    def test_a_project_can_choose_its_agents_per_project_and_go_back_to_the_default(self, svc) -> None:
        chosen = svc.set_project_coding_agents("aae", ["claude", "claude"], by="ann")
        assert chosen["configured"] is True
        assert [a["id"] for a in chosen["agents"] if a["supported"]] == ["claude"]
        assert svc.project_coding_agents("stylesync")["configured"] is False  # other projects are not affected
        none = svc.set_project_coding_agents("aae", [], by="ann")
        assert none["configured"] is True and not any(a["supported"] for a in none["agents"])  # choosing none is a choice
        assert svc.set_project_coding_agents("aae", None)["configured"] is False

    def test_only_coding_agents_can_be_chosen_and_the_project_must_exist(self, svc) -> None:
        with pytest.raises(ServiceError, match="not coding agents: code-generation"):
            svc.set_project_coding_agents("aae", ["code-generation"])
        with pytest.raises(NotFound):
            svc.set_project_coding_agents("ghost", ["claude"])

    def test_the_choice_goes_with_the_project(self, svc) -> None:
        svc.set_project_coding_agents("aae", ["claude"])
        svc.projects.delete("aae")
        assert svc.projects.coding_agents("aae") is None


class TestSetupFiles:
    def test_claude_gets_a_claude_md_for_the_project_and_an_mcp_json(self, svc) -> None:
        result = svc.agent_setup("aae", "claude", transport="stdio", mcp_dir="/opt/aae/aae-mcp")
        files = {f["path"]: f["content"] for f in result["files"]}
        assert set(files) == {"CLAUDE.md", ".mcp.json"} and result["agent"] == "Claude"
        text = files["CLAUDE.md"]
        project = svc.project("aae")
        assert f'project_id="aae"' in text and f"`REQ-{project.acronym}-01`" in text and f"`TSK-{project.acronym}-01`" in text
        assert 'get_agent_work(project_id="aae", agent="Claude")' in text and 'by="Claude"' in text
        assert "get_requirement_context" in text and "Never, unless the user explicitly asks" in text
        config = json.loads(files[".mcp.json"])
        assert config == {"mcpServers": {"aae": {"type": "stdio", "command": "uv", "args": ["--directory", "/opt/aae/aae-mcp", "run", "aae-mcp"]}}}

    def test_the_instructions_tell_the_agent_to_work_a_whole_requirement_and_mark_its_tasks_done(self, svc) -> None:
        for client, agent in (("claude", "Claude"), ("copilot", "GitHub Copilot"), ("antigravity", "Antigravity")):
            text = svc.agent_setup("aae", client)["files"][0]["content"]
            assert "## Working a whole requirement" in text
            assert f'get_agent_requirements(project_id="aae", agent="{agent}")' in text
            assert "get_requirement_work" in text and "Implement ALL the tasks" in text and "every test case" in text
            assert "complete_requirement_tasks" in text and f'by="{agent}"' in text and "requirement_ready: true" in text
            assert "Never mark a task that is unfinished or untested" in text

    def test_the_files_can_be_made_specific_to_a_repository(self, svc, tmp_path) -> None:
        repo, _ = svc.add_repository("stylesync", str(tmp_path), name="shop-app", stacks=["python"], branch="develop")
        text = svc.agent_setup("stylesync", "claude", repository_id=repo.id)["files"][0]["content"]
        assert "## This repository" in text and "**shop-app**" in text and "`develop`" in text and "Stacks: python" in text
        assert "## This repository" not in svc.agent_setup("stylesync", "claude")["files"][0]["content"]  # project-wide without one

    def test_each_tool_gets_its_own_files(self, svc) -> None:
        assert [f["path"] for f in svc.agent_setup("aae", "copilot")["files"]] == [".github/copilot-instructions.md", ".vscode/mcp.json"]
        assert [f["path"] for f in svc.agent_setup("aae", "antigravity")["files"]] == ["AGENTS.md", "mcp_config.json"]
        assert [f["path"] for f in svc.agent_setup("aae", "other")["files"]] == ["AGENTS.md", "mcp.json"]
        vscode = json.loads(svc.agent_setup("aae", "copilot", transport="stdio", mcp_dir="/x")["files"][1]["content"])
        assert list(vscode) == ["servers"] and vscode["servers"]["aae"]["type"] == "stdio"  # VS Code calls the section `servers`

    def test_a_running_server_is_reached_over_http(self, svc) -> None:
        url = "https://aae.example.com/mcp"
        for client, expected in (("claude", {"type": "http", "url": url}), ("copilot", {"type": "http", "url": url}), ("antigravity", {"url": url})):
            config = json.loads(svc.agent_setup("aae", client, transport="http", mcp_url=url)["files"][1]["content"])
            assert next(iter(config.values()))["aae"] == expected

    def test_the_agents_the_project_supports_are_named_and_a_tool_nobody_supports_is_flagged(self, svc) -> None:
        svc.set_project_coding_agents("aae", ["claude"])
        result = svc.agent_setup("aae", "claude")
        assert "Coding agents this project supports: Claude." in result["files"][0]["content"]
        other = svc.agent_setup("aae", "copilot")
        assert any("No supported agent uses the 'copilot' tool" in n for n in other["notes"])
        assert any("not generated in its own format" in n for n in svc.agent_setup("aae", "antigravity")["notes"])

    def test_the_running_aae_server_is_the_default(self, svc) -> None:
        config = json.loads(svc.agent_setup("aae", "claude")["files"][1]["content"])
        assert config == {"mcpServers": {"aae": {"type": "http", "url": "http://127.0.0.1:8100/mcp"}}}

    def test_bad_requests_are_refused_with_a_reason(self, svc) -> None:
        with pytest.raises(ServiceError, match="client must be one of"):
            svc.agent_setup("aae", "vim")
        with pytest.raises(ServiceError, match="transport must be"):
            svc.agent_setup("aae", "claude", transport="carrier-pigeon")
        for bad in ("javascript:alert(1)", "ftp://x/mcp", "http://a b/mcp", "http://x/mcp\nrm -rf /", "http://x/mcp\n"):
            with pytest.raises(ServiceError, match="MCP URL"):
                svc.agent_setup("aae", "claude", transport="http", mcp_url=bad)
        with pytest.raises(ServiceError, match="directory"):
            svc.agent_setup("aae", "claude", transport="stdio", mcp_dir="/x\n/y")
        with pytest.raises(NotFound):
            svc.agent_setup("aae", "claude", repository_id="nope")
        with pytest.raises(NotFound):
            svc.agent_setup("ghost", "claude")


class TestGenerator:
    def test_names_cannot_break_out_of_the_markdown_or_the_json(self) -> None:
        project = ProjectInfo("p1", "Evil `name`\n# injected heading", "EV", "line one\nline two")
        files = generate_setup("claude", project, None, McpConnection(transport="stdio", directory='/opt/"quoted"/aae-mcp'), ("Claude", ["Claude"]))
        text = files[0].content
        assert "\n# injected heading" not in text and "Evil 'name' # injected heading" in text and "Project: line one line two" in text
        assert json.loads(files[1].content)["mcpServers"]["aae"]["args"][1] == '/opt/"quoted"/aae-mcp'  # valid JSON, value intact

    def test_the_connection_is_validated(self) -> None:
        with pytest.raises(SetupInputError):
            mcp_config("claude", McpConnection(transport="http", url="not a url"))
        with pytest.raises(SetupInputError):
            mcp_config("claude", McpConnection(transport="stdio", directory="   "))
