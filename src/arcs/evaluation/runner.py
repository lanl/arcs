"""Drive a callable ``solver`` over a JSONL of prompts and collect outputs."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class EvaluationResult:
    """Container for the per-prompt outputs of an evaluation run."""

    task_id: str
    prompt: str
    response: str
    metadata: dict = field(default_factory=dict)


def _iter_jsonl(path: Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                logger.warning("Skipping malformed JSONL row: %s", exc)


def run_evaluation(
    dataset: str | Path,
    solver: Callable[[str], str],
    output: str | Path | None = None,
    prompt_field: str = "prompt",
    id_field: str = "task_id",
) -> list[EvaluationResult]:
    """Run ``solver`` over every prompt in ``dataset`` (a JSONL file).

    Parameters
    ----------
    dataset:
        Path to a JSONL with one prompt per line. Must include
        ``id_field`` and ``prompt_field`` keys.
    solver:
        Any callable that takes a prompt string and returns a response
        string.
    output:
        Optional JSONL path to which results are streamed as they
        complete. Useful for long-running evaluations.
    """
    results: list[EvaluationResult] = []
    out_handle = open(output, "w", encoding="utf-8") if output else None
    try:
        for row in _iter_jsonl(Path(dataset)):
            prompt = row.get(prompt_field, "")
            task_id = str(row.get(id_field, len(results)))
            try:
                response = solver(prompt)
            except Exception as exc:
                logger.error("Solver failed on %s: %s", task_id, exc)
                response = f"<error: {exc}>"
            metadata = {k: v for k, v in row.items() if k not in {prompt_field, id_field}}
            result = EvaluationResult(task_id=task_id, prompt=prompt, response=response, metadata=metadata)
            results.append(result)
            if out_handle is not None:
                out_handle.write(
                    json.dumps(
                        {
                            "task_id": result.task_id,
                            "prompt": result.prompt,
                            "response": result.response,
                            "metadata": result.metadata,
                        }
                    )
                    + "\n"
                )
                out_handle.flush()
    finally:
        if out_handle is not None:
            out_handle.close()
    return results
