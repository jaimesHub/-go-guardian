"""Coverage measurement tool."""
from __future__ import annotations
import subprocess
import re


def get_coverage(file: str) -> float | None:
    """Get test coverage for a file.

    Args:
        file: Go file path to test

    Returns:
        Coverage percentage (0-100), or None if no coverage data.
        Returns 0.0 if tests fail.

    Raises:
        RuntimeError: if 'go' command not found.
    """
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
