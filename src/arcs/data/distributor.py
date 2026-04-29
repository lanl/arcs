"""High-level orchestrator for codebase metadata generation.

The :class:`DataDistributor` is what the FastAPI ``/api/upload`` endpoint
calls after extracting an uploaded ZIP. It composes:

1. :class:`~arcs.data.memory.CodeMetadataGenerator` to walk the folder
2. LLM-driven describers for files and folders
3. Optional ``requirements.txt`` synthesis from the imports

The shape (classmethod-driven singleton) is preserved from the original
backend so existing callers do not need to change.
"""

from __future__ import annotations

import logging

from langchain_core.language_models.base import BaseLanguageModel

from arcs.data.connectors.base import BaseConnector
from arcs.data.memory.world import (
    CodeMetadataGenerator,
    create_llm_file_describer,
    create_llm_folder_describer,
)

logger = logging.getLogger(__name__)


class DataDistributor:
    """Drive codebase metadata generation for a single library directory.

    The connector argument is a :class:`BaseConnector` *instance* — the
    distributor never calls anything on it directly, but stashing the
    reference keeps callers from passing two separate handles around.
    """

    connector: BaseConnector | None = None
    llm: BaseLanguageModel | None = None
    generator: CodeMetadataGenerator | None = None
    collection: str | None = None

    @classmethod
    def init(
        cls,
        llm: BaseLanguageModel,
        connector: BaseConnector,
        collection_path: str,
    ) -> None:
        cls.llm = llm
        cls.connector = connector
        cls.generator = CodeMetadataGenerator(collection_path)
        cls.collection = collection_path

    @classmethod
    def generate_proper_files(cls, generate_requirements: bool = False) -> None:
        if cls.generator is None or cls.llm is None:
            raise RuntimeError("DataDistributor.init() must be called first.")

        logger.info("Generating metadata for: %s", cls.collection)

        cls.generator.create_folder_metadata(create_llm_folder_describer(cls.llm))
        cls.generator.create_file_metadata(create_llm_file_describer(cls.llm))
        cls.generator.create_function_metadata(cls.llm, output_file="metadata.jsonl")

        if generate_requirements:
            cls.generator.create_requirements_file()
        logger.info("Metadata generation complete for: %s", cls.collection)
