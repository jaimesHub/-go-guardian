# E6 Prompt — go-guardian Capstone Report + Demo

## Vai trò & phạm vi
Nhiệm vụ session này: **hoàn thành S6.1 (Capstone Report) + S6.2 (Demo Script + Claude Desktop verify)**.  
**Không implement code mới.** Chỉ viết report, chuẩn bị demo, verify Claude Desktop.  
Demo: **20/06/2026 sáng.**

---

## Trạng thái đầu vào — E0–E5 hoàn chỉnh

**Tất cả milestone gates đã pass:**
- M0 ✅ Scaffold · M1 ✅ Tools+MCP · M2 ✅ Parsing+LLM
- M3 ✅ Agent Loop · M4 ✅ TestWorker+Report · M5 ✅ Eval (4/6 recall)

**Eval results thật (dùng trong report):**
- Recall: **4/6 (67%)** — đúng ngưỡng ≥4/6
- **BUG-01** ✅ Caught (URL binding security, `internal/handler/shorten.go`)
- **BUG-04** ✅ Caught (Error detail leak)
- **BUG-07** ✅ Caught (Test isolation — manifest line corrected)
- **BUG-09** ✅ Caught (Missing message)
- BUG-08 ❌ Missed · BUG-10 ❌ Missed (not detectable via diff review)
- Crashes: **0/6**
- Tests: **45/47 passing** (2 expected failures: by design)

**Deferred (timeline):** S5.3 ablation · S5.4 augment/gremlins · S5.5 variance → documented trong Failure Analysis

---

## S6.1 — `capstone-report.md`

Tạo file `capstone-report.md` tại root của go-guardian project.  
Dùng **số thật từ eval** — không placeholder, không vague claims.

---

### Mục 1: Bài Toán

```markdown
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
```

---

### Mục 2: Thiết Kế Hệ Thống

```markdown
## 2. Thiết Kế Hệ Thống

### Kiến trúc Agent — 3 Pattern

**go-guardian** ánh xạ 3 trong 5 workflow pattern từ khóa học:

| Pattern | Component | Mô tả |
|---------|-----------|-------|
| **Orchestrator-Workers** | `AgentLoop` điều phối `ReviewWorker` + `TestWorker` | Phân chia task theo role |
| **Routing** | `Orchestrator.plan` → route review vs test path | LLM quyết định target |
| **Evaluator-Optimizer** | `TestWorker` loop gen→write→run→fix | Tự cải thiện test |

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

| Tool | Mục đích | Guard |
|------|----------|-------|
| `git_diff` | Lấy unified diff | — |
| `read_file` | Đọc source context | max 1MB |
| `search_repo` | Tìm caller/usage | cap 20 |
| `run_tests` | Chạy Go test suite | timeout 60s |
| `run_vet` | Golangci-lint/go vet | graceful degrade |
| `get_coverage` | Parse coverage % | — |
| `write_test_file` | Ghi test file | **GUARD: path regex + Go syntax** |

**MCP**: FastMCP server (`python -m go_guardian.mcp_server`), `ToolDispatcher` là single choke-point với `TrackerProtocol`.

### 5 Stopping Conditions

`budget_exhausted` · `timeout` · `max_iterations_reached` · `tool_error_loop` · `success`

Agent luôn kết thúc — không bao giờ loop vô hạn.
```

---

### Mục 3: Triển Khai

```markdown
## 3. Triển Khai

### Tech Stack

| Layer | Technology | Ghi chú |
|-------|-----------|---------|
| Runtime | Python 3.12 | venv, pip install -e . |
| LLM | Anthropic SDK (`claude-haiku-4-5-20251001`) | Key từ env, không hardcode |
| MCP | FastMCP 3.4.2 | 7 @mcp.tool decorators |
| CLI | Typer 0.26 | `--base`, `--strict`, `--no-tests`, `--output` |
| Go parsing | Custom sidecar (`go/ast`) | Fallback từ tree-sitter binding fail |
| Test runner | `go test ./...` | Auto-detect Makefile→Taskfile→fallback |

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

| Test file | Scope | Result |
|-----------|-------|--------|
| `test_writetest_guard.py` | Guard safety | 7/7 ✅ |
| `test_loop.py` | 5 stopping conditions | 10/10 ✅ |
| `test_go_ast.py` | Parsing | 7/7 ✅ |
| `test_dispatch.py` | ToolDispatcher | 4/4 ✅ |
| `test_llm.py` | LLM provider | 4/4 ✅ |
| `test_mcp_integration.py` | MCP protocol | 9/11 ✅ |
| `test_e3_e2e_mock.py` | E2E flow | 4/4 ✅ |

**Tổng: 45/47 tests** (2 expected failures: FileNotFoundError + git_diff outside repo — by design)
```

---

### Mục 4: Đánh Giá

```markdown
## 4. Đánh Giá

### Kết quả Eval (benchmark: bookmark-management Go repo)

**Method**: Checkout commit SHA từ `bench/manifest.yaml` → `go-guardian review --no-tests` → compare findings với ground truth

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| Bug recall (6 in-scope) | **4/6 = 67%** | ≥4/6 | ✅ |
| BUG-01 (URL binding security) | ✅ Caught | **Mandatory** | ✅ |
| BUG-04 (Error detail leak) | ✅ Caught | **Mandatory** | ✅ |
| BUG-07 (Test isolation) | ✅ Caught | — | ✅ |
| BUG-09 (Missing message) | ✅ Caught | — | ✅ |
| BUG-08 | ❌ Missed | — | ❌ |
| BUG-10 | ❌ Missed | — | ❌ |
| Crashes | 0/6 | 0 | ✅ |

**File `bench/results.md`** có bảng đầy đủ.

### Agent hoạt động tốt khi
- Diff chứa **security patterns rõ ràng**: Gin binding validators, missing required fields
- Diff chứa **error handling issues**: errors bị swallow, không propagate
- Function **signatures rõ, body ngắn** (< 50 lines): LLM có đủ context
- **Pure utility functions** (`pure_candidate=True`): test gen dễ, compile stable

### Agent thất bại / hạn chế

| Vấn đề | Nguyên nhân | Status |
|--------|-------------|--------|
| BUG-08, BUG-10 missed | Not detectable via diff review — changes không đủ signal trong diff để LLM nhận ra | Known gap |
| Tier-3 handlers | `*gin.Context` handlers cần mock injection framework | Descoped → documented |
| Ablation/Mutation eval | Cần gremlins + 3 full runs → 1 ngày không đủ | Deferred |
| arm64 macOS sidecar | Binary phải rebuild cho OS/arch khác | Deployment gap |
| Claude Desktop chưa verify | MCP chỉ tested via pytest (in-process) | E6 mandatory |

### Failure Analysis — Deferred metrics

S5.3 (ablation), S5.4 (augment/gremlins), S5.5 (variance Jaccard ≥0.70) không được đo trong timeline này. Đây là **known gap** ảnh hưởng confidence interval của recall metric.
```

---

### Mục 5: Hướng Phát Triển

```markdown
## 5. Hướng Phát Triển

### Ngắn hạn (1–2 tuần)
- **Tier-3 handler tests**: mock injection framework (gomock/mockery) cho `*gin.Context` handlers
- **Ablation + variance eval**: chạy đủ S5.3–S5.5, target Jaccard ≥0.70
- **Multi-OS sidecar**: Makefile build sidecar cho target OS thay vì commit binary

### Trung hạn (1 tháng)
- **GitHub PR commenting**: `go-guardian review` → post findings trực tiếp lên PR thread
- **`.go-guardian.yaml` config**: per-repo customization (budget, timeout, review categories)
- **Mock generation**: generate mock stubs trước khi gen test cho tier-2/3

### Dài hạn
- **Multi-language**: `LanguageAdapter` Protocol đã thiết kế sẵn — thêm Rust/TypeScript adapter
- **Incremental review**: cache findings per-file, chỉ re-review files thực sự thay đổi
- **Custom rubric**: per-team review categories qua config file
```

---

## S6.2 — Claude Desktop Verify + Demo Script

### Bước 1: Fix Claude Desktop config (MANDATORY)

Config hiện tại dùng PYTHONPATH workaround — phải sửa trước demo:

```bash
# Sửa ~/Library/Application Support/Claude/claude_desktop_config.json
# Thay toàn bộ "mcpServers" section:
{
  "mcpServers": {
    "go-guardian": {
      "command": "/Users/khanhdq/Working/go-guardian/.venv/bin/python",
      "args": ["-m", "go_guardian.mcp_server"]
    }
  }
}
```

Sau khi sửa:
1. Quit Claude Desktop hoàn toàn (Cmd+Q)
2. Reopen Claude Desktop
3. Xác nhận: bottom-left corner → "go-guardian" connected
4. Click tool menu → verify thấy **7 tools**: git_diff · read_file · search_repo · run_tests · run_vet · get_coverage · write_test_file
5. Gọi thủ công: "Use the git_diff tool with base='HEAD~1'" từ Claude Desktop
6. Ghi kết quả vào `implementation-logs/DECISIONS.md`

### Bước 2: Tạo `demo-script.md`

```markdown
# go-guardian Demo Script

**Time:** 10–12 phút  
**Setup:** Terminal + Claude Desktop (đã mở) + bookmark-management repo

---

## Setup (trước khi bắt đầu, không tính thời gian)
```bash
cd /Users/khanhdq/Working/bookmark-management
source /Users/khanhdq/Working/go-guardian/.venv/bin/activate
git checkout main
git log --oneline -3  # show recent commits
```

---

## 1. Giới thiệu (1 phút)

"go-guardian là CLI agent review code Go tự động — nhận git diff, tìm bug, generate test, xuất report. Được xây bằng Python + Anthropic API, implement 3 agent patterns từ khóa học."

Show:
```bash
go-guardian review --help
# Highlight: --base, --strict, --no-tests, --output
```

---

## 2. MCP Integration — Claude Desktop (2 phút)

"Agent expose 7 tools qua MCP server. Claude Desktop có thể gọi trực tiếp."

→ Switch sang Claude Desktop  
→ Show 7 tools trong tool menu  
→ Gọi `git_diff` với `base="HEAD~1"` → show diff output  
→ "Đây là cùng interface mà agent dùng internally"

---

## 3. Review Demo (4 phút)

"Giờ chạy full review trên real diff:"

```bash
# Checkout commit có BUG-01 (URL binding)
git checkout <BUG-01-commit-SHA>

# Review không generate test (nhanh hơn)
go-guardian review --no-tests --base HEAD~1

# Show report
cat report.md
```

Highlight trong report:
- Finding tại `internal/handler/shorten.go` (BUG-01)
- Severity: high, Category: security
- Suggestion: "Use binding:\"required,http_url\""
- Stopping reason: success

→ "Agent đã tự tìm ra security vulnerability trong Gin binding validator mà manual review có thể bỏ qua"

---

## 4. Eval Results (2 phút)

```bash
cat bench/results.md | head -20
```

"Chúng tôi đã chạy benchmark trên 6 commit có known bugs:"
- 4/6 recall (67%) — đúng ngưỡng
- BUG-01 + BUG-04 mandatory: cả hai đều caught
- 0 crashes trong 6 lần chạy

---

## 5. Architecture (1 phút)

"3 agent patterns trong 1 codebase:"
- Orchestrator-Workers: AgentLoop → ReviewWorker + TestWorker
- Routing: Plan phase quyết định path
- Evaluator-Optimizer: TestWorker gen→write→run→fix loop

---

## 6. Q&A Buffer (2 phút)

Câu hỏi thường gặp:
- "Tại sao dùng sidecar thay vì tree-sitter?" → binding fail ở Python, Go native parser reliable hơn
- "Cost mỗi review?" → ~500-1000 tokens với Haiku, khoảng $0.001/review
- "Có thể dùng với TypeScript không?" → LanguageAdapter Protocol đã thiết kế sẵn, chỉ cần implement GoAdapter mới

---

## Backup plan nếu API lỗi

Có sẵn `report.md` từ lần chạy trước → show file đó thay vì live run.
```

---

## Verify dry-run (chạy trước demo)

```bash
# Từ bookmark-management directory
source /Users/khanhdq/Working/go-guardian/.venv/bin/activate
git checkout <BUG-01-SHA>
go-guardian review --no-tests --base HEAD~1
cat report.md | grep -A5 "shorten.go"
# Phải: thấy BUG-01 finding

echo "Dry-run: PASS ✅"
```

---

## Báo cáo kết thúc E6

```
## E6 Complete — Gate M6 Status

### S6.1 Capstone Report
- [x] 1. Bài Toán — vấn đề + đối tượng ✅
- [x] 2. Thiết Kế Hệ Thống — 3 patterns + 7 tools + workflow ✅
- [x] 3. Triển Khai — tech stack + 45 tests ✅
- [x] 4. Đánh Giá — 4/6 recall + Failure Analysis ✅
- [x] 5. Hướng Phát Triển — tier-3, multi-lang, GitHub ✅

### S6.2 Demo
- [x/❌] Claude Desktop: 7 tools visible + git_diff verified
- [x] demo-script.md written
- [x] dry-run pass

### Gate M6 — DEMO READY
- [x] capstone-report.md có số eval thật
- [x/❌] Claude Desktop MCP verify
- [x] demo-script.md dry-run pass

### Files created
- capstone-report.md
- demo-script.md
```
