"""Tests for LLM provider integration."""
from unittest.mock import MagicMock, patch
from go_guardian.llm.base import Msg, ToolCall, ToolResultBlock, Usage, LLMResponse


def test_msg_text_only():
    msg = Msg(role="user", text="hello")
    assert msg.text == "hello"
    assert msg.tool_calls == []
    assert msg.tool_results == []


def test_msg_with_tool_calls():
    tc = ToolCall(id="tc_1", name="git_diff", arguments={"base": "main"})
    msg = Msg(role="assistant", tool_calls=[tc])
    assert len(msg.tool_calls) == 1
    assert msg.tool_calls[0].name == "git_diff"


def test_msg_with_tool_results():
    tr = ToolResultBlock(tool_call_id="tc_1", content="diff output")
    msg = Msg(role="user", tool_results=[tr])
    assert len(msg.tool_results) == 1
    assert msg.tool_results[0].tool_call_id == "tc_1"


def test_anthropic_provider_maps_correctly():
    """Test message mapping without consuming real tokens — mock Anthropic client."""
    from go_guardian.llm.anthropic import AnthropicProvider
    from go_guardian.config import load_config

    cfg = load_config()
    provider = AnthropicProvider(cfg)

    # Mock Anthropic SDK client
    mock_response = MagicMock()
    mock_response.content = [MagicMock(type="text", text="Hello")]
    mock_response.stop_reason = "end_turn"
    mock_response.usage = MagicMock(input_tokens=10, output_tokens=5)

    with patch.object(provider._client.messages, "create", return_value=mock_response):
        resp = provider.complete(
            system="You are helpful.",
            messages=[Msg(role="user", text="Hi")],
        )

    assert resp.text == "Hello"
    assert resp.stop_reason == "end_turn"
    assert resp.usage.input_tokens == 10
    assert resp.tool_calls == []
