"""Smallest possible example: build :class:`ARCs` from env and run a query.

Prerequisites
-------------
1. Copy ``.env.example`` to ``.env`` and fill in your API key.
2. Index a collection (see ``examples/02_ingest_codebase.py``) or point
   ``--collection`` at one that already exists in ``runtime/Libraries``.

Usage
-----
.. code-block:: bash

    python examples/01_basic_query.py "Use the joke library to print 3 jokes" jokes
"""

from __future__ import annotations

import asyncio
import sys

from arcs import ARCs, Settings


async def main(query: str, collection: str) -> None:
    arcs = ARCs.from_settings(Settings.load())
    result = await arcs.run(query=query, collection=collection, system="medium")
    print(result.final_output)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: 01_basic_query.py <query> <collection>", file=sys.stderr)
        sys.exit(2)
    asyncio.run(main(sys.argv[1], sys.argv[2]))
