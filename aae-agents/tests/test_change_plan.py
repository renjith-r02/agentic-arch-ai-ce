import pytest
from test_agent import FakeLLM
from test_impact import FakeGraph, repo, units

from requirements_analysis.agent.models import BusinessRequirement
from requirements_analysis.agent.result_store import ResultStore
from requirements_analysis.change_plan import ChangeAnalyzer, to_markdown
from requirements_analysis.impact import ImpactAnalyzer
from requirements_analysis.knowledge_store import make_client
from requirements_analysis.projects import ProjectStore
from requirements_analysis.repos.code_index import CodeIndex
from requirements_analysis.repos.store import RepositoryStore
from requirements_analysis.service import AnalysisService, ServiceError, Unavailable
from requirements_analysis.standards import StandardsStore
from requirements_analysis.agent.analyzer import RequirementsAnalysisAgent


@pytest.fixture
def world(embedder, tmp_path):
    client = make_client(":memory:")
    results, index, standards, repos = ResultStore(client, embedder), CodeIndex(client, embedder), StandardsStore(":memory:"), RepositoryStore(":memory:")
    r = repo(tmp_path)
    r.stacks = ["python"]
    repos.add(r)
    index.index_repository(r, units(str(tmp_path)))
    # a backlog with indexed requirements (Qdrant)
    from requirements_analysis.knowledge_store import KnowledgeStore
    from requirements_analysis.agent.llm import StructuredLLM  # noqa: F401

    kb = KnowledgeStore(client, embedder)
    kb.ensure_collection()
    counter = __import__("itertools").count(1)
    agent = RequirementsAnalysisAgent(FakeLLM(), kb, new_id=lambda k: f"{k}-{next(counter):04d}")
    run = agent.run([BusinessRequirement(id="M1", title="Pay for orders", description="d")], project_id="aae")
    results.save_run(run)
    impact = ImpactAnalyzer(index, lambda: FakeGraph(), repos)
    return ChangeAnalyzer(impact, results, standards, repos), run


def test_plan_uses_requirements_code_graph_and_standards(world):
    analyzer, run = world
    llm, logs = FakeLLM(), []
    plan = analyzer.analyze("aae", "Pay orders with gift cards", "pay an order by card or gift card", external_id="JIRA-42", llm=llm, log=logs.append)
    assert plan.source == "llm" and plan.risk == "Medium" and plan.estimated_effort_tokens == 24000 and plan.external_id == "JIRA-42"
    assert plan.similar_requirements and plan.context["qdrant_hits"] > 0 and plan.context["graph_expansions"] > 0
    # relations are limited to ids that really came from the requirements index; hallucinated ids are dropped
    assert len(plan.relations) == 1 and plan.relations[0].relation == "overlaps" and plan.relations[0].requirement_id.startswith(("REQ-", "BR-"))
    assert plan.relations[0].title and plan.relations[0].score > 0 and plan.relations[0].requirement_id in {r["id"] for r in plan.similar_requirements}
    modify = next(c for c in plan.changes if c.kind == "modify")
    assert modify.component == "app/orders.py:create_order" and any("Called by checkout_view" in e for e in modify.evidence) and any("POST /orders" in e for e in modify.evidence)
    assert any(c.kind == "create" for c in plan.changes) and plan.steps and plan.api_changes and plan.open_questions
    # everything reached the prompt: backlog requirements, code with graph relations, standards
    for needle in ("Similar", "similarity", "create_order", "relations:", "Python Coding Standards", "Security Standards", "JIRA-42"):
        assert needle.lower() in llm.plan_user.lower(), needle
    assert "coding-python v1.0" in plan.standards_used and "security v1.0" in plan.standards_used
    assert any("requirements index" in l for l in logs) and any("code index" in l for l in logs) and any("LLM" in l for l in logs)


def test_markdown_rendering(world):
    analyzer, _ = world
    md = to_markdown(analyzer.analyze("aae", "Pay orders with gift cards", "desc", external_id="JIRA-42", llm=FakeLLM()))
    for needle in ("# Change plan: Pay orders with gift cards (JIRA-42)", "## Overview", "## Required changes", "### 1. MODIFY `app/orders.py:create_order`",
                   "## API changes", "## Implementation steps", "1. **Create the model**", "## Risks", "Evidence:"):
        assert needle in md, needle


def test_fallbacks_without_llm_or_code(world, embedder):
    analyzer, _ = world
    plan = analyzer.analyze("aae", "Pay orders with gift cards", "pay by card", llm=None)
    assert plan.source == "heuristic" and plan.changes and plan.overview and plan.relations and any(c.kind == "verify" or c.kind == "modify" for c in plan.changes)

    class Boom(FakeLLM):
        def generate(self, *a, **k):
            raise RuntimeError("llm down")

    failed = analyzer.analyze("aae", "Pay orders", "x", llm=Boom())
    assert failed.source == "heuristic" and any("LLM planning failed" in w for w in failed.warnings)

    empty = ChangeAnalyzer(ImpactAnalyzer(None, lambda: FakeGraph(), RepositoryStore(":memory:")), ResultStore(make_client(":memory:"), embedder), StandardsStore(":memory:"), RepositoryStore(":memory:"))
    none = empty.analyze("aae", "Anything", "x", llm=FakeLLM())
    assert any("No scanned repository" in w for w in none.warnings) and any("No other requirements" in w for w in none.warnings) and none.source == "llm"


def test_service_analyze_only_does_not_touch_the_backlog(embedder, tmp_path):
    client = make_client(":memory:")
    projects = ProjectStore(":memory:")
    from requirements_analysis.knowledge_store import KnowledgeStore
    from requirements_analysis.repos.service import RepositoryService

    svc = AnalysisService(knowledge=KnowledgeStore(client, embedder), results=ResultStore(client, embedder), projects=projects, standards=StandardsStore(":memory:"), briefs=__import__("requirements_analysis.briefs", fromlist=["BriefStore"]).BriefStore(":memory:"), views=__import__("requirements_analysis.architecture", fromlist=["ViewStore"]).ViewStore(":memory:"), tickets=__import__("requirements_analysis.tickets", fromlist=["TicketStore"]).TicketStore(":memory:"), models=__import__("requirements_analysis.model_settings", fromlist=["ModelSettings"]).ModelSettings(":memory:"), attachments=__import__("requirements_analysis.attachments", fromlist=["AttachmentStore"]).AttachmentStore(":memory:"),
                          repos=RepositoryService(projects, RepositoryStore(":memory:"), graph=object()), llm_factory=lambda p=None, m=None: FakeLLM())
    job = svc.wait(svc.analyze_changes("aae", title="Pay with gift cards", description="pay by card", external_id="G-1").id, 30)
    assert job.status == "succeeded" and job.kind == "change-plan"
    assert job.result["plan"]["title"] == "Pay with gift cards" and job.result["markdown"].startswith("# Change plan:")
    assert svc.results.list_runs("aae") == []  # nothing was added or saved
    with pytest.raises(ServiceError):
        svc.analyze_changes("aae", title="  ")
    svc._llm_factory = lambda p=None, m=None: (_ for _ in ()).throw(RuntimeError("No API key found"))
    with pytest.raises(Unavailable):
        svc.analyze_changes("aae", title="x")


def test_llm_component_names_are_normalised(world):
    from requirements_analysis.change_plan import ChangePlanLLM, PlannedChange

    analyzer, _ = world

    class LineNumberLLM(FakeLLM):
        def generate(self, system, user, schema, *a):
            if schema is ChangePlanLLM:
                return ChangePlanLLM(overview="o", changes=[PlannedChange(kind="modify", component="app/orders.py:10", description="d", evidence=["made up by the model"]),
                                                            PlannedChange(kind="create", component="app/new_module.py", description="n")])
            return super().generate(system, user, schema, *a)

    plan = analyzer.analyze("aae", "Pay orders with gift cards", "pay by card", llm=LineNumberLLM())
    first = plan.changes[0]
    assert first.component == "app/orders.py:create_order" and first.repository == "shop"  # line number replaced by the symbol; repository filled
    assert "made up by the model" not in first.evidence and any("Called by checkout_view" in e for e in first.evidence)
    assert plan.changes[1].evidence == []


def test_existing_requirement_is_not_compared_with_itself_and_its_tasks_are_in_the_prompt(world):
    analyzer, run = world
    own = run.requirements[0]
    llm = FakeLLM()
    plan = analyzer.analyze("aae", "Pay for orders", "d", llm=llm, existing=own, exclude_requirement_ids={own.id})
    assert plan.similar_requirements == [] and any("No other requirements" in w for w in plan.warnings)
    assert "Existing tasks of this requirement" in llm.plan_user and own.tasks[0].title in llm.plan_user
    other = analyzer.analyze("aae", "Pay for orders", "d", llm=FakeLLM())
    assert own.id in {r["id"] for r in other.similar_requirements}  # without the exclusion it is found
