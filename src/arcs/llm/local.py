"""LangChain-compatible chat client backed by an OpenAI-compatible HTTP API.

This wrapper exists because many on-prem and gateway deployments
(SambaNova Cloud via LiteLLM, vLLM, Together, llama.cpp's server, etc.)
speak the OpenAI Chat Completions protocol but live behind a custom
``base_url`` and don't quite fit ``langchain_openai.ChatOpenAI``'s
expectations. ``LocalLLM`` keeps the LangChain interface (so it slots into
LangGraph, LCEL pipelines, agents, etc.) while delegating the actual call
to the official ``openai`` SDK.

The :class:`LocalFunctionCaller` companion implements a minimal
JSON-driven tool-calling loop on top of :class:`LocalLLM` for models that
do not natively expose function calling.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)
from langchain_core.output_parsers import StrOutputParser
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import StructuredTool, Tool
from openai import OpenAI
from pydantic import Field, PrivateAttr, SecretStr

logger = logging.getLogger(__name__)


class LocalLLM(BaseChatModel):
    """Chat model that proxies to an OpenAI-compatible endpoint.

    Parameters
    ----------
    model:
        The model identifier as understood by the upstream gateway (e.g.
        ``"sambanova/Meta-Llama-3.3-70B-Instruct"`` for LiteLLM).
    openai_api_key:
        Bearer token for the gateway. Treated as a secret when serialised.
    url:
        The ``base_url`` of the OpenAI-compatible endpoint.
    temperature, top_p, max_tokens, streaming, additional_kwargs:
        Standard sampling controls forwarded to the SDK call.
    """

    model: str = Field(default="gpt-4o-mini", description="Upstream model identifier.")
    openai_api_key: SecretStr | None = Field(default=None, description="Bearer token.")
    temperature: float = Field(default=0.2)
    top_p: float | None = Field(default=None)
    max_tokens: int | None = Field(default=None)
    streaming: bool = Field(default=False)
    additional_kwargs: dict[str, Any] = Field(default_factory=dict)

    _client: OpenAI = PrivateAttr()

    @classmethod
    def is_lc_serializable(cls) -> bool:
        return True

    @property
    def lc_secrets(self) -> dict[str, str]:
        return {"openai_api_key": "openai_api_key"}

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "max_tokens": self.max_tokens,
            "streaming": self.streaming,
            **self.additional_kwargs,
        }

    @property
    def _llm_type(self) -> str:
        return "arcs-local"

    def __init__(self, **kwargs: Any) -> None:
        url = kwargs.pop("url", None)
        api_key = kwargs.pop("openai_api_key", None)
        super().__init__(openai_api_key=api_key, **kwargs)

        # The ``openai`` SDK accepts a plain string token. Unwrap the
        # SecretStr if necessary; missing tokens are tolerated because some
        # local gateways do not require auth.
        token = api_key.get_secret_value() if isinstance(api_key, SecretStr) else api_key
        self._client = OpenAI(api_key=token or "sk-not-used", base_url=url)

    def _payload_messages(self, messages: list[BaseMessage] | str) -> list[dict[str, str]]:
        if isinstance(messages, str):
            return [{"role": "user", "content": messages}]
        payload: list[dict[str, str]] = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                role = "system"
            elif isinstance(msg, HumanMessage):
                role = "user"
            elif isinstance(msg, AIMessage):
                role = "assistant"
            else:
                role = getattr(msg, "type", "user")
            payload.append({"role": role, "content": getattr(msg, "content", str(msg))})
        return payload

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        params: dict[str, Any] = {
            "model": self.model,
            "messages": self._payload_messages(messages),
            "temperature": self.temperature,
            **({"top_p": self.top_p} if self.top_p is not None else {}),
            **({"max_tokens": self.max_tokens} if self.max_tokens is not None else {}),
            **({"stop": stop} if stop is not None else {}),
            **self.additional_kwargs,
        }
        response = self._client.chat.completions.create(**params)
        choice = response.choices[0]
        content = choice.message.content or ""
        ai_message = AIMessage(
            content=content,
            response_metadata={
                "finish_reason": choice.finish_reason,
                "usage": getattr(response, "usage", None),
                "model_name": self.model,
                "created": getattr(response, "created", None),
            },
            id=getattr(response, "id", None),
        )
        generation = ChatGeneration(
            message=ai_message,
            generation_info={"finish_reason": choice.finish_reason},
        )
        return ChatResult(generations=[generation])

    def invoke(self, messages, stop=None, **kwargs):  # type: ignore[override]
        """Return a plain ``str`` for ergonomic use inside workflows.

        ``BaseChatModel.invoke`` returns an ``AIMessage`` — every workflow
        in ARCS only ever wants the ``content``, so we unwrap here.
        """
        result = super().invoke(messages, stop=stop, **kwargs)
        return getattr(result, "content", result)


class LocalFunctionCaller:
    """Minimal JSON-driven tool-calling loop on top of :class:`LocalLLM`.

    Use this when your gateway does not expose OpenAI's native function
    calling: the LLM is instructed to emit a JSON list of
    ``{"tool": ..., "tool_input": ...}`` objects, the caller validates and
    invokes the registered tools, and the concatenated output is returned.

    The class is deliberately small and synchronous — for production
    function-calling, prefer LangChain's native agents.
    """

    def __init__(
        self,
        tools: list[StructuredTool | Tool] | None = None,
        url: str | None = None,
        model: str = "gpt-4o-mini",
        openai_api_key: SecretStr | None = None,
        temperature: float = 0.2,
        top_p: float | None = None,
        max_tokens: int | None = None,
    ) -> None:
        self.tools: list[StructuredTool | Tool] = list(tools or [])
        self.llm = LocalLLM(
            url=url,
            model=model,
            openai_api_key=openai_api_key,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
        )
        self.system_prompt = self._build_system_prompt()

    def _build_system_prompt(self) -> str:
        schemas = []
        for tool in self.tools:
            js = tool.get_input_schema().model_json_schema()
            schemas.append(
                {
                    "name": tool.name,
                    "description": js.get("description", tool.description or ""),
                    "properties": js.get("properties", {}),
                    **({"required": js["required"]} if "required" in js else {}),
                }
            )
        return (
            "You are an assistant with access to these tools:\n\n"
            f"{json.dumps(schemas, indent=2)}\n\n"
            "When you use a tool, respond ONLY with a JSON list:\n"
            '[{"tool": "<name>", "tool_input": {...}}]\n'
            "Do not mix JSON with plain text. Always pick exactly one tool."
        )

    def _extract_json(self, text: str) -> str:
        match = re.search(r"(\[.*\])", text, flags=re.DOTALL)
        if not match:
            return json.dumps([{"tool": "respond", "tool_input": {"response": text}}])
        candidate = match.group(1)
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            correction = ChatPromptTemplate.from_messages(
                [
                    ("system", "You are a JSON corrector. Fix and return ONLY the corrected JSON."),
                    ("human", "```json\n{candidate}\n```"),
                ]
            )
            chain = correction | self.llm | StrOutputParser()
            return chain.invoke({"candidate": candidate})

    def _execute(self, calls: list[dict[str, Any]]) -> list[str]:
        registry = {tool.name.lower(): tool for tool in self.tools}
        outputs: list[str] = []
        for call in calls:
            name = call["tool"].lower()
            tool = registry.get(name)
            if tool is None:
                logger.warning("Tool %r not registered; skipping", name)
                continue
            outputs.append(str(tool.invoke(call["tool_input"])))
        return outputs

    def run(self, user_query: str) -> str:
        prompt = ChatPromptTemplate.from_messages(
            [("system", "{system_text}"), ("human", "{user_text}")]
        ).format_prompt(system_text=self.system_prompt, user_text=user_query)
        response = self.llm.invoke(prompt.to_messages())
        text = response if isinstance(response, str) else getattr(response, "content", str(response))
        calls = json.loads(self._extract_json(text))
        outputs = self._execute(calls)
        return "\n".join(outputs) if outputs else text
