"""Anthropic provider implementation."""
from __future__ import annotations
from anthropic import Anthropic
from go_guardian.llm.base import (
    Msg, ToolCall, ToolResultBlock, ToolDef, Usage, LLMResponse, LLMProvider
)
from go_guardian.config import AgentConfig


class AnthropicProvider:
    """Anthropic API provider with tool_use support."""

    def __init__(self, config: AgentConfig) -> None:
        self._client = Anthropic()
        self._model = config.model

    def complete(
        self,
        system: str,
        messages: list[Msg],
        tools: list[ToolDef] | None = None,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Call Anthropic API with tool support."""
        anthropic_msgs = [self._map_msg(m) for m in messages]

        # Map tools to Anthropic format
        anthropic_tools = None
        if tools:
            anthropic_tools = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                }
                for t in tools
            ]

        # API call
        kwargs = dict(
            model=self._model,
            system=system,
            messages=anthropic_msgs,
            max_tokens=max_tokens,
        )
        if anthropic_tools:
            kwargs["tools"] = anthropic_tools

        response = self._client.messages.create(**kwargs)

        # Parse response
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []

        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.id,
                    name=block.name,
                    arguments=block.input,
                ))

        return LLMResponse(
            text=" ".join(text_parts),
            tool_calls=tool_calls,
            stop_reason=response.stop_reason,
            usage=Usage(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            ),
        )

    def _map_msg(self, msg: Msg) -> dict:
        """Map internal Msg → Anthropic message dict."""
        if msg.role == "user" and msg.tool_results:
            # Tool result message
            return {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": tr.tool_call_id,
                        "content": tr.content,
                        **({"is_error": True} if tr.is_error else {}),
                    }
                    for tr in msg.tool_results
                ],
            }
        elif msg.role == "assistant" and msg.tool_calls:
            # Assistant calls tool
            content = []
            if msg.text:
                content.append({"type": "text", "text": msg.text})
            for tc in msg.tool_calls:
                content.append({
                    "type": "tool_use",
                    "id": tc.id,
                    "name": tc.name,
                    "input": tc.arguments,
                })
            return {"role": "assistant", "content": content}
        else:
            # Regular text message
            return {
                "role": msg.role,
                "content": msg.text or "",
            }
