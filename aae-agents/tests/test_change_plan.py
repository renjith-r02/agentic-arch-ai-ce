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
from requirements_analysis.repos.store import Repository, RepositoryStore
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


class GraphWithClasses:
    """The code graph of a repository where MfaService and RiskService already exist."""

    def __init__(self, root: str, fail: bool = False) -> None:
        self.root, self.fail, self.asked = root, fail, []

    def impact_neighbors(self, pid, path, name, limit=12):
        return {"callers": [], "callees": [], "endpoints": [], "subclasses": []}

    def query(self, pid, cypher, params=None, limit=200):
        if self.fail:
            raise RuntimeError("falkordb down")
        self.asked.append(sorted(params["names"]))
        known = {"MfaService": f"{self.root}/src/auth/service/MfaService.java", "RiskService": f"{self.root}/src/auth/service/RiskService.java"}
        return [[n, known[n]] for n in params["names"] if n in known]


def _plan_creating(*components: str):
    from requirements_analysis.change_plan import ChangePlanLLM, PlannedChange

    class Planner(FakeLLM):
        def generate(self, system, user, schema, tool_name, desc):
            if schema is ChangePlanLLM:
                self.plan_system, self.plan_user = system, user
                return ChangePlanLLM(overview="o", changes=[PlannedChange(kind="create", component=c, description="Build it") for c in components])
            return super().generate(system, user, schema, tool_name, desc)

    return Planner()


def test_bug_aae_04_a_planned_class_that_already_exists_is_verified_not_created_again(world, tmp_path):
    analyzer, _ = world
    analyzer.impact._graph = lambda: GraphWithClasses(str(tmp_path))
    llm = _plan_creating("src/example/MfaService.java", "src/example/OtpSender.java", "src/example/Risk.java:RiskService")
    plan = analyzer.analyze("aae", "MFA", "Ask for a second factor", llm=llm)
    mfa, otp, risk = plan.changes
    assert (mfa.kind, mfa.component, mfa.repository) == ("verify", "src/auth/service/MfaService.java:MfaService", "shop") and mfa.description.startswith("Already exists")
    assert (otp.kind, otp.component) == ("create", "src/example/OtpSender.java")  # really new
    assert (risk.kind, risk.component) == ("verify", "src/auth/service/RiskService.java:RiskService")
    assert any("2 component(s) the plan wanted to create already exist" in w for w in plan.warnings)
    assert "never kind=create" in llm.plan_system  # the model is told the code is the current state


def test_bug_aae_04_without_the_graph_the_plan_is_kept_with_a_warning(world, tmp_path):
    analyzer, _ = world
    analyzer.impact._graph = lambda: GraphWithClasses(str(tmp_path), fail=True)
    plan = analyzer.analyze("aae", "MFA", "d", llm=_plan_creating("src/MfaService.java"))
    assert plan.changes[0].kind == "create" and any("Could not check the code graph" in w for w in plan.warnings)


def test_bug_aae_04_documents_do_not_crowd_the_code_out_of_the_context(embedder, tmp_path):
    from requirements_analysis.repos.code_index import CodeIndex

    index = CodeIndex(make_client(":memory:"), embedder)
    r = repo(tmp_path)
    store = RepositoryStore(":memory:")
    store.add(r)
    spec = "\n\n".join(f"## Pay orders by card {i}\n\nOrders are paid by card with the payment gateway when created." for i in range(30))
    (tmp_path / "SPEC.md").write_text(spec)
    index.index_repository(r, units(str(tmp_path)))
    ctx = ImpactAnalyzer(index, lambda: FakeGraph(), store).collect("aae", "pay orders by card with the payment gateway", [r])
    kinds = [h["kind"] for h in ctx.hits]
    assert kinds.count("doc") <= 4 and {"create_order", "charge_card"} <= {h["name"] for h in ctx.hits}


def test_bug_aae_04_classes_found_by_purpose_reach_the_prompt(world):
    from requirements_analysis.agent.models import ImpactComponent
    from requirements_analysis.repository_analysis.impact import CodeContext

    analyzer, _ = world
    real = analyzer.impact.collect

    def with_purpose(*args, **kwargs) -> CodeContext:
        ctx = real(*args, **kwargs)
        ctx.components.append(ImpactComponent(repository="shop", path="src/auth/MfaService.java", symbol="MfaService", kind="class", relation="similar",
                                              why="Its purpose matches the requirement (similarity 0.8): Business service 'mfa service'"))
        return ctx

    analyzer.impact.collect = with_purpose
    llm = FakeLLM()
    analyzer.analyze("aae", "MFA", "d", llm=llm)
    assert "src/auth/MfaService.java | symbol `MfaService`" in llm.plan_user and "purpose matches" in llm.plan_user


def test_bug_aae_04_the_planner_sees_the_current_files_in_full_and_says_what_is_implemented(world, tmp_path):
    from requirements_analysis.change_plan import ChangePlanLLM, PlannedChange

    analyzer, _ = world
    (tmp_path / "app").mkdir(exist_ok=True)
    (tmp_path / "app" / "orders.py").write_text("def create_order(cart, payment_method):\n    # gift cards are accepted since the last commit\n" + "    pass\n" * 50)

    class Done(FakeLLM):
        def generate(self, system, user, schema, tool_name, desc):
            if schema is ChangePlanLLM:
                self.plan_user = user
                return ChangePlanLLM(overview="Done already.", implementation="complete",
                                     changes=[PlannedChange(kind="verify", component="app/orders.py:create_order", description="Meets criterion 1")])
            return super().generate(system, user, schema, tool_name, desc)

    llm = Done()
    plan = analyzer.analyze("aae", "Pay orders with gift cards", "pay an order by card or gift card", llm=llm)
    assert "# 4. Current source" in llm.plan_user and "gift cards are accepted since the last commit" in llm.plan_user  # read from disk now, not from the scan
    assert plan.implementation == "complete" and "already implemented in the current code" in to_markdown(plan)


def test_bug_aae_04_only_files_inside_the_repository_are_read(tmp_path):
    from requirements_analysis.repository_analysis.current_source import MAX_FILE_CHARS, current_sources

    root = tmp_path / "repo"
    (root / "src" / "test").mkdir(parents=True)
    (root / "src" / "Main.java").write_text("class Main {}" + "x" * MAX_FILE_CHARS)
    (root / "src" / "test" / "MainTest.java").write_text("class MainTest {}")
    (tmp_path / "secret.txt").write_text("secret")
    (root / "link.txt").symlink_to(tmp_path / "secret.txt")
    r = Repository(id="r", project_id="p", name="shop", path=str(root))
    files = current_sources([("shop", "src/test/MainTest.java"), ("shop", "../secret.txt"), ("shop", "link.txt"), ("shop", "README.md"), ("shop", "gone.py"), ("shop", "src/Main.java")], [r])
    assert [f.path for f in files] == ["src/Main.java", "src/test/MainTest.java"]  # application code first, nothing outside the repository
    assert files[0].truncated and len(files[0].text) == MAX_FILE_CHARS


def test_bug_aae_04_a_class_is_found_before_its_constructor():
    from requirements_analysis.repos.graph import GraphClient

    class Result:
        def __init__(self, rows):
            self.result_set = rows

    class Graph:
        def query(self, cypher, params):
            return Result([["class RiskService { ... }", "java", 19]] if ":Class)" in cypher else [["public RiskService() {}", "java", 25]])

    graph = GraphClient.__new__(GraphClient)
    graph.exists = lambda pid: True
    graph.graph = lambda pid: Graph()
    assert graph.symbol_source("p", "/r/RiskService.java", "RiskService")["source"].startswith("class RiskService")
