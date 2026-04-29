"""Lightweight async worker pool used by the breakdown / generation stages.

Both :class:`~arcs.workflows.QuestionBreakdown` and
:class:`~arcs.workflows.CodeGeneration` need to filter a list of candidate
functions retrieved from the vector store down to the ones actually
relevant to the user's query. Running that filter sequentially against
the LLM is slow, so this module spawns a small pool of async workers
sharing in/out queues.

The pool stops as soon as either:

* a user-supplied ``criteria`` predicate accepts the accumulated output;
* the output queue stops growing for three consecutive monitor checks;
* the configured ``output_size`` is reached.

That last guard is what prevents a runaway pool when an LLM keeps
emitting low-quality candidates.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


class Worker:
    """A single async worker that pulls items, applies ``function``, and emits."""

    def __init__(
        self,
        name: int,
        input_queue: asyncio.Queue,
        output_queue: asyncio.Queue,
        function: Callable[..., Awaitable],
        controller: AutomatedThreading,
    ) -> None:
        self.name = name
        self.input = input_queue
        self.output = output_queue
        self.function = function
        self.controller = controller

    async def run(self) -> None:
        while not self.controller.finished:
            item = await self.input.get()
            try:
                result = await self.function(item)
            except Exception as exc:  # noqa: BLE001 - workers must not crash the pool
                logger.warning("Worker %s failed: %s", self.name, exc)
                result = None
            self.controller.processed += self.controller.item_size
            await self.output.put(result)


class AutomatedThreading:
    """Spawn a fixed-size async worker pool over a list of inputs."""

    def __init__(
        self,
        inputs: list,
        workers: int,
        item_size: int,
        output_size: int,
        desired_function: Callable[..., Awaitable],
        criteria: Callable[[list], bool],
    ) -> None:
        self.inputs = inputs
        self.input_queue: asyncio.Queue = asyncio.Queue()
        self.output_queue: asyncio.Queue = asyncio.Queue(maxsize=max(output_size, 1))
        self.finished = False
        self.processed = 0
        self.item_size = max(1, item_size)
        self.output_size = output_size
        self.function = desired_function
        self.criteria = criteria
        self.output_list: list = []
        self.workers = {
            idx: Worker(idx, self.input_queue, self.output_queue, desired_function, self)
            for idx in range(max(1, workers))
        }

    async def insert_items(self) -> None:
        if self.item_size > 1:
            for i in range(0, len(self.inputs), self.item_size):
                await self.input_queue.put(self.inputs[i : i + self.item_size])
        else:
            for item in self.inputs:
                await self.input_queue.put(item)

    async def monitor(self) -> None:
        last_size = 0
        consecutive_same = 0
        while not self.finished:
            current = len(self.output_list)
            if current == last_size:
                consecutive_same += 1
            else:
                consecutive_same = 0
                last_size = current
            if consecutive_same >= 3:
                self.finished = True
                return
            if current > 0:
                try:
                    if self.criteria(self.output_list):
                        self.finished = True
                        return
                except Exception as exc:
                    logger.error("criteria callback raised: %s", exc)
            if current >= self.output_size:
                self.finished = True
                return
            await asyncio.sleep(5)

    async def consume_output(self) -> None:
        try:
            while True:
                item = await self.output_queue.get()
                if isinstance(item, list):
                    self.output_list.extend(item)
                else:
                    self.output_list.append(item)
                if self.finished:
                    return
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            return

    async def start(self) -> None:
        worker_tasks = [
            asyncio.create_task(w.run(), name=f"worker-{w.name}")
            for w in self.workers.values()
        ]
        producer = asyncio.create_task(self.insert_items(), name="producer")
        consumer = asyncio.create_task(self.consume_output(), name="consumer")
        monitor = asyncio.create_task(self.monitor(), name="monitor")

        await monitor
        tasks = [producer, consumer, *worker_tasks]
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def get_output_list(self) -> list:
        return self.output_list


# Lower-case alias for backwards compatibility with the original name.
automatedThreading = AutomatedThreading
