"""Research-grade modules from the original *agenticSystemPaper* repo.

These pieces are intentionally segregated from the production
:class:`~arcs.ARCs` orchestrator. They drive the experiments and
benchmarks reported in the paper, and they carry hard dependencies
(``torch``, ``transformers``) and execute arbitrary multi-language code,
so they're opt-in via the ``onprem`` and ``analysis`` extras.

Components
----------
* :mod:`arcs.research.local_transformer` — HuggingFace ``transformers``
  wrapper used by on-prem nodes in :class:`~arcs.framework.AgenticSystem`.
* :mod:`arcs.research.multilang_tools` — language-specific runners
  (``run_c``, ``run_py``, ``run_java``, ``run_fortran``, ``run_js``).
* :mod:`arcs.research.cpp_analyzer` — gprof / valgrind / perf parsers.
"""

__all__: list[str] = []
