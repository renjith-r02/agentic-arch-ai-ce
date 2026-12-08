# aae-api

FastAPI layer over `aae-agents` (`requirements_analysis.service.AnalysisService`). JSON is camelCase to match `aae-ui/src/types`.

```bash
uv sync
uv run uvicorn aae_api.main:app --port 8100 --reload     # Swagger UI at http://localhost:8100/docs
uv run pytest
```
Needs Qdrant on `RA_QDRANT_URL` (default `http://localhost:6333`), an ingested knowledge base (`uv run ra ingest` in aae-agents) and an LLM key
(`ANTHROPIC_API_KEY` or `GEMINI_API_KEY` in `aae-agents/.env`). `AAE_CORS_ORIGINS` overrides the allowed browser origins.

| Method & path | Purpose |
|---|---|
| `GET /api/overview` | Portfolio overview: totals, every project with its knowledge repositories / requirement counts / briefs / applicable standards, and all standards |
| `GET /api/health` | API, Qdrant, knowledge-base size, which LLM keys are set |
| `GET /api/projects` `?search&status&sortBy&direction` · `POST /api/projects` · `GET /api/projects/{id}` | Project registry (PostgreSQL; 409 on duplicate name) |
| `GET /api/onboarding/options` · `POST /api/repositories/validate` | Onboarding wizard data / URL format check |
| `POST /api/projects/{id}/analyses` | Start analysis → **202** `{id,status,...}`. Body: `{text}` (whole document, requirements are extracted) or `{requirements:[{id,title,description}]}`; optional `name`, `provider`, `model` |
| `GET /api/jobs/{jobId}` | Poll: `queued → running → succeeded/failed`, with progress lines and `runId` |
| `GET /api/projects/{id}/analyses` · `.../analyses/{runId}/export?format=json\|md\|csv` | Runs of a project; export a backlog |
| `GET /api/projects/{id}/requirements` `?runId=latest` | Ranked requirements (human overrides applied; `[]` before the first run) |
| `POST /api/projects/{id}/requirements` | Add **one** requirement `{externalId?, title, description, stakeholder?}` → **202** job. It is analysed alone, merged into the current backlog (same run) and the backlog is re-prioritised; human overrides are kept. 409 if `externalId` already exists in the project |
| `POST /api/projects/{id}/requirements/analyze` | **Just analyze**: `{title, description?, externalId?, stakeholder?}` → **202** job; on success `result = {plan, markdown}` — a detailed change plan from the requirements index (Qdrant), code index (Qdrant), code graph (FalkorDB) and standards. Nothing is added to the backlog |
| `GET/POST/DELETE /api/projects/{id}/requirements/{ref}/plan` | The **saved change plan** of a requirement in the backlog: `GET` → `{plan, markdown}` or `null`; `POST` analyzes it (job) and saves the result against the project, replacing the previous plan; `DELETE` removes it |
| `GET/POST /api/projects/{id}/requirements/{ref}/brief` · `…/brief/versions` · `GET /api/projects/{id}/briefs` | The saved **implementation brief** for code generation (`markdown`, ready-made LLM `prompt`, structured `content`, `stale`/`staleReasons`): `GET` latest or `?version=n`; `POST` saves a new version from the current generated items (`created:false` if nothing changed). Saved automatically after every analysis |
| `GET/PUT /api/projects/{id}/requirements/{ref}/architect-inputs` | Architect decisions / constraints / rationale of a requirement (they steer the diagrams; saving marks existing diagrams stale) |
| `GET/POST /api/projects/{id}/requirements/{ref}/diagrams` | Mermaid architecture diagrams (`items[].mermaid`, `stale`, `staleReasons`, `planAvailable`); `POST` regenerates them from the saved plan + architect inputs (job). They are also generated after every `…/plan` analysis |
| `GET /api/projects/{id}/diagrams` | Diagrams of all analyzed requirements of the project |
| `GET/POST /api/projects/{id}/requirements/{ref}/impact` | Impact of a requirement on the existing code (Qdrant semantic search + FalkorDB graph + LLM): `null` if never run / POST re-runs it (job). `POST …/requirements` takes `analyzeImpact` (default true) |
| `GET /api/projects/{id}/code/search?q=&kind=` | Semantic search over the project's indexed code |
| `GET /api/projects/{id}/requirements/summary` · `.../requirements/{reqId}` | Dashboard numbers / one requirement |
| `PATCH /api/projects/{id}/requirements/{reqId}/priority` | Human override `{priority?, rank?, note, by}` or `{clear:true}` |
| `GET /api/standards/meta` · `GET /api/standards?category=` · `POST /api/standards` | Standards categories (security, coding, architecture, testing), list, create (coding standards need a `techStack`, e.g. Python, Spring Boot, Java, Unix) |
| `GET /api/standards/{id}` · `.../versions/{versionId}` | Standard with version history and current (draft, else latest published) content |
| `PUT /api/standards/{id}/draft` · `POST .../draft` · `DELETE .../draft` | Save the working draft (rules, metadata, notes, change type, version notes, reviewers) · open a draft from latest/older version · discard |
| `POST /api/standards/{id}/publish` | Publish the draft; version = bump of the latest (Major 1.4→2.0, Minor→1.5, Patch→1.4.1) |
| `POST /api/projects` | Create a project **and onboard its repositories** `{name, …, repositories:[{location, name?, branch?, stacks?}], scanMode}`; validated first, all-or-nothing; each repository gets `.aae-repo.config`; `scanMode=now` starts scan jobs |
| `POST /api/repositories/inspect` · `GET /api/stacks` | Check a path/URL (exists, branch, detected stacks, already bound?) · supported stacks |
| `GET/POST /api/projects/{id}/repositories` · `GET/PATCH/DELETE …/{repoId}` | List / onboard (`{location, scan?}`) / read / change stacks / remove (purges its graph data and `.aae-repo.config`) |
| `POST /api/projects/{id}/repositories/{repoId}/scan` | Scan with CodeGraphContext + AAE scanners → FalkorDB graph `aae_<project>`; **202** job, poll `GET /api/jobs/{id}` (`kind: "scan"`) |
| `GET /api/projects/{id}/graph` · `POST …/graph/query` | Graph overview · read-only Cypher `{cypher, params?, limit?}` |
| `GET /api/knowledge/search?q=&op=&limit=` | Search the BA reference base |

Errors are `{"detail": "..."}`: 400 invalid input, 404 unknown project/run/requirement/job, 409 duplicate project,
503 Qdrant unreachable / knowledge base empty / no LLM key. Jobs live in memory (a restart loses job status, not results).

**Ids.** Every requirement has a system-generated **internal id**, unique per project and never reused (requirement `REQ-<acronym>-01`,
test case `TC-<acronym>-01`, task `TSK-<acronym>-01`; older runs: `BR-0001` / `REQ-0001`). The id you supply (JSON `id`, the id found in a document, or `externalId` when adding one) is kept as the
**external id** (a requirement without one is known by its internal id only). Endpoints that take
a requirement id (`GET …/requirements/{id}`, `PATCH …/priority`) accept either.
