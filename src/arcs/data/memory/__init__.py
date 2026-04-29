"""Codebase memory: structured metadata + conversational memory store.

Only the conversational-memory pieces (which depend solely on the
standard library) are imported eagerly. The codebase metadata generator
and its describer factories pull in ``tqdm`` and ``stdlib_list`` (the
``ingest`` extra) and are loaded lazily so the ``arcs.data`` import
graph stays light on the core install.
"""

from arcs.data.memory.store import InMemoryStore, Interaction, MemoryConnector


def __getattr__(name: str):
    if name == "CodeMetadataGenerator":
        from arcs.data.memory.world import CodeMetadataGenerator

        return CodeMetadataGenerator
    if name == "create_llm_file_describer":
        from arcs.data.memory.world import create_llm_file_describer

        return create_llm_file_describer
    if name == "create_llm_folder_describer":
        from arcs.data.memory.world import create_llm_folder_describer

        return create_llm_folder_describer
    raise AttributeError(f"module 'arcs.data.memory' has no attribute {name!r}")


__all__ = [
    "CodeMetadataGenerator",
    "InMemoryStore",
    "Interaction",
    "MemoryConnector",
    "create_llm_file_describer",
    "create_llm_folder_describer",
]
