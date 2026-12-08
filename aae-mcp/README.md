# aae-mcp

MCP server (official `mcp` SDK, `MCPServer`) exposing AAE requirements analysis to AI assistants. It uses the same `AnalysisService`
as `aae-api`, so both see the same projects, runs and human overrides (Qdrant + `aae-agents/data/aae.db`).

```bash
uv sync
uv run aae-mcp                                              # stdio
uv run aae-mcp --transport streamable-http --port 8001      # HTTP at http://127.0.0.1:8001/mcp
uv run pytest
```
Claude Desktop / Claude Code config (stdio):
```json
{ "mcpServers": { "aae": { "command": "uv", "args": ["--directory", "/ABS/PATH/AgenticArchEval/aae-mcp", "run", "aae-mcp"] } } }
```
Keys are read from `aae-agents/.env`.

Tools: `get_portfolio_overview`, `list_projects`, `create_project`, `analyze_requirements` (whole document as `text`; `wait=false` returns a job id),
`add_requirement` (one requirement into the backlog), `analyze_requirement_changes` (change plan without adding), `get_requirement_change_plan` (saved plan of a backlog requirement), `get_implementation_brief` (prompt / markdown / json for code generation), `list_implementation_briefs`, `save_architect_inputs`, `get_project_architect_inputs` / `save_project_architect_inputs` (architect inputs saved once for the whole project and reused by every requirement), `get_requirement_diagrams` (Mermaid, optional regenerate), `combine_requirement_diagrams` (merge the diagrams of the whole project or chosen requirements into one saved architecture view), `get_project_architecture`, `assign_requirement` / `get_agent_requirements` / `get_requirement_work` / `complete_requirement_tasks` (a coding agent works all the tasks and test cases of a requirement assigned to it and marks them done), `list_tickets` / `get_ticket` (with the ticket's saved `analysis`) / `analyze_ticket` (analyze a Task or Bug and save it on the ticket) / `create_ticket` / `update_ticket` (AAE ticketing; brief tasks become Task tickets), `get_requirement_impact`, `search_code`, `list_repositories`, `add_repository`, `scan_repository`, `query_code_graph`, `get_analysis_job`, `list_prioritized_requirements`, `get_requirement`, `adjust_requirement_priority`, `export_backlog`,
`search_knowledge`, `list_standards`, `get_standard`. Resources: `aae://projects`, `aae://projects/{project_id}/backlog`.
