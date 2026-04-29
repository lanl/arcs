# Examples

Runnable scripts that demonstrate ARCS end-to-end. Each one is
self-contained so you can lift it into your own project.

| File | What it shows |
|------|---------------|
| [01_basic_query.py](01_basic_query.py) | Build ARCs from env, run a single query through the medium route. |
| [02_ingest_codebase.py](02_ingest_codebase.py) | Walk a local repo, generate metadata, index it in the vector store. |
| [03_custom_workflow.py](03_custom_workflow.py) | Compose the breakdown + code-generation workflows directly. |
| [04_agentic_graph.py](04_agentic_graph.py) | Build a custom graph with the research-style `AgenticSystem`. |
| [05_evaluation.py](05_evaluation.py) | Run a JSONL benchmark through any solver and capture outputs. |

Set up first:

```bash
cp .env.example .env       # then edit
pip install -e .[server]
```
