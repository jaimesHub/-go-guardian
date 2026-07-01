"""Git diff tool."""
from __future__ import annotations
import subprocess


def git_diff(base: str = "origin/main", staged: bool = False, path: str = ".") -> str:
    """Get unified diff of changes.

    Args:
        base: base branch/commit to diff against (default: origin/main)
        staged: if True, return staged changes; else diff against base
        path: file/directory path to diff (default: entire repo)

    Returns:
        Unified diff as string. Empty string if no changes.

    Raises:
        RuntimeError: if git command fails (invalid branch, not a repo, timeout, etc.)
    """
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
