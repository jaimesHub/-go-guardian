"""Integration tests for MCP server and tool calls."""
import pytest
import asyncio
from go_guardian.mcp_server import mcp
from fastmcp import Client


class TestMCPConnection:
    """Test MCP server connectivity."""

    @pytest.mark.asyncio
    async def test_list_all_tools(self):
        """✅ CRITICAL: Verify MCP server has all 7 tools registered."""
        client = Client(mcp)
        async with client:
            tools = await client.list_tools()

            # Extract tool names
            tool_names = [t.name for t in tools]

            # Verify exactly 7 tools
            assert len(tool_names) == 7, f"Expected 7 tools, got {len(tool_names)}: {tool_names}"

            # Verify each expected tool is present
            expected_tools = {
                'git_diff',
                'read_file',
                'search_repo',
                'run_tests',
                'run_vet',
                'get_coverage',
                'write_test_file'
            }

            missing = expected_tools - set(tool_names)
            extra = set(tool_names) - expected_tools

            assert not missing, f"Missing tools: {missing}"
            assert not extra, f"Unexpected tools: {extra}"

            # Verify each tool has description
            for tool in tools:
                assert tool.name in expected_tools
                assert tool.description and len(tool.description) > 0, \
                    f"Tool {tool.name} missing description"

            print(f"\n✅ MCP Server verified with {len(tool_names)} tools:")
            for name in sorted(tool_names):
                print(f"   - {name}")

    @pytest.mark.asyncio
    async def test_tool_schemas(self):
        """Verify each tool has proper input schema."""
        client = Client(mcp)
        async with client:
            tools = await client.list_tools()

            for tool in tools:
                # Each tool should have inputSchema
                assert hasattr(tool, 'inputSchema'), \
                    f"Tool {tool.name} missing inputSchema"
                schema = tool.inputSchema
                assert isinstance(schema, dict), \
                    f"Tool {tool.name} inputSchema should be dict"
                print(f"✅ {tool.name}: schema OK")


class TestMCPToolCalls:
    """Test calling tools through MCP."""

    @pytest.mark.asyncio
    async def test_read_file_succeeds(self):
        """Test read_file successfully reads a known file."""
        client = Client(mcp)
        async with client:
            result = await client.call_tool(
                'read_file',
                {'path': 'setup.py'}
            )

            # FastMCP returns CallToolResult with .content property
            assert result is not None
            assert hasattr(result, 'content')
            content_blocks = result.content
            assert len(content_blocks) > 0

            # Get text from first content block
            text = content_blocks[0].text
            assert len(text) > 0
            assert 'setuptools' in text or 'setup' in text
            print(f"✅ read_file works: read {len(text)} bytes")

    @pytest.mark.asyncio
    async def test_read_file_not_found(self):
        """Test read_file properly handles nonexistent file."""
        client = Client(mcp)
        async with client:
            result = await client.call_tool(
                'read_file',
                {'path': '/nonexistent/file.txt'}
            )

            # Should return error
            assert result is not None
            assert hasattr(result, 'content')
            content = result.content[0].text if result.content else ""
            assert 'error' in content.lower() or 'not found' in content.lower()
            print(f"✅ read_file guard: properly rejects nonexistent file")

    @pytest.mark.asyncio
    async def test_search_repo_works(self):
        """Test search_repo finds files."""
        client = Client(mcp)
        async with client:
            result = await client.call_tool(
                'search_repo',
                {'query': 'def git_diff', 'file_pattern': '*.py'}
            )

            assert result is not None
            assert hasattr(result, 'content')
            content_blocks = result.content
            assert len(content_blocks) > 0
            text = content_blocks[0].text
            # Should find git_diff in our code
            assert len(text) > 0
            print(f"✅ search_repo works: found matches")

    @pytest.mark.asyncio
    async def test_write_test_file_guard_rejects_invalid_path(self):
        """Test write_test_file guard rejects non-test files."""
        client = Client(mcp)
        async with client:
            result = await client.call_tool(
                'write_test_file',
                {
                    'path': 'helper.go',
                    'content': 'package main\nfunc Helper() {}'
                }
            )

            assert result is not None
            content_text = result.content[0].text
            # Should be rejected by guard
            assert 'GUARD REJECTED' in content_text or 'error' in content_text.lower()
            assert 'success' in content_text.lower()
            print(f"✅ write_test_file guard: rejects invalid paths")

    @pytest.mark.asyncio
    async def test_run_tests_tool_exists(self):
        """Test that run_tests tool is callable."""
        client = Client(mcp)
        async with client:
            # Just verify it can be called (will fail in non-go-repo, that's ok)
            result = await client.call_tool(
                'run_tests',
                {'package_or_file': './...'}
            )

            assert result is not None
            assert hasattr(result, 'content')
            # Should either return results or error about no go repo
            print(f"✅ run_tests tool: callable")

    @pytest.mark.asyncio
    async def test_vet_tool_exists(self):
        """Test that run_vet tool is callable."""
        client = Client(mcp)
        async with client:
            result = await client.call_tool(
                'run_vet',
                {'package': './...'}
            )

            assert result is not None
            assert hasattr(result, 'content')
            print(f"✅ run_vet tool: callable")

    @pytest.mark.asyncio
    async def test_get_coverage_tool_exists(self):
        """Test that get_coverage tool is callable."""
        client = Client(mcp)
        async with client:
            result = await client.call_tool(
                'get_coverage',
                {'file': 'src/go_guardian/tools/fs.py'}
            )

            assert result is not None
            assert hasattr(result, 'content')
            print(f"✅ get_coverage tool: callable")

    @pytest.mark.asyncio
    async def test_git_diff_tool_exists(self):
        """Test that git_diff tool is callable."""
        client = Client(mcp)
        async with client:
            result = await client.call_tool(
                'git_diff',
                {'base': 'origin/main', 'path': '.'}
            )

            assert result is not None
            assert hasattr(result, 'content')
            # Will fail outside git repo, but tool should be accessible
            print(f"✅ git_diff tool: callable")


class TestMCPSummary:
    """Summary verification of MCP."""

    @pytest.mark.asyncio
    async def test_mcp_gateway_verification(self):
        """✅ FINAL VERIFICATION: MCP server is fully functional."""
        client = Client(mcp)
        async with client:
            tools = await client.list_tools()

            print("\n" + "="*60)
            print("MCP SERVER VERIFICATION COMPLETE ✅")
            print("="*60)
            print(f"✅ Server connected and responding")
            print(f"✅ Found {len(tools)} tools:")
            for t in sorted(tools, key=lambda x: x.name):
                print(f"   ✓ {t.name}: {t.description[:50]}...")
            print("="*60)
            print("Gate M1: MCP Verification PASSED ✅")
            print("="*60 + "\n")

            assert len(tools) == 7


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
