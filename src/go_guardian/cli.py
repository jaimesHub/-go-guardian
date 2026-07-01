"""CLI entrypoint for go-guardian."""
from __future__ import annotations
import os
import sys
import json
import typer
from pathlib import Path
from typing import Optional

app = typer.Typer(
    name="go-guardian",
    help="AI-powered Go code review and test generation agent.",
    no_args_is_help=True,
)


@app.command()
def review(
    base: str = typer.Option(
        "origin/main",
        "--base",
        help="Base branch/commit to diff against.",
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Exit 1 if any high/critical finding is found.",
    ),
    no_tests: bool = typer.Option(
        False,
        "--no-tests",
        help="Skip test generation, run review only.",
    ),
    output: Optional[str] = typer.Option(
        None,
        "--output",
        "-o",
        help="Path to write report.md (default: ./report.md).",
    ),
) -> None:
    """Review Go code changes and generate unit tests."""
    from go_guardian.config import load_config, AgentConfig
    from go_guardian.llm.anthropic import AnthropicProvider
    from go_guardian.agent.dispatch import ToolDispatcher
    from go_guardian.agent.context import BudgetTracker
    from go_guardian.agent.adapter import GoAdapter
    from go_guardian.agent.loop import AgentLoop

    cfg = load_config()
    cfg_with_base = AgentConfig(
        provider=cfg.provider,
        model=cfg.model,
        tokens_budget=cfg.tokens_budget,
        wall_clock_timeout=cfg.wall_clock_timeout,
        max_iterations=cfg.max_iterations,
        test_worker_max_iters=cfg.test_worker_max_iters,
        strict=strict,
        no_tests=no_tests,
        output_path=output,
    )
    cfg_with_base.base = base  # type: ignore

    provider = AnthropicProvider(cfg_with_base)

    tracker = BudgetTracker(
        tokens_budget=cfg_with_base.tokens_budget,
        wall_clock_timeout=cfg_with_base.wall_clock_timeout,
        max_iterations=cfg_with_base.max_iterations,
    )
    dispatcher = ToolDispatcher(tracker=tracker)
    adapter = GoAdapter(dispatcher=dispatcher)

    loop = AgentLoop(
        config=cfg_with_base,
        provider=provider,
        dispatcher=dispatcher,
        adapter=adapter,
    )

    repo_root = os.getcwd()
    typer.echo(f"[go-guardian] Reviewing {repo_root} (base={base})")

    report = loop.run(repo_root=repo_root)

    output_path = Path(cfg_with_base.output_path or "report.md")
    output_path.write_text(report.to_markdown(), encoding="utf-8")

    typer.echo(f"[go-guardian] Done → {output_path}")
    typer.echo(f"[go-guardian] Findings: {len(report.findings)}")
    typer.echo(f"[go-guardian] Stopping reason: {report.stopping_reason}")

    exit_code = report.exit_code(strict)
    if exit_code != 0:
        sys.exit(exit_code)


if __name__ == "__main__":
    app()
