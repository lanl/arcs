"""Run a workflow piece by piece for full control.

Sometimes the small/medium/large preset routes aren't quite right —
maybe you want the breakdown but not the test loop, or you want to
inject a custom intermediate step. Compose the workflows directly:
"""

from __future__ import annotations

import asyncio

from arcs import Settings
from arcs.core.orchestrator import ARCs
from arcs.workflows import CodeGeneration, QuestionBreakdown


async def main() -> None:
    settings = Settings.load()
    settings.ensure_dirs()
    arcs = ARCs.from_settings(settings)

    arcs.connector.create_from_config("demo")
    arcs.connector.set_collection("demo")

    breakdown = QuestionBreakdown(reiterations=2, llm=arcs.llm, connector=arcs.connector)
    state = await breakdown.start("Implement a function that returns the nth Fibonacci number.")
    print("Breakdown steps:", state["Steps"])

    generator = CodeGeneration(reiterations=2, llm=arcs.llm, connector=arcs.connector)
    out = await generator.start(query=state["Query"], steps=state["Steps"])
    print("Final code:\n", out["FinalCode"])


if __name__ == "__main__":
    asyncio.run(main())
