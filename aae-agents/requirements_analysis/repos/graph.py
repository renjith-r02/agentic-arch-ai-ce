"""FalkorDB access: one graph per project (`aae_<project id>`), shared by CodeGraphContext and AAE's scanners."""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from ..config import settings
from .scanners import Facts

LABEL_RE = re.compile(r"^Aae[A-Za-z]+$")
REL_RE = re.compile(r"^[A-Z_]+$")


def graph_name(project_id: str) -> str:
    return settings.falkordb_graph_prefix + re.sub(r"[^A-Za-z0-9_]", "_", project_id)


def _scope(var: str = "n") -> str:
    """Cypher predicate: node belongs to repository $repo (by path, or by the `repo` tag on Aae nodes)."""
    return f"({var}.repo = $repo OR {var}.path = $repo OR {var}.path STARTS WITH $prefix)"


class GraphClient:
    def __init__(self, host: str | None = None, port: int | None = None, password: str | None = None, db: Any = None):
        if db is None:
            from falkordb import FalkorDB

            db = FalkorDB(host=host or settings.falkordb_host, port=port or settings.falkordb_port,
                          password=password or settings.falkordb_password)
        self._db = db

    def ping(self) -> bool:
        self._db.list_graphs()
        return True

    def graph(self, project_id: str):
        return self._db.select_graph(graph_name(project_id))

    def exists(self, project_id: str) -> bool:
        return graph_name(project_id) in self._db.list_graphs()

    # ---- writing AAE facts --------------------------------------------------------------
    def clear_facts(self, project_id: str, repo: str) -> None:
        if self.exists(project_id):
            self.graph(project_id).query("MATCH (n) WHERE n.repo = $repo AND any(l IN labels(n) WHERE l STARTS WITH 'Aae') DETACH DELETE n", {"repo": repo})

    def write_facts(self, project_id: str, repo: str, facts: Facts, stacks: list[str]) -> dict[str, int]:
        """Replace this repository's `Aae*` nodes; link them to the Repository and to code nodes."""
        g = self.graph(project_id)
        self.clear_facts(project_id, repo)
        counts: dict[str, int] = defaultdict(int)
        by_label: dict[str, list[dict]] = defaultdict(list)
        for n in facts.nodes:
            if not LABEL_RE.match(n.label):
                raise ValueError(f"bad label {n.label}")
            by_label[n.label].append({"key": n.key, "props": {k: v for k, v in n.props.items() if v is not None}})
        for label, rows in by_label.items():
            g.query(f"UNWIND $rows AS row MERGE (n:{label} {{key: row.key, repo: $repo}}) SET n += row.props", {"rows": rows, "repo": repo})
            counts[label] = len(rows)
            g.query(f"MATCH (r:Repository {{path: $repo}}), (n:{label} {{repo: $repo}}) MERGE (r)-[:HAS_ASSET]->(n)", {"repo": repo})
            # attach to the code graph: file node of the asset, and the class/function it describes
            g.query(f"MATCH (n:{label} {{repo: $repo}}) MATCH (f:File) WHERE f.path = n.path MERGE (f)-[:DECLARES]->(n)", {"repo": repo})
            for code in ("Class", "Function"):
                g.query(f"MATCH (n:{label} {{repo: $repo}}) WHERE n.symbol IS NOT NULL AND n.symbol <> '' "
                        f"MATCH (c:{code}) WHERE c.path = n.path AND c.name = n.symbol MERGE (n)-[:IMPLEMENTED_BY]->(c)", {"repo": repo})
        edges: dict[tuple, list[dict]] = defaultdict(list)
        for e in facts.edges:
            if not (LABEL_RE.match(e.src[0]) and LABEL_RE.match(e.dst[0]) and REL_RE.match(e.rel)):
                raise ValueError(f"bad edge {e}")
            edges[(e.src[0], e.rel, e.dst[0])].append({"a": e.src[1], "b": e.dst[1], "props": e.props})
        for (a, rel, b), rows in edges.items():
            g.query(f"UNWIND $rows AS row MATCH (x:{a} {{key: row.a, repo: $repo}}), (y:{b} {{key: row.b, repo: $repo}}) "
                    f"MERGE (x)-[r:{rel}]->(y) SET r += row.props", {"rows": rows, "repo": repo})
        for s in stacks:  # (Repository)-[:USES_STACK]->(AaeStack)
            g.query("MATCH (r:Repository {path: $repo}) MERGE (s:AaeStack {key: $s, repo: $repo}) SET s.name = $s MERGE (r)-[:USES_STACK]->(s)", {"repo": repo, "s": s})
        counts["AaeStack"] = len(stacks)
        return dict(counts)

    # ---- reading ---------------------------------------------------------------------------
    def summary(self, project_id: str, repo: str) -> dict:
        """Node/relationship counts scoped to one repository."""
        if not self.exists(project_id):
            return {"nodes": {}, "relationships": {}, "totalNodes": 0, "totalRelationships": 0}
        g, params = self.graph(project_id), {"repo": repo, "prefix": repo.rstrip("/") + "/"}
        nodes = {r[0]: r[1] for r in g.query(f"MATCH (n) WHERE {_scope()} RETURN labels(n)[0], count(n)", params).result_set}
        rels = {r[0]: r[1] for r in g.query(f"MATCH (n)-[e]->() WHERE {_scope()} RETURN type(e), count(e)", params).result_set}
        return {"nodes": dict(sorted(nodes.items(), key=lambda kv: -kv[1])), "relationships": dict(sorted(rels.items(), key=lambda kv: -kv[1])),
                "totalNodes": sum(nodes.values()), "totalRelationships": sum(rels.values())}

    def code_units(self, project_id: str, repo: str) -> list[dict]:
        """Functions, classes/interfaces and stack assets of one repository, for indexing in Qdrant."""
        if not self.exists(project_id):
            return []
        g, params = self.graph(project_id), {"repo": repo, "prefix": repo.rstrip("/") + "/"}
        units: list[dict] = []
        for label, kind in (("Function", "function"), ("Class", "class"), ("Interface", "class")):
            rows = g.query(f"MATCH (n:{label}) WHERE {_scope()} AND n.source IS NOT NULL AND n.source <> '' "
                           "RETURN n.name, n.path, n.line_number, n.end_line, n.source, n.lang, n.docstring", params).result_set
            units += [{"kind": kind, "name": r[0], "path": r[1], "line": r[2], "end_line": r[3], "source": r[4], "lang": r[5], "doc": r[6] or ""} for r in rows]
        for label, kind in (("AaeEndpoint", "endpoint"), ("AaeDockerfile", "asset"), ("AaeComposeService", "asset"), ("AaeScript", "asset"),
                            ("AaeSpringConfig", "asset"), ("AaeBuildFile", "asset")):
            for r in g.query(f"MATCH (n:{label}) WHERE {_scope()} RETURN properties(n)", params).result_set:
                units.append({"kind": kind, "label": label, "props": r[0]})
        return units

    def symbol_source(self, project_id: str, abs_path: str, name: str) -> dict | None:
        """Current source of a function/class (as indexed from the repository)."""
        if not self.exists(project_id):
            return None
        for label in ("Class", "Interface", "Function"):  # a class before its constructor, which has the same name in Java
            rows = self.graph(project_id).query(f"MATCH (n:{label}) WHERE n.path = $path AND n.name = $name AND n.source IS NOT NULL RETURN n.source, n.lang, n.line_number LIMIT 1",
                                                {"path": abs_path, "name": name}).result_set
            if rows:
                return {"source": rows[0][0], "lang": rows[0][1], "line": rows[0][2]}
        return None

    def impact_neighbors(self, project_id: str, path: str, name: str, limit: int = 12) -> dict[str, list[dict]]:
        """Structural neighbours of a function/class: who calls it, what it calls, endpoints it implements, files importing its file."""
        if not self.exists(project_id):
            return {}
        g, p = self.graph(project_id), {"path": path, "name": name, "limit": limit}
        out = {
            "callers": g.query("MATCH (c:Function)-[:CALLS]->(f:Function) WHERE f.path = $path AND f.name = $name AND NOT (c.path = $path AND c.name = $name) "
                               "RETURN DISTINCT c.name, c.path, c.line_number LIMIT $limit", p).result_set,
            "callees": g.query("MATCH (f:Function)-[:CALLS]->(c:Function) WHERE f.path = $path AND f.name = $name AND NOT (c.path = $path AND c.name = $name) "
                               "RETURN DISTINCT c.name, c.path, c.line_number LIMIT $limit", p).result_set,
            "endpoints": g.query("MATCH (e:AaeEndpoint)-[:IMPLEMENTED_BY]->(f) WHERE f.path = $path AND f.name = $name "
                                 "RETURN DISTINCT e.method, e.route, e.path LIMIT $limit", p).result_set,
            "subclasses": g.query("MATCH (s:Class)-[:INHERITS]->(c:Class) WHERE c.path = $path AND c.name = $name RETURN DISTINCT s.name, s.path, s.line_number LIMIT $limit", p).result_set,
        }
        return {k: [list(r) for r in v] for k, v in out.items()}

    def query(self, project_id: str, cypher: str, params: dict | None = None, limit: int = 200) -> list[list]:
        """Read-only Cypher against a project's graph."""
        if re.search(r"\b(CREATE|MERGE|DELETE|SET|REMOVE|DROP|CALL|LOAD|FOREACH)\b", cypher, re.I):
            raise ValueError("only read-only queries are allowed")
        res = self.graph(project_id).ro_query(cypher, params or {})
        out = []
        for row in res.result_set[:limit]:
            out.append([getattr(c, "properties", c) if hasattr(c, "properties") else c for c in row])
        return out

    def delete_repository(self, project_id: str, repo: str) -> None:
        """Remove everything belonging to one repository (nodes under its path, its Repository node and Aae nodes)."""
        if self.exists(project_id):
            self.graph(project_id).query(f"MATCH (n) WHERE {_scope()} DETACH DELETE n", {"repo": repo, "prefix": repo.rstrip("/") + "/"})

    def drop_project(self, project_id: str) -> None:
        if self.exists(project_id):
            self.graph(project_id).delete()
