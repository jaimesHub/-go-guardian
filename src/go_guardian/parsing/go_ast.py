"""Go AST parsing and diff analysis."""
from __future__ import annotations
import re
import subprocess
import json
import os
from dataclasses import dataclass
from typing import Literal


@dataclass
class DiffHunk:
    file: str
    new_start: int
    new_lines: int


@dataclass
class FileDiff:
    file: str
    status: Literal["modified", "added", "deleted", "renamed"]
    hunks: list[DiffHunk]


@dataclass
class ChangedFunc:
    name: str
    file: str
    start_line: int
    end_line: int
    signature: str
    body: str
    pure_candidate: bool = False


def parse_diff(diff_text: str) -> list[FileDiff]:
    """Parse unified git diff → list of FileDiff with hunks."""
    file_diffs: list[FileDiff] = []
    current_file: str | None = None
    current_status: str = "modified"
    current_hunks: list[DiffHunk] = []

    for line in diff_text.splitlines():
        # New file in diff
        if line.startswith("diff --git "):
            # Save previous file
            if current_file:
                file_diffs.append(FileDiff(
                    file=current_file,
                    status=current_status,
                    hunks=current_hunks,
                ))
            current_file = None
            current_status = "modified"
            current_hunks = []

        elif line.startswith("+++ b/"):
            current_file = line[6:].strip()

        elif line.startswith("--- /dev/null"):
            current_status = "added"

        elif line.startswith("+++ /dev/null"):
            current_status = "deleted"

        elif line.startswith("@@ "):
            # @@ -old_start,old_lines +new_start,new_lines @@
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
            if m and current_file:
                new_start = int(m.group(1))
                new_lines = int(m.group(2)) if m.group(2) else 1
                current_hunks.append(DiffHunk(
                    file=current_file,
                    new_start=new_start,
                    new_lines=new_lines,
                ))

    # Save last file
    if current_file:
        file_diffs.append(FileDiff(
            file=current_file,
            status=current_status,
            hunks=current_hunks,
        ))

    return file_diffs


SIDECAR_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "scripts", "go_parser_sidecar"
)


def _call_sidecar(filepath: str) -> list[dict]:
    """Call Go sidecar, return list of {name, start_line, end_line, signature, body}."""
    sidecar = os.path.abspath(SIDECAR_PATH)
    if not os.path.exists(sidecar):
        return []
    try:
        result = subprocess.run(
            [sidecar, filepath],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode != 0:
            return []
        return json.loads(result.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return []


# Patterns marking non-pure (side-effectful)
_IMPURE_PATTERNS = [
    r"\bdb\.",
    r"\bsql\.",
    r"\bhttp\.",
    r"\btime\.",
    r"redis\.",
    r"\bos\.Create\b",
    r"\bos\.Open\b",
    r"\.Publish\(",
    r"\.Emit\(",
    r"context\.Context",
]

_GIN_CONTEXT_PATTERN = re.compile(r"\*gin\.Context")


def is_pure_candidate(func: ChangedFunc) -> bool:
    """
    Heuristic: True if function body doesn't reference I/O side-effectful packages.

    Rule:
    - Receives *gin.Context → False (handler)
    - Body uses db/http/time/redis/os.Create/sql → False
    - Otherwise → True
    """
    # Handler pattern: receives gin.Context
    if _GIN_CONTEXT_PATTERN.search(func.signature):
        return False

    # I/O side-effect patterns in body
    for pattern in _IMPURE_PATTERNS:
        if re.search(pattern, func.body):
            return False

    return True


def changed_funcs(file_diffs: list[FileDiff], repo_root: str) -> list[ChangedFunc]:
    """
    For each .go file changed, parse AST → find func declarations overlapping hunk line-range.
    """
    results: list[ChangedFunc] = []

    for fd in file_diffs:
        if not fd.file.endswith(".go"):
            continue
        if fd.status == "deleted":
            continue

        abs_path = os.path.join(repo_root, fd.file)
        if not os.path.exists(abs_path):
            continue

        funcs = _call_sidecar(abs_path)

        for func in funcs:
            f_start = func["start_line"]
            f_end = func["end_line"]

            # Check overlap with any hunk
            overlaps = False
            for hunk in fd.hunks:
                hunk_end = hunk.new_start + max(hunk.new_lines - 1, 0)
                # Overlap: func range and hunk range don't disjoint
                if not (f_end < hunk.new_start or f_start > hunk_end):
                    overlaps = True
                    break

            if overlaps:
                cf = ChangedFunc(
                    name=func["name"],
                    file=fd.file,
                    start_line=f_start,
                    end_line=f_end,
                    signature=func.get("signature", ""),
                    body=func.get("body", ""),
                    pure_candidate=False,
                )
                cf.pure_candidate = is_pure_candidate(cf)
                results.append(cf)

    return results
