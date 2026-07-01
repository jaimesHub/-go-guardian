"""Base tool types and protocol."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass
class ToolOutcome(Generic[T]):
    ok: bool
    value: T | None = None
    error: str | None = None

    @classmethod
    def Ok(cls, v: T) -> "ToolOutcome[T]":
        return cls(ok=True, value=v)

    @classmethod
    def Err(cls, msg: str) -> "ToolOutcome[T]":
        return cls(ok=False, error=msg)
