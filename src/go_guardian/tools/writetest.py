"""Write test file tool with safety guard."""
from __future__ import annotations
import re
import subprocess
import tempfile
import os

_TEST_FILE_PATTERN = r"^.*_test\.go$"


def _validate_go_syntax(content: str) -> tuple[bool, str]:
    """Validate Go syntax using gofmt or go vet."""
    with tempfile.NamedTemporaryFile(suffix=".go", mode="w", delete=False, encoding="utf-8") as f:
        f.write(content)
        tmp = f.name

    try:
        if subprocess.run(["which", "gofmt"], capture_output=True).returncode == 0:
            r = subprocess.run(["gofmt", "-e", tmp], capture_output=True, text=True, timeout=5)
            return r.returncode == 0, r.stderr
        elif subprocess.run(["which", "go"], capture_output=True).returncode == 0:
            r = subprocess.run(["go", "vet", tmp], capture_output=True, text=True, timeout=5)
            return r.returncode == 0, r.stderr
        else:
            return True, "WARNING: Go tooling not found, syntax not validated"
    except subprocess.TimeoutExpired:
        return False, "syntax check timeout"
    finally:
        os.unlink(tmp)


def write_test_file(path: str, content: str) -> dict:
    """Write test file with safety guards.

    Guards:
    1. Path must match *_test.go pattern
    2. Content must be valid Go syntax

    Args:
        path: destination file path
        content: Go source code

    Returns:
        Dict with keys: success (bool), message (str), path (str | None)
    """
    # Guard 1: path pattern
    if not re.match(_TEST_FILE_PATTERN, path):
        return {
            "success": False,
            "message": f"GUARD REJECTED: path must match {_TEST_FILE_PATTERN}, got '{path}'",
            "path": None,
        }

    # Guard 2: Go syntax
    valid, syntax_err = _validate_go_syntax(content)
    if not valid:
        return {
            "success": False,
            "message": f"GUARD REJECTED: invalid Go syntax — {syntax_err}",
            "path": None,
        }

    # Write
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return {
            "success": True,
            "message": f"Wrote {path}",
            "path": path,
        }
    except PermissionError as e:
        return {"success": False, "message": str(e), "path": None}
