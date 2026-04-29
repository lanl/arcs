"""Run LLM-generated Python code in an isolated subprocess.

The runner takes generated code and:

1. Strips any markdown fences.
2. Prepends a small bootstrap block that augments ``sys.path`` and
   routes matplotlib output through ``Agg``, saving figures to disk so
   they can be returned to the frontend as base64 image artifacts.
3. Writes the script into the per-collection library directory and
   executes it inside that collection's venv with a configurable
   timeout.
4. Captures stdout + stderr and any newly produced image files.

The script never writes outside the library directory and never
modifies the host Python — that's the whole point of having a dedicated
venv per collection.

**Dependency installation is opt-in.** Earlier versions parsed imports
from generated code and ran ``pip install`` for any module not present.
That was convenient for demos but unsafe as a public default. The
runner now requires :func:`ensure_dependencies` to be called explicitly
with ``allow_install=True`` and an ``allowed_packages`` allow-list.
"""

from __future__ import annotations

import ast
import base64
import contextlib
import logging
import os
import re
import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from arcs.execution.venv import get_python_bin

logger = logging.getLogger(__name__)

_SYS_PATH_BOOTSTRAP = """
import sys
from pathlib import Path as _arcs_Path
_arcs_cwd = _arcs_Path(__file__).resolve().parent
if str(_arcs_cwd) not in sys.path:
    sys.path.insert(0, str(_arcs_cwd))
_arcs_lib_dir = _arcs_cwd.parent.parent
if _arcs_lib_dir and str(_arcs_lib_dir) not in sys.path:
    sys.path.insert(0, str(_arcs_lib_dir))
_arcs_repo_dir = _arcs_lib_dir.parent if _arcs_lib_dir else None
if _arcs_repo_dir and str(_arcs_repo_dir) not in sys.path:
    sys.path.insert(0, str(_arcs_repo_dir))
"""

_MATPLOTLIB_BOOTSTRAP = """
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as _arcs_plt
    import uuid as _arcs_uuid
    from pathlib import Path as _arcs_Path

    def _arcs_auto_show(*args, **kwargs):
        path = _arcs_Path.cwd() / f"plot_{_arcs_uuid.uuid4().hex}.png"
        _arcs_plt.savefig(path, bbox_inches='tight')
        _arcs_plt.close()
        return path

    _arcs_plt.show = _arcs_auto_show
except Exception:
    pass
"""

_IMAGE_MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
}

# Restrict which package names ``ensure_dependencies`` will accept by
# default. Anything not on this list — and anything containing characters
# that aren't valid in a PEP 503 distribution name — is refused.
_DEFAULT_ALLOWED_PACKAGES: frozenset[str] = frozenset(
    {
        "numpy",
        "pandas",
        "scipy",
        "matplotlib",
        "scikit-learn",
        "sympy",
        "statsmodels",
        "requests",
        "rich",
        "pillow",
        "pyjokes",
    }
)
_VALID_DIST_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def extract_python_code(raw: str) -> str:
    """Strip markdown ``` and ```python fences, leaving only Python code."""
    lines = raw.splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip().startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines)


def _extract_modules(py_code: str) -> set[str]:
    try:
        tree = ast.parse(py_code)
    except SyntaxError:
        return set()
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module.split(".")[0])
    return modules


def _module_available(python_bin: str, module: str) -> bool:
    script = (
        "import importlib.util, sys;"
        f"sys.exit(0 if importlib.util.find_spec({module!r}) else 1)"
    )
    result = subprocess.run([python_bin, "-c", script], capture_output=True, text=True)
    return result.returncode == 0


def ensure_dependencies(
    py_code: str,
    venv_path: str | Path,
    *,
    allow_install: bool = False,
    allowed_packages: Iterable[str] | None = None,
) -> list[str]:
    """Install imports referenced by ``py_code`` that are missing in ``venv_path``.

    Parameters
    ----------
    py_code:
        LLM-generated source. Markdown fences are tolerated.
    venv_path:
        Filesystem path of the virtualenv that will run the code.
    allow_install:
        Must be explicitly set to ``True``. If ``False`` (the default),
        the function does **not** install anything; it only lists what
        would have been installed. This guard is what makes the runner
        safe to call on adversarial input.
    allowed_packages:
        Optional iterable of distribution names that ``allow_install``
        is permitted to install. Anything outside the allow-list is
        skipped. Defaults to a small curated set
        (:data:`_DEFAULT_ALLOWED_PACKAGES`).

    Returns
    -------
    list[str]
        The package names that were installed (``allow_install=True``)
        or *would have been* installed (``allow_install=False``).
    """
    venv_dir = Path(venv_path)
    python_bin = get_python_bin(venv_dir)
    allow_set = (
        frozenset(allowed_packages)
        if allowed_packages is not None
        else _DEFAULT_ALLOWED_PACKAGES
    )

    modules = _extract_modules(extract_python_code(py_code))
    eligible: list[str] = []
    for module in modules:
        if not module or module == "__future__":
            continue
        if _module_available(python_bin, module):
            continue
        if not _VALID_DIST_NAME.match(module) or module not in allow_set:
            logger.info(
                "skipping install of %r (not on allow-list); pre-install it explicitly",
                module,
            )
            continue
        eligible.append(module)

    if not allow_install:
        if eligible:
            logger.info(
                "auto-install disabled; would install: %s. "
                "Call ensure_dependencies(..., allow_install=True) to enable.",
                eligible,
            )
        return eligible

    for module in eligible:
        logger.info("installing %s into %s", module, venv_dir)
        subprocess.run(
            [python_bin, "-m", "pip", "install", module],
            check=False,
            capture_output=True,
            text=True,
        )
    return eligible


def run_py_no_tool(
    py_code: str,
    venv_path: str | Path,
    libraries_dir: str | Path,
    collection: str,
    timeout: int = 60,
) -> dict[str, Any]:
    """Execute ``py_code`` in the collection's venv and return stdout + artifacts.

    Parameters
    ----------
    py_code:
        Source as produced by the LLM. Markdown fences are tolerated.
    venv_path:
        Filesystem path of the virtualenv to use.
    libraries_dir:
        Root directory holding all collection folders. The script is
        written and executed inside ``libraries_dir / collection``.
    collection:
        Collection name (sub-folder under ``libraries_dir``).
    timeout:
        Per-run wall-clock timeout in seconds.

    Returns
    -------
    dict
        ``{"output": str, "artifacts": list[dict]}``. ``output`` is
        prefixed with ``"=====EXECUTION SUCCEEDED====="`` on success or
        ``"error Execution failed:"`` on failure (the testing workflow
        looks for the literal token ``"error"`` to decide whether to
        retry).
    """
    py_code = extract_python_code(py_code)
    py_code = f"{_SYS_PATH_BOOTSTRAP}\n{_MATPLOTLIB_BOOTSTRAP}\n{py_code}"

    execution_dir = Path(libraries_dir) / collection
    execution_dir.mkdir(parents=True, exist_ok=True)
    existing = {f.name for f in execution_dir.glob("*") if f.is_file()}

    tmp_file: str | None = None
    artifacts: list[dict[str, Any]] = []
    venv_dir = Path(venv_path)
    python_bin = get_python_bin(venv_dir)

    try:
        with tempfile.NamedTemporaryFile(
            delete=False, mode="w", suffix=".py", prefix="runpy_",
            dir=str(execution_dir),
        ) as fh:
            fh.write(py_code)
            tmp_file = fh.name

        env = os.environ.copy()
        cwd = str(execution_dir.resolve())

        try:
            proc = subprocess.run(
                [python_bin, tmp_file],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                cwd=cwd,
            )
            ok = proc.returncode == 0
            output = proc.stdout + proc.stderr
        except Exception as exc:
            ok = False
            output = str(exc)

        for path in execution_dir.glob("*"):
            if not path.is_file() or path.name in existing:
                continue
            suffix = path.suffix.lower()
            if suffix not in _IMAGE_MEDIA_TYPES:
                continue
            try:
                artifacts.append(
                    {
                        "name": path.name,
                        "media_type": _IMAGE_MEDIA_TYPES[suffix],
                        "data": base64.b64encode(path.read_bytes()).decode("utf-8"),
                    }
                )
            except Exception as exc:
                artifacts.append(
                    {
                        "name": path.name,
                        "media_type": "application/octet-stream",
                        "data": base64.b64encode(str(exc).encode("utf-8")).decode("utf-8"),
                        "error": True,
                    }
                )
            finally:
                with contextlib.suppress(Exception):
                    path.unlink(missing_ok=True)

        prefix = "=====EXECUTION SUCCEEDED=====\n\n" if ok else "error Execution failed:\n\n"
        return {"output": prefix + output, "artifacts": artifacts}
    finally:
        if tmp_file and os.path.exists(tmp_file):
            os.unlink(tmp_file)
