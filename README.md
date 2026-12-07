# AAE — Agentic Architecture Evolution

| Layer | Folder | What it is |
|---|---|---|
| Agents | `aae-agents` | Requirements-analysis agent, RAG knowledge base (Qdrant), project registry (PostgreSQL), shared `AnalysisService` |
| API | `aae-api` | FastAPI HTTP layer over the service: projects, async analyses, prioritised requirements, human overrides |
| MCP | `aae-mcp` | MCP server exposing the same service as tools for AI assistants |
| UI | `aae-ui` | React app (projects, requirements backlog, **Analyze requirements**, **Standards** by category / technology) |

## Run everything
```bash
docker start qdrant-local || docker run -d --name qdrant-local -p 6333:6333 -v "$PWD/aae-agents/qdrant_storage:/qdrant/storage" qdrant/qdrant
# PostgreSQL holds the project data: set RA_DATABASE_URL in aae-agents/.env (see "PostgreSQL" below)
cd aae-agents && uv sync && uv run ra ingest --recreate          # once: chunk PDFs -> local embeddings -> Qdrant
# put ANTHROPIC_API_KEY and/or GEMINI_API_KEY in aae-agents/.env
cd ../aae-api && uv sync && uv run uvicorn aae_api.main:app --port 8100      # API  (docs: /docs)
cd ../aae-ui  && npm install && npm run dev                                  # UI   http://localhost:5173 (proxies /api -> :8100)
cd ../aae-mcp && uv sync && uv run aae-mcp                                   # MCP  (stdio)
```
Tests: `uv run pytest` in `aae-agents`, `aae-api`, `aae-mcp`; `npm test` in `aae-ui`.

## Ingesting the requirements-analysis reference PDFs
The six business-analysis PDFs in `aae-agents/docs/requirement-analysis/` (effort/impact matrix, BABOK v2.0, IBM *Get It Right*, IIBA standards, MoSCoW, *Prioritizing
Requirements*) form the knowledge base the analysis agent retrieves from (Qdrant collection `ra_knowledge`, 87 chunks). Ingest them once, and again after changing the
embedding model:

1. **Start Qdrant** (default `http://localhost:6333`, override with `RA_QDRANT_URL`): `docker run -p 6333:6333 qdrant/qdrant` (or the `docker start qdrant-local` line above).
2. **Install:** `cd aae-agents && uv sync`.
3. **Optional preview** (no embeddings, no Qdrant; writes `data/chunks.json` for review): `uv run ra chunks` (`--source <name>` limits it to one PDF).
4. **Ingest:** `uv run ra ingest --recreate`. Each PDF is parsed into sections, split into token-sized chunks (small sections merged, parent sections get an overview chunk),
   tagged with metadata (source, operation, priority for the agent), embedded locally with `jinaai/jina-embeddings-v2-small-en` (512 dimensions, no API cost; the model downloads on the
   first run) and stored in `ra_knowledge`. `--recreate` drops and rebuilds the collection; leave it off to add to the existing one. If you changed the embedding model in
   Settings, a collection with a different vector size is refused until you recreate it.
5. **Check:** `uv run ra search "how to prioritise requirements" --op <operation> --limit 5` prints score, source and section of the best chunks; `ingest` prints the point count.
6. **Use:** `uv run ra analyze requirements.txt`, the UI *Analyze document* page or the API. `ra analyze` stops with "knowledge base is empty - run `ra ingest` first" if step 4 was skipped.

Ingestion is not generic: each PDF has its own section extractor registered in `requirements_analysis/ingestion/sources.py` (`ALL_SECTIONS`; the IBM PDF also needs the font
decoder in `ibm_decoder.py`). To add a seventh PDF, write an extractor for it and register it; dropping a file into the folder is not enough. The UI's *Analyze document* upload analyses
*your* requirements document and does not add it to this knowledge base.

## PostgreSQL (all project data)
Projects, repositories, standards, requirements' briefs, architecture views, tickets, users / groups / access and model settings live in **PostgreSQL**. (Vectors stay in Qdrant, the code graph in FalkorDB.)
```bash
docker run -d --name postgres -p 5432:5432 -e POSTGRES_PASSWORD=<admin password> postgres:16          # or use the Postgres you already run locally
docker exec postgres psql -U postgres -c "CREATE ROLE aae LOGIN PASSWORD '<password>'" -c "CREATE DATABASE aae OWNER aae"
# aae-agents/.env  (the API, MCP server and `ra` CLI all read it)
RA_DATABASE_URL=postgresql://aae:<password>@localhost:5432/aae                      # or .../postgres?schema=aae to keep the tables in their own schema
cd aae-agents && uv run ra migrate-sqlite-to-postgres                                  # once: copy the existing SQLite data
```
- The tables are created on first start. `?schema=<name>` in the URL puts them in that schema (created if missing; the role needs `CREATE` on the database only when it does not exist yet).
  The `citext` extension is used for case-insensitive unique names (installed once; it is a trusted extension, or run `CREATE EXTENSION citext` as a superuser).
- **Migration:** `ra migrate-sqlite-to-postgres [--sqlite data/aae.db] [--url …] [--force]` copies every table in dependency order, advances the id sequences, verifies the row counts and records a
  marker so a second run is refused (it would overwrite newer PostgreSQL data) unless `--force`. The SQLite file is never modified: keep it as a backup, and stop the API during the migration so nothing is written to it.
- Without `RA_DATABASE_URL` the stores fall back to the SQLite file `RA_DB_PATH` (default `aae-agents/data/aae.db`), which is also what the unit tests use (`:memory:`).
- The encryption key for saved API keys (`aae-agents/data/aae.key`) stays on the server's disk, not in the database: back it up with the database or the saved keys cannot be decrypted.
- **Tests against PostgreSQL:** the whole suite can run on PostgreSQL: `RA_TEST_ON_POSTGRES=1 RA_TEST_DATABASE_URL=postgresql://aae:<password>@localhost:5432/aae_test uv run pytest` (each store gets its own throw-away schema,
  dropped afterwards; use a database you do not mind). With only `RA_TEST_DATABASE_URL` set, `tests/test_postgres.py` also runs its live checks.
- One pooled connection set (max 10) is shared by all stores of a process. Back up with `pg_dump` as for any PostgreSQL database.

## Overview
The **Overview** page is the portfolio dashboard: totals (projects by status, knowledge repositories, graph nodes and code-index chunks, requirements by
MoSCoW, analyzed requirements, saved briefs, standards), the list of **all projects** with their counts, the **knowledge repositories of each project**
(stacks, scan status, graph and code-index sizes as of the last scan, readiness, last scan) and the **standards** by category with their published
version, drafts, rule counts and the projects they apply to (coding standards apply to projects with a repository of that stack; security,
architecture and testing apply to every project). `GET /api/overview`; MCP `get_portfolio_overview`.

## Standards: import rules from text, delete rules
In a draft of a standard (*Standards* page, **Start draft**) the rules panel has:
- **Import from text:** paste the text of a standard (or load a `.txt` / `.md` file) and **Preview rules**. The free reader understands bullet and numbered lists, Markdown headings (one rule each), `[Required]` /
  `[Recommended]` / `[Optional]` tags, `Title: description` and `Title - description` lines, and must / shall / should / may wording for the level (nothing signalled = Required); plain prose becomes one rule per
  sentence that states an obligation. For free-form text it cannot structure, tick **Use AI** (one model call, the text is cut at 30,000 characters; it costs tokens, so it is never the default).
  The preview lists the rules with their level; rename them, change a level, untick the ones you do not want (rules whose title is already in the standard start unticked), optionally **replace** the existing rules,
  then **Add n rules to the draft**. Nothing is published: you save the draft and publish it as usual.
- **Delete a rule** (menu on the rule) and **Delete all rules**: both ask for confirmation and only change the draft (publish to make it count; **Discard draft** brings every rule back).
API: `POST /api/standards/{id}/import/preview` (reads, saves nothing), `POST …/import` (adds to the draft: `{text, useAi, replace}`), `DELETE …/draft/rules/{ruleId}`, `DELETE …/draft/rules` (all, or a body `{ruleIds}`);
MCP: `import_standard_rules`, `delete_standard_rules`.

**Automatic grouping.** Every imported rule is also given a category (coding, security, architecture or testing), recognised from its wording (free keyword scoring; a `## Security`-style heading
that only groups the rules below it counts as a hint; with *Use AI* the model assigns it). In the import dialog (on by default, with a category you can change per rule) the rules of the open standard's
category stay in its draft and the others are filed in the **draft of that category's standard**: the same technology's when the open standard has one (`security-python`; created when missing),
else the general one. Coding standards exist per technology only, so coding rules need a technology (otherwise they are reported as not filed). Nothing is published.
API: `POST /api/standards/import-grouped` (`text` or reviewed `rules`, `techStack`); MCP: `import_standard_rules_grouped`.

## Requirement status
Every requirement has a **lifecycle status**: **In Review → Approved → In Progress → Implemented**, or **Deferred**. New requirements start as In Review;
a person (or a coding agent through MCP) moves them, any status to any other, and every change is kept with who, when and an optional note (the *Status* card on the requirement page shows the history).
- **In the table:** a *Status* column with the task progress (`2/5 tasks`), and a *Status* filter with the count of each status next to the MoSCoW and Impact filters. Records saved with the older statuses are read as In Review (was Draft) and Deferred (was Rejected).
- **Progress from the tickets:** the Task tickets created from a requirement's implementation brief give *tasks done / total*. When that points elsewhere the page says so (all tasks done -> *Implemented*; work started
  on an In Review / Approved requirement -> *In Progress*) and offers a one-click button, but **a status is never changed automatically**.
- **No roll-up:** a requirement has its own status; it has one to many tasks (the Task tickets) and there are no sub-requirements.
- **Everywhere else:** exports (Markdown / CSV) have a status column, the summary has `byStatus`, and the agent context document starts with `Status: …`.
- **Access:** changing a status needs *write* access to Requirements; viewing needs *read*.
API: `PATCH /api/projects/{id}/requirements/{id}/status` (`{status, note, by}`; the requirement comes back with `status`, `statusHistory`, `tasksDone`, `tasksTotal`, `suggestedStatus`), `GET …/requirements/summary` (`byStatus`);
MCP: `set_requirement_status` (tell it when work starts and finishes), `list_prioritized_requirements(status=[…])`, `get_requirement` (status and history).


## Screenshots and images on requirements, and the full context for coding agents
**Attach images to a requirement** on its page (*Screenshots & images*): choose files, drag and drop them, or paste a screenshot from the clipboard (Ctrl/Cmd+V anywhere on the page);
add a caption (captions are part of the specification), open an image full size, delete it. PNG, JPEG, GIF and WebP, up to 10 MB each, 30 per requirement. Writing needs *write* access to the Requirements area, viewing needs *read*.
- **Safe by construction:** every file is validated by decoding it (the file name and declared type are not trusted); SVG, PDF and other formats are refused (SVG can carry scripts); huge pixel counts are
  refused; images are served inline with `X-Content-Type-Options: nosniff`, never as HTML. The same picture attached twice to one requirement is stored once. Images are stored in the database
  (PostgreSQL / SQLite), so they are backed up, migrated and deleted with the project.
- **For coding agents (MCP):** `get_requirement_context(project_id, requirement_id)` returns, in one call, a Markdown document with *everything needed to implement it*: the requirement
  (statement, acceptance criteria, **tasks and test cases with their ids**), the implementation brief (architect inputs, change plan, impact, diagrams, standards, current source of the code to change),
  existing code that matches by purpose, the tickets, and the list of attached images, **followed by the images themselves as image content** so the agent can see the mock-ups. Cost control: images are scaled so
  the longest side is at most `max_dimension` (default 1568 px; the stored originals are untouched), `max_images` (default 6) caps how many come back (the rest are listed; fetch one with `get_attachment`), and
  `include_images=false` returns only the text. Also `list_requirement_attachments`, `get_attachment` and `add_requirement_attachment` (base64 or a local file path; validated like an upload).
- **The brief knows about them:** with images attached, the implementation brief gains *9. Attached screenshots and images* (id, name, size, caption) pointing at `get_requirement_context`, and it is flagged
  *out of date* when images or captions change.
API: `POST|GET /api/projects/{id}/requirements/{ref}/attachments` (multipart `files`; each file is validated on its own and refusals come back in `rejected`),
`GET …/attachments/{aid}/content?maxDimension=`, `PATCH|DELETE …/attachments/{aid}`, `GET …/requirements/{ref}/context` (the same document as JSON, without the picture bytes).

## Repository analysis agent (`requirements_analysis/repository_analysis/`)
Everything the platform does to understand a project's repositories now lives in its own module, apart from the requirements-analysis agent (`requirements_analysis/agent/`):
`purpose.py` (what a class is for), `purpose_index.py` (their embeddings in Qdrant), `matching.py` (requirement <-> class), `impact.py` (impact analysis) and `change_plan.py` (change plans),
tied together by `agent.py` (`RepositoryAnalysisAgent`). Its LLM is the one mapped to the *Impact Analysis Agent* in Settings. `requirements_analysis.impact` / `.change_plan` remain as import shims.

**Classes are embedded by purpose.** When a repository is scanned, every class / interface is described by *what it is for*: a category (api, service, data-access, model, dto, config,
ui-component, security, integration, util, exception, type, test, other) and a one-line summary built from its name, docstring, operations and module (`Business service 'order service':
Creates and cancels customer baskets. Operations: create order, cancel basket. Module: services orders`). That description (not the code) is embedded into the Qdrant collection
`ra_class_purposes` with the **same local jina model as the requirements** (`jina-embeddings-v2-small-en`), so a requirement and a class live in one vector space.
- **Cost:** the descriptions are heuristic, so a scan costs no LLM tokens and no API calls. A re-scan only embeds new or changed classes; moved classes just get their position updated. The optional
  **Refine with LLM** (Repositories page, `POST …/purposes/refine`, MCP `refine_class_purposes`) writes better summaries for classes without a docstring: batched (20 per call), capped (120 classes),
  names and operations only (never source code), asks for confirmation, and refined summaries are kept across re-scans while the class source is unchanged. **Rebuild** re-derives everything from the graph without a scan.
- **Matching both ways:** *Related code* on a requirement page lists the classes behind it (a requirement uses its stored embedding, nothing is re-embedded); *Classes by repository* on the Repositories page (below all the repositories, collapsed by default and loaded only when opened) lists the classes under each
  repository with their purpose, shows the requirements each class serves and the **traceability** (which requirements no class matches). Impact analysis now also finds classes whose purpose matches the requirement.
- **Relevance, not raw similarity:** a small embedding model scores everything high (0.77-0.88 for related and unrelated pairs alike), so each match also carries its **relevance**: standard deviations above the
  requirement's similarity to *all* classes (and vice versa). Roughly: >= 4 strong, >= 3 good, below that weak; with fewer than 20 candidates only the raw cosine is available. Tests are left out unless asked.
- **Limits:** only classes and interfaces are described (not functions): a React codebase of function components, or a script-style Python codebase, will show many requirements as gaps. Heuristics classify by naming
  conventions, paths and annotations, so unconventional code lands in *other*. Scores are calibrated on one real project: tune `minRelevance` for yours.
API: `GET /api/projects/{id}/requirements/{ref}/related-code`, `…/code/classes`, `…/code/classes/requirements?name=`, `…/traceability`, `POST …/repositories/{rid}/purposes/describe|refine`;
MCP: `find_related_code`, `find_requirements_for_class`, `get_traceability`, `list_classes_by_purpose`, `refine_class_purposes`.

## Repositories and the code graph
A project owns repositories (local folders or git URLs). Onboarding a repository writes a `.aae-repo.config` (JSON with the project id from
the projects database) into its root, then **scans** it: [CodeGraphContext](https://pypi.org/project/codegraphcontext/) parses the code
(Python, JS/TS, Java/Kotlin, Go, …) and AAE's own scanners add Docker (Dockerfile/Compose), Unix (shell scripts, Makefiles), Spring Boot
(Maven/Gradle, `application.yml`, components, REST endpoints), Python and npm manifests/endpoints. Everything lands in the project's own
FalkorDB graph `aae_<project id>` (default `localhost:6379`). Scan again any time; removing a repository purges its graph data.

Prerequisites: FalkorDB running locally (`docker run -p 6379:6379 -p 3000:3000 falkordb/falkordb`) and `uv tool install codegraphcontext`
(kept as an isolated tool; AAE runs it as a subprocess). Settings: `RA_FALKORDB_HOST/PORT/PASSWORD`, `RA_FALKORDB_GRAPH_PREFIX`, `RA_CGC_COMMAND`.
Each repository also has a description, visibility, ingestion settings (index Markdown, include subdirectories — applied via a temporary `.cgcignore` — and **auto-sync**: the API rescans when the git HEAD or working tree changes, every `AAE_AUTO_SYNC_SECONDS`=60, disable with `AAE_AUTO_SYNC=0`), a **knowledge readiness** score, and two outputs: *Generate Knowledge Graph* (scan) and *Generate Markdown* (docs built from the graph, saved under `~/.aae/docs/<project>/`).
UI: **Repositories** page, and step 2 of the onboarding wizard (several repositories, stack detection, scan now/later).

## Impact analysis (Qdrant + FalkorDB)
Every scan also indexes the repository's functions, classes, endpoints, Markdown docs and stack assets into the Qdrant collection `ra_code`
(local embeddings, per project/repository). When a requirement is added (**Requirements → Add requirement**, tick *Analyze impact on existing
code*, or the API/MCP), the agent searches that index for related code, expands the best matches in the FalkorDB graph (callers, subclasses,
endpoints) and asks the LLM to assess the impact: risk, what must change where, new components, tests to update. Results are stored with the
requirement, shown on the Add page and on the requirement's detail page (re-run after a rescan), and available as
`GET /api/projects/{id}/requirements/{ref}/impact` and the MCP tool `get_requirement_impact`. Without a scanned repository the analysis
reports that no code is indexed; a Qdrant or FalkorDB outage only produces warnings, never a failed requirement.

## Just analyze (change plan, nothing is added)
On **Requirements → Add requirement**, *Just analyze* writes a detailed implementation plan for a candidate requirement without adding it to the
backlog. Inputs: similar requirements already in the backlog (Qdrant requirements index), related code (Qdrant code index) and its callers /
endpoints (FalkorDB graph), and the project's published standards (the coding standard of each repository stack + security, architecture,
testing). Output: overview, what the system already covers, related requirements (duplicate / overlaps / depends on / conflicts), per-file and
per-symbol changes (modify / create / delete / verify) with graph evidence, data-model / API / config / test changes, ordered steps, risks,
assumptions, open questions and an effort estimate; downloadable as Markdown, with an *Add to backlog* button to keep it. API:
`POST /api/projects/{id}/requirements/analyze` (job; `result.plan` + `result.markdown`); MCP: `analyze_requirement_changes`.

For a requirement **already in the backlog**, the requirement screen (`/requirements/:id`) has a **Change plan** card: *Analyze* runs the same analysis (the requirement's own decomposition is included and it is not compared with itself), **saves the plan against the project** (stored with the run, one per requirement; *Re-analyze* replaces it, *Delete* removes it) and offers Markdown download/copy. API: `GET|POST|DELETE /api/projects/{id}/requirements/{ref}/plan`; MCP: `get_requirement_change_plan`.

## Settings: models, keys and agents (Admin)
**Settings** (left navigation, Admins only) manages the LLMs:
- **Providers:** Claude (Anthropic), Gemini and OpenAI. An Admin saves each API key (encrypted at rest with a Fernet key in `aae-agents/data/aae.key`, mode 0600;
  keys are never returned by the API, only a `…1234` hint) and picks the provider's **inference model** (free text, with suggestions). *Test key* makes a tiny
  call. A key saved here wins over `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY` in `.env`, which remain the fallback.
- **Default model:** for every agent without its own mapping (*Automatic* = first provider with a key: Claude, Gemini, OpenAI).
- **Agent models:** map an agent to a provider/model, e.g. **Gemini for the Requirements Analyst Agent** (requirements analysis, decomposition, prioritisation)
  and **Claude for the Impact Analysis Agent** (repository analysis: impact and change plan). The Architecture Agent can have its own model for the diagrams
  (otherwise they share the change-plan model). An explicit provider/model on an API call still wins over the mapping.
- **Embedding model:** local fastembed models (offline) or OpenAI / Gemini embeddings (vector size selectable). It applies after the API restarts, and because
  vectors of different models are not comparable, a Qdrant collection holding a different vector size is refused with a clear message until you re-index
  (delete the collection and re-run the analysis / repository scans).
There is no login yet: the UI sends the signed-in user's id in `X-AAE-User` and the API serves only users whose role is an Admin (`/api/settings/*`). Put real
authentication in front of it before exposing the API beyond a trusted network, and keep `aae-agents/data/` (database and key file) out of version control.

## Coding agents (Settings → Coding agents, Admin)

Coding agents (Claude, GitHub Copilot, Antigravity ... ) are agents that write code in a developer's repository and work AAE tickets through the MCP
server. They are assignable like users. In **Settings → Coding agents** an admin:

- **adds a coding agent** (name + the tool it is: `claude`, `copilot`, `antigravity` or `other`) and can disable it (`/api/settings/coding-agents`);
- **chooses per project** which coding agents the project supports (project admins only; until a project chooses, every enabled coding agent counts):
  `GET/PUT /api/projects/{id}/coding-agents`;
- **generates the setup files** to copy into a repository so the tool connects to the AAE MCP server and works the project:
  `GET /api/projects/{id}/agent-setup?client=claude&repositoryId=...&transport=stdio|http&mcpUrl=...&mcpDir=...` returns the instruction file
  (`CLAUDE.md`, `AGENTS.md` or `.github/copilot-instructions.md`: the project id, id prefixes, the repository, how to work a ticket, what never to do
  without being asked) and the MCP configuration (`.mcp.json`, `.vscode/mcp.json` ...), either starting `aae-mcp` over stdio or pointing to a running
  server (`uv run aae-mcp --transport streamable-http --port 8001`). Antigravity's and other tools' MCP files are a generic entry to paste into the
  tool's MCP settings; check the tool's documentation if its key names differ.

## Implementing a whole requirement with a coding agent

A requirement can be **assigned** to a person or a coding agent (the requirement's Actions card, `PUT /api/projects/{id}/requirements/{ref}/assignee`,
MCP `assign_requirement`). A coding agent assigned a requirement works **all of it**, not one task:

- `get_agent_requirements` lists the requirements assigned to it; `get_agent_work` also lists their task and quality tickets (`assigned_via: "requirement"`).
- `get_requirement_work` (`GET .../requirements/{ref}/work`) is the work package: the requirement, its tasks and quality tasks (with status), its test cases,
  the progress and the steps to follow. `get_requirement_context` adds the architect decisions, change plan and standards.
- The agent implements every task and test case, runs the tests, and marks each finished task done with `complete_requirement_tasks`
  (`POST .../work/complete`; only tickets of that requirement, who and why are recorded). `requirement_ready: true` means every task is done: then it sets the
  requirement to `Implemented`.

The generated agent files (Settings → Coding agents) and this repository's `CLAUDE.md` describe the same workflow.

## Users, groups and project access (Settings → Users & access)
- **Platform admins** manage Settings (models, keys, users, groups, access) and have full access to every project.
- **Project admins** manage the members of one *or many* projects (an admin of a project has full access there). They see only *Users & access*, limited to their projects.
- **Members** get, per project, **No access / Read only / Read & write** on four areas: *Tickets*, *Requirements analysis*, *Repository analysis* (repositories, scans,
  impact and change plan) and *Architecture & briefs* (diagrams, architect inputs, briefs, combined views). Presets: **Project admin**, **Contributor** (write all),
  **Viewer** (read all) or **Custom** (per area). Access can be given to a user or to a **group**; a user gets the highest level of their own and their groups' grants.
- Users (name, email, title, platform admin, active) and groups are created in Settings; the seeded directory users are imported on first start. There is always at least one active platform admin.
- **Enforcement is a switch (off by default).** Off: everyone can do everything (permissions are only informational). On: the API refuses a request with 401 (no / unknown user)
  or 403 (not enough access), the project list shows only the projects you can open, and the UI disables the actions you cannot perform. `GET /api/me` returns the caller's access.
- **There is no login yet.** The caller is the user selected in the top bar, sent as the `X-AAE-User` header, so enforcement is a guard rail, not a security boundary: add real authentication
  before exposing the API. The MCP server is not covered by these checks (it acts as a trusted service), and org-wide Standards, the portfolio *Overview* (platform admins only when enforced) and
  the agents list are outside the per-project areas.
API: `GET /api/me`, `GET /api/settings/access`, `POST|PATCH …/access/users`, `POST|PATCH|DELETE …/access/groups`, `PUT …/access/groups/{id}/members`,
`PUT|DELETE …/access/projects/{id}/members`, `PUT …/access/enforce`.

## Tickets (AAE ticketing)
The **Tickets** page (it replaces *Knowledge Bases* in the left navigation) is the project's work-tracking board, following the *AAE Ticketing System*
specification v1.1: issue types **AAE intermediate types (Architecture Change Request, Impact Analysis Task, Governance Review) → Task / Bug**. Parent rules are
enforced (AAE types are top level; a Task or Bug may stand alone or hang under an AAE type). Tickets are keyed per project (`AAE-1`…), move through the workflow *Incoming → Triaged → In Progress → Awaiting Input →
Done* (illegal moves and closing a ticket with open children are rejected), can be linked (*blocks* / *is blocked by* / *relates to*), commented, assigned,
and every change is written to an audit trail. The page has queues with counts, search, a type filter, and **List** and **Board** views.
**Create Ticket** offers the five type cards and an **AA-RAG preview**: from your description it suggests the impacted systems (Qdrant code index), the technology and standards of the project's repositories, and artifacts to link (diagrams, implementation briefs, combined
architecture views, related tickets).
**Standards on a ticket:** a ticket can be tagged with standards, each at a **published version** (Create Ticket → *Standards*, or the *Standards* card on the ticket; no version = the latest). They are
pulled in when the ticket is implemented: the ticket detail (`GET …/tickets/{key}`, MCP `get_ticket`) returns each standard **at the tagged version** with its rules, plus `standardsMarkdown` /
`standards_markdown`, a section to follow. A newer published version never changes the ticket by itself: it is flagged *outdated* and the ticket page offers *Move to vX*. MCP `create_ticket` /
`update_ticket` take `standards=[{"id": "security", "version": "1.1"}]` (update replaces the list; `[]` clears it).
**Analysis creates tickets:** when a requirement is analysed, the tasks of its implementation brief become top-level **Task** tickets
(priority from the requirement, labels = requirement id and module, the brief linked as an artifact). It is idempotent: re-analysing never
duplicates a ticket and keeps human edits.
**Agents.** AI agents are first-class assignees next to users. Five are seeded (Requirements Analyst, Impact Analysis, Architecture, Governance Review and
Code Generation agents); more can be registered. A ticket's assignee is a user or an agent (`assigneeType`), shown with a bot icon; the assignee dropdown
(Users / Agents groups) is available **inline on every row of the ticket list**, on the detail page and in the create dialog, and each enabled agent has its
own queue in the Tickets sidebar. A disabled agent cannot be assigned new tickets. An agent works its tickets through the MCP tools: `get_agent_work` returns its
queue, `get_ticket` / `get_implementation_brief` give the context, and `update_ticket` (with `by=<agent name>`) moves, comments and reassigns, so the audit trail
shows who did what. API: `GET|POST /api/agents`, `PATCH /api/agents/{id}`; MCP: `list_agents`, `create_agent`, `get_agent_work`.
API: `GET|POST /api/projects/{id}/tickets`, `GET …/tickets/meta`, `POST …/tickets/suggest`, `GET|PATCH|DELETE …/tickets/{key}`, `POST …/tickets/{key}/transition|comments|links`,
`DELETE …/tickets/{key}/links/{other}`; MCP: `list_tickets`, `get_ticket`, `create_ticket`, `update_ticket`.
Not in this first version (spec items for later): custom workflows/validators, JQL and saved filters, dashboards, the governance approval gates, Git/PR sync,
automation rules, RBAC and attachments.

## Architecture diagrams (Mermaid)
Every analysis of a requirement (the *Analyze* button of the Change plan on `/requirements/:id`) is followed by **architecture diagrams**: a component
view of what is modified / new / existing, a sequence of the main runtime flow, and a data-model view when the plan changes the data model. They
are generated from the saved change plan **and the architect inputs** (decisions, constraints, rationale — editable in the *Architect Inputs* card;
the diagrams must follow the decisions and respect the constraints), rendered with Mermaid in the **Architecture Diagrams** section (view source,
copy, download SVG) and saved against the project. Changing the plan or the architect inputs marks the diagrams *out of date*; **Regenerate**
rebuilds them from the current plan and inputs without re-running the analysis. If the LLM is unavailable or returns invalid Mermaid, a diagram
built from the plan is shown instead. The **Architecture** page (left navigation) lists the diagrams of every analyzed requirement of the project.
API: `GET|PUT …/requirements/{ref}/architect-inputs`, `GET|POST …/requirements/{ref}/diagrams`, `GET /api/projects/{id}/diagrams`; MCP:
`save_architect_inputs`, `get_requirement_diagrams`.

**Coding standard stacks.** The *Architect Inputs* also take the coding standard stacks to apply (toggle the stacks that have a coding standard, or add
one such as *React Native*). When the implementation brief is generated, the published coding standard of each chosen stack (matched by tech stack) is
included in *Standards to follow*, on top of the repositories' stacks and the security / architecture / testing standards; a stack without a published
standard is noted in the brief. API: `stacks` on `PUT …/architect-inputs` (omit to keep the saved ones); MCP: `stacks` on `save_architect_inputs`.

### Combined architecture
The **Architecture** page can merge the diagrams of the whole project, or of the requirements you tick, into one **combined architecture** view
(*Combine all* / *Combine selected*). Component diagrams are merged deterministically (a component with the same name becomes one node, edges are
unioned, groups and the new / modified / existing colours are kept; a modified component wins over a new one) and ER diagrams by entity; sequence
diagrams describe a single flow and are not combined. *Consolidate with the LLM* adds a layered version, accepted only if it is valid Mermaid and
keeps most components, otherwise the merged diagram stands. Views are saved per project (PostgreSQL table `architecture_views`; combining under an existing
name updates it) and flagged **out of date** when a source requirement's diagrams are regenerated (*Re-combine*).
API: `POST /api/projects/{id}/architecture/combine` (job; `result` is the view), `GET …/architecture/views[/{viewId}]`, `DELETE …/architecture/views/{viewId}`;
MCP: `combine_requirement_diagrams`, `get_project_architecture`.

## Implementation brief (input for code generation)
Everything generated for a requirement is packaged into one **implementation brief** and saved against the project and the requirement
(PostgreSQL, versioned, immutable history): the requirement with its tasks and acceptance criteria, the **binding architect
inputs**, the change plan (files / symbols to modify or create, API / data / config / test changes, order), the impact analysis, the Mermaid
architecture diagrams, the applicable **standards** (rules of the repositories' stack standards + security / architecture / testing) and the
**current source** of the code to change (from the FalkorDB graph). A new version is saved automatically after every analysis and manually with
*Save new version*; identical content is never saved twice; a brief is flagged **out of date** when the plan, diagrams, architect inputs, impact
or the requirement changed after it was saved. Each version has a ready-to-use **code-generation prompt** (rules for the coding LLM + the brief):
copy it from the requirement screen (*Implementation brief* card), fetch it from `GET /api/projects/{id}/requirements/{ref}/brief`, or let a coding
agent read it through the MCP tool `get_implementation_brief` (`format=prompt|markdown|json`).

## Standards
Security, Coding (per technology: Python, Spring Boot, Java, Unix, plus any you add), Architecture and Testing standards live in PostgreSQL
(`aae-agents/data/aae.db`, seeded on first start). Each standard has versions (published, plus at most one working draft), rules
(Required / Recommended / Optional), metadata and notes; publishing bumps the version. Published standards feed the project onboarding
"Apply standards" step and the MCP tools `list_standards` / `get_standard`.

**Standards per technology.** All four categories (coding, security, architecture, testing) can be set at the programming level: besides the *General*
standard of a category, add one per technology (*Standards* page → category → **Add technology**, e.g. `security-python`, `testing-react`; MCP `create_standard(category, tech_stack)`).
Coding standards exist only per technology. For a project, the applicable standards of each category are the technology-specific ones that match the stacks of its
repositories and the stacks chosen in the architect inputs (aliases such as Spring → Spring Boot, React / Expo / TypeScript → Node are in `STACK_ALIASES`, `standards.py`),
followed by the general one. They appear in implementation briefs, change plans and the overview.

## Deleting a project
**Projects → ⋯ → Delete project…** (project admins and platform admins) opens a confirmation that lists what will be removed (requirements, analysis runs,
tickets, briefs, combined views, repositories, code chunks, graph nodes, access grants), warns about running jobs, and only enables **Delete project permanently** after you type the
project's name. Everything linked to the project is deleted:
- Qdrant: its analysis runs and requirements (`ra_requirements`) and its code index (`ra_code`); the shared reference knowledge base `ra_knowledge` is untouched.
- FalkorDB: the whole project graph.
- PostgreSQL: the project, its repositories, tickets (with comments, links and audit trail), implementation briefs, architecture views, access grants and id counters (a project re-created
  later starts numbering from `01` again).
- Files AAE owns: the `.aae-repo.config` it wrote into your repositories, the repositories it cloned for the project and its generated docs (`~/.aae/repos/<project>`, `~/.aae/docs/<project>`).
**Your own local repository folders are never deleted.** Organisation-wide data (standards, users, groups, model settings) is not project data and is kept.
The external stores are cleaned first: if FalkorDB or Qdrant is down the call fails with "nothing was deleted" and can simply be retried. A project with running jobs cannot be deleted.
API: `GET /api/projects/{id}/deletion-preview`, `DELETE /api/projects/{id}?confirm=<project name>` (400 without the confirmation). MCP: `get_project_deletion_preview`, `delete_project(project_id, confirm_name)`.

## Requirement ids
Internal ids are generated per project from the project's **acronym** (derived from its name: *Agentic Architecture Evolution* → `AAE`; set it when onboarding the
project, or later with `PUT /api/projects/{id}/acronym` until the first id has been issued) and never reused:

| Item | Format | Example |
|---|---|---|
| Requirement | `REQ-<acronym>-01` | `REQ-AAE-01` |
| Test case (one per acceptance criterion of a requirement) | `TC-<acronym>-01` | `TC-AAE-01` |
| Task (the tasks of a requirement, created as Task tickets) | `TSK-<acronym>-01` | `TSK-AAE-01` |

Numbers have at least two digits (`…-99`, `…-100`) and each kind counts separately. **Tickets use the same ids**: Task tickets created by an analysis carry the task ids (`TSK-AAE-01`), and Task tickets created by hand draw from the same counter; the other types
(Bug, Architecture Change Request ...) are `<acronym>-1`, `<acronym>-2`. Items created before this convention keep their old ids (`BR-0001`, `REQ-0001`, `STYLESYNC-1`); only new
analyses and tickets follow it. The id you give
(from a JSON list, a document, or the "Add requirement" form) is the external id, shown next to the internal one and usable for lookups.
In the UI, **Requirements → Add requirement** adds a single requirement to the existing backlog; **Analyze document** analyses a whole document.

## Flow
UI **Requirements → Analyze requirements** (or `POST /api/projects/{id}/analyses`, or the MCP tool `analyze_requirements`)
→ a background job reads the document, extracts requirements, decomposes/scores/ranks them → results are stored per project
in Qdrant → the backlog shows them ranked; a human can change priority/position per item (audited, the agent's judgement is kept
and can be restored).


## Upgrading from sub-requirements
Earlier versions decomposed each requirement into **sub-requirements** (`REQ-<acronym>-SUB-01`). They are gone: a requirement now carries its own status, scores, rank, acceptance criteria,
test cases and **one to many tasks**, and the statuses are *In Review, Approved, In Progress, Implemented, Deferred*. Analyses are stored in the new Qdrant collection `ra_requirements`, so old runs
are simply not visible. To remove them (the old collection and every saved implementation brief, which described sub-requirements; tickets are kept) run `ra purge-legacy`, then re-analyse your
requirements. This cannot be undone.
