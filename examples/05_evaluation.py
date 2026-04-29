"""Run a JSONL benchmark through any solver and score the outputs.

Pair this with :mod:`arcs.evaluation.scorer` to compute pass-rates over
HumanEval-style assertion tests. The solver is just a callable
``str -> str``, so you can plug in :class:`~arcs.ARCs`, the CoT system,
or any third-party model.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from arcs import ARCs, Settings
from arcs.evaluation import run_evaluation


def make_solver(arcs: ARCs):
    """Return a sync callable that drives a single ARCs run per prompt."""

    def solve(prompt: str) -> str:
        async def _go() -> None:
            await arcs.run(query=prompt, collection="evaluation", system="medium")

        asyncio.run(_go())
        # In a real eval harness you would subscribe to the event stream
        # and capture the PROCESS_COMPLETE message. For demo purposes we
        # just confirm the run finished.
        return "<see runtime/Outputs/SavedRuns/evaluation/ for the run history>"

    return solve


def main(dataset: str, output: str) -> None:
    arcs = ARCs.from_settings(Settings.load())
    results = run_evaluation(
        dataset=Path(dataset),
        solver=make_solver(arcs),
        output=Path(output),
    )
    print(f"Wrote {len(results)} results to {output}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        print("usage: 05_evaluation.py <dataset.jsonl> <output.jsonl>", file=sys.stderr)
        sys.exit(2)
    main(sys.argv[1], sys.argv[2])
