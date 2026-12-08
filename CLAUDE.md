# AAE (Agentic Architecture Evolution): working with this project

This repository is the AAE platform: `aae-agents` (library: analysis agents, stores), `aae-api` (FastAPI), `aae-mcp` (MCP server), `aae-ui` (React). It also **manages the requirements of the
projects it analyses**, and those are available to you through the **`aae` MCP server** (registered in `.mcp.json`; run `/mcp` to see it and its tools). Prefer the MCP tools over guessing
or reading the database: they return the requirement, its tasks, the architect's decisions, the change plan, the standards and the pictures.

## When asked to implement or change something that is a requirement
1. Identify the requirement id (`REQ-AAE-62`, `M1`, a ticket key like `TSK-AAE-93`). If you only have a description, call `list_prioritized_requirements(project_id="aae")` or `find_related_code`.
2. Call **`get_requirement_context(project_id="aae", requirement_id=...)` first.** It returns everything in one go: the requirement and acceptance criteria, the task and test-case ids, the implementation brief
   (architect decisions are binding, standards, current source of the code to change), matching existing code, the tickets, and the attached screenshots / mock-ups as images. Work from it; do not add behaviour it does not ask for.
3. **Implement the whole requirement, not only one task.** Call `get_requirement_work(project_id="aae", requirement_id=...)`: it lists the underlying **tasks** and **quality tasks** (tickets with their status), the **test cases** (TC ids) and the progress.
   Implement ALL the tasks and ALL the test cases (write and run the tests), and the quality tasks. A requirement assigned to you (`get_agent_requirements`) shows up in `get_agent_work` as its tasks (`assigned_via: "requirement"`).
4. Move the status as you go: `set_requirement_status(..., status="In Progress")` when you start, `"Implemented"` when every task is done and its tests pass (add a short `note`). Use `by="claude"`.
5. Mark the work done as you finish it: set a task `in-progress` with `update_ticket(..., status="in-progress")` when you start it, and call
   `complete_requirement_tasks(project_id="aae", requirement_id=..., keys=[...], by="claude", comment=...)` for the tasks whose code and tests are finished (never for unfinished or untested ones). When it answers `requirement_ready: true`, set the requirement to `Implemented`.
6. If you are an assigned agent, `get_agent_work(project_id="aae", agent=...)` lists your tickets; `update_ticket(..., status=..., comment=...)` records progress.
7. Where the brief is out of date (the context says so), say so instead of working around it.

## Other useful tools
- `find_related_code` / `find_requirements_for_class` / `get_traceability`: what code serves a requirement, and the reverse (matches carry a `relevance`: >= 3 good, >= 4 strong).
- `get_requirement_impact`, `get_requirement_change_plan`, `get_requirement_diagrams`: **these can start LLM analyses that cost money when nothing is saved yet**: call them only when asked, and prefer `get_requirement_context`.
- `search_code`, `query_code_graph` (read-only Cypher on the code graph), `search_knowledge` (business-analysis references).

## Never, unless the user explicitly asks in this conversation
`delete_project`, `analyze_requirements` / `add_requirement` (LLM cost), `scan_repository`, `refine_class_purposes` (LLM cost). Read tools are pre-approved in `.claude/settings.json`; everything that changes data asks first.

## Working on the platform itself
- Tests: `uv run pytest` in `aae-agents`, `aae-api`, `aae-mcp`; `npm test` in `aae-ui` (`RA_TEST_ON_POSTGRES=1` also runs the Python suites on PostgreSQL). Lint: `npm run lint` (one old `autoFocus` error is known).
- Project data lives in PostgreSQL (`aae-agents/.env`: `RA_DATABASE_URL`), vectors in Qdrant, the code graph in FalkorDB. See `README.md`.
- Internal ids follow `REQ-<acronym>-01`, `TC-<acronym>-01`, `TSK-<acronym>-01`; the project acronym of this project is `AAE`.
