import pytest
from test_agent import FakeLLM

from requirements_analysis.agent.models import BusinessRequirement, SubTask
from requirements_analysis.impact import ImpactAnalyzer, heuristic_risk
from requirements_analysis.projects import ProjectStore
from requirements_analysis.repos.code_index import CodeIndex, _markdown_chunks
from requirements_analysis.repos.store import Repository, RepositoryStore
from requirements_analysis.knowledge_store import make_client


def repo(tmp_path, rid="aae-shop", pid="aae", scanned=True):
    (tmp_path / "README.md").write_text("# Shop\n\nOrders can be paid by card. Payment is handled in orders.py.\n\n## Refunds\n\nRefunds go through the payment gateway adapter.\n")
    return Repository(id=rid, project_id=pid, name="shop", path=str(tmp_path), stacks=["python"], last_scan_at="t" if scanned else None, status="scanned")


def units(root: str):
    return [
        {"kind": "function", "name": "create_order", "path": f"{root}/app/orders.py", "line": 10, "end_line": 30, "lang": "python", "doc": "",
         "source": "def create_order(cart, payment_method):\n    # charge the card and create the order\n    return charge_card(cart.total)"},
        {"kind": "function", "name": "charge_card", "path": f"{root}/app/payments.py", "line": 5, "end_line": 12, "lang": "python", "doc": "",
         "source": "def charge_card(amount):\n    # card payment via gateway\n    return gateway.charge(amount)"},
        {"kind": "function", "name": "render_footer", "path": f"{root}/app/ui.py", "line": 1, "end_line": 3, "lang": "python", "doc": "", "source": "def render_footer():\n    return '<footer/>'"},
        {"kind": "class", "name": "Order", "path": f"{root}/app/models.py", "line": 1, "end_line": 9, "lang": "python", "doc": "", "source": "class Order:\n    total: int\n    payment_method: str"},
        {"kind": "endpoint", "label": "AaeEndpoint", "props": {"method": "POST", "route": "/orders", "handler": "create_order", "path": f"{root}/app/api.py", "framework": "python-web"}},
        {"kind": "asset", "label": "AaeDockerfile", "props": {"name": "Dockerfile", "path": f"{root}/Dockerfile", "base_images": ["python:3.13"], "exposed_ports": ["8000"], "user": "", "has_healthcheck": False}},
    ]


class FakeGraph:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def impact_neighbors(self, pid, path, name, limit=12):
        if self.fail:
            raise RuntimeError("falkordb down")
        self.calls.append((path, name))
        if name == "create_order":
            return {"callers": [["checkout_view", path.replace("orders.py", "views.py"), 7], ["admin_create", path.replace("orders.py", "admin.py"), 3]], "callees": [],
                    "endpoints": [["POST", "/orders", path]], "subclasses": []}
        return {"callers": [], "callees": [], "endpoints": [], "subclasses": []}


@pytest.fixture
def index(embedder):
    return CodeIndex(make_client(":memory:"), embedder)


def test_markdown_chunks_split_on_headings():
    chunks = _markdown_chunks("# A\n\n" + "para one. " * 40 + "\n\n## B\n\n" + "para two. " * 40)
    assert len(chunks) == 2 and chunks[0].startswith("# A") and chunks[1].startswith("## B")


def test_index_search_filters_replace_and_delete(index, tmp_path):
    r = repo(tmp_path)
    n = index.index_repository(r, units(str(tmp_path)))
    assert n == 6 + 1 and index.count("aae") == n  # 6 units + 1 (short) README chunk
    hits = index.search("aae", "pay by credit card when creating an order", limit=3)
    assert hits[0]["kind"] in ("function", "class", "endpoint", "doc") and hits[0]["repository"] == "shop"
    assert {"create_order", "charge_card"} & {h["name"] for h in hits}
    assert all(h["kind"] == "doc" for h in index.search("aae", "refunds", kinds=["doc"], limit=5))
    assert index.search("other-project", "card") == []  # isolated per project
    rel = [h for h in index.search("aae", "order payment", limit=8) if h["kind"] == "function"][0]
    assert not rel["path"].startswith("/") and rel["abs_path"].startswith(str(tmp_path)) and rel["line"]
    assert index.index_repository(r, units(str(tmp_path))[:2]) == 2 + 1 and index.count("aae") == 3  # re-index replaces
    index.delete_repository("aae", r.id)
    assert index.count("aae") == 0


def test_heuristic_risk():
    from requirements_analysis.agent.models import ImpactComponent as C

    one = [C(path="a.py", symbol="f")]
    assert heuristic_risk([], [], []) == "Unknown" and heuristic_risk(one, [], ["a.py"]) == "Low"
    assert heuristic_risk(one, ["GET /x"], ["a.py"]) == "Medium" and heuristic_risk(one * 3, [], ["a", "b", "c"]) == "Medium"
    assert heuristic_risk(one, [], [f"{i}.py" for i in range(8)]) == "High"


def analyzer(index, tmp_path, scanned=True, graph=None):
    store = RepositoryStore(":memory:")
    r = repo(tmp_path, scanned=scanned)
    store.add(r)
    index.index_repository(r, units(str(tmp_path)))
    return ImpactAnalyzer(index, lambda: graph or FakeGraph(), store), r


REQ = BusinessRequirement(id="BR-0001", external_id="JIRA-42", title="Pay orders with gift cards", description="Customers can pay an order by card or gift card",
                          statement="The system shall accept gift cards when creating an order", module="Orders", sub_module="Payment",
                          tasks=[SubTask(title="Accept gift card payment", description="d", est_coding_tokens=500)], impact="High", moscow="Must")
def test_analyzer_combines_qdrant_graph_and_llm(index, tmp_path):
    g = FakeGraph()
    a, _ = analyzer(index, tmp_path, graph=g)
    llm, logs = FakeLLM(), []
    res = a.analyze("aae", REQ, llm, log=logs.append)
    assert res.source == "llm" and res.risk == "High" and res.summary == "Touches the order service." and res.requirement_external_id == "JIRA-42"
    by = {(c.path, c.symbol): c for c in res.components}
    assert ("app/orders.py", "create_order") in by and by[("app/orders.py", "create_order")].relation == "similar"
    assert by[("app/orders.py", "create_order")].change_needed == "Accept a gift card payment method"
    callers = {c.symbol: c for c in res.components if c.relation == "caller"}
    assert {"checkout_view", "admin_create"} <= set(callers) and "create_order" in callers["checkout_view"].why
    assert "POST /orders" in res.endpoints and "app/views.py" in res.files
    assert res.new_components == ["GiftCardService"] and res.tests_to_update == ["tests/test_orders.py"] and res.risks
    assert res.context["qdrant_hits"] > 0 and res.context["graph_expansions"] > 0 and not res.warnings
    assert "create_order" in llm.impact_user and "JIRA-42" in llm.impact_user and "relations:" in llm.impact_user
    assert any("Qdrant" in l for l in logs) and any("FalkorDB" in l for l in logs)


def test_analyzer_degrades_gracefully(index, tmp_path):
    a, _ = analyzer(index, tmp_path, graph=FakeGraph(fail=True))
    no_llm = a.analyze("aae", REQ, None)  # no LLM -> structural result only
    assert no_llm.source == "heuristic" and any("FalkorDB" in w for w in no_llm.warnings) and no_llm.components and no_llm.risk in ("Low", "Medium")

    class Boom(FakeLLM):
        def generate(self, *a, **k):
            raise RuntimeError("llm down")

    failed = a.analyze("aae", REQ, Boom())
    assert failed.source == "heuristic" and any("LLM impact assessment failed" in w for w in failed.warnings) and failed.summary

    unscanned = ImpactAnalyzer(index, lambda: FakeGraph(), RepositoryStore(":memory:"))
    r = unscanned.analyze("aae", REQ, FakeLLM())
    assert r.risk == "Unknown" and "No scanned repository" in r.warnings[0] and r.components == []

    nothing = ImpactAnalyzer(None, lambda: FakeGraph(), a.repos).analyze("aae", REQ, FakeLLM())
    assert "code index is not configured" in nothing.warnings[0]
