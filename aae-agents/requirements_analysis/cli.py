"""Command line entry point: `ra ingest | search | analyze | list | adjust | export`."""
from __future__ import annotations

import typer

from .config import settings

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Requirements analysis agent")


@app.command()
def ingest(recreate: bool = typer.Option(False, help="Drop and rebuild the Qdrant collection"),
           file: str = typer.Option(None, help="A knowledge-base Markdown file (default: the bundled ra_knowledge_base.md)"),
           qdrant_url: str = typer.Option(None, help="Override RA_QDRANT_URL")):
    """Embed the knowledge base locally and store it in Qdrant."""
    from pathlib import Path
    from .ingestion.load import ingest_knowledge
    from .knowledge_store import KnowledgeStore, make_client

    r = ingest_knowledge(KnowledgeStore(make_client(qdrant_url)), recreate=recreate, file=Path(file) if file else None)
    typer.echo(f"Indexed {r['indexed']} chunks into '{r['collection']}' ({r['total']} points total)")


@app.command()
def search(query: str, operation: list[str] = typer.Option(None, "--op"), limit: int = 5):
    """Debug retrieval against the knowledge base."""
    from .knowledge_store import KnowledgeStore

    for h in KnowledgeStore().search(query, operations=operation or None, limit=limit):
        typer.echo(f"{h['score']:.3f}  [{h['source']}] {h['section_title']}  ({h['priority_for_agent']})")


def _result_store(qdrant_url: str | None = None):
    from .agent.result_store import ResultStore
    from .knowledge_store import make_client

    return ResultStore(make_client(qdrant_url))


@app.command()
def analyze(path: str = typer.Argument(..., help="requirements .json / .csv / .txt"),
            name: str = typer.Option(None, help="Run name"),
            mode: str = typer.Option("auto", help="auto | document | lines. .txt/.md are read as ONE document "
                                                  "(requirements extracted from the whole text); lines = one "
                                                  "requirement per line"),
            provider: str = typer.Option(None, help="anthropic | gemini | auto (default RA_LLM_PROVIDER)"),
            model: str = typer.Option(None, help="Model name (default RA_LLM_MODEL / RA_GEMINI_MODEL)"),
            fmt: str = typer.Option("md", "--format", help="Also print: md | json | csv | none")):
    """Analyse requirements -> prioritised requirements with tasks (needs ANTHROPIC_API_KEY or GEMINI_API_KEY)."""
    from pathlib import Path
    from .agent.io import to_csv, to_json, to_markdown
    from .agent.llm import make_llm
    from .agent.runner import AnalysisMode, KnowledgeBaseEmptyError, run_analysis

    llm = make_llm(provider, model)
    try:
        run = run_analysis(Path(path), mode=AnalysisMode(mode), name=name, llm=llm,
                           progress=lambda m: typer.echo(m, err=True))
    except KnowledgeBaseEmptyError as exc:
        raise typer.BadParameter(str(exc)) from exc
    store = _result_store()
    store.save_run(run)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    (settings.output_dir / f"{run.run_id}.json").write_text(to_json(run))
    typer.echo(f"run {run.run_id} saved ({len(run.requirements)} requirements); tokens used: {llm.usage}", err=True)
    typer.echo({"md": to_markdown, "json": to_json, "csv": to_csv}.get(fmt, lambda r: "")(run))


@app.command()
def runs():
    """List stored analysis runs."""
    for r in _result_store().list_runs():
        typer.echo(f"{r['run_id']}  {r['created_at']}  {r['name']}  ({r.get('requirement_count', 0)} requirements)")


@app.command(name="list")
def list_(run_id: str = typer.Argument("latest")):
    """Show the ranked requirements of a run (human overrides applied)."""
    run = _result_store().load_run(run_id)
    typer.echo(f"{run.name} [{run.run_id}]")
    for n, s in enumerate(run.ranked(), 1):
        mark = "*" if s.overridden else " "
        typer.echo(f"{n:3d}{mark} {s.id:12s} {s.effective_priority:6s} {s.moscow:6s} impact={s.impact:6s} "
                   f"effort={s.effort_tokens:>7,} {s.quadrant:13s} {s.title}")
    typer.echo("(* = priority/rank adjusted by a human)")


@app.command()
def adjust(req_id: str, run_id: str = typer.Option("latest", "--run"),
           priority: str = typer.Option(None, help="High | Medium | Low"),
           rank: int = typer.Option(None, help="Position within its priority level (1 = first)"),
           note: str = typer.Option("", help="Why"), by: str = typer.Option("human", help="Who"),
           clear: bool = typer.Option(False, help="Revert to the agent's judgement")):
    """Human override of the agent's priority and/or rank for one requirement."""
    store = _result_store()
    rid = store.resolve_run_id(run_id)
    s = store.adjust(rid, req_id, priority=priority.capitalize() if priority else None, rank=rank,
                     note=note, by=by, clear=clear)
    typer.echo(f"{s.id}: agent={s.llm_priority}/{s.llm_rank} human={s.human_priority}/{s.human_rank} "
               f"-> effective {s.effective_priority}/{s.effective_rank}")


@app.command()
def export(run_id: str = typer.Argument("latest"), fmt: str = typer.Option("json", "--format", help="json | md | csv"),
           out: str = typer.Option(None, help="Write to file instead of stdout")):
    """Export a run (includes human overrides) for coding agents or review."""
    from pathlib import Path
    from .agent.io import to_csv, to_json, to_markdown

    text = {"json": to_json, "md": to_markdown, "csv": to_csv}[fmt](_result_store().load_run(run_id))
    Path(out).write_text(text) if out else typer.echo(text)


@app.command(name="purge-legacy")
def purge_legacy(yes: bool = typer.Option(False, "--yes", help="Do not ask for confirmation")):
    """Delete analyses made before sub-requirements were removed: the old Qdrant collection `ra_subrequirements` and every saved implementation brief
    (they describe sub-requirements). Tickets are kept. Re-analyse the requirements afterwards. Not reversible."""
    from .service import AnalysisService

    if not yes:
        typer.confirm("Delete the old analysis runs and all implementation briefs?", abort=True)
    typer.echo(AnalysisService().purge_legacy_analysis())
