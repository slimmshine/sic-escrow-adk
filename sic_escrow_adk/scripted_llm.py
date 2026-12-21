"""Deterministic planner for the ADK demo.

A real ADK `LlmAgent` normally calls a language model to decide which tool to
call next. For an offline, reproducible demo we swap the model for a
*scripted* planner: a `BaseLlm` that returns the same tool calls every run, in
order. Everything else is real ADK: the `LlmAgent`, the `McpToolset` over
`npx -y sic-escrow-mcp`, the Runner, the tool execution.

No model credentials are needed and no model is called.
"""

from __future__ import annotations

from typing import Any

from google.adk.models import LlmRequest, LlmResponse
from google.adk.models.base_llm import BaseLlm
from google.genai import types
from pydantic import Field, PrivateAttr


class ScriptedPlanner(BaseLlm):
    """Emits pre-scripted `FunctionCall`s in order, then a final text reply."""

    model: str = "scripted-planner"
    steps: list[dict[str, Any]] = Field(default_factory=list)
    final_text: str = "done"
    _index: int = PrivateAttr(default=0)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False  # noqa: ARG002
    ):
        if self._index < len(self.steps):
            step = self.steps[self._index]
            self._index += 1
            part = types.Part(
                function_call=types.FunctionCall(
                    name=step["tool"], args=step.get("args", {})
                )
            )
            yield LlmResponse(
                content=types.Content(role="model", parts=[part])
            )
            return
        yield LlmResponse(
            content=types.Content(
                role="model", parts=[types.Part(text=self.final_text)]
            )
        )
