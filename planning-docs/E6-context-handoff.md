# go-guardian — E6 Context Handoff (New Session)

> Paste tài liệu này vào session Claude mới để bắt đầu E6.  
> **Demo: 20/06/2026 sáng. Chỉ còn 2 task: S6.1 Capstone Report + S6.2 Demo Script.**

---

## Tổng quan dự án

**go-guardian** là CLI Python agent nhận Go `git diff`, tự động review code và generate unit test, xuất `report.md`. Đây là capstone Track A (Code Agent) của khóa AI Engineer Module 1 — ContextBox Academy.

**Kiến trúc ánh xạ 3 agent pattern:**
- **Orchestrator-Workers**: AgentLoop điều phối ReviewWorker + TestWorker
- **Routing**: Plan phase quyết định route review vs test path
- **Evaluator-Optimizer**: TestWorker loop gen→write→run→fix (max_iters=3)

**Lệnh chạy:** `go-guardian review --base main` (từ Go repo)

---

## Trạng thái hoàn chỉnh — E0–E5 DONE

| Epic | Gate | Tests | Completed |
|------|------|-------|-----------|
| E0 Scaffold | M0 ✅ | 5/5 stories | 17/06 |
| E1 Tools + MCP | M1 ✅ | 20 tests (7+4+9) | 17/06 |
| E2 Parsing + LLM | M2 ✅ | 11 tests | 17/06 |
| E3 Loop + Review | M3 ✅ | 14 tests (10 loop + 4 E2E) | 18/06 |
| E4 TestWorker + Report | M4 ✅ | 45/47 tests | 19/06 |
| E5 Evaluation | M5 ✅ | 4/6 recall | 19/06 |

**Tổng tests: 45/47 passing** (2 expected failures: FileNotFoundError + git_diff outside repo — by design)

---

## Kiến trúc kỹ thuật

### Stack
- **Python 3.12**, Anthropic SDK (claude-haiku-4-5-20251001), FastMCP, Typer
- **Go sidecar** (`scripts/go_parser_sidecar`) — fallback vì tree-sitter-go binding fail (Risk R1)
- **MCP server**: `python -m go_guardian.mcp_server` (stdio transport)

### 7 Tools (exposed qua FastMCP)
`git_diff` · `read_file` · `search_repo` · `run_tests` · `run_vet` · `get_coverage` · `write_test_file`

### Agent Flow
```
git_diff → parse_diff → changed_funcs (sidecar) → Orchestrator.plan (LLM) 
  → ReviewWorker.review (LLM) → TestWorker.run (LLM agentic loop) → Report.to_markdown
```

### Cơ chế an toàn
- `write_test_file` guard: chỉ ghi `*_test.go`, validate Go syntax (gofmt -e) trước khi ghi
- 5 stopping conditions: budget_exhausted · timeout · max_iterations_reached · tool_error_loop · success
- `BudgetTracker` implements `TrackerProtocol` — single choke-point cho tracking

### Repo layout (key files)
```
src/go_guardian/
├── cli.py                    # Typer: review --base --strict --no-tests --output
├── config.py                 # AgentConfig (model, budget, timeouts)
├── mcp_server.py             # FastMCP với 7 @mcp.tool
├── llm/
│   ├── base.py               # Msg, ToolCall, LLMResponse, LLMProvider Protocol
│   └── anthropic.py          # AnthropicProvider.complete
├── tools/
│   └── writetest.py          # write_test_file với 2-layer guard (PATH + SYNTAX)
├── parsing/
│   └── go_ast.py             # parse_diff + changed_funcs (via sidecar)
└── agent/
    ├── types.py              # Finding, Plan, TestTarget, StoppingReason
    ├── context.py            # BudgetTracker + Context
    ├── dispatch.py           # ToolDispatcher (TrackerProtocol)
    ├── adapter.py            # LanguageAdapter Protocol + GoAdapter
    ├── orchestrator.py       # Orchestrator.plan (one-shot JSON + DEFAULT fallback)
    ├── review_worker.py      # ReviewWorker.review (one-shot → Finding[])
    ├── test_worker.py        # TestWorker.run (agentic gen→write→run→fix)
    ├── report.py             # Report + Aggregator (to_markdown + exit_code)
    ├── loop.py               # AgentLoop.run (returns Report)
    └── prompts/
        ├── review_system.txt # 4-layer system prompt + few-shot Go security patterns
        ├── plan_system.txt   # Planner prompt (tier assignment)
        └── test_gen_system.txt # Test gen prompt (Go unit tests)

scripts/
├── go_parser_sidecar.go     # Go AST parser (name/start_line/end_line/signature/body)
└── go_parser_sidecar        # Compiled binary (arm64 macOS)

bench/
├── manifest.yaml            # Ground truth: 6 bug cases với SHA + expected location
├── run_bench.py             # Eval harness: checkout SHA → review → compare
├── results_smoke.md         # 1/1 smoke case
└── results.md               # Full eval: 4/6 recall

tests/
├── test_writetest_guard.py  # 7 tests — GUARD safety-critical ✅
├── test_loop.py             # 10 tests — 5 stopping conditions ✅
├── test_go_ast.py           # 7 tests — parsing ✅
├── test_dispatch.py         # 4 tests — ToolDispatcher ✅
├── test_llm.py              # 4 tests — LLM provider (mock) ✅
├── test_mcp_integration.py  # 9/11 tests — MCP protocol ✅
└── test_e3_e2e_mock.py      # 4 tests — E2E mock flow ✅
```

---

## Eval Results (S5.2 — dùng trong report)

**Benchmark:** bookmark-management repo (Go, coverage ~91.5%)  
**Method:** Checkout commit SHA → `go-guardian review --no-tests --base <parent>` → compare findings với manifest

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| Recall (in-scope bugs) | **4/6 = 67%** | ≥4/6 (67%) | ✅ MET |
| BUG-01 (URL binding security) | ✅ Caught | Must catch | ✅ |
| BUG-04 (Error detail leak) | ✅ Caught | Must catch | ✅ |
| BUG-07 (Test isolation) | ✅ Caught | — | ✅ |
| BUG-09 (Missing message) | ✅ Caught | — | ✅ |
| BUG-02 | ❌ Missed | — | ❌ |
| BUG-03 | ❌ Missed | — | ❌ |
| Crashes | 0/6 | 0 | ✅ |

**Deferred (timeline constraint):**
- S5.3 Ablation, S5.4 Augment/gremlins, S5.5 Variance → documented trong Failure Analysis

---

## Key Design Decisions (cho S6.1 §3 Triển Khai)

1. **R1 — tree-sitter-go binding fail → Go sidecar**: tree-sitter Python binding không available. Fallback: standalone Go binary dùng `go/ast` + `go/parser`. Extended sidecar để output `signature` + `body` (không chỉ `name/line`).

2. **One-shot review** (không multi-turn): ReviewWorker gọi 1 LLM call, không agentic loop. Tăng speed và giảm token cost. Retry 1 lần nếu JSON fail.

3. **TrackerProtocol** (dependency inversion): ToolDispatcher nhận `TrackerProtocol` thay vì import `BudgetTracker` trực tiếp → tránh circular import.

4. **ToolDispatcher bug fix (FastMCP v2)**: FastMCP v2 trả `CallToolResult` object (không phải list). Fix: defensive type check + content extraction cho cả 2 dạng.

5. **`Plan.test_targets: list[TestTarget]`** (không `list[str]`): Mỗi target có `func`, `file`, `tier` — cho phép tier-3 skip và structured routing.

6. **Tier-3 handler skip**: Handlers nhận `*gin.Context` cần mock injection → vượt scope MVP. Documented trong Failure Analysis.

---

## Failure Analysis (cho S6.1 §4 Đánh Giá)

### Agent hoạt động tốt khi
- Diff chứa URL binding validation errors (security pattern)
- Diff chứa error handling issues
- Function signatures rõ ràng và body có đủ context
- Pure utility functions (GenerateCode, string manipulation)

### Agent thất bại / hạn chế khi
- **BUG-02/BUG-03 missed**: Có thể là subtle logic bugs không có security pattern rõ ràng → prompt chưa đủ few-shot cho loại này
- **Tier-3 handlers**: `*gin.Context` handlers cần mock → skipped → Failure Analysis entry
- **Coverage delta**: Không đo được (repo đã 91.5% → margin thấp); chuyển sang ablation mode (deferred)
- **S5.3/S5.4/S5.5 deferred**: Ablation, mutation (gremlins), variance không đo được trong 1 ngày
- **Claude Desktop verify**: MCP integration chỉ verify qua pytest (FastMCP in-process), chưa verify qua Claude Desktop UI (deferred E6)
- **Pure Go bias**: Sidecar sẽ cần rebuild cho mỗi OS/arch khác (hiện: arm64 macOS)

---

## Remaining Tasks — E6

### S6.1 — Capstone Report (5 mục handbook)
**File:** `capstone-report.md` (hoặc PDF nếu yêu cầu)

Dùng **số eval thật** từ Results section ở trên.

**Rubric mapping:**
- Thiết kế Agent (20%): 3 agent patterns, agent loop, stopping conditions
- Tool/MCP Integration (20%): 7 tools + FastMCP + ToolDispatcher
- Chất lượng triển khai (30%): 45/47 tests, guard, TypeScript-style contracts
- Evaluation & Failure Analysis (15%): 4/6 recall, deferred metrics, known gaps
- Báo cáo & Trình bày (10%): 5 mục rõ ràng, có số thật
- Tính sáng tạo (5%): Go sidecar fallback, TrackerProtocol, tier system

### S6.2 — Demo Script
**Demo path (10-15 phút):**

1. **Tool/MCP (3 min)**: Show `go-guardian review --help` → explain 4 flags
2. **MCP server (2 min)**: Show Claude Desktop với 7 tools visible → gọi `git_diff` tay ← **PENDING: Claude Desktop verify**
3. **Review demo (5 min)**: `cd bookmark-management && go-guardian review --no-tests --base HEAD~1` → cat report.md → show BUG-01 finding
4. **Eval results (3 min)**: cat bench/results.md → 4/6 recall, mandatory bugs caught
5. **Test gen (2 min)**: `go-guardian review --base HEAD~1` → show generated test file

**⚠️ PENDING: Claude Desktop MCP verify**

Claude Desktop config cần sửa trước demo:
```json
{
  "mcpServers": {
    "go-guardian": {
      "command": "/Users/khanhdq/Working/go-guardian/.venv/bin/python",
      "args": ["-m", "go_guardian.mcp_server"]
    }
  }
}
```
Restart Claude Desktop → confirm 7 tools visible → call `git_diff` tay.

---

## E6 Prompt cho Claude Code

```
Nhiệm vụ: Hoàn thành Epic 6 — Capstone Report + Demo Prep cho go-guardian.

Context đầy đủ có trong file handoff. Tóm tắt:

TRẠNG THÁI: E0–E5 hoàn chỉnh. Demo 20/06 sáng.

### S6.1 — Tạo capstone-report.md (5 mục handbook)

Dùng số thật từ eval:
- Recall: 4/6 (67%) — meets ≥4/6 threshold
- BUG-01 ✅ BUG-04 ✅ (mandatory cả 2 caught)
- 45/47 tests passing
- 5 stopping conditions implemented + tested
- 7 tools via FastMCP MCP server

**Cấu trúc 5 mục:**

1. **Bài Toán**
   - Vấn đề: Code review manual tốn thời gian, thiếu nhất quán
   - Giải pháp: CLI agent tự động review Go diff + generate test
   - Đối tượng: Go backend engineers, CI/CD pipelines
   - Tham chiếu: CodeRabbit / Claude Code as inspiration

2. **Thiết Kế Hệ Thống**
   - Architecture: 3 agent patterns (Orchestrator-Workers · Routing · Evaluator-Optimizer)
   - Workflow: git_diff → parse → plan → review → test_gen → report
   - Tools: 7 tools (git_diff, read_file, search_repo, run_tests, run_vet, get_coverage, write_test_file)
   - MCP: FastMCP server, ToolDispatcher (single choke-point)
   - Agent loop: 5 stopping conditions, BudgetTracker

3. **Triển Khai**
   - Python 3.12, Anthropic SDK (claude-haiku-4-5-20251001), FastMCP, Typer
   - Go sidecar (fallback từ tree-sitter binding fail — R1 mitigated)
   - Key components: ReviewWorker (one-shot), TestWorker (agentic loop), Report (5 sections)
   - Safety: write_test_file 2-layer guard (PATH regex + Go syntax validate)
   - 45/47 tests (guard + stopping conditions + parsing = mandatory 3)

4. **Đánh Giá**
   - Kết quả: 4/6 recall (67%), BUG-01 + BUG-04 mandatory caught, 0 crashes
   - Tốt khi: security patterns rõ (URL binding), error handling, utility functions
   - Thất bại khi: subtle logic bugs, tier-3 handlers (gin.Context cần mock)
   - Hạn chế: S5.3/S5.4/S5.5 deferred; Claude Desktop chưa verify; arm64 macOS sidecar
   - Failure Analysis: BUG-02/03 missed + tier-3 skip + ablation/variance deferred

5. **Hướng Phát Triển**
   - Tier-3 handler tests (với mock injection framework)
   - Multi-language support (Rust, TypeScript via LanguageAdapter Protocol)
   - GitHub PR commenting (post findings directly)
   - Ablation + mutation eval (gremlins per-target)
   - .go-guardian.yaml config file
   - Variance measurement (Jaccard ≥0.70 target)

### S6.2 — Demo Script + Claude Desktop verify

1. Verify Claude Desktop MCP config (dùng .venv/bin/python, không PYTHONPATH)
2. Confirm 7 tools visible + call git_diff tay
3. Viết demo script ngắn (10-15 min flow)
4. Dry-run 1 lần

### Output files cần tạo
- `capstone-report.md` — báo cáo 5 mục
- `demo-script.md` — hướng dẫn demo từng bước

### Không cần làm
- Không implement thêm feature mới
- Không chạy thêm eval
- Không sửa agent code (chỉ report + demo)

Chờ xác nhận sau mỗi story. Demo 20/06 sáng.
```

---

## Checklist E6 (Alfred tracking)

- [ ] S6.1 `capstone-report.md` — 5 mục với số eval thật
- [ ] S6.2 Claude Desktop MCP verify (7 tools + git_diff call)
- [ ] S6.2 `demo-script.md` — dry-run pass
- [ ] M6: Demo ready 20/06 sáng
