"""Test generation worker."""
from __future__ import annotations
import os
import json
from go_guardian.agent.types import TestTarget, TestWorkerOutput
from go_guardian.agent.context import Context
from go_guardian.agent.dispatch import ToolDispatcher
from go_guardian.llm.base import LLMProvider, Msg
from go_guardian.agent.prompts import load_test_gen_system


class TestWorker:
    def __init__(
        self,
        llm: LLMProvider,
        tools: ToolDispatcher,
        max_iters: int = 3,
    ) -> None:
        self._llm = llm
        self._tools = tools
        self._max_iters = max_iters

    def run(self, target: TestTarget, ctx: Context) -> TestWorkerOutput:
        """
        Agentic gen→write→run→fix loop for a single TestTarget.

        Stops when: all pass | max_iters | tier-3 skip | error_loop
        coverage_delta + mutation_score set to 0.0 (measured in E5 eval, not runtime).
        """
        # ── Tier check ────────────────────────────────────────────────────
        if target.tier == 3:
            return TestWorkerOutput(
                target=target.func,
                status="fail",
                iterations_used=0,
                coverage_delta=0.0,
                mutation_score=0.0,
                errors=["Tier-3 handler (gin.Context): skipped (requires mock). Documented in Failure Analysis."],
            )

        # ── Get function source ───────────────────────────────────────────
        func_source = self._get_func_source(target)
        if not func_source:
            return TestWorkerOutput(
                target=target.func,
                status="fail",
                iterations_used=0,
                coverage_delta=0.0,
                mutation_score=0.0,
                errors=[f"Could not read source for {target.func} in {target.file}"],
            )

        # ── Determine test file path ──────────────────────────────────────
        test_path = self._test_path(target.file)

        # ── Agentic loop ──────────────────────────────────────────────────
        messages: list[Msg] = []
        errors: list[str] = []
        last_test_code = ""

        user_prompt = (
            f"Generate a unit test for this Go function:\n\n"
            f"```go\n{func_source}\n```\n\n"
            f"The test file should be at: `{test_path}`\n"
            f"Package: `{self._package_name(target.file)}`\n"
            "Return ONLY the Go source code."
        )
        messages.append(Msg(role="user", text=user_prompt))

        for iteration in range(1, self._max_iters + 1):
            # Check stopping condition
            if ctx.tracker.stopping_reason():
                break

            # Generate or fix
            resp = self._llm.complete(
                system=load_test_gen_system(),
                messages=messages,
                max_tokens=1024,
            )
            ctx.tracker.record_usage(resp.usage)
            ctx.tracker.iterations += 1

            test_code = resp.text.strip()
            # Strip markdown fences if model wraps in ```go
            if test_code.startswith("```"):
                lines = test_code.split("\n")
                test_code = "\n".join(
                    l for l in lines
                    if not l.startswith("```")
                )
            last_test_code = test_code

            # Write test file (guard enforced inside write_test_file)
            write_outcome = self._tools.call("write_test_file", path=test_path, content=test_code)
            if not write_outcome.ok:
                error_msg = f"iter {iteration}: write failed — {write_outcome.error}"
                errors.append(error_msg)
                messages.append(Msg(role="assistant", text=test_code))
                messages.append(Msg(role="user", text=f"Write failed: {write_outcome.error}\nFix the test code."))
                continue

            # Run tests
            package_dir = os.path.dirname(target.file) or "."
            run_outcome = self._tools.call("run_tests", package_or_file=f"./{package_dir}/...")
            if not run_outcome.ok:
                error_msg = f"iter {iteration}: run_tests tool error — {run_outcome.error}"
                errors.append(error_msg)
                break

            result = run_outcome.value
            if isinstance(result, str):
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    errors.append(f"iter {iteration}: could not parse test output")
                    break

            if result.get("passed", False):
                return TestWorkerOutput(
                    target=target.func,
                    status="pass",
                    iterations_used=iteration,
                    coverage_delta=0.0,
                    mutation_score=0.0,
                    errors=[],
                )
            else:
                # Test failed — ask LLM to fix
                compile_output = str(result.get("output", ""))[:500]
                errors.append(f"iter {iteration}: {compile_output}")
                messages.append(Msg(role="assistant", text=test_code))
                messages.append(Msg(
                    role="user",
                    text=f"Tests failed:\n```\n{compile_output}\n```\nFix the test code to compile and pass."
                ))

        return TestWorkerOutput(
            target=target.func,
            status="fail",
            iterations_used=min(self._max_iters, len(errors)),
            coverage_delta=0.0,
            mutation_score=0.0,
            errors=errors[:5],  # cap errors list
        )

    def _get_func_source(self, target: TestTarget) -> str:
        """Read source file and return relevant portion."""
        outcome = self._tools.call("read_file", path=target.file)
        if not outcome.ok:
            return ""
        content = str(outcome.value or "")
        return content[:3000]  # cap to save tokens

    def _test_path(self, source_file: str) -> str:
        """Compute test file path from source file."""
        base = source_file.rsplit(".", 1)[0]  # drop .go
        return f"{base}_guardian_test.go"

    def _package_name(self, source_file: str) -> str:
        """Guess package name from directory name."""
        return os.path.basename(os.path.dirname(source_file)) or "main"
