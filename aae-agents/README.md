# aae-agents — Requirements Analysis Agent

> Used as a library by `../aae-api` and `../aae-mcp` (`requirements_analysis.service.AnalysisService`, `requirements_analysis.projects`).

Takes a list of business requirements and produces a **prioritised list of requirements, each with coding-ready tasks**.
Claude judges impact (High/Medium/Low), effort (in *coding tokens*) and priority, grounded in a RAG knowledge
base of BA references stored in a local **Qdrant**. Humans can override priority/rank at any time; the agent's
original judgement is kept alongside the override.

## Quick start
```bash
docker run -d --name qdrant-local -p 6333:6333 -p 6334:6334 -v "$PWD/qdrant_storage:/qdrant/storage" qdrant/qdrant
uv sync
uv run ra ingest --recreate                       # chunk PDFs -> embed locally -> Qdrant (no LLM / API cost)
export ANTHROPIC_API_KEY=...                      # only needed for `analyze`
uv run ra analyze examples/requirements.json --name demo
uv run ra list                                    # ranked backlog ('*' = human-adjusted)
uv run ra adjust BR-002.01 --priority high --rank 1 --note "CFO request" --by alice
uv run ra export latest --format json --out backlog.json    # hand-off to coding agents
uv run ra search "estimate effort" --op effort_estimation   # inspect retrieval
uv run pytest
```
Input: `.txt` / `.md` are read as one whole document (BRD/PRD): the agent extracts the requirements, then analyses each with the full document as context (`--mode lines` = one requirement per line). Also `.json` (objects with `id,title,description[,stakeholder]`, or strings) and `.csv`.

## How it works
1. **Ingestion** (`requirements_analysis/ingestion`) - structural hierarchical chunking of the six PDFs in
   `docs/requirement-analysis` (rule-based, no LLM): split on headings, pack to 400-900 tokens, 10-15 % overlap only
   when a section must be split, parent (overview) / child links, and the metadata schema from the brief
   (`source, knowledge_area, technique, operation[], section_title, priority_for_agent, page_range, parent_section,
   decomposition_level, supports_token_effort`). `data/chunks.json` is the JSON list in the requested shape.
   Kept intact (may exceed 900 tokens): Effort-Impact matrix + quadrants, MoSCoW rules + Minimum Usable Subset,
   Wiegers value/cost/risk model, BABOK Functional Decomposition (9.12), IBM criteria for a good requirement and
   IBM "Breaking down requirements", IIBA Requirements Classification Schema. BABOK is limited to Chapter 6 + 9.12;
   IIBA to 1.5 and 2.5; low-value IBM chapters are skipped.
   The IBM PDF uses scrambled font encodings; `ibm_decoder.py` reverse-engineers them.
2. **Embeddings** - local `jinaai/jina-embeddings-v2-small-en` via fastembed (8k-token window, so chunks are embedded
   whole), cosine, with payload indexes on `source`, `operation`, `priority_for_agent`, ...
3. **Agent** (`requirements_analysis/agent`) - per business requirement: retrieve guidance filtered by `operation`
   -> Claude returns modules / sub-modules / sub-tasks with token estimates, impact, Wiegers ratings, MoSCoW, quality
   issues. Derived deterministically: effort bucket (<=15k Low, <=60k Medium, else High; `RA_EFFORT_*`), Effort-Impact
   quadrant, Wiegers priority (percent-based, as in the paper). Then one global prioritisation call ranks the whole
   backlog (quick wins first, MoSCoW, <=60 % Must effort); dependencies are enforced afterwards, and a rule-based
   fallback is used if that call fails.
4. **Human adjustment** - `ra adjust` stores `human_priority` / `human_rank` + an audit trail in Qdrant
   (`ra_requirements`). Order = effective priority level, then rank (a human rank wins ties). `--clear` reverts.

Config via env (`RA_` prefix) or `.env`: `RA_QDRANT_URL`, `RA_LLM_MODEL` (default `claude-sonnet-5-5`),
`RA_LLM_EFFORT`, `RA_EMBEDDING_MODEL`, ...
