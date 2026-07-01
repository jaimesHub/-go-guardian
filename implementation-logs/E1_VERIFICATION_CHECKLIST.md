# E1 Verification Checklist — Step-by-Step

**Goal:** Complete Gate M1 verification with proper dependency installation.

---

## Step 1: Create venv with Python 3.12 ✅

```bash
# Check if Python 3.12 available
python3.12 --version
# Actual: Python 3.12.13

# If not found, install via Homebrew:
# brew install python@3.12
# Actual: Đã installed

# Then create venv
python3.12 -m venv .venv
# Actual: /Users/khanhdq/Working/go-guardian/.venv
```

**Status:** [✅] DONE

---

## Step 2: Activate venv & install dependencies ✅

```bash
# Activate
source .venv/bin/activate
# Actual: ACTIVED

# Verify you're in venv (should show path like /.../.venv/bin/python)
which python
# Actual: /Users/khanhdq/Working/go-guardian/.venv/bin/python

# Install package with dev dependencies
pip install -e ".[dev]"
# Actual: INSTALLED

# Check installation
pip list | grep -E "typer|fastmcp|anthropic|pytest"
# Actual: 
# anthropic                 0.109.2
# fastmcp                   3.4.2
# fastmcp-slim              3.4.2
# pytest                    9.1.0
# pytest-cov                7.1.0
# typer                     0.26.7
```

**Expected packages:**

- fastmcp
- anthropic
- typer
- pytest
- pytest-cov

**Status:** [✅] DONE

---

## Step 3: Verify CLI works ✅

```bash
# Should show help with 4 flags: --base, --strict, --no-tests, --output
go-guardian review --help
# Actual:

 Usage: go-guardian [OPTIONS]

 Review Go code changes and generate unit tests.

╭─ Options ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╮
│ --base                        TEXT  Base branch/commit to diff against. [default: origin/main]                                                               │
│ --strict                            Exit 1 if any high/critical finding is found.                                                                            │
│ --no-tests                          Skip test generation, run review only.                                                                                   │
│ --output              -o      TEXT  Path to write report.md (default: ./report.md).                                                                          │
│ --install-completion                Install completion for the current shell.                                                                                │
│ --show-completion                   Show completion for the current shell, to copy it or customize the installation.                                         │
│ --help                              Show this message and exit.                                                                                              │
╰──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

```

**Expected output:** Help text with flags visible

**Status:** [✅] DONE

---

## Step 4: Run test suite ✅

```bash
# Test 1: write_test_file guard
pytest tests/test_writetest_guard.py -v

# Should PASS all 6 tests:
# - test_reject_no_test_suffix
# - test_reject_test_prefix
# - test_reject_testing_filename
# - test_reject_arbitrary_go
# - test_accept_valid_test_filename
# - test_accept_valid_syntax (and more)

# Actual:

===================================================================== test session starts ======================================================================
platform darwin -- Python 3.12.13, pytest-9.1.0, pluggy-1.6.0 -- /Users/khanhdq/Working/go-guardian/.venv/bin/python3.12
cachedir: .pytest_cache
rootdir: /Users/khanhdq/Working/go-guardian
configfile: pyproject.toml
plugins: anyio-4.14.0, cov-7.1.0
collected 7 items

tests/test_writetest_guard.py::TestPathGuard::test_reject_no_test_suffix PASSED                                                                          [ 14%]
tests/test_writetest_guard.py::TestPathGuard::test_reject_test_prefix PASSED                                                                             [ 28%]
tests/test_writetest_guard.py::TestPathGuard::test_reject_testing_filename PASSED                                                                        [ 42%]
tests/test_writetest_guard.py::TestPathGuard::test_reject_arbitrary_go PASSED                                                                            [ 57%]
tests/test_writetest_guard.py::TestPathGuard::test_accept_valid_test_filename PASSED                                                                     [ 71%]
tests/test_writetest_guard.py::TestSyntaxGuard::test_reject_invalid_syntax PASSED                                                                        [ 85%]
tests/test_writetest_guard.py::TestSyntaxGuard::test_accept_valid_syntax PASSED                                                                          [100%]

====================================================================== 7 passed in 0.11s =======================================================================

```

**Status:** [✅] DONE

---

## Step 5: Run dispatcher tests ✅

```bash
pytest tests/test_dispatch.py -v

# Should PASS all 4 tests:
# - test_tracker_protocol_satisfied
# - test_consecutive_error_counting
# - test_error_resets_on_success
# - test_record_called_on_both_branches

# Actual

===================================================================== test session starts ======================================================================
platform darwin -- Python 3.12.13, pytest-9.1.0, pluggy-1.6.0 -- /Users/khanhdq/Working/go-guardian/.venv/bin/python3.12
cachedir: .pytest_cache
rootdir: /Users/khanhdq/Working/go-guardian
configfile: pyproject.toml
plugins: anyio-4.14.0, cov-7.1.0
collected 4 items

tests/test_dispatch.py::test_tracker_protocol_satisfied PASSED                                                                                           [ 25%]
tests/test_dispatch.py::test_consecutive_error_counting PASSED                                                                                           [ 50%]
tests/test_dispatch.py::test_error_resets_on_success PASSED                                                                                              [ 75%]
tests/test_dispatch.py::test_record_called_on_both_branches PASSED                                                                                       [100%]

====================================================================== 4 passed in 0.01s =======================================================================

```

**Status:** [✅] DONE

---

## Step 6: Start MCP server ✅

```bash
# Start in background
python -m go_guardian.mcp_server &
MCP_PID=$!
# Actual: [1] 38110
# [06/17/26 12:16:15] INFO     Starting MCP server 'go-guardian' with transport 'stdio'                                                           transport.py:210
# [1]  + 38110 suspended (tty input)  python -m go_guardian.mcp_server

# Wait a moment
sleep 2

# Should not show errors
echo "Server running as PID: $MCP_PID"
# Actual: Server running as PID: 38110

# Kill server
kill $MCP_PID 2>/dev/null || true
wait $MCP_PID 2>/dev/null
echo "Server stopped"
# Actual:
# [1]  + 38110 terminated  python -m go_guardian.mcp_server
# Server stopped
```

**Expected:** No errors, server starts and stops cleanly

**Status:** [✅] DONE

---

## Step 7: Claude Desktop verification (MANUAL) ⭐

```bash
# Step 7a: Find Claude Desktop config location
cat ~/Library/Application\ Support/Claude/claude_desktop_config.json 2>/dev/null || echo "Config not found yet"
# Actual:
{
  "coworkUserFilesPath": "/Users/khanhdq/Documents/Claude",
  "preferences": {
    "coworkScheduledTasksEnabled": true,
    "coworkHipaaRestricted": false,
    "ccdScheduledTasksEnabled": true,
    "sidebarMode": "chat",
    "bypassPermissionsGateByAccount": {
      "d5869d47-3a35-4f2b-b85a-ffd82a008e9c": false
    },
    "coworkWebSearchEnabled": true,
    "coworkModelAutoFallbackByAccount": {
      "d5869d47-3a35-4f2b-b85a-ffd82a008e9c": true
    },
    "remoteToolsDeviceName": "khanhdqs-mac-mini-local",
    "epitaxyPrefs": {
      "starred-local-code-sessions": [],
      "starred-cowork-spaces": [],
      "starred-session-groups": [],
      "dframe-local-slice": {
        "pinnedOrder": [],
        "customGroupAssignments": {},
        "customGroupOrder": {}
      }
    }
  }
}

# Step 7b: Create/update config with go-guardian server
# File: ~/Library/Application Support/Claude/claude_desktop_config.json
# Content:
{
  "mcpServers": {
    "go-guardian": {
      "command": "python",
      "args": ["-m", "go_guardian.mcp_server"],
      "env": {
        "PYTHONPATH": "/Users/khanhdq/Working/go-guardian/src"
      }
    }
  }
}

# Step 7c: Restart Claude Desktop application
# - Quit completely (Cmd+Q)
# - Reopen

# Step 7d: In Claude Desktop, check:
# 1. Bottom-left corner should show "go-guardian" connected
# 2. Click tool menu → should see 7 tools:
#    - git_diff
#    - read_file
#    - search_repo
#    - run_tests
#    - run_vet
#    - get_coverage
#    - write_test_file

# Step 7e: Call git_diff tool manually:
# - Type: "Call the git_diff tool with base='origin/main' and path='src/'"
# - Should see tool result (or error if not in git repo, that's OK)
```

**Status:** [ ] TODO

---

## Final Summary


| Step | Component        | Status   | Time   |
| ---- | ---------------- | -------- | ------ |
| 1    | venv setup       | [ ] TODO | ~2 min |
| 2    | dependencies     | [ ] TODO | ~3 min |
| 3    | CLI verify       | [ ] TODO | <1 min |
| 4    | guard tests      | [ ] TODO | <1 min |
| 5    | dispatcher tests | [ ] TODO | <1 min |
| 6    | MCP server       | [ ] TODO | ~2 min |
| 7    | Claude Desktop   | [ ] TODO | ~5 min |


**Total time:** ~15-20 min

---

## If something fails

Report the exact error message and which step. I'll help debug:

- Import errors → missing dependency or package structure issue
- Test failures → code logic issue
- MCP server crash → FastMCP compatibility issue
- Claude Desktop → config issue

---

**Ready to start? Go ahead with Step 1 and report back! 🚀**