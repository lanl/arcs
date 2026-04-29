"""Benchmarking and evaluation utilities.

These helpers were originally written for the HumanEval comparison study
in the *agenticSystemPaper*. They're kept here as a polished, standalone
module so users can:

* run a JSONL of prompts through any callable ``solver``;
* compile and score results against unit-test assertions;
* compute pass-rate breakdowns per language or per difficulty.

The module deliberately depends only on the standard library and pandas
so it can be vendored into research scripts without pulling in the rest
of the package.
"""

from arcs.evaluation.runner import EvaluationResult, run_evaluation
from arcs.evaluation.scorer import score_assertions

__all__ = ["EvaluationResult", "run_evaluation", "score_assertions"]
