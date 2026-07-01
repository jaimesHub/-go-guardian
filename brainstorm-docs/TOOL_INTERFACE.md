# TOOL_INTERFACE.md — go-guardian Toolbelt Specification

**Tài liệu này định nghĩa 7 tools: tên, input, output, guard, error handling.**

---

## Overview

**Toolbelt của go-guardian:**
1. `git_diff` — lấy diff từ git
2. `read_file` — đọc file content
3. `search_repo` — tìm kiếm trong repo
4. `run_tests` — chạy unit test
5. `run_vet` — chạy linter (go vet / golangci-lint)
6. `get_coverage` — lấy coverage %
7. `write_test_file` — ghi file test (HAS GUARD)

**Tất cả tools:**
- Exposed via **FastMCP server** (decorator `@mcp.tool`)
- Có error handling (return `{Ok(...), Err(...)}`)
- Cô lập (deterministic, no global state)

---

## Tool Timeout Defaults

All tools have per-operation timeouts (prevent hanging):

| Tool | Default Timeout | Justification |
|---|---|---|
| `git_diff` | 10 seconds | Git operation usually fast |
| `read_file` | 5 seconds | File read should be instant |
| `search_repo` | 30 seconds | Grep can take time on large repo |
| `run_tests` | 60 seconds | Tests can be slow |
| `run_vet` | 30 seconds | Linting can take time |
| `get_coverage` | 60 seconds | Coverage runs slow |
| `write_test_file` | 5 seconds | File write should be instant |

If tool exceeds timeout → return Err(f"timeout after {timeout}s"), count toward error loop.

---

## Tool 1: `git_diff`

### Signature
```python
def git_diff(
    base: str = "origin/main",
    staged: bool = False,
    path: str = "."
) -> str:
    """
    Get git diff between revisions.
    
    Args:
        base: Commit/branch to diff against (default: origin/main)
        staged: If true, diff HEAD vs index (staged changes)
        path: Restrict diff to this path (default: repo root)
    
    Returns:
        Git diff output (unified format, plain text)
    
    Raises:
        CalledProcessError: if git command fails
    """
```

### Execution
```bash
# Unstaged vs base
git diff {base} -- {path}

# Staged
git diff --cached -- {path}
```

### Output Example
```
diff --git a/internal/handler/shorten.go b/internal/handler/shorten.go
index abc123..def456 100644
--- a/internal/handler/shorten.go
+++ b/internal/handler/shorten.go
@@ -28,7 +28,7 @@ type ShortenRequest struct {
 }
 
 type ShortenRequest struct {
-    URL string `json:"url" binding:"url"`
+    URL string `json:"url" binding:"required,http_url"`
     Exp int    `json:"exp" binding:"required,min=1"`
 }
```

### Error Handling
| Error | Handling |
|---|---|
| `git not found` | Return Err("git not installed") |
| `base branch not exist` | Return Err("base {base} not found") |
| `not a git repo` | Return Err("not a git repository") |
| Exit code ≠ 0 | Return Err(stderr) |

### Notes
- Output is plain **unified diff** (not binary)
- Empty diff (no changes) → return empty string (OK)
- Handles **renames** + **deletes** (parser handles)

---

## Tool 2: `read_file`

### Signature
```python
def read_file(path: str) -> str:
    """
    Read file content.
    
    Args:
        path: File path (relative to repo root)
    
    Returns:
        File content (text)
    
    Raises:
        FileNotFoundError: if path doesn't exist
        IsADirectoryError: if path is a directory
        UnicodeDecodeError: if file is binary/non-UTF8
    """
```

### Execution
```python
with open(path, 'r', encoding='utf-8') as f:
    return f.read()
```

### Error Handling
| Error | Handling |
|---|---|
| File not found | Return Err(f"file not found: {path}") |
| Is directory | Return Err(f"is a directory: {path}") |
| Binary/non-UTF8 | Return Err(f"not valid UTF-8: {path}") |
| Permission denied | Return Err(f"permission denied: {path}") |

### Notes
- Used by **review worker** (get context around diff)
- Used by **test worker** (read function signature before generating test)
- Max size limit: 1MB (prevent huge files)

---

## Tool 3: `search_repo`

### Signature
```python
def search_repo(
    query: str,
    file_pattern: str = "*.go"
) -> list[str]:
    """
    Search for files matching pattern + optional grep-like query.
    
    Args:
        query: Text to search for (case-insensitive)
        file_pattern: Glob pattern (default: "*.go")
    
    Returns:
        List of file paths (relative to repo root)
    
    Raises:
        N/A (returns empty list if no matches)
    """
```

### Execution
```bash
# Find *.go files containing query
find . -name "*.go" -type f | xargs grep -l "query" | head -20
```

### Output Example
```
[
  "internal/service/shorten.go",
  "internal/service/shorten_test.go",
  "internal/handler/shorten.go"
]
```

### Error Handling
| Error | Handling |
|---|---|
| Invalid pattern | Return Err("invalid glob pattern") |
| Timeout (grep hang) | Return Err("search timeout, try narrower query") |
| n/a | Empty list (no match) → Ok([]) |

### Notes
- Used by **review worker** to find callers/usages (context)
- Results capped at 20 (prevent huge output)
- Case-insensitive by default

---

## Tool 4: `run_tests`

### Signature
```python
def run_tests(
    package_or_file: str = "./...",
    timeout: int = 60
) -> dict:
    """
    Run Go tests and collect results.
    
    Args:
        package_or_file: Package path or single file (default: all)
        timeout: Timeout in seconds (default: 60s)
    
    Returns:
        {
            "passed": bool,
            "output": str,  # stdout + stderr
            "coverage": float,  # 0–100, or None if not measured
            "duration": float  # seconds
        }
    """
```

### Execution
```bash
# Auto-detect test command from:
# 1. Makefile (target: test)
# 2. Taskfile.yaml (task: test)
# 3. README (## Test or similar)
# 4. .claude.md (custom test command)
# 5. Fallback: go test ./...

timeout {timeout}s {detected_or_fallback_cmd}
```

### Output Example
```json
{
    "passed": true,
    "output": "ok\tinternal/service\t0.234s",
    "coverage": 92.5,
    "duration": 0.234
}
```

### Error Handling
| Error | Handling |
|---|---|
| Compile error | Return {passed: false, output: error msg} |
| Timeout | Return {passed: false, output: "timeout after 60s"} |
| No tests found | Return {passed: true, output: "no tests found"} |
| go not found | Return Err("go command not found") |

### Notes
- **Critical tool** for test-gen worker (feedback loop)
- Coverage extraction: parse `go test -cover` output
- If multiple test runs needed → client loops, tool doesn't

---

## Tool 5: `run_vet`

### Signature
```python
def run_vet(
    package: str = "./...",
    timeout: int = 30
) -> str:
    """
    Run Go linter (go vet or golangci-lint if available).
    
    Args:
        package: Package path (default: all)
        timeout: Timeout in seconds
    
    Returns:
        Linter output (stdout + stderr)
    """
```

### Execution
```bash
# Try in order:
# 1. golangci-lint (if installed)
# 2. go vet
# If both fail → return empty string

timeout {timeout}s golangci-lint run {package} 2>&1 || \
timeout {timeout}s go vet {package} 2>&1
```

### Output Example
```
internal/handler/shorten.go:29: unused parameter 'ctx'
internal/service/shorten.go:15: possible nil pointer dereference
```

### Error Handling
| Error | Handling |
|---|---|
| No linter installed | Return empty string (Ok) |
| Timeout | Return partial output (Ok) |
| Invalid package | Return Err(stderr) |

### Notes
- **Supplementary** to review worker (static analysis hint)
- Not critical to agent (review doesn't depend on it)
- Used in `--strict` mode to flag lint violations

---

## Tool 6: `get_coverage`

### Signature
```python
def get_coverage(file: str) -> float:
    """
    Get coverage % for a file or package.
    
    Args:
        file: File or package path
    
    Returns:
        Coverage percentage (0–100), or None if unmeasured
    """
```

### Execution
```bash
# Run tests with -cover, parse output
go test -cover {file}
# Parse "coverage: 92.5% of statements"
```

### Output Example
```
92.5
```

### Error Handling
| Error | Handling |
|---|---|
| No coverage data | Return None (Ok) |
| Test fails | Return 0.0 (coverage undefined if tests fail) |
| Invalid path | Return Err(...) |

### Notes
- Used by **test worker** (measure coverage delta before/after)
- Coverage before = baseline (from original repo)
- Coverage after = measured after test gen
- Delta = (after - before)

---

## Tool 7: `write_test_file` ⭐ (HAS GUARD)

### Signature
```python
def write_test_file(path: str, content: str) -> dict:
    """
    Write test file (WITH GUARD: path must be *_test.go).
    
    Args:
        path: Target file path
        content: Go source code
    
    Returns:
        {
            "success": bool,
            "message": str,  # Error or confirmation
            "path": str      # Written path (if success)
        }
    
    Raises:
        SecurityError: if path doesn't match *_test.go
    """
```

### Guard (CRITICAL)

**Pattern rule:** Path must match `^.*_test\.go$` (ends with `_test.go`)

```python
import re

# Path must match: anything ending with _test.go
# Allowed: foo_test.go, shorten_test.go, helper_test.go
# Rejected: test_helper.go, testing.go, tests.go

pattern = r"^.*_test\.go$"
if not re.match(pattern, path):
    return {
        "success": False,
        "message": f"GUARD REJECTED: path must match {pattern}, got {path}"
    }
```

**Examples:**
- ✅ Allowed: `shorten_test.go`, `user_service_test.go`, `helpers_test.go`
- ❌ Rejected: `test_helper.go`, `testing.go`, `tests.go`, `shorten.go`

### Validation
```python
if not is_valid_go_syntax(content):
    return {
        "success": False,
        "message": f"Invalid Go syntax:\n{syntax_error}"
    }
```

### Execution (if guard passes)
```python
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, 'w') as f:
    f.write(content)
return {
    "success": True,
    "message": f"Wrote {path}",
    "path": path
}
```

### Output Example
```json
{
    "success": true,
    "message": "Wrote internal/service/shorten_test.go",
    "path": "internal/service/shorten_test.go"
}
```

### Error Handling
| Error | Handling |
|---|---|
| Path not `*_test.go` | REJECT (guard) |
| Invalid Go syntax | REJECT (syntax check) |
| Permission denied | Return {success: false, message: ...} |
| Directory doesn't exist | Create it (makedirs) |

### Notes
- **CORE SAFETY MECHANISM** — only tool that modifies source
- Rejects non-test files immediately
- Rejects invalid Go syntax
- Test worker depends on this for safety

---

## Tool Execution Model

### MCP Exposure
```python
# In mcp/server.py
mcp = FastMCP("go-guardian")

@mcp.tool
def git_diff(base: str = "origin/main", staged: bool = False, path: str = ".") -> str:
    ...

@mcp.tool
def read_file(path: str) -> str:
    ...

# ... (5 more tools)
```

### Agent Interaction
```
Agent (Python):
  llm.complete(system, messages, tools=[git_diff, read_file, ...])
  ↓
LLM returns ToolCall(name="git_diff", args={base: "main"})
  ↓
Agent calls MCP server: mcp_client.call("git_diff", ...)
  ↓
Tool executes, returns result
  ↓
Agent adds result to message history, loops
```

### Error Loop Prevention
```
Max 3 consecutive tool errors → agent stops loop
Prevents infinite spin on bad tool calls
```

---

## Error Recovery Strategy

Tools do **NOT retry automatically**. Instead:

1. **First attempt:** Run tool once with timeout (see "Tool Timeout Defaults" table above)
2. **Timeout or error:** Return Err(message), log to tracking
3. **Agent side:** Add error to message history, decide: try different tool OR continue (test worker only)
4. **Break condition:** If 3 consecutive tool errors (any tool) → agent stops (error loop protection)

**Rationale:** Explicit failure beats hidden retry loops. Agent decides retry logic, not tools.

**Example flow:**
```
Iteration 1: Agent calls run_tests(package_or_file=".")
  → Tool times out (60s exceeded)
  → Tool returns Err("timeout after 60s")
  → Agent logs error to tracking, adds to message history
  
Iteration 2: Agent calls run_tests() with different package
  → Tool succeeds
  → Reset error counter
  
OR

Iteration 2: Agent calls run_tests() again
  → Tool fails again (syntax error in test)
  → Error count: 2/3
  
Iteration 3: Agent calls run_tests() once more
  → Tool fails again
  → Error count: 3/3 → STOP
  → Agent returns stopping_reason="tool_error_loop"
```

---

## Tool Dependency Matrix

| Tool | Used By | Depends On |
|---|---|---|
| git_diff | orchestrator, review | git |
| read_file | review, test | filesystem |
| search_repo | review | grep, find |
| run_tests | test worker | go test |
| run_vet | review | go vet or golangci-lint |
| get_coverage | test worker | go test -cover |
| write_test_file | test worker | filesystem, Go parser |

---

## Robustness Checklist

- [ ] All tools have **timeout** (default 30–60s)
- [ ] All tools return **{Ok, Err}** (no exceptions)
- [ ] `write_test_file` has **guard** (reject non-`*_test.go`)
- [ ] `write_test_file` validates **Go syntax**
- [ ] All tools log **usage** (for tracking)
- [ ] Agent breaks on **3 consecutive errors**
- [ ] Tools handle **partial success** (e.g., grep finds some)
- [ ] Tools are **deterministic** (same input → same output)

---

## Future Considerations (Stretch)

- **Caching:** memoize `read_file` + `git_diff` within session
- **Parallelization:** run multiple `run_tests` in parallel
- **Custom linters:** support user-defined lint rules
- **Mock generation:** `generate_mocks` tool for tier-3 targets
- **Diff splitting:** auto-split large diffs across tool calls
