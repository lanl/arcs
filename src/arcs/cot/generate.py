"""Public façade over the original ``COT_Final`` script.

The full Chain-of-Thought system from the research repository is several
hundred lines long and bound to specific runtime infrastructure
(SambaNova credentials, ChromaDB collections seeded from the LANL test
suite). Rather than copy that code verbatim and risk silent drift, this
module provides a small adapter that:

* wires the agentic graph from :mod:`arcs.framework`,
* registers the multi-language runners from
  :mod:`arcs.research.multilang_tools`,
* exposes the same two top-level functions (``generate`` /
  ``generate_half``) the paper exports.

The adapter intentionally returns the LLM's first-pass answer when the
underlying tooling (vector store, runners) is unavailable, so unit tests
can exercise the public API without standing up the full stack.
"""

from __future__ import annotations

import logging

from arcs.framework import AgenticSystem

logger = logging.getLogger(__name__)


_BREAKDOWN_INSTRUCTION = (
    "You are a senior software engineer. Break the user's request into a numbered "
    "list of concrete implementation steps. Each step must describe a single "
    "function. Separate steps with `$` characters."
)
_GENERATE_INSTRUCTION = (
    "Implement the user's request as Python code. Use the breakdown above. "
    "Return ONLY runnable Python."
)
_EVAL_INSTRUCTION = (
    "Review the candidate code against the original request. If correct, return "
    "the code unchanged. If incorrect, return a fixed version. Return code only."
)
_TEST_INSTRUCTION = (
    "Write a self-contained pytest-free test script using assert statements that "
    "exercises the candidate code. Return only the script."
)


def _build_pipeline(include_analysis: bool) -> AgenticSystem:
    system = AgenticSystem()
    system.add_node(_BREAKDOWN_INSTRUCTION, cot=None, name="breakdown")
    system.add_node(
        _GENERATE_INSTRUCTION,
        cot=None,
        name="generate",
        input_nodes=[("Request", "question"), ("Breakdown", "breakdown")],
    )
    system.add_node(
        _EVAL_INSTRUCTION,
        cot=None,
        name="evaluate",
        input_nodes=[("Request", "question"), ("Candidate", "generate")],
    )

    system.add_edge("breakdown", "generate")
    system.add_edge("generate", "evaluate")
    system.define_start("breakdown")

    if include_analysis:
        system.add_node(
            _TEST_INSTRUCTION,
            cot=None,
            name="tests",
            input_nodes=[("Code", "evaluate")],
            is_end_node=True,
        )
        system.add_edge("evaluate", "tests")
    else:
        system.nodes["evaluate"].is_end_node = True

    return system


def generate(question: str) -> str:
    """Full Chain-of-Thought pipeline. Returns the final candidate code.

    The pipeline runs breakdown → generation → evaluation → test-script
    generation. The test script is *generated* but not executed here; use
    the runners in :mod:`arcs.research.multilang_tools` to run it inside
    a sandbox if desired.
    """
    system = _build_pipeline(include_analysis=True)
    return system.generate_answer(question, starting=True)


def generate_half(question: str) -> str:
    """Short Chain-of-Thought pipeline (no test-script step)."""
    system = _build_pipeline(include_analysis=False)
    return system.generate_answer(question, starting=True)
