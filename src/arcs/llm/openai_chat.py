"""``ChatOpenAI`` with a friendlier ``invoke`` signature.

Workflows in ARCS build prompt strings, not full message lists, so they
expect ``llm.invoke(prompt) -> str``. ``SimpleChatOpenAI`` adapts the
LangChain default to that contract while staying a drop-in replacement
elsewhere.
"""

from __future__ import annotations

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI


class SimpleChatOpenAI(ChatOpenAI):
    """Subclass that returns the raw response string from ``invoke``."""

    def invoke(self, prompt, *args, **kwargs):  # type: ignore[override]
        messages = [HumanMessage(content=prompt)] if isinstance(prompt, str) else prompt
        ai_message = super().invoke(messages, *args, **kwargs)
        return getattr(ai_message, "content", ai_message)
