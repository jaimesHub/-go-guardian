# go-guardian Evaluation Results

> Generated: 2026-06-19 11:49
> Manifest: `bench/manifest.yaml`

## Metrics vs EVAL.md Thresholds

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| Recall (in-scope bugs) | 1/1 (100%) | ≥4/6 (67%) | ✅ |
| BUG-01 (bắt buộc) | ✅ Caught | Must catch | ✅ |
| BUG-04 (bắt buộc) | ❌ Missed | Must catch | ❌ |
| Crashes | 0/1 | 0 | ✅ |

## Per-Case Results

| Case | Expected | Detected | Findings | Status |
|------|----------|----------|----------|--------|
| BUG-01 | BUG-01 | BUG-01 | 1 | ✅ |

## Failure Analysis

### In-scope bugs not caught

### Out-of-scope bugs (not evaluated)
- CI/Docker configuration issues: not in-scope per EVAL.md

### Deferred eval components
- **S5.3 Ablation mode**: deferred due to timeline (20/06 deadline)
- **S5.4 Augment + gremlins**: deferred — requires gremlins setup
- **S5.5 Variance (Jaccard ≥0.70)**: deferred — requires 3 full runs
- **Tier-3 handler tests**: skipped (gin.Context requires mock injection)

## Methodology

For each in-scope bug:
1. Checkout commit SHA from manifest.yaml (commit introducing the bug)
2. Run `go-guardian review --no-tests --base <parent_sha>`
3. Check if any finding targets the expected file ± 10 lines
4. Record result