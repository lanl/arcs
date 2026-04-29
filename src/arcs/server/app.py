"""FastAPI application that drives :class:`~arcs.ARCs`.

Endpoints
---------

* ``GET  /``                — health probe.
* ``POST /api/start``       — kick off a workflow run with a JSON :class:`Config`.
* ``POST /api/upload``      — receive a ZIP'd codebase, extract it
  safely (no path traversal / zip bombs / symlinks), generate metadata,
  and **synchronously** index the resulting collection. Returns a
  structured status object so the frontend knows what happened.
* ``GET  /api/collections`` — list discovered collections.
* ``WS   /ws``              — bidirectional event stream.
* ``WS   /test/ws``         — echo endpoint for connectivity smoke tests.

Each app instance owns its own :class:`~arcs.ARCs` and its own
:class:`~arcs.messaging.EventStream`, so deploying multiple apps in the
same process (tests, multi-tenant ASGI) is safe.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import zipfile

from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware

from arcs.config import Settings
from arcs.core.config import Config, SocketMessage
from arcs.core.orchestrator import ARCs
from arcs.data.distributor import DataDistributor
from arcs.execution.archive import UnsafeArchiveError, safe_extract
from arcs.llm.factory import build_llm
from arcs.messaging.connection_manager import ConnectionManager
from arcs.messaging.event_stream import EventStream

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and return the FastAPI app instance."""
    settings = settings or Settings.load()
    settings.ensure_dirs()

    # The app owns its own event stream. The orchestrator publishes onto
    # it and the WebSocket loop consumes from it.
    events = EventStream()
    arcs = ARCs.from_settings(settings, event_stream=events)
    parsing_llm = build_llm(settings)

    from arcs.version import __title__, __version__

    app = FastAPI(title=f"ARCS — {__title__}", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ----- Health ------------------------------------------------------

    @app.get("/")
    def root() -> dict[str, str]:
        return {"status": "ok", "service": "arcs", "version": __version__}

    # ----- Run ---------------------------------------------------------

    @app.post("/api/start")
    def start(config: Config, background: BackgroundTasks) -> dict[str, str]:
        background.add_task(_run_in_background, arcs, config)
        return {"response": "started system"}

    # ----- Upload ------------------------------------------------------

    @app.post("/api/upload")
    async def upload(
        file: UploadFile = File(...),
        type: str = Form(...),
        collection: str = Form(...),
    ) -> dict[str, object]:
        if not _is_safe_collection_name(collection):
            raise HTTPException(
                status_code=400,
                detail="invalid collection name; use [A-Za-z0-9_-]+ only",
            )

        target = settings.libraries_dir / collection
        target.mkdir(parents=True, exist_ok=True)

        try:
            payload = await file.read()
            with zipfile.ZipFile(io.BytesIO(payload), "r") as zf:
                extracted = safe_extract(zf, target)
        except UnsafeArchiveError as exc:
            logger.warning("rejected unsafe archive for %s: %s", collection, exc)
            return {"status": "error", "stage": "extract", "detail": str(exc)}
        except zipfile.BadZipFile as exc:
            return {"status": "error", "stage": "extract", "detail": f"bad zip: {exc}"}

        # Index synchronously so the caller knows whether ingestion
        # succeeded. For very large repos, run with `?async=true` (left
        # as a follow-up — for now the contract is sync).
        try:
            DataDistributor.init(parsing_llm, arcs.connector, str(target))
            DataDistributor.generate_proper_files(generate_requirements=(not bool(type)))
        except Exception as exc:
            logger.exception("metadata generation failed")
            return {
                "status": "error",
                "stage": "metadata",
                "detail": str(exc),
                "files_extracted": len(extracted),
            }

        try:
            arcs.connector.create_from_config(collection)
        except Exception as exc:
            logger.exception("indexing failed")
            return {
                "status": "error",
                "stage": "index",
                "detail": str(exc),
                "files_extracted": len(extracted),
            }

        return {
            "status": "indexed",
            "collection": collection,
            "files_extracted": len(extracted),
        }

    # ----- Collections -------------------------------------------------

    @app.get("/api/collections")
    def collections() -> dict[str, list[str]]:
        return {"collections": _discover_collections(settings, arcs)}

    # ----- Websocket: echo ---------------------------------------------

    @app.websocket("/test/ws")
    async def test_ws(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_text("connected")
        try:
            while True:
                msg = await websocket.receive_text()
                await websocket.send_text(f"echo: {msg}")
        except WebSocketDisconnect:
            pass

    # ----- Websocket: main event stream --------------------------------

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        manager = ConnectionManager()
        await manager.connect(websocket)

        async def send() -> None:
            while True:
                event = await events.pull("out")
                if event:
                    await manager.send_message(event)
                await asyncio.sleep(0.1)

        async def receive() -> None:
            while True:
                data = await websocket.receive_json()
                if not data:
                    continue
                payload = data.get("payload")
                if isinstance(payload, str):
                    try:
                        payload = json.loads(payload)
                    except json.JSONDecodeError:
                        payload = {"raw": payload}
                await events.publish(
                    SocketMessage(
                        type=data.get("type", "MESSAGE"),
                        payload=payload,
                        timestamp=data.get("timestamp", 0),
                    ),
                    direction="in",
                )

        send_task = asyncio.create_task(send())
        recv_task = asyncio.create_task(receive())
        try:
            done, _ = await asyncio.wait(
                {send_task, recv_task},
                return_when=asyncio.FIRST_EXCEPTION,
            )
            for task in done:
                task.result()
        except WebSocketDisconnect:
            pass
        finally:
            send_task.cancel()
            recv_task.cancel()
            await manager.disconnect()

    return app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_safe_collection_name(name: str) -> bool:
    if not name or len(name) > 128:
        return False
    return all(c.isalnum() or c in {"-", "_"} for c in name)


def _discover_collections(settings: Settings, arcs: ARCs) -> list[str]:
    fs: set[str] = set()
    if settings.libraries_dir.exists():
        fs = {p.name for p in settings.libraries_dir.iterdir() if p.is_dir()}
    try:
        connector = set(arcs.connector.list_collections())
    except Exception as exc:
        logger.warning("list_collections failed: %s", exc)
        connector = set()
    return sorted(fs | connector)


async def _run_in_background(arcs: ARCs, config: Config) -> None:
    try:
        await arcs.process(config)
    except Exception:
        logger.exception("Background run failed")


def run() -> None:
    """Entrypoint used by the ``arcs-server`` script."""
    import uvicorn

    settings = Settings.load()
    settings.ensure_dirs()
    uvicorn.run(
        "arcs.server.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        reload=False,
    )
