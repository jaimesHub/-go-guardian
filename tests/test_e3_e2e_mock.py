"""E2E test for E3 flow with mocked LLM (Gate M3 simulation)."""
import json
from unittest.mock import MagicMock, patch
from go_guardian.agent.context import Context, BudgetTracker
from go_guardian.agent.types import Finding, Plan, TestTarget
from go_guardian.agent.orchestrator import Orchestrator
from go_guardian.agent.review_worker import ReviewWorker
from go_guardian.agent.dispatch import ToolDispatcher
from go_guardian.llm.base import LLMProvider, LLMResponse, Msg, Usage, ToolCall


SAMPLE_DIFF = """diff --git a/internal/handler/shorten.go b/internal/handler/shorten.go
index abc1234..def5678 100644
--- a/internal/handler/shorten.go
+++ b/internal/handler/shorten.go
@@ -25,7 +25,7 @@ type shortenHandler struct {
 type ShortenRequest struct {
 	URL string `json:"url" binding:"required,http_url"`
 	Exp int    `json:"exp" binding:"required,min=1"`
 }

 func (s *shortenHandler) ShortenURL(c *gin.Context) {
"""


def mock_orchestrator_response() -> str:
    """Mock Orchestrator.plan response."""
    plan = {
        "review_categories": ["security", "correctness"],
        "test_targets": [
            {"func": "ShortenURL", "file": "internal/handler/shorten.go", "tier": 3}
        ]
    }
    return json.dumps(plan)


def mock_review_response() -> str:
    """Mock ReviewWorker.review response."""
    findings = [
        {
            "file": "internal/handler/shorten.go",
            "line": 29,
            "severity": "high",
            "category": "security",
            "message": "URL binding validation may be insufficient",
            "suggestion": "Verify http_url binding enforces scheme"
        }
    ]
    return json.dumps(findings)


class TestE3E2EMock:
    def test_orchestrator_plan_with_mock(self):
        """Test Orchestrator.plan with mocked provider."""
        mock_provider = MagicMock(spec=LLMProvider)
        mock_provider.complete.return_value = LLMResponse(
            text=mock_orchestrator_response(),
            tool_calls=[],
            stop_reason="end_turn",
            usage=Usage(input_tokens=100, output_tokens=50),
        )

        orch = Orchestrator(mock_provider)

        ctx = Context(
            diff=SAMPLE_DIFF,
            file_diffs=[],
            changed_funcs=[],
            tracker=BudgetTracker(),
        )

        plan = orch.plan(ctx)
        assert isinstance(plan, Plan)
        assert "security" in plan.review_categories
        assert len(plan.test_targets) > 0
        assert plan.test_targets[0].func == "ShortenURL"

    def test_review_worker_with_mock(self):
        """Test ReviewWorker.review with mocked provider."""
        mock_provider = MagicMock(spec=LLMProvider)
        mock_dispatcher = MagicMock(spec=ToolDispatcher)

        mock_provider.complete.return_value = LLMResponse(
            text=mock_review_response(),
            tool_calls=[],
            stop_reason="end_turn",
            usage=Usage(input_tokens=200, output_tokens=100),
        )

        mock_dispatcher.call.return_value = MagicMock(ok=True, value="")

        reviewer = ReviewWorker(mock_provider, mock_dispatcher)

        ctx = Context(
            diff=SAMPLE_DIFF,
            file_diffs=[],
            changed_funcs=[],
            tracker=BudgetTracker(),
        )

        findings = reviewer.review(ctx)
        assert isinstance(findings, list)
        assert len(findings) > 0
        assert findings[0].file == "internal/handler/shorten.go"
        assert findings[0].severity == "high"
        assert findings[0].category == "security"

    def test_orchestrator_fallback_on_bad_json(self):
        """Test Orchestrator defaults when LLM returns invalid JSON."""
        mock_provider = MagicMock(spec=LLMProvider)
        mock_provider.complete.return_value = LLMResponse(
            text="This is not JSON at all",
            tool_calls=[],
            stop_reason="end_turn",
            usage=Usage(input_tokens=100, output_tokens=50),
        )

        orch = Orchestrator(mock_provider)

        from go_guardian.parsing.go_ast import ChangedFunc

        ctx = Context(
            diff=SAMPLE_DIFF,
            file_diffs=[],
            changed_funcs=[
                ChangedFunc(
                    name="Foo",
                    file="test.go",
                    start_line=1,
                    end_line=10,
                    signature="func Foo() {}",
                    body="{}",
                    pure_candidate=True,
                )
            ],
            tracker=BudgetTracker(),
        )

        plan = orch.plan(ctx)
        assert isinstance(plan, Plan)
        assert len(plan.review_categories) == 5
        assert len(plan.test_targets) == 1

    def test_review_worker_empty_findings(self):
        """Test ReviewWorker returns empty array for clean code."""
        mock_provider = MagicMock(spec=LLMProvider)
        mock_dispatcher = MagicMock(spec=ToolDispatcher)

        mock_provider.complete.return_value = LLMResponse(
            text="[]",
            tool_calls=[],
            stop_reason="end_turn",
            usage=Usage(input_tokens=100, output_tokens=20),
        )

        mock_dispatcher.call.return_value = MagicMock(ok=True, value="")

        reviewer = ReviewWorker(mock_provider, mock_dispatcher)

        ctx = Context(
            diff=SAMPLE_DIFF,
            file_diffs=[],
            changed_funcs=[],
            tracker=BudgetTracker(),
        )

        findings = reviewer.review(ctx)
        assert findings == []
