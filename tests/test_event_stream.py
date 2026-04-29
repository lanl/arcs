"""Sanity tests for the in-process pub/sub."""

from __future__ import annotations

import pytest

from arcs.messaging import EventStream


@pytest.mark.asyncio
async def test_publish_pull_round_trip() -> None:
    stream = EventStream()
    await stream.publish({"hello": "world"}, direction="out", types="THINKING")
    event = await stream.pull("out")
    assert event == {"message": {"hello": "world"}, "type": "THINKING"}


@pytest.mark.asyncio
async def test_pull_returns_none_when_empty() -> None:
    stream = EventStream()
    assert await stream.pull("in") is None
    assert await stream.pull("out") is None


@pytest.mark.asyncio
async def test_reset_clears_pending() -> None:
    stream = EventStream()
    await stream.publish({"x": 1})
    stream.reset()
    assert await stream.pull("out") is None


@pytest.mark.asyncio
async def test_out_tap_mirrors_outbound_only() -> None:
    stream = EventStream()
    captured: list = []
    stream.out_tap = captured
    await stream.publish({"a": 1}, direction="out", types="THINKING")
    await stream.publish({"b": 2}, direction="in")
    assert captured == [{"type": "THINKING", "payload": {"a": 1}}]
