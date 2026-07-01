"""Report generation and aggregation."""
from __future__ import annotations
from dataclasses import dataclass
from go_guardian.agent.types import Finding, TestWorkerOutput, StoppingReason
from go_guardian.agent.context import BudgetTracker, Context


@dataclass
class Report:
    findings: list[Finding]
    test_results: list[TestWorkerOutput]
    stopping_reason: StoppingReason
    tracking: BudgetTracker

    def to_markdown(self) -> str:
        """
        Render report to markdown — works even when stopped early.
        5 sections: Summary → Findings → Tests → Coverage → Stopping Reason
        """
        lines: list[str] = []

        # ── 1. Summary ──────────────────────────────────────────────────────
        total_tokens = self.tracking.input_tokens + self.tracking.output_tokens
        lines += [
            "# go-guardian Review Report",
            "",
            "## Summary",
            "",
            "| Metric | Value |",
            "|--------|-------|",
            f"| Findings | {len(self.findings)} |",
            f"| Tests Generated | {len(self.test_results)} |",
            f"| Tests Passed | {sum(1 for r in self.test_results if r.status == 'pass')} |",
            f"| Tokens Used | {total_tokens:,} |",
            f"| Stopping Reason | `{self.stopping_reason}` |",
            "",
        ]

        # ── 2. Findings ─────────────────────────────────────────────────────
        lines += ["## Findings", ""]
        if not self.findings:
            lines += ["No findings.", ""]
        else:
            lines += [
                "| File | Line | Severity | Category | Message |",
                "|------|------|----------|----------|---------|",
            ]
            for f in self.findings:
                msg = f.message.replace("|", "\\|")[:80]
                lines.append(
                    f"| `{f.file}` | {f.line} | **{f.severity}** | {f.category} | {msg} |"
                )
            lines.append("")
            # Detail per finding
            for i, f in enumerate(self.findings, 1):
                lines += [
                    f"### Finding {i}: {f.message[:60]}",
                    "",
                    f"- **File:** `{f.file}:{f.line}`",
                    f"- **Severity:** {f.severity}",
                    f"- **Category:** {f.category}",
                    f"- **Message:** {f.message}",
                ]
                if f.suggestion:
                    lines += [f"- **Suggestion:** {f.suggestion}"]
                lines.append("")

        # ── 3. Tests ────────────────────────────────────────────────────────
        lines += ["## Test Generation", ""]
        if not self.test_results:
            lines += ["No tests generated (--no-tests flag or no pure candidates).", ""]
        else:
            lines += [
                "| Function | Status | Iterations |",
                "|----------|--------|------------|",
            ]
            for r in self.test_results:
                lines.append(f"| `{r.target}` | {r.status} | {r.iterations_used} |")
            lines.append("")
            for r in self.test_results:
                if r.errors:
                    lines += [
                        f"**{r.target} errors:**",
                        "```",
                        *r.errors[:3],  # max 3 error lines
                        "```",
                        "",
                    ]

        # ── 4. Coverage ─────────────────────────────────────────────────────
        lines += [
            "## Coverage",
            "",
            "> Coverage delta measured in E5 eval (ablation mode).",
            "",
        ]

        # ── 5. Stopping Reason ──────────────────────────────────────────────
        reason_desc = {
            "success": "Agent completed all tasks successfully.",
            "budget_exhausted": "Agent stopped: token budget exhausted.",
            "timeout": "Agent stopped: wall-clock timeout exceeded.",
            "max_iterations_reached": "Agent stopped: maximum iteration limit reached.",
            "tool_error_loop": "Agent stopped: 3 consecutive tool errors detected.",
        }
        lines += [
            "## Stopping Reason",
            "",
            f"**{self.stopping_reason}** — {reason_desc.get(self.stopping_reason, '')}",
            "",
        ]

        return "\n".join(lines)

    def exit_code(self, strict: bool) -> int:
        """strict=True + any high/critical finding → 1. Else → 0."""
        if strict and any(f.severity in ("high", "critical") for f in self.findings):
            return 1
        return 0


class Aggregator:
    def build(self, ctx: Context, reason: StoppingReason) -> Report:
        return Report(
            findings=ctx.findings,
            test_results=ctx.test_results,
            stopping_reason=reason,
            tracking=ctx.tracker,
        )
