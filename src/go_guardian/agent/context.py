"""Agent context and budget tracking."""
from __future__ import annotations
import time
from dataclasses import dataclass, field
from go_guardian.agent.types import (
    Plan, Finding, TestWorkerOutput, StoppingReason
)
from go_guardian.parsing.go_ast import FileDiff, ChangedFunc
from go_guardian.llm.base import Usage


@dataclass
class BudgetTracker:
    tokens_budget: int = 100_000
    wall_clock_timeout: float = 300.0
    max_iterations: int = 30
    max_consecutive_errors: int = 3
    input_tokens: int = 0
    output_tokens: int = 0
    iterations: int = 0
    tools_called: dict[str, int] = field(default_factory=dict)
    consecutive_errors: int = 0
    _start: float = field(default_factory=time.monotonic)

    def record_usage(self, u: Usage) -> None:
        self.input_tokens += u.input_tokens
        self.output_tokens += u.output_tokens

    def record_tool(self, name: str, ok: bool) -> None:
        self.tools_called[name] = self.tools_called.get(name, 0) + 1
        if ok:
            self.consecutive_errors = 0
        else:
            self.consecutive_errors += 1

    def stopping_reason(self) -> StoppingReason | None:
        """Check stopping conditions in priority order: budget → timeout → max_iter → error_loop → None."""
        total_tokens = self.input_tokens + self.output_tokens
        if total_tokens >= self.tokens_budget:
            return "budget_exhausted"
        if time.monotonic() - self._start >= self.wall_clock_timeout:
            return "timeout"
        if self.iterations >= self.max_iterations:
            return "max_iterations_reached"
        if self.consecutive_errors >= self.max_consecutive_errors:
            return "tool_error_loop"
        return None


@dataclass
class Context:
    diff: str
    file_diffs: list[FileDiff]
    changed_funcs: list[ChangedFunc]
    plan: Plan | None = None
    findings: list[Finding] = field(default_factory=list)
    test_results: list[TestWorkerOutput] = field(default_factory=list)
    tracker: BudgetTracker = field(default_factory=BudgetTracker)
