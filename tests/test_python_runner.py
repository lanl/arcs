"""Tests for the Python sandbox runner."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from arcs.execution.python_runner import (
    ensure_dependencies,
    extract_python_code,
    run_py_no_tool,
)
from arcs.execution.venv import create_venv


def test_extract_python_code_strips_fences() -> None:
    src = """```python\nprint('hi')\n```"""
    assert extract_python_code(src).strip() == "print('hi')"


def test_ensure_dependencies_does_not_install_by_default(tmp_path: Path) -> None:
    """``allow_install=False`` (the default) must not call pip."""
    venv_path = tmp_path / "venv"
    create_venv(venv_path)
    # Reference a package that we'd never want to silently install.
    eligible = ensure_dependencies(
        "import some_random_unknown_pkg",
        venv_path,
        # explicit empty allow-list
        allowed_packages=[],
    )
    assert eligible == []


def test_ensure_dependencies_respects_allow_list(tmp_path: Path) -> None:
    """Packages outside the allow-list are skipped even with allow_install=True."""
    venv_path = tmp_path / "venv"
    create_venv(venv_path)
    eligible = ensure_dependencies(
        "import some_random_unknown_pkg",
        venv_path,
        allow_install=True,
        allowed_packages=["only_this_one"],
    )
    assert eligible == []


@pytest.mark.skipif(sys.platform == "win32", reason="venv handling differs on Windows")
def test_run_py_no_tool_executes_python(tmp_path: Path) -> None:
    libraries = tmp_path / "Libraries"
    libraries.mkdir()
    venv_path = tmp_path / "venv"
    create_venv(venv_path)
    result = run_py_no_tool(
        py_code="print('hello arcs')",
        venv_path=venv_path,
        libraries_dir=libraries,
        collection="test",
        timeout=20,
    )
    assert "hello arcs" in result["output"]
    assert result["artifacts"] == []
