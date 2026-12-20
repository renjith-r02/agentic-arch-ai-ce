import pytest

from requirements_analysis.agent.llm import AnthropicLLM, GeminiLLM, OpenAILLM, make_llm
from requirements_analysis.model_settings import SettingsError, ModelSettings

ENV = ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY")


@pytest.fixture(autouse=True)
def no_env_keys(monkeypatch):
    for k in ENV:
        monkeypatch.delenv(k, raising=False)


@pytest.fixture
def ms():
    return ModelSettings(":memory:")


def test_keys_are_encrypted_masked_and_fall_back_to_the_environment(ms, monkeypatch, tmp_path):
    assert [p["configured"] for p in ms.providers()] == [False, False, False]
    ms.set_provider("openai", api_key="sk-secret-1234567890", inference_model="gpt-5-mini", by="alex")
    p = next(x for x in ms.providers() if x["id"] == "openai")
    assert p["configured"] and p["source"] == "database" and p["key_hint"] == "…7890" and p["inference_model"] == "gpt-5-mini" and p["updated_by"] == "alex"
    assert "sk-secret" not in str(ms.providers()) and ms.key_for("openai") == "sk-secret-1234567890"
    raw = ms._db.execute("SELECT api_key FROM llm_providers").fetchone()[0]
    assert "sk-secret" not in raw  # encrypted at rest
    ms.set_provider("openai", inference_model="gpt-5")  # keeps the key when none is sent
    assert ms.key_for("openai") == "sk-secret-1234567890"
    monkeypatch.setenv("GEMINI_API_KEY", "env-gemini-key-9999")
    g = next(x for x in ms.providers() if x["id"] == "gemini")
    assert g["source"] == "environment" and ms.key_for("gemini") == "env-gemini-key-9999"
    ms.set_provider("gemini", api_key="db-gemini-key-0000")
    assert ms.key_for("gemini") == "db-gemini-key-0000"  # the admin's key wins over the environment
    ms.set_provider("gemini", clear_key=True)
    assert ms.key_for("gemini") == "env-gemini-key-9999"
    with pytest.raises(SettingsError):
        ms.set_provider("mistral", api_key="x")

    # the key survives a restart (same file + key file) but is useless with another key file
    db = tmp_path / "s.db"
    a = ModelSettings(db)
    a.set_provider("anthropic", api_key="sk-ant-persisted-1111")
    assert ModelSettings(db).key_for("anthropic") == "sk-ant-persisted-1111" and (tmp_path / "aae.key").stat().st_mode & 0o777 == 0o600
    (tmp_path / "aae.key").unlink()
    assert ModelSettings(db).key_for("anthropic") is None


def test_default_model_embedding_and_agent_mapping_need_keys(ms):
    with pytest.raises(SettingsError, match="API key first"):
        ms.set_assignment("requirements-analyst", "gemini", "gemini-2.5-pro")
    with pytest.raises(SettingsError, match="API key first"):
        ms.set_default("openai")
    ms.set_provider("gemini", api_key="g-key-123456789")
    ms.set_provider("anthropic", api_key="a-key-123456789")
    ms.set_assignment("requirements-analyst", "gemini", "gemini-2.5-flash", by="alex")
    ms.set_assignment("impact-analyst", "anthropic")
    assert ms.assignment("requirements-analyst") == ("gemini", "gemini-2.5-flash") and ms.assignment("impact-analyst") == ("anthropic", "claude-sonnet-5-5")
    assert ms.assignment("architecture-agent") == (None, None) and [a["provider"] for a in ms.assignments()] == ["gemini", "anthropic", None, None]
    ms.set_assignment("impact-analyst", None)
    assert ms.assignment("impact-analyst") == (None, None)
    with pytest.raises(SettingsError, match="role"):
        ms.set_assignment("ghost", "gemini")
    assert ms.default() is None
    ms.set_default("anthropic", "claude-opus-5-5")
    assert ms.default() == {"provider": "anthropic", "model": "claude-opus-5-5"}
    ms.set_default(None)
    assert ms.default() is None

    assert ms.embedding() == {"provider": "local", "model": "jinaai/jina-embeddings-v2-small-en", "dim": 512}
    assert ms.set_embedding("local", "BAAI/bge-small-en-v1.5") == {"provider": "local", "model": "BAAI/bge-small-en-v1.5", "dim": 384}
    with pytest.raises(SettingsError, match="unknown"):
        ms.set_embedding("local", "my/custom-model")
    assert ms.set_embedding("local", "my/custom-model", 768)["dim"] == 768
    with pytest.raises(SettingsError, match="API key first"):
        ms.set_embedding("openai", "text-embedding-3-small")
    ms.set_provider("openai", api_key="o-key-123456789")
    assert ms.set_embedding("openai", "text-embedding-3-small", 512) == {"provider": "openai", "model": "text-embedding-3-small", "dim": 512}
    assert ms.embedding()["provider"] == "openai"
    with pytest.raises(SettingsError):
        ms.set_embedding("anthropic", "x")


def test_make_llm_uses_admin_keys_default_and_models(ms):
    with pytest.raises(RuntimeError, match="No API key"):
        make_llm("auto", key_for=ms.key_for)
    ms.set_provider("openai", api_key="o-key-123456789", inference_model="gpt-5-mini")
    llm = make_llm("auto", key_for=ms.key_for, model_for=ms.inference_model)
    assert isinstance(llm, OpenAILLM) and llm.model == "gpt-5-mini"
    ms.set_provider("gemini", api_key="g-key-123456789")
    assert isinstance(make_llm("gemini", key_for=ms.key_for), GeminiLLM)
    assert make_llm("gemini", "gemini-2.5-flash", key_for=ms.key_for).model == "gemini-2.5-flash"
    ms.set_provider("anthropic", api_key="a-key-123456789")
    assert isinstance(make_llm("auto", key_for=ms.key_for), AnthropicLLM)  # auto: Claude first
    d = {"provider": "gemini", "model": "gemini-2.5-flash"}
    default = make_llm(None, key_for=ms.key_for, default=d)
    assert isinstance(default, GeminiLLM) and default.model == "gemini-2.5-flash"
    assert make_llm("openai", key_for=ms.key_for, default=d, model_for=ms.inference_model).model == "gpt-5-mini"  # the default's model only applies to its provider
    with pytest.raises(ValueError):
        make_llm("mistral", key_for=ms.key_for)


def test_openai_llm_returns_validated_structured_output():
    from types import SimpleNamespace as NS

    from pydantic import BaseModel

    class Out(BaseModel):
        ok: bool

    replies = iter(["not json", '{"ok": true}'])
    calls = []

    def create(**kw):
        calls.append(kw)
        return NS(choices=[NS(message=NS(content=next(replies)))], usage=NS(prompt_tokens=10, completion_tokens=5))

    client = NS(chat=NS(completions=NS(create=create)))
    llm = OpenAILLM("gpt-5", client=client)
    assert llm.generate("sys", "user", Out, "submit", "desc") == Out(ok=True)  # one repair round
    assert calls[0]["response_format"]["json_schema"]["name"] == "submit" and calls[1]["messages"][-1]["role"] == "user" and llm.usage["input"] == 20


def test_roles_route_each_agent_to_its_mapped_model(svc):
    seen = []
    from test_agent import FakeLLM

    svc._llm_factory = lambda p=None, m=None: (seen.append((p, m)), FakeLLM())[1]
    svc.models.set_provider("gemini", api_key="g-key-123456789")
    svc.models.set_provider("anthropic", api_key="a-key-123456789")
    svc.models.set_assignment("requirements-analyst", "gemini", "gemini-2.5-flash")
    svc.models.set_assignment("impact-analyst", "anthropic", "claude-opus-5-5")
    svc.wait(svc.add_requirement("aae", title="Pay with gift cards", description="pay", external_id="M1", analyze_impact=False).id, 30)
    assert seen[-1] == ("gemini", "gemini-2.5-flash")
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert seen[-1] == ("anthropic", "claude-opus-5-5")
    svc.wait(svc.start_diagrams("aae", "M1").id, 60)
    assert seen[-1] == (None, None)  # unmapped role: the default
    svc.models.set_assignment("architecture-agent", "gemini", "gemini-2.5-pro")
    svc.wait(svc.start_diagrams("aae", "M1", provider="anthropic").id, 60)
    assert seen[-1] == ("anthropic", None)  # an explicit choice still wins over the mapping
    seen.clear()
    svc.wait(svc.start_requirement_plan("aae", "M1").id, 60)
    assert seen == [("anthropic", "claude-opus-5-5"), ("gemini", "gemini-2.5-pro")]  # the plan, then its diagrams on the Architecture Agent's model


def test_embedding_dimension_guard():
    from qdrant_client import models as qm

    from requirements_analysis.knowledge_store import EmbeddingMismatch, check_collection_dim, make_client

    c = make_client(":memory:")
    c.create_collection("x", vectors_config=qm.VectorParams(size=512, distance=qm.Distance.COSINE))
    check_collection_dim(c, "x", 512)
    with pytest.raises(EmbeddingMismatch, match="512-dimensional.*produces 384"):
        check_collection_dim(c, "x", 384)
