# TECHNICAL_DESIGN.md — go-guardian Code Contracts

> **Vai trò:** Đây là *hợp đồng code* (reference doc) cho implementation phase. Dev agent đọc file này làm context để gen code từng story trong `PLANNING.md`. Mọi data structure / signature ở đây là **nguồn sự thật** — story nào lệch contract thì sửa contract trước, không sửa lén trong code.
>
> Bổ sung (không thay thế) `ARCHITECTURE.md` (concept) và `TOOL_INTERFACE.md` (tool I/O). File này concretize chúng thành Python contracts.
>
> **Stack:** Python 3.12+ · Anthropic SDK · FastMCP · tree-sitter-go · Typer. Agent loop viết từ đầu.

---

## 1. Layout ↔ trách nhiệm

```
src/go_guardian/
├── cli.py            # Typer entrypoint → dựng AgentLoop, gọi run()
├── config.py         # AgentConfig: provider, budget, max_iters, timeouts
├── llm/
│   ├── base.py       # Msg, ToolCall, ToolDef, LLMResponse, Usage, LLMProvider (Protocol)
│   ├── anthropic.py  # AnthropicProvider implements LLMProvider
│   └── openai.py / gemini.py  # stub: raise NotImplementedError
├── tools/            # 1 file/tool — map: git_diff→git.py · read_file→fs.py · search_repo→search.py
│   ├── base.py       #   run_tests→gotest.py · run_vet→vet.py · get_coverage→coverage.py · write_test_file→writetest.py
│   ├── git.py · fs.py · search.py · gotest.py · vet.py · coverage.py · writetest.py
├── parsing/
│   └── go_ast.py     # FileDiff → list[ChangedFunc] (tree-sitter-go)
├── agent/
│   ├── types.py      # Finding, TestTarget, Plan, Report, StoppingReason, ...
│   ├── context.py    # Context, BudgetTracker
│   ├── dispatch.py   # ToolDispatcher (MCP client wrapper, normalize → ToolOutcome)
│   ├── adapter.py    # LanguageAdapter (Protocol) + GoAdapter (impl duy nhất MVP) — §4.1
│   ├── loop.py       # AgentLoop.run()
│   ├── orchestrator.py · review_worker.py · test_worker.py · report.py
│   └── prompts/      # system prompt 4 lớp + few-shot rubric Go
└── mcp_server.py     # FastMCP server: @mcp.tool bọc tools/* · chạy `python -m go_guardian.mcp_server`
```

> **Layout authority:** §1 này là layout *implementation* (superset của SPEC §10 — bổ sung `types.py` / `context.py` / `dispatch.py` / `adapter.py`). Khi lệch SPEC §10, lấy file này làm chuẩn. MCP server đặt **trong package** (`go_guardian.mcp_server`) để chạy được `python -m` đúng như ARCHITECTURE §7.3b — **không** đặt ở root như SPEC §10 phác (xem mục feedback trong `planning_README.md`).

---

## 2. LLM layer — `llm/base.py`

Provider-agnostic. `AnthropicProvider` dịch các type này ↔ Anthropic SDK; provider khác chỉ cần implement `LLMProvider`.

```python
from typing import Protocol, Literal
from dataclasses import dataclass, field

Role = Literal["user", "assistant"]   # system prompt truyền riêng, không là Msg

@dataclass
class ToolCall:
    id: str                # provider-assigned call id (để match tool_result)
    name: str
    arguments: dict

@dataclass
class ToolResultBlock:
    tool_call_id: str
    content: str           # serialized output (string hoá để feed lại model)
    is_error: bool = False

@dataclass
class Msg:
    role: Role
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)       # role=assistant
    tool_results: list[ToolResultBlock] = field(default_factory=list)  # role=user

@dataclass
class ToolDef:
    name: str
    description: str
    input_schema: dict     # JSON Schema (FastMCP sinh sẵn → lấy qua list_tools)

@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    stop_reason: Literal["end_turn", "tool_use", "max_tokens", "stop_sequence"]
    usage: Usage

class LLMProvider(Protocol):
    def complete(
        self,
        system: str,
        messages: list[Msg],
        tools: list[ToolDef] | None = None,
        max_tokens: int = 4096,
    ) -> LLMResponse: ...
```

**Contract `AnthropicProvider.complete`:**
- Map `Msg` → Anthropic `messages` (text block + `tool_use` block + `tool_result` block).
- `tools` → Anthropic `tools` param (name/description/input_schema).
- Parse response: gộp text blocks → `LLMResponse.text`; mỗi `tool_use` block → `ToolCall`; copy `stop_reason`, `usage`.
- Model string: lấy từ `config` (mặc định một Claude model qua env). **Không hardcode key** — SDK đọc `ANTHROPIC_API_KEY`.

---

## 3. Tool layer — return convention

Tool *thật sự chạy* nằm trong `tools/*` và được expose qua MCP (`mcp_server.py`). I/O chi tiết: xem `TOOL_INTERFACE.md`. Quy ước lỗi ở **biên MCP**:

| Loại | Cách tool trả | Agent-side nhận |
|---|---|---|
| Thành công | giá trị domain (`str` / `dict` / `list[str]`) | `ToolOutcome.Ok(value)` |
| Lỗi *domain* (lường trước) | encode trong giá trị (vd `run_tests` → `{"passed": false, "output": ...}`) | `Ok` — agent tự đọc `passed` |
| Lỗi *bất thường* (path sai, git fail, timeout) | `raise` → FastMCP đánh dấu `isError` | `ToolOutcome.Err(message)` |

```python
# tools/base.py
from dataclasses import dataclass
from typing import Generic, TypeVar
T = TypeVar("T")

@dataclass
class ToolOutcome(Generic[T]):
    ok: bool
    value: T | None = None
    error: str | None = None

    @classmethod
    def Ok(cls, v: T) -> "ToolOutcome[T]": return cls(True, value=v)
    @classmethod
    def Err(cls, msg: str) -> "ToolOutcome[T]": return cls(False, error=msg)
```

**Guard `write_test_file`** (safety-critical, xem TOOL_INTERFACE §Tool 7): reject path không match `^.*_test\.go$` **và** validate Go syntax *trước khi* ghi. Đây là cơ chế an toàn duy nhất chặn agent đụng source — test bắt buộc (xem PLANNING test strategy).

---

## 4. Parsing layer — `parsing/go_ast.py`

```python
@dataclass
class DiffHunk:
    file: str
    new_start: int          # dòng bắt đầu (bản after)
    new_lines: int

@dataclass
class FileDiff:
    file: str
    status: Literal["modified", "added", "deleted", "renamed"]
    hunks: list[DiffHunk]

@dataclass
class ChangedFunc:
    name: str
    file: str
    start_line: int
    end_line: int
    signature: str          # vd "func (s *ShortenService) ShortenURL(ctx, req) (string, error)"
    body: str
    pure_candidate: bool     # heuristic: không tham chiếu DB/HTTP/clock/global I/O

def parse_diff(diff_text: str) -> list[FileDiff]: ...
def changed_funcs(file_diffs: list[FileDiff], repo_root: str) -> list[ChangedFunc]: ...
```

- `changed_funcs`: với mỗi file `.go` bị đổi, parse AST (tree-sitter-go) → tìm func declaration nào *overlap* với hunk line-range → trả `ChangedFunc`.
- `pure_candidate` heuristic (SPEC §5.3): true nếu body **không** gọi tới package DB/HTTP/time/redis/sql, không nhận `context.Context` làm side-channel I/O. `GenerateCode` (dùng `crypto/rand`) = true; handler nhận `*gin.Context` = false. Heuristic thôi — agent vẫn có thể bỏ qua, ghi vào Failure Analysis.
- **Fallback (RISK-1):** nếu binding tree-sitter-go fail lúc setup → sidecar gọi `go/parser` qua subprocess, cùng output `ChangedFunc`. Quyết định fallback **chốt ngày 16/06** (story S0.5).

### 4.1 LanguageAdapter — extensibility seam (`agent/adapter.py`)

SPEC §7 cam kết: *định nghĩa interface, chỉ implement Go*. Đây là seam để sau thêm `TSAdapter` mà không đập core. **MVP có đúng `GoAdapter`** — đừng over-build.

```python
class LanguageAdapter(Protocol):
    name: str                                    # "go"
    test_file_pattern: str                       # r"^.*_test\.go$" (guard dùng chung)
    def changed_funcs(self, file_diffs: list[FileDiff], repo_root: str) -> list[ChangedFunc]: ...
    def run_tests(self, target: str) -> TestRunResult: ...
    def coverage(self, target: str) -> float | None: ...

class GoAdapter:                                 # impl duy nhất MVP
    name = "go"
    test_file_pattern = r"^.*_test\.go$"
    # changed_funcs → parsing/go_ast; run_tests/coverage → ToolDispatcher (gotest/coverage)
```

- Orchestrator & test worker phụ thuộc **`LanguageAdapter`**, không gọi thẳng `go_ast`/Go tool → đổi ngôn ngữ chỉ cần adapter mới.
- `test_file_pattern` là **một nguồn**: guard `write_test_file` (MVP hardcode `*_test.go` cho gọn) và adapter cùng dùng giá trị này; khi thêm TS, đổi pattern ở adapter (`*.test.ts`) thay vì sửa guard rải rác.

---

## 5. Agent domain types — `agent/types.py`

```python
Severity = Literal["critical", "high", "medium", "low"]
Category = Literal["security", "correctness", "performance", "testing", "style"]
StoppingReason = Literal[
    "success", "budget_exhausted", "timeout",
    "max_iterations_reached", "tool_error_loop",
]

@dataclass
class Finding:
    file: str
    line: int
    severity: Severity
    category: Category
    message: str
    suggestion: str = ""    # patch GỢI Ý dạng string — KHÔNG BAO GIỜ auto-apply

@dataclass
class TestTarget:
    func: str
    file: str
    tier: int               # 1=pure, 2=service+mock, 3=stretch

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

@dataclass
class Report:
    findings: list[Finding]
    test_results: list[TestWorkerOutput]
    stopping_reason: StoppingReason
    tracking: "BudgetTracker"
    def to_markdown(self) -> str: ...           # Summary→Findings→Tests→Coverage→Stopping
    def exit_code(self, strict: bool) -> int: ...  # strict & any high → 1, else 0
```

---

## 6. Context & Budget — `agent/context.py`

```python
import time

@dataclass
class BudgetTracker:
    # limits (hard stops)
    tokens_budget: int = 100_000
    wall_clock_timeout: float = 300.0     # giây
    max_iterations: int = 30
    max_consecutive_errors: int = 3
    # live counters
    input_tokens: int = 0
    output_tokens: int = 0
    iterations: int = 0
    tools_called: dict[str, int] = field(default_factory=dict)
    consecutive_errors: int = 0
    _start: float = field(default_factory=time.monotonic)

    def record_usage(self, u: Usage) -> None: ...
    def record_tool(self, name: str, ok: bool) -> None:
        # tools_called[name] += 1; ok → reset consecutive_errors, else +=1
        ...
    def stopping_reason(self) -> StoppingReason | None:
        # check theo thứ tự: budget → timeout → max_iter → error_loop; None nếu chưa hit
        ...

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

**5 stopping conditions** (ARCHITECTURE §2.2) đều chảy qua `tracker.stopping_reason()` + 1 signal từ model (`stop_reason == "end_turn"` ở test worker = "done"). Đây là invariant phải có test (PLANNING S3.2).

---

## 7. Tool dispatch — `agent/dispatch.py`

Agent là **MCP client** tới server của chính mình (stdio). `ToolDispatcher` là lớp duy nhất chạm MCP — chuẩn hoá mọi thứ về `ToolOutcome` + cập nhật tracker.

```python
class ToolDispatcher:
    def __init__(self, mcp_client, tracker: BudgetTracker): ...

    def tool_defs(self) -> list[ToolDef]:
        """list_tools() từ MCP server → ToolDef cho LLM."""

    def call(self, name: str, **arguments) -> ToolOutcome:
        """
        1. mcp_client.call_tool(name, arguments) trong try/except + per-tool timeout
        2. isError / exception → ToolOutcome.Err(msg)
        3. else → ToolOutcome.Ok(parsed_value)
        4. tracker.record_tool(name, ok) ở mọi nhánh
        """
```

---

## 8. Workers & loop — `agent/`

```python
class Orchestrator:                          # one-shot, KHÔNG agentic
    def __init__(self, llm: LLMProvider): ...
    def plan(self, ctx: Context) -> Plan:
        # 1 LLM call → JSON. Parse fail → DEFAULT plan:
        #   review_categories = full rubric; test_targets = các ChangedFunc pure_candidate
        ...

class ReviewWorker:                          # one-shot
    def __init__(self, llm: LLMProvider, tools: ToolDispatcher): ...
    def review(self, ctx: Context) -> list[Finding]:
        # đọc thêm context qua read_file/search_repo nếu cần, 1 LLM call → findings JSON
        ...

class TestWorker:                            # AGENTIC loop (gen→write→run→fix)
    def __init__(self, llm: LLMProvider, tools: ToolDispatcher, max_iters: int = 3): ...
    def run(self, target: TestTarget, ctx: Context) -> TestWorkerOutput:
        # loop: generate → write_test_file (guard) → run_tests → parse fail → fix
        # dừng: all pass | max_iters | error_loop. Đo coverage/mutation ở eval, không runtime.
        ...

class Aggregator:
    def build(self, ctx: Context, reason: StoppingReason) -> Report: ...

class AgentLoop:
    def __init__(self, llm: LLMProvider, tools: ToolDispatcher, config: "AgentConfig"): ...
    def run(self, ctx: Context) -> Report:
        # Plan → (route) Review + Test workers → Aggregate. Tôn trọng stopping conditions.
        ...
```

**Routing (ARCHITECTURE §9):** review path chạy trên toàn diff; test path chỉ dispatch cho `test_targets` tier 1–2 (tier 3 / cần-mock → skip + ghi Failure Analysis).

---

## 9. Config — `config.py`

```python
@dataclass
class AgentConfig:
    provider: Literal["anthropic"] = "anthropic"
    model: str = "<claude-model-from-env>"
    tokens_budget: int = 100_000
    wall_clock_timeout: float = 300.0
    max_iterations: int = 30
    test_worker_max_iters: int = 3
    strict: bool = False
    no_tests: bool = False
    output_path: str | None = None
    # ANTHROPIC_API_KEY đọc từ env qua SDK — KHÔNG lưu trong config object
```

---

## 10. Dependency graph (thứ tự build)

```
config ─────────────────────────────────────────────► (mọi nơi)
llm/base (types + Protocol) ──► llm/anthropic ──┐
tools/base ──► tools/* ──► mcp_server ───────────┤
parsing/go_ast ──► agent/adapter (GoAdapter) ────┤
                                                 ▼
                              agent/dispatch (MCP client)
                                                 ▼
            agent/context ──► agent/orchestrator · review_worker · test_worker · report
                                                 ▼
                                          agent/loop
                                                 ▼
                                             cli
```

Leaf (build trước, test độc lập): `tools/*`, `parsing/go_ast`, `llm/base`.
Trên cùng: `cli` ráp tất cả. → Khớp ordering trong PLANNING: Epic 1 (tools+MCP) + Epic 2 (parsing+LLM) trước Epic 3 (loop).

---

## 11. Error-handling policy (toàn hệ)

| Tầng | Lỗi | Xử lý |
|---|---|---|
| Tool | timeout / git fail / path xấu | `raise` → MCP `isError` → dispatcher `Err` → `tracker` +1 consecutive_error |
| Tool | run_tests compile fail | trả `{"passed": false, "output": <err>}` (Ok) → test worker đọc & fix |
| Dispatcher | 3 consecutive errors | `tracker.stopping_reason()` → `"tool_error_loop"` → loop dừng |
| LLM | JSON output sai (orchestrator/review) | retry 1 lần kèm reminder; vẫn fail → orchestrator dùng DEFAULT plan, review trả `[]` + log |
| LLM | timeout | đếm như tool error |
| Loop | budget/timeout/max_iter | hard stop, `Aggregator.build` vẫn ra report với `stopping_reason` |

**Nguyên tắc:** tool không tự retry (retry là quyết định của agent). Mọi đường fail đều kết thúc bằng *một report hợp lệ* — agent không bao giờ crash, không bao giờ loop vô hạn.

---

## 12. Invariants (bất biến — test phải bảo vệ)

1. `write_test_file` **không bao giờ** ghi path ≠ `*_test.go`, không bao giờ ghi Go syntax sai.
2. Không tồn tại đường nào auto-apply `Finding.suggestion` vào source.
3. `AgentLoop.run` luôn kết thúc (1 trong 5 stopping conditions) — không vòng vô hạn.
4. Mọi tool call đi qua `ToolDispatcher` (single choke-point cho tracking + error loop).
5. Report luôn render được kể cả khi stop vì budget/timeout/error.
