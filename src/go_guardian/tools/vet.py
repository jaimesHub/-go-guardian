"""Go linting tool (vet or golangci-lint)."""
from __future__ import annotations
import subprocess
import shutil


def run_vet(package: str = "./...", timeout: int = 30) -> str:
    """Run Go linter (golangci-lint or go vet).

    Args:
        package: package to lint (default: ./...)
        timeout: timeout in seconds (default: 30)

    Returns:
        Linter output as string, or empty string if no linter available.
        Never raises; graceful degradation.
    """
    if shutil.which("golangci-lint"):
        cmd = ["golangci-lint", "run", package]
    elif shutil.which("go"):
        cmd = ["go", "vet", package]
    else:
        return ""  # No linter available

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
        return (result.stdout + result.stderr).strip()
    except subprocess.TimeoutExpired:
        return ""  # Partial output, don't raise
