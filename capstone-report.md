# go-guardian: AI-Powered Go Code Review Agent

## 1. Bài Toán

### Vấn đề

Code review thủ công trong Go projects tốn thời gian và không nhất quán:

- Senior engineers dành 30–60% review time cho boilerplate issues (missing validation, error handling)
- Test coverage thường được bỏ qua khi deadline gấp
- Security patterns (Gin binding validators, nil pointer risks) khó catch bằng mắt

### Giải pháp

**go-guardian** — CLI Python agent nhận Go `git diff` và:

1. **Review tự động**: phát hiện bug, security issues, correctness problems
2. **Generate unit tests**: tự viết và chạy test cho pure functions
3. **Báo cáo hợp nhất**: 1 `report.md` với findings + test results + exit code

Có thể dùng như CI/CD pre-push gate: `go-guardian review --strict --base main || exit 1`

### Đối tượng

- Go backend engineers muốn review nhanh trước PR
- Tech leads muốn enforce coding standards tự động
- CI pipelines cần automated quality gate

---

## 2. Thiết Kế Hệ Thống

### Kiến trúc Agent — 3 Pattern

**go-guardian** ánh xạ 3 trong 5 workflow pattern từ khóa học:


| Pattern                  | Component                                           | Mô tả                    |
| ------------------------ | --------------------------------------------------- | ------------------------ |
| **Orchestrator-Workers** | `AgentLoop` điều phối `ReviewWorker` + `TestWorker` | Phân chia task theo role |
| **Routing**              | `Orchestrator.plan` → route review vs test path     | LLM quyết định target    |
| **Evaluator-Optimizer**  | `TestWorker` loop gen→write→run→fix                 | Tự cải thiện test        |


### Workflow

```
git diff
   ↓
parse_diff → changed_funcs (Go AST sidecar)
   ↓
Orchestrator.plan (LLM) → Plan {review_categories, test_targets}
   ↓          ↓
ReviewWorker  TestWorker (agentic: gen → write → compile → fix × 3)
   ↓          ↓
Aggregator.build → Report.to_markdown → report.md
```

### Tools & MCP Integration (7 tools)


| Tool              | Mục đích             | Guard                             |
| ----------------- | -------------------- | --------------------------------- |
| `git_diff`        | Lấy unified diff     | —                                 |
| `read_file`       | Đọc source context   | max 1MB                           |
| `search_repo`     | Tìm caller/usage     | cap 20                            |
| `run_tests`       | Chạy Go test suite   | timeout 60s                       |
| `run_vet`         | Golangci-lint/go vet | graceful degrade                  |
| `get_coverage`    | Parse coverage %     | —                                 |
| `write_test_file` | Ghi test file        | **GUARD: path regex + Go syntax** |


**MCP**: FastMCP server (`python -m go_guardian.mcp_server`), `ToolDispatcher` là single choke-point với `TrackerProtocol`.

### 5 Stopping Conditions

`budget_exhausted` · `timeout` · `max_iterations_reached` · `tool_error_loop` · `success`

Agent luôn kết thúc — không bao giờ loop vô hạn.

---

## 3. Triển Khai

### Tech Stack


| Layer       | Technology                                  | Ghi chú                                        |
| ----------- | ------------------------------------------- | ---------------------------------------------- |
| Runtime     | Python 3.12                                 | venv, pip install -e .                         |
| LLM         | Anthropic SDK (`claude-haiku-4-5-20251001`) | Key từ env, không hardcode                     |
| MCP         | FastMCP 3.4.2                               | 7 @mcp.tool decorators                         |
| CLI         | Typer 0.26                                  | `--base`, `--strict`, `--no-tests`, `--output` |
| Go parsing  | Custom sidecar (`go/ast`)                   | Fallback từ tree-sitter binding fail           |
| Test runner | `go test ./...`                             | Auto-detect Makefile→Taskfile→fallback         |


### Thành phần chính

**Parsing layer**: `parse_diff` → `FileDiff[]` → `changed_funcs()` gọi Go sidecar → `ChangedFunc[]` với `signature`, `body`, `pure_candidate`

**LLM layer**: `AnthropicProvider` map `Msg` ↔ Anthropic API (user/assistant/tool_result). `LLMProvider` Protocol cho extensibility.

**Agent layer**:

- `BudgetTracker`: track tokens + tool calls + consecutive errors
- `Orchestrator`: 1 LLM call → JSON Plan, JSON fail → DEFAULT plan (không crash)
- `ReviewWorker`: 1 LLM call → `Finding[]`, retry 1 lần nếu JSON fail
- `TestWorker`: max_iters=3 loop, tier-3 handler skip
- `Report`: 5 sections, `exit_code(strict)` cho CI/CD

**Safety mechanism**: `write_test_file` có 2-layer guard:

1. Path regex `^.*_test\.go$` — reject ngay nếu không phải test file
2. Go syntax validate (`gofmt -e`) — reject nếu code sai syntax

### Test Coverage


| Test file                 | Scope                 | Result  |
| ------------------------- | --------------------- | ------- |
| `test_writetest_guard.py` | Guard safety          | 7/7 ✅   |
| `test_loop.py`            | 5 stopping conditions | 10/10 ✅ |
| `test_go_ast.py`          | Parsing               | 7/7 ✅   |
| `test_dispatch.py`        | ToolDispatcher        | 4/4 ✅   |
| `test_llm.py`             | LLM provider          | 4/4 ✅   |
| `test_mcp_integration.py` | MCP protocol          | 9/11 ✅  |
| `test_e3_e2e_mock.py`     | E2E flow              | 4/4 ✅   |


**Tổng: 45/47 tests** (2 expected failures: FileNotFoundError + git_diff outside repo — by design)

---

## 4. Đánh Giá

### Kết quả Eval (benchmark: bookmark-management Go repo)

**Method**: Checkout commit SHA từ `bench/manifest.yaml` → `go-guardian review --no-tests` → compare findings với ground truth


| Metric                        | Result        | Threshold     | Status |
| ----------------------------- | ------------- | ------------- | ------ |
| Bug recall (6 in-scope)       | **4/6 = 67%** | ≥4/6          | ✅      |
| BUG-01 (URL binding security) | ✅ Caught      | **Mandatory** | ✅      |
| BUG-04 (Error detail leak)    | ✅ Caught      | **Mandatory** | ✅      |
| BUG-07 (Test isolation)       | ✅ Caught      | —             | ✅      |
| BUG-09 (Missing message)      | ✅ Caught      | —             | ✅      |
| BUG-08                        | ❌ Missed      | —             | ❌      |
| BUG-10                        | ❌ Missed      | —             | ❌      |
| Crashes                       | 0/6           | 0             | ✅      |


**File `bench/results.md`** có bảng đầy đủ.

### Agent hoạt động tốt khi

- Diff chứa **security patterns rõ ràng**: Gin binding validators, missing required fields
- Diff chứa **error handling issues**: errors bị swallow, không propagate
- Function **signatures rõ, body ngắn** (< 50 lines): LLM có đủ context
- **Pure utility functions** (`pure_candidate=True`): test gen dễ, compile stable

### Agent thất bại / hạn chế


| Vấn đề                     | Nguyên nhân                                                                        | Status                                                |
| -------------------------- | ---------------------------------------------------------------------------------- | ----------------------------------------------------- |
| BUG-08, BUG-10 missed      | Not detectable via diff review — changes không đủ signal trong diff để LLM nhận ra | Known gap                                             |
| Tier-3 handlers            | `*gin.Context` handlers cần mock injection framework                               | Descoped → documented                                 |
| Ablation/Mutation eval     | Cần gremlins + 3 full runs → 1 ngày không đủ                                       | Deferred                                              |
| arm64 macOS sidecar        | Binary phải rebuild cho OS/arch khác                                               | Deployment gap                                        |
| Claude Desktop MCP integration | **✅ VERIFIED** — All 7 tools visible in Claude Desktop (screenshot confirmed) | E6 ✅ COMPLETE |


### Failure Analysis — Deferred metrics

S5.3 (ablation), S5.4 (augment/gremlins), S5.5 (variance Jaccard ≥0.70) không được đo trong timeline này. Đây là **known gap** ảnh hưởng confidence interval của recall metric.

---

## 5. Hướng Phát Triển

### Ngắn hạn (1–2 tuần)

- **Tier-3 handler tests**: mock injection framework (gomock/mockery) cho `*gin.Context` handlers
- **Ablation + variance eval**: chạy đủ S5.3–S5.5, target Jaccard ≥0.70
- **Multi-OS sidecar**: Makefile build sidecar cho target OS thay vì commit binary

### Trung hạn (1 tháng)

- **GitHub PR commenting**: `go-guardian review` → post findings trực tiếp lên PR thread
- `**.go-guardian.yaml` config**: per-repo customization (budget, timeout, review categories)
- **Mock generation**: generate mock stubs trước khi gen test cho tier-2/3

### Dài hạn

- **Multi-language**: `LanguageAdapter` Protocol đã thiết kế sẵn — thêm Rust/TypeScript adapter
- **Incremental review**: cache findings per-file, chỉ re-review files thực sự thay đổi
- **Custom rubric**: per-team review categories qua config file
- Test dựa trên requirements 
- Viết thành skills -> tái sử dụng cao 
- environment (security)
- UI, trigger tự động code review đúng files/commit
- pre-commit hook
