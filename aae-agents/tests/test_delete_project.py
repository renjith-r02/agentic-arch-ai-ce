import pytest
from qdrant_client import models as qm

from requirements_analysis.config import settings
from requirements_analysis.repos.config_file import FILENAME, RepoConfig, write_config
from requirements_analysis.repos.store import Repository
from requirements_analysis.service import Conflict, NotFound, ServiceError


class RecordingGraph:
    def __init__(self, fail=False):
        self.dropped, self.fail = [], fail

    def drop_project(self, project_id):
        if self.fail:
            raise ConnectionError("FalkorDB is down")
        self.dropped.append(project_id)

    def delete_repository(self, *a):
        pass


@pytest.fixture
def populated(svc, tmp_path, monkeypatch):
    """Project 'stylesync' with a requirement + plan, tickets, a view, a registered local repository (with its .aae-repo.config) and an AAE clone + docs on disk."""
    monkeypatch.setattr(settings, "repos_workspace", tmp_path / "ws" / "repos")
    svc.repos._graph = RecordingGraph()
    svc.wait(svc.add_requirement("stylesync", title="Pay with gift cards", description="pay", external_id="M1", analyze_impact=False).id, 30)
    svc.wait(svc.start_requirement_plan("stylesync", "M1").id, 60)
    svc.create_ticket("stylesync", type="bug", title="A bug")
    svc.wait(svc.start_combine_diagrams("stylesync").id, 60)
    local = tmp_path / "myapp"
    local.mkdir()
    (local / "main.py").write_text("print('hi')")
    write_config(local, RepoConfig(project_id="stylesync", project_name="x", repository_id="stylesync-myapp", repository_name="myapp"))
    svc.repos.store.add(Repository(id="stylesync-myapp", project_id="stylesync", name="myapp", path=str(local), summary={"totalNodes": 42}))
    clone = settings.repos_workspace / "stylesync" / "cloned"
    clone.mkdir(parents=True)
    docs = settings.repos_workspace.parent / "docs" / "stylesync"
    docs.mkdir(parents=True)
    return svc, local, clone, docs


def test_footprint_lists_what_will_be_deleted(populated):
    svc, local, clone, docs = populated
    f = svc.project_footprint("stylesync")
    c = f["counts"]
    assert f["project"]["id"] == "stylesync" and c["requirements"] == 1 and "sub_requirements" not in c and c["analysis_runs"] == 1 and c["repositories"] == 1 and c["graph_nodes"] == 42
    assert c["tickets"] >= 2 and c["implementation_briefs"] == 1 and c["architecture_views"] == 1
    assert f["repositories"][0]["path"] == str(local) and f["running_jobs"] == [] and f["cloned_files"] == str(settings.repos_workspace / "stylesync")


def test_deleting_a_project_removes_everything_linked_to_it(populated):
    svc, local, clone, docs = populated
    svc.wait(svc.add_requirement("aae", title="Other project", description="x", external_id="O1", analyze_impact=False).id, 30)  # must survive
    svc.create_ticket("aae", type="task", title="keep me")
    with pytest.raises(ServiceError, match="confirmation does not match"):
        svc.delete_project("stylesync", "wrong")
    assert svc.projects.get("stylesync") is not None  # nothing was touched

    out = svc.delete_project("stylesync", " StyleSync Wardrobe ")  # the name, case/space-insensitive
    assert out["deleted"] == {"id": "stylesync", "name": "StyleSync Wardrobe"} and out["removed"]["requirements"] == 1
    assert svc.projects.get("stylesync") is None and svc.repos.graph.dropped == ["stylesync"]
    with pytest.raises(NotFound):
        svc.project("stylesync")
    # Qdrant: no runs / sub-requirements left, and the other project is intact
    assert svc.results.list_runs("stylesync") == [] and len(svc.results.list_runs("aae")) == 1
    left = svc.results.client.scroll(svc.results.collection, limit=1000, with_payload=True)[0]
    assert {p.payload["run_id"] for p in left} == {svc.results.list_runs("aae")[0]["run_id"]}  # runs and sub-requirements: only the other project's
    # SQLite: tickets (+ comments / activity), briefs, views, repositories and counters
    assert svc.tickets.list("stylesync") == [] and svc.tickets.activity("stylesync", "SW-1") == [] and svc.briefs.latest_for_project("stylesync") == []
    assert svc.views.list("stylesync") == [] and svc.repos.store.list("stylesync") == []
    assert len(svc.tickets.list("aae")) >= 1 and svc.projects.get("aae") is not None  # the other project is intact
    # files: the .aae-repo.config AAE wrote is gone but the user's own folder is kept; AAE's clone and docs are deleted
    assert local.exists() and (local / "main.py").exists() and not (local / FILENAME).exists()
    assert not clone.exists() and not (settings.repos_workspace / "stylesync").exists() and not docs.exists()
    # the id can be used again by a new project of the same name, starting from 01
    again = svc.projects.create(name="StyleSync Wardrobe")
    assert svc.projects.next_ref(again.id, "requirement") == f"REQ-{again.acronym}-01"  # numbering starts again


def test_a_failing_external_store_aborts_before_any_sql_is_deleted(populated):
    svc, *_ = populated
    svc.repos._graph = RecordingGraph(fail=True)
    from requirements_analysis.repos.service import RepoUnavailable

    with pytest.raises(RepoUnavailable, match="nothing was deleted"):
        svc.delete_project("stylesync", "stylesync")
    assert svc.projects.get("stylesync") is not None and len(svc.tickets.list("stylesync")) >= 2 and svc.repos.store.list("stylesync")
    svc.repos._graph = RecordingGraph()  # FalkorDB is back: the retry succeeds
    assert svc.delete_project("stylesync", "stylesync")["deleted"]["id"] == "stylesync"


def test_running_jobs_block_deletion(populated):
    svc, *_ = populated
    from requirements_analysis.service import Job

    svc._jobs["j1"] = Job(id="j1", project_id="stylesync", status="running")
    assert svc.project_footprint("stylesync")["running_jobs"] == ["j1"]
    with pytest.raises(Conflict, match="still running"):
        svc.delete_project("stylesync", "stylesync")
    svc._jobs["j1"].status = "succeeded"
    svc.delete_project("stylesync", "stylesync")
    assert "j1" not in svc._jobs
