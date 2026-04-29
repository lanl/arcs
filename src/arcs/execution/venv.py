"""Virtual-environment lifecycle helpers.

Each ARCS run executes generated code inside a per-collection venv to
keep dependencies of one library from leaking into another. This module
provides ``create_venv`` and ``install_into_venv`` — small, robust
wrappers over the stdlib ``venv`` module and ``pip``.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import venv
from pathlib import Path

logger = logging.getLogger(__name__)


def get_python_bin(venv_dir: Path) -> str:
    """Return the absolute path to the Python interpreter inside ``venv_dir``."""
    if os.name == "nt":
        return str(venv_dir / "Scripts" / "python.exe")
    return str(venv_dir / "bin" / "python")


def create_venv(path: Path, with_pip: bool = True) -> None:
    """Create or repair a virtual environment at ``path``.

    If a partial venv already exists (e.g. an interrupted prior run
    that left a directory but no working interpreter), it is rebuilt.

    If ``with_pip=True`` and ``ensurepip`` fails (a known issue on some
    conda Pythons), we fall back to a pip-less venv. The runner only
    needs a working interpreter; ``ensure_dependencies`` is opt-in and
    can install pip itself later if the user enables it.
    """
    python_bin = get_python_bin(path)
    if path.exists():
        if Path(python_bin).exists():
            logger.info("Virtualenv already exists at %s", path)
            return
        logger.warning("Found incomplete venv at %s, rebuilding", path)
        shutil.rmtree(path)

    logger.info("Creating venv at %s (pip=%s)", path, with_pip)
    try:
        venv.EnvBuilder(with_pip=with_pip).create(path)
        return
    except subprocess.CalledProcessError as exc:
        if not with_pip:
            raise
        logger.warning(
            "ensurepip failed for venv at %s (%s); falling back to pip-less venv. "
            "Pre-install dependencies in this interpreter if needed.",
            path,
            exc,
        )
        if path.exists():
            shutil.rmtree(path)
        venv.EnvBuilder(with_pip=False).create(path)


def install_into_venv(venv_dir: Path, reqs: Path | None = None) -> None:
    """Install ``reqs`` (a requirements.txt) into ``venv_dir`` if it exists."""
    python_exe = venv_dir / "bin" / "python"
    if not python_exe.exists():
        raise FileNotFoundError(f"No venv at {venv_dir}")
    if reqs is None or not reqs.exists():
        logger.info("No requirements file to install (reqs=%s)", reqs)
        return
    logger.info("Installing %s into %s", reqs.name, venv_dir)
    subprocess.check_call(
        [str(python_exe), "-m", "pip", "install", "-r", str(reqs)]
    )
