"""Index a local codebase into the configured vector store.

Walk a directory, generate function/file/folder metadata with the LLM,
write a ``metadata.jsonl`` next to the code, and load it into the
configured connector. After this runs you can query the collection by
name from any of the three workflow routes.

.. code-block:: bash

    python examples/02_ingest_codebase.py ./my_repo my_repo_collection
"""

from __future__ import annotations

import sys
from pathlib import Path

from arcs import Settings
from arcs.core.orchestrator import ARCs
from arcs.data.distributor import DataDistributor
from arcs.llm.factory import build_llm


def main(path: str, collection: str) -> None:
    settings = Settings.load()
    settings.ensure_dirs()
    target = Path(path).resolve()
    if not target.is_dir():
        raise SystemExit(f"{target} is not a directory")

    arcs = ARCs.from_settings(settings)
    parsing_llm = build_llm(settings)

    DataDistributor.init(parsing_llm, arcs.connector, str(target))
    DataDistributor.generate_proper_files(generate_requirements=True)

    arcs.connector.create_from_config(collection)
    print(f"Indexed {target} into collection {collection!r}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: 02_ingest_codebase.py <path> <collection>", file=sys.stderr)
        sys.exit(2)
    main(sys.argv[1], sys.argv[2])
