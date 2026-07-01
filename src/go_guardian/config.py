"""Configuration module."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class AgentConfig:
    provider: Literal["anthropic"] = "anthropic"
    model: str = "claude-haiku-4-5-20251001"  # Haiku (cheaper for testing)
    tokens_budget: int = 100_000
    wall_clock_timeout: float = 300.0
    max_iterations: int = 30
    test_worker_max_iters: int = 3
    strict: bool = False
    no_tests: bool = False
    output_path: str | None = None
    base: str = "origin/main"


def load_config(**overrides) -> AgentConfig:
    """Build AgentConfig from defaults + CLI overrides."""
    return AgentConfig(**overrides)
