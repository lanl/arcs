"""ARCS command-line interface.

Implemented with the standard library only — no extra CLI framework
dependency. Subcommands:

* ``arcs serve``   — launch the FastAPI server.
* ``arcs run``     — execute a single workflow against a collection,
  stream events to stdout as JSON lines, and print the typed
  :class:`RunResult` summary on completion.
* ``arcs ingest``  — extract metadata for a local codebase and
  (optionally) index it in the configured vector store.
* ``arcs version`` — print the package version.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from arcs.config import Settings
from arcs.core.config import Config
from arcs.messaging.event_stream import EventStream
from arcs.version import (
    __copyright__,
    __lanl_disclosure__,
    __license__,
    __title__,
    __version__,
)


def _serve(_args: argparse.Namespace) -> int:
    from arcs.server.app import run

    run()
    return 0


def _run(args: argparse.Namespace) -> int:
    from arcs.core.orchestrator import ARCs

    settings = Settings.load()
    settings.ensure_dirs()

    events = EventStream()
    arcs = ARCs.from_settings(
        settings,
        event_stream=events,
        allow_install=args.allow_install,
    )

    config = Config(
        collection=args.collection,
        startMessage=args.query,
        system=args.system,  # type: ignore[arg-type]
        reiterations=args.reiterations,
        toggled=[False, False, False],
        save=args.save,
        userTimeout=0,
    )

    async def driver() -> None:
        run_task = asyncio.create_task(arcs.process(config))
        while not run_task.done():
            event = await events.pull("out")
            if event:
                _emit_event(event)
            await asyncio.sleep(0.1)
        # Drain tail events.
        while True:
            event = await events.pull("out")
            if not event:
                break
            _emit_event(event)
        result = run_task.result()
        # Make sure every queued event line is on the wire before the
        # summary so chronological order matches causal order.
        sys.stdout.flush()
        # Final structured summary so scripted callers don't have to
        # parse the event stream.
        sys.stderr.write(
            json.dumps(
                {
                    "summary": "run_complete",
                    "iterations": result.iterations,
                    "saved_to": str(result.saved_to) if result.saved_to else None,
                    "artifacts": len(result.artifacts),
                    "final_output_chars": len(result.final_output or ""),
                }
            )
            + "\n"
        )

    asyncio.run(driver())
    return 0


def _ingest(args: argparse.Namespace) -> int:
    import shutil

    from arcs.core.orchestrator import ARCs
    from arcs.data.distributor import DataDistributor
    from arcs.llm.factory import build_llm

    settings = Settings.load()
    settings.ensure_dirs()
    source = Path(args.path).resolve()
    if not source.is_dir():
        print(f"error: {source} is not a directory", file=sys.stderr)
        return 2

    # If a collection name is given, the connector will look for
    # ``libraries_dir/<collection>/metadata.jsonl`` at index time —
    # so mirror the source into that location before running the
    # distributor. Without this, ingestion writes metadata to the
    # source path and ``create_from_config`` finds nothing to index.
    if args.collection:
        if not _is_safe_collection(args.collection):
            print(
                "error: invalid collection name; use [A-Za-z0-9_-]+ only",
                file=sys.stderr,
            )
            return 2
        target = settings.libraries_dir / args.collection
        if target.resolve() != source:
            target.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target, dirs_exist_ok=True)
    else:
        target = source

    arcs = ARCs.from_settings(settings)
    parsing_llm = build_llm(settings)
    DataDistributor.init(parsing_llm, arcs.connector, str(target))
    DataDistributor.generate_proper_files(generate_requirements=args.requirements)

    if args.collection:
        try:
            arcs.connector.create_from_config(args.collection)
        except Exception as exc:
            print(f"warn: create_from_config failed: {exc}", file=sys.stderr)
    print(f"Ingested metadata into {target}")
    return 0


def _is_safe_collection(name: str) -> bool:
    if not name or len(name) > 128:
        return False
    return all(c.isalnum() or c in {"-", "_"} for c in name)


def _print_version(_args: argparse.Namespace) -> int:
    print(f"ARCS — {__title__}")
    print(f"Version: {__version__}")
    print(f"License: {__license__}")
    print(__copyright__)
    print(f"LANL Open-Source Disclosure Reference: {__lanl_disclosure__}")
    return 0


def _emit_event(event: dict) -> None:
    payload = event.get("message")
    body = payload.model_dump() if hasattr(payload, "model_dump") else payload
    # ``flush=True`` is essential when stdout is piped: otherwise the
    # buffered event lines arrive *after* the unbuffered stderr summary
    # and the apparent order misleads scripted callers.
    print(
        json.dumps({"type": event.get("type"), "payload": body}, default=str),
        flush=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="arcs", description="ARCS command-line interface")
    parser.add_argument("--log-level", default="WARNING", help="Logging verbosity (default: WARNING).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Run the HTTP / WebSocket server.")
    p_serve.set_defaults(func=_serve)

    p_run = sub.add_parser("run", help="Execute a single workflow.")
    p_run.add_argument("query", help="The user query / task description.")
    p_run.add_argument("--collection", required=True, help="Vector-store collection / library directory.")
    p_run.add_argument("--system", default="medium", choices=("small", "medium", "large"))
    p_run.add_argument("--reiterations", type=int, default=3)
    p_run.add_argument("--save", action="store_true", help="Persist the run history to disk.")
    p_run.add_argument(
        "--allow-install",
        action="store_true",
        help=(
            "Permit the testing route to pip-install missing imports from generated "
            "code (subject to the package allow-list). Off by default."
        ),
    )
    p_run.set_defaults(func=_run)

    p_ingest = sub.add_parser("ingest", help="Extract metadata for a local codebase.")
    p_ingest.add_argument("path", help="Directory to ingest.")
    p_ingest.add_argument("--collection", help="If set, also index the metadata in the vector store.")
    p_ingest.add_argument("--requirements", action="store_true", help="Generate a requirements.txt.")
    p_ingest.set_defaults(func=_ingest)

    p_version = sub.add_parser("version", help="Print the package version and attribution.")
    p_version.set_defaults(func=_print_version)

    args = parser.parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.WARNING))
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
