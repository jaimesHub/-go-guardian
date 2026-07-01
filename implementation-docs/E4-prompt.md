# E4 Prompt — go-guardian TestWorker + Aggregator + Report

## Vai trò & phạm vi

Nhiệm vụ session này: **hoàn thành Epic 4 (S4.1–S4.4)** — TestWorker, Aggregator, Report — và xác nhận **Gate M4**.  
Không triển khai E5 (Eval harness).

---

## Context từ E3 (đọc trước)

**ToolDispatcher bug đã fix (19/06):** FastMCP v2 trả `CallToolResult` object, không phải list. `ToolDispatcher.call()` đã được patch để handle cả 2 dạng. Nếu bạn thấy code cũ kiểu `result[0].text` → verify nó đã được sửa thành defensive extraction.

**AgentLoop.run hiện tại trả** `tuple[Context, StoppingReason]`. E4 sẽ thêm Aggregator để convert thành `Report` trước khi CLI dùng.

---

## Đọc trước khi code (bắt buộc)

`@planning/TECHNICAL_DESIGN.md` §8 (TestWorker contract, Aggregator.build, Report) → §11 (error policy: `run_tests` compile fail = Ok với `passed=False`, không phải Err) → §12 invariant #1 và #5.

---

## S4.3 + S4.4 — Aggregator + Report (làm TRƯỚC S4.1 vì không cần LLM)

### `agent/report.py` — Report dataclass + Aggregator

```python
# src/go_guardian/agent/report.py
from __future__ import annotations
from dataclasses import dataclass
from go_guardian.agent.types import Finding, TestWorkerOutput, StoppingReason
from go_guardian.agent.context import BudgetTracker


@dataclass
class Report:
    findings: list[Finding]
    test_results: list[TestWorkerOutput]
    stopping_reason: StoppingReason
    tracking: BudgetTracker

    def to_markdown(self) -> str:
        """
        Render report thành markdown — PHẢI work kể cả khi stop vì budget/timeout/error.
        5 sections: Summary → Findings → Tests → Coverage → Stopping Reason
        """
        lines: list[str] = []

        # ── 1. Summary ─────────────────────────────────────────────────────
        total_tokens = self.tracking.input_tokens + self.tracking.output_tokens
        lines += [
            "# go-guardian Review Report",
            "",
            "## Summary",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Findings | {len(self.findings)} |",
            f"| Tests Generated | {len(self.test_results)} |",
            f"| Tests Passed | {sum(1 for r in self.test_results if r.status == 'pass')} |",
            f"| Tokens Used | {total_tokens:,} |",
            f"| Stopping Reason | `{self.stopping_reason}` |",
            "",
        ]

        # ── 2. Findings ────────────────────────────────────────────────────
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

        # ── 3. Tests ───────────────────────────────────────────────────────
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

        # ── 4. Coverage ────────────────────────────────────────────────────
        lines += [
            "## Coverage",
            "",
            "> Coverage delta measured in E5 eval (ablation mode).",
            "",
        ]

        # ── 5. Stopping Reason ─────────────────────────────────────────────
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
    def build(self, ctx: "Context", reason: StoppingReason) -> Report:
        return Report(
            findings=ctx.findings,
            test_results=ctx.test_results,
            stopping_reason=reason,
            tracking=ctx.tracker,
        )
```

**Verify:**

```python
from go_guardian.agent.report import Report, Aggregator
from go_guardian.agent.types import Finding, TestWorkerOutput
from go_guardian.agent.context import BudgetTracker

r = Report(
    findings=[Finding(file="main.go", line=10, severity="high", category="security", message="test")],
    test_results=[],
    stopping_reason="success",
    tracking=BudgetTracker(),
)
md = r.to_markdown()
assert "## Summary" in md
assert "## Findings" in md
assert "## Stopping Reason" in md
print("Report.to_markdown: OK ✅")
assert r.exit_code(strict=True) == 1
assert r.exit_code(strict=False) == 0
print("Report.exit_code: OK ✅")
```

---

## S4.5 — `agent/prompts/test_gen_system.txt` (làm trước S4.1)

```
You are an expert Go test engineer. Generate a unit test for the provided Go function.

## Task
Given a Go function signature and body, write a complete, compilable Go test file.

## Output Format
Return ONLY valid Go source code — no markdown fences, no explanation.
The output must start with `package ` and be a complete Go test file.

## Test Requirements
1. Package declaration must match the source file's package
2. Import "testing" (and any other needed packages)
3. Test function name: `Test{FunctionName}` (e.g., TestGenerateCode)
4. Use table-driven tests when testing multiple cases
5. Use t.Errorf() for assertion failures
6. Tests must be self-contained (no external state)

## Guidelines
- For functions with simple inputs/outputs: test boundary cases
- For crypto/random functions: test output length/format, not exact values
- For string functions: test empty string, normal input, edge cases
- Keep tests simple and readable (tier-1 pure functions only)

## Example

Given:
```go
// internal/util/generate.go
package util

func GenerateCode(n int) string {
    b := make([]byte, n)
    rand.Read(b)
    return hex.EncodeToString(b)
}
```

Return:

```go
package util

import (
    "testing"
)

func TestGenerateCode(t *testing.T) {
    tests := []struct {
        name    string
        n       int
        wantLen int
    }{
        {"n=4", 4, 8},
        {"n=8", 8, 16},
        {"n=0", 0, 0},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            result := GenerateCode(tt.n)
            if len(result) != tt.wantLen {
                t.Errorf("GenerateCode(%d) len = %d, want %d", tt.n, len(result), tt.wantLen)
            }
        })
    }
}
```

```

Thêm vào `agent/prompts/__init__.py`:
```python
def load_test_gen_system() -> str:
    return (_DIR / "test_gen_system.txt").read_text(encoding="utf-8")
```

---

## S4.1 — `TestWorker.run` (`agent/test_worker.py`)

Agentic loop: gen → write → run → fix. `max_iters` hard cap từ constructor.

```python
# src/go_guardian/agent/test_worker.py
from __future__ import annotations
import os
from go_guardian.agent.types import TestTarget, TestWorkerOutput
from go_guardian.agent.context import Context
from go_guardian.agent.dispatch import ToolDispatcher
from go_guardian.llm.base import LLMProvider, Msg
from go_guardian.agent.prompts import load_test_gen_system


class TestWorker:
    def __init__(
        self,
        llm: LLMProvider,
        tools: ToolDispatcher,
        max_iters: int = 3,
    ) -> None:
        self._llm = llm
        self._tools = tools
        self._max_iters = max_iters

    def run(self, target: TestTarget, ctx: Context) -> TestWorkerOutput:
        """
        Agentic gen→write→run→fix loop for a single TestTarget.
        
        Stops when: all pass | max_iters | tier-3 skip | error_loop
        coverage_delta + mutation_score set to 0.0 (measured in E5 eval, not runtime).
        """
        # ── Tier check ────────────────────────────────────────────────────
        if target.tier == 3:
            return TestWorkerOutput(
                target=target.func,
                status="fail",
                iterations_used=0,
                coverage_delta=0.0,
                mutation_score=0.0,
                errors=["Tier-3 handler (gin.Context): skipped (requires mock). Documented in Failure Analysis."],
            )

        # ── Get function source ───────────────────────────────────────────
        func_source = self._get_func_source(target)
        if not func_source:
            return TestWorkerOutput(
                target=target.func,
                status="fail",
                iterations_used=0,
                coverage_delta=0.0,
                mutation_score=0.0,
                errors=[f"Could not read source for {target.func} in {target.file}"],
            )

        # ── Determine test file path ──────────────────────────────────────
        test_path = self._test_path(target.file)

        # ── Agentic loop ──────────────────────────────────────────────────
        messages: list[Msg] = []
        errors: list[str] = []
        last_test_code = ""

        user_prompt = (
            f"Generate a unit test for this Go function:\n\n"
            f"```go\n{func_source}\n```\n\n"
            f"The test file should be at: `{test_path}`\n"
            f"Package: `{self._package_name(target.file)}`\n"
            "Return ONLY the Go source code."
        )
        messages.append(Msg(role="user", text=user_prompt))

        for iteration in range(1, self._max_iters + 1):
            # Check stopping condition
            if ctx.tracker.stopping_reason():
                break

            # Generate or fix
            resp = self._llm.complete(
                system=load_test_gen_system(),
                messages=messages,
                max_tokens=1024,
            )
            ctx.tracker.record_usage(resp.usage)
            ctx.tracker.iterations += 1

            test_code = resp.text.strip()
            # Strip markdown fences if model wraps in ```go
            if test_code.startswith("```"):
                lines = test_code.split("\n")
                test_code = "\n".join(
                    l for l in lines
                    if not l.startswith("```")
                )
            last_test_code = test_code

            # Write test file (guard enforced inside write_test_file)
            write_outcome = self._tools.call("write_test_file", path=test_path, content=test_code)
            if not write_outcome.ok:
                error_msg = f"iter {iteration}: write failed — {write_outcome.error}"
                errors.append(error_msg)
                messages.append(Msg(role="assistant", text=test_code))
                messages.append(Msg(role="user", text=f"Write failed: {write_outcome.error}\nFix the test code."))
                continue

            # Run tests
            package_dir = os.path.dirname(target.file) or "."
            run_outcome = self._tools.call("run_tests", package_or_file=f"./{package_dir}/...")
            if not run_outcome.ok:
                error_msg = f"iter {iteration}: run_tests tool error — {run_outcome.error}"
                errors.append(error_msg)
                break

            result = run_outcome.value
            if isinstance(result, str):
                import json
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    errors.append(f"iter {iteration}: could not parse test output")
                    break

            if result.get("passed", False):
                return TestWorkerOutput(
                    target=target.func,
                    status="pass",
                    iterations_used=iteration,
                    coverage_delta=0.0,
                    mutation_score=0.0,
                    errors=[],
                )
            else:
                # Test failed — ask LLM to fix
                compile_output = str(result.get("output", ""))[:500]
                errors.append(f"iter {iteration}: {compile_output}")
                messages.append(Msg(role="assistant", text=test_code))
                messages.append(Msg(
                    role="user",
                    text=f"Tests failed:\n```\n{compile_output}\n```\nFix the test code to compile and pass."
                ))

        return TestWorkerOutput(
            target=target.func,
            status="fail",
            iterations_used=min(self._max_iters, len(errors)),
            coverage_delta=0.0,
            mutation_score=0.0,
            errors=errors[:5],  # cap errors list
        )

    def _get_func_source(self, target: TestTarget) -> str:
        """Đọc source file và trả phần liên quan đến function."""
        outcome = self._tools.call("read_file", path=target.file)
        if not outcome.ok:
            return ""
        content = str(outcome.value or "")
        # Trả full file — LLM sẽ focus vào function cần test
        # (có thể optimize sau bằng cách extract chính xác function body)
        return content[:3000]  # cap để tiết kiệm tokens

    def _test_path(self, source_file: str) -> str:
        """Tính path test file từ source file. Ví dụ: internal/service/shorten.go → internal/service/shorten_guardian_test.go"""
        base = source_file.rsplit(".", 1)[0]  # bỏ .go
        return f"{base}_guardian_test.go"

    def _package_name(self, source_file: str) -> str:
        """Đoán package name từ directory name."""
        return os.path.basename(os.path.dirname(source_file)) or "main"
```

---

## S4.2 — Guard end-to-end test

TestWorker phải không bao giờ ghi source file `.go`. Kiểm tra thủ công:

```python
# Thêm vào test file hoặc verify thủ công
from go_guardian.tools.writetest import write_test_file

# Thử ghi source file → phải REJECT
result = write_test_file("internal/service/shorten.go", "package service\n")
assert result["success"] is False, f"GUARD FAILED: wrote to source file!"
assert "GUARD REJECTED" in result["message"]
print("S4.2 guard end-to-end: OK ✅")
```

AC: source file không bị modify, guard reject rõ ràng.

---

## Update `AgentLoop.run` để tích hợp TestWorker + Aggregator

Sửa `agent/loop.py` để:

1. Thêm TestWorker step sau ReviewWorker (trừ `--no-tests`)
2. Gọi Aggregator.build để tạo Report
3. Trả `Report` thay vì `tuple[Context, StoppingReason]`

```python
# agent/loop.py — thêm imports + sửa __init__ và run

from go_guardian.agent.test_worker import TestWorker
from go_guardian.agent.report import Aggregator, Report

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
        """
        Full agent loop. Returns Report — always (stopping_reason encoded in report).
        """
        tracker = BudgetTracker(
            tokens_budget=self._config.tokens_budget,
            wall_clock_timeout=self._config.wall_clock_timeout,
            max_iterations=self._config.max_iterations,
        )

        # Step 1: get diff
        diff_outcome = self._dispatcher.call("git_diff", base=self._config.base or "origin/main")
        if not diff_outcome.ok:
            ctx = Context(diff="", file_diffs=[], changed_funcs=[], tracker=tracker)
            return self._aggregator.build(ctx, "tool_error_loop")

        diff_text = str(diff_outcome.value or "")

        # Step 2: parse diff
        file_diffs = parse_diff(diff_text)
        changed = self._adapter.changed_funcs(file_diffs, repo_root)
        ctx = Context(diff=diff_text, file_diffs=file_diffs, changed_funcs=changed, tracker=tracker)

        if (reason := ctx.tracker.stopping_reason()):
            return self._aggregator.build(ctx, reason)

        # Step 3: plan
        ctx.plan = self._orchestrator.plan(ctx)

        if (reason := ctx.tracker.stopping_reason()):
            return self._aggregator.build(ctx, reason)

        # Step 4: review
        ctx.findings = self._review_worker.review(ctx)

        if (reason := ctx.tracker.stopping_reason()):
            return self._aggregator.build(ctx, reason)

        # Step 5: test worker (skip if --no-tests)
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
```

---

## Update `cli.py` — dùng Report + exit_code

Sửa `cli.py` để dùng `Report` từ `AgentLoop.run`:

```python
@app.command()
def review(...) -> None:
    ...
    report: Report = loop.run(repo_root=os.getcwd())

    # Write report
    output_path = Path(cfg_with_base.output_path or "report.md")
    output_path.write_text(report.to_markdown(), encoding="utf-8")

    typer.echo(f"[go-guardian] Done → {output_path}")
    typer.echo(f"[go-guardian] Findings: {len(report.findings)}")
    typer.echo(f"[go-guardian] Stopping reason: {report.stopping_reason}")

    exit_code = report.exit_code(strict)
    if exit_code != 0:
        sys.exit(exit_code)
```

---

## Gate M4 — Verify

```bash
# Check 1: Report renders correctly
python3 -c "
from go_guardian.agent.report import Report, Aggregator
from go_guardian.agent.types import Finding
from go_guardian.agent.context import BudgetTracker

r = Report(
    findings=[Finding(file='x.go', line=1, severity='high', category='security', message='test bug')],
    test_results=[],
    stopping_reason='success',
    tracking=BudgetTracker(),
)
md = r.to_markdown()
assert all(s in md for s in ['## Summary', '## Findings', '## Tests', '## Coverage', '## Stopping Reason'])
assert r.exit_code(strict=True) == 1
assert r.exit_code(strict=False) == 0
print('Report: OK ✅')
"

# Check 2: S4.2 guard
python3 -c "
from go_guardian.tools.writetest import write_test_file
result = write_test_file('internal/service/shorten.go', 'package service\n')
assert result['success'] is False
print('Guard end-to-end: OK ✅')
"

# Check 3: Tier-3 skip
python3 -c "
from go_guardian.agent.test_worker import TestWorker
from go_guardian.agent.types import TestTarget
from go_guardian.agent.context import BudgetTracker, Context
from unittest.mock import MagicMock

worker = TestWorker(llm=MagicMock(), tools=MagicMock(), max_iters=3)
ctx = Context(diff='', file_diffs=[], changed_funcs=[], tracker=BudgetTracker())
target = TestTarget(func='HandleShorten', file='internal/handler/shorten.go', tier=3)
result = worker.run(target, ctx)
assert result.status == 'fail'
assert 'Tier-3' in result.errors[0]
print('Tier-3 skip: OK ✅')
"

# Check 4: R3 — tier-1 GenerateCode (full integration — cần bookmark-management)
# Chạy từ bookmark-management directory
cd /path/to/bookmark-management
go-guardian review --base HEAD~1
cat report.md
# Phải: report.md đủ 5 sections, không crash
```

---

## Pre-E5 check: Verify BUG-01 bắt được

Trước khi chạy E5, verify prompt bắt được URL binding pattern với đúng commit SHA.

Từ `bench/manifest.yaml`, lấy SHA của commit chứa BUG-01. Checkout commit đó và chạy:

```bash
cd /path/to/bookmark-management
git checkout <BUG-01-commit-SHA>        # commit có binding:"url"
git diff HEAD~1 -- internal/handler/shorten.go  # verify diff có dòng 29

# Chạy review với diff đó
go-guardian review --no-tests --base HEAD~1
cat report.md | grep -A5 "shorten.go"
```

Nếu BUG-01 không xuất hiện → tune `review_system.txt` trước E5:

- Thêm example cụ thể hơn về `binding:"url"` vs `binding:"required,http_url"`
- Nhấn mạnh: "Always check Gin binding tags for security-sensitive fields"

---

## Báo cáo kết thúc session

```
## E4 Complete — Gate M4 Status

### Stories
- [x] S4.3 Aggregator + Report.to_markdown (5 sections)
- [x] S4.4 Report.exit_code(strict)
- [x] test_gen_system.txt prompt
- [x] S4.1 TestWorker.run (gen→write→run→fix, max_iters=3)
- [x] S4.2 Guard end-to-end (source file rejected)
- [x] AgentLoop updated: TestWorker + Aggregator + return Report
- [x] CLI updated: uses report.exit_code(strict)

### Gate M4
- [x] `go-guardian review --base HEAD~1` → report.md (5 sections) ✅
- [x] No crash ✅
- [x] exit_code works (strict mode) ✅
- [x] R3: tier-1 GenerateCode gen + compile: <PASS/FAIL>

### BUG-01 Pre-E5 check
<Đã thấy URL binding finding? yes/no>
<Nếu no: note prompt tuning cần thiết>

### Decisions / Blockers
<Nếu có>

### Ready for E5?
Chờ xác nhận trước khi tiếp tục.
```

**KHÔNG tự ý bắt đầu E5.** Dừng và chờ xác nhận.