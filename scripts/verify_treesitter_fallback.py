#!/usr/bin/env python3
"""
S0.5 Fallback: Compile Go parser sidecar.
Runs if tree-sitter-go binding fails.
"""
import subprocess
import os
import sys


def compile_sidecar():
    """Compile the Go parser sidecar binary."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sidecar_go = os.path.join(script_dir, "go_parser_sidecar.go")
    sidecar_binary = os.path.join(script_dir, "go_parser_sidecar")

    result = subprocess.run(
        ["go", "build", "-o", sidecar_binary, sidecar_go],
        capture_output=True,
        text=True
    )

    ok = result.returncode == 0
    err = result.stderr if result.stderr else result.stdout
    print(f"Sidecar compile: {'OK' if ok else 'FAIL — ' + err}")
    return ok, err


if __name__ == "__main__":
    ok, err = compile_sidecar()
    sys.exit(0 if ok else 1)
