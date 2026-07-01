# FILES_INVENTORY.md — Tổng hợp tài liệu Bước 1, 2, 3 (PLANNING FILES ONLY)

**Mục đích:** Thống nhất planning files trước khi implement. 
Bạn download 6 files này, review + confirm, rồi mình scaffold code.

---

## Bước 1 — Scope & Design ✅ (đã hoàn thành)

### Files


| File          | Mục đích                                                                                                                                |
| ------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `**SPEC.md`** | Specification: bài toán, goals/non-goals, CLI interface, kiến trúc, toolbelt, scope MVP/stretch, definition of done, tech stack (§9–12) |


### Chốt lại Bước 1

- **Bài toán:** CLI agent review Go diff + sinh unit test
- **Scope:** chỉ sửa `*_test.go`, không auto-fix source
- **MVP:** parse diff → review worker → test worker (gen→run→sửa) → aggregate → report
- **Stretch:** GitHub posting, config, cache, handler-test gen
- **Guardrail:** max iterations, budget, stopping condition

---

## Bước 2 — Eval Plan ✅ (đã hoàn thành)

### Files


| File                      | Mục đích                                                                                                        |
| ------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `**EVAL.md`**             | Eval plan: phân partition bug, recall/precision, ablation vs augment, thresholds (coverage 0.90, mutation 0.80) |
| `**bench/manifest.yaml**` | Danh sách eval cases: 6 bug in-scope + 4 out-scope + 6 clean PR, tier 1-3 test targets, metadata                |


### Chốt lại Bước 2

- **Review eval:** 6 bug in-scope → recall ≥4/6 (phải catch BUG-01 + BUG-04)
- **Test-gen eval:** ablation (gỡ test người → agent gen) + augment (mutation giết LIVED)
- **Targets:** tier 1 = `GenerateCode`; tier 2 = `ShortenService`, `UserService.Register` (+ mocks); tier 3 = handler (stretch)
- **Mutation:** gremlins (per-target scope)

---

## Bước 3 — Tech Stack & Agent Design 🔄 (PLANNING PHASE — đang tạo)

### Planning Files để download


| File                                | Mục đích                                                                       | Trạng thái   |
| ----------------------------------- | ------------------------------------------------------------------------------ | ------------ |
| `**FILES_INVENTORY.md`** (file này) | Tổng hợp planning files + code checklist                                       | ✅ Hoàn thành |
| `**ARCHITECTURE.md**`               | Agent design: loop, orchestrator, workers, failure modes, Session 5 mapping    | ✅ Hoàn thành |
| `**TOOL_INTERFACE.md**`             | 7 tools: signature, execution, output, guard (write_test_file), error handling | ✅ Hoàn thành |


### Planning Files tóm tắt

```
Bước 1: SPEC.md
  ↓
Bước 2: EVAL.md + bench/manifest.yaml
  ↓
Bước 3: ARCHITECTURE.md + TOOL_INTERFACE.md + FILES_INVENTORY.md
  ↓
  CONFIRM ← BẠN ở đây
  ↓
Bước 3b: Scaffold code (30+ Python files) ← SAU khi confirm
```

### Chốt lại Bước 3 Planning

**Tech stack:**

- **Language:** Python 3.12+, agent loop **viết từ đầu** (không LangChain/LangGraph core)
- **CLI:** Typer (hoặc argparse stdlib)
- **MCP:** FastMCP server (expose 7 tools)
- **LLM:** Interface `LLMProvider` + impl **Anthropic**; OpenAI/Gemini = extension point
- **Parse Go:** tree-sitter-go (Python binding)
- **Agent ↔ tools:** Agent làm MCP client tới chính server → demo MCP end-to-end

**Agent design:**

- **Loop:** Observe → Think (LLM) → Act (tool) → loop
- **Stopping:** Budget (tokens) + timeout + max_iterations + model signal (all hard stops)
- **3 phases:** Orchestrator (plan) → Review worker (linear) + Test worker (agentic) → Aggregator (report)
- **Failure mitigation:** no auto-fix, tool guard, explicit state machine, evaluation ground truth

**7 Tools:**

1. `git_diff` — lấy diff
2. `read_file` — đọc content
3. `search_repo` — tìm kiếm
4. `run_tests` — chạy unit test (auto-discover cmd)
5. `run_vet` — linter
6. `get_coverage` — coverage %
7. `write_test_file` — ghi test (**GUARD: chỉ `*_test.go`**)

---

## Bước 3b — Code Files (chuẩn bị scaffold, chưa tạo)

**Note:** Bạn chỉ download **planning files** bên trên. Code files sẽ scaffold **sau khi confirm Bước 3**.

### Code structure (sau confirm)

```
go-guardian/
├── pyproject.toml                    # deps
├── .env.example                      # config template
├── .gitignore
│
├── README.md                         # Project quick start
├── SPEC.md, EVAL.md                  # Planning (symlink từ outputs)
├── ARCHITECTURE.md, TOOL_INTERFACE.md # Planning (symlink từ outputs)
│
├── src/go_guardian/
│   ├── __init__.py
│   ├── cli.py                        # Typer entrypoint
│   ├── config.py                     # Config load
│   ├── llm/
│   │   ├── base.py                   # LLMProvider Protocol
│   │   ├── anthropic.py              # AnthropicProvider impl
│   │   ├── openai.py                 # Stub
│   │   └── gemini.py                 # Stub
│   ├── agent/
│   │   ├── loop.py                   # Agent loop core
│   │   ├── orchestrator.py           # Plan step
│   │   ├── review_worker.py          # Review step
│   │   ├── test_worker.py            # Test gen loop
│   │   └── report.py                 # Aggregate + report
│   ├── tools/                        # 7 tools
│   │   ├── git.py, fs.py, gotest.py, vet.py, coverage.py, writetest.py
│   ├── parsing/go_ast.py             # tree-sitter-go
│   └── prompts/                      # System prompts + few-shot
│
├── mcp/server.py                     # FastMCP server
│
├── tests/                            # Unit tests (test_*.py)
│
└── bench/
    ├── manifest.yaml                 # Eval cases
    ├── run_bench.py                  # Eval harness
    └── results.md                    # Eval results (auto-gen)
```

---

## Download Checklist

### Immediately download (Bước 1+2+3 planning):

- [x] `SPEC.md`
- [x] `EVAL.md`
- [x] `bench/manifest.yaml`
- [x] `ARCHITECTURE.md`
- [x] `TOOL_INTERFACE.md`
- [x] `FILES_INVENTORY.md` (file này)

### After confirm (Bước 3b code):

- [ ] All 30+ Python skeleton files (mình sẽ scaffold)

---

## Next Action

1. **Download 6 planning files** (trên)
2. **Review + confirm:** Có cần sửa gì không?
3. **Scaffold code:** Mình tạo 30+ Python files (skeleton + khung, sẵn sàng implement)

**Timeline:**

- Bước 1: Done ✅
- Bước 2: Done ✅
- Bước 3 planning: Done ✅ (6 files)
- Bước 3b code: Next (after confirm) ← You are here

