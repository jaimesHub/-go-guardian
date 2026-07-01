"""FastMCP server exposing all tools."""
from __future__ import annotations
from fastmcp import FastMCP
from go_guardian.tools.git import git_diff
from go_guardian.tools.fs import read_file
from go_guardian.tools.search import search_repo
from go_guardian.tools.gotest import run_tests
from go_guardian.tools.vet import run_vet
from go_guardian.tools.coverage import get_coverage
from go_guardian.tools.writetest import write_test_file

mcp = FastMCP("go-guardian")

# Register all 7 tools — FastMCP auto-generates schema from type annotations + docstrings
mcp.tool(git_diff)
mcp.tool(read_file)
mcp.tool(search_repo)
mcp.tool(run_tests)
mcp.tool(run_vet)
mcp.tool(get_coverage)
mcp.tool(write_test_file)


if __name__ == "__main__":
    mcp.run()
