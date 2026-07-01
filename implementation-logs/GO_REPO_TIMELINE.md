# When Do We Need a Go Repository?

## TL;DR
- **E2 (Parsing)**: Optional — can use synthetic test cases
- **E3 (Loop)**: Helpful but not critical for unit tests
- **E4 (TestWorker)**: **MUST HAVE** to generate and run actual tests
- **E5 (Evaluation)**: **MUST USE** bookmark-management repo specifically

---

## By Epic

### E1: Tools + MCP ✅ (JUST COMPLETED)
**Do we need a Go repo?** ❌ NO

**Why:** Tools have fallbacks and work standalone
- `git_diff` — works (raises error if not in git repo, that's OK)
- `read_file` — works on any file
- `search_repo` — works on any directory
- `run_tests` — graceful degrade if no Go tooling
- `run_vet` — graceful degrade if no linter
- `get_coverage` — works (fails gracefully outside Go project)
- `write_test_file` — just validates and writes files

**Test approach:** ✅ Already done with synthetic tests + guards

---

### E2: Parsing + LLM Provider ⏳ (STARTING NOW)
**Do we need a Go repo?** ⚠️ OPTIONAL (helpful but not required)

**Why:** E2 focuses on:
1. `parse_diff()` — Parse unified diffs into ChangedFunc structs
2. `AnthropicProvider.complete()` — Anthropic API integration
3. `LanguageAdapter` protocol

**What we need:**
- Real Go diff samples to test parsing (can be synthetic)
- Or: bookmark-management repo to extract real diffs

**Test approach options:**
1. **Option A (Lightweight):** Use synthetic test diffs (sample .go files with hunks)
   - Faster to start E2
   - Can test parsing logic
   - ✅ Recommend for E2 start

2. **Option B (Thorough):** Use bookmark-management repo
   - Real diffs from actual Go codebase
   - Better coverage of edge cases
   - Will need to clone repo (~50MB)
   - ⏳ Can do this mid-E2 if needed

**Recommendation:** Start E2 with synthetic diffs, add bookmark-management if parsing tests fail

---

### E3: Loop + Review Worker ⏳ (AFTER E2)
**Do we need a Go repo?** ✅ YES (but for testing, not required for code)

**Why:** E3 needs to test:
- `ReviewWorker.review()` — Must find bugs in code
- Orchestrator planning — Needs real ChangedFunc to plan
- Integration with git_diff → parsing → review loop

**What we need:**
- bookmark-management repo with known bugs (BUG-01, BUG-04, etc.)
- Test end-to-end: diff → parse → review → find bug

**Test approach:**
1. S3.4 AC requires: "trên diff BUG-01, emit Finding đúng"
2. Must have bookmark-management to satisfy this AC
3. **Recommendation:** Clone bookmark-management at start of E3

---

### E4: Test Worker ✅ (AFTER E3)
**Do we need a Go repo?** ✅ **ABSOLUTELY CRITICAL**

**Why:** E4 must:
1. Generate test code (Gen phase)
2. Write test files (via write_test_file guard)
3. Run tests via `go test` command
4. Parse coverage output

**What we need:**
- bookmark-management repo with real Go packages
- Tier-1 functions to generate tests for
- Working Go toolchain (go, gofmt, etc.)
- Real Makefile/go.mod to run tests

**Test approach:**
- S4.1 AC: "tier-1 GenerateCode → test compile + pass"
- MUST test on real Go code
- **Recommendation:** Clone bookmark-management at start of E4

---

### E5: Evaluation ✅ (AFTER E4)
**Do we need a Go repo?** ✅ **MUST USE bookmark-management**

**Why:** E5 is the official benchmark
- Recall metrics: find 6 in-scope bugs in bookmark-management
- Coverage parity: tier 1–2 functions
- Mutation testing: per-target gremlins
- Official evaluation target in manifest.yaml

**What we need:**
- **SPECIFICALLY:** bookmark-management repo
- From manifest.yaml: 6 bugs (BUG-01 to BUG-06)
- 6 clean PRs (for false-positive testing)
- 3 test targets (tier 1, 2, 3)

**Test approach:**
- S5.1 (smoke test on 18/06): "checkout parent(SHA) → review → so manifest label"
- S5.2–S5.6: Full benchmark on manifest.yaml targets

**Recommendation:** Clone bookmark-management before E5 starts

---

## Timeline Summary

| Phase | Go Repo | When to Clone | Why |
|-------|---------|---------------|-----|
| **E1** (Done) | ❌ NO | — | Tools work standalone |
| **E2** (Now) | ⚠️ Optional | Mid-E2 if needed | Synthetic diffs sufficient to start |
| **E3** | ✅ YES | Start of E3 | Need BUG-01, BUG-04 for review tests |
| **E4** | ✅ YES | Start of E4 | CRITICAL: must run actual Go tests |
| **E5** | ✅ **MUST** | Before E5 | Official eval target (manifest.yaml) |

---

## What to Clone and When

### bookmark-management Repository
**URL:** Will be provided in manifest.yaml or brainstorm docs

**When:**
- **Early:** Start of E3 (for review worker testing)
- **Latest:** Must have before E5 (for official evaluation)

**Size:** ~50MB (estimate)

**What's in it:**
- 6 in-scope bugs (BUG-01 to BUG-06)
- 6 clean PRs (negative test cases)
- 3 test targets (tier 1, 2, 3)
- Go packages with Makefile/go.mod
- Test files to analyze coverage

**How to use:**
```bash
# Clone when ready (E3 or E4)
git clone <bookmark-management-url> /path/to/bookmark-management

# E3: Test review worker on specific commits with known bugs
cd /path/to/bookmark-management
git log --oneline | grep BUG-01  # Find bug commit

# E4: Generate tests for tier-1 functions
# Reference manifest.yaml for function locations

# E5: Run full benchmark
python bench/run_bench.py --repo /path/to/bookmark-management
```

---

## Current Status

| Action | Status | Notes |
|--------|--------|-------|
| Do we need it NOW? | ❌ NO | E1 done, E2 can start without it |
| When is it critical? | ✅ E4 | Must have for test generation |
| When is it official? | ✅ E5 | Official eval uses manifest.yaml |
| **Recommendation** | ⏳ Get E2 working first, clone before E3 | Gives us 2 days to prepare |

---

## My Recommendation

**Start E2 NOW without a Go repo:**
1. Implement parsing logic with synthetic test diffs
2. Implement AnthropicProvider
3. Implement LanguageAdapter protocol
4. If parsing tests struggle, clone bookmark-management mid-E2

**Clone bookmark-management before E3 starts:**
1. Gives us 1 day head start on review worker
2. Ensures we have all BUG test cases ready
3. Allows manual inspection of code we'll review

**This way:**
- ✅ E2 completes on schedule (17/06)
- ✅ E3 has Go repo ready (start 18/06)
- ✅ E4 has everything set up (start 18/06)
- ✅ E5 runs official eval with bookmark-management (start 19/06)

---

**Decision needed:** 
1. Proceed with E2 now (no repo needed)
2. Clone bookmark-management before E3 (18/06 morning)?

Let me know! 🚀
