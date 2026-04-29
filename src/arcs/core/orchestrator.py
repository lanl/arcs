"""The :class:`ARCs` orchestrator — the front door to the library.

A single :class:`ARCs` instance owns the LLM client, the vector
connector, the runtime paths, the optional memory store, and the event
stream. ``ARCs.process(config)`` selects a route (``small`` / ``medium``
/ ``large``), prepares the per-collection sandbox venv, runs the chosen
workflow, and returns a typed :class:`RunResult` while also publishing
events for streaming consumers.

Construction styles supported:

>>> # 1. From environment via Settings.
>>> arcs = ARCs.from_settings(Settings.load())

>>> # 2. With your own LLM and connector — useful in tests, embedded
>>> #    use, or when you want to share clients across instances.
>>> arcs = ARCs(llm=my_llm, connector=my_connector,
...             libraries_dir="./libs", outputs_dir="./out")
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from arcs.config import Settings
from arcs.core.config import Config
from arcs.core.result import RunResult
from arcs.core.routes import run_large, run_medium, run_small
from arcs.data.connectors.base import BaseConnector
from arcs.data.memory.store import InMemoryStore, Interaction, MemoryConnector
from arcs.execution.venv import create_venv, install_into_venv
from arcs.llm.protocol import LLMClient
from arcs.messaging.event_stream import EventStream

logger = logging.getLogger(__name__)


class ARCs:
    """High-level orchestrator coordinating workflows for a single run.

    Parameters
    ----------
    llm:
        Anything satisfying :class:`~arcs.llm.LLMClient` — i.e.
        ``invoke(prompt) -> str``. A LangChain ``BaseLanguageModel``
        works directly because its ``invoke`` returns a compatible
        result.
    connector:
        A :class:`~arcs.data.connectors.BaseConnector` instance.
        Workflows operate on the connector you pass in, so multiple
        :class:`ARCs` instances can run concurrently against different
        collections.
    libraries_dir, outputs_dir:
        Filesystem paths for collection storage and run history.
    event_stream:
        Override the default event stream. Pass a fresh instance in
        tests to keep events from bleeding between runs.
    memory:
        Optional conversational memory connector. When set, completed
        runs are appended to it and ``recall(query)`` is available to
        the routes.
    allow_install:
        Permit the testing route to ``pip install`` missing imports
        from generated code (subject to the package allow-list). Off by
        default — keep it that way unless you trust the input.
    allowed_packages:
        Optional explicit allow-list of distribution names that may be
        installed when ``allow_install=True``.
    """

    def __init__(
        self,
        llm: LLMClient,
        connector: BaseConnector,
        libraries_dir: str | Path = "./runtime/Libraries",
        outputs_dir: str | Path = "./runtime/Outputs",
        event_stream: EventStream | None = None,
        memory: MemoryConnector | None = None,
        allow_install: bool = False,
        allowed_packages: list[str] | None = None,
    ) -> None:
        self.llm = llm
        self.connector = connector
        self.libraries_dir = Path(libraries_dir)
        self.outputs_dir = Path(outputs_dir)
        # An :class:`EventStream` is *required* — but each run is
        # isolated by default. Reusing the global singleton is opt-in.
        self.events: EventStream = event_stream or EventStream()
        self.memory: MemoryConnector = memory or InMemoryStore()
        self.allow_install = allow_install
        self.allowed_packages = allowed_packages

        # Per-run state, populated by :meth:`process`.
        self.query: str = ""
        self.reiterations: int = 0
        self.timeout: float = 0.0
        self.collection: str = ""
        self.toggled: list[bool] = []
        self.save: bool = False
        self.venv_path: Path = Path()
        self.result: RunResult = RunResult()

        self._routes: dict[str, Callable[[ARCs], Awaitable[None]]] = {
            "small": run_small,
            "medium": run_medium,
            "large": run_large,
        }

    # ------------------------------------------------------------------
    # Construction helpers
    # ------------------------------------------------------------------

    @classmethod
    def from_settings(cls, settings: Settings | None = None, **overrides: Any) -> ARCs:
        """Build an :class:`ARCs` from a :class:`Settings` (or fresh from env).

        Extra keyword arguments are forwarded to the :class:`ARCs`
        constructor and override anything derived from settings — useful
        for swapping the LLM or memory store while keeping the rest.
        """
        from arcs.data.factory import build_connector
        from arcs.llm.factory import build_llm

        settings = settings or Settings.load()
        settings.ensure_dirs()
        kwargs: dict[str, Any] = {
            "llm": build_llm(settings),
            "connector": build_connector(settings),
            "libraries_dir": settings.libraries_dir,
            "outputs_dir": settings.outputs_dir,
        }
        kwargs.update(overrides)
        return cls(**kwargs)

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    async def process(self, config: Config) -> RunResult:
        """Run a single workflow described by ``config``.

        The orchestrator:

        1. Resets the event stream so old events from a prior run do
           not leak into this one.
        2. Captures the per-run state from ``config``.
        3. Creates / reuses the per-collection sandbox venv and pip-installs
           an optional ``requirements.txt``.
        4. Switches the connector to the right collection.
        5. Dispatches to the configured route, capturing every published
           event into :attr:`RunResult.events`.
        6. Records the (question, answer) pair in the memory store on
           successful completion.
        """
        self.events.reset()
        self.toggled = config.toggled
        self.query = config.start_message
        self.reiterations = config.reiterations
        self.timeout = max(config.user_timeout, 0) / 1000
        self.collection = config.collection
        self.save = config.save
        self.venv_path = self.libraries_dir / config.collection / "temp"
        self.result = RunResult()
        # Tap the event stream so *every* outbound publish — including
        # THINKING events that workflows publish directly via
        # ``self.events.publish`` — is mirrored into ``RunResult.events``.
        self.events.out_tap = self.result.events

        # Venv creation is deferred to ``ensure_venv`` because only the
        # ``large`` route runs generated code. Creating one for every
        # run was both wasted work and an unnecessary failure surface
        # — e.g. ``ensurepip`` can fail intermittently on some conda
        # Pythons.
        self._venv_ready = False

        try:
            self.connector.create_from_config(config.collection)
            self.connector.set_collection(config.collection)
        except Exception as exc:
            logger.warning("Connector setup for %s raised %s", config.collection, exc)

        route = self._routes.get(config.system)
        if route is None:
            raise ValueError(f"Unknown system route: {config.system!r}")
        await route(self)

        if self.result.final_output:
            try:
                self.memory.add(
                    Interaction(question=self.query, solution=self.result.final_output)
                )
            except Exception as exc:
                logger.debug("memory.add failed: %s", exc)

        return self.result

    async def run(
        self,
        query: str,
        collection: str,
        system: str = "medium",
        reiterations: int = 3,
        toggled: list[bool] | None = None,
        save: bool = False,
        user_timeout_ms: int = 0,
    ) -> RunResult:
        """Build a :class:`Config` from positional args and call :meth:`process`."""
        config = Config(
            collection=collection,
            startMessage=query,
            system=system,  # type: ignore[arg-type]
            reiterations=reiterations,
            toggled=toggled or [False, False, False],
            save=save,
            userTimeout=user_timeout_ms,
        )
        return await self.process(config)

    # ------------------------------------------------------------------
    # Helpers consumed by routes
    # ------------------------------------------------------------------

    def is_toggle_on(self, index: int) -> bool:
        try:
            return bool(self.toggled and len(self.toggled) > index and self.toggled[index])
        except Exception:
            return False

    def ensure_venv(self) -> Path:
        """Create the per-collection venv on first use and return its path.

        The ``large`` route calls this before executing generated code.
        ``small`` / ``medium`` routes never call it, so a venv is never
        materialised — and any failure to create one no longer blocks
        runs that don't need it.
        """
        if not self._venv_ready:
            create_venv(self.venv_path)
            reqs = self.libraries_dir / self.collection / "requirements.txt"
            try:
                install_into_venv(self.venv_path, reqs if reqs.exists() else None)
            except Exception as exc:
                logger.warning(
                    "Could not install requirements for %s: %s", self.collection, exc
                )
            self._venv_ready = True
        return self.venv_path

    async def publish(
        self, message: Any, direction: str = "out", types: str | None = None
    ) -> None:
        """Publish an event through the event stream.

        Outbound events are also recorded on :attr:`RunResult.events`
        because :attr:`EventStream.out_tap` is wired during
        :meth:`process`. Workflows can therefore publish directly via
        ``arcs.events.publish`` and still be captured.
        """
        await self.events.publish(message, direction=direction, types=types)

    def save_run(self, payload: dict[str, Any]) -> Path:
        """Persist the run history under ``outputs_dir/SavedRuns/<collection>/``."""
        directory = self.outputs_dir / "SavedRuns" / self.collection
        os.makedirs(directory, exist_ok=True)
        filename = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + ".json"
        path = directory / filename
        with path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=4)
        logger.info("Saved run to %s", path)
        self.result.saved_to = path
        return path
