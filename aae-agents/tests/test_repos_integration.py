"""End-to-end against a REAL local FalkorDB + the cgc CLI. Skipped automatically when either is unavailable."""
import uuid
from pathlib import Path

import pytest

from requirements_analysis.projects import ProjectStore
from requirements_analysis.repos.cgc import find_cgc
from requirements_analysis.repos.graph import GraphClient
from requirements_analysis.repos.service import RepositoryService
from requirements_analysis.repos.store import RepositoryStore


def _graph():
    try:
        g = GraphClient()
        g.ping()
        return g
    except Exception:
        return None


pytestmark = pytest.mark.skipif(not (find_cgc() and _graph()), reason="needs cgc and a local FalkorDB on :6379")


@pytest.fixture
def env(tmp_path):
    projects = ProjectStore(":memory:", seed=False)
    pid = f"aaetest{uuid.uuid4().hex[:8]}"
    projects.create(name=pid)  # id == slug(name) == pid
    g = _graph()
    svc = RepositoryService(projects, RepositoryStore(":memory:"), graph=g)
    yield svc, g, pid, tmp_path
    g.drop_project(pid)


def write(root: Path, rel: str, text: str):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_scan_loads_code_and_stack_assets_into_the_project_graph(env):
    svc, g, pid, tmp = env
    repo = tmp / "shop"
    write(repo, "app/main.py", "from fastapi import APIRouter\nrouter = APIRouter()\n\nclass Cart:\n    def total(self):\n        return 1\n\n@router.get('/api/cart')\ndef get_cart():\n    return Cart().total()\n")
    write(repo, "Dockerfile", "FROM python:3.13\nEXPOSE 8000\nCMD python app/main.py\n")
    write(repo, "scripts/run.sh", "#!/bin/bash\nset -euo pipefail\necho hi\n")
    write(repo, "pyproject.toml", '[project]\nname="shop"\ndependencies=["fastapi>=0.115"]\n')
    r = svc.add(pid, str(repo))
    assert set(r.stacks) == {"python", "docker", "unix"}

    done = svc.scan(r)
    assert done.status == "scanned" and done.summary["totalNodes"] > 10
    labels = done.summary["nodes"]
    assert labels["Function"] >= 2 and labels["Class"] >= 1 and labels["File"] >= 3  # CodeGraphContext
    assert labels["AaeDockerfile"] == 1 and labels["AaeScript"] == 1 and labels["AaeDependency"] == 1 and labels["AaeEndpoint"] == 1
    rows = g.query(pid, "MATCH (r:Repository)-[:HAS_ASSET]->(e:AaeEndpoint) RETURN r.name, e.method, e.route")
    assert rows == [["shop", "GET", "/api/cart"]]
    linked = g.query(pid, "MATCH (e:AaeEndpoint)-[:IMPLEMENTED_BY]->(f:Function) RETURN f.name")
    assert linked == [["get_cart"]]  # asset linked to the parsed code
    assert g.query(pid, "MATCH (r:Repository)-[:USES_STACK]->(s:AaeStack) RETURN s.name ORDER BY s.name") == [["docker"], ["python"], ["unix"]]
    assert g.query(pid, "MATCH (d:AaeDockerfile)-[:BASED_ON]->(i:AaeImage) RETURN i.name, i.tag") == [["python", "3.13"]]

    # rescan after a change: replaced, not duplicated
    write(repo, "scripts/extra.sh", "#!/bin/bash\n")
    again = svc.scan(svc.store.get(r.id))
    assert again.summary["nodes"]["AaeScript"] == 2 and again.summary["nodes"]["AaeDockerfile"] == 1
    assert again.summary["nodes"]["Repository"] == 1

    with pytest.raises(ValueError):
        g.query(pid, "MATCH (n) DETACH DELETE n")  # read-only guard

    svc.remove(pid, r.id)
    assert g.summary(pid, str(repo.resolve()))["totalNodes"] == 0


def test_ingestion_settings_readiness_and_markdown_with_real_cgc(env):
    svc, g, pid, tmp = env
    repo = tmp / "docs-app"
    write(repo, "top.py", "def top():\n    return 1\n")
    write(repo, "pkg/inner.py", "def inner():\n    return 2\n")
    write(repo, "README.md", "# hi\n")
    write(repo, "Dockerfile", "FROM python:3.13\nEXPOSE 80\n")
    r = svc.add(pid, str(repo), description="Demo app", index_markdown=False, include_subdirectories=False)
    done = svc.scan(r)
    names = {row[0] for row in g.query(pid, "MATCH (f:Function) RETURN f.name")}
    assert names == {"top", "<module>"} or "inner" not in names  # subdirectory excluded
    assert g.query(pid, "MATCH (f:File) WHERE f.name = 'README.md' RETURN f.name") == []  # markdown excluded
    assert not (repo / ".cgcignore").exists()

    again = svc.update_settings(pid, r.id, index_markdown=True, include_subdirectories=True)
    done = svc.scan(again)
    assert {row[0] for row in g.query(pid, "MATCH (f:Function) RETURN f.name")} >= {"top", "inner"}
    assert g.query(pid, "MATCH (f:File) WHERE f.name = 'README.md' RETURN f.name") == [["README.md"]]
    rd = svc.readiness(svc.store.get(r.id))
    assert rd["scanned"] and rd["score"] >= 70

    text, path = svc.markdown(pid, r.id)
    assert text.startswith("# docs-app") and "Demo app" in text and "## Files" in text and "`pkg/inner.py`" in text
    assert "## Docker" in text and "python:3.13" in text and path.exists() and path.name == "docs-app.md"
