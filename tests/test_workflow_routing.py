"""Regression tests for the workflow routing bugs fixed in 0.2.0.

Each test exercises a specific behaviour the live runs caught:

* :class:`CodeGeneration` previously routed to a non-existent ``"update"``
  node, silently terminating without running ``align`` and leaving
  ``FinalCode`` empty.
* ``align`` now falls back to ``GeneratedCode`` when the alignment LLM
  returns an empty string.
* The selection helpers normalise ``items`` to a list — the worker pool
  delivers single dicts when ``item_size == 1``.
"""

from __future__ import annotations

import pytest

from tests.conftest import FakeConnector, FakeLLM


@pytest.mark.asyncio
async def test_code_generation_loops_through_all_steps() -> None:
    from arcs.workflows.code_generation import CodeGeneration

    # Use scripted responses so we can assert on the final state.
    responses = [
        # Stage: vector then selection use no LLM (empty Vector).
        # Per step (2 steps, 1 retry each): plan, generate, check.
        "plan-1", "code-1", "1",
        "plan-2", "code-2-final", "1",
        # Final align pass.
        "ALIGNED",
    ]
    arcs_llm = FakeLLM(responses=responses)
    connector = FakeConnector(documents=[])

    gen = CodeGeneration(reiterations=1, llm=arcs_llm, connector=connector)
    state = await gen.start(query="do a thing", steps=["step one", "step two"])
    assert state["FinalCode"] == "ALIGNED"


@pytest.mark.asyncio
async def test_align_falls_back_to_generated_code_on_empty_alignment() -> None:
    from arcs.workflows.code_generation import CodeGeneration

    responses = [
        "plan", "code-A", "1",  # one step
        "",                      # alignment returns empty
    ]
    arcs_llm = FakeLLM(responses=responses)
    connector = FakeConnector(documents=[])
    gen = CodeGeneration(reiterations=1, llm=arcs_llm, connector=connector)
    state = await gen.start(query="x", steps=["only step"])
    assert state["FinalCode"] == "code-A"


@pytest.mark.asyncio
async def test_selection_helper_handles_single_dict_input() -> None:
    """When the worker pool delivers a single record (item_size=1), the
    selection helper must not crash with ``'str' has no attribute 'get'``.
    """
    from arcs.workflows.question_breakdown import QuestionBreakdown

    # The connector returns one valid JSON record; vector_search wraps
    # it as documents=[[json_str]]; the workflow parses to a dict.
    connector = FakeConnector(
        documents=['{"id": 1, "function_name": "foo"}']
    )
    # The exact LLM call count depends on async scheduling inside the
    # worker pool, so script the first call (the chunk selector) and
    # let the rest fall through to the FakeLLM echo. The bug we are
    # guarding against was a TypeError, not a wrong-output result.
    arcs_llm = FakeLLM(responses=['{"ids": [1]}'])
    qb = QuestionBreakdown(reiterations=1, llm=arcs_llm, connector=connector)
    state = await qb.start("do a thing")
    assert isinstance(state["SelectedFuncs"], list)
    assert "Classification" in state  # workflow ran end-to-end
