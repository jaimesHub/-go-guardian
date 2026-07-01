# Brainstorm Phase Outputs — README

**Status:** ✅ **COMPLETE** — Ready for handoff to Planning phase.

**Date completed:** June 2026  
**Participants:** James (AI Engineer capstone student, 5yr full-stack dev)  
**Advisor:** Claude (Alfred — AI assistant)

---

## What is Brainstorm Phase?

**Objective:** Define **WHAT** to build — problem, vision, scope, success metrics, architecture, contracts, evaluation methodology.

**Outcome:** 5 interconnected artifacts that answer:
- What problem are we solving?
- Why does it matter?
- What's in scope, what's not?
- How will we measure success?
- How do the pieces fit together?
- What are the system contracts (tool interfaces)?

---

## Artifacts (5 files)

### 1. **SPEC.md** — Specification & Design Rationale
**Size:** ~4 pages | **Format:** Markdown  

**Contains:**
- §1–2: Problem statement + vision (CodeRabbit clone for Go)
- §3–8: Scope + non-goals, CLI interface, architecture, toolbelt, MVP vs stretch, definition of done
- §9–12: Tech stack decisions (Python + FastMCP + Anthropic), agent design rationale (maps Session 5 patterns), roadmap

**Key decisions locked:**
- ✅ Go-only MVP (no TypeScript/Python/Java yet)
- ✅ No auto-fix in review (suggestions only, never applied)
- ✅ Test gen writes only `*_test.go` (guarded at tool boundary)
- ✅ Report = markdown, exit code = usable as pre-push gate
- ✅ Python 3.12 + FastMCP + Anthropic LLM

**Use case:** Show what problem you're solving + why.

---

### 2. **EVAL.md** — Evaluation Plan & Metrics

**Size:** ~3 pages | **Format:** Markdown  

**Contains:**
- §1: Success metrics (recall ≥4/6 bugs, coverage parity ≥0.90, mutation parity ≥0.80)
- §2: Eval methodology (ablation vs augment, 6 in-scope bugs, 6 clean PR precision set, tier 1-3 targets)
- §3: Thresholds + agent-level constraints (stopping condition check, variance, latency)

**Key decisions locked:**
- ✅ Partition 10 bugs into 6 in-scope + 4 out-of-scope (CI/Docker)
- ✅ Recall method: checkout bug-introducing commit → run agent → verify finding at correct location
- ✅ Coverage delta ≈0 is expected (repo 91.5%) → switch to ablation + augment + mutation
- ✅ Test-gen tiers: tier 1 pure, tier 2 service+mock, tier 3 handler (stretch)
- ✅ Mutation scope: per-target function (gremlins), not whole repo

**Use case:** Show how you'll measure "did it work?"

---

### 3. **bench/manifest.yaml** — Eval Ground Truth

**Size:** ~2 pages | **Format:** YAML  

**Contains:**
- Review eval cases: 6 in-scope bugs (SHA + file + line + expected finding), 4 out-of-scope (documented)
- Precision set: 6 clean PRs (SHA only, expect zero findings)
- Test-gen targets: tier 1 (`GenerateCode`), tier 2 (`ShortenService`, `UserService`), tier 3 (handlers)

**Key facts:**
- ✅ All SHAs point to real commits in `bookmark-management` repo
- ✅ BUG-01 location confirmed: `internal/handler/shorten.go:29` (Gin binding tag)
- ✅ Test targets validated: functions exist, mocks available for tier 2

**Use case:** Data for eval harness (`bench/run_bench.py`). Ground truth source.

---

### 4. **ARCHITECTURE.md** — Agent Design & Failure Modes

**Size:** ~8 pages | **Format:** Markdown  

**Contains:**
- §1–2: Agent overview (diagram), loop structure (Observe→Think→Act), stopping conditions (5 hard stops)
- §3–6: Orchestrator (plan step), Review worker (linear), Test worker (agentic loop gen→run→fix), Aggregator (report)
- §7: Tool design principles (isolation, error handling, MCP integration)
- §8: Failure modes & mitigations (no auto-fix, tool guard, budget, explicit state machine)
- §9: Session 5 mapping (3/5 patterns used, failure modes countered)

**Key diagrams:**
- Agent loop flow
- Test worker iteration state machine
- Tool dependency matrix

**Key decisions locked:**
- ✅ Loop has 5 stopping conditions (not 1) — budget, timeout, iterations, model signal, error-loop
- ✅ Only test worker is agentic (orchestrator + review = one-shot LLM calls)
- ✅ Test worker max_iters=3 (not infinite)
- ✅ Explicit state machine for test gen (gen→run→fix→loop decision)

**Use case:** Deep understanding of how agent works + what can go wrong.

---

### 5. **TOOL_INTERFACE.md** — Tool Specifications

**Size:** ~6 pages | **Format:** Markdown  

**Contains:**
- Each of 7 tools: `git_diff`, `read_file`, `search_repo`, `run_tests`, `run_vet`, `get_coverage`, `write_test_file`
- Per tool: signature, execution, output examples, error handling, guard (if applicable)
- Tool execution model (MCP exposure, agent interaction)
- Error loop prevention (3 consecutive errors → stop)
- Tool dependency matrix
- Robustness checklist

**Critical feature:**
- ✅ `write_test_file()` has GUARD: rejects any path not matching `*_test.go` (security enforcement)
- ✅ Tool guard validates Go syntax before writing
- ✅ `run_tests()` auto-discovers test command (Makefile → Taskfile → README → fallback)

**Use case:** Detailed contract for implementation phase (developers know exact I/O + validation).

---

## Quality Gate Checklist ✅

Brainstorm phase is complete if:

- [x] **Problem statement clear:** "Go code review + test generation, pre-push quality gate"
- [x] **Success criteria measurable:** 4 metrics (recall, precision, coverage parity, mutation parity)
- [x] **Architecture coherent:** Loop diagram, 3 phases (orchestrator/review/test), 7 tools
- [x] **Scope locked:** MVP (Go-only, tier 1-2 tests, no auto-fix), stretch (tier 3, GitHub posting, config)
- [x] **All contracts defined:** 7 tools with I/O + guard + error handling
- [x] **Risks documented:** Failure modes + mitigations (e.g., no auto-fix = no source mutation)
- [x] **Eval concrete:** manifest.yaml has real SHAs, test targets validated
- [x] **Tech decisions rationale:** SPEC §11 maps to Session 5 patterns (Orchestrator-Workers, Routing, Evaluator-Optimizer)

**Result:** ✅ **PASS** — Ready for Planning phase.

---

## Handoff to Planning Phase

### What Planning phase gets:
→ These 5 artifacts above (all in `brainstorm-docs/`)

### What Planning phase needs to do:
1. **Understand** each artifact (ask questions if unclear)
2. **Decompose** into tasks (PLANNING.md: WBS, est. hours, dependencies)
3. **Plan** milestones (M1–M5, quality gates per milestone)
4. **Design** testing strategy (unit/integration/eval approach)
5. **Create** risk mitigation plan (per ARCHITECTURE §8)

### Key message for Planning:
> "All boundaries defined. Architecture locked. Eval ground truth in manifest.yaml. Now break into 5 implementation phases with milestones. Estimate 15–21 hours total."

---

## How to Use These Files

### Before starting Planning:
1. **Read SPEC.md** (10 min) — understand what you're building
2. **Skim EVAL.md** (5 min) — know the success metrics
3. **Read ARCHITECTURE.md §1–3** (10 min) — see the big picture
4. **Read TOOL_INTERFACE.md overview** (5 min) — know what tools do

### During Planning:
- **Refer to SPEC** when defining scope (can you fit it in MVP?)
- **Refer to EVAL** when designing tests (what metrics to measure?)
- **Refer to ARCHITECTURE** when designing phases (in what order?)
- **Refer to TOOL_INTERFACE** when estimating hours (7 tools, how long each?)

### During Implementation:
- **Verify against ARCHITECTURE §8** (did you prevent this failure mode?)
- **Check TOOL_INTERFACE** when implementing each tool (signature, guard, error handling)
- **Consult manifest.yaml** when writing eval harness

---

## Key Insights from Brainstorm

1. **Coverage delta ≈ 0 is expected (not a problem).**  
   → Repo already 91.5%. Switch eval to ablation + augment + mutation (real value signal).

2. **Tool guard is a design decision (not afterthought).**  
   → `write_test_file()` enforces `*_test.go` at boundary. No source file can be modified by test worker.

3. **Architecture is intentionally constrained.**  
   → Only test worker loops. Orchestrator + review are one-shot. Prevents agent from spiraling out of control.

4. **Stopping conditions are plural (not singular).**  
   → Budget + timeout + max_iters + model_signal + error_loop. Multiple hard stops = safety.

5. **Session 5 patterns directly map.**  
   → Orchestrator-Workers (§3 plan), Routing (review vs test), Evaluator-Optimizer (test gen loop). Not abstract — concrete.

---

## Links & References

- **Khóa học:** AI Engineer Module 1 — Định hướng ứng dụng (ContextBox Academy)
- **Session 5:** Agent Design Patterns (slides + notes_5.md)
- **Reference repo:** github.com/jaimesHub/bookmark-management
- **Handbook:** AIE1_Final_Project_Handbook.pdf (rubric, framework recommendations)
- **SDLC framework:** See SDLC_PHASES.md (master template)

---

## Next Action

**→ Move to Planning phase**

See `planning-docs/README.md` for entry point.

**Questions?** Review the relevant artifact section above or re-read SDLC_PHASES.md § Phase 2.

---

**Approved for handoff:** ✅ June 2026
