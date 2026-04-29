"""End-to-end tests for the orchestrator's small route.

Avoids network calls by using a :class:`FakeLLM` and instance-based
:class:`FakeConnector`. We assert on the typed :class:`RunResult` rather
than draining the event stream — that's the supported programmatic
contract.
"""

from __future__ import annotations

import pytest

from arcs.core.config import Config
from arcs.core.orchestrator import ARCs
from arcs.core.result import RunResult
from arcs.messaging import EventStream


@pytest.mark.asyncio
async def test_small_route_returns_run_result(tmp_path, fake_llm, fake_connector) -> None:
    fake_llm.responses = ["the answer"]
    arcs = ARCs(
        llm=fake_llm,
        connector=fake_connector,
        libraries_dir=tmp_path / "Libraries",
        outputs_dir=tmp_path / "Outputs",
        event_stream=EventStream(),
    )
    config = Config(
        collection="demo",
        startMessage="What is 2+2?",
        system="small",
        reiterations=0,
        toggled=[False, False, False],
        save=False,
        userTimeout=0,
        reqs="",
    )

    result = await arcs.process(config)
    assert isinstance(result, RunResult)
    assert result.final_output == "the answer"
    assert result.history  # non-empty
    assert any(e["type"] == "PROCESS_COMPLETE" for e in result.events)


@pytest.mark.asyncio
async def test_run_result_persists_save_path(tmp_path, fake_llm, fake_connector) -> None:
    fake_llm.responses = ["the answer"]
    arcs = ARCs(
        llm=fake_llm,
        connector=fake_connector,
        libraries_dir=tmp_path / "Libraries",
        outputs_dir=tmp_path / "Outputs",
        event_stream=EventStream(),
    )
    config = Config(
        collection="demo",
        startMessage="hi",
        system="small",
        reiterations=0,
        toggled=[],
        save=True,
        userTimeout=0,
        reqs="",
    )
    result = await arcs.process(config)
    assert result.saved_to is not None
    assert result.saved_to.exists()
    assert result.saved_to.suffix == ".json"


@pytest.mark.asyncio
async def test_unknown_route_raises(tmp_path, fake_llm, fake_connector) -> None:
    arcs = ARCs(
        llm=fake_llm,
        connector=fake_connector,
        libraries_dir=tmp_path / "Libraries",
        outputs_dir=tmp_path / "Outputs",
        event_stream=EventStream(),
    )
    config = Config(
        collection="demo",
        startMessage="x",
        system="small",
        reiterations=0,
        toggled=[],
        save=False,
        userTimeout=0,
        reqs="",
    )
    config = config.model_copy(update={"system": "huge"})  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        await arcs.process(config)


@pytest.mark.asyncio
async def test_memory_records_completed_runs(tmp_path, fake_llm, fake_connector) -> None:
    fake_llm.responses = ["the answer"]
    arcs = ARCs(
        llm=fake_llm,
        connector=fake_connector,
        libraries_dir=tmp_path / "Libraries",
        outputs_dir=tmp_path / "Outputs",
        event_stream=EventStream(),
    )
    config = Config(
        collection="demo",
        startMessage="What is 2+2?",
        system="small",
        reiterations=0,
        toggled=[],
        save=False,
        userTimeout=0,
        reqs="",
    )
    await arcs.process(config)
    recalled = arcs.memory.recall("2+2")
    assert recalled and recalled[0].solution == "the answer"
