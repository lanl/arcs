"""Chain-of-Thought code-generation system from the original paper.

Two entry points:

* :func:`generate` — full pipeline: question breakdown → vector search →
  code generation → unit-test generation → analysis → final answer.
* :func:`generate_half` — short pipeline that skips the analysis stage,
  used when only a candidate implementation is needed.

The system is built on top of :class:`~arcs.framework.AgenticSystem` and
relies on the multi-language runners in :mod:`arcs.research.multilang_tools`,
so importing this module pulls those tools in. See ``examples/04_cot.py``
for a runnable end-to-end demonstration.
"""

from arcs.cot.generate import generate, generate_half

__all__ = ["generate", "generate_half"]
