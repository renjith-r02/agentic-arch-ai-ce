"""Admin-managed model settings: provider API keys (encrypted at rest), inference models, the embedding model, and which model each AAE agent
role uses (e.g. Gemini for requirements analysis, Claude for repository analysis). Environment variables remain the fallback for keys."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from .agent.models import now
from .config import settings
from .db import connect, target

PROVIDERS: dict[str, dict] = {
    "anthropic": {"label": "Claude (Anthropic)", "env": ["ANTHROPIC_API_KEY"], "default_model": settings.llm_model,
                  "models": ["claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5", "claude-fable-5-1"], "embedding_models": []},
    "gemini": {"label": "Gemini (Google)", "env": ["GEMINI_API_KEY", "GOOGLE_API_KEY"], "default_model": settings.gemini_model,
               "models": ["gemini-3.5-flash-lite", "gemini-2.5-pro", "gemini-2.5-flash"], "embedding_models": ["gemini-embedding-001"]},
    "openai": {"label": "OpenAI", "env": ["OPENAI_API_KEY"], "default_model": "gpt-5", "models": ["gpt-5", "gpt-5-mini", "gpt-4.1"],
               "embedding_models": ["text-embedding-3-small", "text-embedding-3-large"]},
}
LOCAL_EMBEDDINGS = [{"model": "jinaai/jina-embeddings-v2-small-en", "dim": 512}, {"model": "BAAI/bge-small-en-v1.5", "dim": 384},
                    {"model": "sentence-transformers/all-MiniLM-L6-v2", "dim": 384}]
API_EMBEDDING_DIMS = [512, 768, 1024, 1536]
# The agent roles the platform runs itself (ids match the seeded ticket agents).
ROLES = {
    "requirements-analyst": {"label": "Requirements Analyst Agent", "description": "Requirements analysis: decomposition, prioritisation, effort, extraction from documents."},
    "impact-analyst": {"label": "Impact Analysis Agent", "description": "Repository analysis: impact on existing code, the change plan (files / symbols to change)."},
    "architecture-agent": {"label": "Architecture Agent", "description": "Architecture diagrams and the consolidated combined architecture view."},
    "test-analyst": {"label": "Test Analysis Agent", "description": "Test cases of a requirement: design, test data and the impact of changes on existing cases."},
}


class SettingsError(Exception):
    status = 400


def default_embedding() -> dict:
    return {"provider": "local", "model": settings.embedding_model, "dim": settings.embedding_dim}


class ModelSettings:
    def __init__(self, path: Path | str | None = None):
        self._db = connect(path)
        self._lock = threading.RLock()
        t = target(path)
        key_file = None if t == ":memory:" else Path(t).parent / "aae.key"  # the Fernet key lives next to the database, never inside it
        self._fernet = Fernet(self._load_key(key_file))
        with self._lock:
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS llm_providers (provider TEXT PRIMARY KEY, api_key TEXT, inference_model TEXT, updated_at TEXT, updated_by TEXT);
                CREATE TABLE IF NOT EXISTS model_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT, updated_by TEXT);
                CREATE TABLE IF NOT EXISTS agent_models (role TEXT PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL, updated_at TEXT, updated_by TEXT);
            """)
            self._db.commit()

    @staticmethod
    def _load_key(file: Path | None) -> bytes:
        """Fernet key kept beside the database (mode 0600). Keep both out of version control; losing the key means re-entering the API keys."""
        if file is None:
            return Fernet.generate_key()
        if not file.exists():
            file.write_bytes(Fernet.generate_key())
            file.chmod(0o600)
        return file.read_bytes().strip()

    # ---- keys ------------------------------------------------------------------------------------------
    def _stored_key(self, provider: str) -> str | None:
        with self._lock:
            r = self._db.execute("SELECT api_key FROM llm_providers WHERE provider=?", (provider,)).fetchone()
        if not r or not r["api_key"]:
            return None
        try:
            return self._fernet.decrypt(r["api_key"].encode()).decode()
        except InvalidToken:
            return None  # the key file changed; treat as not set

    def key_for(self, provider: str) -> str | None:
        """The API key in use: the one saved by the admin, else the environment."""
        if provider not in PROVIDERS:
            return None
        return self._stored_key(provider) or next((os.environ[e] for e in PROVIDERS[provider]["env"] if os.environ.get(e)), None)

    def inference_model(self, provider: str) -> str | None:
        with self._lock:
            r = self._db.execute("SELECT inference_model FROM llm_providers WHERE provider=?", (provider,)).fetchone()
        return (r["inference_model"] or None) if r else None

    def providers(self) -> list[dict]:
        out = []
        for pid, p in PROVIDERS.items():
            stored = self._stored_key(pid)
            env = next((os.environ[e] for e in p["env"] if os.environ.get(e)), None)
            key = stored or env
            with self._lock:
                r = self._db.execute("SELECT updated_at, updated_by FROM llm_providers WHERE provider=?", (pid,)).fetchone()
            out.append({"id": pid, "label": p["label"], "configured": bool(key), "source": "database" if stored else "environment" if env else None,
                        "key_hint": f"…{key[-4:]}" if key and len(key) > 8 else ("set" if key else None), "inference_model": self.inference_model(pid) or p["default_model"],
                        "default_model": p["default_model"], "models": p["models"], "embedding_models": p["embedding_models"],
                        "updated_at": r["updated_at"] if r else None, "updated_by": r["updated_by"] if r else None})
        return out

    def set_provider(self, provider: str, *, api_key: str | None = None, inference_model: str | None = None, clear_key: bool = False, by: str = "admin") -> None:
        if provider not in PROVIDERS:
            raise SettingsError(f"provider must be one of {list(PROVIDERS)}")
        with self._lock:
            row = self._db.execute("SELECT api_key, inference_model FROM llm_providers WHERE provider=?", (provider,)).fetchone()
            enc = row["api_key"] if row else None
            if clear_key:
                enc = None
            elif api_key is not None and api_key.strip():
                enc = self._fernet.encrypt(api_key.strip().encode()).decode()
            model = (inference_model.strip() if inference_model is not None else (row["inference_model"] if row else None)) or None
            self._db.execute("INSERT INTO llm_providers VALUES (?,?,?,?,?) ON CONFLICT(provider) DO UPDATE SET api_key=excluded.api_key, inference_model=excluded.inference_model, "
                             "updated_at=excluded.updated_at, updated_by=excluded.updated_by", (provider, enc, model, now(), by))
            self._db.commit()

    # ---- default model + embedding -------------------------------------------------------------------
    def _get(self, key: str):
        with self._lock:
            r = self._db.execute("SELECT value FROM model_settings WHERE key=?", (key,)).fetchone()
        return json.loads(r["value"]) if r else None

    def _put(self, key: str, value, by: str) -> None:
        with self._lock:
            self._db.execute("INSERT INTO model_settings VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                             (key, json.dumps(value), now(), by))
            self._db.commit()

    def default(self) -> dict | None:
        """{provider, model|None}: used when no role mapping applies; None = automatic (first provider with a key)."""
        return self._get("default")

    def set_default(self, provider: str | None, model: str | None = None, by: str = "admin") -> None:
        if provider:
            self._need_key(provider)
        self._put("default", {"provider": provider, "model": (model or "").strip() or None} if provider else None, by)

    def embedding(self) -> dict:
        return self._get("embedding") or default_embedding()

    def set_embedding(self, provider: str, model: str, dim: int | None = None, by: str = "admin") -> dict:
        if provider == "local":
            known = {m["model"]: m["dim"] for m in LOCAL_EMBEDDINGS}
            model = model.strip()
            if not model:
                raise SettingsError("choose an embedding model")
            dim = known.get(model) or dim
            if not dim:
                raise SettingsError(f"the vector size of '{model}' is unknown; enter it")
        elif provider in ("openai", "gemini"):
            self._need_key(provider)
            if not model.strip():
                raise SettingsError("choose an embedding model")
            model, dim = model.strip(), dim or settings.embedding_dim
        else:
            raise SettingsError("embedding provider must be local, openai or gemini")
        cfg = {"provider": provider, "model": model, "dim": int(dim)}
        self._put("embedding", cfg, by)
        return cfg

    # ---- agent role -> model --------------------------------------------------------------------------
    def _need_key(self, provider: str) -> None:
        if provider not in PROVIDERS:
            raise SettingsError(f"provider must be one of {list(PROVIDERS)}")
        if not self.key_for(provider):
            raise SettingsError(f"set the {PROVIDERS[provider]['label']} API key first")

    def assignments(self) -> list[dict]:
        with self._lock:
            rows = {r["role"]: r for r in self._db.execute("SELECT * FROM agent_models")}
        return [{"role": rid, **r, "provider": rows[rid]["provider"] if rid in rows else None, "model": rows[rid]["model"] if rid in rows else None,
                 "updated_at": rows[rid]["updated_at"] if rid in rows else None} for rid, r in ROLES.items()]

    def assignment(self, role: str) -> tuple[str | None, str | None]:
        with self._lock:
            r = self._db.execute("SELECT provider, model FROM agent_models WHERE role=?", (role,)).fetchone()
        return (r["provider"], r["model"]) if r else (None, None)

    def set_assignment(self, role: str, provider: str | None, model: str | None = None, by: str = "admin") -> None:
        if role not in ROLES:
            raise SettingsError(f"role must be one of {list(ROLES)}")
        with self._lock:
            if not provider:
                self._db.execute("DELETE FROM agent_models WHERE role=?", (role,))
            else:
                self._need_key(provider)
                self._db.execute("INSERT INTO agent_models VALUES (?,?,?,?,?) ON CONFLICT(role) DO UPDATE SET provider=excluded.provider, model=excluded.model, "
                                 "updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                                 (role, provider, (model or "").strip() or PROVIDERS[provider]["default_model"], now(), by))
            self._db.commit()
