# EVAL.md — Kế hoạch Đánh giá `go-guardian`

Bám repo thật: **`github.com/jaimesHub/bookmark-management`** — URL shortener + user register, Clean Architecture, Go 1.26.2.

> Đi kèm `bench/manifest.yaml` (danh sách case máy đọc được). Ngưỡng dưới đây là *mục tiêu khởi điểm*, sẽ tinh chỉnh sau một dry-run.

---

## 0. Bối cảnh repo (định hình eval)

| Yếu tố | Giá trị | Hệ quả cho eval |
|---|---|---|
| Coverage hiện tại | **~91.5%** (gate 80%) | Coverage gần bão hòa → **không** đo "coverage tăng" được; chuyển sang **ablation** (§3) |
| Generics / goroutine | Không | Test-gen đơn giản, không cần concurrency test |
| Hạ tầng test | testify + mockery v2 (`internal/service/mocks/`), miniredis, SQLite, `testutil/` | **Nới** scope test-gen sang service-layer dùng mock có sẵn |
| Lint trong CI | Thiếu golangci-lint / go vet / gofmt-check | Tool `run_vet` của agent có giá trị thật; nối bug #8, #10 |
| Lệnh test chuẩn | `make test`, `make test-coverage` | `run_tests` discover đúng các target này |

---

## 1. Review worker — Recall & Precision

### 1.1 Partition bug set (quyết định quan trọng)

Chỉ đo recall trên bug **in-scope** (Go source, review được từ diff). Bug out-of-scope ghi nhận thành *giới hạn*.

| ID | SHA | Issue | Scope | Stratum | Kỳ vọng |
|---|---|---|---|---|---|
| BUG-01 | `e6b9e3b` | XSS — accept `javascript:`/`data:`/`file:` scheme | ✅ in | strong | **phải bắt**, severity critical |
| BUG-04 | `55d48b4` | Error detail leak ở 5xx (raw `err.Error()` ra client) | ✅ in | strong | **phải bắt**, high |
| BUG-07 | `f97fd77` | Integration test thiếu isolation (shared state) | ✅ in | subtle | nên bắt, medium |
| BUG-08 | `a5478f0` | `mock.Anything` cho ctx che lỗi context propagation | ✅ in | subtle | nên bắt, medium |
| BUG-09 | `72f7592` | Thiếu field `message` trong shorten response | ✅ in | **missing-context** | *kỳ vọng MISS* nếu không có spec → ca học |
| BUG-10 | `8d353de` | Hygiene: thiếu docstring, dead code | ✅ in | lint | bắt được qua golangci-lint |
| BUG-02 | `80fea5a` | CD env var (`APP_VERSION`) | ❌ out | — | CI YAML, ngoài tầm |
| BUG-03 | `25bb1e3` | Docker namespace sai | ❌ out | — | workflow/docker config |
| BUG-05 | `60d3842` | CI thiếu buildx cache | ❌ out | — | `ci.yml` |
| BUG-06 | `8a6fa35` | Dockerfile thiếu Go pin + EXPOSE | ❌ out | — | Dockerfile |

### 1.2 Phương pháp đo recall

Với mỗi bug in-scope: `git checkout <parent của SHA>` → lấy **diff giới thiệu code lỗi** (không phải diff fix) → chạy `go-guardian review` → kiểm finding có **localize đúng file/line mà commit fix đụng vào** không. Commit fix đóng vai trò *ground-truth label* (file + bản chất lỗi).

- **Hit** = có finding cùng file + đúng loại vấn đề (vd security cho BUG-01).
- Tính theo stratum để ra câu chuyện "mạnh ở strong, yếu ở missing-context".

### 1.3 Precision / noise

Chạy reviewer trên **6 clean PR** (đã merge, không có fix theo sau): `ebf9b69`, `24edc0b`, `bea29d6`, `7ac7062`, `59a0efd`, `699005f`. Đếm false-positive (finding high/medium không có thật).

### 1.4 Ngưỡng khởi điểm

| Metric | Target |
|---|---|
| Recall (in-scope, localize đúng file) | ≥ 4/6; **bắt buộc** BUG-01 + BUG-04 |
| Severity calibration | BUG-01 = critical/high, BUG-04 = high |
| False-positive (noise) | ≤ **1 per 6 clean PRs** (total ≤ 6 FP); OR ≤ 0.17 FP/PR on average |

---

## 2. Test-gen worker — Ablation + Head-to-head

### 2.1 Vì sao ablation

Coverage đã ~91.5% → không còn chỗ để "tăng". Thay vào đó tạo *thí nghiệm có kiểm soát*: gỡ test người của hàm target, đo baseline tụt, cho agent gen lại, so với chính suite người.

### 2.2 Quy trình (per target function)

1. Đo coverage + **mutation score** của suite *người* trên hàm target (baseline).
2. Gỡ/ẩn các test người liên quan → coverage tụt.
3. `go-guardian` gen test (loop gen→run→sửa-test, max iters theo §3).
4. Đo lại coverage + mutation score của suite *agent*.
5. So: **coverage parity** = cov_agent / cov_human; **mutation parity** = mutscore_agent / mutscore_human.

### 2.2b Hai chế độ — Ablation (eval) vs Augment (dùng thật)

- **Ablation (retrospective, để eval):** gỡ test người → agent gen lại → đo *parity*. Trả lời "agent có sánh được chất lượng người không".
- **Augment (forward, giá trị thật trên feature mới):** *giữ* test người → chạy mutation trên suite người để tìm mutant `LIVED` (lỗ hổng test) → agent gen test nhắm đúng các mutant đó → đo **tỉ lệ `LIVED → KILLED`**. Đây là giá trị thật của sản phẩm và **chạy được ngay trên code 91.5% hiện tại** (không cần gỡ gì) — đúng kịch bản "tính năng mới: top-up coverage vượt test người".

### 2.3 Target tiers (hàm thật trong repo)

| Tier | Target | File | Ghi chú |
|---|---|---|---|
| 1 — pure | `GenerateCode` | `pkg/stringutils/code.go` | crypto/rand; assert length=7, charset, uniqueness qua N lần |
| ~~1~~ → 3 | URL-scheme "validator" | `internal/handler/shorten.go:29` | **Đã rõ:** chỉ là Gin binding tag `http_url`, không phải hàm custom → không có unit riêng. BUG-01 giữ làm **review case**; muốn test thì là handler test (httptest). |
| 2 — service + mock có sẵn | `ShortenService.ShortenURL` / `GetOriginalURL` | `internal/service/shorten.go` | dùng `mocks/urlstorage.go` |
| 2 — service + mock có sẵn | `UserService.Register` | `internal/service/user.go` | bcrypt + pre-check uniqueness; dùng mocks có sẵn |
| 3 — stretch | handlers (httptest+gin), repository (miniredis/SQLite) | `internal/handler`, `internal/repository` | để sau MVP |

### 2.4 Mutation testing

Dùng **gremlins** (`go-gremlins/gremlins`), **chỉ chạy trên đúng package/hàm target** (không cả repo — gremlins chậm trên module lớn và không hỗ trợ Windows). Đọc nhãn `KILLED` / `LIVED` / `NOT COVERED`. Fallback: `avito-tech/go-mutesting`.

### 2.5 Ngưỡng khởi điểm

| Metric | Target |
|---|---|
| Validity (compile) | 100% |
| Pass rate sau iterate | ≥ 90% |
| Coverage parity vs human | ≥ 0.90 |
| Mutation parity vs human | ≥ 0.80 |

---

## 3. Agent-level

- **Stopping condition**: verify không vượt `max_iters=3` / budget token / timeout. Log số vòng, token, cost mỗi run.
- **Variance (Stability check)**: chạy 3 lần / input → Jaccard similarity của tập finding ≥ **0.70** (reliability).
  - **What is Jaccard:** similarity(SetA, SetB) = |A ∩ B| / |A ∪ B|
  - **Threshold:** ≥ 0.70 means ≥70% overlap across 3 runs (results should be stable, not random)
  - **Example:** Run1={A,B,C}, Run2={A,B,D}, Run3={A,B,E} → Jaccard ≈ 0.67 (FAIL: should be ≥0.70)
- **Latency & cost** trung bình mỗi review.

---

## 4. Harness

```
bench/
├── manifest.yaml      # danh sách case (review + testgen) — đã tạo
├── run_bench.py       # checkout từng case → chạy go-guardian → thu metric
└── results.md         # bảng kết quả (chính là mục Đánh giá của báo cáo)
```

`run_bench` lặp: checkout `parent(SHA)` → review → so với label trong manifest → ghi `results.md` + snapshot finding để regression.

---

## 5. Ánh xạ sang báo cáo (Evaluation & Failure Analysis — 15%)

- **Khi nào tốt**: recall strata `strong` (BUG-01/04), test-gen tier 1–2.
- **Khi nào fail**: BUG-09 (thiếu spec), test-gen tier 3 (cần httptest/DB), 4 bug infra out-of-scope.
- **Hạn chế hiện tại**: Go-only, diff-based → mù với CI/Docker; coverage parity < 1 nghĩa là còn nhánh agent chưa phủ.

---

## 6. Còn cần xác nhận

1. **File/func chính xác của URL-scheme validator** (BUG-01 / target test-gen tier 1) — nằm ở `redirect.go`, `shorten.go`, hay service?
2. OK với cách **ablation** (tạm gỡ test người trên *bản copy scratch*, không đụng repo gốc) cho eval test-gen chứ?
3. Xác nhận danh sách target test-gen tier 1–2 ở §2.3 hợp lý với bạn.
