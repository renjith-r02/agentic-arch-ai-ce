import json
import subprocess
from pathlib import Path

import pytest

from requirements_analysis.projects import ProjectStore
from requirements_analysis.repos.cgc import parse_summary
from requirements_analysis.repos.config_file import FILENAME, RepoConfig, RepoConfigError, read_config, write_config
from requirements_analysis.repos.graph import GraphClient, graph_name
from requirements_analysis.repos.scanners import Facts
from requirements_analysis.repos.service import RepoConflict, RepoError, RepoNotFound, RepositoryService
from requirements_analysis.repos.store import RepositoryStore


def make_repo(root: Path, name="demo", git=True) -> Path:
    d = root / name
    d.mkdir()
    (d / "Dockerfile").write_text("FROM python:3.13\n")
    (d / "app.py").write_text("print('x')\n")
    if git:
        subprocess.run(["git", "init", "-q", "-b", "trunk", str(d)], check=True)
    return d


@pytest.fixture
def svc(tmp_path):
    return RepositoryService(ProjectStore(":memory:"), RepositoryStore(":memory:"), graph=object())


def test_parse_summary_joins_wrapped_values():
    t = "| Metric | Value |\n|---+---|\n| Total scanned files | 9 |\n| Files by extension | .md: 1, .py: 7, |\n|  | 1 |\n| Function nodes | 57 |"
    assert parse_summary(t) == {"Total scanned files": "9", "Files by extension": ".md: 1, .py: 7, 1", "Function nodes": "57"}


def test_config_file_roundtrip_and_project_binding(tmp_path):
    d = tmp_path / "r"
    d.mkdir()
    assert read_config(d) is None
    cfg = RepoConfig(project_id="aae", project_name="AAE", repository_id="aae-r", repository_name="r", graph="aae_aae")
    p = write_config(d, cfg)
    assert p.name == FILENAME and json.loads(p.read_text())["projectId"] == "aae"
    first = read_config(d).created_at
    write_config(d, RepoConfig(project_id="aae"))  # same project: idempotent, keeps created_at
    assert read_config(d).created_at == first
    with pytest.raises(RepoConfigError, match="already belongs to project 'aae'"):
        write_config(d, RepoConfig(project_id="other"))
    (d / FILENAME).write_text("{not json")
    with pytest.raises(RepoConfigError):
        read_config(d)


def test_add_repository_writes_config_and_detects_stacks(svc, tmp_path):
    d = make_repo(tmp_path)
    r = svc.add("stylesync", str(d))
    assert r.id == "stylesync-demo" and r.name == "demo" and r.path == str(d.resolve()) and r.branch == "trunk"
    assert set(r.stacks) == {"docker", "python"} and r.status == "registered"
    cfg = json.loads((d / FILENAME).read_text())
    assert cfg["projectId"] == "stylesync" and cfg["projectName"] == "StyleSync Wardrobe" and cfg["repositoryId"] == "stylesync-demo"
    assert cfg["graph"] == graph_name("stylesync") == "aae_stylesync"
    assert [x.id for x in svc.list("stylesync")] == ["stylesync-demo"]


def test_add_validation_and_conflicts(svc, tmp_path):
    d = make_repo(tmp_path)
    svc.add("stylesync", str(d), stacks=["docker"])
    assert svc.store.get("stylesync-demo").stacks == ["docker"]  # explicit stack selection wins over detection
    with pytest.raises(RepoConflict):  # same path again (even for another project)
        svc.add("aae", str(d))
    other = make_repo(tmp_path, "other", git=False)
    write_config(other, RepoConfig(project_id="aae"))
    with pytest.raises(RepoConflict, match="belongs to project 'aae'"):
        svc.add("stylesync", str(other))
    assert svc.add("aae", str(other)).project_id == "aae"  # already tagged for this project: fine
    with pytest.raises(RepoError, match="path not found"):
        svc.add("aae", str(tmp_path / "nope"))
    with pytest.raises(RepoError, match="not a directory"):
        svc.add("aae", str(d / "app.py"))
    with pytest.raises(RepoError, match="unknown stack"):
        svc.add("aae", str(make_repo(tmp_path, "third")), stacks=["cobol"])
    with pytest.raises(RepoNotFound):
        svc.add("ghost", str(d))
    assert not (tmp_path / "third" / FILENAME).exists()  # nothing written when validation fails


def test_add_from_git_url_clones_into_workspace(svc, tmp_path, monkeypatch):
    from requirements_analysis.config import settings

    monkeypatch.setattr(settings, "repos_workspace", tmp_path / "ws")
    src = make_repo(tmp_path, "origin")
    subprocess.run(["git", "-C", str(src), "-c", "user.email=a@b", "-c", "user.name=n", "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(src), "-c", "user.email=a@b", "-c", "user.name=n", "commit", "-qm", "i"], check=True)
    r = svc.add("stylesync", f"file://{src}", name="copy")
    assert r.source == "clone" and Path(r.path) == (tmp_path / "ws" / "stylesync" / "copy").resolve() and (Path(r.path) / FILENAME).exists()
    assert r.remote_url == f"file://{src}"
    with pytest.raises(RepoError, match="git clone failed"):
        svc.add("stylesync", "https://invalid.invalid/x/y.git", name="bad")


def test_inspect(svc, tmp_path):
    d = make_repo(tmp_path)
    i = svc.inspect(str(d))
    assert i["ok"] and i["kind"] == "local" and i["name"] == "demo" and {s["id"] for s in i["stacks"]} == {"docker", "python"} and i["projectId"] is None
    svc.add("aae", str(d))
    assert svc.inspect(str(d))["projectId"] == "aae"
    assert svc.inspect("https://github.com/acme/app.git")["kind"] == "remote"
    assert not svc.inspect(str(tmp_path / "nope"))["ok"] and not svc.inspect("  ")["ok"]


def test_remove_deletes_config_and_calls_graph(tmp_path):
    calls = []

    class G:
        def delete_repository(self, pid, path):
            calls.append((pid, path))

    s = RepositoryService(ProjectStore(":memory:"), RepositoryStore(":memory:"), graph=G())
    s._graph = G()
    d = make_repo(tmp_path)
    r = s.add("aae", str(d))
    s.remove("aae", r.id)
    assert calls == [("aae", r.path)] and not (d / FILENAME).exists() and s.list("aae") == []
    with pytest.raises(RepoNotFound):
        s.remove("aae", r.id)


class FakeGraph:
    def __init__(self):
        self.written = None

    def write_facts(self, pid, repo, facts, stacks):
        self.written = (pid, repo, len(facts.nodes), stacks)
        return {"AaeDockerfile": 1}

    def summary(self, pid, repo):
        return {"nodes": {"File": 2}, "relationships": {"CONTAINS": 3}, "totalNodes": 2, "totalRelationships": 3}


def test_scan_pipeline_records_summary_and_failures(tmp_path, monkeypatch):
    from requirements_analysis.repos import service as mod

    s = RepositoryService(ProjectStore(":memory:"), RepositoryStore(":memory:"), graph=object())
    s._graph = FakeGraph()
    d = make_repo(tmp_path)
    r = s.add("aae", str(d))
    monkeypatch.setattr(mod, "index_repository", lambda pid, path, on_line, force: (on_line("Total scanned files | 2"), {"seconds": 1.5, "table": {"Total scanned files": "2"}})[1])
    logs = []
    done = s.scan(r, log=logs.append)
    assert done.status == "scanned" and done.summary["totalNodes"] == 2 and done.summary["assets"] == {"AaeDockerfile": 1}
    assert done.summary["cgc"] == {"Total scanned files": "2"} and done.last_scan_seconds == 1.5 and done.last_scan_at
    assert s._graph.written[0] == "aae" and set(s._graph.written[3]) == {"docker", "python"} and any("stacks:" in l for l in logs)
    # second scan forces a rebuild
    seen = {}
    monkeypatch.setattr(mod, "index_repository", lambda pid, path, on_line, force: seen.update(force=force) or {"seconds": 1, "table": {}})
    s.scan(s.store.get(r.id))
    assert seen["force"] is True

    def boom(*a, **k):
        raise mod.CgcError("cgc exploded")

    monkeypatch.setattr(mod, "index_repository", boom)
    with pytest.raises(mod.CgcError):
        s.scan(s.store.get(r.id))
    failed = s.store.get(r.id)
    assert failed.status == "failed" and "cgc exploded" in failed.last_scan_error
    d_gone = tmp_path / "gone"
    d_gone.mkdir()
    r2 = s.add("aae", str(d_gone))
    __import__('shutil').rmtree(d_gone)
    assert s.scan(r2).status == "failed"


def test_scan_removes_only_the_cgcignore_it_caused(tmp_path, monkeypatch):
    from requirements_analysis.repos import service as mod

    s = RepositoryService(ProjectStore(":memory:"), RepositoryStore(":memory:"), graph=object())
    s._graph = FakeGraph()

    def fake_index(pid, path, on_line, force):
        ig = Path(path) / ".cgcignore"
        if not ig.exists():
            ig.write_text("# Auto-generated by CodeGraphContext\nnode_modules/\n")
        return {"seconds": 0.1, "table": {}}

    monkeypatch.setattr(mod, "index_repository", fake_index)
    a = make_repo(tmp_path, "a")
    s.scan(s.add("aae", str(a)))
    assert not (a / ".cgcignore").exists()
    b = make_repo(tmp_path, "b")
    (b / ".cgcignore").write_text("# mine\n*.log\n")
    s.scan(s.add("aae", str(b)))
    assert (b / ".cgcignore").read_text() == "# mine\n*.log\n"


def test_readiness_estimate_and_scanned_score():
    from requirements_analysis.repos.readiness import readiness
    from requirements_analysis.repos.store import Repository

    fresh = Repository(id="r", project_id="p", name="r", path="/x", stacks=["python"])
    r = readiness(fresh)
    assert r["score"] == 40 and not r["scanned"]
    assert readiness(fresh.model_copy(update={"stacks": []}))["score"] == 20
    scanned = fresh.model_copy(update={"last_scan_at": "t", "status": "scanned", "stacks": ["python", "docker"], "summary": {
        "nodes": {"Function": 10, "Class": 2, "AaeEndpoint": 3, "AaeStack": 2},
        "cgc": {"Files by extension": ".md (generic): 1, .py (python): 7, .toml (generic): 2"}}})
    good = readiness(scanned)
    assert good["scanned"] and good["score"] >= 90 and good["label"] == "Ready" and any("7 of 10" in n for n in good["notes"])
    assert readiness(scanned.model_copy(update={"status": "failed"}))["score"] <= 40
    empty = readiness(scanned.model_copy(update={"summary": {"nodes": {}, "cgc": {"Files by extension": ".md (generic): 3"}}, "stacks": []}))
    assert empty["score"] < 50 and empty["label"] != "Ready"


def test_update_settings_and_visibility_validation(svc, tmp_path):
    d = make_repo(tmp_path)
    r = svc.add("aae", str(d), description=" Shop ", visibility="private", index_markdown=False, include_subdirectories=False, auto_sync=True)
    assert (r.description, r.visibility, r.index_markdown, r.include_subdirectories, r.auto_sync) == ("Shop", "private", False, False, True)
    u = svc.update_settings("aae", r.id, visibility="public", index_markdown=True, description="New")
    assert (u.visibility, u.index_markdown, u.description, u.include_subdirectories) == ("public", True, "New", False)
    with pytest.raises(RepoError):
        svc.update_settings("aae", r.id, visibility="secret")
    with pytest.raises(RepoError):
        svc.update_settings("aae", r.id, stacks=["cobol"])
    with pytest.raises(RepoError):
        svc.add("aae", str(make_repo(tmp_path, "z")), visibility="nope")


def test_ingestion_settings_write_temporary_cgcignore(svc, tmp_path, monkeypatch):
    from requirements_analysis.repos import service as mod

    seen = {}

    def fake_index(pid, path, on_line, force):
        seen["ignore"] = (Path(path) / ".cgcignore").read_text() if (Path(path) / ".cgcignore").exists() else None
        return {"seconds": 0.1, "table": {}}

    monkeypatch.setattr(mod, "index_repository", fake_index)
    svc._graph = FakeGraph()
    d = make_repo(tmp_path)
    r = svc.add("aae", str(d), index_markdown=False, include_subdirectories=False)
    svc.scan(r)
    assert "*.md" in seen["ignore"] and "*/" in seen["ignore"] and "node_modules/" in seen["ignore"]
    assert not (d / ".cgcignore").exists()  # removed after the scan
    # defaults need no ignore file; a user's own .cgcignore is never replaced
    e = make_repo(tmp_path, "e")
    svc.scan(svc.add("aae", str(e)))
    assert seen["ignore"] is None
    f = make_repo(tmp_path, "f")
    (f / ".cgcignore").write_text("mine/\n")
    logs = []
    svc.scan(svc.add("aae", str(f), index_markdown=False), log=logs.append)
    assert (f / ".cgcignore").read_text() == "mine/\n" and any("own .cgcignore" in l for l in logs)


def test_fingerprint_changes_with_commits_and_edits(tmp_path):
    from requirements_analysis.repos.service import fingerprint

    d = make_repo(tmp_path)
    assert fingerprint(tmp_path / "nope") is None
    run = lambda *a: subprocess.run(["git", "-C", str(d), "-c", "user.email=a@b", "-c", "user.name=n", *a], check=True, capture_output=True)
    run("add", "-A")
    run("commit", "-qm", "one")
    f1 = fingerprint(d)
    (d / "app.py").write_text("changed\n")
    f2 = fingerprint(d)
    run("commit", "-qam", "two")
    f3 = fingerprint(d)
    assert len({f1, f2, f3}) == 3 and fingerprint(d) == f3  # stable when nothing changes
