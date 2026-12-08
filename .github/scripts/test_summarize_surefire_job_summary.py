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


class EvidenceMarkerTests(unittest.TestCase):
    def _stage(self, root: Path, marker: str | None, with_xml: bool) -> Path:
        stage = root / "surefire" / "db-free"
        stage.mkdir(parents=True)
        if with_xml:
            write_suite(stage / "smartorm" / "TEST-A.xml", "A", 5)
        if marker is not None:
            (stage / ".evidence-status").write_text(marker + "\n", encoding="utf-8")
        return stage

    def test_copy_failed_with_xml_is_not_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = self._stage(Path(tmp), "copy-failed", True)
            result = MOD.summarize_stage("db-free", stage)
            self.assertEqual(result["status"], "copy-failed")
            self.assertEqual(result["tests"], 5)

    def test_stale_clear_failed_does_not_count_leftovers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = self._stage(Path(tmp), "stale-clear-failed", True)
            result = MOD.summarize_stage("db-free", stage)
            self.assertEqual(result["status"], "stale-clear-failed")
            self.assertEqual(result["tests"], 0)
            self.assertEqual(result["suites"], [])

    def test_unknown_marker_is_untrusted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = self._stage(Path(tmp), "garbage", True)
            result = MOD.summarize_stage("db-free", stage)
            self.assertEqual(result["status"], "untrusted-evidence")

    def _run_main(self, root: Path, outcomes: str) -> str:
        out = root / "summary.md"
        argv = [
            "summarize",
            "--evidence-root", str(root),
            "--stages", "db-free",
            "--stage-outcomes", outcomes,
            "--out", str(out),
        ]
        import sys
        old_argv = sys.argv
        sys.argv = argv
        try:
            MOD.main()
        finally:
            sys.argv = old_argv
        return out.read_text(encoding="utf-8")

    def test_main_keeps_stale_marker_over_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._stage(Path(tmp), "stale-clear-failed", False)
            text = self._run_main(Path(tmp), "db-free=success")
            self.assertIn("| `db-free` | success | stale-clear-failed |", text)
            self.assertIn("do not treat its counts as complete evidence", text)

    def test_main_missing_report_when_executed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self._stage(Path(tmp), None, False)
            text = self._run_main(Path(tmp), "db-free=failure")
            self.assertIn("| `db-free` | failure | missing-report |", text)
            self.assertIn("treat report coverage as incomplete", text)


if __name__ == "__main__":
    unittest.main()