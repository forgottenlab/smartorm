#!/usr/bin/env python3
"""Regression tests for summarize_surefire_job_summary.py (no Maven required)."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path


def load_module():
    path = Path(__file__).with_name("summarize_surefire_job_summary.py")
    spec = importlib.util.spec_from_file_location("summarize_surefire_job_summary", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


MOD = load_module()


def write_suite(path: Path, name: str, tests: int, failures: int = 0, errors: int = 0, skipped: int = 0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<testsuite name="{name}" tests="{tests}" failures="{failures}" '
            f'errors="{errors}" skipped="{skipped}" time="0.1"></testsuite>\n'
        ),
        encoding="utf-8",
    )


class SummarizeStageTests(unittest.TestCase):
    def test_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_suite(root / "TEST-A.xml", "A", 3)
            result = MOD.summarize_stage("db-free", root)
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["tests"], 3)
            self.assertEqual(result["parse_errors"], 0)

    def test_failed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_suite(root / "TEST-A.xml", "A", 2, failures=1)
            result = MOD.summarize_stage("database", root)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["failures"], 1)

    def test_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_suite(root / "TEST-A.xml", "A", 2, skipped=2)
            result = MOD.summarize_stage("x", root)
            self.assertEqual(result["status"], "skipped")

    def test_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "empty"
            root.mkdir()
            result = MOD.summarize_stage("x", root)
            self.assertEqual(result["status"], "missing-report")

    def test_duplicate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_suite(root / "a" / "TEST-A.xml", "Same", 1)
            write_suite(root / "b" / "TEST-A.xml", "Same", 1)
            result = MOD.summarize_stage("x", root)
            self.assertEqual(result["status"], "duplicate-warning")
            self.assertEqual(len(result["duplicates"]), 1)

    def test_parse_error_all(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = root / "TEST-bad.xml"
            bad.write_text("<not-xml", encoding="utf-8")
            result = MOD.summarize_stage("x", root)
            self.assertEqual(result["status"], "parse-error")
            self.assertEqual(result["parse_errors"], 1)
            self.assertEqual(result["tests"], 0)

    def test_partial_parse_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_suite(root / "TEST-ok.xml", "Ok", 4)
            (root / "TEST-bad.xml").write_text("{{{{", encoding="utf-8")
            result = MOD.summarize_stage("x", root)
            self.assertEqual(result["status"], "partial-parse-error")
            self.assertEqual(result["parse_errors"], 1)
            self.assertEqual(result["tests"], 4)
            self.assertEqual(result["parsed_suites"], 1)


if __name__ == "__main__":
    unittest.main()