"""Agent types and data structures."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal

# ─── Enums / Literals ────────────────────────────────────────────────────────

Severity = Literal["critical", "high", "medium", "low"]
Category = Literal["security", "correctness", "performance", "testing", "style"]
StoppingReason = Literal[
    "success",
    "budget_exhausted",
    "timeout",
    "max_iterations_reached",
    "tool_error_loop",
]

# ─── Core domain types ───────────────────────────────────────────────────────


@dataclass
class Finding:
    file: str
    line: int
    severity: Severity
    category: Category
    message: str
    suggestion: str = ""


@dataclass
class TestTarget:
    func: str
    file: str
    tier: int


@dataclass
class TestRunResult:
    passed: bool
    output: str
    coverage: float | None
    duration: float


@dataclass
class TestWorkerOutput:
    target: str
    status: Literal["pass", "fail"]
    iterations_used: int
    coverage_delta: float
    mutation_score: float
    errors: list[str] = field(default_factory=list)


@dataclass
class Plan:
    review_categories: list[str]
    test_targets: list[TestTarget]
