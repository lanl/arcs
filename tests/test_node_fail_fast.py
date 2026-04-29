"""``framework.Node`` must reject construction with no LLM source."""

from __future__ import annotations

import os
from unittest import mock

import pytest

from arcs.framework import Node


def test_node_raises_when_no_llm_can_be_built() -> None:
    env = {
        "ARCS_LLM_PROVIDER": "openai",
        "OPENAI_API_KEY": "",
        "API_KEY": "",
        "ARCS_LOCAL_BASE_URL": "",
    }
    with mock.patch.dict(os.environ, env, clear=False):
        with pytest.raises(RuntimeError, match="Node requires an LLM"):
            Node(instructions="do a thing", cot=None)


def test_node_accepts_explicit_llm() -> None:
    class Stub:
        def invoke(self, prompt, *_, **__) -> str:
            return "ok"

    node = Node(instructions="do a thing", cot=None, llm=Stub())
    assert node.llm is not None
    assert node.generate("hi") == "ok"


def test_agentic_system_add_node_forwards_llm() -> None:
    """Regression: ``AgenticSystem.add_node(llm=...)`` must reach ``Node``.

    Prior to 0.2.1 the system wrapper dropped the ``llm`` kwarg, making
    it impossible to inject a stub through the high-level API and forcing
    callers to construct ``Node`` directly.
    """
    from arcs.framework import AgenticSystem

    class Stub:
        def invoke(self, prompt, *_, **__) -> str:
            return "stub-ok"

    system = AgenticSystem()
    system.add_node("instructions:", cot=None, name="only", is_end_node=True, llm=Stub())
    system.define_start("only")
    answer = system.generate_answer("hi", starting=True)
    assert answer == "stub-ok"
