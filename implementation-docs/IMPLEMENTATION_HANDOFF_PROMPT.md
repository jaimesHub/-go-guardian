# IMPLEMENTATION_HANDOFF_PROMPT.md — go-guardian

> **Cách dùng:** paste TOÀN BỘ phần dưới (`---`) vào session AI dev (Claude Code / Cowork / chat mới có quyền đọc repo) để khởi động Implementation phase. Giả định agent đọc được file trong repo.

---

# go-guardian — Implementation Phase Kickoff

## Vai trò & nhiệm vụ
Bạn là **implementation engineer** cho `go-guardian`: một CLI agent (Python) nhận Go `git diff`, vừa **review** vừa **gen + chạy unit test** cho code đổi, xuất **một** report gộp. Đây là capstone AI Engineer Module 1 — Track Code Agent. 
Mục tiêu: **MVP gradable + demo 20/06**, không phải production-ready.

## Phương pháp
AI + **BMAD** (doc-driven) + SDLC. Implement **story-by-story** theo backlog, tôn trọng milestone gate. Code **bám contract** — không tự ý lệch design.

## Đọc trước khi code (đúng thứ tự)
1. **`TECHNICAL_DESIGN.md`** — hợp đồng code (data structures, module API, dependency graph, error policy, invariants). **Nguồn sự thật về CODE.** Layout §1 là authority.
2. **`PLANNING.md`** — backlog 7 epic → ~30 story + acceptance criteria (AC); milestones M0–M6; risk register; DoD. **Nguồn sự thật về PLAN.**
3. Reference khi cần: `SPEC.md` (scope/non-goals), `ARCHITECTURE.md` (agent loop / worker / MCP stdio), `TOOL_INTERFACE.md` (I/O + guard từng tool), `EVAL.md` + `bench/manifest.yaml` (eval ground truth, SHA thật).

## Luật cứng — non-negotiable (vi phạm = sai design)
1. **`write_test_file` chỉ ghi path khớp `^.*_test\.go$`** + validate Go syntax trước khi ghi. **Không bao giờ** chạm source `.go`. Đây là cơ chế an toàn duy nhất.
2. **Không auto-fix.** `Finding.suggestion` là string gợi ý; không tồn tại đường apply vào source.
3. **Agent loop luôn kết thúc** — 5 stopping conditions (budget · timeout · max_iter · model-done · error-loop). Không loop vô hạn.
4. **Mọi tool call qua `ToolDispatcher`** (single choke-point: tracking + đếm 3-consecutive-error).
5. **Contract-first:** phát hiện contract sai/thiếu → sửa `TECHNICAL_DESIGN.md` TRƯỚC, rồi mới code. Không sửa lén trong code.
6. **Scope freeze:** chỉ MVP theo DoD (PLANNING §6). Stretch (tier-3 handler test, GitHub posting, Mermaid, mock-gen) **chỉ sau khi DoD xanh**.

## Thứ tự build (không nhảy cóc qua gate)
`E0 Scaffold → E1 Tools+MCP → E2 Parsing+LLM+Adapter → E3 Loop+Orchestrator+Review → E4 TestWorker+Aggregator+Report → E5 Eval → E6 Report+Demo`
Mỗi epic xong → kiểm milestone gate (PLANNING §3) **xanh** rồi mới sang epic kế.

## Action mở màn — 16/06, làm NGAY
- **S0.1–S0.4:** scaffold pyproject (py3.12), repo layout theo TECHNICAL_DESIGN §1, `config.py`, CLI skeleton (Typer `review`).
- **S0.5 (song song):** verify binding **tree-sitter-go** — parse 1 file `.go` ra AST. ⚠️ **RISK-1 HIGH.** Fail → chốt fallback sidecar `go/parser` **ngay**, đừng để surprise ngày 18.
- **Gate M0:** repo import sạch + `go-guardian review --help` chạy + có verdict tree-sitter.

## Workflow mỗi story (BMAD)
Đọc AC của story → đọc đúng section `TECHNICAL_DESIGN.md` liên quan → implement → thoả AC (**AC = QA gate**) → đóng story. Ưu tiên test 3 mảng *bắt buộc* (PLANNING §5): **guard · stopping conditions · parsing**.

## Log (SDLC)
- `implementation-logs/PROGRESS.md` — story xong, gate xanh.
- `implementation-logs/DECISIONS.md` — "tại sao chọn X" (vd tree-sitter vs sidecar, model nào).
- `implementation-logs/BLOCKERS.md` — kẹt gì + cách gỡ.

## Môi trường
- Python 3.12+; Anthropic SDK, key ở env `ANTHROPIC_API_KEY` (**không hardcode**). **Pin model cụ thể trong `config.py`** — TECHNICAL_DESIGN §9 đang để placeholder.
- Target repo eval: `github.com/jaimesHub/bookmark-management` (Go, coverage ~91.5%).
- Mutation testing: **gremlins**, chỉ chạy **per-target function** (không cả repo).
- MCP server chạy `python -m go_guardian.mcp_server` (stdio); verify cắm **Claude Desktop** ở story S1.8.

## DoD MVP — must-have gradable (đầy đủ ở PLANNING §6)
- `review --base main` end-to-end → report.md, không crash, dưới budget/timeout.
- Review bắt **≥4/6** in-scope bug; **BUG-01 + BUG-04 bắt buộc**.
- Test worker gen + compile test tier 1–2.
- MCP expose đủ **7 tool**, verify qua Claude Desktop.
- **5** stopping conditions + guard `*_test.go` (đều có test).
- Eval harness chạy → `results.md` có metric vs ngưỡng EVAL.md.

## Rủi ro nóng (PLANNING §4)
- **R1** tree-sitter binding → verify Day 1 (S0.5).
- **R7** eval bị nén cuối → ép **1 eval case smoke chạy thông ngày 18/06**, 19/06 chỉ scale.
- **R3** test-worker loop không hội tụ → chứng minh bằng tier-1 `GenerateCode` trước tier-2.

## Lệnh khởi động
> "Đọc `TECHNICAL_DESIGN.md` + `PLANNING.md`. Bắt đầu **E0**: S0.1 scaffold + S0.5 verify tree-sitter song song. Báo lại **verdict tree-sitter** + trạng thái **M0** trước khi xin phép sang E1."
