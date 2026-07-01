"""Tests for 5 stopping conditions of AgentLoop/BudgetTracker."""
import time
import pytest
from go_guardian.agent.context import BudgetTracker
from go_guardian.llm.base import Usage


class TestBudgetExhausted:
    def test_budget_exhausted_when_tokens_exceed_limit(self):
        tracker = BudgetTracker(tokens_budget=100)
        tracker.record_usage(Usage(input_tokens=60, output_tokens=50))
        assert tracker.stopping_reason() == "budget_exhausted"

    def test_not_exhausted_when_under_budget(self):
        tracker = BudgetTracker(tokens_budget=1000)
        tracker.record_usage(Usage(input_tokens=100, output_tokens=50))
        assert tracker.stopping_reason() is None


class TestTimeout:
    def test_timeout_when_elapsed_exceeds_limit(self):
        tracker = BudgetTracker(wall_clock_timeout=0.001)
        time.sleep(0.01)
        assert tracker.stopping_reason() == "timeout"

    def test_not_timeout_when_within_limit(self):
        tracker = BudgetTracker(wall_clock_timeout=300.0)
        assert tracker.stopping_reason() is None


class TestMaxIterations:
    def test_max_iterations_reached(self):
        tracker = BudgetTracker(max_iterations=3)
        tracker.iterations = 3
        assert tracker.stopping_reason() == "max_iterations_reached"

    def test_not_reached_when_under_limit(self):
        tracker = BudgetTracker(max_iterations=30)
        tracker.iterations = 5
        assert tracker.stopping_reason() is None


class TestToolErrorLoop:
    def test_tool_error_loop_after_3_consecutive(self):
        tracker = BudgetTracker(max_consecutive_errors=3)
        tracker.record_tool("git_diff", ok=False)
        tracker.record_tool("read_file", ok=False)
        tracker.record_tool("search_repo", ok=False)
        assert tracker.stopping_reason() == "tool_error_loop"

    def test_reset_on_success(self):
        tracker = BudgetTracker(max_consecutive_errors=3)
        tracker.record_tool("git_diff", ok=False)
        tracker.record_tool("git_diff", ok=False)
        tracker.record_tool("git_diff", ok=True)
        tracker.record_tool("git_diff", ok=False)
        assert tracker.stopping_reason() is None


class TestSuccess:
    def test_success_when_no_conditions_hit(self):
        tracker = BudgetTracker(
            tokens_budget=100_000,
            wall_clock_timeout=300.0,
            max_iterations=30,
        )
        tracker.record_usage(Usage(input_tokens=100, output_tokens=50))
        tracker.iterations = 2
        tracker.record_tool("git_diff", ok=True)
        assert tracker.stopping_reason() is None


class TestPriorityOrder:
    def test_budget_takes_priority_over_timeout(self):
        tracker = BudgetTracker(tokens_budget=10, wall_clock_timeout=0.001)
        tracker.record_usage(Usage(input_tokens=10, output_tokens=5))
        time.sleep(0.01)
        assert tracker.stopping_reason() == "budget_exhausted"
