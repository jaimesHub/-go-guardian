"""Base LLM provider types and protocol."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol, Literal


Role = Literal["user", "assistant"]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class ToolResultBlock:
    tool_call_id: str
    content: str
    is_error: bool = False


@dataclass
class Msg:
    role: Role
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[ToolResultBlock] = field(default_factory=list)


@dataclass
class ToolDef:
    name: str
    description: str
    input_schema: dict


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    stop_reason: Literal["end_turn", "tool_use", "max_tokens", "stop_sequence"]
    usage: Usage


class LLMProvider(Protocol):
    def complete(
        self,
        system: str,
        messages: list[Msg],
        tools: list[ToolDef] | None = None,
        max_tokens: int = 4096,
    ) -> LLMResponse: ...
