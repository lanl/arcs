"""ARCS — Agentic Retrieval-Augmented Code Synthesis with Iterative Refinement.

© 2025. Triad National Security, LLC. All rights reserved.
Produced under U.S. Government contract 89233218CNA000001 for Los
Alamos National Laboratory (LANL). Released under the GNU General
Public License v3 or later. LANL Open-Source Disclosure Reference: O4936.
See ``LICENSE`` for the full notice and license text.

ARCS is an agentic, retrieval-augmented code-synthesis framework with
iterative refinement. It unifies two prior projects under one roof:

* The **ARCsAPP** application — a FastAPI orchestrator that drives
  three configurable workflows (small / medium / large) over LangGraph
  state machines, with a React frontend in ``apps/web``.
* The **agenticSystemPaper** research code — a graph-based agentic
  engine with multi-language code execution tools and an evaluation
  harness.

The public surface is intentionally narrow:

* :class:`ARCs` — high-level orchestrator
* :class:`Settings` — environment-driven configuration
* :class:`Config`, :class:`Message`, :class:`SocketMessage` — typed
  contracts on the wire
* :class:`RunResult` — typed return value from a workflow run
* :class:`LLMClient` (Protocol) — the only thing workflows ask of an
  LLM. Anything with ``invoke(prompt) -> str`` qualifies.

The orchestrator and LangChain-dependent symbols are imported lazily so
``import arcs`` works on a minimal install (just ``pydantic`` and
``python-dotenv``). Heavy imports happen the first time you reference
:class:`ARCs`.

Example
-------
>>> from arcs import ARCs, Settings
>>> arcs = ARCs.from_settings(Settings.load())
>>> result = await arcs.run("Use the joke library to print 5 jokes.",
...                         collection="jokes", system="medium")
>>> print(result.final_output)
"""

from __future__ import annotations

from arcs.config import Settings
from arcs.core.config import Config, Message, SocketMessage
from arcs.core.result import RunResult
from arcs.llm.protocol import LLMClient
from arcs.version import (
    __copyright__,
    __lanl_disclosure__,
    __license__,
    __title__,
    __version__,
)

__all__ = [
    "ARCs",
    "Config",
    "LLMClient",
    "Message",
    "RunResult",
    "Settings",
    "SocketMessage",
    "__copyright__",
    "__lanl_disclosure__",
    "__license__",
    "__title__",
    "__version__",
]


def __getattr__(name: str):
    """Lazy access to the orchestrator (and anything that pulls in LangChain)."""
    if name == "ARCs":
        from arcs.core.orchestrator import ARCs

        return ARCs
    raise AttributeError(f"module 'arcs' has no attribute {name!r}")
