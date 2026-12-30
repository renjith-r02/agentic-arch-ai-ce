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

import pytest

from requirements_analysis.config import settings


class HashEmbedder:
    """Deterministic bag-of-words embedder so tests need no model download."""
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


@pytest.fixture(scope="session")
def chunks():
    from requirements_analysis.ingestion.markdown_kb import load_markdown
    return load_markdown(settings.knowledge_file)


@pytest.fixture
def embedder():
    return HashEmbedder()


@pytest.fixture
def svc(chunks, embedder):
    """An AnalysisService wired to in-memory stores (never touches the real databases)."""
    from test_agent import FakeLLM

    from requirements_analysis.agent.result_store import ResultStore
    from requirements_analysis.knowledge_store import KnowledgeStore, make_client
    from requirements_analysis.projects import ProjectStore
    from requirements_analysis.repos.service import RepositoryService
    from requirements_analysis.repos.store import RepositoryStore
    from requirements_analysis.service import AnalysisService
    from requirements_analysis.standards import StandardsStore

    client = make_client(":memory:")
    kb = KnowledgeStore(client, embedder)
    kb.ensure_collection(recreate=True)
    kb.upsert(chunks)
    projects = ProjectStore(":memory:")
    repos = RepositoryService(projects, RepositoryStore(":memory:"), graph=object())  # never touch the real repositories database
    from requirements_analysis.briefs import BriefStore
    from requirements_analysis.architecture import ViewStore
    from requirements_analysis.tickets import TicketStore
    from requirements_analysis.model_settings import ModelSettings
    from requirements_analysis.attachments import AttachmentStore

    return AnalysisService(knowledge=kb, results=ResultStore(client, embedder), projects=projects, repos=repos, briefs=BriefStore(":memory:"), views=ViewStore(":memory:"), tickets=TicketStore(":memory:"), models=ModelSettings(":memory:"), attachments=AttachmentStore(":memory:"),
                           standards=StandardsStore(":memory:"), llm_factory=lambda p=None, m=None: FakeLLM())
