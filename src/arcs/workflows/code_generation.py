"""Workflow stage 2 — generate code, one breakdown step at a time.

Pipeline (LangGraph):

::

    START -> vector -> selection -> generate -> updater -+--> align -> END
                                       ^                 |
                                       +-----------------+   (more steps remain)

For each step the ``generate`` node alternates *plan → code → check* until
the LLM's self-check returns ``"1"`` or ``reiterations`` is exhausted.
The final ``align`` pass takes the cumulative code and rewrites it
against the original user query, smoothing over any drift accrued during
per-step generation.
"""

from __future__ import annotations

import json
import logging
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
    Step: int
    Vector: list[object]
    SelectedFuncs: list[object]
    Regenerate: str
    CodingStep: str
    GeneratedCode: str
    FinalCode: str
    Agentic: list[list[str]]


class CodeGeneration:
    """Build and run the code-generation LangGraph for a list of steps."""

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
        self._code = self.prompts.section("Code")
        self._general = self.prompts.section("General")
        self.graph = StateGraph(_State)
        self._build_graph()

    # -- Nodes -----------------------------------------------------------

    async def _vector_search(self, state: _State) -> _State:
        try:
            await self.events.publish(
                {"input": "Starting vector search", "id": 1}, types="THINKING"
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
        await self.events.publish(
            {"input": "Choosing the most relevant functions", "id": 1}, types="THINKING"
        )

        async def choose(items: list) -> list:
            # ``automated_threading`` may pass a single record when
            # ``item_size == 1`` — normalise so the rest of the
            # function always sees a list of dicts.
            if isinstance(items, dict):
                items = [items]
            elif not isinstance(items, list):
                items = list(items) if items else []
            try:
                prompt = f"/{self._general['relevantFunc']}/, {state['Query']}{items}"
                response = self.llm.invoke(prompt)
                ids = json.loads(response).get("ids", [])
                return [d for d in items if isinstance(d, dict) and d.get("id") in ids]
            except Exception as exc:
                logger.warning("selection chunk failed: %s", exc)
                return []

        def criterion(items: list) -> bool:
            try:
                prompt = f"{self._general['criteria']},{state['Query']} {items} "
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
        state["SelectedFuncs"] = pool.get_output_list()
        state["History"].append(str(state["SelectedFuncs"]))
        return state

    async def generate(self, state: _State) -> _State:
        await self.events.publish(
            {"input": "Generating one step of the code", "id": 1}, types="THINKING"
        )

        history: list[str] = []
        check_result = "0"
        attempts = 0
        code_result = state.get("GeneratedCode", "")

        while attempts < self.retries and "1" not in check_result:
            step = state["Steps"][state["Step"]]
            plan = self.llm.invoke(
                f"{self._code['planning']}\n\nThe instructions/steps:\n{step}\n\n"
                f"Relevant functions: {state['SelectedFuncs']}"
            )
            generate_prompt = (
                f"{self._code['generate']}\n\nPlan: {plan}\n\n"
                f"Current code: {code_result}\n\nCurrent step: {step}"
            )
            code_result = self.llm.invoke(generate_prompt)
            check_prompt = (
                f"{self._code['checking']},\nCode:\n{code_result}\n"
                f"Current step: {step}"
            )
            check_result = self.llm.invoke(check_prompt)
            history.extend([code_result, check_result])
            attempts += 1

        await self.events.publish(
            {"input": f"Generated code at step {state['Step']}: {code_result}", "id": 1},
            types="THINKING",
        )
        state["GeneratedCode"] = code_result
        state["Agentic"].append(history)
        return state

    def reset_router(self, state: _State) -> str:
        # ``updater`` already incremented ``Step`` to point at the next
        # iteration. If more steps remain, loop back to ``generate``
        # (with the previous code carried forward). Otherwise fall
        # through to ``align``.
        if state["Step"] < len(state["Steps"]):
            return "generate"
        return "align"

    async def update(self, state: _State) -> _State:
        await self.events.publish(
            {"input": "Moving on to the next step", "id": 1}, types="THINKING"
        )
        state["Step"] += 1
        state["Vector"] = []
        return state

    async def align(self, state: _State) -> _State:
        await self.events.publish(
            {"input": "Final alignment pass", "id": 1}, types="THINKING"
        )
        prompt = (
            f"{self._general['align']}\nCode: {state['GeneratedCode']}\n"
            f"Instruction: {state['Query']}"
        )
        aligned = self.llm.invoke(prompt) or ""
        # Guard against models that return an empty alignment — fall
        # back to the last successful generation rather than silently
        # producing a blank ``FinalCode``.
        state["FinalCode"] = aligned.strip() or state.get("GeneratedCode", "")
        return state

    # -- Wiring ----------------------------------------------------------

    def _build_graph(self) -> None:
        self.graph.add_node("vector", self._vector_search)
        self.graph.add_node("selection", self._selecting_relevant_functions)
        self.graph.add_node("generate", self.generate)
        self.graph.add_node("align", self.align)
        self.graph.add_node("updater", self.update)

        self.graph.add_edge(START, "vector")
        self.graph.add_edge("vector", "selection")
        self.graph.add_edge("selection", "generate")
        self.graph.add_edge("generate", "updater")
        # Use an explicit ``path_map`` so the conditional router cannot
        # silently terminate the graph if a future refactor changes the
        # router's return values.
        self.graph.add_conditional_edges(
            "updater",
            self.reset_router,
            {"generate": "generate", "align": "align"},
        )
        self.graph.add_edge("align", END)

    async def start(self, query: str, steps: list[str]) -> dict[str, Any]:
        """Run code generation for ``steps`` and return the final state.

        The class still builds a LangGraph for compatibility with the
        original architecture, but the public runner executes the same
        nodes procedurally. LangGraph's conditional-cycle semantics have
        changed across versions; in some environments the cycle
        ``generate -> updater -> align`` selected ``align`` but never
        entered that node. The explicit runner below is deterministic
        and mirrors the intended state transitions exactly.
        """
        state: _State = {
            "Query": query,
            "Agentic": [],
            "CodingStep": "",
            "FinalCode": "",
            "GeneratedCode": "",
            "History": [],
            "Regenerate": "",
            "SelectedFuncs": [],
            "Step": 0,
            "Steps": steps or [query],
            "Vector": [],
        }

        state = await self._vector_search(state)
        state = await self._selecting_relevant_functions(state)
        while state["Step"] < len(state["Steps"]):
            state = await self.generate(state)
            if state["Step"] + 1 >= len(state["Steps"]):
                break
            state = await self.update(state)
        state = await self.align(state)
        return state
