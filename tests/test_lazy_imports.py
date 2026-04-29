"""The package core must import without the heavy extras installed.

We can't actually uninstall LangChain in CI, but we can prove that the
top-level imports resolve without *referencing* anything in the heavy
import paths. We block the relevant module names with a meta finder and
re-import the package — anything that fires the block is a leak.

Invariants checked here:

* ``import arcs`` does not import ``langchain_core`` / ``langgraph`` /
  ``stdlib_list`` / ``tqdm`` / ``chromadb`` / ``sentence_transformers``.
* ``from arcs.data import BaseConnector`` works on a bare-bones core.
* Touching ``arcs.ARCs`` or ``arcs.data.CodeMetadataGenerator``
  triggers the lazy loader (and is allowed to import heavy modules
  when the extra is installed).
"""

from __future__ import annotations

import importlib
import sys
from contextlib import contextmanager

HEAVY_MODULES = (
    "langchain",
    "langchain_core",
    "langchain_openai",
    "langgraph",
    "stdlib_list",
    "tqdm",
    "chromadb",
    "sentence_transformers",
)


@contextmanager
def _block(modules: tuple[str, ...]):
    """Pretend the listed modules (and their submodules) are not installed."""

    class _Blocker:
        def find_spec(self, name, path=None, target=None):
            if name in modules or any(name.startswith(m + ".") for m in modules):
                raise ImportError(f"blocked for test: {name}")
            return None

    blocker = _Blocker()
    sys.meta_path.insert(0, blocker)
    saved = {name: sys.modules.pop(name) for name in list(sys.modules) if name.startswith(modules)}
    arcs_saved = {name: sys.modules.pop(name) for name in list(sys.modules) if name.startswith("arcs")}
    try:
        yield
    finally:
        sys.meta_path.remove(blocker)
        sys.modules.update(saved)
        sys.modules.update(arcs_saved)


def test_arcs_imports_with_heavy_modules_blocked() -> None:
    with _block(HEAVY_MODULES):
        importlib.import_module("arcs")
        for mod in HEAVY_MODULES:
            assert mod not in sys.modules, f"leaked import: {mod}"


def test_data_base_imports_with_heavy_modules_blocked() -> None:
    with _block(HEAVY_MODULES):
        mod = importlib.import_module("arcs.data")
        assert hasattr(mod, "BaseConnector")
        assert hasattr(mod, "InMemoryStore")
        # And nothing pulled in the ingest / chroma layers.
        for name in HEAVY_MODULES:
            assert name not in sys.modules


def test_cli_version_imports_with_heavy_modules_blocked() -> None:
    with _block(HEAVY_MODULES):
        mod = importlib.import_module("arcs.cli")
        assert mod.main(["version"]) == 0
        for name in HEAVY_MODULES:
            assert name not in sys.modules


def test_attribute_access_loads_orchestrator() -> None:
    for name in list(sys.modules):
        if name.startswith("arcs"):
            sys.modules.pop(name, None)
    arcs_pkg = importlib.import_module("arcs")
    cls = arcs_pkg.ARCs  # noqa: F841 — triggers the lazy loader
    assert "arcs.core.orchestrator" in sys.modules
