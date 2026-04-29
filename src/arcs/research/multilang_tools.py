"""Multi-language code-execution tools.

LangChain ``@tool``-decorated functions used by the research code to run
candidate implementations in C/C++, Java, Fortran, JavaScript, and
Python. Each runner writes the source to a temp file, invokes the
appropriate compiler / interpreter, captures stdout/stderr, and returns a
plain string.

These tools execute *arbitrary* code. Use them only inside an isolated
environment (container, sandbox VM, ephemeral CI runner). The high-level
:class:`~arcs.ARCs` orchestrator does not enable them — they are wired in
explicitly by research scripts under :file:`examples/`.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import tempfile

from langchain_core.tools import tool

DEFAULT_TIMEOUT = 60


def _run(cmd: list[str], cwd: str | None = None, env: dict | None = None) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=DEFAULT_TIMEOUT,
            cwd=cwd,
            env=env,
        )
        return proc.returncode == 0, proc.stdout + proc.stderr
    except Exception as exc:  # pragma: no cover - defensive
        return False, str(exc)


@tool
def run_c(c_code: str) -> str:
    """Compile and run a C/C++ snippet with ``g++ -std=c++17``."""
    src = tempfile.NamedTemporaryFile(delete=False, mode="w", suffix=".cpp")
    executable = src.name.replace(".cpp", "")
    try:
        with open(src.name, "w") as fh:
            fh.write(c_code)
        ok, out = _run(["g++", src.name, "-o", executable, "-std=c++17"])
        if not ok:
            return f"Compilation failed:\n{out}"
        ok, out = _run([executable])
        return out if ok else f"Execution failed:\n{out}"
    finally:
        for path in (src.name, executable):
            with contextlib.suppress(OSError):
                os.unlink(path)


@tool
def run_py(py_code: str) -> str:
    """Run a Python snippet with the current interpreter."""
    src = tempfile.NamedTemporaryFile(delete=False, mode="w", suffix=".py")
    try:
        with open(src.name, "w") as fh:
            fh.write(py_code)
        ok, out = _run(["python", src.name])
        return out if ok else f"Execution failed:\n{out}"
    finally:
        with contextlib.suppress(OSError):
            os.unlink(src.name)


@tool
def run_java(java_code: str) -> str:
    """Compile and run a Java snippet (expects a public class ``Main``)."""
    workdir = tempfile.mkdtemp()
    src = os.path.join(workdir, "Main.java")
    with open(src, "w") as fh:
        fh.write(java_code)
    ok, out = _run(["javac", src], cwd=workdir)
    if not ok:
        return f"Compilation failed:\n{out}"
    ok, out = _run(["java", "-cp", workdir, "Main"], cwd=workdir)
    return out if ok else f"Execution failed:\n{out}"


@tool
def run_fortran(fortran_code: str) -> str:
    """Compile and run a Fortran snippet with ``gfortran``."""
    src = tempfile.NamedTemporaryFile(delete=False, mode="w", suffix=".f90")
    executable = src.name.replace(".f90", "")
    try:
        with open(src.name, "w") as fh:
            fh.write(fortran_code)
        ok, out = _run(["gfortran", src.name, "-o", executable])
        if not ok:
            return f"Compilation failed:\n{out}"
        ok, out = _run([executable])
        return out if ok else f"Execution failed:\n{out}"
    finally:
        for path in (src.name, executable):
            with contextlib.suppress(OSError):
                os.unlink(path)


@tool
def run_js(js_code: str) -> str:
    """Run a JavaScript snippet with Node.js."""
    src = tempfile.NamedTemporaryFile(delete=False, mode="w", suffix=".js")
    try:
        with open(src.name, "w") as fh:
            fh.write(js_code)
        ok, out = _run(["node", src.name])
        return out if ok else f"Execution failed:\n{out}"
    finally:
        with contextlib.suppress(OSError):
            os.unlink(src.name)


__all__ = ["run_c", "run_fortran", "run_java", "run_js", "run_py"]
