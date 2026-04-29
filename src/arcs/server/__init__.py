"""FastAPI HTTP / WebSocket layer.

The server is a thin transport over the :class:`~arcs.ARCs` orchestrator.
Routes:

* ``GET /``                — health check.
* ``POST /api/start``      — kick off a run with a JSON :class:`Config`.
* ``POST /api/upload``     — upload a ZIP'd codebase, extract it under the
  configured library directory, and trigger metadata generation.
* ``GET /api/collections`` — list discovered collections.
* ``WS  /ws``              — bidirectional event stream (frontend
  consumes outbound events, sends user feedback inbound).
* ``WS  /test/ws``         — echo endpoint, useful for connectivity
  smoke-tests during deployment.
"""

from arcs.server.app import create_app, run

__all__ = ["create_app", "run"]
