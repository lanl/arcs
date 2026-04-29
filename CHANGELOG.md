# Changelog

All notable changes to **ARCS — Agentic Retrieval-Augmented Code
Synthesis with Iterative Refinement** will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/).

> © 2025. Triad National Security, LLC. Released under GPLv3+.
> LANL Open-Source Disclosure Reference: **O4936**.

## [0.2.1] - 2026-04-29

### Changed

- **License switched to GPLv3+** (was MIT in 0.1.0). The full GPLv3
  text is reproduced in [LICENSE](LICENSE) following the LANL Triad
  copyright notice.
- Project metadata updated to reflect the formal title — *Agentic
  Retrieval-Augmented Code Synthesis with Iterative Refinement* — and
  the LANL author attribution.
- Added LANL Open-Source Disclosure Reference **O4936** to README,
  LICENSE, package docstring, and `arcs.__lanl_disclosure__`.
- Logo (`docs/arcs.png`) integrated into the README header and the
  documentation index.

### Added

- Public package metadata constants on the top-level package:
  `arcs.__title__`, `arcs.__copyright__`, `arcs.__license__`, and
  `arcs.__lanl_disclosure__`.

## [0.1.0] - 2026-04-29

Initial unified release. Combines the prior `ARCsAPP` application and
the `agenticSystemPaper` research code into a single package.

### Added

- `arcs.ARCs` high-level orchestrator with `small`, `medium`, and
  `large` workflow routes.
- `arcs.workflows` — `QuestionBreakdown`, `CodeGeneration`,
  `CodeTesting`, `AutomatedThreading`.
- `arcs.llm` — `SimpleChatOpenAI`, `LocalLLM`, `LocalFunctionCaller`,
  and a `build_llm` factory.
- `arcs.data` — `BaseConnector`, `ChromaConnector`, `MilvusConnector`,
  `DataDistributor`, `CodeMetadataGenerator`.
- `arcs.execution` — `create_venv`, `install_into_venv`,
  `run_py_no_tool` Python sandbox with matplotlib artifact capture.
- `arcs.framework` — research-style `AgenticSystem`, `Node`,
  `FunctionNode`, `Edge`.
- `arcs.cot` — Chain-of-Thought `generate` / `generate_half` adapters.
- `arcs.research.multilang_tools` — C/C++, Python, Java, Fortran, JS
  runners as LangChain tools.
- `arcs.research.cpp_analyzer` — gprof / valgrind / perf parsers.
- `arcs.evaluation` — JSONL evaluation runner and assertion scorer.
- `arcs.server` — FastAPI app exposing `/api/start`, `/api/upload`,
  `/api/collections`, `/ws`, `/test/ws`.
- `arcs.cli` — `arcs serve`, `arcs run`, `arcs ingest`, `arcs version`.
- React frontend under `apps/web`.
- Docker multi-stage build, docker-compose, GitHub Actions CI.

### Notes

- The original `ARCsAPP` and `agenticSystemPaper` repositories remain
  untouched; this package supersedes them. See
  [docs/architecture.md](docs/architecture.md) for how the parts map.
