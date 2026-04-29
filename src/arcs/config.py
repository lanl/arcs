"""Environment-driven runtime settings for ARCS.

Everything that varies between deployments — LLM provider, vector backend,
filesystem paths, server bind address — funnels through :class:`Settings`.
The class reads values from environment variables (and optionally a
``.env`` file via :mod:`python-dotenv`), validates them with Pydantic, and
exposes typed attributes.

Settings are loaded once at startup with :meth:`Settings.load` and passed
around explicitly; nothing in the rest of the package reads ``os.environ``
directly. That keeps the library testable and embeddable in larger
applications.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

LLMProvider = Literal["openai", "local"]
VectorBackend = Literal["chroma", "milvus"]


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _maybe_load_dotenv() -> None:
    """Load a ``.env`` file from the current working directory if present."""
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        # python-dotenv is optional; environment variables can still be set
        # by the surrounding shell or container runtime.
        pass


class Settings(BaseModel):
    """Runtime configuration loaded from environment variables.

    Use :meth:`Settings.load` rather than calling the constructor directly
    when you want the standard env-var lookup behaviour. The constructor
    remains available for tests or programmatic overrides.
    """

    # --- LLM ---------------------------------------------------------------
    llm_provider: LLMProvider = "openai"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_temperature: float = 0.2

    local_base_url: str | None = None
    local_api_key: str | None = None
    local_model: str = "sambanova/Meta-Llama-3.3-70B-Instruct"
    local_max_tokens: int = 4096
    local_temperature: float = 0.01

    # --- Vector store ------------------------------------------------------
    vector_backend: VectorBackend = "chroma"
    chroma_path: Path = Field(default_factory=lambda: Path("./runtime/chroma_db"))
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    milvus_host: str = "localhost"
    milvus_port: int = 19530

    # --- Filesystem layout -------------------------------------------------
    libraries_dir: Path = Field(default_factory=lambda: Path("./runtime/Libraries"))
    outputs_dir: Path = Field(default_factory=lambda: Path("./runtime/Outputs"))

    # --- HTTP server -------------------------------------------------------
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    # --- Deployment hints --------------------------------------------------
    container: bool = False

    # ----------------------------------------------------------------------

    @classmethod
    def load(cls) -> Settings:
        """Build a :class:`Settings` from the current process environment.

        Reads ``.env`` (if present), then maps known ``ARCS_*`` /
        ``OPENAI_*`` environment variables onto the model fields.
        """
        _maybe_load_dotenv()

        env = os.environ
        cors_raw = env.get("ARCS_CORS_ORIGINS", "*")
        cors = [origin.strip() for origin in cors_raw.split(",") if origin.strip()]

        return cls(
            llm_provider=env.get("ARCS_LLM_PROVIDER", "openai"),  # type: ignore[arg-type]
            openai_api_key=env.get("OPENAI_API_KEY") or env.get("API_KEY"),
            openai_model=env.get("ARCS_OPENAI_MODEL", "gpt-4o-mini"),
            openai_temperature=float(env.get("ARCS_OPENAI_TEMPERATURE", "0.2")),
            local_base_url=env.get("ARCS_LOCAL_BASE_URL") or env.get("LOCAL_API"),
            local_api_key=env.get("ARCS_LOCAL_API_KEY"),
            local_model=env.get(
                "ARCS_LOCAL_MODEL",
                env.get("LOCAL_MODEL", "sambanova/Meta-Llama-3.3-70B-Instruct"),
            ),
            local_max_tokens=int(env.get("ARCS_LOCAL_MAX_TOKENS", "4096")),
            local_temperature=float(env.get("ARCS_LOCAL_TEMPERATURE", "0.01")),
            vector_backend=env.get("ARCS_VECTOR_BACKEND", "chroma"),  # type: ignore[arg-type]
            chroma_path=Path(env.get("ARCS_CHROMA_PATH", "./runtime/chroma_db")),
            embedding_model=env.get(
                "ARCS_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
            ),
            milvus_host=env.get("ARCS_MILVUS_HOST", "localhost"),
            milvus_port=int(env.get("ARCS_MILVUS_PORT", "19530")),
            libraries_dir=Path(env.get("ARCS_LIBRARIES_DIR", "./runtime/Libraries")),
            outputs_dir=Path(env.get("ARCS_OUTPUTS_DIR", "./runtime/Outputs")),
            host=env.get("ARCS_HOST", "0.0.0.0"),
            port=int(env.get("ARCS_PORT", env.get("PORT", "8000"))),
            cors_origins=cors,
            container=_bool(env.get("CONTAINER")),
        )

    def ensure_dirs(self) -> None:
        """Create the runtime directories if they do not already exist."""
        for path in (self.libraries_dir, self.outputs_dir, self.chroma_path):
            path.mkdir(parents=True, exist_ok=True)
