import json

import pytest

from requirements_analysis.agent.analyzer import RequirementsAnalysisAgent
from requirements_analysis.agent.io import load_requirements, to_csv, to_json, to_markdown
from requirements_analysis.diagrams import DiagramLLM, DiagramSetLLM
from requirements_analysis.change_plan import ChangePlanLLM, PlanStep, PlannedChange, RequirementRelation
from requirements_analysis.impact import ComponentNote, ImpactLLM
from requirements_analysis.agent.models import (BusinessRequirement, ExtractedRequirements, GeneratedTasks, PriorityItem,
                                                PrioritizationResult, RequirementAnalysis, SubTask, effort_bucket,
                                                quadrant)
from requirements_analysis.agent.result_store import ResultStore
from requirements_analysis.knowledge_store import KnowledgeStore, make_client
from requirements_analysis.test_analysis.models import MAX_CASES, DesignedCase, TestAnalysisLLM


PROFILES = [("High", (4000, 3000), "Must"), ("Medium", (30000,), "Should"), ("Low", (90000,), "Could")]  # successive requirements get different scores


def analysis(n=0, title="the requirement"):
    impact, tokens, moscow = PROFILES[n % 3]
    return RequirementAnalysis(
        statement=f"The system shall {title.lower()}.", module="Orders", sub_module="API",
        tasks=[SubTask(title=f"t{i}", description="d", est_coding_tokens=t) for i, t in enumerate(tokens)],
        impact=impact, impact_rationale="because", benefit=7, penalty=5, cost=3, risk=2, moscow=moscow,
        acceptance_criteria=[f"{title} works as specified"], assumptions=["a1"], source_quality_issues=["vague"])


class FakeLLM:
    model = "fake"

    def __init__(self, fail_prioritize=False, order=None):
        self.fail_prioritize, self.order, self.calls = fail_prioritize, order, []

    def generate(self, system, user, schema, tool_name, desc):
        self.calls.append((tool_name, user))
        if schema is DiagramSetLLM:
            self.diagram_user = user
            return DiagramSetLLM(diagrams=[
                DiagramLLM(title="Component view", kind="component", description="Where gift cards fit", mermaid='```mermaid\nflowchart LR\n  orders1["create_order"] --> gc1["GiftCardService"]\n```'),
                DiagramLLM(title="Payment flow", kind="sequence", description="Runtime flow", mermaid="sequenceDiagram\n  participant UI\n  participant API\n  UI->>API: pay with gift card"),
                DiagramLLM(title="Broken", kind="flow", description="not mermaid", mermaid="this is not a diagram")])
        if schema is ChangePlanLLM:
            self.plan_user = user
            real = (__import__("re").search(r"^- ((?:REQ|BR)-[A-Z0-9-]+)", user, __import__("re").M) or [None, "REQ-0001"])[1]
            return ChangePlanLLM(
                overview="Gift cards are a new payment method handled by create_order.", already_covered="Card payments already exist.", risk="Medium", estimated_effort_tokens=24000,
                relations=[RequirementRelation(requirement_id=real, relation="overlaps", note="Also changes payment"), RequirementRelation(requirement_id="REQ-9999", relation="duplicate", note="hallucinated")],
                changes=[PlannedChange(kind="modify", layer="service", repository="shop", component="app/orders.py:create_order", description="Accept a gift card payment method", details=["Add gift_card_code param"], effort_tokens=6000),
                         PlannedChange(kind="create", layer="service", component="app/gift_cards.py", description="Redeem and validate gift cards")],
                data_model_changes=["Add gift_cards table"], api_changes=["POST /orders accepts giftCardCode"], config_changes=[], test_changes=["tests/test_orders.py: gift card cases"],
                steps=[PlanStep(title="Create the model", description="gift_cards table"), PlanStep(title="Wire create_order")], risks=["Fraud"], assumptions=["Single currency"], open_questions=["Partial redemption?"])
        if schema is ImpactLLM:
            self.impact_user = user
            return ImpactLLM(risk="High", summary="Touches the order service.", new_components=["GiftCardService"], tests_to_update=["tests/test_orders.py"],
                             risks=["Backward compatibility of /orders"],
                             component_notes=[ComponentNote(path="app/orders.py", symbol="create_order", change_needed="Accept a gift card payment method")])
        if schema is TestAnalysisLLM:  # two cases per acceptance criterion: the good path and a refused one
            self.design_system, self.design_user = system, user
            block = user.split("# Acceptance criteria\n")[1].split("\n\n# Tasks")[0]
            numbered = __import__("re").findall(r"^(\d+)\. (.*)$", block, __import__("re").M)
            return getattr(self, "designed", None) or TestAnalysisLLM(summary="Covers every criterion.", cases=[
                DesignedCase(title=f"{word} {text}", criterion_number=int(n), path=path, techniques=["Equivalence Partitioning"], expected_results=[outcome],
                             test_data=[{"valid_invalid": valid, "inputs": [{"name": "code", "value": value}], "expected_outcome": outcome, "technique": "EP"}])
                for n, text in numbered
                for word, path, valid, value, outcome in (("Accepts:", "positive", "valid", "GC-1", "accepted"), ("Refuses:", "negative", "invalid", "", "rejected with 400"))])
        if schema is GeneratedTasks:
            self.tasks_user = user  # implementation tasks written from the architecture
            return GeneratedTasks(tasks=self.generated_tasks if getattr(self, "generated_tasks", None) else [
                SubTask(title="Add gift card model", description="gift_cards table", est_coding_tokens=3000, layers=["service"]),
                SubTask(title="Gift card checkout screen", description="the screen", est_coding_tokens=4000, layers=["ui"])])
        if schema is ExtractedRequirements:
            self.extract_user = user
            return ExtractedRequirements(product_summary="s", requirements=[
                BusinessRequirement(id="M1", title="Sign in", description="d"),
                BusinessRequirement(id="M1", title="Dup id", description="d")])
        if schema is RequirementAnalysis:
            self.systems = getattr(self, "systems", []) + [system]
            self.analyses = getattr(self, "analyses", 0) + 1
            title = (__import__("re").match(r"# Requirement [^:]*: (.*)", user) or [None, "the requirement"])[1]
            return analysis(self.analyses - 1, title)
        if self.fail_prioritize:
            raise RuntimeError("boom")
        ids = [l.split(" | ")[0][2:] for l in user.splitlines() if l.startswith("- ")]
        ids = self.order or ids
        return PrioritizationResult(items=[PriorityItem(id=i, priority=["High", "Medium", "Low"][min(n, 2)],
                                                        rank=n + 1, moscow="Must", rationale="r")
                                           for n, i in enumerate(ids)], summary="sum")


@pytest.fixture
def kb(chunks, embedder):
    kb = KnowledgeStore(make_client(":memory:"), embedder)
    kb.ensure_collection(recreate=True)
    kb.upsert(chunks)
    return kb


@pytest.fixture
def store(embedder):
    return ResultStore(make_client(":memory:"), embedder)


REQS = [BusinessRequirement(id="BR-001", title="Online ordering", description="Customers can order and pay online."),
        BusinessRequirement(id="BR-002", title="Reporting", description="Managers see sales reports.")]


def test_effort_buckets_and_quadrants():
    assert [effort_bucket(t) for t in (100, 15_000, 15_001, 60_000, 60_001)] == ["Low", "Low", "Medium", "Medium", "High"]
    assert quadrant("High", "Low") == "quick_win" and quadrant("High", "High") == "major_project"
    assert quadrant("Low", "Low") == "fill_in" and quadrant("Low", "High") == "hard_slog"


def test_knowledge_search_filters(kb):
    hits = kb.search("decompose requirement into modules", operations=["functional_decomposition"], limit=5)
    assert hits and all("functional_decomposition" in h["operation"] for h in hits)
    assert all(not h["is_parent"] for h in hits)
    only = kb.search("priority", sources=["moscow"], limit=3)
    assert {h["source"] for h in only} == {"moscow"}


def test_full_run_and_persistence(kb, store):
    agent = RequirementsAnalysisAgent(FakeLLM(), kb)
    run = agent.run(REQS, name="demo")
    assert [r.id for r in run.requirements] == ["BR-001", "BR-002"] and all(r.run_id == run.run_id for r in run.requirements)
    first, second = run.requirements
    assert len(first.tasks) == 2 and first.effort_tokens == 7000 and first.effort == "Low" and first.statement.startswith("The system shall online ordering")
    assert second.effort_tokens == 30000 and second.effort == "Medium" and second.impact == "Medium"
    assert first.knowledge_refs  # retrieved guidance recorded
    assert sorted(s.llm_rank for s in run.requirements) == [1, 2]
    assert run.assumptions["BR-001"] == ["a1"] and run.source_issues["BR-002"] == ["vague"]
    assert all(s.wiegers_score > 0 and s.status == "In Review" for s in run.requirements)
    store.save_run(run)
    loaded = store.load_run(run.run_id)
    assert [s.id for s in loaded.ranked()] == [s.id for s in run.ranked()] and loaded.requirements[0].tasks[0].title == "t0"
    assert store.load_run("latest").run_id == run.run_id
    assert store.list_runs()[0]["name"] == "demo"


def test_human_adjustment_overrides_and_is_audited(kb, store):
    run = RequirementsAnalysisAgent(FakeLLM(), kb).run(REQS)
    store.save_run(run)
    first = run.ranked()[0]
    last = run.ranked()[-1]
    assert last.effective_priority == "Medium"
    s = store.adjust(run.run_id, last.id, priority="High", rank=1, note="exec asked", by="alice")
    assert s.overridden and s.history[-1].by == "alice"
    reloaded = store.load_run(run.run_id)
    assert reloaded.ranked()[0].id == last.id  # human rank 1 wins the tie with the agent's rank 1
    changed = next(x for x in reloaded.requirements if x.id == last.id)
    assert changed.llm_priority == "Medium" and changed.human_priority == "High"  # agent judgement preserved
    store.adjust(run.run_id, last.id, clear=True, by="alice")
    back = store.load_run(run.run_id)
    assert back.ranked()[0].id == first.id and len(next(x for x in back.requirements if x.id == last.id).history) == 2
    with pytest.raises(ValueError):
        store.adjust(run.run_id, last.id)
    with pytest.raises(ValueError):
        store.adjust(run.run_id, last.id, priority="Urgent")
    with pytest.raises(KeyError):
        store.adjust(run.run_id, "nope", priority="Low")


def test_llm_prioritisation_failure_falls_back_to_rules(kb):
    logs = []
    run = RequirementsAnalysisAgent(FakeLLM(fail_prioritize=True), kb, progress=logs.append).run(REQS)
    assert any("fallback" in l for l in logs) and "fallback" in run.summary.lower()
    assert sorted(s.llm_rank for s in run.requirements) == [1, 2]
    top = sorted(run.requirements, key=lambda s: s.llm_rank)[0]
    assert top.moscow == "Must" and top.llm_priority == "High"


def test_find_similar(kb, store):
    run = RequirementsAnalysisAgent(FakeLLM(), kb).run(REQS[:1])
    store.save_run(run)
    assert store.find_similar("online ordering", 2)[0]["title"] == "Online ordering"


def test_inputs_and_exports(tmp_path, kb):
    (tmp_path / "r.json").write_text(json.dumps([{"id": "X1", "title": "T", "description": "D"}, "plain text req"]))
    (tmp_path / "r.csv").write_text("id,title,description\nA,Title A,Desc A\n")
    (tmp_path / "r.txt").write_text("- first\n2. second\n\n")
    assert [r.id for r in load_requirements(tmp_path / "r.json")] == ["X1", "BR-002"]
    assert load_requirements(tmp_path / "r.csv")[0].description == "Desc A"
    assert [r.title for r in load_requirements(tmp_path / "r.txt")] == ["first", "second"]
    run = RequirementsAnalysisAgent(FakeLLM(), kb).run(REQS[:1])
    assert json.loads(to_json(run))["requirements"][0]["effective_priority"]
    assert "Online ordering" in to_markdown(run) and to_csv(run).count("\n") == 2


def test_make_llm_provider_selection(monkeypatch):
    from requirements_analysis.agent.llm import GeminiLLM, make_llm
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(RuntimeError):
        make_llm("auto")
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    assert isinstance(make_llm("auto"), GeminiLLM)
    with pytest.raises(RuntimeError):
        make_llm("anthropic")
    with pytest.raises(ValueError):
        make_llm("foo")


def test_gemini_llm_validates_and_retries():
    from types import SimpleNamespace as NS
    from requirements_analysis.agent.llm import GeminiLLM
    good = PrioritizationResult(items=[], summary="ok").model_dump_json()
    replies = iter(["not json", good])

    class C:
        class models:
            @staticmethod
            def generate_content(model, contents, config):
                return NS(text=next(replies), usage_metadata=NS(prompt_token_count=5, candidates_token_count=2))

    llm = GeminiLLM(model="g", client=C())
    assert llm.generate("s", "u", PrioritizationResult, "t", "d").summary == "ok"
    assert llm.usage["input"] == 10


def test_gemini_gets_no_array_length_limits_but_they_are_still_enforced():
    """Gemini refuses the test-case schema with `maxItems` ("too many states for serving")."""
    from types import SimpleNamespace as NS
    from requirements_analysis.agent.llm import GeminiLLM
    sent = []
    too_many = json.dumps({"tasks": [{"title": f"t{i}", "description": "d", "est_coding_tokens": 500} for i in range(16)]})

    class C:
        class models:
            @staticmethod
            def generate_content(model, contents, config):
                sent.append(config.response_json_schema)
                return NS(text=too_many, usage_metadata=None)

    for schema in (TestAnalysisLLM, GeneratedTasks):
        with pytest.raises(RuntimeError, match="did not return a valid"):
            GeminiLLM(model="g", client=C()).generate("s", "u", schema, "t", "d")
    assert all("maxItems" not in json.dumps(s) for s in sent)
    assert f"at most {MAX_CASES} items" in sent[0]["properties"]["cases"]["description"] and sent[0]["properties"]["cases"]["minItems"] == 1


def test_document_mode_extracts_then_analyses_with_document_context(kb):
    llm = FakeLLM()
    doc = "StyleSync PRD\nM1 Sign in ... UNIQUE-MARKER"
    run = RequirementsAnalysisAgent(llm, kb).run_document(doc, name="doc")
    assert "UNIQUE-MARKER" in llm.extract_user
    assert [r.id for r in run.requirements] == ["M1", "M1-2"]  # duplicate id repaired
    assert len(run.requirements) == 2 and all(r.tasks for r in run.requirements) and run.document_summary == "s"
    assert all("UNIQUE-MARKER" in s for s in llm.systems)
    agent = RequirementsAnalysisAgent(llm, kb)
    agent.run_document(doc)
    assert agent.document is None  # not leaked into later runs
