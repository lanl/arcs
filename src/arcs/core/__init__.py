"""Core orchestration: typed contracts, route registry, and the :class:`ARCs` entry point.

The orchestrator import is lazy — referencing :class:`ARCs` triggers the
LangChain / LangGraph stack but the typed contracts are usable on their
own. This is what lets :class:`Config` / :class:`Message` /
:class:`RunResult` round-trip as dataclasses without dragging in the
runtime stack.
"""

from arcs.core.config import Config, Message, SocketMessage
from arcs.core.result import RunResult

__all__ = ["ARCs", "Config", "Message", "RunResult", "SocketMessage"]


def __getattr__(name: str):
    if name == "ARCs":
        from arcs.core.orchestrator import ARCs

        return ARCs
    raise AttributeError(f"module 'arcs.core' has no attribute {name!r}")
