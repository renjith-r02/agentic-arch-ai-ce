import pytest

from requirements_analysis.repository_analysis.agent import RepositoryAnalysisAgent
from requirements_analysis.repository_analysis.matching import MatchError
from requirements_analysis.repository_analysis.purpose import (CATEGORIES, ClassPurpose, RefinedPurpose, RefinedPurposes, classify, describe, describe_classes, has_doc, humanize,
                                                               methods_of, refine)
from requirements_analysis.repository_analysis.purpose_index import ClassPurposeIndex
from requirements_analysis.repos.store import Repository
from requirements_analysis.service import NotFound, ServiceError

REPO = Repository(id="shop-app", project_id="stylesync", name="shop", path="/code/shop")


def unit(name, path, source, lang="python", doc="", kind="class", line=1):
    return {"kind": kind, "name": name, "path": f"/code/shop/{path}", "line": line, "end_line": line + 5, "source": source, "lang": lang, "doc": doc}


UNITS = [
    unit("OrderService", "app/services/orders.py", "class OrderService:\n    def create_order(self, cart): ...\n    def cancel_basket(self, id): ...\n    def _audit(self): ...", doc="Creates and cancels customer baskets."),
    unit("PaymentService", "app/services/payments.py", "class PaymentService:\n    def pay_order(self, order, card): ...\n    def pay_by_card(self, card): ...\n    def refund_payment(self, payment): ..."),
    unit("OrderRepository", "app/repositories/orders.py", "class OrderRepository:\n    def find_by_customer(self, c): ...\n    def save(self, o): ..."),
    unit("ReportExporter", "app/reports/export.py", "class ReportExporter:\n    def export_report(self, fmt): ..."),
    unit("TestOrders", "tests/test_orders.py", "class TestOrders:\n    def test_x(self): ..."),
    unit("create_order", "app/orders.py", "def create_order(): ...", kind="function"),  # functions are not classes
]


def test_classes_are_classified_by_purpose():
    cases = [("OrderService", "app/services/orders.py", "", "python", "service"), ("OrderRepository", "app/repositories/orders.py", "", "python", "data-access"),
             ("ProjectStore", "core/projects.py", "", "python", "data-access"), ("TicketIn", "api/schemas.py", "class TicketIn(Camel):\n  a: str", "python", "dto"),
             ("Ticket", "core/tickets.py", "class Ticket(BaseModel):\n  key: str", "python", "model"), ("UserController", "src/UserController.java", "@RestController\npublic class UserController {", "java", "api"),
             ("Order", "src/Order.java", "@Entity\npublic class Order {", "java", "model"), ("AppConfig", "src/AppConfig.java", "@Configuration\nclass AppConfig", "java", "config"),
             ("GraphClient", "repos/graph.py", "", "python", "integration"), ("PaymentError", "app/errors.py", "", "python", "exception"), ("Props", "ui/Page.tsx", "interface Props { a: string }", "typescript", "type"),
             ("TestOrders", "tests/test_orders.py", "", "python", "test"), ("FakeLLM", "app/fake.py", "", "python", "test"), ("DateUtils", "app/dates.py", "", "python", "util"),
             ("Thing", "app/thing.py", "", "python", "other")]
    for name, path, src, lang, expected in cases:
        assert classify(name, path, src, lang) == expected, name
    assert set(c for *_, c in cases) <= set(CATEGORIES)


def test_purpose_description_is_short_readable_and_stable():
    p = describe(UNITS[0], "/code/shop")
    assert p.category == "service" and p.name == "OrderService"
    assert p.text == "Business service 'order service': Creates and cancels customer baskets. Operations: create order, cancel basket, audit. Module: services orders."
    assert p.methods == ["create_order", "cancel_basket", "_audit"] and has_doc(p) and not has_doc(describe(UNITS[1], "/code/shop"))
    assert p.purpose_hash == describe(UNITS[0], "/code/shop").purpose_hash and p.source_hash
    assert humanize("OrderService") == "order service" and humanize("create_order") == "create order" and humanize("HTTPServer") == "http server"
    assert methods_of("class A {\n  public void run(int a) {\n  }\n  private String name() {\n  }\n}", "java") == ["run", "name"]
    assert [p.name for p in describe_classes(UNITS + [UNITS[0]], "/code/shop")] == ["OrderService", "PaymentService", "OrderRepository", "ReportExporter", "TestOrders"]  # functions / duplicates skipped


class CountingEmbedder:
    def __init__(self, inner):
        self.inner, self.dim, self.texts = inner, inner.dim, []

    def embed(self, texts):
        self.texts += list(texts)
        return self.inner.embed(texts)


@pytest.fixture
def index(svc):
    return ClassPurposeIndex(svc.results.client, CountingEmbedder(svc.results.embedder))


def test_scan_embeds_only_new_and_changed_classes(index):
    first = index.index_units(REPO, UNITS)
    assert first["classes"] == 5 and first["embedded"] == 5 and first["unchanged"] == 0 and index.count("stylesync") == 5
    assert index.categories("stylesync") == {"service": 2, "data-access": 1, "other": 1, "test": 1}
    index.embedder.texts.clear()
    same = index.index_units(REPO, UNITS)
    assert same["embedded"] == 0 and same["unchanged"] == 5 and index.embedder.texts == []  # a rescan of unchanged code costs no embedding

    changed = [dict(u) for u in UNITS]
    changed[3] = unit("ReportExporter", "app/reports/export.py", "class ReportExporter:\n    def export_report(self, fmt): ...\n    def schedule_report(self): ...")
    changed[0]["line"] = 40  # moved only: payload updated, not re-embedded
    again = index.index_units(REPO, changed[:4] + changed[5:])  # TestOrders removed
    assert again["embedded"] == 1 and again["removed"] == 1 and again["unchanged"] == 3
    assert [c["line"] for c in index.list_classes("stylesync", q="OrderService")] == [40]
    assert {c["name"] for c in index.list_classes("stylesync")} == {"OrderService", "PaymentService", "OrderRepository", "ReportExporter"}
    assert len(index.embedder.texts) == 1 and "schedule report" in index.embedder.texts[0]

    index.delete_repository("stylesync", REPO.id)
    assert index.count("stylesync") == 0


def test_search_list_and_get(index):
    index.index_units(REPO, UNITS)
    hits = index.search("stylesync", "pay by card, refund a payment", limit=3)
    assert hits[0]["name"] == "PaymentService" and hits[0]["score"] > hits[-1]["score"] and "text" not in hits[0] and hits[0]["path"] == "app/services/payments.py"
    assert [h["name"] for h in index.search("stylesync", "export a report", limit=1)] == ["ReportExporter"]
    assert all(h["category"] == "service" for h in index.search("stylesync", "order", category="service"))
    assert index.search("other-project", "order") == [] and index.list_classes("stylesync", category="data-access")[0]["name"] == "OrderRepository"
    info, vec = index.get("stylesync", "PaymentService", "app/services/payments.py")
    assert info["category"] == "service" and len(vec) == index.embedder.dim and index.get("stylesync", "Nope") is None


def test_llm_refinement_is_explicit_batched_capped_and_kept_across_rescans(index):
    index.index_units(REPO, UNITS)
    calls = []

    class FakeLLM:
        def generate(self, system, user, schema, *a):
            calls.append(user)
            assert "self" not in user and "..." not in user  # only names, locations and operations are sent, never the source code
            return RefinedPurposes(items=[RefinedPurpose(index=i, summary=f"Does thing {i} for customers", category="service") for i in range(20)])

    classes = describe_classes(UNITS, REPO.path)
    out = refine(classes, FakeLLM(), batch=2, limit=3)
    assert len(calls) == 2 and len(out) == 3 and all(p.refined for p in out)  # capped at 3 classes, 2 per call; OrderService has a docstring so is skipped
    assert "OrderService" not in [p.name for p in out]

    stats = index.upsert(REPO, out, replace=False)
    assert stats["embedded"] == 3 and index.count("stylesync") == 5
    kept = {c["name"]: c for c in index.list_classes("stylesync")}
    assert sum(1 for c in kept.values() if c["refined"]) == 3
    refined_name = out[0].name
    summary = kept[refined_name]["summary"]
    index.embedder.texts.clear()
    rescan = index.index_units(REPO, UNITS)  # a rescan keeps the refined description while the source is unchanged
    assert rescan["embedded"] == 0 and index.embedder.texts == []
    assert {c["name"]: c for c in index.list_classes("stylesync")}[refined_name]["summary"] == summary


def _backlog(svc):
    for ext, title in (("M1", "Create order"), ("M2", "Pay order"), ("M3", "Export report")):  # REQ-SW-01..03
        svc.wait(svc.add_requirement("stylesync", title=title, description=title, external_id=ext, analyze_impact=False).id, 30)


def _agent(svc, index):
    svc.purposes = index
    svc.repo_agent = RepositoryAnalysisAgent(svc.repos, svc.results, svc.standards, None, index)
    return svc.repo_agent


def test_requirements_and_classes_match_through_embeddings(svc, index):
    _backlog(svc)
    _agent(svc, index)
    index.index_units(REPO, UNITS)

    by_sub = svc.related_code("stylesync", "REQ-SW-02", limit=3)  # "Pay order": its stored embedding is used, nothing is re-embedded
    assert by_sub["requirement"]["title"] == "Pay order" and by_sub["classes"][0]["name"] == "PaymentService" and by_sub["classes"][0]["category"] == "service"
    assert svc.related_code("stylesync", "m3", limit=1)["classes"][0]["name"] == "ReportExporter"  # external id
    assert svc.related_code("stylesync", "M1", limit=2)["requirement"]["kind"] == "requirement"
    assert all(c["score"] >= 0.2 and c["relevance"] is None for c in svc.related_code("stylesync", "REQ-SW-01", min_score=0.2)["classes"])  # 4 classes: too few for a relevance
    assert "TestOrders" not in [c["name"] for c in svc.related_code("stylesync", "REQ-SW-01", limit=10)["classes"]]
    assert "TestOrders" in [c["name"] for c in svc.related_code("stylesync", "REQ-SW-01", limit=10, include_tests=True)["classes"]]
    assert [c["category"] for c in svc.related_code("stylesync", "REQ-SW-01", category="data-access")["classes"]] == ["data-access"]
    with pytest.raises(NotFound):
        svc.related_code("stylesync", "ghost")

    back = svc.requirements_for_class("stylesync", "ReportExporter")
    assert back["class"]["name"] == "ReportExporter" and back["requirements"][0]["id"] == "REQ-SW-03" and back["requirements"][0]["score"] > 0.3
    assert svc.requirements_for_class("stylesync", "PaymentService", "app/services/payments.py", limit=1)["requirements"][0]["title"] == "Pay order"
    with pytest.raises(NotFound, match="has no stored purpose"):
        svc.requirements_for_class("stylesync", "Missing")

    t = svc.traceability("stylesync", min_score=0.3)
    rows = {r["id"]: r for r in t["requirements"]}
    assert rows["REQ-SW-02"]["classes"][0]["name"] == "PaymentService" and rows["REQ-SW-03"]["covered"] and t["summary"]["requirements"] == 3
    assert t["summary"]["classes"] == 4 and t["summary"]["coverage"] == round(t["summary"]["covered"] / 3, 3) and set(t["summary"]["uncovered"]) <= set(rows)
    strict = svc.traceability("stylesync", min_score=0.99)
    assert strict["summary"]["covered"] == 0 and sorted(strict["summary"]["uncovered"]) == sorted(rows)  # requirements nothing matches are reported as gaps


def test_matching_needs_the_index(svc):
    svc.wait(svc.add_requirement("stylesync", title="Pay", description="pay", external_id="M1", analyze_impact=False).id, 30)
    with pytest.raises(NotFound, match="not configured"):
        svc.related_code("stylesync", "M1")
    assert svc.list_classes("stylesync") == {"classes": [], "categories": {}, "category_labels": CATEGORIES}


def test_impact_analysis_also_finds_classes_by_purpose(svc, index):
    agent = _agent(svc, index)
    index.index_units(REPO, UNITS)
    from requirements_analysis.agent.models import BusinessRequirement

    svc.repos.store.add(REPO.model_copy(update={"last_scan_at": "2026-11-18T00:00:00+00:00", "status": "scanned"}))
    ctx = agent.impact.collect("stylesync", "customers pay by card and ask for a refund of the payment", svc.repos.store.list("stylesync"))
    names = {c.symbol: c for c in ctx.components}
    assert "PaymentService" in names and "Its purpose matches the requirement" in names["PaymentService"].why and ctx.purpose_hits >= 1
    assert "TestOrders" not in names  # tests are not impact
    assert BusinessRequirement  # (kept: the analyzer API itself is covered by test_impact)


def test_refine_job_and_describe_without_rescan(svc, index, monkeypatch):
    agent = _agent(svc, index)
    svc.repos.store.add(REPO.model_copy(update={"last_scan_at": "2026-11-18T00:00:00+00:00", "status": "scanned"}))

    class Graph:
        def code_units(self, project_id, path):
            return UNITS

    svc.repos._graph = Graph()
    stats = svc.describe_repository("stylesync", "shop-app")
    assert stats["classes"] == 5 and index.count("stylesync") == 5 and svc.repos.get("stylesync", "shop-app").summary["classPurposes"]["classes"] == 5

    class FakeLLM:
        def generate(self, system, user, schema, *a):
            return RefinedPurposes(items=[RefinedPurpose(index=i, summary="Takes payments from customers", category="service") for i in range(10)])

    svc._llm_factory = lambda p=None, m=None: FakeLLM()
    job = svc.wait(svc.start_refine_purposes("stylesync", "shop-app", limit=10).id, 30)
    assert job.status == "succeeded" and job.kind == "purposes" and job.result["refined"] == 4 and any("refined 4" in l for l in job.progress)  # the 4 classes without a docstring
    assert svc.list_classes("stylesync", q="Takes payments")["classes"] and svc.repos.get("stylesync", "shop-app").summary["classPurposes"]["refined"] == 4
    job2 = svc.wait(svc.start_refine_purposes("stylesync", "shop-app").id, 30)
    assert job2.result["refined"] == 0 and job2.result["skipped_already_refined"] == 4  # nothing is paid for twice
    svc.repos.store.add(REPO.model_copy(update={"id": "unscanned", "name": "x", "path": "/code/x"}))
    with pytest.raises(ServiceError, match="scan the repository first"):
        svc.start_refine_purposes("stylesync", "unscanned")
    assert agent is svc.repo_agent


def test_deleting_a_project_removes_its_class_purposes(svc, index):
    class Graph:
        def drop_project(self, project_id):
            pass

    svc.repos._graph = Graph()
    _agent(svc, index)
    index.index_units(REPO, UNITS)
    assert svc.project_footprint("stylesync")["counts"]["class_purposes"] == 5
    svc.delete_project("stylesync", "stylesync")
    assert index.count("stylesync") == 0


def test_relevance_separates_real_matches_from_uniformly_high_scores(svc, index):
    """With many classes a requirement's matches are judged against how it scores on *all* of them (small embedding models score everything high)."""
    import numpy as np

    from requirements_analysis.repository_analysis.matching import MIN_POPULATION, relevance

    assert relevance(np.array([0.9, 0.8])) is None and relevance(np.full(MIN_POPULATION, 0.8)) is None  # too few / flat
    z = relevance(np.array([0.8] * 30 + [0.95]))
    assert z[-1] > 5 and abs(z[0]) < 0.5

    _backlog(svc)
    _agent(svc, index)
    noise = [unit(f"Widget{n}Helper", f"app/widgets/w{n}.py", f"class Widget{n}Helper:\n    def render_{'abcdefghij'[n % 10]}_{n}(self): ...") for n in range(30)]
    index.index_units(REPO, UNITS + noise)
    hits = svc.related_code("stylesync", "REQ-SW-02", limit=3)["classes"]  # "Pay order"
    assert hits[0]["name"] == "PaymentService" and hits[0]["relevance"] is not None and hits[0]["relevance"] > 3 and hits[1]["relevance"] < hits[0]["relevance"]
    t = svc.traceability("stylesync")  # default thresholds: relevance >= 3
    rows = {r["id"]: r for r in t["requirements"]}
    assert rows["REQ-SW-02"]["covered"] and rows["REQ-SW-02"]["best_relevance"] > 3 and rows["REQ-SW-02"]["classes"][0]["match"] is True
    assert t["summary"]["classes"] == 34 and "min_relevance" in t
    back = svc.requirements_for_class("stylesync", "PaymentService", limit=3)
    assert back["requirements"][0]["id"] == "REQ-SW-02" and back["requirements"][0]["relevance"] is None  # only 3 requirements: no relevance
