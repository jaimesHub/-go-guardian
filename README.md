# go-guardian

> A terminal-native CLI agent that reviews Go code changes and automatically generates + runs unit tests for modified code, producing a unified quality report.

**go-guardian** is a CodeRabbit-inspired agent designed to be a quality gate that runs *before* opening a PR. It combines code review, test generation, and coverage analysis into a single integrated workflow.

---

## 🎯 Features

- **Intelligent Code Review**: Analyzes Git diffs against Go best practices; reports findings with severity levels, categories, and suggested patches
- **Automated Test Generation**: Generates unit tests for code that changed, runs them, and iteratively fixes failures
- **Coverage Analysis**: Reports coverage delta and tracks which functions have test coverage
- **Unified Report**: Single markdown report combining findings, test results, and coverage metrics
- **CI/Pre-commit Integration**: Exit codes reflect findings severity; can be used as a pre-push hook or CI gate
- **MCP Server**: Exports all tools as a reusable Model Context Protocol server

---

## 📦 Tech Stack

- **Language**: Python 3.12+
- **CLI Framework**: [Typer](https://typer.tiangolo.com/)
- **LLM**: Anthropic Claude (via Anthropic SDK)
- **MCP Protocol**: [FastMCP](https://github.com/anthropics/fast-mcp)
- **Code Parsing**: [tree-sitter-go](https://github.com/tree-sitter/tree-sitter-go)
- **Testing**: pytest
- **Build**: pyproject.toml (pip installable)

---

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd go-guardian

# Install dependencies
pip install -e .

# Verify installation
go-guardian --help
```

### Set up API Key

```bash
export ANTHROPIC_API_KEY="your-api-key-here"
```

### Basic Usage

```bash
# Review changes between HEAD and main
go-guardian review --base main

# Review staged changes (for pre-commit hook)
go-guardian review --staged

# Review specific directory
go-guardian review --path internal/

# Review without test generation
go-guardian review --no-tests

# Use stricter review criteria
go-guardian review --strict

# Save report to file
go-guardian review --output report.md
```

---

## 📋 Project Structure

```
go-guardian/
├── 📚 Documentation
│   ├── README.md                          # Main documentation
│   ├── PROJECT_OVERVIEW.md                # High-level project description
│   ├── SECURITY.md                        # Security policies & best practices
│   ├── LICENSE                            # MIT License
│   ├── capstone-report.md                 # Capstone project deliverable
│   ├── demo-script.md                     # Demo guide & walkthrough
│   └── report.example.md                  # Example report output
│
├── 🔧 Source Code
│   └── src/go_guardian/
│       ├── cli.py                         # Typer CLI entrypoint
│       ├── config.py                      # Configuration & env vars
│       ├── mcp_server.py                  # FastMCP server entry
│       │
│       ├── llm/
│       │   ├── base.py                    # LLM provider interface
│       │   └── anthropic.py               # Anthropic SDK implementation
│       │
│       ├── tools/                         # 7 tools exposed via MCP
│       │   ├── base.py                    # Tool base classes
│       │   ├── git.py                     # Git diff operations
│       │   ├── fs.py                      # File system operations
│       │   ├── search.py                  # Code search (grep)
│       │   ├── gotest.py                  # Go test runner
│       │   ├── vet.py                     # Linting (golangci-lint, go vet)
│       │   ├── coverage.py                # Coverage analysis
│       │   └── writetest.py               # Test file writer (with guards)
│       │
│       ├── parsing/
│       │   └── go_ast.py                  # Go AST parsing (tree-sitter-go)
│       │
│       ├── agent/
│       │   ├── types.py                   # Agent types (Finding, Plan, Report)
│       │   ├── context.py                 # Execution context & budget
│       │   ├── dispatch.py                # Tool dispatcher (MCP client)
│       │   ├── adapter.py                 # Language adapter protocol
│       │   ├── loop.py                    # Agent loop (Observe→Think→Act)
│       │   ├── orchestrator.py            # Review & test phase orchestration
│       │   ├── review_worker.py           # Code review worker
│       │   ├── test_worker.py             # Test generation worker
│       │   ├── report.py                  # Report formatting
│       │   └── prompts/                   # System prompts & few-shots
│       │
│       └── (31 total Python modules)
│
├── 🧪 Testing
│   ├── tests/
│   │   ├── test_cli.py
│   │   ├── test_llm.py
│   │   ├── test_dispatch.py
│   │   ├── test_go_ast.py
│   │   ├── test_loop.py
│   │   ├── test_writetest_guard.py
│   │   ├── test_mcp_integration.py
│   │   └── test_e3_e2e_mock.py            # (45+ tests total)
│   ├── pytest.ini                         # Pytest configuration
│   └── api_guardian_test.example.go       # Example test output
│
├── 📋 Project Documentation
│   ├── planning-docs/
│   │   ├── PLANNING.md                    # WBS, milestones, risks, DoD
│   │   ├── TECHNICAL_DESIGN.md            # Code contracts & specs
│   │   └── README.md                      # Planning phase overview
│   │
│   ├── brainstorm-docs/
│   │   ├── SPEC.md                        # Feature specification
│   │   ├── ARCHITECTURE.md                # Agent architecture & patterns
│   │   ├── TOOL_INTERFACE.md              # Tool specifications (7 tools)
│   │   ├── EVAL.md                        # Evaluation metrics & thresholds
│   │   └── README.md                      # Brainstorm phase overview
│   │
│   ├── implementation-docs/
│   │   ├── IMPLEMENTATION_READINESS.md
│   │   └── IMPLEMENTATION_HANDOFF_PROMPT.md
│   │
│   └── implementation-logs/               # Development journal & progress
│       ├── E1_BRAINSTORM.md
│       ├── E2_PLANNING.md
│       ├── E3_IMPLEMENTATION.md
│       ├── E4_TESTING.md
│       ├── E5_FINAL_VERIFICATION_REPORT.md
│       └── (9+ detailed logs)
│
├── 📊 Evaluation & Benchmarks
│   ├── bench/
│   │   ├── manifest.yaml                  # Benchmark case definitions
│   │   ├── results.md                     # Evaluation results (67% recall)
│   │   └── results_smoke.md               # Smoke test results
│   │
│   ├── ARTIFACT_REVIEW.md                 # Artifact review findings
│   ├── FILES_INVENTORY.md                 # Project file inventory
│   ├── FINAL_ARTIFACTS_MANIFEST.md        # Final deliverables manifest
│   └── SDLC_PHASES.md                     # SDLC phase breakdown
│
├── 🛠️ Configuration & Build
│   ├── pyproject.toml                     # Python project configuration
│   ├── setup.py                           # Setup script
│   ├── .env.example                       # Environment template (no secrets)
│   ├── .gitignore                         # Git ignore rules
│   └── scripts/                           # Helper scripts
│
└── (Total: ~30 Python modules + 50+ documentation files)
```

**Key Directories:**
- **`src/go_guardian/`**: Production source code (31 modules)
- **`tests/`**: Test suite (7 test files, 45+ tests)
- **`planning-docs/`, `brainstorm-docs/`**: Design & planning artifacts
- **`implementation-docs/`, `implementation-logs/`**: Implementation details & journal
- **`bench/`**: Benchmark dataset & evaluation results
- **Root `.md` files**: User-facing documentation & reports

---

## 🏗️ Architecture

### Agent Flow

```
┌─────────────────┐
│   git diff      │
└────────┬────────┘
         │
         ▼
    ┌─────────┐
    │  Plan   │ (list review points + files to read)
    └────┬────┘
         │
    ┌────┴─────────────────────┐
    │                           │
    ▼                           ▼
┌──────────────┐         ┌─────────────┐
│Review Worker │         │Test Worker  │
│(analyze diff)│         │(gen & run)  │
└──────┬───────┘         └──────┬──────┘
       │                        │
       └────────────┬───────────┘
                    ▼
           ┌─────────────────┐
           │  Aggregate      │
           │  (merge results)│
           └────────┬────────┘
                    ▼
            ┌──────────────┐
            │Report (MD)   │
            └──────────────┘
```

### Two-Phase Design

1. **Review Phase**: Analyzes code changes for issues, security concerns, and best practices violations
2. **Test Phase**: Generates unit tests for changed functions, runs them, and reports coverage

Both phases run within a single agent loop with shared budget tracking and tool availability.

---

## 🔧 Configuration

Create or modify `.env` to override defaults:

```bash
ANTHROPIC_API_KEY=your-key-here
# Optional:
GO_GUARDIAN_MODEL=claude-opus-4-1  # default
GO_GUARDIAN_MAX_ITERATIONS=20      # per phase
GO_GUARDIAN_MAX_TOKENS=100000      # total budget
GO_GUARDIAN_TIMEOUT_SECONDS=300    # per tool call
```

---

## 🧪 Testing

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_cli.py

# Run with coverage
pytest --cov=src/go_guardian

# Run integration tests (requires Go toolchain)
pytest tests/integration/
```

---

## 📝 Report Format

The generated report includes:

```markdown
# go-guardian Review Report

## Summary
- Total findings: N
- High severity: X
- Test coverage delta: +Y%

## Findings
- file:line
  - Severity: high/medium/low
  - Category: security/performance/style/etc.
  - Message: Description
  - Suggested patch: (if applicable)

## Tests
- Generated N tests
- Passed: M / Failed: K
- Coverage: X% (delta: +Y%)

## Recommendations
- ...
```

---

## 🚦 Exit Codes

- `0`: Success (no high-severity findings)
- `1`: High-severity findings detected
- `2`: Tool execution error
- `3`: Configuration error

This allows easy integration into CI/CD pipelines and pre-push hooks.

---

## 🔌 MCP Server

Export tools as a Model Context Protocol server:

```bash
# Start MCP server
python -m go_guardian.mcp_server

# Server will be available for tool calls from MCP clients
# (e.g., Claude Desktop)
```

See `TOOL_INTERFACE.md` in brainstorm-docs for detailed tool specifications.

---

## 📚 Documentation

- **[TECHNICAL_DESIGN.md](planning-docs/TECHNICAL_DESIGN.md)**: Code contracts & implementation specs
- **[PLANNING.md](planning-docs/PLANNING.md)**: Development timeline & story breakdown
- **[SPEC.md](brainstorm-docs/SPEC.md)**: Feature specification
- **[ARCHITECTURE.md](brainstorm-docs/ARCHITECTURE.md)**: High-level architecture
- **[TOOL_INTERFACE.md](brainstorm-docs/TOOL_INTERFACE.md)**: Tool I/O specifications
- **[EVAL.md](brainstorm-docs/EVAL.md)**: Evaluation strategy

---

## 🎓 Capstone Project

This project is built as a capstone for the **AI Engineer** track (Module 1) and demonstrates:

- **Agent Design** (20%): Structured agent loop with planning, observation, and execution phases
- **Tool/MCP Integration** (20%): MCP server with 7+ specialized tools for Go development
- **Implementation** (30%): Production-quality Python code with proper error handling
- **Evaluation** (15%): Quantitative metrics for agent performance
- **Report** (10%): Clear documentation of design decisions
- **Creativity** (5%): Novel combination of review + test generation

---

## 🤝 Contributing

When working with the codebase:

1. Read `TECHNICAL_DESIGN.md` for code contracts
2. Check `PLANNING.md` for task breakdown
3. Follow the existing code structure in `src/go_guardian/`
4. Add tests for new functionality
5. Update documentation when changing behavior

---

## ⚠️ Scope & Limitations

**MVP Focus**:
- Review & test generation for pure/semi-pure Go functions
- Single-language (Go only)
- Local execution only
- No autonomous code fixes (suggestions only)

**Not in MVP**:
- GitHub/GitLab PR comments (stretch goal)
- Multi-language support
- Web UI or agentic chat
- Functions requiring complex mocking (DB, HTTP, clock)

---

## 📄 License

MIT License — See [LICENSE](LICENSE) file for details.

Copyright (c) 2026 Duong Quoc Khanh

---

## 👤 Author

Duong Quoc Khanh

---

## 🗺️ Roadmap

**Phase 1 — MVP ✅ Complete**
- [x] Agent loop with orchestrator-worker pattern
- [x] 7 specialized tools + MCP server
- [x] Test generation & coverage analysis
- [x] Comprehensive test suite (45+ tests)
- [x] Complete documentation (completed 2026-06-20)

**Phase 2 — Post-Launch (2026-07 onwards)**
- [ ] GitHub Actions CI/CD workflows (target: 2026-07-15)
- [ ] Tier-3 handler test generation with mock injection
- [ ] GitHub PR commenting integration
- [ ] Multi-language adapter support (Rust/TypeScript)

**Phase 3 — Long-term**
- [ ] Incremental review with file-level caching
- [ ] Custom review rubric via `.go-guardian.yaml`
- [ ] Pre-commit hook template
- [ ] PyPI package distribution

