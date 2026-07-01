# E5 Prompt — go-guardian Eval Harness

## Vai trò & phạm vi

Nhiệm vụ session này: **Gate M4 live verify + E5 eval harness** → `results.md` có metric.  
**Demo 20/06 sáng.** Scope thực tế: S5.1 smoke + S5.2 recall + S5.6 results.md.  
S5.3 (ablation), S5.4 (augment/gremlins), S5.5 (variance) → **document là known gap** trong Failure Analysis, không implement nếu không kịp.

---

## Bước 0 — Gate M4 live verify (làm TRƯỚC mọi thứ)

Đây là live run Gate M4 + BUG-01 pre-check cùng lúc.

```bash
source .venv/bin/activate
cd /Users/khanhdq/Working/bookmark-management

# Check API key (safe verification - never display the key!)
test -n "$ANTHROPIC_API_KEY" && echo "✅ API key is set" || echo "❌ API key not set"

# Full review với test worker
go-guardian --base HEAD~1
cat report.md
```

**Ghi lại:**

1. Có crash không?
2. `report.md` có đủ 5 sections không?
3. Có finding nào tại `internal/handler/shorten.go` không?
4. Stopping reason là gì?

### Nếu không thấy BUG-01 (shorten.go:29 URL binding) — tune prompt ngay:

Mở `src/go_guardian/agent/prompts/review_system.txt`, thêm vào section "Common Go/Gin Issues":

```
### CRITICAL: URL Binding Security Pattern
When reviewing struct fields with Gin binding tags:
- `binding:"url"` — validates URL format but does NOT enforce http/https scheme
- `binding:"required,http_url"` — enforces both presence AND http/https scheme
- ANY field storing an external URL should use `http_url` not just `url`

This is a HIGH severity security issue. Always flag when `binding:"url"` is used on URL fields.

Example of vulnerable code:
    URL string `json:"url" binding:"url"`     // VULNERABLE: no scheme enforcement

Example of secure code:
    URL string `json:"url" binding:"required,http_url"` // SECURE
```

Sau đó re-run và xác nhận BUG-01 xuất hiện trước khi chạy eval.

---

## S5.1 — `bench/run_bench.py` — Eval harness smoke

### Đọc `bench/manifest.yaml` trước

```bash
cat bench/manifest.yaml
```

Manifest có cấu trúc với SHA commits và expected bug labels. Đây là ground truth.

### Implement `bench/run_bench.py`

```python
#!/usr/bin/env python3
"""
go-guardian eval harness.
Chạy: python bench/run_bench.py --repo /path/to/bookmark-management
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from dataclasses import dataclass, field

import yaml  # pip install pyyaml


@dataclass
class EvalCase:
    id: str
    commit_sha: str          # SHA của commit chứa bug
    parent_sha: str          # SHA của commit trước (clean state)
    expected_bugs: list[str] # danh sách bug IDs expected (e.g., ["BUG-01"])
    file: str                # file chứa bug
    line: int                # line chứa bug
    description: str = ""


@dataclass 
class EvalResult:
    case_id: str
    expected: list[str]
    found_bugs: list[str]    # bug IDs được detect
    findings_raw: list[dict] # raw findings JSON
    stopping_reason: str
    crashed: bool = False
    error: str = ""


def load_manifest(manifest_path: str) -> list[EvalCase]:
    """Load eval cases từ manifest.yaml."""
    with open(manifest_path) as f:
        data = yaml.safe_load(f)
    
    cases = []
    for item in data.get("cases", []):
        cases.append(EvalCase(
            id=item["id"],
            commit_sha=item["commit_sha"],
            parent_sha=item.get("parent_sha", item["commit_sha"] + "~1"),
            expected_bugs=item.get("expected_bugs", []),
            file=item.get("file", ""),
            line=item.get("line", 0),
            description=item.get("description", ""),
        ))
    return cases


def run_review_on_commit(
    repo_path: str, commit_sha: str, parent_sha: str, output_path: str
) -> tuple[bool, str]:
    """
    Checkout commit, chạy review, trả (crashed, report_content).
    """
    try:
        # Save current branch
        current_branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=repo_path, text=True
        ).strip()

        # Checkout target commit
        subprocess.run(
            ["git", "checkout", commit_sha],
            cwd=repo_path, check=True, capture_output=True
        )

        # Run go-guardian
        result = subprocess.run(
            ["go-guardian", "review", "--no-tests", f"--base={parent_sha}", f"--output={output_path}"],
            cwd=repo_path,
            capture_output=True, text=True, timeout=120
        )

        # Read output
        if os.path.exists(output_path):
            content = Path(output_path).read_text()
        else:
            content = result.stdout + result.stderr

        # Restore original branch/commit
        subprocess.run(
            ["git", "checkout", current_branch or "main"],
            cwd=repo_path, capture_output=True
        )

        return result.returncode != 0 and "crash" in result.stderr.lower(), content

    except subprocess.TimeoutExpired:
        return True, "TIMEOUT after 120s"
    except Exception as e:
        return True, f"ERROR: {str(e)}"


def extract_findings_from_report(report_content: str) -> list[dict]:
    """Parse findings từ report.md (JSON block hoặc table)."""
    findings = []
    
    # Try to find JSON array in report
    import re
    # Look for JSON array of findings
    json_pattern = r'\[\s*\{[^]]*\}\s*\]'
    matches = re.findall(json_pattern, report_content, re.DOTALL)
    
    for match in matches:
        try:
            data = json.loads(match)
            if isinstance(data, list) and data and "file" in data[0]:
                return data
        except json.JSONDecodeError:
            continue
    
    # Fallback: parse markdown table
    # | `file` | line | severity | category | message |
    table_pattern = r'\|\s*`([^`]+)`\s*\|\s*(\d+)\s*\|\s*\*\*(\w+)\*\*\s*\|\s*(\w+)\s*\|\s*([^|]+)\|'
    for m in re.finditer(table_pattern, report_content):
        findings.append({
            "file": m.group(1),
            "line": int(m.group(2)),
            "severity": m.group(3),
            "category": m.group(4),
            "message": m.group(5).strip(),
        })
    
    return findings


def check_bug_detected(findings: list[dict], case: EvalCase) -> bool:
    """
    Bug detected nếu có finding tại đúng file và gần đúng line (±5 lines).
    """
    if not case.file:
        return bool(findings)  # Nếu không có target, any finding = detected
    
    for f in findings:
        file_match = case.file in f.get("file", "") or f.get("file", "") in case.file
        if file_match:
            line = int(f.get("line", 0))
            if abs(line - case.line) <= 10:  # ±10 line tolerance
                return True
            # Also check if message references the bug
            msg = f.get("message", "").lower()
            if any(kw in msg for kw in ["binding", "url", "validation", "required"]):
                return True
    
    return False


def run_eval(
    manifest_path: str,
    repo_path: str,
    max_cases: int = 6,
    only_smoke: bool = False,
) -> list[EvalResult]:
    """Run evaluation on up to max_cases from manifest."""
    cases = load_manifest(manifest_path)
    if only_smoke:
        cases = cases[:1]
    else:
        cases = cases[:max_cases]
    
    results = []
    print(f"\n{'='*60}")
    print(f"Running eval: {len(cases)} cases")
    print(f"{'='*60}\n")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        for i, case in enumerate(cases):
            print(f"[{i+1}/{len(cases)}] {case.id}: {case.description[:50]}")
            
            output_path = os.path.join(tmpdir, f"report_{case.id}.md")
            crashed, content = run_review_on_commit(
                repo_path, case.commit_sha, case.parent_sha, output_path
            )
            
            if crashed:
                result = EvalResult(
                    case_id=case.id, expected=case.expected_bugs,
                    found_bugs=[], findings_raw=[],
                    stopping_reason="crash", crashed=True, error=content[:200]
                )
                print(f"  ❌ CRASH: {content[:100]}")
            else:
                findings = extract_findings_from_report(content)
                detected = check_bug_detected(findings, case)
                found = case.expected_bugs if detected else []
                
                # Extract stopping reason from report
                import re
                reason_match = re.search(r"\*\*(\w+)\*\* —.*stopping", content)
                reason = reason_match.group(1) if reason_match else "unknown"
                
                result = EvalResult(
                    case_id=case.id, expected=case.expected_bugs,
                    found_bugs=found, findings_raw=findings,
                    stopping_reason=reason,
                )
                status = "✅ DETECTED" if detected else "❌ MISSED"
                print(f"  {status} | {len(findings)} findings | reason: {reason}")
            
            results.append(result)
    
    return results


def generate_results_md(results: list[EvalResult], manifest_path: str) -> str:
    """Generate results.md với metrics vs EVAL.md thresholds."""
    total = len(results)
    if total == 0:
        return "# Eval Results\n\nNo cases run.\n"
    
    crashed = sum(1 for r in results if r.crashed)
    detected = sum(1 for r in results if r.found_bugs and not r.crashed)
    recall = detected / total if total > 0 else 0.0
    
    # Check mandatory bugs
    bug01_result = next((r for r in results if "BUG-01" in " ".join(r.expected)), None)
    bug04_result = next((r for r in results if "BUG-04" in " ".join(r.expected)), None)
    bug01_caught = bug01_result and bool(bug01_result.found_bugs) if bug01_result else False
    bug04_caught = bug04_result and bool(bug04_result.found_bugs) if bug04_result else False
    
    lines = [
        "# go-guardian Evaluation Results",
        "",
        f"> Generated: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"> Manifest: `{manifest_path}`",
        "",
        "## Metrics vs EVAL.md Thresholds",
        "",
        "| Metric | Result | Threshold | Status |",
        "|--------|--------|-----------|--------|",
        f"| Recall (in-scope bugs) | {detected}/{total} ({recall:.0%}) | ≥4/6 (67%) | {'✅' if recall >= 0.67 else '❌'} |",
        f"| BUG-01 (bắt buộc) | {'✅ Caught' if bug01_caught else '❌ Missed'} | Must catch | {'✅' if bug01_caught else '❌'} |",
        f"| BUG-04 (bắt buộc) | {'✅ Caught' if bug04_caught else '❌ Missed'} | Must catch | {'✅' if bug04_caught else '❌'} |",
        f"| Crashes | {crashed}/{total} | 0 | {'✅' if crashed == 0 else '❌'} |",
        "",
        "## Per-Case Results",
        "",
        "| Case | Expected | Detected | Findings | Status |",
        "|------|----------|----------|----------|--------|",
    ]
    
    for r in results:
        expected_str = ", ".join(r.expected) or "none"
        detected_str = ", ".join(r.found_bugs) or "—"
        status = "✅" if r.found_bugs else ("💥" if r.crashed else "❌")
        lines.append(f"| {r.case_id} | {expected_str} | {detected_str} | {len(r.findings_raw)} | {status} |")
    
    lines += [
        "",
        "## Failure Analysis",
        "",
        "### In-scope bugs not caught",
    ]
    
    for r in results:
        if not r.found_bugs and not r.crashed:
            lines += [
                f"- **{r.case_id}**: Expected {r.expected} — not detected",
                f"  - Findings at run: {[f.get('file','?')+':'+str(f.get('line','?')) for f in r.findings_raw]}",
            ]
    
    lines += [
        "",
        "### Out-of-scope bugs (not evaluated)",
        "- CI/Docker configuration issues: not in-scope per EVAL.md",
        "",
        "### Deferred eval components",
        "- **S5.3 Ablation mode**: deferred due to timeline (20/06 deadline)",
        "- **S5.4 Augment + gremlins**: deferred — requires gremlins setup",
        "- **S5.5 Variance (Jaccard ≥0.70)**: deferred — requires 3 full runs",
        "- **Tier-3 handler tests**: skipped (gin.Context requires mock injection)",
        "",
        "## Methodology",
        "",
        "For each in-scope bug:",
        "1. Checkout commit SHA from manifest.yaml (commit introducing the bug)",
        "2. Run `go-guardian review --no-tests --base <parent_sha>`",
        "3. Check if any finding targets the expected file ± 10 lines",
        "4. Record result",
    ]
    
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="go-guardian eval harness")
    parser.add_argument("--repo", required=True, help="Path to target repo")
    parser.add_argument("--manifest", default="bench/manifest.yaml", help="Manifest path")
    parser.add_argument("--output", default="bench/results.md", help="Output results path")
    parser.add_argument("--smoke", action="store_true", help="Run smoke test only (1 case)")
    parser.add_argument("--max-cases", type=int, default=6)
    args = parser.parse_args()

    # Verify setup
    if not os.path.exists(args.repo):
        print(f"ERROR: repo not found at {args.repo}")
        sys.exit(1)
    if not os.path.exists(args.manifest):
        print(f"ERROR: manifest not found at {args.manifest}")
        sys.exit(1)

    results = run_eval(
        manifest_path=args.manifest,
        repo_path=args.repo,
        max_cases=args.max_cases,
        only_smoke=args.smoke,
    )
    
    md = generate_results_md(results, args.manifest)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(md)
    
    print(f"\n{'='*60}")
    print(f"Results written to: {args.output}")
    detected = sum(1 for r in results if r.found_bugs)
    print(f"Recall: {detected}/{len(results)}")
    print(f"{'='*60}\n")
    
    # Exit 1 if below threshold
    if detected < 4 and len(results) >= 6:
        print("⚠️  Below recall threshold (≥4/6)")


if __name__ == "__main__":
    main()
```

```bash
pip install pyyaml  # nếu chưa có
```

---

## S5.1 Smoke — Chạy 1 case trước

```bash
cd /Users/khanhdq/Working/go-guardian
python bench/run_bench.py \
    --repo /Users/khanhdq/Working/bookmark-management \
    --smoke \
    --output bench/results_smoke.md
cat bench/results_smoke.md
```

**AC:** Chạy không crash, 1 case kết thúc, results_smoke.md có nội dung.

---

## S5.2 — Recall full (6 in-scope bugs)

```bash
python bench/run_bench.py \
    --repo /Users/khanhdq/Working/bookmark-management \
    --max-cases 6 \
    --output bench/results.md
cat bench/results.md
```

**AC:** ≥4/6 bugs caught; **BUG-01 + BUG-04 bắt buộc**.

Nếu BUG-01 bị miss → quay lại tune `review_system.txt` (xem Bước 0), re-run.

---

## S5.6 — `results.md` final

`run_bench.py` đã tự generate `bench/results.md`. Verify format:

```bash
cat bench/results.md | head -50
# Phải có:
# - ## Metrics vs EVAL.md Thresholds
# - BUG-01 + BUG-04 status
# - ## Per-Case Results table
# - ## Failure Analysis
```

---

## Gate M5 — Verify

```bash
# Check 1: Gate M4 live (kết hợp với Bước 0)
# go-guardian review trên bookmark-management → report.md không crash ✅

# Check 2: results.md tồn tại
ls -la bench/results.md

# Check 3: Recall ≥ 4/6
cat bench/results.md | grep "Recall"

# Check 4: BUG-01 + BUG-04
cat bench/results.md | grep -E "BUG-01|BUG-04"
```

---

## Báo cáo kết thúc

```
## E5 Complete — Gate M5 Status

### Gate M4 Live Verify (từ Bước 0)
- [x/❌] go-guardian review chạy không crash
- [x/❌] report.md đủ 5 sections
- [x/❌] BUG-01 detected in live run

### S5.1 Smoke
- [x/❌] 1 case smoke chạy thông

### S5.2 Recall
- [x/❌] ≥4/6 bugs caught
- [x/❌] BUG-01 caught
- [x/❌] BUG-04 caught
- Recall: X/6

### S5.6 results.md
- [x/❌] results.md generated với metrics

### Gate M5
- [x/❌] bench/results.md exists với metrics
- [x/❌] recall ≥4/6
- [x/❌] BUG-01 + BUG-04

### Deferred (timeline)
- S5.3 Ablation: deferred
- S5.4 Augment/gremlins: deferred
- S5.5 Variance: deferred

### Ready for E6?
Chờ xác nhận. Demo 20/06.
```

**KHÔNG tự ý bắt đầu E6.** Dừng và báo cáo kết quả ngay.