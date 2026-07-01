"""File system read tool."""
from __future__ import annotations
import os

MAX_SIZE = 1_048_576  # 1MB


def read_file(path: str) -> str:
    """Read file content.

    Args:
        path: file path

    Returns:
        File content as UTF-8 string.

    Raises:
        FileNotFoundError: if file does not exist
        IsADirectoryError: if path is a directory
        ValueError: if file is larger than 1MB
        UnicodeDecodeError: if file is not valid UTF-8
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"file not found: {path}")
    if os.path.isdir(path):
        raise IsADirectoryError(f"is a directory: {path}")
    if os.path.getsize(path) > MAX_SIZE:
        raise ValueError(f"file too large (>1MB): {path}")

    with open(path, "r", encoding="utf-8") as f:
        return f.read()
