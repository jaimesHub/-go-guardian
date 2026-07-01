"""Main agent loop."""
from __future__ import annotations
from go_guardian.agent.context import Context, BudgetTracker
from go_guardian.agent.dispatch import ToolDispatcher
from go_guardian.agent.adapter import LanguageAdapter
from go_guardian.agent.orchestrator import Orchestrator
from go_guardian.agent.review_worker import ReviewWorker
from go_guardian.agent.test_worker import TestWorker
from go_guardian.agent.report import Aggregator, Report
from go_guardian.config import AgentConfig
from go_guardian.parsing.go_ast import parse_diff
from go_guardian.llm.base import LLMProvider


class AgentLoop:
    def __init__(
        self,
        config: AgentConfig,
        provider: LLMProvider,
        dispatcher: ToolDispatcher,
        adapter: LanguageAdapter,
    ) -> None:
        self._config = config
        self._orchestrator = Orchestrator(provider)
        self._review_worker = ReviewWorker(provider, dispatcher)
        self._test_worker = TestWorker(provider, dispatcher, max_iters=config.test_worker_max_iters)
        self._dispatcher = dispatcher
        self._adapter = adapter
        self._aggregator = Aggregator()

    def run(self, repo_root: str) -> Report:
        """Main agent loop for review task. Returns Report."""
        tracker = BudgetTracker(
            tokens_budget=self._config.tokens_budget,
            wall_clock_timeout=self._config.wall_clock_timeout,
            max_iterations=self._config.max_iterations,
        )

        # Step 1: Get diff
        diff_outcome = self._dispatcher.call(
            "git_diff", base=self._config.base or "origin/main"
        )
        if not diff_outcome.ok:
            tracker.record_tool("git_diff", ok=False)
            ctx = Context(diff="", file_diffs=[], changed_funcs=[], tracker=tracker)
            reason = tracker.stopping_reason() or "tool_error_loop"
            return self._aggregator.build(ctx, reason)

        diff_text = str(diff_outcome.value or "")

        # Step 2: Parse diff
        file_diffs = parse_diff(diff_text)
        changed = self._adapter.changed_funcs(file_diffs, repo_root)

        ctx = Context(
            diff=diff_text,
            file_diffs=file_diffs,
            changed_funcs=changed,
            tracker=tracker,
        )

        # Stopping check after parse
        if (reason := ctx.tracker.stopping_reason()):
            return self._aggregator.build(ctx, reason)

        # Step 3: Plan
        ctx.plan = self._orchestrator.plan(ctx)

        if (reason := ctx.tracker.stopping_reason()):
            return self._aggregator.build(ctx, reason)

        # Step 4: Review
        ctx.findings = self._review_worker.review(ctx)

        if (reason := ctx.tracker.stopping_reason()):
            return self._aggregator.build(ctx, reason)

        # Step 5: Test worker (skip for --no-tests)
        if not self._config.no_tests and ctx.plan:
            for test_target in ctx.plan.test_targets:
                # Only tier 1 and 2 (tier 3 → TestWorker handles skip internally)
                if test_target.tier > 2:
                    continue
                result = self._test_worker.run(test_target, ctx)
                ctx.test_results.append(result)

                if (reason := ctx.tracker.stopping_reason()):
                    return self._aggregator.build(ctx, reason)

        return self._aggregator.build(ctx, "success")
