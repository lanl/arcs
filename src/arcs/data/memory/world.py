"""Codebase metadata generation.

When a user uploads a ZIP of source code, ARCS walks it with this module
to produce three artefacts under the library directory:

* ``function_metadata.jsonl`` — one JSON object per function/class with
  description, parameters, return type, dependencies, etc. This is the
  file that gets indexed into the vector store.
* ``file_metadata.json`` — short LLM-written summaries per file.
* ``folder_metadata.json`` — short LLM-written summaries per folder.

It can also generate a ``requirements.txt`` for the uploaded code by
parsing imports and filtering out the standard library and local modules.

The metadata generator is intentionally tolerant — it skips files it
cannot parse and continues so a single bad file in a large codebase does
not abort the whole ingestion run.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import logging
import os
import re
from collections.abc import Callable
from pathlib import Path

import stdlib_list
from langchain_core.language_models.base import BaseLanguageModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, PromptTemplate
from tqdm import tqdm

logger = logging.getLogger(__name__)


class CodeMetadataGenerator:
    """Walk a folder and extract LLM-augmented metadata for every file.

    The class deliberately splits the three artefacts into separate
    methods so callers can re-run only the part they need (for example,
    re-describing folders without re-running expensive function
    extraction).
    """

    EXCLUDED_DIRS: set[str] = {
        ".venv", "venv", ".env", "env", "__pycache__", ".git",
        "node_modules", "build", "dist", ".tox", ".mypy_cache",
        ".pytest_cache", ".ruff_cache",
    }

    def __init__(self, folder_path: str | Path) -> None:
        folder = Path(folder_path)
        if not folder.is_dir():
            raise FileNotFoundError(f"Not a directory: {folder}")
        self.folder_path = str(folder)

    # -- Static helpers --------------------------------------------------

    @staticmethod
    def _detect_language(file_path: str) -> str | None:
        ext = os.path.splitext(file_path)[1].lower()
        return "python" if ext == ".py" else None

    @staticmethod
    def _resolve_imports(file_path: str) -> list[str]:
        try:
            abs_path = os.path.abspath(file_path)
            current_dir = os.path.dirname(abs_path)
            package_parts: list[str] = []
            while os.path.exists(os.path.join(current_dir, "__init__.py")):
                package_parts.insert(0, os.path.basename(current_dir))
                current_dir = os.path.dirname(current_dir)
            package = ".".join(package_parts) if package_parts else None

            tree = ast.parse(Path(file_path).read_text(encoding="utf-8"), filename=file_path)
            absolute: list[str] = []
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and package:
                    rel_name = "." * node.level + (node.module or "")
                    try:
                        abs_mod = importlib.util.resolve_name(rel_name, package)
                    except ImportError:
                        continue
                    for alias in node.names:
                        absolute.append(f"from {abs_mod} import {alias.name}")
            return absolute
        except Exception:
            return []

    @staticmethod
    def _extract_json_blocks(md: str) -> list:
        blocks = re.compile(r"```json\s*(.*?)\s*```", re.DOTALL).findall(md)
        out: list = []
        for block in blocks:
            try:
                out.append(json.loads(block))
            except json.JSONDecodeError:
                logger.warning("Could not parse JSON block.")
        return out

    # -- Function-level metadata ----------------------------------------

    def _extract_metadata_with_llm(
        self, llm: BaseLanguageModel, file_path: str, language: str
    ) -> list:
        try:
            content = Path(file_path).read_text(encoding="utf-8", errors="replace")
            imports = self._resolve_imports(file_path)
            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        "You are an expert code analyst. Extract structured metadata for every "
                        "function and class in the file. Respond ONLY with a list of JSON "
                        "objects inside a single ```json code block.",
                    ),
                    (
                        "user",
                        "Analyze the following {language} file. For each function or class, "
                        "produce a JSON object with these keys: 'file_path', 'function_name', "
                        "'description', 'input_parameters', 'output', 'dependencies', "
                        "'context', 'example_usage', 'references'. "
                        "Use these absolute imports for context: {imports}.\n\n"
                        "Code File Path: `{file_path}`\n"
                        "--- CODE START ---\n{code}\n--- CODE END ---",
                    ),
                ]
            )
            chain = prompt | llm | StrOutputParser()
            response = chain.invoke(
                {
                    "language": language,
                    "imports": imports,
                    "file_path": file_path,
                    "code": content,
                }
            )
            return self._extract_json_blocks(response)
        except Exception as exc:
            logger.error("Function metadata failed for %s: %s", file_path, exc)
            return []

    def create_function_metadata(
        self,
        llm: BaseLanguageModel,
        output_file: str = "metadata.jsonl",
    ) -> str:
        next_id = 0
        output_path = os.path.join(self.folder_path, output_file)

        all_files: list[str] = []
        for root, dirs, files in os.walk(self.folder_path):
            dirs[:] = [d for d in dirs if d not in self.EXCLUDED_DIRS]
            for filename in files:
                all_files.append(os.path.join(root, filename))

        with open(output_path, "w", encoding="utf-8") as out:
            for file_path in tqdm(all_files, desc="Extracting function metadata"):
                language = self._detect_language(file_path)
                if not language:
                    continue
                items = self._extract_metadata_with_llm(llm, file_path, language)
                if not items or not isinstance(items[0], list):
                    items = [items]
                for sublist in items:
                    if not isinstance(sublist, list):
                        sublist = [sublist]
                    for item in sublist:
                        if not isinstance(item, dict):
                            continue
                        item["id"] = next_id
                        item["language"] = language
                        item["file_path"] = file_path
                        out.write(json.dumps(item) + "\n")
                        next_id += 1
        return output_path

    # -- File / folder descriptions -------------------------------------

    def create_file_metadata(
        self, file_describer: Callable[[str], str], output_file: str = "file_metadata.json"
    ) -> str:
        result = {os.path.basename(self.folder_path): []}
        items = [
            f for f in os.listdir(self.folder_path)
            if os.path.isfile(os.path.join(self.folder_path, f))
        ]
        for name in tqdm(items, desc="Describing files"):
            path = os.path.join(self.folder_path, name)
            result[os.path.basename(self.folder_path)].append(
                {
                    "filename": name,
                    "description": file_describer(path),
                    "path": str(Path(path).resolve()),
                }
            )
        output_path = os.path.join(self.folder_path, output_file)
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=4)
        return output_path

    def create_folder_metadata(
        self, folder_describer: Callable[[str], str], output_file: str = "folder_metadata.json"
    ) -> str:
        result: list[dict] = []
        items = [
            d for d in os.listdir(self.folder_path)
            if os.path.isdir(os.path.join(self.folder_path, d)) and d not in self.EXCLUDED_DIRS
        ]
        for name in tqdm(items, desc="Describing folders"):
            path = os.path.join(self.folder_path, name)
            result.append(
                {
                    "folderName": name,
                    "description": folder_describer(path),
                    "path": str(Path(path).resolve()),
                }
            )
        output_path = os.path.join(self.folder_path, output_file)
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=4)
        return output_path

    def create_requirements_file(self, output_file: str = "requirements.txt") -> str:
        standard_libs = set(stdlib_list.stdlib_list())
        local_modules: set[str] = set()
        python_files: list[str] = []

        for root, dirs, files in os.walk(self.folder_path):
            dirs[:] = [d for d in dirs if d not in self.EXCLUDED_DIRS]
            if "__init__.py" in files:
                local_modules.add(os.path.basename(root))
            for f in files:
                if f.endswith(".py"):
                    local_modules.add(f[:-3])
                    python_files.append(os.path.join(root, f))

        all_imports: set[str] = set()
        for path in tqdm(python_files, desc="Collecting requirements"):
            try:
                tree = ast.parse(Path(path).read_text(encoding="utf-8", errors="ignore"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            all_imports.add(alias.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom):
                        if node.level > 0 or node.module is None:
                            continue
                        all_imports.add(node.module.split(".")[0])
            except (SyntaxError, ValueError) as exc:
                logger.debug("Skipping %s: %s", path, exc)

        external = all_imports - standard_libs - local_modules
        if "sklearn" in external:
            external.discard("sklearn")
            external.add("scikit-learn")

        output_path = os.path.join(self.folder_path, output_file)
        with open(output_path, "w", encoding="utf-8") as fh:
            for pkg in sorted(external):
                fh.write(pkg + "\n")
        return output_path


# -- Describer factories -------------------------------------------------


def create_llm_file_describer(llm: BaseLanguageModel) -> Callable[[str], str]:
    """Return a callable that summarises a single source file with the given LLM."""
    template = PromptTemplate.from_template(
        "You are an expert code analyst. Summarise the file's purpose, key components, "
        "and overall role within the project in one tight paragraph.\n\n"
        "File Path: {file_path}\n\n"
        "File Content:\n```\n{file_content}\n```\n\nDetailed Summary:"
    )
    chain = template | llm | StrOutputParser()

    def describe(file_path: str) -> str:
        try:
            content = Path(file_path).read_text(encoding="utf-8", errors="ignore")
            if len(content) > 100_000:
                return "File is too large to process for a summary."
            return chain.invoke({"file_path": file_path, "file_content": content}).strip()
        except Exception as exc:
            return f"Description could not be generated: {exc}"

    return describe


def create_llm_folder_describer(llm: BaseLanguageModel) -> Callable[[str], str]:
    """Return a callable that summarises a folder by listing its contents."""
    template = PromptTemplate.from_template(
        "You are an expert code repository analyst. Summarise the folder's responsibility "
        "and role in the project in one paragraph.\n\n"
        "Folder Path: {folder_path}\n\n"
        "Folder Contents:\n```\n{folder_contents}\n```\n\nDetailed Summary:"
    )
    chain = template | llm | StrOutputParser()

    def describe(folder_path: str) -> str:
        try:
            entries = [
                e for e in os.listdir(folder_path)
                if e not in CodeMetadataGenerator.EXCLUDED_DIRS
            ]
            if not entries:
                return "This folder is empty or contains only ignored items."
            listing = "\n".join(f"- {e}" for e in entries)
            return chain.invoke(
                {"folder_path": folder_path, "folder_contents": listing}
            ).strip()
        except Exception as exc:
            return f"Description could not be generated: {exc}"

    return describe
