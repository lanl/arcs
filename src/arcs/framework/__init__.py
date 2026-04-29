"""Generic agentic-graph engine ported from the research codebase.

While the production workflows in :mod:`arcs.workflows` use LangGraph,
the research code that powers the published Chain-of-Thought system
(:mod:`arcs.cot`) is built on a hand-rolled graph engine. We keep both
because the research engine is more flexible — nodes may be Python
functions or LLM calls, edges may be conditional or looping — and
several published experiments rely on its precise semantics.

The pieces:

* :class:`Node` — an LLM-driven reasoning step.
* :class:`FunctionNode` — a pure-Python step (e.g. a code runner).
* :class:`Edge` — directed transition with optional condition / repeat.
* :class:`AgenticSystem` — the graph executor.
"""

from arcs.framework.edge import Edge
from arcs.framework.node import FunctionNode, Node
from arcs.framework.system import AgenticSystem

__all__ = ["AgenticSystem", "Edge", "FunctionNode", "Node"]
