"""Tests for Go AST parsing and diff analysis."""
import pytest
from go_guardian.parsing.go_ast import parse_diff, changed_funcs, is_pure_candidate, ChangedFunc


SAMPLE_DIFF = """\
diff --git a/internal/service/shorten.go b/internal/service/shorten.go
index abc123..def456 100644
--- a/internal/service/shorten.go
+++ b/internal/service/shorten.go
@@ -10,8 +10,9 @@ package service

 import (
     "context"
+    "fmt"
 )

 func (s *ShortenService) ShortenURL(ctx context.Context, url string) (string, error) {
"""

SAMPLE_DIFF_ADDED = """\
diff --git a/internal/util/generate.go b/internal/util/generate.go
new file mode 100644
--- /dev/null
+++ b/internal/util/generate.go
@@ -0,0 +1,10 @@
+package util
+
+func GenerateCode(n int) string {
+    return "abc"
+}
"""


class TestParseDiff:
    def test_parse_modified_file(self):
        file_diffs = parse_diff(SAMPLE_DIFF)
        assert len(file_diffs) == 1
        fd = file_diffs[0]
        assert fd.file == "internal/service/shorten.go"
        assert fd.status == "modified"
        assert len(fd.hunks) == 1
        assert fd.hunks[0].new_start == 10

    def test_parse_added_file(self):
        file_diffs = parse_diff(SAMPLE_DIFF_ADDED)
        assert len(file_diffs) == 1
        assert file_diffs[0].status == "added"

    def test_parse_empty_diff(self):
        assert parse_diff("") == []

    def test_parse_multiple_files(self):
        combined = SAMPLE_DIFF + "\n" + SAMPLE_DIFF_ADDED
        file_diffs = parse_diff(combined)
        assert len(file_diffs) == 2


class TestPureCandidate:
    def test_gin_context_is_impure(self):
        func = ChangedFunc(
            name="HandleShorten",
            file="internal/handler/shorten.go",
            start_line=20, end_line=40,
            signature="func (h *Handler) HandleShorten(c *gin.Context)",
            body="{ c.JSON(200, gin.H{}) }",
        )
        assert is_pure_candidate(func) is False

    def test_db_call_is_impure(self):
        func = ChangedFunc(
            name="Save",
            file="internal/service/save.go",
            start_line=10, end_line=20,
            signature="func Save(item Item) error",
            body='{ return db.Create(&item).Error }',
        )
        assert is_pure_candidate(func) is False

    def test_pure_function(self):
        func = ChangedFunc(
            name="GenerateCode",
            file="internal/util/generate.go",
            start_line=5, end_line=15,
            signature="func GenerateCode(n int) string",
            body='{ b := make([]byte, n); rand.Read(b); return hex.EncodeToString(b) }',
        )
        assert is_pure_candidate(func) is True
