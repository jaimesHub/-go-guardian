# E2 Prompt — go-guardian Parsing + LLM Provider

## Vai trò & phạm vi

Nhiệm vụ session này: **hoàn thành Epic 2 (BLOCKER-01 + S2.1–S2.6)** và xác nhận **Gate M2**.  
Không triển khai bất kỳ story nào của E3 trở đi.

---

## Đọc trước khi code (bắt buộc)

1. `@planning/TECHNICAL_DESIGN.md` §2 (LLM types — `Msg`, `ToolCall`, `LLMResponse`) → §4 (Parsing layer — `ChangedFunc`, `FileDiff`, `LanguageAdapter`)
2. `@planning/PLANNING.md` §2 E2 stories + AC

---

## Prerequisite check — 2 phút, làm trước

```bash
source .venv/bin/activate
python -c "
from go_guardian.llm.base import Msg, ToolCall, ToolResultBlock, ToolDef, Usage, LLMResponse, LLMProvider
print('llm/base.py types: OK')
"
```

Nếu `llm/base.py` đã có từ E1 → verify rằng `Msg` có đúng 3 fields theo `TECHNICAL_DESIGN §2`:

- `role: Role`
- `text: str | None = None`
- `tool_calls: list[ToolCall] = field(default_factory=list)` ← role=assistant
- `tool_results: list[ToolResultBlock] = field(default_factory=list)` ← role=user

Nếu sai → sửa `llm/base.py` trước, rồi mới tiếp tục.

---

## BLOCKER-01 — Extend sidecar (làm TRƯỚC S2.1)

Sidecar hiện tại output: `[{"name": "main", "start_line": 18, "end_line": 40}]`  
`ChangedFunc` yêu cầu thêm: `signature`, `body` (và `file` từ Python-side, `pure_candidate` từ S2.2)

### Sửa `scripts/go_parser_sidecar.go`

Extend `FuncInfo` struct và output:

```go
package main

import (
    "encoding/json"
    "go/ast"
    "go/parser"
    "go/token"
    "fmt"
    "os"
    "strings"
)

type FuncInfo struct {
    Name      string `json:"name"`
    StartLine int    `json:"start_line"`
    EndLine   int    `json:"end_line"`
    Signature string `json:"signature"`    // thêm mới
    Body      string `json:"body"`         // thêm mới
}

func buildSignature(fset *token.FileSet, fd *ast.FuncDecl) string {
    // Format: "func (recv) Name(params) (results)"
    var sb strings.Builder
    sb.WriteString("func ")

    // Receiver (nếu có — method thay vì function)
    if fd.Recv != nil && len(fd.Recv.List) > 0 {
        field := fd.Recv.List[0]
        sb.WriteString("(")
        if len(field.Names) > 0 {
            sb.WriteString(field.Names[0].Name)
            sb.WriteString(" ")
        }
        sb.WriteString(formatExpr(field.Type))
        sb.WriteString(") ")
    }

    // Function name
    sb.WriteString(fd.Name.Name)

    // Parameters
    sb.WriteString("(")
    if fd.Type.Params != nil {
        params := formatFieldList(fd.Type.Params.List)
        sb.WriteString(strings.Join(params, ", "))
    }
    sb.WriteString(")")

    // Return types
    if fd.Type.Results != nil && len(fd.Type.Results.List) > 0 {
        results := formatFieldList(fd.Type.Results.List)
        if len(results) == 1 {
            sb.WriteString(" ")
            sb.WriteString(results[0])
        } else {
            sb.WriteString(" (")
            sb.WriteString(strings.Join(results, ", "))
            sb.WriteString(")")
        }
    }

    return sb.String()
}

func formatExpr(expr ast.Expr) string {
    switch e := expr.(type) {
    case *ast.Ident:
        return e.Name
    case *ast.StarExpr:
        return "*" + formatExpr(e.X)
    case *ast.SelectorExpr:
        return formatExpr(e.X) + "." + e.Sel.Name
    case *ast.ArrayType:
        return "[]" + formatExpr(e.Elt)
    case *ast.MapType:
        return "map[" + formatExpr(e.Key) + "]" + formatExpr(e.Value)
    case *ast.InterfaceType:
        return "interface{}"
    case *ast.Ellipsis:
        return "..." + formatExpr(e.Elt)
    default:
        return "?"
    }
}

func formatFieldList(fields []*ast.Field) []string {
    var parts []string
    for _, f := range fields {
        typStr := formatExpr(f.Type)
        if len(f.Names) == 0 {
            parts = append(parts, typStr)
        } else {
            for _, name := range f.Names {
                parts = append(parts, name.Name+" "+typStr)
            }
        }
    }
    return parts
}

func extractBody(src []byte, fset *token.FileSet, fd *ast.FuncDecl) string {
    if fd.Body == nil {
        return ""
    }
    start := fset.Position(fd.Body.Lbrace).Offset
    end := fset.Position(fd.Body.Rbrace).Offset + 1
    if end > len(src) {
        end = len(src)
    }
    return string(src[start:end])
}

func main() {
    if len(os.Args) < 2 {
        fmt.Fprintln(os.Stderr, "usage: go_parser_sidecar <file.go>")
        os.Exit(1)
    }

    filepath := os.Args[1]
    src, err := os.ReadFile(filepath)
    if err != nil {
        fmt.Fprintf(os.Stderr, "read error: %v\n", err)
        os.Exit(1)
    }

    fset := token.NewFileSet()
    f, err := parser.ParseFile(fset, filepath, src, 0)
    if err != nil {
        fmt.Fprintf(os.Stderr, "parse error: %v\n", err)
        os.Exit(1)
    }

    var funcs []FuncInfo
    for _, decl := range f.Decls {
        fd, ok := decl.(*ast.FuncDecl)
        if !ok {
            continue
        }
        funcs = append(funcs, FuncInfo{
            Name:      fd.Name.Name,
            StartLine: fset.Position(fd.Pos()).Line,
            EndLine:   fset.Position(fd.End()).Line,
            Signature: buildSignature(fset, fd),
            Body:      extractBody(src, fset, fd),
        })
    }

    if funcs == nil {
        funcs = []FuncInfo{}  // output [] không phải null
    }
    json.NewEncoder(os.Stdout).Encode(funcs)
}
```

### Rebuild và verify

```bash
go build -o scripts/go_parser_sidecar scripts/go_parser_sidecar.go

# Verify output có signature + body
scripts/go_parser_sidecar scripts/go_parser_sidecar.go | python3 -c "
import json, sys
funcs = json.loads(sys.stdin.read())
for f in funcs:
    print(f'name: {f[\"name\"]}')
    print(f'sig:  {f[\"signature\"]}')
    print(f'body: {f[\"body\"][:50]}...')
    print()
"
```

**AC verify:** output có `name`, `start_line`, `end_line`, `signature` (khác rỗng), `body` (có nội dung)  
Ghi kết quả vào `implementation-logs/DECISIONS.md`.

---

## S2.3 — `llm/base.py` (verify hoặc implement)

Nếu E1 đã tạo `llm/base.py` nhưng chưa đủ contract → complete ngay.  
Đây là contract chuẩn từ `TECHNICAL_DESIGN §2`:

```python
# src/go_guardian/llm/base.py
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol, Literal

Role = Literal["user", "assistant"]


@dataclass
class ToolCall:
    id: str             # provider-assigned id (dùng để match tool_result)
    name: str
    arguments: dict


@dataclass
class ToolResultBlock:
    tool_call_id: str   # khớp với ToolCall.id
    content: str        # string hoá output (json.dumps nếu là dict)
    is_error: bool = False


@dataclass
class Msg:
    role: Role
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)         # role=assistant
    tool_results: list[ToolResultBlock] = field(default_factory=list) # role=user


@dataclass
class ToolDef:
    name: str
    description: str
    input_schema: dict  # JSON Schema (lấy từ FastMCP list_tools)


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    stop_reason: Literal["end_turn", "tool_use", "max_tokens", "stop_sequence"]
    usage: Usage


class LLMProvider(Protocol):
    def complete(
        self,
        system: str,
        messages: list[Msg],
        tools: list[ToolDef] | None = None,
        max_tokens: int = 4096,
    ) -> LLMResponse: ...
```

**AC:** `python -c "from go_guardian.llm.base import Msg, LLMProvider, LLMResponse; print('OK')"` passes

---

## S2.1 — `parse_diff` + `changed_funcs` (`parsing/go_ast.py`)

### Types (implement trước)

```python
# src/go_guardian/parsing/go_ast.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal


@dataclass
class DiffHunk:
    file: str
    new_start: int    # dòng bắt đầu trong bản "after"
    new_lines: int    # số dòng


@dataclass
class FileDiff:
    file: str
    status: Literal["modified", "added", "deleted", "renamed"]
    hunks: list[DiffHunk]


@dataclass
class ChangedFunc:
    name: str
    file: str
    start_line: int
    end_line: int
    signature: str
    body: str
    pure_candidate: bool = False  # tính ở S2.2
```

### `parse_diff` — parse unified diff text → list[FileDiff]

Unified diff format:

```
diff --git a/internal/handler/shorten.go b/internal/handler/shorten.go
index abc..def 100644
--- a/internal/handler/shorten.go
+++ b/internal/handler/shorten.go
@@ -28,7 +28,7 @@ type ShortenRequest struct {
 context line
-old line
+new line
```

```python
import re

def parse_diff(diff_text: str) -> list[FileDiff]:
    """Parse unified git diff → list of FileDiff with hunks."""
    file_diffs: list[FileDiff] = []
    current_file: str | None = None
    current_status: str = "modified"
    current_hunks: list[DiffHunk] = []

    for line in diff_text.splitlines():
        # New file in diff
        if line.startswith("diff --git "):
            # Save previous file
            if current_file:
                file_diffs.append(FileDiff(
                    file=current_file,
                    status=current_status,
                    hunks=current_hunks,
                ))
            current_file = None
            current_status = "modified"
            current_hunks = []

        elif line.startswith("+++ b/"):
            current_file = line[6:].strip()

        elif line.startswith("--- /dev/null"):
            current_status = "added"

        elif line.startswith("+++ /dev/null"):
            current_status = "deleted"

        elif line.startswith("@@ "):
            # @@ -old_start,old_lines +new_start,new_lines @@
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
            if m and current_file:
                new_start = int(m.group(1))
                new_lines = int(m.group(2)) if m.group(2) else 1
                current_hunks.append(DiffHunk(
                    file=current_file,
                    new_start=new_start,
                    new_lines=new_lines,
                ))

    # Save last file
    if current_file:
        file_diffs.append(FileDiff(
            file=current_file,
            status=current_status,
            hunks=current_hunks,
        ))

    return file_diffs
```

### `changed_funcs` — dùng sidecar để tìm functions overlap hunk

```python
import subprocess
import json
import os


SIDECAR_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "scripts", "go_parser_sidecar"
)


def _call_sidecar(filepath: str) -> list[dict]:
    """Gọi Go sidecar, trả list of {name, start_line, end_line, signature, body}."""
    sidecar = os.path.abspath(SIDECAR_PATH)
    if not os.path.exists(sidecar):
        return []
    result = subprocess.run(
        [sidecar, filepath],
        capture_output=True, text=True, timeout=10
    )
    if result.returncode != 0:
        return []
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return []


def changed_funcs(file_diffs: list[FileDiff], repo_root: str) -> list[ChangedFunc]:
    """
    Với mỗi .go file bị đổi, parse AST → tìm func declarations overlap hunk line-range.
    """
    results: list[ChangedFunc] = []

    for fd in file_diffs:
        if not fd.file.endswith(".go"):
            continue
        if fd.status == "deleted":
            continue

        abs_path = os.path.join(repo_root, fd.file)
        if not os.path.exists(abs_path):
            continue

        funcs = _call_sidecar(abs_path)

        for func in funcs:
            f_start = func["start_line"]
            f_end = func["end_line"]

            # Check overlap với bất kỳ hunk nào
            overlaps = False
            for hunk in fd.hunks:
                hunk_end = hunk.new_start + max(hunk.new_lines - 1, 0)
                # Overlap: func range và hunk range không tách rời nhau
                if not (f_end < hunk.new_start or f_start > hunk_end):
                    overlaps = True
                    break

            if overlaps:
                results.append(ChangedFunc(
                    name=func["name"],
                    file=fd.file,
                    start_line=f_start,
                    end_line=f_end,
                    signature=func.get("signature", ""),
                    body=func.get("body", ""),
                    pure_candidate=False,  # S2.2 sẽ fill
                ))

    return results
```

**AC:** fixture diff thật → `ChangedFunc` có đúng `name`, `signature`, `start_line`, `end_line`

---

## S2.2 — `pure_candidate` heuristic

Add vào `parsing/go_ast.py`:

```python
# Patterns đánh dấu non-pure (side-effectful)
_IMPURE_PATTERNS = [
    r"\bdb\.",           # database calls
    r"\bsql\.",          # database/sql
    r"\bhttp\.",         # http client calls
    r"\btime\.",         # time.Now(), time.Sleep()
    r"redis\.",          # redis calls
    r"\bos\.Create\b",   # file creation
    r"\bos\.Open\b",     # file open
    r"\.Publish\(",      # event publishing
    r"\.Emit\(",         # event emitting
    r"context\.Context", # context as I/O channel
]

_GIN_CONTEXT_PATTERN = re.compile(r"\*gin\.Context")


def is_pure_candidate(func: ChangedFunc) -> bool:
    """
    Heuristic: True nếu function body không tham chiếu I/O side-effectful packages.
    
    Rule: 
    - Nhận *gin.Context → False (handler)
    - Body dùng db/http/time/redis/os.Create/sql → False
    - Còn lại → True (vd: GenerateCode dùng crypto/rand nhưng không I/O external)
    
    Heuristic thôi — Failure Analysis sẽ document false negatives.
    """
    # Handler pattern: nhận gin.Context
    if _GIN_CONTEXT_PATTERN.search(func.signature):
        return False

    # I/O side-effect patterns trong body
    for pattern in _IMPURE_PATTERNS:
        if re.search(pattern, func.body):
            return False

    return True
```

Update `changed_funcs` để gán `pure_candidate` sau khi collect:

```python
# Ở cuối changed_funcs, sau khi append:
# Thay vì: pure_candidate=False
# Dùng: pure_candidate=is_pure_candidate(cf) — nhưng cần cf trước

# Cách đơn giản: pass qua sau khi build list
for cf in results:
    cf.pure_candidate = is_pure_candidate(cf)
```

**AC:**

- Function nhận `*gin.Context` → `pure_candidate=False`
- Function `GenerateCode` (dùng `crypto/rand`, không db/http) → `pure_candidate=True`

---

## S2.4 — `AnthropicProvider.complete` (`llm/anthropic.py`)

Đây là **story quan trọng nhất E2** — first real LLM call.

### Message mapping

```python
# src/go_guardian/llm/anthropic.py
from __future__ import annotations
import json
from anthropic import Anthropic
from go_guardian.llm.base import (
    Msg, ToolCall, ToolResultBlock, ToolDef, Usage, LLMResponse, LLMProvider
)
from go_guardian.config import AgentConfig


class AnthropicProvider:
    def __init__(self, config: AgentConfig) -> None:
        self._client = Anthropic()   # đọc ANTHROPIC_API_KEY từ env tự động
        self._model = config.model

    def complete(
        self,
        system: str,
        messages: list[Msg],
        tools: list[ToolDef] | None = None,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        # 1. Map messages → Anthropic format
        anthropic_msgs = [self._map_msg(m) for m in messages]

        # 2. Map tools → Anthropic format
        anthropic_tools = None
        if tools:
            anthropic_tools = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.input_schema,
                }
                for t in tools
            ]

        # 3. API call
        kwargs = dict(
            model=self._model,
            system=system,
            messages=anthropic_msgs,
            max_tokens=max_tokens,
        )
        if anthropic_tools:
            kwargs["tools"] = anthropic_tools

        response = self._client.messages.create(**kwargs)

        # 4. Parse response
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []

        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.id,
                    name=block.name,
                    arguments=block.input,
                ))

        return LLMResponse(
            text=" ".join(text_parts),
            tool_calls=tool_calls,
            stop_reason=response.stop_reason,   # "end_turn" | "tool_use" | ...
            usage=Usage(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            ),
        )

    def _map_msg(self, msg: Msg) -> dict:
        """Map internal Msg → Anthropic message dict."""
        if msg.role == "user" and msg.tool_results:
            # Tool result message: user trả kết quả tool về
            return {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": tr.tool_call_id,
                        "content": tr.content,
                        **({"is_error": True} if tr.is_error else {}),
                    }
                    for tr in msg.tool_results
                ],
            }
        elif msg.role == "assistant" and msg.tool_calls:
            # Assistant gọi tool
            content = []
            if msg.text:
                content.append({"type": "text", "text": msg.text})
            for tc in msg.tool_calls:
                content.append({
                    "type": "tool_use",
                    "id": tc.id,
                    "name": tc.name,
                    "input": tc.arguments,
                })
            return {"role": "assistant", "content": content}
        else:
            # Thông thường: text message
            return {
                "role": msg.role,
                "content": msg.text or "",
            }
```

### Smoke test (real API call)

```python
# Chạy trực tiếp để verify
import os
os.environ.setdefault("ANTHROPIC_API_KEY", os.environ["ANTHROPIC_API_KEY"])

from go_guardian.config import load_config
from go_guardian.llm.anthropic import AnthropicProvider
from go_guardian.llm.base import Msg

cfg = load_config()
provider = AnthropicProvider(cfg)
resp = provider.complete(
    system="You are a helpful assistant.",
    messages=[Msg(role="user", text="Say 'API OK' and nothing else.")],
)
print(f"text: {repr(resp.text)}")
print(f"stop_reason: {resp.stop_reason}")
print(f"usage: {resp.usage}")
assert "API OK" in resp.text, f"Unexpected response: {resp.text}"
print("S2.4 smoke test: PASS ✅")
```

**AC:** API call thật → `LLMResponse` với đúng fields; smoke test PASS

---

## S2.5 — `openai.py` / `gemini.py` stub

```python
# src/go_guardian/llm/openai.py
from go_guardian.llm.base import Msg, ToolDef, LLMResponse


class OpenAIProvider:
    def complete(
        self, system: str, messages: list[Msg],
        tools: list[ToolDef] | None = None, max_tokens: int = 4096
    ) -> LLMResponse:
        raise NotImplementedError("OpenAIProvider not implemented (stretch goal)")
```

```python
# src/go_guardian/llm/gemini.py  
from go_guardian.llm.base import Msg, ToolDef, LLMResponse


class GeminiProvider:
    def complete(
        self, system: str, messages: list[Msg],
        tools: list[ToolDef] | None = None, max_tokens: int = 4096
    ) -> LLMResponse:
        raise NotImplementedError("GeminiProvider not implemented (stretch goal)")
```

**AC:** import được, raise NotImplementedError

---

## S2.6 — `LanguageAdapter` Protocol + `GoAdapter` (`agent/adapter.py`)

```python
# src/go_guardian/agent/adapter.py
from __future__ import annotations
from typing import Protocol, TYPE_CHECKING
import json

from go_guardian.parsing.go_ast import FileDiff, ChangedFunc, changed_funcs
from go_guardian.tools.base import ToolOutcome

if TYPE_CHECKING:
    from go_guardian.agent.dispatch import ToolDispatcher


class LanguageAdapter(Protocol):
    """Extensibility seam: swap language bằng cách implement Protocol này."""
    name: str
    test_file_pattern: str    # guard dùng chung giá trị này

    def changed_funcs(
        self, file_diffs: list[FileDiff], repo_root: str
    ) -> list[ChangedFunc]: ...

    def run_tests(self, target: str) -> dict: ...

    def coverage(self, target: str) -> float | None: ...


class GoAdapter:
    """
    Language adapter cho Go — impl duy nhất trong MVP.
    Orchestrator & TestWorker tham chiếu LanguageAdapter, không hardcode Go.
    """
    name = "go"
    test_file_pattern = r"^.*_test\.go$"   # nguồn duy nhất — guard dùng giá trị này

    def __init__(self, dispatcher: "ToolDispatcher") -> None:
        self._dispatcher = dispatcher

    def changed_funcs(
        self, file_diffs: list[FileDiff], repo_root: str
    ) -> list[ChangedFunc]:
        """Delegate tới parsing/go_ast.py (dùng sidecar)."""
        return changed_funcs(file_diffs, repo_root)

    def run_tests(self, target: str = "./...") -> dict:
        """Gọi run_tests tool qua ToolDispatcher."""
        outcome: ToolOutcome = self._dispatcher.call("run_tests", package_or_file=target)
        if not outcome.ok:
            return {"passed": False, "output": outcome.error, "coverage": None, "duration": 0.0}
        value = outcome.value
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                return {"passed": False, "output": value, "coverage": None, "duration": 0.0}
        return value

    def coverage(self, target: str) -> float | None:
        """Gọi get_coverage tool qua ToolDispatcher."""
        outcome: ToolOutcome = self._dispatcher.call("get_coverage", file=target)
        if not outcome.ok:
            return None
        value = outcome.value
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
```

**AC:**

- Protocol khai báo đủ 3 methods + 2 attributes
- `GoAdapter` implement đủ
- `test_file_pattern` là một giá trị duy nhất (`r"^.*_test\.go$"`)
- Orchestrator & test worker chỉ cần import `LanguageAdapter` để type hint — không import `GoAdapter` trực tiếp (wiring ở E3)

---

## Tests bắt buộc E2 (PLANNING §5)

### `tests/test_go_ast.py` — BẮT BUỘC

Tạo fixture diff từ bookmark-management thực tế hoặc mock nhỏ:

```python
# tests/test_go_ast.py
import pytest
from go_guardian.parsing.go_ast import parse_diff, changed_funcs, is_pure_candidate, ChangedFunc

# Fixture: minimal unified diff cho file Go giả
SAMPLE_DIFF = """\
diff --git a/internal/service/shorten.go b/internal/service/shorten.go
index abc123..def456 100644
--- a/internal/service/shorten.go
+++ b/internal/service/shorten.go
@@ -10,8 +10,9 @@ package service

 import (
     "context"
+    "fmt"
 )

 func (s *ShortenService) ShortenURL(ctx context.Context, url string) (string, error) {
"""

SAMPLE_DIFF_ADDED = """\
diff --git a/internal/util/generate.go b/internal/util/generate.go
new file mode 100644
--- /dev/null
+++ b/internal/util/generate.go
@@ -0,0 +1,10 @@
+package util
+
+func GenerateCode(n int) string {
+    return "abc"
+}
"""


class TestParseDiff:
    def test_parse_modified_file(self):
        file_diffs = parse_diff(SAMPLE_DIFF)
        assert len(file_diffs) == 1
        fd = file_diffs[0]
        assert fd.file == "internal/service/shorten.go"
        assert fd.status == "modified"
        assert len(fd.hunks) == 1
        assert fd.hunks[0].new_start == 10

    def test_parse_added_file(self):
        file_diffs = parse_diff(SAMPLE_DIFF_ADDED)
        assert len(file_diffs) == 1
        assert file_diffs[0].status == "added"

    def test_parse_empty_diff(self):
        assert parse_diff("") == []

    def test_parse_multiple_files(self):
        combined = SAMPLE_DIFF + "\n" + SAMPLE_DIFF_ADDED
        file_diffs = parse_diff(combined)
        assert len(file_diffs) == 2


class TestPureCandidate:
    def test_gin_context_is_impure(self):
        func = ChangedFunc(
            name="HandleShorten",
            file="internal/handler/shorten.go",
            start_line=20, end_line=40,
            signature="func (h *Handler) HandleShorten(c *gin.Context)",
            body="{ c.JSON(200, gin.H{}) }",
        )
        assert is_pure_candidate(func) is False

    def test_db_call_is_impure(self):
        func = ChangedFunc(
            name="Save",
            file="internal/service/save.go",
            start_line=10, end_line=20,
            signature="func Save(item Item) error",
            body='{ return db.Create(&item).Error }',
        )
        assert is_pure_candidate(func) is False

    def test_pure_function(self):
        func = ChangedFunc(
            name="GenerateCode",
            file="internal/util/generate.go",
            start_line=5, end_line=15,
            signature="func GenerateCode(n int) string",
            body='{ b := make([]byte, n); rand.Read(b); return hex.EncodeToString(b) }',
        )
        assert is_pure_candidate(func) is True
```

### `tests/test_llm.py`

```python
# tests/test_llm.py
from unittest.mock import MagicMock, patch
from go_guardian.llm.base import Msg, ToolCall, ToolResultBlock, Usage, LLMResponse


def test_msg_text_only():
    msg = Msg(role="user", text="hello")
    assert msg.text == "hello"
    assert msg.tool_calls == []
    assert msg.tool_results == []


def test_msg_with_tool_calls():
    tc = ToolCall(id="tc_1", name="git_diff", arguments={"base": "main"})
    msg = Msg(role="assistant", tool_calls=[tc])
    assert len(msg.tool_calls) == 1
    assert msg.tool_calls[0].name == "git_diff"


def test_msg_with_tool_results():
    tr = ToolResultBlock(tool_call_id="tc_1", content="diff output")
    msg = Msg(role="user", tool_results=[tr])
    assert len(msg.tool_results) == 1
    assert msg.tool_results[0].tool_call_id == "tc_1"


def test_anthropic_provider_maps_correctly():
    """Test mapping không tốn token thật — mock Anthropic client."""
    from go_guardian.llm.anthropic import AnthropicProvider
    from go_guardian.config import load_config

    cfg = load_config()
    provider = AnthropicProvider(cfg)

    # Mock Anthropic SDK client
    mock_response = MagicMock()
    mock_response.content = [MagicMock(type="text", text="Hello")]
    mock_response.stop_reason = "end_turn"
    mock_response.usage = MagicMock(input_tokens=10, output_tokens=5)

    with patch.object(provider._client.messages, "create", return_value=mock_response):
        resp = provider.complete(
            system="You are helpful.",
            messages=[Msg(role="user", text="Hi")],
        )

    assert resp.text == "Hello"
    assert resp.stop_reason == "end_turn"
    assert resp.usage.input_tokens == 10
    assert resp.tool_calls == []
```

### Chạy tests

```bash
pytest tests/test_go_ast.py -v
pytest tests/test_llm.py -v
```

---

## Gate M2 — Verify trước khi báo xong

```bash
# Check 1: sidecar có signature + body
scripts/go_parser_sidecar scripts/go_parser_sidecar.go | python3 -c "
import json, sys
funcs = json.loads(sys.stdin.read())
assert funcs, 'no functions found'
assert 'signature' in funcs[0], 'missing signature'
assert 'body' in funcs[0], 'missing body'
assert len(funcs[0]['signature']) > 0, 'empty signature'
print('Sidecar BLOCKER-01: RESOLVED ✅')
"

# Check 2: parse_diff smoke test
python3 -c "
from go_guardian.parsing.go_ast import parse_diff
diff = '''diff --git a/main.go b/main.go
--- a/main.go
+++ b/main.go
@@ -5,3 +5,4 @@ package main
+import \"fmt\"
'''
fds = parse_diff(diff)
assert len(fds) == 1
print('parse_diff: OK ✅')
"

# Check 3: LLM types
python3 -c "
from go_guardian.llm.base import Msg, LLMProvider, LLMResponse
m = Msg(role='user', text='hello')
assert m.text == 'hello'
assert m.tool_calls == []
print('llm/base.py types: OK ✅')
"

# Check 4: AnthropicProvider real API call
python3 -c "
from go_guardian.config import load_config
from go_guardian.llm.anthropic import AnthropicProvider
from go_guardian.llm.base import Msg
cfg = load_config()
p = AnthropicProvider(cfg)
resp = p.complete('Say API OK only.', [Msg(role='user', text='Hello')])
assert resp.stop_reason in ('end_turn', 'max_tokens')
print(f'AnthropicProvider: OK ✅ (stop={resp.stop_reason}, tokens={resp.usage.input_tokens}+{resp.usage.output_tokens})')
"

# Check 5: Tests PASS
pytest tests/test_go_ast.py tests/test_llm.py -v
```

---

## Báo cáo kết thúc session

```
## E2 Complete — Gate M2 Status

### BLOCKER-01
- [x] sidecar extended: signature + body output ✅

### Stories
- [x] S2.3 llm/base.py — types match contract
- [x] S2.1 parse_diff + changed_funcs
- [x] S2.2 pure_candidate heuristic
- [x] S2.4 AnthropicProvider.complete — real API call OK
- [x] S2.5 openai.py/gemini.py stub
- [x] S2.6 LanguageAdapter + GoAdapter

### Tests
- [x] test_go_ast.py: X passed
- [x] test_llm.py: X passed

### Gate M2
- [x] Sidecar BLOCKER-01 resolved ✅
- [x] Go diff → ChangedFunc với signature, start_line, pure_candidate ✅
- [x] AnthropicProvider.complete real API call OK ✅

### Decisions / Blockers
<Ghi lại nếu có issue với sidecar signature format, Anthropic SDK mapping, v.v.>

### Ready for E3?
Chờ xác nhận trước khi tiếp tục.
```

**KHÔNG tự ý bắt đầu E3.** Dừng lại và chờ xác nhận.