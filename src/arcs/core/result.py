"""Typed return value for :meth:`arcs.ARCs.run` / :meth:`process`.

Programmatic callers should not have to drain the event stream to find
out how a run went. :class:`RunResult` is the explicit answer:

* ``final_output`` — the final code / answer produced by the route;
* ``history`` — the per-stage history trace (whatever the route
  appended to its state ``History`` list);
* ``artifacts`` — captured files (matplotlib figures, etc.) as
  base64-encoded blobs;
* ``events`` — every :class:`SocketMessage`-shaped envelope published
  during the run, in publish order. Useful for replay / logging.
* ``saved_to`` — filesystem path of the persisted run, if
  :attr:`Config.save` was True.

Server / CLI callers continue to consume the event stream as before;
this class is purely additive.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class RunResult:
    """The structured outcome of a single workflow run."""

    final_output: str = ""
    history: list[Any] = field(default_factory=list)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    saved_to: Path | None = None
    iterations: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "final_output": self.final_output,
            "history": self.history,
            "artifacts": self.artifacts,
            "events": self.events,
            "saved_to": str(self.saved_to) if self.saved_to else None,
            "iterations": self.iterations,
        }
