"""Minimal protocol every ARCS workflow expects from an LLM.

Workflows depend on **this**, not on ``langchain_core.language_models``.
That keeps the package core importable without LangChain installed and
makes it trivial to plug in a stub LLM in tests, a custom HTTP client,
or any third-party SDK.

A LangChain ``BaseLanguageModel`` already satisfies the protocol because
its ``invoke`` returns either a string or an ``AIMessage`` whose
``.content`` is a string — so passing an existing LangChain model
through is supported with zero adapter code in the common case. For
strict typing, wrap with :class:`LangChainLLM`.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class LLMClient(Protocol):
    """Anything with ``invoke(prompt: str) -> str`` is an :class:`LLMClient`."""

    def invoke(self, prompt: Any, *args: Any, **kwargs: Any) -> Any: ...


class LangChainLLM:
    """Adapter that strictly returns ``str`` from a LangChain ``BaseLanguageModel``.

    Use when you want a guaranteed ``str`` return type — workflows
    happen to tolerate ``AIMessage`` already, but a few research scripts
    expect raw text and break with a typed object.
    """

    def __init__(self, model: Any) -> None:
        self._model = model

    def invoke(self, prompt: Any, *args: Any, **kwargs: Any) -> str:
        result = self._model.invoke(prompt, *args, **kwargs)
        return getattr(result, "content", result)


__all__ = ["LLMClient", "LangChainLLM"]
