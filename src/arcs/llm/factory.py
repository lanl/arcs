"""Build the right LLM for the configured provider."""

from __future__ import annotations

from arcs.config import Settings
from arcs.llm.local import LocalLLM
from arcs.llm.openai_chat import SimpleChatOpenAI


def build_llm(settings: Settings):
    """Return a LangChain-compatible chat model from runtime settings.

    The orchestrator calls this once at startup. Override the result by
    constructing :class:`~arcs.core.orchestrator.ARCs` directly with your
    own LLM if you need finer control (e.g. per-stage models).
    """
    if settings.llm_provider == "local":
        if not settings.local_base_url:
            raise ValueError(
                "ARCS_LLM_PROVIDER=local requires ARCS_LOCAL_BASE_URL to be set."
            )
        return LocalLLM(
            url=settings.local_base_url,
            openai_api_key=settings.local_api_key,
            model=settings.local_model,
            max_tokens=settings.local_max_tokens,
            temperature=settings.local_temperature,
        )

    if not settings.openai_api_key:
        raise ValueError(
            "ARCS_LLM_PROVIDER=openai requires OPENAI_API_KEY to be set."
        )
    return SimpleChatOpenAI(
        model=settings.openai_model,
        temperature=settings.openai_temperature,
        api_key=settings.openai_api_key,
    )
