# go-guardian Evaluation Results

> Generated: 2026-06-19 12:48
> Manifest: `bench/manifest.yaml`

## Metrics vs EVAL.md Thresholds

| Metric | Result | Threshold | Status |
|--------|--------|-----------|--------|
| Recall (in-scope bugs) | 4/6 (67%) | ≥4/6 (67%) | ✅ |
| BUG-01 (bắt buộc) | ✅ Caught | Must catch | ✅ |
| BUG-04 (bắt buộc) | ✅ Caught | Must catch | ✅ |
| Crashes | 0/6 | 0 | ✅ |

## Per-Case Results

| Case | Expected | Detected | Findings | Status |
|------|----------|----------|----------|--------|
| BUG-01 | BUG-01 | BUG-01 | 3 | ✅ |
| BUG-04 | BUG-04 | BUG-04 | 4 | ✅ |
| BUG-07 | BUG-07 | BUG-07 | 2 | ✅ |
| BUG-08 | BUG-08 | — | 0 | ❌ |
| BUG-09 | BUG-09 | BUG-09 | 2 | ✅ |
| BUG-10 | BUG-10 | — | 2 | ❌ |

## Failure Analysis

### In-scope bugs not caught
- **BUG-08**: Expected ['BUG-08'] — not detected
  - Findings at run: []
- **BUG-10**: Expected ['BUG-10'] — not detected
  - Findings at run: ['internal/testutil/redis.go:14', 'pkg/redis/client.go:12']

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