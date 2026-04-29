"""The graph executor — :class:`AgenticSystem`.

Reasoning starts at :attr:`AgenticSystem.starting_node`. The executor:

1. Resolves each declared input by either reading a memory entry or
   recursively running the upstream node that produces it.
2. Calls the current node's ``generate``.
3. Stores the answer in memory under the node's name (and any extra
   ``outputs`` keys).
4. Walks outgoing edges, picking one based on the edge's condition.

The executor logs every step to ``runs_practice.txt`` so research runs
remain auditable. Disable that by overriding :meth:`log_node_io` in a
subclass.
"""

from __future__ import annotations

import datetime
import logging
import textwrap
from typing import Any

from langchain_core.messages import AIMessage

from arcs.framework.edge import Edge
from arcs.framework.node import FunctionNode, Node

logger = logging.getLogger(__name__)


class AgenticSystem:
    """Directed graph of LLM and function nodes."""

    LOG_PATH = "runs_practice.txt"

    def __init__(self) -> None:
        self.graph: dict[str, list[Edge]] = {}
        self.nodes: dict[str, Node | FunctionNode] = {}
        self.memory: dict[str, Any] = {}
        self.starting_node: str | None = None

    # -- construction ---------------------------------------------------

    def add_to_memory(self, name: str, base: Any = "") -> None:
        self.memory[name] = base

    def add_node(
        self,
        instructions: str,
        cot: Any,
        name: str,
        tool_caller: bool = False,
        tools: list | None = None,
        input_nodes: list | Any | None = None,
        is_end_node: bool = False,
        on_prem: bool = False,
        outputs: list[str] | None = None,
        model: str = "Meta-Llama-3.3-70B-Instruct",
        temperature: float = 0.1,
        llm: Any = None,
    ) -> None:
        node = Node(
            instructions=instructions,
            cot=cot,
            is_end_node=is_end_node,
            on_prem=on_prem,
            outputs=outputs,
            model=model,
            temperature=temperature,
            llm=llm,
        )
        if input_nodes:
            node.set_input_nodes(input_nodes)
        if tool_caller and tools:
            node.attach_tools(tools)
        self.nodes[name] = node
        self.memory[name] = ""

    def add_function_node(
        self,
        name: str,
        function,
        input_params: list[str] | None = None,
        is_end_node: bool = False,
        outputs: list[str] | None = None,
    ) -> None:
        self.nodes[name] = FunctionNode(
            function=function,
            input_params=input_params,
            is_end_node=is_end_node,
            outputs=outputs,
        )
        self.memory[name] = ""

    def define_start(self, name: str) -> None:
        self.starting_node = name

    def add_edge(self, source: str, target: str, repeating: bool = False) -> None:
        self.graph.setdefault(source, []).append(
            Edge(condition=None, true_node=target, false_node=None, repeating=repeating)
        )

    def add_conditional_edge(
        self,
        source: str,
        true_node: str,
        false_node: str,
        condition,
        repeating: bool = False,
    ) -> None:
        self.graph.setdefault(source, []).append(
            Edge(condition=condition, true_node=true_node, false_node=false_node, repeating=repeating)
        )

    # -- execution ------------------------------------------------------

    def generate_answer(
        self,
        question: Any,
        node: str | None = None,
        visited_edges: set[tuple[str, str]] | None = None,
        starting: bool = False,
    ) -> Any:
        if visited_edges is None:
            visited_edges = set()

        if node is None and starting:
            node = self.starting_node
            self.memory["question"] = question

        if node is None or node not in self.nodes:
            raise ValueError(f"Node {node!r} not found in the system.")

        current = self.nodes[node]
        labeled_inputs: list[str] = []
        function_inputs: list[Any] = []

        if current.inputs:
            for item in current.inputs:
                if isinstance(item, tuple) and len(item) == 2:
                    label, source = item
                else:
                    label = source = item
                if str(source).lower() == "memory":
                    value: Any = self.memory
                elif str(source).lower() == "all":
                    value = "\n".join(f"{k}: {v}" for k, v in self.memory.items())
                else:
                    if not self.memory.get(source):
                        self.generate_answer(
                            self.memory.get("question", ""),
                            node=source,
                            visited_edges=visited_edges,
                        )
                    value = self.memory.get(source, "")
                if isinstance(value, AIMessage):
                    value = value.content
                function_inputs.append(value)
                labeled_inputs.append(f"{label}:\n{value}")

            if isinstance(current, FunctionNode):
                answer = current.generate(function_inputs)
            else:
                answer = current.generate("\n\n".join(labeled_inputs))
        else:
            answer = current.generate(question)

        if isinstance(answer, AIMessage):
            answer = answer.content
        self.memory[node] = answer
        for key in current.outputs:
            self.memory[key] = answer

        self.log_node_io(node, labeled_inputs or question, answer)

        if current.is_end_node:
            return self.memory.get(node, "")

        for edge in self.graph.get(node, []):
            if edge.condition is not None:
                next_node = edge.true_node if edge.condition(answer, self.memory) else edge.false_node
            else:
                next_node = edge.true_node
            if not next_node:
                continue
            edge_id = (node, next_node)
            if edge_id in visited_edges and not edge.repeating:
                continue
            if not edge.repeating:
                visited_edges.add(edge_id)
            return self.generate_answer(
                self.memory[node], node=next_node, visited_edges=visited_edges
            )

        return self.memory[node]

    # -- logging --------------------------------------------------------

    def log_node_io(self, node_name: str, input_data: Any, output_data: Any) -> None:
        timestamp = datetime.datetime.now().isoformat()
        sep = "=" * 50
        log = "\n".join(
            [
                sep,
                f"Timestamp: {timestamp}",
                f"Node: {node_name}",
                "-" * 50,
                "Input:",
                textwrap.fill(str(input_data), width=80),
                "-" * 50,
                "Output:",
                textwrap.fill(str(output_data), width=80),
                sep + "\n",
            ]
        )
        try:
            with open(self.LOG_PATH, "a") as fh:
                fh.write(log + "\n")
        except OSError as exc:
            logger.debug("Could not write run log: %s", exc)
