"""Orchestrator worker."""
from __future__ import annotations
import json
from go_guardian.agent.types import Plan, TestTarget
from go_guardian.agent.context import Context
from go_guardian.llm.base import LLMProvider, Msg
from go_guardian.agent.prompts import load_plan_system


_DEFAULT_CATEGORIES = ["security", "correctness", "performance", "testing", "style"]


def _default_plan(ctx: Context) -> Plan:
    """Fallback if LLM doesn't return valid JSON."""
    targets = [
        TestTarget(func=cf.name, file=cf.file, tier=1)
        for cf in ctx.changed_funcs
        if cf.pure_candidate
    ]
    return Plan(review_categories=_DEFAULT_CATEGORIES, test_targets=targets)


class Orchestrator:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def plan(self, ctx: Context) -> Plan:
        """One-shot: LLM → JSON Plan. JSON fail → DEFAULT plan."""
        funcs_summary = "\n".join(
            f"- {cf.name} ({cf.file}, pure={cf.pure_candidate}): {cf.signature}"
            for cf in ctx.changed_funcs[:20]
        )

        user_msg = (
            f"Changed functions in this diff:\n{funcs_summary}\n\n"
            f"Diff preview (first 500 chars):\n{ctx.diff[:500]}\n\n"
            "Return a JSON plan for reviewing and testing these changes."
        )

        resp = self._provider.complete(
            system=load_plan_system(),
            messages=[Msg(role="user", text=user_msg)],
            max_tokens=512,
        )
        ctx.tracker.record_usage(resp.usage)
        ctx.tracker.iterations += 1

        try:
            raw = resp.text.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            data = json.loads(raw)
            targets = [
                TestTarget(
                    func=t["func"],
                    file=t.get("file", ""),
                    tier=t.get("tier", 1),
                )
                for t in data.get("test_targets", [])
            ]
            return Plan(
                review_categories=data.get("review_categories", _DEFAULT_CATEGORIES),
                test_targets=targets,
            )
        except (json.JSONDecodeError, KeyError, TypeError):
            return _default_plan(ctx)
