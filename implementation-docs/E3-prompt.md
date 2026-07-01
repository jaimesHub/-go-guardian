# E3 Prompt — go-guardian Agent Loop + Orchestrator + Review

## Vai trò & phạm vi

Nhiệm vụ session này: **fix 2 contract issues từ E2 + hoàn thành Epic 3 (S3.1–S3.5) + wire CLI** và xác nhận **Gate M3**.  
Không triển khai E4 (TestWorker/Aggregator/Report) cho dù E3 gợi ý bước tiếp.

---

## Đọc trước khi code (bắt buộc)

1. `@planning/TECHNICAL_DESIGN.md` §5 (domain types: `Finding`, `Plan`, `TestTarget`, `StoppingReason`) → §6 (`BudgetTracker`, `Context`) → §8 (agent loop flow)
2. `@planning/PLANNING.md` §2 E3 stories + AC → §3 Gate M3

---

## Prerequisites — Làm TRƯỚC mọi story E3

### Prereq 1 — Real API call S2.4 (chưa done từ E2)

```bash
source .venv/bin/activate
python3 -c "
from go_guardian.config import load_config
from go_guardian.llm.anthropic import AnthropicProvider
from go_guardian.llm.base import Msg

cfg = load_config()
p = AnthropicProvider(cfg)
resp = p.complete(
    system='You are a test assistant.',
    messages=[Msg(role='user', text='Reply with exactly the two words: API OK')],
    max_tokens=20,
)
print(f'text: {repr(resp.text)}')
print(f'stop_reason: {resp.stop_reason}')
print(f'tokens: {resp.usage.input_tokens}+{resp.usage.output_tokens}')
assert resp.stop_reason in ('end_turn', 'max_tokens')
print('S2.4 real API: PASS ✅')
"
```

Nếu fail → debug AnthropicProvider trước, không tiếp tục.

### Prereq 2 — Fix `GoAdapter.run_tests` return type (contract mismatch E2)

`TECHNICAL_DESIGN §4` quy định: `run_tests → TestRunResult` (không phải `dict`).

Sửa `agent/adapter.py`:

```python
# Import TestRunResult từ agent/types.py (sẽ tạo ở S3.1)
from go_guardian.agent.types import TestRunResult

class GoAdapter:
    ...
    def run_tests(self, target: str = "./...") -> TestRunResult:
        outcome = self._dispatcher.call("run_tests", package_or_file=target)
        if not outcome.ok:
            return TestRunResult(passed=False, output=outcome.error or "", coverage=None, duration=0.0)
        value = outcome.value
        if isinstance(value, str):
            import json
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
```

**Note:** `TestRunResult` được định nghĩa trong `agent/types.py` (S3.1 tạo). Nếu circular import xảy ra → dùng `if TYPE_CHECKING` import.

### Prereq 3 — Setup repo để test Gate M3

`go-guardian review --no-tests` cần một git repo thật với Go files và có diff. Hai lựa chọn:

**Option A (khuyến nghị): Clone bookmark-management**

```bash
cd /Users/khanhdq/Working/
git clone https://github.com/jaimesHub/bookmark-management
cd bookmark-management
git log --oneline -3   # xem commits
```

**Option B: Init go-guardian làm test repo**

```bash
cd /Users/khanhdq/Working/go-guardian
git init
git add .
git commit -m "initial commit"
# Tạo test file Go với 1 thay đổi để có diff
mkdir -p testdata
cat > testdata/sample.go << 'EOF'
package testdata

import "fmt"

func Greet(name string) string {
    return fmt.Sprintf("Hello, %s!", name)
}
EOF
git add testdata/
git commit -m "add testdata"
# Tạo branch với thay đổi
git checkout -b test-branch
echo '// modified' >> testdata/sample.go
git add . && git commit -m "modify sample"
# Run từ đây với --base main
```

Ghi lựa chọn vào `implementation-logs/DECISIONS.md`.

---

## `agent/types.py` — Implement TRƯỚC mọi story khác

Tất cả domain types E3-E4 sống ở đây. Đây là **contract cứng từ TECHNICAL_DESIGN §5**:

```python
# src/go_guardian/agent/types.py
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
    suggestion: str = ""    # GỢI Ý dạng string — KHÔNG BAO GIỜ auto-apply vào source

@dataclass
class TestTarget:
    func: str               # tên function
    file: str               # path tương đối từ repo root
    tier: int               # 1=pure, 2=service+mock, 3=handler(stretch)

@dataclass
class TestRunResult:
    passed: bool
    output: str
    coverage: float | None
    duration: float

@dataclass
class TestWorkerOutput:     # filled in E4
    target: str
    status: Literal["pass", "fail"]
    iterations_used: int
    coverage_delta: float
    mutation_score: float
    errors: list[str] = field(default_factory=list)

@dataclass
class Plan:
    review_categories: list[str]        # e.g. ["security", "correctness"]
    test_targets: list[TestTarget]      # list[TestTarget] KHÔNG phải list[str]
```

**Verify:**

```bash
python3 -c "
from go_guardian.agent.types import (
    Finding, TestTarget, TestRunResult, TestWorkerOutput, Plan, StoppingReason
)
f = Finding(file='main.go', line=10, severity='high', category='security', message='test')
t = TestTarget(func='Foo', file='main.go', tier=1)
p = Plan(review_categories=['security'], test_targets=[t])
print('agent/types.py: OK ✅')
"
```

---

## S3.1 — `Context` + `BudgetTracker` (`agent/context.py`)

```python
# src/go_guardian/agent/context.py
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
    # ─── Limits (từ AgentConfig) ───────────────────────────────────────────
    tokens_budget: int = 100_000
    wall_clock_timeout: float = 300.0
    max_iterations: int = 30
    max_consecutive_errors: int = 3
    # ─── Live counters ─────────────────────────────────────────────────────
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
        """Check theo thứ tự: budget → timeout → max_iter → error_loop → None."""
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
```

**BudgetTracker implements TrackerProtocol tự nhiên** (có `record_tool(name, ok)`) → ToolDispatcher nhận được mà không cần import BudgetTracker.

---

## S3.5 — `agent/prompts/` (làm TRƯỚC S3.3 và S3.4)

Prompt là input cho ReviewWorker và Orchestrator. Làm sớm để test thủ công dễ hơn.

### `agent/prompts/review_system.txt`

```
You are an expert Go code reviewer. Analyze the provided git diff and identify real bugs, security issues, and correctness problems.

## Role
You have deep expertise in:
- Go idioms, error handling patterns, and common pitfalls
- Gin web framework: binding validators, middleware, context usage
- go-playground/validator v10: tag syntax and validation rules
- Common web API security issues: input validation, injection, data exposure

## Output Format
Return ONLY a JSON array of findings (no other text, no markdown fences):
[
  {
    "file": "relative/path/to/file.go",
    "line": <line number where the issue appears>,
    "severity": "<critical|high|medium|low>",
    "category": "<security|correctness|performance|testing|style>",
    "message": "<clear description of the bug or issue>",
    "suggestion": "<concrete suggestion to fix it>"
  }
]

Return [] if no issues found. Never return null or non-array JSON.

## Constraints
- Report only REAL bugs and security issues, not style preferences
- Focus on CHANGED lines in the diff (context lines are background only)
- Line numbers must correspond to the file as shown in the diff (+++ header)
- Suggestions are text descriptions only — never modify code directly

## Common Go/Gin Issues

### Gin Binding Validators (CRITICAL to check)
- `binding:"url"` — VALID but only checks URL format, does NOT enforce http/https scheme
- `binding:"http_url"` — enforces http/https scheme (use for security-sensitive URL fields)
- `binding:"required"` — field must be present AND non-empty
- Missing `binding:"required"` on mandatory fields allows empty/zero values
- Example bug: `URL string \`json:"url" binding:"url"\`` — should be `binding:"required,http_url"` to enforce scheme

### Error Handling
- Errors returned but not checked by caller
- `if err != nil` blocks that silently continue instead of returning

### Nil Pointer Risks
- Pointer fields accessed without nil check after parsing

## Few-Shot Example

Diff showing:
```

- URL string `json:"url" binding:"required"`

- URL string `json:"url" binding:"url"`

```

Finding:
```json
[{
  "file": "internal/handler/shorten.go",
  "line": 29,
  "severity": "high",
  "category": "security",
  "message": "URL binding changed from 'required' to 'url': missing 'required' allows empty URLs, and 'url' does not enforce http/https scheme",
  "suggestion": "Use binding:\"required,http_url\" to enforce both presence and valid HTTP/HTTPS scheme"
}]
```

```

### `agent/prompts/plan_system.txt`

```

You are a Go code review planner. Given information about changed functions in a Go diff, decide:

1. Which review categories to focus on
2. Which functions are worth generating unit tests for

## Output Format

Return ONLY valid JSON (no other text):
{
  "review_categories": ["security", "correctness", "performance", "testing", "style"],
  "test_targets": [
    {"func": "FunctionName", "file": "relative/path/to/file.go", "tier": 1}
  ]
}

## Tier Assignment

- tier 1: pure utility functions (no DB/HTTP/time/external I/O) — best candidates
- tier 2: service-layer functions with dependencies — harder but possible
- tier 3: HTTP handlers with gin.Context — skip for now

## Rules

- Include all categories unless the diff is clearly limited in scope
- Only include test_targets for functions that appear in the provided changed_funcs list
- Prefer tier-1 functions (pure_candidate=true) for test generation
- Return empty test_targets [] if no suitable candidates found

```

### `agent/prompts/__init__.py` — loader

```python
# src/go_guardian/agent/prompts/__init__.py
from pathlib import Path

_DIR = Path(__file__).parent


def load_review_system() -> str:
    return (_DIR / "review_system.txt").read_text(encoding="utf-8")


def load_plan_system() -> str:
    return (_DIR / "plan_system.txt").read_text(encoding="utf-8")

```

---

## S3.3 — `Orchestrator.plan` (`agent/orchestrator.py`)

One-shot LLM call → JSON `Plan`. Fail → DEFAULT plan, không crash.

```python
# src/go_guardian/agent/orchestrator.py
from __future__ import annotations
import json
from go_guardian.agent.types import Plan, TestTarget
from go_guardian.agent.context import Context
from go_guardian.llm.base import LLMProvider, Msg
from go_guardian.agent.prompts import load_plan_system


_DEFAULT_CATEGORIES = ["security", "correctness", "performance", "testing", "style"]


def _default_plan(ctx: Context) -> Plan:
    """Fallback nếu LLM không trả JSON hợp lệ."""
    targets = [
        TestTarget(func=cf.name, file=cf.file, tier=1)
        for cf in ctx.changed_funcs
        if cf.pure_candidate
    ]
    return Plan(review_categories=_DEFAULT_CATEGORIES, test_targets=targets)


class Orchestrator:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def plan(self, ctx: Context) -> Plan:
        """One-shot: LLM → JSON Plan. JSON fail → DEFAULT plan."""
        # Tóm tắt changed_funcs để đưa vào prompt
        funcs_summary = "\n".join(
            f"- {cf.name} ({cf.file}, pure={cf.pure_candidate}): {cf.signature}"
            for cf in ctx.changed_funcs[:20]  # cap 20
        )

        user_msg = (
            f"Changed functions in this diff:\n{funcs_summary}\n\n"
            f"Diff preview (first 500 chars):\n{ctx.diff[:500]}\n\n"
            "Return a JSON plan for reviewing and testing these changes."
        )

        resp = self._provider.complete(
            system=load_plan_system(),
            messages=[Msg(role="user", text=user_msg)],
            max_tokens=512,
        )
        ctx.tracker.record_usage(resp.usage)
        ctx.tracker.iterations += 1

        # Parse JSON → Plan
        try:
            raw = resp.text.strip()
            # Strip markdown fences nếu model trả về ```json ... ```
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            data = json.loads(raw)
            targets = [
                TestTarget(
                    func=t["func"],
                    file=t.get("file", ""),
                    tier=t.get("tier", 1),
                )
                for t in data.get("test_targets", [])
            ]
            return Plan(
                review_categories=data.get("review_categories", _DEFAULT_CATEGORIES),
                test_targets=targets,
            )
        except (json.JSONDecodeError, KeyError, TypeError):
            # JSON hỏng → DEFAULT, không crash
            return _default_plan(ctx)
```

---

## S3.4 — `ReviewWorker.review` (`agent/review_worker.py`)

One-shot: đọc context files nếu cần → 1 LLM call → `Finding[]`.  
AC bắt buộc: với diff chứa **BUG-01** (`internal/handler/shorten.go:29`), emit `Finding` đúng file + severity high.

```python
# src/go_guardian/agent/review_worker.py
from __future__ import annotations
import json
from go_guardian.agent.types import Finding
from go_guardian.agent.context import Context
from go_guardian.agent.dispatch import ToolDispatcher
from go_guardian.llm.base import LLMProvider, Msg
from go_guardian.agent.prompts import load_review_system


class ReviewWorker:
    def __init__(self, provider: LLMProvider, dispatcher: ToolDispatcher) -> None:
        self._provider = provider
        self._dispatcher = dispatcher

    def review(self, ctx: Context) -> list[Finding]:
        """
        One-shot review: đọc context → 1 LLM call → Finding[].
        LLM JSON fail → retry 1 lần; vẫn fail → [].
        """
        # Build context message với diff + function summaries
        funcs_info = "\n".join(
            f"## {cf.name} ({cf.file}:{cf.start_line}-{cf.end_line})\n"
            f"Signature: {cf.signature}\n"
            f"Body:\n{cf.body[:300]}"
            for cf in ctx.changed_funcs[:10]  # limit tokens
        )

        # Optionally đọc surrounding context cho files trong diff
        file_contexts = self._gather_file_contexts(ctx)

        user_msg = (
            f"Review the following Go diff:\n\n"
            f"```diff\n{ctx.diff[:3000]}\n```\n\n"
            f"Changed functions:\n{funcs_info}\n\n"
        )
        if file_contexts:
            user_msg += f"File context:\n{file_contexts}\n\n"
        user_msg += "Return findings as JSON array."

        findings = self._call_with_retry(user_msg, ctx, retries=1)
        return findings

    def _gather_file_contexts(self, ctx: Context) -> str:
        """Đọc 50 lines xung quanh hunk từ mỗi file để cung cấp context."""
        contexts = []
        seen_files = set()
        for fd in ctx.file_diffs[:3]:  # max 3 files
            if fd.file in seen_files or not fd.file.endswith(".go"):
                continue
            seen_files.add(fd.file)
            outcome = self._dispatcher.call("read_file", path=fd.file)
            if outcome.ok and outcome.value:
                content = str(outcome.value)
                contexts.append(f"=== {fd.file} ===\n{content[:1000]}")
        return "\n\n".join(contexts)

    def _call_with_retry(
        self, user_msg: str, ctx: Context, retries: int
    ) -> list[Finding]:
        for attempt in range(retries + 1):
            if attempt > 0:
                user_msg += "\n\nPrevious response was not valid JSON. Return ONLY a JSON array."

            resp = self._provider.complete(
                system=load_review_system(),
                messages=[Msg(role="user", text=user_msg)],
                max_tokens=2048,
            )
            ctx.tracker.record_usage(resp.usage)
            ctx.tracker.iterations += 1

            try:
                raw = resp.text.strip()
                if raw.startswith("```"):
                    parts = raw.split("```")
                    raw = parts[1] if len(parts) > 1 else raw
                    if raw.startswith("json"):
                        raw = raw[4:]
                data = json.loads(raw)
                if not isinstance(data, list):
                    continue
                findings = []
                for item in data:
                    try:
                        findings.append(Finding(
                            file=item["file"],
                            line=int(item["line"]),
                            severity=item.get("severity", "medium"),
                            category=item.get("category", "correctness"),
                            message=item["message"],
                            suggestion=item.get("suggestion", ""),
                        ))
                    except (KeyError, ValueError, TypeError):
                        continue
                return findings
            except (json.JSONDecodeError, ValueError):
                continue

        return []  # cả 2 lần fail → trả []
```

---

## S3.2 — `AgentLoop.run` + 5 stopping conditions (`agent/loop.py`)

```python
# src/go_guardian/agent/loop.py
from __future__ import annotations
from go_guardian.agent.types import StoppingReason
from go_guardian.agent.context import Context, BudgetTracker
from go_guardian.agent.dispatch import ToolDispatcher
from go_guardian.agent.adapter import LanguageAdapter
from go_guardian.agent.orchestrator import Orchestrator
from go_guardian.agent.review_worker import ReviewWorker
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
        self._dispatcher = dispatcher
        self._adapter = adapter

    def run(self, repo_root: str) -> tuple[Context, StoppingReason]:
        """
        Main agent loop for review task.
        Returns (Context, StoppingReason) — always terminates.
        """
        # ── Step 1: Get diff ──────────────────────────────────────────────
        tracker = BudgetTracker(
            tokens_budget=self._config.tokens_budget,
            wall_clock_timeout=self._config.wall_clock_timeout,
            max_iterations=self._config.max_iterations,
        )

        diff_outcome = self._dispatcher.call(
            "git_diff", base=self._config.base or "origin/main"
        )
        if not diff_outcome.ok:
            ctx = Context(diff="", file_diffs=[], changed_funcs=[], tracker=tracker)
            return ctx, "tool_error_loop"

        diff_text = str(diff_outcome.value or "")

        # ── Step 2: Parse diff ────────────────────────────────────────────
        file_diffs = parse_diff(diff_text)
        changed = self._adapter.changed_funcs(file_diffs, repo_root)

        ctx = Context(
            diff=diff_text,
            file_diffs=file_diffs,
            changed_funcs=changed,
            tracker=tracker,
        )

        # ── Stopping check after parse ────────────────────────────────────
        if (reason := ctx.tracker.stopping_reason()):
            return ctx, reason

        # ── Step 3: Plan ──────────────────────────────────────────────────
        ctx.plan = self._orchestrator.plan(ctx)

        if (reason := ctx.tracker.stopping_reason()):
            return ctx, reason

        # ── Step 4: Review ────────────────────────────────────────────────
        ctx.findings = self._review_worker.review(ctx)

        if (reason := ctx.tracker.stopping_reason()):
            return ctx, reason

        # ── Step 5: Test worker (E4 — skip for --no-tests) ───────────────
        # TestWorker implemented in E4.
        # For now: no_tests mode or placeholder.

        return ctx, "success"
```

---

## Wire CLI `review` command

Cập nhật `cli.py` để gọi `AgentLoop.run`:

```python
# src/go_guardian/cli.py
from __future__ import annotations
import os
import sys
import json
import typer
from pathlib import Path
from typing import Optional

app = typer.Typer(name="go-guardian", help="AI-powered Go code review and test generation agent.", no_args_is_help=True)


@app.command()
def review(
    base: str = typer.Option("origin/main", "--base", help="Base branch/commit to diff against."),
    strict: bool = typer.Option(False, "--strict", help="Exit 1 if any high/critical finding."),
    no_tests: bool = typer.Option(False, "--no-tests", help="Skip test generation."),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Path to write report.md."),
) -> None:
    """Review Go code changes and optionally generate unit tests."""
    from go_guardian.config import load_config, AgentConfig
    from go_guardian.llm.anthropic import AnthropicProvider
    from go_guardian.agent.dispatch import ToolDispatcher
    from go_guardian.agent.context import BudgetTracker
    from go_guardian.agent.adapter import GoAdapter
    from go_guardian.agent.loop import AgentLoop

    cfg = load_config(
        strict=strict,
        no_tests=no_tests,
        output_path=output,
    )
    # Store base in config for AgentLoop (add field to AgentConfig if needed)
    # Workaround: pass base via env or extend config
    cfg_with_base = AgentConfig(
        provider=cfg.provider,
        model=cfg.model,
        tokens_budget=cfg.tokens_budget,
        wall_clock_timeout=cfg.wall_clock_timeout,
        max_iterations=cfg.max_iterations,
        test_worker_max_iters=cfg.test_worker_max_iters,
        strict=strict,
        no_tests=no_tests,
        output_path=output,
    )
    # Store base in config — need to add field or use different mechanism
    # Simple approach: monkey-patch for now
    cfg_with_base.base = base  # type: ignore

    provider = AnthropicProvider(cfg_with_base)

    # BudgetTracker implements TrackerProtocol
    tracker = BudgetTracker(
        tokens_budget=cfg_with_base.tokens_budget,
        wall_clock_timeout=cfg_with_base.wall_clock_timeout,
        max_iterations=cfg_with_base.max_iterations,
    )
    dispatcher = ToolDispatcher(tracker=tracker)
    adapter = GoAdapter(dispatcher=dispatcher)

    loop = AgentLoop(
        config=cfg_with_base,
        provider=provider,
        dispatcher=dispatcher,
        adapter=adapter,
    )

    repo_root = os.getcwd()
    typer.echo(f"[go-guardian] Reviewing {repo_root} (base={base})")

    ctx, reason = loop.run(repo_root=repo_root)

    # Output findings JSON (full report in E4)
    findings_data = [
        {
            "file": f.file, "line": f.line,
            "severity": f.severity, "category": f.category,
            "message": f.message, "suggestion": f.suggestion,
        }
        for f in ctx.findings
    ]

    output_path = Path(cfg_with_base.output_path or "report.md")
    output_path.write_text(
        f"# go-guardian Review\n\n"
        f"**Stopping reason:** {reason}\n\n"
        f"**Findings ({len(ctx.findings)}):**\n\n"
        + json.dumps(findings_data, indent=2)
        + "\n"
    )

    typer.echo(f"[go-guardian] Done: {len(ctx.findings)} findings → {output_path}")
    typer.echo(f"[go-guardian] Stopping reason: {reason}")

    if strict and any(f.severity in ("high", "critical") for f in ctx.findings):
        sys.exit(1)
```

**Note:** `AgentConfig` cần thêm `base: str = "origin/main"` field. Sửa `config.py`:

```python
@dataclass
class AgentConfig:
    ...
    base: str = "origin/main"   # thêm field này
```

---

## Tests bắt buộc E3 — `tests/test_loop.py`

5 stopping conditions mỗi condition 1 test. **Bắt buộc** per PLANNING §5.

```python
# tests/test_loop.py
"""
Tests cho 5 stopping conditions của AgentLoop/BudgetTracker.
Dùng mock để không tốn token thật.
"""
import time
import pytest
from unittest.mock import MagicMock, patch
from go_guardian.agent.context import BudgetTracker, Context
from go_guardian.agent.types import StoppingReason
from go_guardian.llm.base import Usage


class TestBudgetExhausted:
    def test_budget_exhausted_when_tokens_exceed_limit(self):
        tracker = BudgetTracker(tokens_budget=100)
        tracker.record_usage(Usage(input_tokens=60, output_tokens=50))  # 110 total > 100
        assert tracker.stopping_reason() == "budget_exhausted"

    def test_not_exhausted_when_under_budget(self):
        tracker = BudgetTracker(tokens_budget=1000)
        tracker.record_usage(Usage(input_tokens=100, output_tokens=50))  # 150 < 1000
        assert tracker.stopping_reason() is None


class TestTimeout:
    def test_timeout_when_elapsed_exceeds_limit(self):
        tracker = BudgetTracker(wall_clock_timeout=0.001)  # 1ms timeout
        time.sleep(0.01)  # sleep 10ms
        assert tracker.stopping_reason() == "timeout"

    def test_not_timeout_when_within_limit(self):
        tracker = BudgetTracker(wall_clock_timeout=300.0)
        assert tracker.stopping_reason() is None


class TestMaxIterations:
    def test_max_iterations_reached(self):
        tracker = BudgetTracker(max_iterations=3)
        tracker.iterations = 3  # set to limit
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
        tracker.record_tool("git_diff", ok=True)   # reset
        tracker.record_tool("git_diff", ok=False)  # only 1 consecutive now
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
        assert tracker.stopping_reason() is None  # None → caller sets "success"


class TestPriorityOrder:
    def test_budget_takes_priority_over_timeout(self):
        """budget_exhausted deve ter prioridade sobre timeout."""
        tracker = BudgetTracker(tokens_budget=10, wall_clock_timeout=0.001)
        tracker.record_usage(Usage(input_tokens=10, output_tokens=5))  # budget exceeded
        time.sleep(0.01)  # timeout also exceeded
        # budget is checked first
        assert tracker.stopping_reason() == "budget_exhausted"
```

### Chạy tests

```bash
pytest tests/test_loop.py -v
# Phải: 10/10 PASS (hoặc gần đó)
```

---

## Gate M3 — Verify trước khi báo xong

```bash
# Check 1: types OK
python3 -c "
from go_guardian.agent.types import Finding, Plan, TestTarget, StoppingReason
from go_guardian.agent.context import BudgetTracker, Context
print('Types: OK ✅')
"

# Check 2: BudgetTracker implements TrackerProtocol
python3 -c "
from go_guardian.agent.context import BudgetTracker
from go_guardian.agent.dispatch import TrackerProtocol
tracker = BudgetTracker()
assert isinstance(tracker, TrackerProtocol), 'BudgetTracker must satisfy TrackerProtocol'
print('TrackerProtocol: OK ✅')
"

# Check 3: stopping conditions tests
pytest tests/test_loop.py -v

# Check 4: THE GATE — review --no-tests outputs findings
# Phải chạy TỪ một Go git repo (bookmark-management hoặc test repo từ Prereq 3)
cd /path/to/your-go-repo     # ← sửa đường dẫn
go-guardian review --no-tests --base HEAD~1   # hoặc --base main nếu có diff
# Phải: không crash, output report.md với findings JSON
cat report.md
```

---

## Báo cáo kết thúc session

```
## E3 Complete — Gate M3 Status

### Prerequisites
- [x] S2.4 real API call: OK (tokens: X+Y)
- [x] GoAdapter.run_tests → TestRunResult: fixed
- [x] Test repo setup: <bookmark-management | go-guardian test branch>

### Stories
- [x] agent/types.py — domain types
- [x] S3.1 Context + BudgetTracker
- [x] S3.5 prompts/ (review_system.txt, plan_system.txt)
- [x] S3.3 Orchestrator.plan (JSON + DEFAULT fallback)
- [x] S3.4 ReviewWorker.review (LLM one-shot)
- [x] S3.2 AgentLoop.run + 5 stopping conditions
- [x] CLI wired

### Tests
- [x] test_loop.py: X/10 PASS

### Gate M3
- [x] Stopping conditions tests PASS ✅
- [x] `go-guardian review --no-tests` runs without crash ✅
- [x] report.md produced ✅
- [x] Findings JSON (X findings found)

### BUG-01 Status
<Nếu đã thấy Finding tại internal/handler/shorten.go → note lại>
<Nếu chưa → note để tune prompt sau>

### Decisions / Blockers
<Liệt kê nếu có>

### Ready for E4?
Chờ xác nhận trước khi tiếp tục.
```

**KHÔNG tự ý bắt đầu E4.** Dừng và chờ xác nhận.