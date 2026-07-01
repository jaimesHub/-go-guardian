# E0 Prompt — go-guardian Scaffold

## Vai trò & phạm vi
Bạn là implementation engineer cho `go-guardian`. Nhiệm vụ duy nhất của session này là **hoàn thành Epic 0 (S0.1–S0.5)** và xác nhận **Gate M0**.  
**Không triển khai bất kỳ story nào của E1 trở đi** cho dù scaffold có vẻ gợi ý bước tiếp theo.

---

## Đọc trước khi code (bắt buộc, đúng thứ tự)

1. `@planning-docs/TECHNICAL_DESIGN.md` §1 (layout authority) → §9 (AgentConfig fields)
2. `@planning-docs/PLANNING.md` §2 (E0 stories + AC) → §3 (Gate M0)

> **Quy tắc conflict:** khi SPEC §10 và TECHNICAL_DESIGN §1 khác nhau về layout → lấy **TECHNICAL_DESIGN §1** làm chuẩn (đặc biệt: `mcp_server.py` nằm **trong package**, không ở root).

---

## S0.1 — `pyproject.toml`

Tạo file `pyproject.toml` ở root repo với:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.backends.legacy:build"

[project]
name = "go-guardian"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "typer>=0.12",
    "fastmcp>=2.0",
    "anthropic>=0.28",
    "tree-sitter>=0.23",
    "tree-sitter-go>=0.23",
]

[project.scripts]
go-guardian = "go_guardian.cli:app"

[tool.pytest.ini_options]
testpaths = ["tests"]

[project.optional-dependencies]
dev = ["pytest>=8", "pytest-cov"]
```

**AC verification:**
```bash
pip install -e ".[dev]"
# Phải chạy không lỗi
```

---

## S0.2 — Repo layout

Tạo đúng cấu trúc sau. **Tất cả file Python là stub rỗng** (chỉ cần `pass` hoặc docstring). Mục tiêu là import sạch, không crash.

```
src/go_guardian/
├── __init__.py
├── cli.py
├── config.py
├── mcp_server.py              ← trong package, KHÔNG ở root
├── llm/
│   ├── __init__.py
│   ├── base.py
│   ├── anthropic.py
│   ├── openai.py
│   └── gemini.py
├── tools/
│   ├── __init__.py
│   ├── base.py
│   ├── git.py
│   ├── fs.py
│   ├── search.py
│   ├── gotest.py
│   ├── vet.py
│   ├── coverage.py
│   └── writetest.py
├── parsing/
│   ├── __init__.py
│   └── go_ast.py
└── agent/
    ├── __init__.py
    ├── types.py
    ├── context.py
    ├── dispatch.py
    ├── adapter.py
    ├── loop.py
    ├── orchestrator.py
    ├── review_worker.py
    ├── test_worker.py
    ├── report.py
    └── prompts/
        └── __init__.py

tests/
├── __init__.py
└── .gitkeep

bench/
└── manifest.yaml              ← file có sẵn, không ghi đè

implementation-logs/
├── PROGRESS.md
├── DECISIONS.md
└── BLOCKERS.md
```

**AC verification:**
```bash
python -c "
import go_guardian
import go_guardian.cli
import go_guardian.config
import go_guardian.mcp_server
import go_guardian.llm.base
import go_guardian.llm.anthropic
import go_guardian.tools.base
import go_guardian.parsing.go_ast
import go_guardian.agent.types
import go_guardian.agent.context
import go_guardian.agent.dispatch
import go_guardian.agent.adapter
import go_guardian.agent.loop
print('All imports OK')
"
# Phải in "All imports OK", không có ImportError
```

---

## S0.3 — `config.py`

Implement đúng contract `TECHNICAL_DESIGN §9`:

```python
# src/go_guardian/config.py
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class AgentConfig:
    provider: Literal["anthropic"] = "anthropic"
    model: str = "claude-sonnet-4-6"          # pinned — không để placeholder
    tokens_budget: int = 100_000
    wall_clock_timeout: float = 300.0          # giây
    max_iterations: int = 30
    test_worker_max_iters: int = 3
    strict: bool = False
    no_tests: bool = False
    output_path: str | None = None
    # ANTHROPIC_API_KEY đọc từ env qua Anthropic SDK — KHÔNG lưu field này vào object


def load_config(**overrides) -> AgentConfig:
    """Build AgentConfig từ defaults + CLI overrides."""
    return AgentConfig(**overrides)
```

**Constraints bắt buộc:**
- `ANTHROPIC_API_KEY` **không** là field của `AgentConfig` — SDK tự đọc từ env
- `model` phải là string literal cụ thể, không phải `"<claude-model-from-env>"`

**AC verification:**
```python
import os
os.environ["ANTHROPIC_API_KEY"] = "test-key"
from go_guardian.config import load_config
cfg = load_config()
assert cfg.model == "claude-sonnet-4-6"
assert cfg.tokens_budget == 100_000
assert cfg.wall_clock_timeout == 300.0
assert cfg.max_iterations == 30
assert cfg.test_worker_max_iters == 3
# Quan trọng: không có field ANTHROPIC_API_KEY trong cfg
assert not hasattr(cfg, "ANTHROPIC_API_KEY")
assert not hasattr(cfg, "api_key")
print("S0.3 AC pass")
```

---

## S0.4 — CLI skeleton (`cli.py`)

Implement Typer app với `review` command và đủ flags:

```python
# src/go_guardian/cli.py
from __future__ import annotations
import typer
from typing import Optional

app = typer.Typer(
    name="go-guardian",
    help="AI-powered Go code review and test generation agent.",
    no_args_is_help=True,
)


@app.command()
def review(
    base: str = typer.Option(
        "origin/main",
        "--base",
        help="Base branch/commit to diff against.",
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Exit 1 if any high/critical finding is found.",
    ),
    no_tests: bool = typer.Option(
        False,
        "--no-tests",
        help="Skip test generation, run review only.",
    ),
    output: Optional[str] = typer.Option(
        None,
        "--output",
        "-o",
        help="Path to write report.md (default: ./report.md).",
    ),
) -> None:
    """Review Go code changes and generate unit tests."""
    # Stub — implementation ở E3/E4
    typer.echo(f"[go-guardian] base={base} strict={strict} no_tests={no_tests} output={output}")
    typer.echo("(not yet implemented)")


if __name__ == "__main__":
    app()
```

**AC verification:**
```bash
go-guardian review --help
# Output phải hiện đủ 4 flags: --base, --strict, --no-tests, --output
# Exit code 0
```

---

## S0.5 — Verify tree-sitter-go binding ⚠️ (Risk R1 — PARALLEL với S0.1–S0.4)

Đây là story **quan trọng nhất của E0**. Chạy verify ngay sau khi `pyproject.toml` installed.

### Bước 1: Viết verification script

```python
# scripts/verify_treesitter.py
"""
S0.5 verification: tree-sitter-go binding.
Chạy: python scripts/verify_treesitter.py
"""
import sys


def verify_tree_sitter_go() -> bool:
    try:
        import tree_sitter_go as tsg
        from tree_sitter import Language, Parser

        GO_LANGUAGE = Language(tsg.language())
        parser = Parser(GO_LANGUAGE)

        sample_go = b"""
package main

import "fmt"

func Hello(name string) string {
    return fmt.Sprintf("Hello, %s!", name)
}
"""
        tree = parser.parse(sample_go)
        root = tree.root_node

        # Verify: parse không error, có ít nhất 1 function_declaration node
        func_nodes = [
            n for n in root.children
            if n.type == "function_declaration"
        ]

        if tree.root_node.has_error:
            print("FAIL: parse tree has errors")
            return False

        if not func_nodes:
            print("FAIL: no function_declaration node found")
            return False

        print(f"PASS: tree-sitter-go OK")
        print(f"  root type     : {root.type}")
        print(f"  func nodes    : {len(func_nodes)}")
        print(f"  first func    : {func_nodes[0].child_by_field_name('name').text.decode()}")
        return True

    except ImportError as e:
        print(f"FAIL: import error — {e}")
        return False
    except Exception as e:
        print(f"FAIL: unexpected error — {e}")
        return False


if __name__ == "__main__":
    ok = verify_tree_sitter_go()
    sys.exit(0 if ok else 1)
```

### Bước 2: Chạy và ghi verdict

```bash
python scripts/verify_treesitter.py
```

### Bước 3: Xử lý kết quả

**Nếu PASS:**  
Ghi vào `implementation-logs/DECISIONS.md`:
```markdown
## 16/06 — S0.5 tree-sitter-go verdict: PASS
- tree-sitter-go binding hoạt động
- Strategy: dùng trực tiếp trong parsing/go_ast.py (S2.1)
```

**Nếu FAIL → chốt fallback sidecar NGAY:**

```python
# Fallback: scripts/verify_treesitter_fallback.py
# Sidecar gọi go/parser qua subprocess
import subprocess
import json
import sys
import os

SIDECAR_GO = '''package main

import (
    "encoding/json"
    "go/ast"
    "go/parser"
    "go/token"
    "fmt"
    "os"
)

type FuncInfo struct {
    Name      string `json:"name"`
    StartLine int    `json:"start_line"`
    EndLine   int    `json:"end_line"`
}

func main() {
    if len(os.Args) < 2 {
        fmt.Fprintln(os.Stderr, "usage: sidecar <file.go>")
        os.Exit(1)
    }
    fset := token.NewFileSet()
    f, err := parser.ParseFile(fset, os.Args[1], nil, 0)
    if err != nil {
        fmt.Fprintf(os.Stderr, "parse error: %v\\n", err)
        os.Exit(1)
    }
    var funcs []FuncInfo
    for _, decl := range f.Decls {
        if fd, ok := decl.(*ast.FuncDecl); ok {
            funcs = append(funcs, FuncInfo{
                Name:      fd.Name.Name,
                StartLine: fset.Position(fd.Pos()).Line,
                EndLine:   fset.Position(fd.End()).Line,
            })
        }
    }
    json.NewEncoder(os.Stdout).Encode(funcs)
}
'''

def compile_sidecar():
    os.makedirs("scripts", exist_ok=True)
    with open("scripts/go_parser_sidecar.go", "w") as f:
        f.write(SIDECAR_GO)
    result = subprocess.run(
        ["go", "build", "-o", "scripts/go_parser_sidecar", "scripts/go_parser_sidecar.go"],
        capture_output=True, text=True
    )
    return result.returncode == 0, result.stderr

ok, err = compile_sidecar()
print(f"Sidecar compile: {'OK' if ok else 'FAIL — ' + err}")
sys.exit(0 if ok else 1)
```

Ghi vào `implementation-logs/DECISIONS.md`:
```markdown
## 16/06 — S0.5 tree-sitter-go verdict: FAIL → FALLBACK
- tree-sitter-go binding không hoạt động: <lý do>
- Strategy: sidecar go/parser qua subprocess
- Sidecar binary: scripts/go_parser_sidecar
- parsing/go_ast.py sẽ call subprocess thay vì import trực tiếp
```

**Fallback phải được chốt trong session này** — không để sang S2.1.

---

## Logging bắt buộc

Sau khi mỗi story pass AC, ghi vào `implementation-logs/PROGRESS.md`:

```markdown
# PROGRESS.md

## E0 — Scaffold

| Story | AC | Status | Date |
|-------|----|--------|------|
| S0.1 pyproject.toml | pip install -e . OK | ✅ | 17/06 |
| S0.2 Repo layout | all imports OK | ✅ | 17/06 |
| S0.3 config.py | AgentConfig fields correct, no key in object | ✅ | 17/06 |
| S0.4 CLI skeleton | go-guardian review --help shows 4 flags | ✅ | 17/06 |
| S0.5 tree-sitter verdict | PASS / FALLBACK (ghi rõ) | ✅ | 17/06 |
```

---

## Gate M0 — Verify trước khi báo xong

Chạy **toàn bộ 3 lệnh này** và xác nhận tất cả pass:

```bash
# Check 1: CLI hoạt động
go-guardian review --help

# Check 2: All imports clean
python -c "
import go_guardian.cli
import go_guardian.config
import go_guardian.mcp_server
import go_guardian.llm.base
import go_guardian.llm.anthropic
import go_guardian.tools.base
import go_guardian.parsing.go_ast
import go_guardian.agent.types
import go_guardian.agent.context
import go_guardian.agent.dispatch
import go_guardian.agent.adapter
import go_guardian.agent.loop
print('M0: imports OK')
"

# Check 3: tree-sitter verdict có (pass hoặc fallback)
cat implementation-logs/DECISIONS.md | grep "S0.5"
```

---

## Báo cáo kết thúc session

Khi Gate M0 xanh, báo cáo theo format:

```
## E0 Complete — Gate M0 Status

### Stories
- [x] S0.1 pyproject.toml — pip install -e . OK
- [x] S0.2 Repo layout — imports sạch
- [x] S0.3 config.py — AgentConfig đúng contract
- [x] S0.4 CLI skeleton — --help pass
- [x] S0.5 tree-sitter — <PASS | FALLBACK: sidecar go/parser>

### Gate M0
- [x] go-guardian review --help ✅
- [x] All imports clean ✅
- [x] tree-sitter verdict: <PASS/FALLBACK> ✅

### Blockers / Decisions
<liệt kê bất kỳ issue nào đã gặp>

### Ready for E1?
Chờ xác nhận trước khi tiếp tục.
```

**KHÔNG tự ý bắt đầu E1.** Dừng lại và chờ xác nhận.
