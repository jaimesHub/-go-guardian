"""Tests for ToolDispatcher."""
import pytest
from go_guardian.agent.dispatch import ToolDispatcher, TrackerProtocol
from go_guardian.tools.base import ToolOutcome


class MockTracker:
    """Stub tracker for testing."""

    def __init__(self):
        self.calls: list[tuple[str, bool]] = []
        self.consecutive_errors = 0

    def record_tool(self, name: str, ok: bool) -> None:
        self.calls.append((name, ok))
        if ok:
            self.consecutive_errors = 0
        else:
            self.consecutive_errors += 1


def test_tracker_protocol_satisfied():
    """MockTracker should satisfy TrackerProtocol."""
    assert isinstance(MockTracker(), TrackerProtocol)


def test_consecutive_error_counting():
    """3 errors in a row → consecutive_errors == 3."""
    tracker = MockTracker()
    for _ in range(3):
        tracker.record_tool("fake_tool", ok=False)
    assert tracker.consecutive_errors == 3


def test_error_resets_on_success():
    """2 errors then 1 success → consecutive_errors resets to 0."""
    tracker = MockTracker()
    tracker.record_tool("t", ok=False)
    tracker.record_tool("t", ok=False)
    tracker.record_tool("t", ok=True)
    assert tracker.consecutive_errors == 0


def test_record_called_on_both_branches():
    """tracker.record_tool must be called on both Ok and Err branches."""
    tracker = MockTracker()
    dispatcher = ToolDispatcher(tracker=tracker)

    # Mock the async client
    class FakeContent:
        text = '"hello"'

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def list_tools(self):
            return []

        async def call_tool(self, name, args):
            return [FakeContent()]

    dispatcher._client = FakeClient()

    outcome = dispatcher.call("git_diff", base="main")
    assert outcome.ok is True
    assert len(tracker.calls) == 1
    assert tracker.calls[0] == ("git_diff", True)
