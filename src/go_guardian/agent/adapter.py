"""Language adapter protocol and Go implementation."""
from __future__ import annotations
from typing import Protocol, TYPE_CHECKING
import json

from go_guardian.parsing.go_ast import FileDiff, ChangedFunc, changed_funcs
from go_guardian.tools.base import ToolOutcome
from go_guardian.agent.types import TestRunResult

if TYPE_CHECKING:
    from go_guardian.agent.dispatch import ToolDispatcher


class LanguageAdapter(Protocol):
    """Extensibility seam: swap language by implementing this Protocol."""
    name: str
    test_file_pattern: str

    def changed_funcs(
        self, file_diffs: list[FileDiff], repo_root: str
    ) -> list[ChangedFunc]: ...

    def run_tests(self, target: str) -> TestRunResult: ...

    def coverage(self, target: str) -> float | None: ...


class GoAdapter:
    """
    Language adapter for Go — only implementation in MVP.
    Orchestrator & TestWorker reference LanguageAdapter, not GoAdapter directly.
    """
    name = "go"
    test_file_pattern = r"^.*_test\.go$"

    def __init__(self, dispatcher: "ToolDispatcher") -> None:
        self._dispatcher = dispatcher

    def changed_funcs(
        self, file_diffs: list[FileDiff], repo_root: str
    ) -> list[ChangedFunc]:
        """Delegate to parsing/go_ast.py (uses sidecar)."""
        return changed_funcs(file_diffs, repo_root)

    def run_tests(self, target: str = "./...") -> TestRunResult:
        """Call run_tests tool via ToolDispatcher."""
        outcome: ToolOutcome = self._dispatcher.call("run_tests", package_or_file=target)
        if not outcome.ok:
            return TestRunResult(passed=False, output=outcome.error or "", coverage=None, duration=0.0)
        value = outcome.value
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                return TestRunResult(passed=False, output=value, coverage=None, duration=0.0)
        return TestRunResult(
            passed=value.get("passed", False),
            output=value.get("output", ""),
            coverage=value.get("coverage"),
            duration=value.get("duration", 0.0),
        )

    def coverage(self, target: str) -> float | None:
        """Call get_coverage tool via ToolDispatcher."""
        outcome: ToolOutcome = self._dispatcher.call("get_coverage", file=target)
        if not outcome.ok:
            return None
        value = outcome.value
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
