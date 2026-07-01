"""Tool dispatcher — MCP client wrapper."""
from __future__ import annotations
import json
import asyncio
from typing import Any, Protocol, runtime_checkable
from go_guardian.tools.base import ToolOutcome
from go_guardian.llm.base import ToolDef


@runtime_checkable
class TrackerProtocol(Protocol):
    """Protocol for tool call tracking (implemented by BudgetTracker)."""
    def record_tool(self, name: str, ok: bool) -> None: ...


class ToolDispatcher:
    """MCP client that calls tools and wraps results in ToolOutcome."""

    def __init__(self, tracker: TrackerProtocol) -> None:
        self._tracker = tracker
        self._client = None

    def _ensure_client(self):
        """Initialize MCP client lazily."""
        if self._client is None:
            from fastmcp import Client
            from go_guardian.mcp_server import mcp
            self._client = Client(mcp)
        return self._client

    def tool_defs(self) -> list[ToolDef]:
        """List available tools from MCP server."""
        client = self._ensure_client()

        async def _list():
            async with client:
                return await client.list_tools()

        tools_response = asyncio.run(_list())
        result = []
        for t in tools_response:
            result.append(
                ToolDef(
                    name=t.name,
                    description=t.description or "",
                    input_schema=t.inputSchema if hasattr(t, "inputSchema") else {},
                )
            )
        return result

    def call(self, name: str, **arguments) -> ToolOutcome:
        """Call tool via MCP client.

        Args:
            name: tool name
            **arguments: tool arguments

        Returns:
            ToolOutcome[dict | str | list | float] depending on tool return type.
            Tracks call success/failure via tracker.record_tool().

        Raises:
            Never — all exceptions are wrapped in ToolOutcome.Err().
        """
        client = self._ensure_client()

        async def _call():
            async with client:
                return await client.call_tool(name, arguments)

        try:
            result = asyncio.run(_call())
            # FastMCP returns CallToolResult with content list
            if isinstance(result, list):
                value = result[0].text if result else ""
            else:
                # CallToolResult object
                value = result.content[0].text if result.content else ""

            # Try to parse JSON
            try:
                value = json.loads(value)
            except (json.JSONDecodeError, TypeError):
                pass

            self._tracker.record_tool(name, ok=True)
            return ToolOutcome.Ok(value)
        except Exception as e:
            self._tracker.record_tool(name, ok=False)
            return ToolOutcome.Err(str(e))
