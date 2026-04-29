"""Score model outputs against assertion-based test suites."""

from __future__ import annotations

import contextlib
import logging
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class AssertionScore:
    """Pass/fail outcome for a single (candidate, test) pair."""

    task_id: str
    passed: bool
    output: str


def score_assertions(
    candidate_code: str,
    test_code: str,
    task_id: str = "task",
    timeout: int = 30,
    python_bin: str = "python",
) -> AssertionScore:
    """Run ``test_code`` against ``candidate_code`` in a fresh subprocess.

    The two pieces are concatenated (candidate first, then tests) and
    written to a temp file. The script runs with the configured
    interpreter and inherits the current environment, so any imports
    required by the candidate must already be installed.
    """
    with tempfile.NamedTemporaryFile(
        delete=False, mode="w", suffix=".py"
    ) as fh:
        fh.write(candidate_code + "\n\n" + test_code)
        path = Path(fh.name)
    try:
        proc = subprocess.run(
            [python_bin, str(path)],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return AssertionScore(
            task_id=task_id,
            passed=proc.returncode == 0,
            output=proc.stdout + proc.stderr,
        )
    except subprocess.TimeoutExpired:
        return AssertionScore(task_id=task_id, passed=False, output="<timeout>")
    except Exception as exc:
        return AssertionScore(task_id=task_id, passed=False, output=f"<error: {exc}>")
    finally:
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)
