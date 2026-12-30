import atexit
import os
import shutil
import tempfile

# Never touch the developer's real AAE data (~/.aae): a running `aae start` holds its Qdrant store, and tests must not write to its database.
# Set before anything imports `requirements_analysis.config`, which reads AAE_HOME once.
_HOME = tempfile.mkdtemp(prefix="aae-test-home-")
os.environ["AAE_HOME"] = _HOME
atexit.register(shutil.rmtree, _HOME, True)

import hashlib
import math
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

AGENTS = Path(__file__).resolve().parents[2] / "aae-agents"
sys.path.insert(0, str(AGENTS / "tests"))  # reuse FakeLLM from the agents test-suite

from test_agent import FakeLLM  # noqa: E402

from aae_api.main import create_app  # noqa: E402
from requirements_analysis.agent.result_store import ResultStore  # noqa: E402
from requirements_analysis.config import settings  # noqa: E402
from requirements_analysis.ingestion.markdown_kb import load_markdown  # noqa: E402
from requirements_analysis.knowledge_store import KnowledgeStore, make_client  # noqa: E402
from requirements_analysis.projects import ProjectStore  # noqa: E402
from requirements_analysis.service import AnalysisService  # noqa: E402
from requirements_analysis.repos.service import RepositoryService  # noqa: E402
from requirements_analysis.repos.store import RepositoryStore  # noqa: E402
from requirements_analysis.standards import StandardsStore  # noqa: E402


class HashEmbedder:
    dim = 64

    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in re.findall(r"[a-z]+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


class FakeGraph:
    """Stands in for FalkorDB: records writes, serves canned summaries."""

    def __init__(self):
        self.deleted, self.facts, self.queries = [], [], []

    def ping(self):
        return True

    def code_units(self, pid, repo):
        def u(name, path, src, doc=""):
            return {"kind": "class", "name": name, "path": f"{repo}/{path}", "line": 1, "end_line": 9, "source": src, "lang": "python", "doc": doc}
        return [u("PaymentService", "app/services/payments.py", "class PaymentService:\n    def pay_order(self, order, card): ...\n    def pay_by_card(self, card): ...\n    def refund_payment(self, p): ..."),
                u("OrderService", "app/services/orders.py", "class OrderService:\n    def create_order(self, cart): ...\n    def cancel_basket(self, id): ...", "Creates and cancels customer baskets."),
                u("ReportExporter", "app/reports/export.py", "class ReportExporter:\n    def export_report(self, fmt): ..."),
                u("TestOrders", "tests/test_orders.py", "class TestOrders:\n    def test_x(self): ...")]

    def drop_project(self, project_id):
        self.deleted.append(project_id)

    def write_facts(self, pid, repo, facts, stacks):
        self.facts.append((pid, repo, stacks))
        return {"AaeDockerfile": sum(1 for n in facts.nodes if n.label == "AaeDockerfile")}

    def summary(self, pid, repo):
        return {"nodes": {"File": 3, "Function": 5}, "relationships": {"CONTAINS": 4}, "totalNodes": 8, "totalRelationships": 4}

    def delete_repository(self, pid, repo):
        self.deleted.append((pid, repo))

    def query(self, pid, cypher, params=None, limit=200):
        if "DELETE" in cypher.upper():
            raise ValueError("only read-only queries are allowed")
        self.queries.append((pid, cypher))
        return [["main", "python"]]


@pytest.fixture
def service(monkeypatch):
    from requirements_analysis.repos import service as repo_mod

    projects = ProjectStore(":memory:")
    repos = RepositoryService(projects, RepositoryStore(":memory:"), graph=FakeGraph())
    repos._graph = FakeGraph()
    repos.check_ready = lambda: None  # no real cgc / FalkorDB in unit tests
    monkeypatch.setattr(repo_mod, "index_repository", lambda pid, path, on_line, force: (on_line("Total scanned files | 4"), {"seconds": 0.5, "table": {"Total scanned files": "4"}})[1])
    emb, client = HashEmbedder(), make_client(":memory:")
    from requirements_analysis.repository_analysis.purpose_index import ClassPurposeIndex

    purposes = ClassPurposeIndex(client, emb)
    repos.purposes = purposes
    kb = KnowledgeStore(client, emb)
    kb.ensure_collection(recreate=True)
    kb.upsert(load_markdown(settings.knowledge_file))
    from requirements_analysis.briefs import BriefStore
    from requirements_analysis.architecture import ViewStore
    from requirements_analysis.tickets import TicketStore
    from requirements_analysis.model_settings import ModelSettings
    from requirements_analysis.attachments import AttachmentStore

    return AnalysisService(knowledge=kb, results=ResultStore(client, emb), projects=projects, briefs=BriefStore(":memory:"), views=ViewStore(":memory:"), tickets=TicketStore(":memory:"), models=ModelSettings(":memory:"), attachments=AttachmentStore(":memory:"),
                           standards=StandardsStore(":memory:"), llm_factory=lambda p=None, m=None: FakeLLM(),
                           repos=repos, purposes=purposes)


@pytest.fixture
def client(service):
    return TestClient(create_app(service))
