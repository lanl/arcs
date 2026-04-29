"""HuggingFace ``transformers`` wrapper used by on-prem agentic nodes.

This module is imported only when :class:`arcs.framework.Node` is created
with ``on_prem=True`` so that ``torch`` and ``transformers`` remain
optional dependencies. Install them via the ``onprem`` extra.
"""

from __future__ import annotations

import json


class LLM:
    """Generate text from a local HuggingFace causal language model."""

    def __init__(
        self,
        path: str,
        max_new_tokens: int = 4096,
        temperature: float = 0.5,
        top_p: float = 0.9,
        model: str | None = None,
    ) -> None:
        # Imports are lazy so this module does not require torch at import time.
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(path, use_fast=False)
        self.model = AutoModelForCausalLM.from_pretrained(path)
        self.max_new_tokens = max_new_tokens
        self.temperature = temperature
        self.top_p = top_p
        self.model.eval()
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)
        # Stash the chosen model name purely for logging — the actual
        # weights are determined by ``path``.
        self.model_name = model or path

    def generate(self, prompt: str, json_response: bool = False) -> str | dict:
        import torch

        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self.model.generate(
                inputs.input_ids,
                max_new_tokens=self.max_new_tokens,
                temperature=self.temperature,
                top_p=self.top_p,
            )
        response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        if json_response:
            try:
                return json.loads(response)
            except json.JSONDecodeError:
                return {"raw": response}
        return response

    # Friendlier name to match the LangChain-style API used elsewhere.
    def invoke(self, prompt: str) -> str:
        result = self.generate(prompt)
        return result if isinstance(result, str) else json.dumps(result)
