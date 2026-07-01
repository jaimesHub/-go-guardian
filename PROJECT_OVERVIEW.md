# go-guardian - Mô Tả Dự Án

> Một CLI agent Python tự động review code Go và generate unit tests, hoạt động như quality gate trước khi push PR.

---

## 📋 Mục Lục

1. [Vấn đề Dự án Giải Quyết](#1-vấn-đề-dự-án-giải-quyết)
2. [Giải Pháp](#2-giải-pháp)
3. [Tính Năng Chính Nổi Bật](#3-tính-năng-chính-nổi-bật)
4. [Công Nghệ Cốt Lõi](#4-công-nghệ-cốt-lõi)

---

## 1️⃣ Vấn đề Dự án Giải Quyết

### 🔴 Vấn Đề Chính

**Code review thủ công trong Go projects rất tốn thời gian và không nhất quán:**

- **⏱️ Tốn thời gian**: Engineers dành **NHIỀU thời gian review** cho các vấn đề boilerplate:
  - Missing validation
  - Error handling thiếu sót
  - Nil pointer risks

- **⚠️ Test coverage bị bỏ qua**: Khi deadline gấp, test generation thường không được ưu tiên, hay bị bỏ qua

- **🔒 Khó catch security issues**:
  - Gin binding validators không đúng
  - Unauthorized access patterns
  - Error detail leaks - Ví dụ: Chỉ trả ra `err.Error()` trong Gin Web Framework
    - https://blog.jetbrains.com/go/2026/03/02/secure-go-error-handling-best-practices/
  - Nil pointer dereferences

- **📊 Không nhất quán**: Chất lượng review phụ thuộc vào reviewer, không có quy trình tiêu chuẩn

### 🎯 Đối Tượng

- **Go Backend Engineers**: Muốn review nhanh trước PR
- **Tech leads**: Muốn enforce coding standards tự động
- **CI/CD pipelines**: Cần automated quality gate (TODO Next Phase)

---

## 2️⃣ Giải Pháp

### 💡 Khái Niệm

**go-guardian** là một **CLI agent Python** được thiết kế kiểu `CodeRabbit`:

- **Input**: `git diff` từ working directory
- **Output**: Unified markdown report với findings, test results, exit codes
- **Tích hợp**: Dùng như pre-push hook hoặc CI/CD gate (TODO Next Phase)

### 🔄 Workflow Chính

```
┌─────────────────┐
│   git diff      │  Lấy thay đổi từ Git
└────────┬────────┘
         │
         ▼
    ┌─────────┐
    │  Plan   │  LLM phân tích: cần review gì, test cái gì
    └────┬────┘
         │
    ┌────┴─────────────────────┐
    │                           │
    ▼                           ▼
┌──────────────┐         ┌──────────────┐
│Review Worker │         │ Test Worker  │
│(phân tích    │         │(generate &   │
│diff, issues) │         │ run tests)   │
└──────┬───────┘         └──────┬───────┘
       │                        │
       └────────────┬───────────┘
                    │
                    ▼
           ┌─────────────────┐
           │  Aggregator     │
           │  (merge results)│
           └────────┬────────┘
                    │
                    ▼
            ┌──────────────┐
            │Report (MD)   │
            │+ Exit Code   │
            └──────────────┘
```

### 3️⃣ Ba Thành Phần Chính

1. **Review Phase** (ReviewWorker)
   - Phân tích code changes
   - Phát hiện bugs, security issues, style violations
   - Trả về `Finding[]` với severity levels

2. **Test Generation Phase** (TestWorker)
   - Tự động generate unit tests cho pure functions
   - Compile & run tests (max 3 lần fix)
   - Track coverage delta

3. **Report Aggregation**
   - Kết hợp findings + test results
   - Output markdown report
   - Xác định exit code cho CI/CD (TODO Next Phase)

**NOTE**: Ví dụ output
  - Output markdown report: [report.example.md](./report.example.md)
  - Tự động generate unit tests cho pure functions: [api_guardian_test.example.go](./api_guardian_test.example.go)

### 💻 Ví Dụ Sử Dụng

```bash
# Review changes giữa HEAD và main
go-guardian review --base main

# Review staged changes (pre-commit hook)
go-guardian review --staged

# Strict mode cho CI/CD
go-guardian review --strict --base main || exit 1

# Save report
go-guardian review --output report.md

# Skip test generation
go-guardian review --no-tests
```

---

## 3️⃣ Tính Năng Chính Nổi Bật

### ✨ 1. Intelligent Code Review

- **Phân tích chi tiết**: Duyệt git diff theo Go best practices
- **Severity levels**: High (security/crash) → Medium → Low (style)
- **Categories**: security, performance, correctness, style, etc.
- **Suggested patches**: Gợi ý sửa code trực tiếp (khi có thể)

**Ví dụ findings:**
```markdown
## file.go:42
- **Severity**: HIGH
- **Category**: security
- **Message**: Gin binding validator missing for URL param
- **Suggested patch**: Add `binding:"required"` tag
```

### ✨ 2. Automated Test Generation

- **Generate unit tests** cho changed functions
- **Compile & run** tự động
- **Iterative fixing**: Lặp lại gen → write → run → fix (max 3 lần)
- **Coverage tracking**: Track hàm nào được test

**Ví dụ output:**
```markdown
## Tests Generated & Run
- Generated: 5 tests
- Passed: 5/5 ✅
- Coverage delta: +8%
```

### ✨ 3. Coverage Analysis

- **Coverage delta**: So sánh coverage trước/sau
- **Function tracking**: Biết hàm nào có test, hàm nào không
- **Coverage report**: Parse `go test -cover` output

### ✨ 4. Unified Report

**Single markdown file chứa:**
- Summary (findings count, severity breakdown, coverage delta)
- Detailed findings (file:line, severity, message, patch)
- Test results (generated count, pass/fail, coverage)
- Recommendations (tiếp theo nên làm gì)
- Exit code (0=success, 1=high findings, 2=tool error)

### ✨ 5. CI/Pre-commit Integration (TODO Next Phase)

**Exit codes cho CI/CD:**
- `0`: Success (không có high-severity findings)
- `1`: High-severity findings detected → fail CI
- `2`: Tool execution error
- `3`: Configuration error

**Ví dụ:**
```bash
go-guardian review --strict --base main
echo $?  # 0 (success) hoặc 1 (failures)
```

### ✨ 6. MCP Server Export

- **Model Context Protocol server**: `python -m go_guardian.mcp_server`
- **7 tools được export**: git_diff, read_file, search_repo, run_tests, run_vet, get_coverage, write_test_file
  - Tham khảo: [capstone-report.md](./capstone-report.md) > Mục `Tools & MCP Integration (7 tools)`
- **Reusable**: Dùng với Claude Desktop, LLM clients khác
- **Safety guards**: Path validation, Go syntax check

---

## 4️⃣ Công Nghệ Cốt Lõi

### 🛠️ Tech Stack

| **Layer** | **Công Nghệ** | **Mục Đích** |
|-----------|---------------|-------------|
| **Runtime** | Python 3.12+ | Ngôn ngữ chính |
| **CLI Framework** | Typer 0.26 | Command-line interface (`--base`, `--strict`, etc.) |
| **LLM** | Anthropic Claude SDK | Power agent review & test generation |
| **MCP Protocol** | FastMCP 3.4.2 | Export tools cho external clients |
| **Code Parsing** | tree-sitter-go + Go AST | Parse git diff → extract changed functions |
| **Go Testing** | `go test ./...` | Compile & validate generated tests |
| **Linting** | golangci-lint, go vet | Static code analysis |
| **Build** | pyproject.toml | `pip install -e .` → installable CLI |
| **Testing** | pytest | Unit & integration tests |

### 🏗️ Kiến Trúc Agent

Dùng **3 Agent Design Patterns**:

1. **Orchestrator-Workers Pattern**
   - `AgentLoop` điều phối `ReviewWorker` + `TestWorker`
   - Phân chia task theo role
   - Shared budget & timeout tracking

2. **Routing Pattern**
   - `Orchestrator.plan()` → JSON Plan
   - Route review vs test path dựa LLM decision
   - Fallback to DEFAULT plan nếu JSON invalid

3. **Evaluator-Optimizer Pattern**
   - `TestWorker` tự cải thiện tests
   - Cycle: gen → write → compile → fix (max 3 iterations)
   - Graceful degradation nếu tier-3 tests fail

### 🛡️ Safety Mechanisms

**Write Test File Guards** (2-layer):
1. **Path validation**: Regex `^.*_test\.go$` → reject nếu không phải test file
2. **Syntax validation**: Run `gofmt -e` → reject nếu code invalid

**Budget Tracking**:
- Token budget (default 100K)
- Tool call count
- Timeout per tool (default 60s)
- Consecutive error limit
- Max iterations per phase (default 20)

### 📊 Stopping Conditions

Agent luôn kết thúc, không bao giờ loop vô hạn:
- ✅ Success
- 💥 Tool error loop (>3 consecutive)
- ⏱️ Timeout
- 💾 Budget exhausted
- 🔄 Max iterations reached

---

## 📁 Project Structure

```
go-guardian/
├── src/go_guardian/
│   ├── cli.py                 # Typer CLI entrypoint
│   ├── config.py              # Configuration & env vars
│   │
│   ├── llm/
│   │   ├── base.py           # LLM provider interface
│   │   └── anthropic.py       # Anthropic SDK implementation
│   │
│   ├── tools/
│   │   ├── git.py            # Git diff operations
│   │   ├── fs.py             # File system operations
│   │   ├── search.py         # Code search (grep)
│   │   ├── gotest.py         # Go test runner
│   │   ├── vet.py            # Golangci-lint integration
│   │   ├── coverage.py        # Coverage analysis
│   │   └── writetest.py       # Test file writer (with guards)
│   │
│   ├── parsing/
│   │   └── go_ast.py         # Go AST parsing
│   │
│   ├── agent/
│   │   ├── loop.py            # Main agent loop
│   │   ├── orchestrator.py    # Review & test phases
│   │   ├── review_worker.py   # Review phase logic
│   │   ├── test_worker.py     # Test generation logic
│   │   ├── report.py          # Report formatting
│   │   └── prompts/           # System prompts
│   │
│   └── mcp_server.py          # MCP server entry
│
├── tests/                      # 45+ unit & integration tests
├── bench/                      # Benchmark datasets
├── README.md                   # Getting started
└── PROJECT_OVERVIEW.md         # This file
```

---

## 🎓 Capstone Project

**go-guardian** được xây dựng như capstone project cho AI Engineer track (Module 1):

| **Criterion** | **Coverage** | **Status** |
|---------------|-------------|-----------|
| Agent Design (20%) | Structured loop: Planning → Observe → Execute | ✅ Complete |
| Tool/MCP Integration (20%) | 7 specialized tools, FastMCP server | ✅ Complete |
| Implementation (30%) | Production-quality Python, error handling | ✅ Complete |
| Evaluation (15%) | Quantitative metrics (67% bug recall) | ✅ Complete |
| Report (10%) | Clear design documentation | ✅ Complete |
| Creativity (5%) | Novel review + test generation combo | ✅ Complete |

**Evaluation Results** (benchmark: Go bookmark-management repo):
- Bug recall: **67%** (4/6 in-scope bugs caught)
- Crashes: 0/6
- Security issues: ✅ Caught mandatory 2 (URL binding, error leak)

---

## 🚀 Quick Start

```bash
# Install
pip install -e .

# Set API key
export ANTHROPIC_API_KEY="your-key"

# Run
go-guardian review --base main

# Check exit code
echo $?  # 0 (success) or 1 (failures)
```

---

## 📚 Documentation

- **[README.md](README.md)**: Installation, usage, features
- **[TECHNICAL_DESIGN.md](planning-docs/TECHNICAL_DESIGN.md)**: Code contracts & specs
- **[PLANNING.md](planning-docs/PLANNING.md)**: Development timeline
- **[ARCHITECTURE.md](brainstorm-docs/ARCHITECTURE.md)**: High-level architecture
- **[capstone-report.md](capstone-report.md)**: Full evaluation & results

---

## 📝 License

[To be determined]

**Author**: Duong Quoc Khanh  
**Created**: 2026-06-20
