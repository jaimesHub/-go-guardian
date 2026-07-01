"""Prompts module."""
from pathlib import Path

_DIR = Path(__file__).parent


def load_review_system() -> str:
    return (_DIR / "review_system.txt").read_text(encoding="utf-8")


def load_plan_system() -> str:
    return (_DIR / "plan_system.txt").read_text(encoding="utf-8")


def load_test_gen_system() -> str:
    return (_DIR / "test_gen_system.txt").read_text(encoding="utf-8")
