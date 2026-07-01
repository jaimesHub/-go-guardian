# Planning Phase Outputs — README

**Status:** ✅ **COMPLETE** — Ready for handoff to Implementation phase.

**Started:** 16/06/2026 
**Participants:** James + Claude (Alfred)

> Đây là **phase-meta doc**: mô tả phase Planning, entry/exit criteria, quality gate, handoff. **Không** chứa lại nội dung kế hoạch — WBS / milestones / risks / DoD / testing là của `PLANNING.md`; data structures / API contracts là của `TECHNICAL_DESIGN.md`. Trỏ tới chúng để tránh hai bản lệch nhau.

---

## What is Planning Phase?

**Objective:** Định nghĩa **HOW** — dịch brainstorm artifacts thành kế hoạch hành động (tasks, milestones, risks, testing) đủ để bắt đầu code mà không còn quyết định planning treo.

**Entrance criteria (từ Brainstorm — ✅ đủ):**
SPEC.md · EVAL.md · ARCHITECTURE.md · TOOL_INTERFACE.md · manifest.yaml

**Exit criteria (sang Implementation):**
`PLANNING.md` + `TECHNICAL_DESIGN.md` đủ để gõ story **S0.1 ngay**. → Đạt khi James duyệt 2 file.

---

## Quyết định cấu trúc (chốt — khác bản nháp brainstorm)

Bản nháp ban đầu định gộp tất cả vào **một** `PLANNING.md` (TDD + WBS + risk + milestones + testing + DoD), `TECHNICAL_DESIGN.md` để *optional*. **Đã đổi sang tách 2 file:**

| File | Vai trò | Read pattern |
|---|---|---|
| **`PLANNING.md`** | Execution plan: WBS (epic→story + AC), milestones + gate theo lịch, risk register, testing strategy, DoD | burn-down (đọc 1 lần, tick xong bỏ) |
| **`TECHNICAL_DESIGN.md`** | Code contracts: data structures, module API, dependency graph, error policy, invariants | reference (đọc lại mỗi story) |

**Lý do (BMAD/AI-driven):** dev agent nạp `TECHNICAL_DESIGN.md` làm context mỗi story → cần file contract *sạch*, không lẫn risk matrix/lịch. TDD đọc lại liên tục, WBS đọc 1 lần → hai vòng đời khác nhau → tách hợp lý.

**`TESTING_STRATEGY.md` riêng:** ❌ bỏ — gấp lại thành `PLANNING.md` §5 (solo + 2.5 ngày, tách file là over-engineering).

---

## Artifacts (2 file — đều PRIMARY)

### 1. `PLANNING.md` — Execution Plan
Mục lục (source of truth cho từng phần):
- §1 Lịch (16→20/06, deadline cứng)
- §2 **WBS** — 7 epic (E0 Scaffold · E1 Tools+MCP · E2 Parsing+LLM · E3 Loop+Review · E4 TestWorker+Report · E5 Eval · E6 Report+Demo), ~30 story đều có **acceptance criteria** = QA gate
- §3 **Milestones M0–M6** (theo *lịch*, không theo giờ trừu tượng)
- §4 **Risk register** (10 mục, R1 tree-sitter & R7 eval-nén là HIGH)
- §5 Testing strategy (3 mảng bắt buộc: guard · stopping conditions · parsing)
- §6 **Definition of Done** (9 mục)
- §7 Exit criteria phase

### 2. `TECHNICAL_DESIGN.md` — Code Contracts
- §1 Layout ↔ trách nhiệm (authoritative; superset của SPEC §10)
- §2 LLM layer (`Msg`/`ToolCall`/`LLMResponse`/`LLMProvider` Protocol)
- §3 Tool return convention (`ToolOutcome`, guard)
- §4 Parsing (`FileDiff`/`ChangedFunc`) · **§4.1 `LanguageAdapter` seam (SPEC §7)**
- §5–6 Domain types · Context & BudgetTracker
- §7 ToolDispatcher (MCP client) · §8 Workers & loop · §9 Config · §10 Dependency graph
- §11 Error-handling policy · §12 **Invariants** (test phải bảo vệ)

---

## Quality Gate (Planning complete khi)

- [x] Cấu trúc chốt: 2 file (PLANNING + TECHNICAL_DESIGN), testing gấp vào PLANNING §5
- [x] WBS rõ: 7 epic, story có AC, dependency-ordered
- [x] Milestones đo được: M0–M6 map lịch, mỗi M có gate chứng minh
- [x] DoD thực tế: 9 mục khả thi trong 16→20/06
- [x] Risks: 10 mục + mitigation (R1, R7 HIGH có hành động ngày cụ thể)
- [x] Contracts đủ code: data structures + API + invariants trong TECHNICAL_DESIGN
- [x] Đồng bộ chéo: README ↔ PLANNING ↔ TECHNICAL_DESIGN không lệch (xem mục dưới)

**Result:** ✅ PASS (chờ James duyệt) → Ready for Implementation.

---

## Consistency review & feedback (rà chéo 3 file)

**Đã đồng bộ (trong phạm vi 3 file):**
1. README mô tả phương án 1-file cũ → viết lại theo quyết định 2-file + trỏ source of truth.
2. README's WBS 5-phase (core-infra-first) / milestone-theo-giờ / 5-risk / 8-DoD đã *stale* → bỏ, trỏ về `PLANNING.md` (7 epic / milestone-theo-lịch M0–M6 / 10 risk / 9-DoD).
3. MCP path thống nhất: `src/go_guardian/mcp_server.py`, chạy `python -m go_guardian.mcp_server` (khớp ARCHITECTURE §7.3b); cập nhật `TECHNICAL_DESIGN.md` §1 & §10.
4. Thêm `LanguageAdapter` Protocol vào `TECHNICAL_DESIGN.md` §4.1 + story `S2.6` trong `PLANNING.md` — vì SPEC §7 cam kết seam này mà contract đang thiếu. (Go-only, không over-build.)
5. Thêm mapping 7 tool ↔ file trong `TECHNICAL_DESIGN.md` §1.

**Flag — nằm ở doc brainstorm (đã seal), James quyết có sửa không:**
1. **SPEC §10** đặt `mcp/server.py` ở *root* → không chạy được `python -m go_guardian.mcp_server`. Planning docs đã chuẩn hoá theo in-package; nên sửa SPEC §10 → `src/go_guardian/mcp_server.py`.
2. **EVAL.md §4** ghi harness là `run_bench.go` (file Go) nhưng manifest/README/PLANNING đều `run_bench.py` (Python). Project là Python → `.py` đúng; EVAL §4 có vẻ là typo, nên sửa.
3. **SPEC §10** layout thiếu `types.py`/`context.py`/`dispatch.py`/`adapter.py` → `TECHNICAL_DESIGN.md` §1 là layout implementation chuẩn (superset).

---

## Handoff to Implementation Phase

**Nhận:** `PLANNING.md` + `TECHNICAL_DESIGN.md`.

**Làm:**
1. Theo WBS `PLANNING.md` §2 đúng thứ tự epic (E0→E6); dev agent đọc `TECHNICAL_DESIGN.md` làm contract mỗi story.
2. Không sang epic kế khi milestone gate (PLANNING §3) chưa xanh.
3. **Action đầu (16/06):** S0.1 scaffold; chạy **song song S0.5 (verify tree-sitter, RISK-1)** vì nó là rủi ro HIGH block kiến trúc parsing.
4. Log tiến độ / decision / blocker theo SDLC framework (PROGRESS / DECISIONS / BLOCKERS).

**Key message:** *"Follow PLANNING.md theo epic. M0 hết 16/06: repo import sạch + CLI chào + chốt verdict tree-sitter. Bắt đầu E0 ngay."*

---

## References
- Brainstorm: `brainstorm_README.md` + SPEC/EVAL/ARCHITECTURE/TOOL_INTERFACE/manifest
- Plan: `PLANNING.md` · Contracts: `TECHNICAL_DESIGN.md`
- Repo target: github.com/jaimesHub/bookmark-management
- Handbook: AIE1_Final_Project_Handbook.pdf (rubric)

**Next action → Implementation phase, story S0.1 + S0.5.**
