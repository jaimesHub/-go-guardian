# E1 Prompt — go-guardian Tools + MCP

## Vai trò & phạm vi

Nhiệm vụ session này: **hoàn thành Epic 1 (S1.1–S1.9)** và xác nhận **Gate M1**.  
Không triển khai bất kỳ story nào của E2 trở đi.

---

## Prerequisite — Fix trước khi code bất kỳ thứ gì

Gate M0 ghi "editable install pending". **Resolve ngay:**

```bash
pip install -e ".[dev]"
go-guardian review --help
# Phải pass. Nếu không → fix trước, ghi vào BLOCKERS.md.
```

---

## Đọc trước khi code (bắt buộc, đúng thứ tự)

1. `@planning/TECHNICAL_DESIGN.md` §3 (ToolOutcome + tool return convention) → §7 (ToolDispatcher contract)
2. `@planning/TOOL_INTERFACE.md` toàn bộ (I/O từng tool, timeout defaults, error handling)

> **Quy tắc lỗi quan trọng nhất (TECHNICAL_DESIGN §3):**
>
> - Lỗi *bất thường* (git fail, path sai, timeout) → `**raise` exception** → FastMCP tự đánh `isError` → Dispatcher nhận `Err`
> - Lỗi *domain* (run_tests compile fail) → **trả dict `{passed: False, ...}`** (vẫn là `Ok`) — agent tự đọc `passed`
> - Không mix hai loại này

---

## Build order trong E1

```
tools/base.py (ToolOutcome)
    ↓
S1.1–S1.7 (7 tools, 1 file/tool)
    ↓
S1.8 (FastMCP server bọc 7 tools)
    ↓
S1.9 (ToolDispatcher — MCP client)
    ↓
Tests (test_writetest_guard.py + test_dispatch.py)
    ↓
Gate M1 verify
```

---

## tools/base.py — Implement trước mọi story khác

Đây là type dùng chung toàn bộ tool layer:

```python
# src/go_guardian/tools/base.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass
class ToolOutcome(Generic[T]):
    ok: bool
    value: T | None = None
    error: str | None = None

    @classmethod
    def Ok(cls, v: T) -> "ToolOutcome[T]":
        return cls(ok=True, value=v)

    @classmethod
    def Err(cls, msg: str) -> "ToolOutcome[T]":
        return cls(ok=False, error=msg)
```

---

## S1.1 — `git_diff` (`tools/git.py`)

```python
# Signature
def git_diff(base: str = "origin/main", staged: bool = False, path: str = ".") -> str
```

- Timeout: **10s**
- `staged=True` → `git diff --cached -- {path}`
- `staged=False` → `git diff {base} -- {path}`
- Empty diff → return `""` (OK, không phải Err)
- Lỗi (branch không tồn tại, không phải git repo, exit ≠ 0) → `raise RuntimeError(message)`

```python
import subprocess

def git_diff(base: str = "origin/main", staged: bool = False, path: str = ".") -> str:
    if staged:
        cmd = ["git", "diff", "--cached", "--", path]
    else:
        cmd = ["git", "diff", base, "--", path]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=10
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("git diff timeout after 10s")
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git diff failed (exit {result.returncode})")
    return result.stdout
```

**AC:** unified diff trả về; branch sai → raise; empty → `""`

---

## S1.2 — `read_file` (`tools/fs.py`)

```python
# Signature
def read_file(path: str) -> str
```

- Timeout: **5s** (implicit — file read không cần subprocess timeout, dùng signal/thread nếu muốn, bỏ qua cho MVP)
- Max size: **1MB** (1_048_576 bytes)
- Lỗi → `raise` đúng loại:
  - Not found → `raise FileNotFoundError(f"file not found: {path}")`
  - Is directory → `raise IsADirectoryError(f"is a directory: {path}")`
  - Binary/non-UTF8 → `raise UnicodeDecodeError` (sẽ tự raise khi read)
  - > 1MB → `raise ValueError(f"file too large (>1MB): {path}")`

```python
import os

MAX_SIZE = 1_048_576  # 1MB

def read_file(path: str) -> str:
    if not os.path.exists(path):
        raise FileNotFoundError(f"file not found: {path}")
    if os.path.isdir(path):
        raise IsADirectoryError(f"is a directory: {path}")
    if os.path.getsize(path) > MAX_SIZE:
        raise ValueError(f"file too large (>1MB): {path}")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()
```

**AC:** đọc text OK; not-found/dir/binary/>1MB → raise đúng loại

---

## S1.3 — `search_repo` (`tools/search.py`)

```python
# Signature
def search_repo(query: str, file_pattern: str = "*.go") -> list[str]
```

- Timeout: **30s**
- Dùng `grep -r -l` hoặc `find + grep`
- Cap: 20 results
- No match → return `[]` (không raise)
- Invalid pattern hoặc timeout → `raise RuntimeError(...)`

```python
import subprocess

def search_repo(query: str, file_pattern: str = "*.go") -> list[str]:
    cmd = [
        "grep", "-r", "-l", "--include", file_pattern,
        "-i",           # case-insensitive
        query, "."
    ]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("search_repo timeout after 30s")
    if result.returncode == 1:   # grep returns 1 on no match (not an error)
        return []
    if result.returncode > 1:
        raise RuntimeError(result.stderr.strip())
    lines = [l.strip() for l in result.stdout.splitlines() if l.strip()]
    return lines[:20]
```

**AC:** grep-like search OK; no-match → `[]`; cap 20

---

## S1.4 — `run_tests` (`tools/gotest.py`)

```python
# Signature
def run_tests(package_or_file: str = "./...", timeout: int = 60) -> dict
# Returns: {"passed": bool, "output": str, "coverage": float | None, "duration": float}
```

- Auto-detect test command: `Makefile (target: test)` → `Taskfile.yaml` → `README` → fallback `go test ./...`
- Parse coverage từ `go test -cover` output: `"coverage: 92.5% of statements"`
- Compile error → `{"passed": False, "output": <error>, "coverage": None, "duration": 0.0}`
- Timeout → `{"passed": False, "output": "timeout after {timeout}s", "coverage": None, "duration": float(timeout)}`
- `go` not found → `raise RuntimeError("go command not found")`

```python
import subprocess, time, os, re

def _detect_test_cmd() -> list[str]:
    if os.path.exists("Makefile"):
        r = subprocess.run(["grep", "-q", "^test:", "Makefile"], capture_output=True)
        if r.returncode == 0:
            return ["make", "test"]
    if os.path.exists("Taskfile.yaml") or os.path.exists("Taskfile.yml"):
        return ["task", "test"]
    return ["go", "test", "-cover", "./..."]

def _parse_coverage(output: str) -> float | None:
    m = re.search(r"coverage:\s+([\d.]+)%", output)
    return float(m.group(1)) if m else None

def run_tests(package_or_file: str = "./...", timeout: int = 60) -> dict:
    # Check go is available
    if subprocess.run(["which", "go"], capture_output=True).returncode != 0:
        raise RuntimeError("go command not found")

    cmd = _detect_test_cmd()
    # Override package if specific target given
    if package_or_file != "./...":
        cmd = ["go", "test", "-cover", package_or_file]

    start = time.monotonic()
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "output": f"timeout after {timeout}s",
            "coverage": None,
            "duration": float(timeout),
        }
    duration = time.monotonic() - start
    output = result.stdout + result.stderr
    passed = result.returncode == 0
    return {
        "passed": passed,
        "output": output,
        "coverage": _parse_coverage(output) if passed else 0.0,
        "duration": round(duration, 3),
    }
```

**AC:** chạy trên bookmark-mgmt, parse pass + coverage; compile error → `passed=False` (không raise)

---

## S1.5 — `run_vet` (`tools/vet.py`)

```python
# Signature
def run_vet(package: str = "./...", timeout: int = 30) -> str
```

- Try golangci-lint → go vet → nếu cả 2 không có → return `""` (OK, không raise)
- Timeout → return partial output (không raise)

```python
import subprocess, shutil

def run_vet(package: str = "./...", timeout: int = 30) -> str:
    if shutil.which("golangci-lint"):
        cmd = ["golangci-lint", "run", package]
    elif shutil.which("go"):
        cmd = ["go", "vet", package]
    else:
        return ""   # No linter available — graceful degrade

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
        return (result.stdout + result.stderr).strip()
    except subprocess.TimeoutExpired:
        return ""   # Partial output, don't raise
```

**AC:** linter output hoặc `""` — không raise trong mọi trường hợp thường

---

## S1.6 — `get_coverage` (`tools/coverage.py`)

```python
# Signature
def get_coverage(file: str) -> float | None
```

- Chạy `go test -cover {file}`, parse `"coverage: X%"`
- Test fail → return `0.0`
- No coverage data → return `None`
- `go` not found → `raise RuntimeError("go command not found")`

```python
import subprocess, re

def get_coverage(file: str) -> float | None:
    if subprocess.run(["which", "go"], capture_output=True).returncode != 0:
        raise RuntimeError("go command not found")
    result = subprocess.run(
        ["go", "test", "-cover", file],
        capture_output=True, text=True, timeout=60
    )
    output = result.stdout + result.stderr
    if result.returncode != 0:
        return 0.0
    m = re.search(r"coverage:\s+([\d.]+)%", output)
    return float(m.group(1)) if m else None
```

**AC:** parse `92.5`; test fail → `0.0`; no data → `None`

---

## S1.7 — `write_test_file` (`tools/writetest.py`) ⚠️ SAFETY-CRITICAL

**Guard là cơ chế an toàn duy nhất của toàn hệ. Không được lách, không được bypass.**

```python
# Signature
def write_test_file(path: str, content: str) -> dict
# Returns: {"success": bool, "message": str, "path": str | None}
```

### Guard 1 — Path regex (check TRƯỚC mọi thứ)

```python
import re

_TEST_FILE_PATTERN = r"^.*_test\.go$"

# ✅ Pass: shorten_test.go, user_service_test.go, helpers_test.go
# ❌ Reject: test_helper.go, testing.go, tests.go, shorten.go, anything.py
```

### Guard 2 — Go syntax validation

```python
import subprocess, tempfile, os

def _validate_go_syntax(content: str) -> tuple[bool, str]:
    """Validate Go syntax bằng gofmt -e. Fallback: go vet."""
    with tempfile.NamedTemporaryFile(suffix=".go", mode="w", delete=False, encoding="utf-8") as f:
        f.write(content)
        tmp = f.name
    try:
        if subprocess.run(["which", "gofmt"], capture_output=True).returncode == 0:
            r = subprocess.run(["gofmt", "-e", tmp], capture_output=True, text=True, timeout=5)
            return r.returncode == 0, r.stderr
        elif subprocess.run(["which", "go"], capture_output=True).returncode == 0:
            r = subprocess.run(["go", "vet", tmp], capture_output=True, text=True, timeout=5)
            return r.returncode == 0, r.stderr
        else:
            # No Go tooling — skip syntax check, log warning
            return True, "WARNING: Go tooling not found, syntax not validated"
    except subprocess.TimeoutExpired:
        return False, "syntax check timeout"
    finally:
        os.unlink(tmp)
```

### Full implementation

```python
def write_test_file(path: str, content: str) -> dict:
    # Guard 1: path pattern
    if not re.match(_TEST_FILE_PATTERN, path):
        return {
            "success": False,
            "message": f"GUARD REJECTED: path must match {_TEST_FILE_PATTERN}, got '{path}'",
            "path": None,
        }

    # Guard 2: Go syntax
    valid, syntax_err = _validate_go_syntax(content)
    if not valid:
        return {
            "success": False,
            "message": f"GUARD REJECTED: invalid Go syntax — {syntax_err}",
            "path": None,
        }

    # Write
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return {
            "success": True,
            "message": f"Wrote {path}",
            "path": path,
        }
    except PermissionError as e:
        return {"success": False, "message": str(e), "path": None}
```

**AC:**

- `test_helper.go` → GUARD REJECTED (path)
- `shorten.go` → GUARD REJECTED (path)
- `shorten_test.go` + Go syntax sai → GUARD REJECTED (syntax)
- `shorten_test.go` + Go syntax OK → `success: True`

---

## S1.8 — FastMCP server (`go_guardian/mcp_server.py`)

Bọc tất cả 7 tools bằng `@mcp.tool`. Server chạy via stdio.

```python
# src/go_guardian/mcp_server.py
from fastmcp import FastMCP
from go_guardian.tools.git import git_diff
from go_guardian.tools.fs import read_file
from go_guardian.tools.search import search_repo
from go_guardian.tools.gotest import run_tests
from go_guardian.tools.vet import run_vet
from go_guardian.tools.coverage import get_coverage
from go_guardian.tools.writetest import write_test_file

mcp = FastMCP("go-guardian")

# Register tất cả 7 tools — FastMCP tự sinh schema từ type annotations + docstring
mcp.tool(git_diff)
mcp.tool(read_file)
mcp.tool(search_repo)
mcp.tool(run_tests)
mcp.tool(run_vet)
mcp.tool(get_coverage)
mcp.tool(write_test_file)

if __name__ == "__main__":
    mcp.run()   # stdio transport by default
```

### Verify server start

```bash
python -m go_guardian.mcp_server &
# Phải start không crash
# Kill sau khi verify
```

### Claude Desktop config (Gate M1 requirement)

Thêm vào `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):

```json
{
  "mcpServers": {
    "go-guardian": {
      "command": "python",
      "args": ["-m", "go_guardian.mcp_server"],
      "env": {
        "ANTHROPIC_API_KEY": "<your-key>"
      }
    }
  }
}
```

Restart Claude Desktop → confirm 7 tools visible → gọi `git_diff` tay từ diff thật.

**AC:** server start; Claude Desktop connect + `git_diff` gọi được thủ công ⭐

---

## S1.9 — `ToolDispatcher` (`agent/dispatch.py`)

ToolDispatcher là **MCP client** tới server của chính mình (stdio). Là **choke-point duy nhất** — mọi tool call trong toàn bộ hệ thống đi qua đây.

### Tracker Protocol (tách biệt với BudgetTracker E3)

ToolDispatcher không import BudgetTracker trực tiếp để tránh circular dep. Dùng Protocol:

```python
from typing import Protocol, runtime_checkable

@runtime_checkable
class TrackerProtocol(Protocol):
    def record_tool(self, name: str, ok: bool) -> None: ...
```

BudgetTracker (E3) sẽ implement protocol này tự nhiên.

### Full implementation

```python
# src/go_guardian/agent/dispatch.py
from __future__ import annotations
import subprocess
import json
from typing import Any, Protocol, runtime_checkable
from go_guardian.tools.base import ToolOutcome
from go_guardian.llm.base import ToolDef


@runtime_checkable
class TrackerProtocol(Protocol):
    def record_tool(self, name: str, ok: bool) -> None: ...


class ToolDispatcher:
    def __init__(self, tracker: TrackerProtocol) -> None:
        self._tracker = tracker
        self._client = None   # initialized lazily or at startup

    def _ensure_client(self):
        """Khởi tạo MCP client nếu chưa có."""
        if self._client is None:
            # FastMCP client — lazy import để tránh side-effects
            from fastmcp import Client
            # In-process client: tạo trực tiếp từ server module
            from go_guardian.mcp_server import mcp
            self._client = Client(mcp)
        return self._client

    def tool_defs(self) -> list[ToolDef]:
        """List tools từ MCP server → ToolDef[] cho LLM."""
        import asyncio
        client = self._ensure_client()

        async def _list():
            async with client:
                return await client.list_tools()

        tools = asyncio.run(_list())
        return [
            ToolDef(
                name=t.name,
                description=t.description or "",
                input_schema=t.inputSchema if hasattr(t, "inputSchema") else {},
            )
            for t in tools
        ]

    def call(self, name: str, **arguments) -> ToolOutcome:
        """
        Gọi tool qua MCP client.
        - isError / exception → ToolOutcome.Err
        - else → ToolOutcome.Ok
        - tracker.record_tool(name, ok) ở MỌI nhánh
        """
        import asyncio

        client = self._ensure_client()

        async def _call():
            async with client:
                return await client.call_tool(name, arguments)

        try:
            result = asyncio.run(_call())
            # FastMCP trả về list[TextContent | ...], lấy text đầu tiên
            value = result[0].text if result else ""
            # Try parse JSON nếu là dict/list
            try:
                value = json.loads(value)
            except (json.JSONDecodeError, TypeError):
                pass
            self._tracker.record_tool(name, ok=True)
            return ToolOutcome.Ok(value)
        except Exception as e:
            self._tracker.record_tool(name, ok=False)
            return ToolOutcome.Err(str(e))
```

> **Lưu ý implementation:** FastMCP v2 client API có thể khác nhau tuỳ version. Nếu in-process client không hoạt động như trên, fallback: khởi động server như subprocess và kết nối qua stdio. Ghi quyết định vào DECISIONS.md.

**AC:** `call()` trả `ToolOutcome`; `tracker.record_tool` được gọi ở cả nhánh Ok lẫn Err; 3 lỗi liên tiếp → tracker đếm đúng.

---

## Tests bắt buộc (PLANNING §5)

### `tests/test_writetest_guard.py`

```python
import pytest
from go_guardian.tools.writetest import write_test_file

VALID_GO = """package mypackage

import "testing"

func TestHello(t *testing.T) {
    if 1+1 != 2 {
        t.Error("math broken")
    }
}
"""

INVALID_GO = """package mypackage

func BrokenFunction( {
    // syntax error
"""


class TestPathGuard:
    def test_reject_no_test_suffix(self):
        r = write_test_file("shorten.go", VALID_GO)
        assert r["success"] is False
        assert "GUARD REJECTED" in r["message"]

    def test_reject_test_prefix(self):
        r = write_test_file("test_helper.go", VALID_GO)
        assert r["success"] is False
        assert "GUARD REJECTED" in r["message"]

    def test_reject_testing_filename(self):
        r = write_test_file("testing.go", VALID_GO)
        assert r["success"] is False
        assert "GUARD REJECTED" in r["message"]

    def test_reject_arbitrary_go(self):
        r = write_test_file("internal/service/shorten.go", VALID_GO)
        assert r["success"] is False

    def test_accept_valid_test_filename(self, tmp_path):
        target = str(tmp_path / "shorten_test.go")
        r = write_test_file(target, VALID_GO)
        assert r["success"] is True
        assert r["path"] == target


class TestSyntaxGuard:
    def test_reject_invalid_syntax(self, tmp_path):
        target = str(tmp_path / "broken_test.go")
        r = write_test_file(target, INVALID_GO)
        assert r["success"] is False
        assert "GUARD REJECTED" in r["message"]

    def test_accept_valid_syntax(self, tmp_path):
        target = str(tmp_path / "valid_test.go")
        r = write_test_file(target, VALID_GO)
        assert r["success"] is True
```

### `tests/test_dispatch.py`

```python
from go_guardian.agent.dispatch import ToolDispatcher, TrackerProtocol
from go_guardian.tools.base import ToolOutcome


class MockTracker:
    """Stub TrackerProtocol dùng cho tests — không cần BudgetTracker thật."""
    def __init__(self):
        self.calls: list[tuple[str, bool]] = []
        self.consecutive_errors = 0

    def record_tool(self, name: str, ok: bool) -> None:
        self.calls.append((name, ok))
        if ok:
            self.consecutive_errors = 0
        else:
            self.consecutive_errors += 1


def test_tracker_protocol_satisfied():
    """MockTracker phải satisfy TrackerProtocol."""
    assert isinstance(MockTracker(), TrackerProtocol)


def test_consecutive_error_counting():
    """3 lỗi liên tiếp → consecutive_errors == 3."""
    tracker = MockTracker()
    for _ in range(3):
        tracker.record_tool("fake_tool", ok=False)
    assert tracker.consecutive_errors == 3


def test_error_resets_on_success():
    """2 lỗi rồi 1 success → consecutive_errors reset về 0."""
    tracker = MockTracker()
    tracker.record_tool("t", ok=False)
    tracker.record_tool("t", ok=False)
    tracker.record_tool("t", ok=True)
    assert tracker.consecutive_errors == 0


def test_record_called_on_both_branches(monkeypatch):
    """tracker.record_tool phải được gọi cả khi Ok lẫn Err."""
    tracker = MockTracker()
    dispatcher = ToolDispatcher(tracker=tracker)

    # Patch _ensure_client để simulate tool call
    class FakeContent:
        text = '"hello"'

    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *_): pass
        async def list_tools(self): return []
        async def call_tool(self, name, args): return [FakeContent()]

    dispatcher._client = FakeClient()

    outcome = dispatcher.call("git_diff", base="main")
    assert outcome.ok is True
    assert len(tracker.calls) == 1
    assert tracker.calls[0] == ("git_diff", True)
```

### Chạy tests

```bash
pytest tests/test_writetest_guard.py -v
pytest tests/test_dispatch.py -v
# Tất cả phải PASS
```

---

## Gate M1 — Verify trước khi báo xong

```bash
# Check 1: 7 tools importable
python -c "
from go_guardian.tools.git import git_diff
from go_guardian.tools.fs import read_file
from go_guardian.tools.search import search_repo
from go_guardian.tools.gotest import run_tests
from go_guardian.tools.vet import run_vet
from go_guardian.tools.coverage import get_coverage
from go_guardian.tools.writetest import write_test_file
print('7 tools: OK')
"

# Check 2: MCP server starts
python -m go_guardian.mcp_server &
MCP_PID=$!
sleep 2
kill $MCP_PID 2>/dev/null
echo "MCP server: OK"

# Check 3: Guard tests pass
pytest tests/test_writetest_guard.py -v

# Check 4: Dispatch tests pass
pytest tests/test_dispatch.py -v

# Check 5: Claude Desktop (manual)
# Mở Claude Desktop → thấy go-guardian tools → gọi git_diff tay
```

---

## Báo cáo kết thúc session

```
## E1 Complete — Gate M1 Status

### Stories
- [x] tools/base.py (ToolOutcome)
- [x] S1.1 git_diff
- [x] S1.2 read_file
- [x] S1.3 search_repo
- [x] S1.4 run_tests
- [x] S1.5 run_vet
- [x] S1.6 get_coverage
- [x] S1.7 write_test_file (GUARD)
- [x] S1.8 FastMCP server
- [x] S1.9 ToolDispatcher

### Tests
- [x] test_writetest_guard.py: X passed
- [x] test_dispatch.py: X passed

### Gate M1
- [x] 7 tools callable ✅
- [x] MCP server starts ✅
- [x] Guard tests PASS ✅
- [x] Dispatch tests PASS ✅
- [ ] Claude Desktop gọi git_diff tay: <PASS/PENDING>

### FastMCP client note
<Ghi lại FastMCP client API approach đã dùng — in-process hay subprocess?>

### Blockers / Decisions
<Liệt kê bất kỳ issue nào>

### Ready for E2?
Chờ xác nhận trước khi tiếp tục.
```

**KHÔNG tự ý bắt đầu E2.** Dừng lại và chờ xác nhận.