# ARCHITECTURE.md — go-guardian Agent Design

**Tài liệu này mô tả kiến trúc agent: loop, workflow, workers, failure modes.**

---

## 1. Agent Overview

**go-guardian** là một **workflow agent** với **một vòng agentic được kiếm** (chỉ test-worker loop):

```
┌─────────────────────────────────────────────────────────────┐
│                        CLI User                             │
│              go-guardian review --base main                 │
└───────────────────────────┬─────────────────────────────────┘
                            │
                ┌───────────▼────────────┐
                │    Agent Loop          │
                │ Observe → Think → Act  │
                └───────────┬────────────┘
                            │
         ┌──────────────────┼──────────────────┐
         │                  │                  │
    ┌────▼────┐      ┌──────▼──────┐    ┌─────▼─────┐
    │ Orchest.│      │Review Work. │    │Test Work. │
    │  (Plan) │      │  (Linear)   │    │ (Agentic) │
    └────┬────┘      └──────┬──────┘    └─────┬─────┘
         │                  │                  │
         └──────────────────┼──────────────────┘
                            │
                    ┌───────▼────────┐
                    │  Aggregator    │
                    │  (Report Gen)  │
                    └────────────────┘
```

---

## 2. Agent Loop — The Core

### 2.1 Loop Structure

```python
class AgentLoop:
    def run(self, context: Context) -> Result:
        while not stopping_condition_met(context):
            # OBSERVE: Get current state
            observation = context.observe()
            
            # THINK: Call LLM to decide next action
            thought = llm.complete(
                system=SYSTEM_PROMPT,
                messages=[...observation...],
                tools=TOOLBELT
            )
            
            # ACT: Execute tool(s) if model requested
            for tool_call in thought.tool_calls:
                result = run_tool(tool_call)
                context.add_result(result)
            
            # Check stopping conditions
            if stopping_condition_met(context):
                break
        
        return context.final_result()
```

### 2.2 Stopping Conditions

Agent dừng nếu **bất kỳ điều kiện nào** đạt:

1. **Budget exhausted:** tokens used ≥ max_budget (default 100k)
2. **Time limit:** wall-clock time ≥ timeout (default 5m)
3. **Max iterations:** loop count ≥ N (default 30)
4. **Model says "done":** LLM output `<stopping_reason>` tag
5. **Tool error loop:** 3 lần liên tiếp tool fail → dừng (tránh spin)

**Why multiple?** Chống case: budget hết mà lặp vô tận, hoặc LLM stuck nên timeout.

### 2.3 Token & Cost Budget

```
Budget = {
    tokens_budget: 100_000,           # Anthropic Sonnet ~$0.003/1k input
    tool_calls_budget: None,          # Unlimited (cheap)
    wall_clock_timeout: 300,          # 5 min
}

track_usage = {
    input_tokens_used,
    output_tokens_used,
    iterations,
    tools_called: {name: count},
    errors: {tool_name: error_count}
}
```

Khi hết budget → `stopping_reason = "budget_exhausted"` → report.

---

## 3. Orchestrator — Plan Phase

**Không phải agentic** — LLM gọi đúng 1 lần, trả về plan deterministic.

### 3.1 Input

```
diff: <git diff output>
changed_files: [
  {file: "internal/service/shorten.go", type: "modified"},
  ...
]
```

### 3.2 LLM Prompt

```
System: "You are a code review planner for Go repositories."

Message: """
Given this git diff, plan what to check:
1. Security issues (XSS, injection, auth bypass)
2. Correctness (nil checks, error handling, race conditions)
3. Performance (goroutines, allocations)
4. Tests (coverage, integration)

For each category, list 2–3 specific aspects to examine.
Respond with JSON: {"review_categories": [...], "test_targets": [...]}
"""
```

### 3.3 Output

```json
{
  "review_categories": [
    "Security: input validation (Gin binding tags)",
    "Error handling: 5xx leak check"
  ],
  "test_targets": [
    "ShortenService.ShortenURL (service tier)",
    "UserService.Register (service tier)"
  ]
}
```

### 3.4 Dispatch

Dựa vào plan:

- **Review worker** → soi toàn diff theo categories
- **Test worker** → gen test cho test_targets (nếu `--no-tests` không set)

---

## 4. Review Worker — Linear (Non-agentic)

**One-shot LLM call**, không loop.

### 4.1 Input

```
files_changed: [
  {
    file: "internal/handler/shorten.go",
    diff_hunks: [line ranges],
    content_before, content_after
  }
]
plan: <from orchestrator>
```

### 4.2 LLM Prompt — System

```
Role: Expert Go code reviewer. Follow Go best practices (error handling, 
      nil checks, XSS, SQL injection, race conditions, testing).

Format: For each issue found, output JSON:
{
  "file": "...",
  "line": 42,
  "severity": "high|medium|low",
  "category": "security|correctness|performance|testing",
  "message": "...",
  "suggestion": "Consider ... (suggested patch snippet)"
}

Constraints:
- Only review code changed in diff (ignore unmodified code).
- Be specific: line number, exact issue.
- Suggest a fix, not just "this is bad".

Tone: Helpful, actionable, concise.
```

### 4.3 Output — Findings

```json
[
  {
    "file": "internal/handler/shorten.go",
    "line": 29,
    "severity": "high",
    "category": "security",
    "message": "Binding tag 'http_url' allows limited schemes. Consider explicit whitelist for http/https only.",
    "suggestion": "binding:\"required,http\" (note: Gin built-in http_url doesn't whitelist javascript: prefix)"
  },
  ...
]
```

**No loop** — one call, N findings. Then done.

---

## 5. Test Worker — Agentic Loop (The Heart)

**Multi-step loop**: gen → run → parse fail → fix → loop.

### 5.1 Outer State

```python
@dataclass
class TestWorkerState:
    target_func: TargetFunc  # name, signature, file
    iterations: int = 0
    max_iterations: int = 3
    
    tests_generated: list[str] = field(default_factory=list)
    test_runs: list[TestRunResult] = field(default_factory=list)
    
    final_status: Literal["pass", "compile_error", "timeout"] = "pending"
    final_coverage_delta: float = 0.0
    final_mutation_score: float = 0.0
```

### 5.2 Loop Iteration

```
Iteration N:
  1. GENERATE: LLM → test code (scaffold if N=1, else fix)
  2. WRITE: Tool write_test_file() [GUARD: path must be *_test.go]
  3. RUN: Tool run_tests() → {pass/fail, output, coverage}
  4. PARSE: Extract error messages
  5. DECIDE:
     - All pass? → Done, measure coverage delta
     - Compile error? → Feed to LLM, loop (N+1)
     - Timeout? → Give up
     - N ≥ max_iters? → Done with failure
```

### 5.3 LLM Prompts (Conditional)

**Iteration 1 (Scaffold):**

```
Given this Go function signature: <sig>
Body: <body>

Write a unit test for this function. Use testify/assert.
Cover happy path and edge cases.
Test must compile and run.
Output: Full test file content (package + imports + test func).
```

**Iteration 2+ (Fix):**

```
This test failed:
<error output>

Fix the test. Only modify test code; don't change the function being tested.
Output: Fixed test file.
```

### 5.4 Tool Guard — `write_test_file()`

```python
def write_test_file(path: str, content: str) -> Result:
    if not path.endswith("_test.go"):
        return Err("GUARD: only *_test.go files permitted, got {path}")
    if not is_valid_go_syntax(content):
        return Err("syntax error in Go code")
    return Ok(write_file(path, content))
```

**Reject non-test files**, **reject invalid Go**. Safety first.

### 5.5 Output — Test Result

```python
@dataclass
class TestWorkerOutput:
    target: str  # function name
    status: Literal["pass", "fail"]
    iterations_used: int
    coverage_delta: float
    mutation_score: float  # (ablation/augment mode)
    errors: list[str]  # if any
```

---

## 6. Aggregator — Combine & Report

### 6.1 Inputs

```
orchestrator_plan: Plan
review_findings: list[Finding]
test_results: list[TestWorkerOutput]
tracking: {tokens_used, iterations, errors, ...}
```

### 6.2 Report Structure

```markdown
# go-guardian Report

## Summary
- **Reviewed:** N files, M LOC
- **Findings:** H high, M medium, L low
- **Tests:** G generated, P passing, F failing
- **Coverage delta:** +X%
- **Status:** ✅ Pass / ❌ Fail (if any high finding)

## Findings
| File | Line | Severity | Category | Message |
|---|---|---|---|---|
| internal/handler/shorten.go | 29 | high | security | ... |

## Tests
| Target | Status | Coverage | Mutation |
|---|---|---|---|
| GenerateCode | ✅ pass | 100% | 0.92 |
| ShortenService.ShortenURL | ✅ pass | 98% | 0.88 |

## Failure Analysis
(If any) document:
- Test targets skipped (not tier 1-2): why
- Bugs found but not fixable: context
- Out-of-scope issues (CI/Docker): documented

## Stopping Reason
- `success` | `budget_exhausted` | `timeout` | `max_iterations_reached`
```

### 6.3 Exit Code

```python
def exit_code(report: Report) -> int:
    if "--strict" flag:
        return 1 if any(f.severity == "high") else 0
    else:
        return 0  # Always success (report only)
```

---

## 7. Tool Design Principles

### 7.1 Isolation

Each tool is **pure-ish** (deterministic, no global state):

- `git_diff(base, staged, path)` → diff output
- `read_file(path)` → content
- `run_tests(package)` → {pass, output, coverage}
- `run_vet(package)` → linter output
- `get_coverage(file)` → coverage %
- `write_test_file(path, content)` → result (with guard)
- `search_repo(query, pattern)` → file list

### 7.2 Error Handling

```
Tool call → {Ok(result), Err(message)}
If Err:
  - Log to tracking
  - Feed message to LLM as part of next message
  - If 3 consecutive errors → break loop
```

### 7.3 MCP Integration

All tools exposed via **FastMCP server**:

```python
@mcp.tool
def git_diff(base: str, staged: bool = False, path: str = ".") -> str:
    """Get git diff."""
    ...

# Agent connects as MCP client to this server
```

### 7.3b Connection Details

**Protocol:** stdio (text-based, no network)

```
Agent startup:
  → Start FastMCP server (subprocess: python -m go_guardian.mcp_server)
  → Initialize MCP client (stdio protocol)
  → Ready to call tools via MCP
  
Agent-to-Tool call:
  → Agent sends: {"method": "tools/call", "params": {"name": "git_diff", "arguments": {...}}}
  → Via: agent stdout → server stdin
  ← Server responds: {"result": ...}
  ← Via: server stdout → agent stdin
  
Agent shutdown:
  → Close MCP client connection
  → Terminate server subprocess (auto-cleanup)
```

**Why stdio?**

- Simple: no port management, no service discovery needed
- Safe: server process dies with agent (no zombie processes)
- Portable: works anywhere Python runs (no network binding)
- Isolated: single machine, single process family

**Integration points:**

- Agent calls `mcp_client.call_tool("git_diff", args)` → routed via stdio to server
- Server exposes all 7 tools via @mcp.tool decorators
- Can also use with Claude Desktop or Cursor (same stdio protocol)

Allows:

- Claude Desktop plugin (drop-in MCP connection)
- Cursor integration (same protocol)
- Any MCP-compatible LLM

---

## 8. Failure Modes & Mitigations


| Failure Mode                     | Mitigation                                                    |
| -------------------------------- | ------------------------------------------------------------- |
| LLM generates auto-fix in review | Suggestion = string only, never applied. Guard at tool layer. |
| Test gen writes to source `.go`  | Tool `write_test_file()` rejects non-`*_test.go`.             |
| Agent loops forever              | Budget (tokens) + timeout + max_iterations (all hard stops).  |
| Agent forgets what's doing       | Test worker has explicit state machine (gen→run→fix).         |
| Tool timeout (e.g., slow vet)    | Per-tool timeout (30s default). Fail gracefully.              |
| Test compiles but logic wrong    | Coverage/mutation eval catches (in eval, not runtime).        |
| Large diffs → context overflow   | Split diff if needed; prioritize high-risk files first.       |


---

## 9. Session 5 (Agent Design Patterns) Mapping

**go-guardian uses 3/5 patterns:**

1. **Orchestrator-Workers** ✅
  - Orchestrator: plan what to check
  - Workers: review (linear) + test (agentic)
2. **Routing** ✅
  - Route review path vs test path based on file type
3. **Evaluator-Optimizer** ✅
  - Test worker: gen (optimizer) → run (evaluator) → fix → loop

**Failure modes (Session 5) countered:**

- Too much autonomy → No auto-fix
- Too many tools → 7 tools only
- No feedback → Test loop has explicit feedback
- No ground truth → Full eval (manifest + mutation)
- Poor tool design → Tool has guard + discovery

---

## 10. Glossary

- **Stopping condition:** Hard limit (budget/timeout/iterations/model signal)
- **Orchestrator:** One-shot plan step
- **Review worker:** One-shot review step
- **Test worker:** Agentic loop (gen→run→fix)
- **Aggregator:** Combine findings + tests → report
- **Tool:** Subprocess wrapper (git, go test, etc.)
- **Guard:** Validation at tool boundary (e.g., `*_test.go`)
- **Failure Analysis:** Document why some targets skipped

