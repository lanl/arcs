"""WebSocket lifecycle helper for the FastAPI server.

This is a thin wrapper around a single active websocket. It handles the
``accept`` / ``close`` dance and serialises outbound messages into the
:class:`~arcs.core.config.SocketMessage` envelope that the React frontend
expects.
"""

from __future__ import annotations

import logging
from typing import Any

from arcs.core.config import Message, SocketMessage

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manage a single websocket connection.

    The original ARCsAPP frontend opens one socket per session, so the
    manager intentionally keeps only one active connection. If you need
    fan-out to many clients, subscribe each client to the underlying
    :class:`~arcs.messaging.EventStream` and forward events yourself.
    """

    def __init__(self) -> None:
        self.active_connection: Any = None

    async def connect(self, websocket: Any) -> None:
        await websocket.accept()
        self.active_connection = websocket

    async def disconnect(self) -> None:
        if not self.active_connection:
            return
        try:
            # ``WebSocketState`` lives in starlette but we import lazily to
            # avoid making FastAPI a hard dependency of this module.
            from starlette.websockets import WebSocketState

            if self.active_connection.application_state == WebSocketState.CONNECTED:
                await self.active_connection.close()
        except RuntimeError:
            pass
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("Ignoring error during websocket close: %s", exc)
        finally:
            self.active_connection = None

    async def send_message(self, message: dict | Message) -> None:
        """Send a message wrapped in the standard :class:`SocketMessage` envelope."""
        if not self.active_connection:
            return
        try:
            payload = message.get("message") if isinstance(message, dict) else message
            envelope = SocketMessage(
                type=message.get("type", "MESSAGE") if isinstance(message, dict) else "MESSAGE",
                payload=payload,
                timestamp=0,
            )
            await self.active_connection.send_json(envelope.model_dump())
        except Exception as exc:
            logger.error("Error sending websocket message: %s", exc)
