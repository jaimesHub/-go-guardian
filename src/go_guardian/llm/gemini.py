"""Gemini provider stub."""
from go_guardian.llm.base import Msg, ToolDef, LLMResponse


class GeminiProvider:
    def complete(
        self, system: str, messages: list[Msg],
        tools: list[ToolDef] | None = None, max_tokens: int = 4096
    ) -> LLMResponse:
        raise NotImplementedError("GeminiProvider not implemented (stretch goal)")
