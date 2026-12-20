"""Admin settings: LLM provider keys, inference / embedding models, and which model each AAE agent uses (/api/settings).

AAE runs locally for one developer, so there is no login: the local user (see `requirements_analysis.config.local_user`) is the admin.
Do not expose the server beyond your machine: `aae start` binds to 127.0.0.1."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from requirements_analysis.agent.llm import make_llm
from requirements_analysis.config import local_user
from requirements_analysis.embeddings import embedding_config
from requirements_analysis.model_settings import API_EMBEDDING_DIMS, LOCAL_EMBEDDINGS, PROVIDERS, ModelSettings
from requirements_analysis.service import AnalysisService
from requirements_analysis.tickets import CODING_CLIENTS, TicketError, TicketNotFound

from .schemas import Camel, CodingAgentIn, CodingAgentPatch, camelize


def get_models(request: Request) -> ModelSettings:
    svc: AnalysisService | None = request.app.state.service
    if svc is None:
        svc = request.app.state.service = AnalysisService()
    return svc.models


def require_admin() -> dict:
    """The single local user (always an admin)."""
    return local_user()


Models = Depends(get_models)
Admin = Depends(require_admin)
router = APIRouter(prefix="/api/settings", tags=["settings"])


class ProviderIn(Camel):
    api_key: str | None = Field(default=None, max_length=500)  # omit to keep the saved key
    clear_key: bool = False
    inference_model: str | None = Field(default=None, max_length=120)


class DefaultIn(Camel):
    provider: str | None = None  # null = automatic
    model: str | None = Field(default=None, max_length=120)


class EmbeddingIn(Camel):
    provider: str
    model: str = Field(max_length=200)
    dim: int | None = Field(default=None, ge=16, le=8192)


class AssignmentIn(Camel):
    provider: str | None = None  # null clears the mapping
    model: str | None = Field(default=None, max_length=120)


def _view(models: ModelSettings) -> dict:
    saved, active = models.embedding(), embedding_config()
    return {"providers": models.providers(), "default": models.default() or {"provider": None, "model": None}, "assignments": models.assignments(),
            "embedding": {**saved, "active": active, "restart_required": (saved["provider"], saved["model"], saved["dim"]) != (active["provider"], active["model"], active["dim"]),
                          "local_models": LOCAL_EMBEDDINGS, "api_dims": API_EMBEDDING_DIMS}}


@router.get("/models")
def get_settings(models: ModelSettings = Models, admin: dict = Admin) -> dict:
    """Providers (key status only, never the key), default model, embedding model and the agent -> model mapping."""
    return camelize(_view(models))


@router.put("/providers/{provider}")
def set_provider(provider: str, body: ProviderIn, models: ModelSettings = Models, admin: dict = Admin) -> dict:
    models.set_provider(provider, api_key=body.api_key, inference_model=body.inference_model, clear_key=body.clear_key, by=admin["name"])
    return camelize(_view(models))


@router.post("/providers/{provider}/test")
def test_provider(provider: str, models: ModelSettings = Models, admin: dict = Admin) -> dict:
    """A tiny structured call with the saved key and inference model, to check that the key works."""
    class Ping(BaseModel):
        ok: bool

    if provider not in PROVIDERS:
        raise HTTPException(404, f"unknown provider '{provider}'")
    key = models.key_for(provider)
    try:
        llm = make_llm(provider, key_for=models.key_for, model_for=models.inference_model)
        llm.generate("Answer the ping.", "ping: reply with ok=true", Ping, "submit_ping", "Reply to the ping.")
        return {"ok": True, "model": llm.model, "message": f"{PROVIDERS[provider]['label']} answered with {llm.model}."}
    except Exception as e:
        msg = f"{type(e).__name__}: {e}"
        return {"ok": False, "model": None, "message": (msg.replace(key, "***") if key else msg)[:400]}


@router.put("/default")
def set_default(body: DefaultIn, models: ModelSettings = Models, admin: dict = Admin) -> dict:
    models.set_default(body.provider, body.model, by=admin["name"])
    return camelize(_view(models))


@router.put("/embedding")
def set_embedding(body: EmbeddingIn, models: ModelSettings = Models, admin: dict = Admin) -> dict:
    """Choose the embedding model. It applies after the API restarts, and existing Qdrant indexes must be rebuilt when its vector size differs."""
    models.set_embedding(body.provider, body.model, body.dim, by=admin["name"])
    return camelize(_view(models))


@router.put("/agents/{role}")
def set_agent_model(role: str, body: AssignmentIn, models: ModelSettings = Models, admin: dict = Admin) -> dict:
    """Map an agent role (requirements-analyst, impact-analyst, architecture-agent, test-analyst) to a provider / model; provider null clears it."""
    models.set_assignment(role, body.provider, body.model, by=admin["name"])
    return camelize(_view(models))


# ---- coding agents (the tools that write code in a developer's repository and work tickets through the MCP server) ---------------
def _service(request: Request) -> AnalysisService:
    svc: AnalysisService | None = request.app.state.service
    if svc is None:
        svc = request.app.state.service = AnalysisService()
    return svc


@router.get("/coding-agents")
def list_coding_agents(request: Request, admin: dict = Admin) -> dict:
    """The coding agents (enabled or not) and the tools a coding agent can be."""
    agents = [a for a in _service(request).tickets.agents() if a.is_coding_agent]
    return camelize({"agents": [a.model_dump() for a in agents], "clients": list(CODING_CLIENTS)})


@router.post("/coding-agents", status_code=201)
def add_coding_agent(body: CodingAgentIn, request: Request, admin: dict = Admin) -> dict:
    """Add a coding agent: it can then be assigned tickets, be chosen by projects and get setup files generated for it."""
    try:
        return camelize(_service(request).tickets.create_agent(body.name, body.description, body.ticket_types, client=body.client).model_dump())
    except TicketError as e:
        raise HTTPException(400, str(e)) from e


@router.patch("/coding-agents/{agent_id}")
def update_coding_agent(agent_id: str, body: CodingAgentPatch, request: Request, admin: dict = Admin) -> dict:
    """Change a coding agent (its tool, description, ticket types) or disable it."""
    tickets = _service(request).tickets
    try:
        if not tickets.agent(agent_id).is_coding_agent:
            raise HTTPException(404, f"'{agent_id}' is not a coding agent")
        return camelize(tickets.update_agent(agent_id, **body.model_dump(exclude_unset=True)).model_dump())
    except TicketNotFound as e:
        raise HTTPException(404, str(e)) from e
    except TicketError as e:
        raise HTTPException(400, str(e)) from e
