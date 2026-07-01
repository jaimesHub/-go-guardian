# go-guardian — Project Specification

> **Working title (provisional).** Một CLI agent chạy local, nhận một Go `git diff`, vừa **review** thay đổi vừa **generate + chạy unit test** cho code vừa đổi, rồi xuất *một* report gộp. Bản "CodeRabbit clone" tối giản, terminal-native — xây để chứng minh **Agent design**, **Tool/MCP integration**, và **evaluation nghiêm túc**.

**Capstone:** AI Engineer — Module 1 · **Track:** Code Agent (combine Review + Test-Gen)
**Status:** Bước 1 (scope) — ✅ chốt · Bước 2 (eval) — đang làm · Bước 3 (repo/stack) — chưa

---

## 1. Bài toán & người dùng

Dev/nhóm nhỏ chưa dùng CodeRabbit muốn một **quality gate ngay trong terminal**, chạy *trước khi* mở PR: soi nhanh các rủi ro trong diff và tự bù test cho code mới đổi. Mục tiêu không phải production-ready, mà là một agent đủ tốt để tự hào đưa vào portfolio.

Nguyên tắc xuyên suốt: *cùng một agent loop; toolbelt = git + Go toolchain; system prompt = "senior Go reviewer".*

---

## 2. Goals / Non-goals

**Goals**
- Review một diff theo rubric Go, xuất findings có cấu trúc (severity · category · suggestion).
- Generate unit test cho code đổi, chạy, lặp đến khi pass; báo cáo coverage delta.
    - code đổi: hàm Go bị chạm bởi diff hiện tại của developer, phát hiện bằng parse diff + AST.
    - git diff
    - test worker bù test cho những hàm đó; trong loop chỉ sửa test, không cập nhật logic hàm.
- Đóng toolbelt thành một MCP server tái dùng được.
- Có một bộ eval định lượng (không chỉ "chạy được").

**Non-goals (chưa có trong MVP)**
- ❌ Tự ý sửa source code (autonomous fix). `fix` chỉ *gợi ý patch trong report*.
- ❌ Post comment lên GitHub/GitLab PR (đẩy xuống stretch).
- ❌ Multi-language (chỉ Go).
- ❌ Web UI, agentic chat, Mermaid diagram, multi-LLM, cơ chế "học từ dismiss".
- ❌ Multi-agent system nặng (xem §5 — chỉ là 2 *pha* của một loop).

---

## 3. Clone gì từ CodeRabbit (và bỏ gì)

| Clone (MVP) | Bỏ / để stretch |
|---|---|
| Review line-level: severity + category + suggestion | Agentic chat |
| Summary của diff | Nút "apply fix" / auto-fix source |
| **Unit test generation** cho code đổi (điểm combine 1+2) | Mermaid sequence/architecture diagram |
| Report markdown ra CLI + file | Post PR comment, multi-LLM, config "learning" |

---

## 4. Giao diện CLI

```
go-guardian review --base main          # diff HEAD..main (mặc định)
go-guardian review --staged             # review staged changes (pre-commit)
go-guardian review --path internal/     # giới hạn phạm vi
go-guardian review --output report.md
go-guardian review --no-tests           # chỉ review, bỏ test-gen
go-guardian review --strict             # ngưỡng severity strict hơn
```

**Output report** (stdout + file): `Summary` → `Findings` (`file:line · severity · category · message · suggested patch`) → `Tests` (đã gen, pass/fail) → `Coverage delta`.

**Exit code:** `≠ 0` nếu có finding mức `high` → cắm được vào pre-push hook / CI gate. Đây là phần demo "chạy được" rõ ràng nhất.

---

## 5. Kiến trúc

Một agent loop (`Observe → Think → Act → loop`), **hai phases** — framing Orchestrator-Workers nhưng *không* phải multi-agent nặng:

```
git diff ──▶ Plan ──▶ Review worker ──┐
                  └──▶ Test worker  ──┴──▶ Aggregate ──▶ Report
```

- **Plan:** agent tự liệt kê sẽ 'soi' gì + file nào cần đọc thêm context (trước khi đọc code). Tăng tính chủ đích (ăn điểm Agent design).
- **Review worker:** phân tích diff theo rubric Go → findings JSON.
- **Test worker:** gen test cho hàm đổi → chạy → đọc fail → sửa *test* → lặp.
- **Aggregate:** gộp findings + kết quả test + coverage delta thành report.

### 5.1 Làm rõ hai vòng lặp (quyết định quan trọng)

Đây là **Loop B (test-generation)**, *không phải* Loop A (bug-fix kiểu Claude Code). Guardrails:

1. **Test worker CHỈ được ghi file `*_test.go`** — enforce ở *tool boundary*, không chỉ ở prompt (xem §6.1 `write_test_file`).
2. Một test vừa gen mà fail theo kiểu nghi là **bug thật** → đẩy sang **Review worker thành một finding**, *tuyệt đối không* tự vá source. Cách này nối hai pha lại với nhau một cách tự nhiên.
3. `fix` = *xuất patch gợi ý trong report*, người dùng tự apply. Không bao giờ auto-apply.

### 5.2 Stopping conditions & guardrails

- Max iterations / mỗi test target (vd 3).
- Budget tổng: max tokens / max cost / wall-clock timeout.
- Timeout mỗi tool call; không bao giờ loop vô hạn (sẽ được verify trong eval §Bước 2).

### 5.3 Strict scope test-gen

Test worker MVP **chỉ nhắm hàm "thuần"**: deterministic, ít/không dependency ngoài, không cần mock DB/HTTP/clock. Hàm cần mock → bỏ qua, ghi nhận trong report. Việc agent "bó tay" với hàm cần mock chính là material cho Failure Analysis.
    - Hàm thuần = hàm Go trong diff mà agent có thể tự gen unit test đơn giản: logic gói gọn, assert trực tiếp, không mock DB/HTTP/clock. Không đồng nghĩa pure function học thuật (GenerateCode dùng rand vẫn được). 
    - Hàm service/handler cần mock → ngoài MVP, để stretch và là điểm thảo luận trong Failure Analysis.

---

## 6. Toolbelt & MCP plan

### 6.1 Danh sách tool

| Tool | Nhiệm vụ | Trong MCP server? |
|---|---|---|
| `git_diff` | Lấy diff (base/staged/path) | ✅ |
| `read_file` | Đọc nội dung file | ✅ |
| `search_repo` | Tìm code liên quan ngoài diff (nơi gọi tới hàm đổi) → context | ✅ |
| `run_tests` | **Chạy lệnh test của project** (discover, không hardcode — xem §6.3) | ✅ |
| `run_vet` | `go vet` / `golangci-lint` làm tín hiệu phụ cho review | ✅ |
| `get_coverage` | `go test -coverprofile` → đọc coverage | ✅ |
| `write_test_file` | Ghi file test — **reject mọi path không phải `*_test.go`** (guardrail) | ✅ |
| Plan / rubric / aggregate report | Logic điều phối nội bộ của agent | ❌ (trong agent process) |

### 6.2 MCP — dùng cho gì, khi nào, tại sao

**Tại sao build MCP server (không coi là "optional"):**
1. **Rubric cho Tool/MCP Integration 20%** — tự viết một FastMCP server nhỏ là cách *sạch nhất* để ăn trọn phần này.
2. **Tái dùng & portable** — toolbelt tách khỏi agent thì có thể *cắm thẳng vào Claude Desktop / Cursor* và để con người tự gọi tay. Đây vừa là demo mạnh ("MCP server hoạt động độc lập với agent"), vừa đúng tinh thần khóa học.
3. **FastMCP** sinh schema từ type hints với rất ít boilerplate.

**Cái gì NẰM TRONG MCP server:** các *capability tương tác thế giới* — đọc/diff/search repo, chạy test/vet, đọc coverage, ghi file test. Đây là "toolbelt" mà một model cần để *hành động*.

**Cái gì KHÔNG nằm trong MCP (ở agent process):** planning, rubric review, vòng lặp iterate, enforce budget/guardrail, ghép report. Lý do: **MCP để expose *capability*, không phải *control flow*.** Reasoning/loop của agent là *agent*, không phải một "tool".

**Khi nào MCP vs plain in-process function:**
- Dùng **MCP** khi: (a) muốn capability tái dùng across hosts (Claude Desktop, Cursor, agent của ta), (b) là một side-effecting capability có schema rõ, (c) muốn lợi ích chấm điểm/demo.
- Dùng **plain function** khi: là logic nội bộ thuần (parse AST, diff string, ghép markdown) — không expose cho model, không có lợi ích tái dùng. Bọc những cái này vào MCP là over-engineering.

### 6.3 `run_tests` discover lệnh của project (không hardcode `go test`)

Agent đọc lệnh test từ (theo thứ tự ưu tiên): `Makefile` target / `Taskfile` / chỉ dẫn trong `README`/`CLAUDE.md` → fallback `go test ./...`. Điều này làm agent thích nghi với repo thật thay vì giả định — ăn điểm Tool Design + reliability.

---

## 7. Scope — MVP vs Stretch

**MVP (phải có — xương sống gradable)**
1. Parse `git diff` → file + hunk + (qua `go/parser` AST) các hàm Go bị đổi.
2. Review worker theo rubric Go (error handling bị nuốt, thiếu nil-check, naming, thiếu `defer Close`, concurrency), output findings JSON có severity.
3. Test worker (scope §5.3): gen → run → sửa test → lặp → dừng theo §5.2.
4. Aggregate → report + coverage delta.
5. Agent loop có stopping condition + guard.
6. Toolbelt gói trong **một FastMCP server**.
7. Chạy được trên Go repo thật.

**Stretch (optional, để scalable)**
- Post findings lên GitHub PR qua GitHub MCP (vị "computer use" — cầu sang Track B).
- Summary kiểu walkthrough + Mermaid diagram.
- `.go-guardian.yaml` config (rule, threshold, paths bỏ qua).
- Sinh mock (testify/mockery) để test cả hàm có dependency.
- Cache theo file-hash → review incremental.

**Thiết kế cho scalable mà không build ngay:** định nghĩa interface `LanguageAdapter` (`parse-changed-funcs` / `run-tests` / `coverage`) và chỉ implement `GoAdapter`. Sau thêm `TSAdapter` không phải đập lại core.

---

## 8. Definition of Done

- `go-guardian review --base main` trên repo Go thật → ra report hoàn chỉnh, không crash, dưới ngưỡng thời gian/chi phí.
- Review bắt được ≥ baseline lỗi (định lượng ở Bước 2).
- Test gen compile được, ≥ X% pass, coverage trên file đổi *tăng*, mutation score đạt ngưỡng.
- Agent **không loop vô hạn** (chứng minh stopping condition).
- Có trang Failure Analysis trung thực: fail ở đâu, vì sao.

---

## 9. Quyết định đã chốt (sau Bước 2–3)

- **Tên:** `go-guardian` (vẫn provisional — đổi sau cũng được).
- **Ngưỡng eval:** xem `EVAL.md` (coverage/mutation parity, recall/precision) — bám repo `bookmark-management`.
- **Ngôn ngữ & framework:** **Python 3.12+**, agent loop **viết từ đầu** (không LangChain/LangGraph cho core; framework chỉ tham khảo ở homework).
- **LLM:** interface `LLMProvider` + impl **Anthropic** cho MVP; OpenAI/Gemini là extension point.

---

## 10. Tech stack & repo layout

| Lớp | Lựa chọn | Ghi chú |
|---|---|---|
| CLI (người dùng gọi) | **Typer** *(hoặc `argparse` stdlib nếu muốn zero-dep)* | Chỉ parse flag → gọi agent. **Không** thay thế FastMCP. |
| MCP server (expose tool cho model) | **FastMCP** | Bọc `tools/` core → toolbelt portable (cắm Claude Desktop/Cursor). Phần handbook khuyến nghị. |
| Parse Go | **tree-sitter-go** (binding Python) | Map changed-lines → changed-funcs, in-process. Alt: sidecar Go `go/parser` nếu cần type-info. |
| LLM | `LLMProvider` + `AnthropicProvider` | Normalize tool-calling; provider khác = adapter mỏng. |
| Agent ↔ tools | Agent làm **MCP client** tới chính server của mình | Demo MCP end-to-end (ăn 20% Tool/MCP). |

> **Typer vs FastMCP:** khác *lớp*, không loại trừ. FastMCP expose tool cho **model** (giữ nguyên, đúng handbook). Typer parse **CLI** cho **người** gõ lệnh. Không dựng CLI bằng FastMCP được, và không expose tool bằng Typer được.

```
go-guardian/
├── pyproject.toml · README.md · SPEC.md · EVAL.md
├── src/go_guardian/
│   ├── cli.py                 # Typer entrypoint: `review`
│   ├── config.py              # provider, budget, max_iters
│   ├── mcp_server.py          # FastMCP bọc tools/ — chạy `python -m go_guardian.mcp_server`
│   ├── agent/                 # types.py · context.py · dispatch.py · adapter.py(LanguageAdapter) · loop.py · orchestrator.py · review_worker.py · test_worker.py · report.py · prompts/
│   ├── llm/                   # base.py (Protocol) · anthropic.py · openai.py(stub) · gemini.py(stub)
│   ├── tools/                 # git · fs · search · gotest · vet · coverage · writetest(guard *_test.go)
│   └── parsing/go_ast.py      # tree-sitter-go: diff lines → changed funcs
├── bench/                     # manifest.yaml · run_bench.py · results.md
└── tests/                     # test của chính go-guardian
# Layout chi tiết (data structures + API) — xem TECHNICAL_DESIGN.md §1.
```

---

## 11. Agent Design Rationale (map Session 5 — Agent Design Patterns)

**Triết lý "complexity is earned":** go-guardian là *workflow có đúng một vòng agentic được kiếm về chỗ cần* — review/aggregate là bước xác định; chỉ **test worker** mới là loop tự trị thật (số vòng không biết trước).

**Dùng 3/5 pattern:**
- **Orchestrator-Workers** — plan → dispatch review/test → aggregate.
- **Routing** — review path vs test path theo loại file/hàm đổi.
- **Evaluator-Optimizer** — test worker: gen (optimizer) → run + đọc fail (evaluator) → sửa → lặp.

**Mỗi guardrail counter một failure mode (Session 5):**

| Failure mode | Cách go-guardian chặn |
|---|---|
| Too much autonomy | Bỏ auto-fix (chỉ gợi ý patch); test worker chỉ ghi `*_test.go` |
| Too many tools | Toolbelt gọn (~7 tool) |
| No feedback loop | Test worker có loop run-tests; review feed `go vet` |
| No ground truth | Toàn bộ eval (manifest + mutation + ablation) = ground truth |
| Poor tool design | `run_tests` discover lệnh repo; `write_test_file` có guard |

→ Map thẳng vào **Thiết kế Agent (20%)** + **Failure Analysis (15%)** của báo cáo.

---

## 12. Roadmap

- **Bước 1 — Scope** ✅
- **Bước 2 — Eval plan** ✅ (`EVAL.md` + `bench/manifest.yaml`)
- **Bước 3 — Tech stack & layout** ✅ (mục 9–11)
- **Tiếp theo:** scaffold skeleton → implement MCP server + agent loop → chạy bench.
