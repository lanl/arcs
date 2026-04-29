"""Centralised prompt registry.

All prompts the workflows use live in :file:`prompts.json` next to this
module. Loading them through :func:`load_prompts` (which caches the parsed
JSON) keeps the on-disk file as the single source of truth and avoids
strewing prompt strings across the codebase.

Top-level keys in the JSON are categories (``Question``, ``Code``,
``Test``, ``General``); leaf values are prompt strings. The
:class:`PromptRegistry` typed wrapper is what every workflow accepts, so
swapping in an alternative set of prompts only requires constructing a
new ``PromptRegistry`` from a different file.
"""

from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any


class PromptRegistry:
    """Lazy, typed accessor over the prompt JSON.

    Examples
    --------
    >>> prompts = PromptRegistry.default()
    >>> prompts["Question"]["breakdown"]   # raw template string
    >>> prompts.section("Code")            # whole sub-dict
    """

    def __init__(self, data: dict[str, dict[str, str]]) -> None:
        self._data = data

    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def section(self, name: str) -> dict[str, str]:
        return self._data[name]

    @classmethod
    def from_file(cls, path: str | Path) -> PromptRegistry:
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def default(cls) -> PromptRegistry:
        return cls(_load_packaged_prompts())


@lru_cache(maxsize=1)
def _load_packaged_prompts() -> dict[str, dict[str, str]]:
    with resources.files("arcs.prompts").joinpath("prompts.json").open(
        "r", encoding="utf-8"
    ) as fh:
        return json.load(fh)


def load_prompts() -> dict[str, dict[str, str]]:
    """Return the parsed prompt JSON shipped with the package."""
    return _load_packaged_prompts()


__all__ = ["PromptRegistry", "load_prompts"]
