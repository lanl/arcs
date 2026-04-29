# Architecture

ARCS is split into orthogonal layers. Each layer has one job and only
talks to the layer below it; the orchestrator stitches them together.

```
┌────────────────────────────────────────────────────────────────────┐
│  Transports (one of)                                               │
│  ── apps/web (React)   arcs.server (FastAPI)   arcs.cli (argparse) │
└──────────────────────────────▲─────────────────────────────────────┘
                               │ events
┌──────────────────────────────┴─────────────────────────────────────┐
│  Orchestrator (arcs.core)                                          │
│      ARCs.process(Config) → run_small | run_medium | run_large     │
└──────────────────────────────▲─────────────────────────────────────┘
                               │
┌──────────────────────────────┴─────────────────────────────────────┐
│  Workflows (arcs.workflows)                                        │
│      QuestionBreakdown · CodeGeneration · CodeTesting              │
│      AutomatedThreading (worker pool)                              │
└──────────────────────────────▲─────────────────────────────────────┘
                               │
┌─────────────┬───────────────┴─────────────┬────────────────────────┐
│  LLM        │  Data                       │  Execution             │
│ (arcs.llm)  │ (arcs.data)                 │ (arcs.execution)       │
│             │  connectors/  memory/       │  venv  python_runner   │
└─────────────┴─────────────────────────────┴────────────────────────┘
                              messaging (arcs.messaging)
```

## Routes (small / medium / large)

The orchestrator exposes three workflow presets:

* **small** — single-shot: vector search + one LLM call.
  Use for documentation lookups and "explain this".
* **medium** — breakdown + code generation, no execution.
  Use when arbitrary execution isn't safe (air-gapped runtime, CI).
* **large** — breakdown + code generation + test generation, execution,
  refinement. The default end-to-end pipeline.

Adding a fourth route only requires writing an async function
`run_xyz(arcs)` in `arcs.core.routes` and registering it in the
orchestrator's `_routes` dict.

## The agentic graph (research framework)

`arcs.framework.AgenticSystem` is a separate, hand-rolled graph engine
inherited from the *agenticSystemPaper* repository. It supports both
LLM nodes and pure-Python function nodes, and lets edges be either
unconditional or conditional. The Chain-of-Thought system in
`arcs.cot.generate` is built on top of it.

The production workflows in `arcs.workflows` use LangGraph (which is
sufficient for fixed pipelines with conditional branches). The research
framework is more flexible but more verbose. Pick whichever feels right
for the experiment you're running.

## Vector store

A connector class implements
`arcs.data.connectors.base.BaseConnector` and is responsible for:

* Reading `metadata.jsonl` produced by
  `arcs.data.memory.CodeMetadataGenerator`,
* Embedding documents with the configured model,
* Answering similarity queries from the workflows.

ARCS ships connectors for ChromaDB (default; embedded) and Milvus.
Adding a new backend is a small, contained change.

## Sandboxed execution

The `large` route compiles generated Python in a per-collection venv
and runs it with a 60-second timeout in a subprocess. The runner:

* prepends a `sys.path` bootstrap so the script can `import` from the
  uploaded codebase,
* swaps `matplotlib.pyplot.show` for an `Agg`-based saver so figures
  end up on disk,
* captures any new image files as base64 artifacts on the
  `PROCESS_COMPLETE` message.

Multi-language runners (C/C++, Java, Fortran, JS) live in
`arcs.research.multilang_tools` for research scripts. They are not
wired into the production routes by default because their execution
profile is unsafe outside a sandbox.
