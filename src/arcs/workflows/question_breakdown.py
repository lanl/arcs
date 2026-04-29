"""Workflow stage 1 — break a user question into actionable steps.

Pipeline (LangGraph):

::

    START -> vector -> selection -> classify -> breakdown -> END

* ``vector`` retrieves the top-N most similar functions from the configured
  connector and stores them in state.
* ``selection`` runs a small worker pool that asks the LLM to discard
  functions that are not actually relevant to the query.
* ``classify`` labels the query as ``simple`` / ``complicated`` /
  ``complex`` to bound the number of downstream steps.
* ``breakdown`` produces the per-function step list, parsed from
  ``!...!`` delimiters in the LLM response.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Annotated, Any

from langchain_core.language_models.base import BaseLanguageModel
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from arcs.data.connectors.base import BaseConnector
from arcs.messaging.event_stream import EventStream, message_stream
from arcs.prompts import PromptRegistry
from arcs.workflows.agentic_selection import AutomatedThreading

logger = logging.getLogger(__name__)


class _State(TypedDict):
    History: Annotated[list[str], add_messages]
    Query: str
    Steps: list[str]
    Vector: list[dict]
    SelectedFuncs: list[dict]
    reiterations: int
    Classification: str


class QuestionBreakdown:
    """Build and run the breakdown LangGraph for a single query."""

    def __init__(
        self,
        reiterations: int,
        llm: BaseLanguageModel,
        connector: BaseConnector,
        prompts: PromptRegistry | None = None,
        event_stream: EventStream | None = None,
    ) -> None:
        self.connector = connector
        self.retries = reiterations
        self.llm = llm
        self.prompts = prompts or PromptRegistry.default()
        self.events = event_stream or message_stream
        self._question = self.prompts.section("Question")
        self._general = self.prompts.section("General")
        self.graph = StateGraph(_State)
        self._build_graph()

    # -- Graph nodes -----------------------------------------------------

    async def _vector_search(self, state: _State) -> _State:
        try:
            await self.events.publish(
                {"input": "Retrieving relevant information", "id": 0}, types="THINKING"
            )
            results: dict = self.connector.vector_search(query=state["Query"], n_results=3)
            documents = results.get("documents") or [[]]
            transformed = []
            for raw in documents[0]:
                try:
                    transformed.append(json.loads(raw))
                except (TypeError, json.JSONDecodeError):
                    transformed.append(raw)
            state["Vector"] = transformed
            state["History"].append(str(transformed))
        except Exception as exc:
            logger.error("vector search failed: %s", exc)
            state["Vector"] = []
        return state

    async def _selecting_relevant_functions(self, state: _State) -> _State:
        async def choose(items: list) -> list:
            if isinstance(items, dict):
                items = [items]
            elif not isinstance(items, list):
                items = list(items) if items else []
            try:
                prompt = (
                    f"/{self._general['relevantFunc']}/, "
                    f"{state['Query']}{items}"
                )
                response = self.llm.invoke(prompt)
                ids = json.loads(response).get("ids", [])
                return [d for d in items if isinstance(d, dict) and d.get("id") in ids]
            except Exception as exc:
                logger.warning("selection chunk failed: %s", exc)
                return []

        def criterion(items: list) -> bool:
            try:
                prompt = (
                    f"{self._question['criteria'] if 'criteria' in self._question else self._general['criteria']},"
                    f"{state['Query']} {items} "
                )
                return "yes" in self.llm.invoke(prompt).lower()
            except Exception:
                return False

        if not state["Vector"]:
            state["SelectedFuncs"] = []
            return state

        item_size = max(1, 5 % max(1, len(state["Vector"])) or 1)
        pool = AutomatedThreading(
            inputs=state["Vector"],
            workers=5,
            item_size=item_size,
            output_size=len(state["Vector"]),
            desired_function=choose,
            criteria=criterion,
        )
        await pool.start()
        results = pool.get_output_list()
        state["SelectedFuncs"] = results
        await self.events.publish(
            {"input": f"Retrieved info: {results}", "id": 0}, types="THINKING"
        )
        state["History"].append(str(results))
        return state

    async def classify(self, state: _State) -> _State:
        prompt = (
            f"{self._question['classify']} "
            f"query: {state['Query']}, relevant: {state['SelectedFuncs']}"
        )
        result = self.llm.invoke(prompt)
        state["Classification"] = result
        await self.events.publish(
            {"input": f"Classified as {result}", "id": 0}, types="THINKING"
        )
        state["History"].append(result)
        return state

    def break_down(self, state: _State) -> _State:
        prompt = (
            f"{self._question['breakdown']}, "
            f"query: {state['Query']}, "
            f"relevant: {state['SelectedFuncs']}, "
            f"\nClassification rec: {state['Classification']}"
        )
        result = self.llm.invoke(prompt)
        steps = [s for s in re.findall(r"!([^!]*)!", result) if s]
        state["Steps"] = steps
        state["History"].append(str(steps))
        return state

    # -- Graph wiring ----------------------------------------------------

    def _build_graph(self) -> None:
        self.graph.add_node("vector", self._vector_search)
        self.graph.add_node("selection", self._selecting_relevant_functions)
        self.graph.add_node("classify", self.classify)
        self.graph.add_node("breakdown", self.break_down)

        self.graph.add_edge(START, "vector")
        self.graph.add_edge("vector", "selection")
        self.graph.add_edge("selection", "classify")
        self.graph.add_edge("classify", "breakdown")
        self.graph.add_edge("breakdown", END)

    async def start(self, query: str) -> dict[str, Any]:
        """Run the breakdown pipeline and return the final state.

        The graph is retained for compatibility/documentation, but the
        public runner executes the nodes explicitly. This avoids
        version-specific LangGraph cleanup behaviour that can leave
        pending tasks after a successful run.
        """
        state: _State = {
            "History": [],
            "Query": query,
            "reiterations": 0,
            "Vector": [],
            "SelectedFuncs": [],
            "Steps": [],
            "Classification": "",
        }
        state = await self._vector_search(state)
        state = await self._selecting_relevant_functions(state)
        state = await self.classify(state)
        state = self.break_down(state)
        return state
