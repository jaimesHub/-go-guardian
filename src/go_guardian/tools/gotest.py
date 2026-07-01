"""Go test runner tool."""
from __future__ import annotations
import subprocess
import time
import os
import re


def _detect_test_cmd() -> list[str]:
    """Auto-detect test command: Makefile → Taskfile → go test."""
    if os.path.exists("Makefile"):
        r = subprocess.run(["grep", "-q", "^test:", "Makefile"], capture_output=True)
        if r.returncode == 0:
            return ["make", "test"]

    if os.path.exists("Taskfile.yaml") or os.path.exists("Taskfile.yml"):
        return ["task", "test"]

    return ["go", "test", "-cover", "./..."]


def _parse_coverage(output: str) -> float | None:
    """Parse coverage percentage from output (e.g., 'coverage: 92.5%')."""
    m = re.search(r"coverage:\s+([\d.]+)%", output)
    return float(m.group(1)) if m else None


def run_tests(package_or_file: str = "./...", timeout: int = 60) -> dict:
    """Run Go tests.

    Args:
        package_or_file: Go package/file to test (default: ./...)
        timeout: test timeout in seconds (default: 60)

    Returns:
        Dict with keys: passed (bool), output (str), coverage (float | None), duration (float)

    Raises:
        RuntimeError: if 'go' command not found.
    """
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
