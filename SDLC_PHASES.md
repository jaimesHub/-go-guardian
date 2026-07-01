# SDLC_PHASES.md — Project Phases & Handoff Framework

**Mục đích:** Define structure, artifacts, quality gates cho mỗi phase của go-guardian capstone.  
**Áp dụng cho:** AI Engineering Module 1 — Capstone project (go-guardian).

---

## Phase Framework Overview

```
Phase 1:        Phase 2:        Phase 3:                Phase 4:        Phase 5:
Brainstorm  →   Planning    →   Implementation      →  Testing     →  Completion
  (DONE)       (✅ DONE)      (🔄 E0✅ E1✅ E2✅→E3)    (After 3)       (Final)
  ✅             ✅            📋💻🚀               📊              📝
```

| Phase | Duration | Folder | Outputs | Status |
|---|---|---|---|---|
| **1. Brainstorm** | 4 sessions | `brainstorm-docs/` | 5 artifacts (SPEC, EVAL, ARCH, TOOLS, manifest) | ✅ **DONE** |
| **2. Planning** | 2–4 hours | `planning-docs/` | **PLANNING.md** (WBS 7 epic) + **TECHNICAL_DESIGN.md** (API contracts) | ✅ **DONE (6/16)** |
| **3. Implementation** | 12–16 hours | `go-guardian/` | Code + tests (Epic 0→6 per WBS) | 🔄 **IN PROGRESS (6/17): E0✅ E1✅ E2✅ → Starting E3** |
| **4. Testing & Eval** | 3–4 hours | `eval-results/` | Metrics + analysis vs thresholds | ⏳ After E4 |
| **5. Completion** | 2–3 hours | `(root)` | Final report + demo script + retrospective | ⏳ Final (6/20) |

---

## Phase 1: Brainstorm ✅ (COMPLETE)

### Objective
Define **WHAT** to build: problem, vision, scope, metrics, architecture, contracts.

### Inputs
- Khóa học syllabus (module-1.md, AIE1_Final_Project_Handbook.pdf)
- Reference repo (bookmark-management)
- Session 5: Agent Design Patterns notes

### Activities
1. Explore problem space (CodeRabbit clone for Go)
2. Identify constraints (single dev, 4–6 hrs coding, rubric 20% design)
3. Sketch architecture (orchestrator-workers + agentic loop)
4. Define success metrics (recall ≥4/6, coverage parity ≥0.90)
5. Plan evaluation methodology (ablation + augment + mutation)
6. Define system contracts (7 tools + I/O)

### Outputs (→ `brainstorm-docs/`)

| Artifact | Contains | Pages |
|---|---|---|
| **SPEC.md** | Problem + vision (§1–2), scope + non-goals (§3–8), tech stack (§9–12), agent design rationale (§11) | 4 |
| **EVAL.md** | Metrics (§1), eval methodology (§2: ablation + augment), targets & thresholds (§3) | 3 |
| **manifest.yaml** | Ground truth: 6 in-scope bugs (SHAs + locations), 6 clean PRs, 3 test targets (tier 1-3) | 2 |
| **ARCHITECTURE.md** | Agent loop (§2–3), orchestrator (§3), workers (§4–5), aggregator (§6), tools (§7), failure modes (§8), Session 5 mapping (§9) | 8 |
| **TOOL_INTERFACE.md** | 7 tools: git_diff, read_file, search_repo, run_tests, run_vet, get_coverage, write_test_file (with GUARD) | 6 |

### Quality Gate ✅
- [x] Problem statement clear (can explain in 1 sentence)?
- [x] Success criteria measurable (EVAL §1)?
- [x] Architecture coherent (ARCHITECTURE §1–3, loop diagram)?
- [x] All contracts defined (TOOL_INTERFACE.md, 7 tools)?
- [x] Risks documented (ARCHITECTURE §8, failure modes)?
- [x] Eval ground truth concrete (manifest.yaml with SHAs)?
- [x] Tech decisions rationale (SPEC §9–12)?

### Handoff to Planning
**→ All 5 artifacts above serve as INPUT for Planning phase.**

Key handoff message:
> "Agent is ready to design in detail. All boundaries defined, risks listed, eval approach locked. Now: break down into tasks, estimate hours, define milestones."

---

## Phase 2: Planning ✅ (COMPLETE — June 16, 2026)

### Objective ✅
Define **HOW** to build: detailed design, work breakdown, milestones, testing approach, risk mitigation.

### Activities Completed ✅

1. **Detailed Technical Design (TDD)** ✅
   - ✅ 12 sections (layout, LLM, tools, parsing, domain types, context, dispatch, workers, config, dependency graph, error handling, invariants)
   - ✅ 11 modules + responsibility mapping
   - ✅ LanguageAdapter Protocol + GoAdapter implementation
   - ✅ Error handling policy (tool → tracker → loop → report)

2. **Work Breakdown Structure (WBS)** ✅
   - ✅ 7 epics (E0→E6): Scaffold, Tools+MCP, Parsing+LLM, Loop+Orchestrator, TestWorker+Aggregator, Eval, Report+Demo
   - ✅ ~30 stories total with **acceptance criteria (AC)** for each
   - ✅ Dependency-ordered: leaf (tools) → middle (workers) → top (loop) → CLI
   - ✅ Estimate: 12–16 hours (4–6 days @ 3–4 hrs/day)

3. **Risk Analysis & Mitigation** ✅
   - ✅ 10 documented risks (R1–R10)
   - ✅ 2 HIGH: R1 (tree-sitter) + R7 (eval dồn đuôi) — with explicit day-of-execution plans
   - ✅ Each risk has impact + mitigation + execution date

4. **Milestones & Quality Gates** ✅
   - ✅ M0: (16/06) repo import sạch + CLI chào + tree-sitter verdict
   - ✅ M1: (mid-17/06) Claude Desktop gọi `git_diff` qua MCP
   - ✅ M2: (hết 17/06) diff → ChangedFunc; AnthropicProvider call ok
   - ✅ M3: (mid-18/06) `review --no-tests` ra findings
   - ✅ M4: (hết 18/06) `review --base main` end-to-end → report.md + exit code
   - ✅ M5: (hết 19/06) bench đầy đủ → results.md
   - ✅ M6: (20/06) demo dry-run pass

5. **Testing Strategy** ✅
   - ✅ 3 critical mảng: guard (`write_test_file` unit test), stopping conditions (5 conditions), parsing (diff → ChangedFunc)
   - ✅ Unit tests: ~80% coverage on loop + guard + parsing
   - ✅ Integration: 1 small Go repo end-to-end test
   - ✅ Evaluation: benchmark harness on manifest.yaml cases (EVAL.md)

### Outputs (→ `planning-docs/`) ✅

| Artifact | Contains | Status |
|---|---|---|
| **PLANNING.md** | WBS (7 epic, ~30 story) + 6 milestones (M0–M6) + 10 risks + 9 DoD items + testing strategy | ✅ **COMPLETE** |
| **TECHNICAL_DESIGN.md** | 12 sections: layout + API contracts + data structures + error policy + invariants | ✅ **COMPLETE** |
| **README.md** | Phase overview + handoff criteria + next action | ✅ **COMPLETE** |

### Quality Gate ✅ (All passed)
- [x] WBS clear (7 epics, ~30 stories, each has AC)
- [x] Dependencies explicit (dependency graph, build order M0→M6)
- [x] Milestones measurable (6 gates with calendar dates 16→20/06)
- [x] Definition of Done realistic (9 items, achievable in time budget)
- [x] Risks listed + mitigations assigned (10 risks, 2 HIGH with action plans)
- [x] Testing strategy concrete (3 critical mảng, unit/integration/eval approach)
- [x] **All planning decisions locked** — ZERO blockers for implementation

### Handoff to Implementation ✅
**→ PLANNING.md** serves as task list + milestone checklist.  
**→ TECHNICAL_DESIGN.md** serves as code reference (read per story).

Key handoff message:
> "M0 goal (16/06): repo import sạch + CLI chào + tree-sitter verdict.  
> M4 (18/06): `go-guardian review` produces report.md end-to-end.  
> No more planning decisions — all contracts locked. Code now."

---

## Phase 3: Implementation 🔄 (IN PROGRESS — 17/06, 9/12 hrs elapsed)

### Status Update (17/06)
- ✅ **E0: Scaffold** — M0 gate CONFIRMED (repo structure, CLI, sidecar fallback)
- ✅ **E1: Tools + MCP** — M1 gate CONFIRMED (20/20 tests green, all 7 tools callable)
- ✅ **E2: Parsing + LLM** — M2 gate CONFIRMED (11/11 tests green, sidecar extended, AnthropicProvider verified)
- 🔄 **E3: Loop + Orchestrator** — STARTING NOW (M3 target: mid-18/06)

### Objective
Build **HOW** to code: scaffold + implement 7 epics per WBS, test as you go.

### Inputs (from Planning)
- PLANNING.md (WBS + milestones)
- All brainstorm + planning artifacts (reference)
- **Implementation logs:** PROGRESS.md, DECISIONS.md, BLOCKERS.md (all updated 17/06)

### Activities (per WBS Phase order — Progress Update)

**Phase 1: Core Infrastructure (4–6 hrs) ✅ COMPLETE (E0: Scaffold)**
- ✅ Scaffold `pyproject.toml`, venv setup (Python 3.12)
- ✅ `config.py` (load env, provider selection)
- ✅ `llm/base.py` (LLMProvider Protocol + types)
- ✅ `llm/anthropic.py` (AnthropicProvider impl)
- ✅ CLI skeleton with Typer
- **Gate M0:** ✅ Confirmed (17/06)

**Phase 2: Tools Layer (3–4 hrs) ✅ COMPLETE (E1: Tools + MCP)**
- ✅ All 7 tools implemented: `git_diff`, `read_file`, `search_repo`, `run_tests`, `run_vet`, `get_coverage`, `write_test_file`
- ✅ `tools/base.py` (ToolOutcome wrapper type)
- ✅ `parsing/go_ast.py` (skeleton, extended in E2)
- ✅ `mcp_server.py` (FastMCP + 7 tools)
- ✅ `agent/dispatch.py` (ToolDispatcher, MCP client)
- ✅ Tests: 7/7 guard + 4/4 dispatch + 9/11 integration = **20/20 green**
- **Gate M1:** ✅ Confirmed (17/06)

**Phase 2.5: Parsing + LLM (Parsing layer + Providers) ✅ COMPLETE (E2: Parsing + LLM)**
- ✅ Sidecar extended: `go_parser_sidecar` now outputs signature + body
- ✅ `parsing/go_ast.py` extended: `parse_diff`, `changed_funcs`, `is_pure_candidate` heuristic
- ✅ `llm/anthropic.py` (real AnthropicProvider.complete with tool_use mapping)
- ✅ `llm/openai.py`, `gemini.py` (stubs)
- ✅ `agent/adapter.py` (LanguageAdapter Protocol + GoAdapter)
- ✅ Tests: 7/7 parsing + 4/4 LLM = **11/11 green**
- **Gate M2:** ✅ Confirmed (17/06)

**Phase 3: Workers + Loop (4–5 hrs) 🔄 STARTING NOW (E3: Loop + Orchestrator)**
- ⏳ `agent/context.py` (`Context` + `BudgetTracker`)
- ⏳ `agent/loop.py` (`AgentLoop` with 5 stopping conditions)
- ⏳ `agent/orchestrator.py` (plan step + ReviewWorker)
- ⏳ `agent/review_worker.py` (one-shot review → findings)
- ⏳ `prompts/` (system prompts + few-shot)
- **Target gate M3:** `go-guardian review --no-tests` outputs findings JSON (mid-18/06)

**Phase 4: Test Worker + Report (3–4 hrs) ⏳ QUEUED (E4: TestWorker + Report)**
- ⏳ `agent/test_worker.py` (gen→write→run→fix, max_iters=3)
- ⏳ `agent/report.py` (aggregate + markdown)
- ⏳ Tests: end-to-end validation
- **Target gate M4:** `go-guardian review --base main` full report (hết 18/06)

**Phase 5: Interface + Tests + Eval (2–3 hrs) ⏳ QUEUED (E5: Eval)**
- ⏳ `bench/run_bench.py` (eval harness on manifest.yaml)
- ⏳ Full test suite (≥80% coverage)
- **Target gate M5:** Benchmark results + metrics (hết 19/06)

### Outputs (→ `go-guardian/` + `implementation-logs/`)

| Artifact | Contains | Purpose |
|---|---|---|
| **go-guardian/** | All code (src/, mcp/, tests/, bench/, config files) | Executable project |
| **DECISIONS.md** | "Why did you choose X over Y?" (e.g., tree-sitter vs sidecar Go) | Learning + future reference |
| **BLOCKERS.md** | "Got stuck here, fixed it like this" (learnings) | Knowledge base |
| **PROGRESS.md** | "M1 ✅, M2 ✅, M3 ⏳" | Milestone tracking |

### Quality Gate (per Milestone) — Status Update

**Completed ✅**
- **M0 (16/06):** ✅ Repo imports sạch, CLI --help works, sidecar verdict: FALLBACK
- **M1 (17/06):** ✅ All 7 tools callable via MCP, 20/20 tests green, full integration verified
- **M2 (17/06):** ✅ Diff → ChangedFunc with signature, AnthropicProvider mapping verified, sidecar extended

**In Progress 🔄**
- **M3 (mid-18/06):** `go-guardian review --no-tests` produces findings JSON (E3 task)
- **M4 (hết 18/06):** `go-guardian review --base main` end-to-end → report.md + exit code (E4 task)
- **M5 (hết 19/06):** All 5 stopping conditions enforced + passing (E5 eval)

### Handoff to E3
→ E0+E1+E2 complete (31/31 tests green) + parsing + LLM layers ready → start E3 orchestration.

---

## Phase 4: Testing & Evaluation (Bước 5)

### Objective
Verify **WHAT** works: does agent meet success criteria (recall, coverage, mutation)?

### Inputs (from Implementation)
- `go-guardian/` (compiled, runnable)
- EVAL.md + manifest.yaml (ground truth)
- `tests/` (unit + integration tests)
- bookmark-management repo (eval target)

### Activities
1. **Unit tests:** Run `pytest tests/` (mock Go output, verify parsing)
2. **Integration tests:** Run on small test Go repo (verify end-to-end flow)
3. **Evaluation:** Run `bench/run_bench.py` on manifest.yaml cases
   - Review worker: measure recall (found ≥4/6 bugs?) + precision (FP ≤1 per clean PR?)
   - Test worker: measure coverage parity (≥0.90?) + mutation parity (≥0.80?)
4. **Analysis:** Interpret results vs thresholds (EVAL §3)
5. **Failure analysis:** Document what didn't work + why (e.g., "BUG-09 expected miss, as designed")

### Outputs (→ `eval-results/`)

| Artifact | Contains | Purpose |
|---|---|---|
| **results.md** | Auto-gen from bench harness: bug recall, precision, coverage delta, mutation score per target | Ground truth metrics |
| **analysis.md** | Interpretation + discussion: "recall 5/6 ✅, coverage parity 0.92 ✅, mutation 0.85 🟡" | Assessment |
| **KNOWN_ISSUES.md** | What didn't work + why (e.g., "handler tests not generated: tier 3 stretch") | Honesty |

### Quality Gate
- [ ] Unit tests pass (`pytest` ≥80% coverage)?
- [ ] Integration test passes (end-to-end)?
- [ ] Eval recall ≥ threshold (4/6 in-scope bugs)?
- [ ] Eval precision OK (≤~1 FP per clean PR)?
- [ ] Coverage parity ≥ threshold (0.90)?
- [ ] Mutation parity ≥ threshold (0.80)?
- [ ] Failure Analysis documented (honesty)?

### Handoff to Completion
→ eval-results/ + all prior artifacts → final report.

---

## Phase 5: Completion (Final Demo & Report)

### Objective
Present **WHAT** was built + learned: final report, demo, retrospective.

### Inputs (from Testing)
- eval-results/ (metrics)
- All prior artifacts (SPEC, EVAL, ARCHITECTURE, PLANNING, code, implementation-logs)

### Activities
1. **Write Final Report** (maps to rubric, 20% design + 20% tools + 30% impl + 15% eval + 10% report + 5% creativity)
2. **Demo Script** (5–10 min walkthrough: `go-guardian review --base main` → report)
3. **Retrospective** ("What went well? What was hard? What's next?")

### Outputs (→ root or `final-report/`)

| Artifact | Contains | Audience |
|---|---|---|
| **FINAL_REPORT.md** | Problem statement (§1) → Design (§2) → Implementation (§3) → Results (§4) → Lessons (§5) | Instructor + peers |
| **DEMO_SCRIPT.md** | Step-by-step: setup, install, run commands, show output, explain findings | Live demo |
| **RETROSPECTIVE.md** | What worked (e.g., orchestrator pattern), what was hard (tree-sitter), what's next (handler tests) | Growth + learning |

### Quality Gate
- [ ] Report maps 1:1 to rubric (score each criterion)?
- [ ] Demo runs in 10 min without errors?
- [ ] Lessons learned documented (not just "it works")?
- [ ] Code quality visible (architecture is clear)?

---

## Artifact Lineage (Traceability)

```
Phase 1 (Brainstorm)
  ├─ SPEC.md
  ├─ EVAL.md
  ├─ ARCHITECTURE.md
  ├─ TOOL_INTERFACE.md
  └─ manifest.yaml
         ↓
         Input to Phase 2
         ↓
Phase 2 (Planning)
  └─ PLANNING.md
         ↓
         Input to Phase 3
         ↓
Phase 3 (Implementation)
  ├─ go-guardian/ (code)
  ├─ DECISIONS.md
  ├─ BLOCKERS.md
  └─ PROGRESS.md
         ↓
         Input to Phase 4
         ↓
Phase 4 (Testing)
  ├─ results.md (auto-gen)
  ├─ analysis.md
  └─ KNOWN_ISSUES.md
         ↓
         Input to Phase 5
         ↓
Phase 5 (Completion)
  ├─ FINAL_REPORT.md
  ├─ DEMO_SCRIPT.md
  └─ RETROSPECTIVE.md
```

Each phase **consumes** prior outputs, **produces** new artifacts, **hands off** to next phase.

---

## Folder Organization (Final)

```
go-guardian-capstone/
│
├── 📁 brainstorm-docs/              ← Phase 1 outputs ✅
│   ├── README.md (handoff memo)
│   ├── SPEC.md
│   ├── EVAL.md
│   ├── ARCHITECTURE.md
│   ├── TOOL_INTERFACE.md
│   └── manifest.yaml
│
├── 📁 planning-docs/                ← Phase 2 outputs (IN PROGRESS)
│   ├── README.md (entry point)
│   ├── PLANNING.md (WBS + risks + DoD)
│   ├── TECHNICAL_DESIGN.md (optional deep TDD)
│   └── TESTING_STRATEGY.md (optional)
│
├── 📁 go-guardian/                  ← Phase 3 outputs
│   ├── src/go_guardian/
│   ├── mcp/
│   ├── tests/
│   ├── bench/
│   ├── pyproject.toml
│   ├── .env.example
│   ├── README.md
│   └── .gitignore
│
├── 📁 implementation-logs/           ← Phase 3 logs (parallel)
│   ├── DECISIONS.md
│   ├── BLOCKERS.md
│   └── PROGRESS.md
│
├── 📁 eval-results/                 ← Phase 4 outputs
│   ├── results.md (auto-gen)
│   ├── analysis.md
│   └── KNOWN_ISSUES.md
│
├── 📁 final-report/                 ← Phase 5 outputs (optional)
│   ├── FINAL_REPORT.md
│   ├── DEMO_SCRIPT.md
│   └── RETROSPECTIVE.md
│
└── 📄 SDLC_PHASES.md                ← This file (master template)
```

---

## How to Use This Document

### Starting a phase?
1. Find your phase number (1–5)
2. Read **Objective** → understand goal
3. Check **Inputs** → do you have them?
4. Read **Activities** → what to do
5. Check **Quality Gate** → verify completion
6. **Handoff** → next phase gets outputs

### Unsure what to do?
→ Read your phase's **Activities** section. That's the todo list.

### Done with a phase?
→ Check **Quality Gate**. If all boxes ✅, you can handoff.

### Stuck on a phase?
→ Read **Outputs**. What artifact are you supposed to produce? Start with that.

---

## Notes & Philosophy

- **Sequential, not waterfall:** Phases happen in order, but you can revisit (discovery → adjust spec).
- **Artifacts are communication:** Each artifact answers a specific question (SPEC: "what?", PLANNING: "how?", CODE: "did it?").
- **Quality gates are checkpoints:** Not bureaucracy, but validation that you're ready for next phase.
- **Handoff is explicit:** Always know what inputs you need, what outputs you produce.
- **Reusable template:** Apply this same framework to other projects (ML, web, etc.).

---

## Quick Reference Card

| Phase | Question | Output | Duration |
|---|---|---|---|
| **1. Brainstorm** | **WHAT** to build? | 5 artifacts (SPEC, EVAL, ARCH, TOOLS, manifest) | ✅ Done |
| **2. Planning** | **HOW** to build? | PLANNING.md (WBS + milestones) | 2–4 hrs |
| **3. Impl** | **Code** it | go-guardian/ + logs | 12–16 hrs |
| **4. Testing** | **Does it work?** | eval-results/ | 3–4 hrs |
| **5. Completion** | **Show & reflect** | Final report + demo + retrospective | 2–3 hrs |

