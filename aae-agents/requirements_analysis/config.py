"""Runtime configuration (env-overridable with the RA_ prefix).

Everything AAE stores lives under one folder, ``AAE_HOME`` (default ``~/.aae``): the SQLite database, the embedded Qdrant and FalkorDB data,
logs and the ``.env`` file with your API keys. Nothing needs Docker or a database server."""
import functools
import getpass
import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent  # the source checkout (aae-agents) or site-packages when installed
PACKAGE = Path(__file__).resolve().parent
AAE_HOME = Path(os.environ.get("AAE_HOME") or Path.home() / ".aae").expanduser()
ENV_FILE = AAE_HOME / ".env"
# Load .env into the process environment so ANTHROPIC_API_KEY reaches the Anthropic SDK too (real environment variables win).
load_dotenv(ENV_FILE)


def _git_config(key: str) -> str:
    try:
        return subprocess.run(["git", "config", "--global", key], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RA_", env_file=ENV_FILE, extra="ignore")

    home: Path = AAE_HOME
    knowledge_file: Path = PACKAGE / "knowledge" / "ra_knowledge_base.md"  # the knowledge base `aae ingest` loads (shipped with the package)
    # The testing reference of the test analysis agent; `aae ingest` adds it to the knowledge base
    test_reference_path: Path = PACKAGE / "knowledge" / "test_analysis_agent_open_sources_reference.md"
    # <TECHNOLOGY>_CODING_STANDARDS.md documents: added to the standards when a new (empty) database is set up
    standards_dir: Path = PACKAGE / "knowledge" / "standards"
    output_dir: Path = AAE_HOME / "output"
    db_path: Path = AAE_HOME / "data" / "aae.db"  # SQLite: all project data

    # The one local user (there is no login: AAE runs on your machine, for you). Defaults to your git name.
    user_name: str = ""
    user_email: str = ""

    # Qdrant: embedded (a folder on disk, no server) unless RA_QDRANT_URL points at a Qdrant server.
    qdrant_url: str | None = None
    qdrant_path: Path = AAE_HOME / "qdrant"
    knowledge_collection: str = "ra_knowledge"
    analysis_collection: str = "ra_requirements"  # earlier versions kept sub-requirements in "ra_subrequirements" (ignored; `ra purge-legacy` removes it)
    code_collection: str = "ra_code"  # semantic index of project code (functions, classes, endpoints, docs)
    class_purpose_collection: str = "ra_class_purposes"  # one vector per class: embedding of what the class is for (same embedding model as the requirements)

    # FalkorDB (code graph). One graph per project: "<prefix><project id>". `aae start` runs an embedded FalkorDB on this port.
    falkordb_host: str = "127.0.0.1"
    falkordb_port: int = 6379
    falkordb_password: str | None = None
    falkordb_graph_prefix: str = "aae_"
    falkordb_dir: Path = AAE_HOME / "falkordb"
    # CodeGraphContext CLI (installed separately: `uv tool install codegraphcontext`)
    cgc_command: str = "cgc"
    cgc_timeout_seconds: int = 1800
    # Folders the "Browse…" button of the repository step may list (this machine's own folders); RA_REPO_BROWSE_ROOTS='["/srv/code"]'
    repo_browse_roots: list[Path] = [Path.home()]
    repos_workspace: Path = AAE_HOME / "repos"  # where git URLs are cloned

    # Running test cases executes the code of the registered repositories on this machine: off unless you trust them
    test_execution_enabled: bool = False
    test_timeout_seconds: int = 600  # per repository and test tool

    # Local, free embeddings (fastembed / ONNX) - no API cost for indexing. Jina v2 small has an
    # 8192-token window, so 400-900 token chunks (and the 2.6k-token Wiegers model) are embedded whole.
    embedding_model: str = "jinaai/jina-embeddings-v2-small-en"
    embedding_dim: int = 512

    # LLM that judges impact / effort / priority
    llm_provider: str = "auto"  # auto | anthropic | gemini  (auto = whichever API key is set, Anthropic first)
    llm_model: str = "claude-sonnet-5-5"
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_effort: str = "medium"
    llm_max_tokens: int = 16000

    # Effort buckets in *coding tokens* (LLM-output tokens needed to implement + test)
    effort_low_max_tokens: int = 15_000
    effort_medium_max_tokens: int = 60_000


settings = Settings()

LOCAL_USER_ID = "u-local"


@functools.cache
def local_user() -> dict:
    """The developer using this installation (there is exactly one user and no login): RA_USER_NAME / RA_USER_EMAIL, else your git identity."""
    name = settings.user_name or _git_config("user.name") or getpass.getuser() or "Developer"
    email = settings.user_email or _git_config("user.email") or "developer@localhost"
    return {"id": LOCAL_USER_ID, "name": name, "email": email, "role": "Developer", "title": "Developer", "platform_admin": True, "active": True}
