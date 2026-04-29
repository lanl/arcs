"""In-process pub/sub used to fan messages out to consumers.

ARCS workflows publish progress as they go. The :class:`EventStream`
holds two :class:`asyncio.Queue` instances — one for ``"in"`` (user
feedback inbound from the UI) and one for ``"out"`` (status / result
events outbound to subscribers). A module-level singleton
:data:`message_stream` is provided for convenience and matches the
behaviour of the original ARCsAPP backend, but tests and embedded users
should prefer constructing their own :class:`EventStream` per run.

The stream supports an optional outbound *tap*: a list (or any
mutable-sequence) that mirrors every published outbound envelope. The
orchestrator uses this to populate :attr:`RunResult.events` regardless
of whether a workflow published via ``arcs.publish`` or directly via
``arcs.events.publish``.
"""

from __future__ import annotations

import asyncio
from collections.abc import MutableSequence
from typing import Any, Literal

Direction = Literal["in", "out"]


class EventStream:
    """Two-queue async event bus with an optional outbound tap.

    Notes
    -----
    * ``publish(direction="out")`` wraps the message in
      ``{"message": payload, "type": types or "MESSAGE"}`` so consumers
      can route on type (``"THINKING"``, ``"USER_INPUT_REQUEST"``, etc.).
    * ``pull`` is non-blocking: it returns ``None`` when the queue is
      empty. Long-running consumers should ``await asyncio.sleep``
      between polls or use :meth:`subscribe_out` to obtain the
      underlying queue and ``await queue.get()`` directly.
    * Setting :attr:`out_tap` to a mutable sequence makes every
      outbound envelope also append to that sequence — used by the
      orchestrator for :attr:`RunResult.events` capture.
    """

    def __init__(self) -> None:
        self._in_queue: asyncio.Queue[Any] = asyncio.Queue()
        self._out_queue: asyncio.Queue[Any] = asyncio.Queue()
        self.out_tap: MutableSequence[Any] | None = None

    async def subscribe_in(self) -> asyncio.Queue[Any]:
        return self._in_queue

    async def subscribe_out(self) -> asyncio.Queue[Any]:
        return self._out_queue

    async def publish(
        self,
        message: Any,
        direction: Direction = "out",
        types: str | None = None,
    ) -> None:
        if direction == "in":
            await self._in_queue.put(message)
            return
        envelope = {"message": message, "type": types or "MESSAGE"}
        await self._out_queue.put(envelope)
        if self.out_tap is not None:
            # Mirror as a small dict so callers can serialise without
            # holding Pydantic objects across the wire.
            self.out_tap.append({"type": envelope["type"], "payload": message})

    async def pull(self, direction: Direction) -> Any | None:
        queue = self._in_queue if direction == "in" else self._out_queue
        if queue.empty():
            return None
        return await queue.get()

    def reset(self) -> None:
        """Drop pending messages and re-create the underlying queues.

        The ``out_tap`` reference is *not* cleared — callers control its
        lifetime and a freshly-constructed RunResult on each run is
        what isolates per-run history.
        """
        self._in_queue = asyncio.Queue()
        self._out_queue = asyncio.Queue()


# A module-level singleton kept for backwards compatibility with the
# original ``Backend.Structures.eventStream.messageStream`` import. Prefer
# instantiating your own :class:`EventStream` in new code.
message_stream = EventStream()
