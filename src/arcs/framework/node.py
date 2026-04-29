"""Node types for the agentic graph engine.

* :class:`Node` wraps an LLM (local or remote) plus a system instruction.
  Optionally augmented with a function-calling adapter to invoke tools.
* :class:`FunctionNode` wraps a pure Python callable, used for
  deterministic steps (running generated code, parsing output, …).
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

from arcs.config import Settings


class Node:
    """An LLM-driven node with optional tool-calling support.

    Parameters
    ----------
    instructions:
        The system prompt prepended to every call.
    cot:
        Optional Chain-of-Thought exemplars, currently unused by the
        default invocation but kept so research code that supplies them
        keeps working.
    is_end_node:
        When True, the executor stops after this node returns.
    on_prem:
        When True, instantiate an on-prem transformer model via
        :class:`arcs.research.local_transformer.LLM`. Otherwise instantiate
        the OpenAI-compatible :class:`arcs.llm.LocalLLM`.
    outputs:
        Additional memory keys to mirror this node's output into.
    path:
        On-prem checkpoint path (only when ``on_prem=True``).
    model, temperature:
        Forwarded to the underlying LLM.
    """

    def __init__(
        self,
        instructions: str,
        cot: Any = None,
        is_end_node: bool = False,
        on_prem: bool = False,
        outputs: list[str] | None = None,
        path: str | None = None,
        model: str = "Meta-Llama-3.3-70B-Instruct",
        temperature: float = 0.1,
        llm: Any = None,
    ) -> None:
        self.on_prem = on_prem
        self.model = model
        self.temperature = temperature
        self.instructions = instructions
        self.cot = cot
        self.outputs = outputs or []
        self.is_end_node = is_end_node
        self.inputs: list[Any] = []
        self.tools: dict | None = None
        self.tool_caller = False
        # Caller-supplied LLM wins; otherwise fall back to env-driven build.
        self.llm = llm if llm is not None else self._init_model(path)
        if self.llm is None:
            raise RuntimeError(
                "Node requires an LLM. Pass `llm=` explicitly or configure one of: "
                "OPENAI_API_KEY (for the OpenAI provider), ARCS_LOCAL_BASE_URL "
                "(for the local provider), or set on_prem=True with a checkpoint path."
            )

    def _init_model(self, path: str | None):
        if self.on_prem:
            from arcs.research.local_transformer import LLM as LocalTransformer

            checkpoint = path or os.environ.get("ARCS_ONPREM_PATH", "")
            if not checkpoint:
                raise RuntimeError(
                    "on_prem=True requires either `path=` or ARCS_ONPREM_PATH to be set."
                )
            return LocalTransformer(checkpoint, temperature=self.temperature)
        try:
            settings = Settings.load()
        except Exception:
            return None
        if settings.local_base_url:
            from arcs.llm.local import LocalLLM

            return LocalLLM(
                url=settings.local_base_url,
                openai_api_key=settings.local_api_key,
                model=self.model,
                temperature=self.temperature,
                max_tokens=settings.local_max_tokens,
            )
        if not settings.openai_api_key:
            return None
        from arcs.llm.openai_chat import SimpleChatOpenAI

        return SimpleChatOpenAI(
            model=settings.openai_model,
            temperature=self.temperature,
            api_key=settings.openai_api_key,
        )

    def set_input_nodes(self, inputs: list[Any] | Any) -> None:
        self.inputs = inputs if isinstance(inputs, list) else [inputs]

    def attach_tools(self, tools: list) -> None:
        """Wrap the LLM so it can invoke ``tools`` via a JSON tool-calling loop."""
        from arcs.llm.local import LocalFunctionCaller

        self.llm = LocalFunctionCaller(tools=tools, model=self.model, temperature=self.temperature)
        self.tools = {getattr(t, "name", t.__class__.__name__): t for t in tools}
        self.tool_caller = True

    def generate(self, question: Any) -> Any:
        prompt = f"{self.instructions}{question}"
        if self.tool_caller:
            return self.llm.run(prompt) if hasattr(self.llm, "run") else self.llm.invoke(prompt)
        result = self.llm.invoke(prompt)
        return getattr(result, "content", result) if isinstance(result, AIMessage) else result


class FunctionNode:
    """A node that calls a plain Python function instead of an LLM."""

    __slots__ = ("function", "inputs", "is_end_node", "outputs")

    def __init__(
        self,
        function: Callable[..., Any],
        input_params: list[str] | None = None,
        is_end_node: bool = False,
        outputs: list[str] | None = None,
    ) -> None:
        self.function = function
        self.inputs = input_params or []
        self.is_end_node = is_end_node
        self.outputs = outputs or []

    def generate(self, inputs: list[Any]) -> Any:
        return self.function(*inputs)
