"""Generate a structured Markdown overview of a repository from its knowledge graph."""
from __future__ import annotations

from pathlib import Path

from ..config import settings
from .graph import GraphClient, _scope
from .readiness import readiness
from .store import Repository
from .stacks import STACKS


def _rows(g: GraphClient, repo: Repository, cypher: str) -> list[list]:
    graph = g.graph(repo.project_id)
    return graph.ro_query(cypher, {"repo": repo.path, "prefix": repo.path.rstrip("/") + "/"}).result_set


def _table(headers: list[str], rows: list[list]) -> str:
    if not rows:
        return "_None found._\n"
    esc = lambda v: str(v if v is not None else "").replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)] +
                     ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows]) + "\n"


def _rel(repo: Repository, path: str) -> str:
    return path[len(repo.path):].lstrip("/") if path and path.startswith(repo.path) else (path or "")


def generate_markdown(g: GraphClient, repo: Repository) -> str:
    s = _scope("n")
    nodes, rel = repo.summary.get("nodes", {}), lambda p: _rel(repo, p)
    r = readiness(repo)
    out = [f"# {repo.name}", ""]
    if repo.description:
        out += [repo.description, ""]
    out += ["| | |", "|---|---|", f"| Project | `{repo.project_id}` |",
            f"| Location | `{repo.path}` |", f"| Branch | {repo.branch or '—'} |", f"| Remote | {repo.remote_url or '—'} |",
            f"| Visibility | {repo.visibility} |",
            f"| Stacks | {', '.join(STACKS[x].label if x in STACKS else x for x in repo.stacks) or '—'} |",
            f"| Last scan | {repo.last_scan_at or 'never'} |", f"| Knowledge readiness | {r['score']}% ({r['label']}) |", ""]
    if not repo.last_scan_at:
        return "\n".join(out + ["> This repository has not been scanned yet, so there is nothing to document. Scan it first.", ""])
    out += ["## Graph summary", "", _table(["Node type", "Count"], [[k, v] for k, v in list(nodes.items())[:15]])]

    files = _rows(g, repo, f"MATCH (n:File) WHERE {s} RETURN n.path ORDER BY n.path LIMIT 80")
    out += ["## Files", "", *[f"- `{rel(p[0])}`" for p in files], ""]
    classes = _rows(g, repo, f"MATCH (n:Class) WHERE {s} RETURN n.name, n.path, n.lang ORDER BY n.path, n.name LIMIT 60")
    out += ["## Classes", "", _table(["Class", "File", "Language"], [[c[0], rel(c[1]), c[2]] for c in classes])]
    complex_fns = _rows(g, repo, f"MATCH (n:Function) WHERE {s} AND n.cyclomatic_complexity IS NOT NULL RETURN n.name, n.path, n.cyclomatic_complexity "
                                 "ORDER BY n.cyclomatic_complexity DESC LIMIT 10")
    out += ["## Most complex functions", "", _table(["Function", "File", "Cyclomatic complexity"], [[c[0], rel(c[1]), c[2]] for c in complex_fns])]

    eps = _rows(g, repo, f"MATCH (n:AaeEndpoint) WHERE {s} RETURN n.method, n.route, n.handler, n.path ORDER BY n.route, n.method LIMIT 200")
    if eps:
        out += ["## HTTP endpoints", "", _table(["Method", "Route", "Handler", "File"], [[e[0], e[1], e[2], rel(e[3])] for e in eps])]
    deps = _rows(g, repo, f"MATCH (n:AaeDependency) WHERE {s} RETURN n.ecosystem, n.name, n.version, n.scope ORDER BY n.ecosystem, n.name LIMIT 300")
    if deps:
        out += ["## Dependencies", "", _table(["Ecosystem", "Package", "Version", "Scope"], deps)]
    dfs = _rows(g, repo, f"MATCH (n:AaeDockerfile) WHERE {s} RETURN n.name, n.path, n.base_images, n.exposed_ports, n.runs_as_root, n.has_healthcheck")
    svcs = _rows(g, repo, f"MATCH (n:AaeComposeService) WHERE {s} RETURN n.name, n.image, n.ports, n.file")
    if dfs or svcs:
        out += ["## Docker", ""]
        if dfs:
            out += [_table(["Dockerfile", "Base images", "Ports", "Runs as root", "Healthcheck"], [[rel(d[1]), ", ".join(d[2] or []), ", ".join(d[3] or []), d[4], d[5]] for d in dfs])]
        if svcs:
            out += ["### Compose services", "", _table(["Service", "Image", "Ports", "File"], [[v[0], v[1], ", ".join(v[2] or []), v[3]] for v in svcs])]
    scripts = _rows(g, repo, f"MATCH (n:AaeScript) WHERE {s} RETURN n.path, n.strict_mode, n.uses_sudo, n.curl_pipe_shell ORDER BY n.path")
    if scripts:
        out += ["## Shell scripts", "", _table(["Script", "Strict mode", "Uses sudo", "curl | sh"], [[rel(x[0]), x[1], x[2], x[3]] for x in scripts])]
    cfgs = _rows(g, repo, f"MATCH (n:AaeSpringConfig) WHERE {s} RETURN n.path, n.profile, n.server_port, n.hardcoded_secret_keys")
    if cfgs:
        out += ["## Spring configuration", "", _table(["File", "Profile", "Server port", "Keys with hard-coded secrets"], [[rel(c[0]), c[1], c[2], ", ".join(c[3] or [])] for c in cfgs])]
    comps = _rows(g, repo, f"MATCH (n:AaeSpringComponent) WHERE {s} RETURN n.kind, n.name, n.path ORDER BY n.kind, n.name LIMIT 150")
    if comps:
        out += ["## Spring components", "", _table(["Kind", "Class", "File"], [[c[0], c[1], rel(c[2])] for c in comps])]
    npm = _rows(g, repo, f"MATCH (n:AaeNpmScript) WHERE {s} RETURN n.name, n.command ORDER BY n.name")
    if npm:
        out += ["## npm scripts", "", _table(["Script", "Command"], npm)]
    return "\n".join(out).rstrip() + "\n"


def save_markdown(repo: Repository, text: str) -> Path:
    d = settings.repos_workspace.parent / "docs" / repo.project_id
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{repo.name}.md"
    p.write_text(text, encoding="utf-8")
    return p
