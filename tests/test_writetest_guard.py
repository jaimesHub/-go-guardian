"""Tests for write_test_file guard."""
import pytest
import tempfile
import os
from go_guardian.tools.writetest import write_test_file

VALID_GO = """package mypackage

import "testing"

func TestHello(t *testing.T) {
    if 1+1 != 2 {
        t.Error("math broken")
    }
}
"""

INVALID_GO = """package mypackage

func BrokenFunction( {
    // syntax error
"""


class TestPathGuard:
    """Test path pattern guard."""

    def test_reject_no_test_suffix(self):
        r = write_test_file("shorten.go", VALID_GO)
        assert r["success"] is False
        assert "GUARD REJECTED" in r["message"]

    def test_reject_test_prefix(self):
        r = write_test_file("test_helper.go", VALID_GO)
        assert r["success"] is False
        assert "GUARD REJECTED" in r["message"]

    def test_reject_testing_filename(self):
        r = write_test_file("testing.go", VALID_GO)
        assert r["success"] is False
        assert "GUARD REJECTED" in r["message"]

    def test_reject_arbitrary_go(self):
        r = write_test_file("internal/service/shorten.go", VALID_GO)
        assert r["success"] is False

    def test_accept_valid_test_filename(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = os.path.join(tmp_dir, "shorten_test.go")
            r = write_test_file(target, VALID_GO)
            assert r["success"] is True
            assert r["path"] == target
            assert os.path.exists(target)


class TestSyntaxGuard:
    """Test Go syntax guard."""

    def test_reject_invalid_syntax(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = os.path.join(tmp_dir, "broken_test.go")
            r = write_test_file(target, INVALID_GO)
            assert r["success"] is False
            assert "GUARD REJECTED" in r["message"]

    def test_accept_valid_syntax(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = os.path.join(tmp_dir, "valid_test.go")
            r = write_test_file(target, VALID_GO)
            assert r["success"] is True
