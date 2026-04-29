"""Sandboxed code execution.

Three layers live here:

* :mod:`arcs.execution.python_runner` — the Python sandbox the
  orchestrator uses to validate generated code in isolation, with
  *opt-in* dependency installation and matplotlib artifact capture.
* :mod:`arcs.execution.archive` — :func:`safe_extract` for upload
  endpoints (rejects path traversal, symlinks, and zip bombs).
* :mod:`arcs.execution.venv` — venv lifecycle helpers.
"""

from arcs.execution.archive import UnsafeArchiveError, safe_extract
from arcs.execution.python_runner import (
    ensure_dependencies,
    extract_python_code,
    run_py_no_tool,
)
from arcs.execution.venv import create_venv, install_into_venv

__all__ = [
    "UnsafeArchiveError",
    "create_venv",
    "ensure_dependencies",
    "extract_python_code",
    "install_into_venv",
    "run_py_no_tool",
    "safe_extract",
]
