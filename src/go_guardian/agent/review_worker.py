"""Review worker."""
from __future__ import annotations
import json
from go_guardian.agent.types import Finding
from go_guardian.agent.context import Context
from go_guardian.agent.dispatch import ToolDispatcher
from go_guardian.llm.base import LLMProvider, Msg
from go_guardian.agent.prompts import load_review_system


class ReviewWorker:
    def __init__(self, provider: LLMProvider, dispatcher: ToolDispatcher) -> None:
        self._provider = provider
        self._dispatcher = dispatcher

    def review(self, ctx: Context) -> list[Finding]:
        """One-shot review: diff + funcs → 1 LLM call → Finding[]."""
        funcs_info = "\n".join(
            f"## {cf.name} ({cf.file}:{cf.start_line}-{cf.end_line})\n"
            f"Signature: {cf.signature}\n"
            f"Body:\n{cf.body[:300]}"
            for cf in ctx.changed_funcs[:10]
        )

        file_contexts = self._gather_file_contexts(ctx)

        user_msg = (
            f"Review the following Go diff:\n\n"
            f"```diff\n{ctx.diff[:3000]}\n```\n\n"
            f"Changed functions:\n{funcs_info}\n\n"
        )
        if file_contexts:
            user_msg += f"File context:\n{file_contexts}\n\n"
        user_msg += "Return findings as JSON array."

        findings = self._call_with_retry(user_msg, ctx, retries=1)
        return findings

    def _gather_file_contexts(self, ctx: Context) -> str:
        """Read surrounding context from files in diff."""
        contexts = []
        seen_files = set()
        for fd in ctx.file_diffs[:3]:
            if fd.file in seen_files or not fd.file.endswith(".go"):
                continue
            seen_files.add(fd.file)
            outcome = self._dispatcher.call("read_file", path=fd.file)
            if outcome.ok and outcome.value:
                content = str(outcome.value)
                contexts.append(f"=== {fd.file} ===\n{content[:1000]}")
        return "\n\n".join(contexts)

    def _call_with_retry(
        self, user_msg: str, ctx: Context, retries: int
    ) -> list[Finding]:
        for attempt in range(retries + 1):
            if attempt > 0:
                user_msg += "\n\nPrevious response was not valid JSON. Return ONLY a JSON array."

            resp = self._provider.complete(
                system=load_review_system(),
                messages=[Msg(role="user", text=user_msg)],
                max_tokens=2048,
            )
            ctx.tracker.record_usage(resp.usage)
            ctx.tracker.iterations += 1

            try:
                raw = resp.text.strip()
                if raw.startswith("```"):
                    parts = raw.split("```")
                    raw = parts[1] if len(parts) > 1 else raw
                    if raw.startswith("json"):
                        raw = raw[4:]
                data = json.loads(raw)
                if not isinstance(data, list):
                    continue
                findings = []
                for item in data:
                    try:
                        findings.append(Finding(
                            file=item["file"],
                            line=int(item["line"]),
                            severity=item.get("severity", "medium"),
                            category=item.get("category", "correctness"),
                            message=item["message"],
                            suggestion=item.get("suggestion", ""),
                        ))
                    except (KeyError, ValueError, TypeError):
                        continue
                return findings
            except (json.JSONDecodeError, ValueError):
                continue

        return []
