"""Edges in the agentic graph.

An edge is either:

* **Unconditional** — ``condition is None``; control always passes from
  ``true_node``.
* **Conditional** — ``condition`` is a callable ``(answer, memory) -> bool``;
  control passes to ``true_node`` on True, ``false_node`` on False.

If ``repeating`` is True the edge can be traversed more than once. The
graph executor tracks visited edges to prevent cycles when ``repeating``
is False.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class Edge:
    """Directed transition between two nodes."""

    __slots__ = ("condition", "true_node", "false_node", "repeating")

    def __init__(
        self,
        condition: Callable[[Any, dict], bool] | None = None,
        true_node: str | None = None,
        false_node: str | None = None,
        repeating: bool = False,
    ) -> None:
        self.condition = condition
        self.true_node = true_node
        self.false_node = false_node
        self.repeating = repeating
