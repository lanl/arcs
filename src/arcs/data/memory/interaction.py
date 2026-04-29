"""Interaction-history memory hooks.

Reserved namespace for future per-conversation memory (storing prior
question / answer pairs, user feedback events, etc.). Implementations are
intentionally left as stubs so the public API can stabilise before the
storage backend is chosen.
"""

from __future__ import annotations


async def add_interaction(question: str, solution: str, description: str) -> None:
    """Persist a completed (question, solution, description) tuple."""
    # TODO: wire to a durable store (SQLite / Postgres / vector index).
    return None


async def add_event(feedback: str) -> None:
    """Persist a single user-feedback event during a run."""
    return None


async def create_connections() -> None:
    """Build relations between past interactions (graph DB hook)."""
    return None


async def prune_connections() -> None:
    """Apply retention policy across stored interactions."""
    return None
