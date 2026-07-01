"""Repository search tool."""
from __future__ import annotations
import subprocess


def search_repo(query: str, file_pattern: str = "*.go") -> list[str]:
    """Search repository for pattern.

    Args:
        query: grep pattern (case-insensitive)
        file_pattern: file glob pattern (default: *.go)

    Returns:
        List of matching file paths (max 20), or empty list if no match.

    Raises:
        RuntimeError: if search fails or times out.
    """
    cmd = [
        "grep", "-r", "-l", "--include", file_pattern,
        "-i",  # case-insensitive
        query, "."
    ]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=30
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("search_repo timeout after 30s")

    if result.returncode == 1:
        # grep returns 1 on no match (not an error)
        return []
    if result.returncode > 1:
        raise RuntimeError(result.stderr.strip())

    lines = [l.strip() for l in result.stdout.splitlines() if l.strip()]
    return lines[:20]
