"""LLM clients and the :class:`LLMClient` Protocol.

The protocol is the canonical type workflows depend on; importing it is
free (no LangChain). The concrete clients (:class:`SimpleChatOpenAI`,
:class:`LocalLLM`, :class:`LocalFunctionCaller`) and :func:`build_llm`
are imported lazily so the package core stays importable without the
``langchain`` extra.
"""

from arcs.llm.protocol import LangChainLLM, LLMClient

__all__ = [
    "LangChainLLM",
    "LLMClient",
    "LocalFunctionCaller",
    "LocalLLM",
    "SimpleChatOpenAI",
    "build_llm",
]


def __getattr__(name: str):
    if name == "build_llm":
        from arcs.llm.factory import build_llm

        return build_llm
    if name == "SimpleChatOpenAI":
        from arcs.llm.openai_chat import SimpleChatOpenAI

        return SimpleChatOpenAI
    if name in {"LocalLLM", "LocalFunctionCaller"}:
        from arcs.llm.local import LocalFunctionCaller, LocalLLM

        return {"LocalLLM": LocalLLM, "LocalFunctionCaller": LocalFunctionCaller}[name]
    raise AttributeError(f"module 'arcs.llm' has no attribute {name!r}")
