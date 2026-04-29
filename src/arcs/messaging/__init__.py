"""Event-stream and websocket plumbing.

The orchestrator never writes to a websocket directly. Instead it publishes
:class:`~arcs.core.config.Message` objects to the in-process
:class:`EventStream`, and a transport layer (FastAPI, CLI, Jupyter,
notebook) consumes them. That decoupling is what lets the same
orchestration logic power the HTTP server, the CLI, and embedded use.
"""

from arcs.messaging.connection_manager import ConnectionManager
from arcs.messaging.event_stream import EventStream, message_stream

__all__ = ["ConnectionManager", "EventStream", "message_stream"]
