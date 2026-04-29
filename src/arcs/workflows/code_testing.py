"""Workflow stage 3 — generate tests, execute them, refine on failure.

Pipeline (LangGraph):

::

    START -> generate -> execute -+--> align -> END
                            ^     |
                            |     +--> search -> regenerate -> execute  (error path)

* ``generate`` writes a self-contained test script next to the candidate
  code using the ``Test.generate`` prompt.
* ``execute`` runs the script in the sandbox via
  :func:`arcs.execution.run_py_no_tool`. The output and any captured
  artifacts (matplotlib figures) get stored in the state.
* ``search`` (only on errors) asks the LLM to name the offending
  functions and looks them up in the connector for context.
* ``regenerate`` plans and applies a fix, optionally pausing for user
  feedback when ``toggled=True``.
* ``align`` is a final pass that re-aligns the code with the user query.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Annotated, Any

from langchain_core.language_models.base import BaseLanguageModel
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from arcs.core.config import Message
from arcs.data.connectors.base import BaseConnector
from arcs.execution.python_runner import ensure_dependencies, run_py_no_tool
from arcs.messaging.event_stream import EventStream, message_stream
from arcs.prompts import PromptRegistry

logger = logging.getLogger(__name__)


class _State(TypedDict):
    History: Annotated[list[str], add_messages]
    Query: str
    Search: str
    Code: str
    RefinedCode: str
    Execution: str
    Reiterations: int
    Artifacts: list[dict]


class CodeTesting:
    """Test-and-refine LangGraph wrapping :func:`run_py_no_tool`."""

    def __init__(
        self,
        reiterations: int,
        venv: str,
        llm: BaseLanguageModel,
        connector: BaseConnector,
        toggled: bool,
        timeout: float,
        collection: str,
        libraries_dir: str,
        prompts: PromptRegistry | None = None,
        event_stream: EventStream | None = None,
        allow_install: bool = False,
        allowed_packages: list[str] | None = None,
    ) -> None:
        self.venv = venv
        self.timeout = timeout
        self.connector = connector
        self.retries = reiterations
        self.llm = llm
        self.collection = collection
        self.libraries_dir = libraries_dir
        self.toggled = toggled
        self.allow_install = allow_install
        self.allowed_packages = allowed_packages
        self.prompts = prompts or PromptRegistry.default()
        self.events = event_stream or message_stream
        self._test = self.prompts.section("Test")
        self._general = self.prompts.section("General")
        self.graph = StateGraph(_State)
        self._build_graph()

    # -- Nodes -----------------------------------------------------------

    async def align(self, state: _State) -> _State:
        await self.events.publish(
            {"input": "Aligning code to purpose", "id": 2}, types="THINKING"
        )
        prompt = (
            f"{self._general['align']}\n\nCode: {state['RefinedCode']}\n\n"
            f"Goal: {state['Query']}"
        )
        final = self.llm.invoke(prompt)
        state["RefinedCode"] = final
        state["History"].append(final)
        return state

    def search(self, state: _State) -> _State:
        prompt = (
            "Your role is to extract the names of functions that could be causing "
            "errors and separate them with two ! characters.\n"
            "Example:\n!RESCALk!\n!run!\n\n"
            f"Error: {state['Execution']}\n\nCode: {state['Code']}"
        )
        result = self.llm.invoke(prompt)
        parsed = re.findall(r"!([^!]*)!", result)
        try:
            search_results = self.connector.search(parsed)
        except Exception as exc:
            logger.warning("connector.search failed: %s", exc)
            search_results = []
        state["Reiterations"] += 1
        state["Search"] = str(search_results)
        return state

    async def generate_tests(self, state: _State) -> _State:
        await self.events.publish(
            {"input": "Generating tests", "id": 2}, types="THINKING"
        )
        prompt = f"{self._test['generate']},\nCode: {state['Code']}"
        tests = self.llm.invoke(prompt)
        state["RefinedCode"] = tests
        state["History"].append(tests)
        return state

    async def execute_tests(self, state: _State) -> _State:
        await self.events.publish(
            {"input": "Executing tests", "id": 2}, types="THINKING"
        )
        ensure_dependencies(
            state["RefinedCode"],
            self.venv,
            allow_install=self.allow_install,
            allowed_packages=self.allowed_packages,
        )
        results = run_py_no_tool(
            state["RefinedCode"],
            venv_path=self.venv,
            libraries_dir=self.libraries_dir,
            collection=self.collection,
        )
        state["History"].append(results["output"])
        state["Execution"] = results["output"]
        state["Artifacts"] = results.get("artifacts", [])
        return state

    async def regenerate(self, state: _State) -> _State:
        feedback = ""
        if self.toggled:
            output = Message(
                id=2,
                input=f"Code: {state['RefinedCode']}\nError: {state['Execution']}",
                history=[],
                iterations=0,
                time=0,
                tokens_generated=0,
            )
            await self.events.publish(output.model_dump(), "out", types="USER_INPUT_REQUEST")
            await asyncio.sleep(self.timeout)
            user_response = await self.events.pull("in")
            if user_response and isinstance(user_response, dict):
                feedback = user_response.get("payload", {}).get("input", "")

        plan_prompt = (
            f"{self._test['plan']},\nCode: {state['RefinedCode']},\n"
            f"Error: {state['Execution']}\nUser-suggested fix: {feedback}"
        )
        plan = self.llm.invoke(plan_prompt)
        fix_prompt = (
            f"{self._test['fix']}\nCode: {state['RefinedCode']}\n"
            f"Plan: {plan}\nError: {state['Execution']}"
        )
        new_code = self.llm.invoke(fix_prompt)
        state["History"].extend([plan, new_code])
        state["RefinedCode"] = new_code
        return state

    def determine_router(self, state: _State) -> str:
        if "error" in state["Execution"].lower() and state["Reiterations"] <= self.retries:
            return "search"
        return "align"

    # -- Wiring ----------------------------------------------------------

    def _build_graph(self) -> None:
        self.graph.add_node("generate", self.generate_tests)
        self.graph.add_node("execute", self.execute_tests)
        self.graph.add_node("regenerate", self.regenerate)
        self.graph.add_node("search", self.search)
        self.graph.add_node("align", self.align)

        self.graph.add_edge(START, "generate")
        self.graph.add_edge("generate", "execute")
        self.graph.add_conditional_edges("execute", self.determine_router)
        self.graph.add_edge("search", "regenerate")
        self.graph.add_edge("regenerate", "execute")
        self.graph.add_edge("align", END)

    async def start(self, query: str, code: str) -> dict[str, Any]:
        """Run test generation, execution, repair loops, and alignment."""
        state: _State = {
            "History": [],
            "Query": query,
            "Search": "",
            "Code": code,
            "RefinedCode": "",
            "Execution": "",
            "Reiterations": 0,
            "Artifacts": [],
        }
        state = await self.generate_tests(state)
        state = await self.execute_tests(state)
        while self.determine_router(state) == "search":
            state = self.search(state)
            state = await self.regenerate(state)
            state = await self.execute_tests(state)
        state = await self.align(state)
        return state
