from requirements_analysis.config import local_user
import pytest
from test_agent import FakeLLM

from requirements_analysis.agent.models import BusinessRequirement
from requirements_analysis.agent.result_store import ResultStore
from requirements_analysis.knowledge_store import KnowledgeStore, make_client
from requirements_analysis.projects import ProjectExists, ProjectStore, validate_repository
from requirements_analysis.repos.service import RepositoryService
from requirements_analysis.repos.store import RepositoryStore
from requirements_analysis.service import AnalysisService, Conflict, NotFound, ServiceError, Unavailable


def test_project_store_seed_create_and_filters():
    s = ProjectStore(":memory:")
    assert {p.id for p in s.list()} == {"aae", "stylesync"}
    assert s.list(status="Maintenance") == []
    assert [p.id for p in s.list(search="wardrobe")] == ["stylesync"]
    assert s.list(sort_by="name", direction="asc")[0].name == "Agentic Architecture Evolution"
    p = s.create(name="My New App", tech_stack=["React"], repository_url="https://github.com/a/b")
    assert p.id == "my-new-app" and p.updated_by == local_user()["name"] and p.owner_id == "u-local" and s.get("my-new-app").tech_stack == ["React"]
    with pytest.raises(ProjectExists):
        s.create(name="my new app")
    assert s.delete("my-new-app") and not s.delete("my-new-app") and s.get("my-new-app") is None
    assert validate_repository("https://github.com/org/repo.git")["ok"]
    assert not validate_repository("nope")["ok"]


def test_async_analysis_scoped_to_project_and_adjustable(svc):
    job = svc.start_analysis("stylesync", text="M1 Sign in\nM2 Pay", mode="document")
    assert svc.get_job(job.id).project_id == "stylesync"
    done = svc.wait(job.id, 30)
    assert done.status == "succeeded" and done.run_id and any("found" in l for l in done.progress)
    run, ranked = svc.ranked("stylesync")
    assert run.project_id == "stylesync" and len(ranked) == 2
    assert svc.list_runs("stylesync")[0]["run_id"] == done.run_id and svc.list_runs("aae") == []
    with pytest.raises(NotFound):
        svc.get_run("aae", done.run_id)  # other project's run is invisible
    last = ranked[-1]
    s = svc.adjust("stylesync", last.id, priority="High", rank=1, note="n", by="bob")
    assert s.human_priority == "High" and svc.ranked("stylesync")[1][0].id == last.id
    assert svc.export("stylesync", fmt="csv")[1] == "text/csv"
    with pytest.raises(ServiceError):
        svc.export("stylesync", fmt="xml")


def test_list_mode_and_validation(svc):
    reqs = [BusinessRequirement(id="A", title="t", description="d")]
    assert svc.wait(svc.start_analysis("stylesync", requirements=reqs, mode="list").id, 30).status == "succeeded"
    with pytest.raises(NotFound):
        svc.start_analysis("ghost", text="x")
    with pytest.raises(ServiceError):
        svc.start_analysis("stylesync", text="  ")
    with pytest.raises(ServiceError):
        svc.start_analysis("stylesync", mode="list", requirements=[])
    with pytest.raises(ServiceError):
        svc.start_analysis("stylesync", text="x", mode="bogus")


def test_failure_is_reported_on_job_and_unready_kb(svc, embedder):
    class Boom(FakeLLM):
        def generate(self, *a, **k):
            raise RuntimeError("llm down")

    svc._llm_factory = lambda p=None, m=None: Boom()
    job = svc.wait(svc.start_analysis("stylesync", text="x").id, 30)
    assert job.status == "failed" and "llm down" in job.error

    def no_key(p=None, m=None):
        raise RuntimeError("No API key found")

    svc._llm_factory = no_key
    with pytest.raises(Unavailable):
        svc.start_analysis("stylesync", text="x")
    empty = AnalysisService(knowledge=KnowledgeStore(make_client(":memory:"), embedder), results=svc.results, briefs=svc.briefs,
                            projects=svc.projects, repos=svc.repos, standards=svc.standards, tickets=svc.tickets, models=svc.models,
                            attachments=svc.attachments, views=svc.views)  # only the knowledge base differs: nothing real is opened
    with pytest.raises(Unavailable):
        empty.start_analysis("stylesync", text="x")


def test_internal_ids_and_external_ids(svc):
    job = svc.wait(svc.start_analysis("stylesync", text="M1 a\nM2 b", mode="document").id, 30)
    run = svc.get_run("stylesync", job.run_id)
    assert [r.id for r in run.requirements] == ["REQ-SW-01", "REQ-SW-02"]  # StyleSync Wardrobe -> SW
    assert [r.external_id for r in run.requirements] == ["M1", "M1-2"]  # ids from the input document
    assert svc.resolve_requirement_id("stylesync", "m1") == "REQ-SW-01" and svc.resolve_requirement_id("stylesync", "REQ-SW-02") == "REQ-SW-02"
    with pytest.raises(NotFound):
        svc.resolve_requirement_id("stylesync", "ghost")
    with pytest.raises(NotFound):
        svc.resolve_requirement_id("stylesync", "REQ-SW-SUB-01")  # sub-requirements no longer exist
    # tasks and test cases follow the same convention (TSK-<acronym>-01, TC-<acronym>-01); each project counts on its own
    reqs = run.requirements
    task_ids = [t.id for s in reqs for t in s.tasks]
    assert task_ids == [f"TSK-SW-{n:02d}" for n in range(1, len(task_ids) + 1)] and task_ids and all(len(r.tasks) >= 1 for r in reqs)
    case_ids = [c.id for s in reqs for c in s.test_cases]
    assert case_ids == [f"TC-SW-{n:02d}" for n in range(1, len(case_ids) + 1)]
    assert all(c.criterion in s.acceptance_criteria and c.expected_results for s in reqs for c in s.test_cases)  # designed by the test analysis agent
    assert len(case_ids) == 2 * sum(len(s.acceptance_criteria) for s in reqs) and set(run.test_analyses) == {s.id for s in reqs}
    # counters are per project and never reused
    other = svc.wait(svc.start_analysis("aae", text="x").id, 30)
    assert min(s.id for s in svc.get_run("aae", other.run_id).requirements) == "REQ-AAE-01"
    again = svc.wait(svc.start_analysis("stylesync", text="x").id, 30)
    assert min(s.id for s in svc.get_run("stylesync", again.run_id).requirements) == "REQ-SW-03"


def test_add_single_requirement_merges_into_backlog(svc):
    one = [BusinessRequirement(id="M1", title="a", description="a")]
    run = svc.get_run("stylesync", svc.wait(svc.start_analysis("stylesync", requirements=one, mode="list").id, 30).run_id)
    assert len(run.requirements) == 1
    first = run.ranked()[-1].id
    svc.adjust("stylesync", first, priority="Low", rank=1, note="keep", by="ann")

    job = svc.wait(svc.add_requirement("stylesync", title="Gift cards", description="Buy gift cards", external_id="JIRA-42").id, 30)
    assert job.status == "succeeded" and job.run_id == run.run_id  # same backlog, not a new run
    merged = svc.get_run("stylesync")
    assert len(merged.requirements) == 2
    new = next(r for r in merged.requirements if r.external_id == "JIRA-42")
    assert new.id == "REQ-SW-02" and new.run_id == run.run_id and new.tasks and new.status == "In Review"
    kept = next(s for s in merged.requirements if s.id == first)
    assert kept.human_priority == "Low" and kept.human_rank == 1 and len(kept.history) == 1  # overrides survive
    assert sorted(s.llm_rank for s in merged.requirements) == [1, 2]
    assert svc.list_runs("stylesync")[0]["requirements"] == 2 and len(svc.list_runs("stylesync")) == 1


def test_add_requirement_without_external_id_validation_and_first_backlog(svc):
    job = svc.wait(svc.add_requirement("aae", title="First ever").id, 30)  # no backlog yet -> creates one
    run = svc.get_run("aae", job.run_id)
    assert run.name == "Backlog" and run.requirements[0].external_id is None
    assert all(s.tasks for s in run.requirements)
    svc.wait(svc.add_requirement("aae", title="Two", external_id="X-1").id, 30)
    with pytest.raises(Conflict):
        svc.add_requirement("aae", title="Dup", external_id="x-1")
    with pytest.raises(ServiceError):
        svc.add_requirement("aae", title="   ")
    with pytest.raises(NotFound):
        svc.add_requirement("ghost", title="t")


def test_auto_sync_rescans_only_changed_auto_sync_repositories(svc, tmp_path, monkeypatch):
    import subprocess

    from requirements_analysis.repos import service as mod
    from requirements_analysis.repos.service import RepositoryService
    from requirements_analysis.repos.store import RepositoryStore

    class G:
        def ping(self):
            return True

        def write_facts(self, *a):
            return {}

        def summary(self, *a):
            return {"nodes": {}, "relationships": {}, "totalNodes": 0, "totalRelationships": 0}

    monkeypatch.setattr(mod, "index_repository", lambda pid, path, on_line, force: {"seconds": 0.1, "table": {}})
    svc.repos = RepositoryService(svc.projects, RepositoryStore(":memory:"), graph=G())
    svc.repos._graph = G()
    svc.repos.check_ready = lambda: None

    def mk(name, auto):
        d = tmp_path / name
        d.mkdir()
        (d / "a.py").write_text("x=1\n")
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        repo, job = svc.add_repository("aae", str(d), scan=True, auto_sync=auto)
        svc.wait(job.id, 30)
        return d, repo

    watched, wrepo = mk("watched", True)
    plain, prepo = mk("plain", False)
    assert svc.sync_once() == []  # nothing changed since the scans
    (watched / "a.py").write_text("x=2\n")
    (plain / "a.py").write_text("x=2\n")
    jobs = svc.sync_once()
    assert [j.repository_id for j in jobs] == [wrepo.id]  # only the auto-sync repository
    svc.wait(jobs[0].id, 30)
    assert svc.sync_once() == []  # fingerprint refreshed by the rescan
    assert svc.repos.store.get(wrepo.id).last_scan_fingerprint and svc.repos.store.get(prepo.id).last_scan_fingerprint


def test_add_requirement_runs_impact_analysis_and_it_can_be_rerun(svc, embedder, tmp_path):
    from test_impact import FakeGraph, repo, units

    from requirements_analysis.impact import ImpactAnalyzer
    from requirements_analysis.repos.code_index import CodeIndex

    index = CodeIndex(make_client(":memory:"), embedder)
    r = repo(tmp_path)
    svc.repos.store.add(r)
    index.index_repository(r, units(str(tmp_path)))
    svc.code_index = index
    svc.impact = ImpactAnalyzer(index, lambda: FakeGraph(), svc.repos.store)

    job = svc.wait(svc.add_requirement("aae", title="Pay orders with gift cards", description="pay an order by card", external_id="JIRA-42").id, 30)
    assert job.status == "succeeded" and any("code index" in l for l in job.progress)
    run = svc.get_run("aae")
    br = run.requirements[0]
    imp = run.impacts[br.id]
    assert imp.risk == "High" and imp.source == "llm" and imp.requirement_external_id == "JIRA-42" and imp.components
    assert svc.get_impact("aae", "JIRA-42").summary == imp.summary
    assert svc.get_impact("aae", br.id).summary == imp.summary  # the internal id works as well

    # opting out leaves no impact; on-demand run fills it in later
    job2 = svc.wait(svc.add_requirement("aae", title="No impact please", external_id="X-1", analyze_impact=False).id, 30)
    assert job2.status == "succeeded" and svc.get_impact("aae", "X-1") is None
    rerun = svc.wait(svc.start_impact("aae", "X-1").id, 30)
    assert rerun.status == "succeeded" and rerun.kind == "impact" and svc.get_impact("aae", "X-1").components
    with pytest.raises(NotFound):
        svc.get_impact("aae", "ghost")
    assert svc.search_code("aae", "card payment", 3, ["function"])[0]["kind"] == "function"


def test_impact_failure_never_fails_the_requirement(svc, monkeypatch):
    monkeypatch.setattr(svc.impact, "analyze", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("qdrant exploded")))
    job = svc.wait(svc.add_requirement("aae", title="Resilient", external_id="R-1").id, 30)
    assert job.status == "succeeded" and any("impact analysis failed" in l for l in job.progress)
    assert "qdrant exploded" in svc.get_impact("aae", "R-1").warnings[0]


def test_requirement_change_plan_is_saved_against_the_project(svc):
    job = svc.wait(svc.add_requirement("aae", title="Pay for orders", external_id="M1", analyze_impact=False).id, 30)
    assert job.status == "succeeded" and svc.get_plan("aae", "M1") is None
    plan_job = svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert plan_job.status == "succeeded" and plan_job.kind == "change-plan" and plan_job.requirement_ref.startswith("REQ-") and "saved against the project" in plan_job.progress
    saved = svc.get_plan("aae", "M1")
    assert saved["plan"]["title"] == "Pay for orders" and saved["plan"]["external_id"] == "M1" and saved["markdown"].startswith("# Change plan: Pay for orders (M1)")
    assert svc.get_plan("aae", svc.get_run("aae").requirements[0].id)["plan"]["title"] == "Pay for orders"  # resolves from the internal id too
    # persisted with the run, and it did not disturb the backlog
    assert svc.results.load_run("latest", "aae").plans[plan_job.requirement_ref]["title"] == "Pay for orders"
    assert len(svc.get_run("aae").requirements) == 1 and plan_job.result["plan"]["title"] == "Pay for orders"
    # re-running overwrites; deleting removes
    again = svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert again.status == "succeeded" and len(svc.get_run("aae").plans) == 1
    assert svc.delete_plan("aae", "M1") is True and svc.get_plan("aae", "M1") is None and svc.delete_plan("aae", "M1") is False
    with pytest.raises(NotFound):
        svc.start_requirement_plan("aae", "ghost")
