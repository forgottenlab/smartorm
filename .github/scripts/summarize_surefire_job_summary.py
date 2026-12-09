#!/usr/bin/env python3
"""Aggregate stage Surefire XML into GitHub Actions Job Summary Markdown.

Does not change test selection or gate semantics. Reads only preserved report
directories written by the workflow.

Evidence marker: the workflow writes <stage>/.evidence-status when evidence
handling failed:
- stale-clear-failed: old Surefire reports could not be cleared before the stage
- copy-failed: preserving the stage's Surefire reports failed

Status口径 (an evidence marker wins over every other status, including missing/not-run):
- untrusted-evidence: .evidence-status exists but is unreadable or has an unknown value
- stale-clear-failed: marker present; any XML found is not trusted (not counted)
- copy-failed: marker present; copied XML may be incomplete (counted as found)
- missing-report: no TEST-*.xml under the stage directory
- not-run: step outcome is skipped/cancelled/not-run and no reports (caller)
- parse-error: every XML file failed to parse
- partial-parse-error: some XML parsed, at least one parse error
- failed: parsed suites report failures>0 or errors>0
- duplicate-warning: duplicate suite names among successfully parsed suites
- skipped: all parsed tests are skipped (tests == skipped > 0)
- success: parsed suites with no failures/errors/parse-errors

Counting口径:
- Suites column counts every collected suite row (including unreadable rows).
- Tests/Passed/Failed/Errors/Skipped sums only successfully parsed suites.
- Unreadable files contribute 0 to numeric totals and note=parse-error:<Exc>.
"""
from __future__ import annotations

import argparse
import os
import xml.etree.ElementTree as ET
from pathlib import Path


def parse_suite(path: Path) -> dict:
    root = ET.fromstring(path.read_text(encoding="utf-8"))
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    if suite is None:
        raise ValueError("no testsuite")
    tests = int(suite.attrib.get("tests", 0))
    failures = int(suite.attrib.get("failures", 0))
    errors = int(suite.attrib.get("errors", 0))
    skipped = int(suite.attrib.get("skipped", 0))
    passed = max(0, tests - failures - errors - skipped)
    return {
        "source": str(path),
        "name": suite.attrib.get("name", "(unnamed)"),
        "tests": tests,
        "passed": passed,
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
        "time": suite.attrib.get("time", ""),
        "note": "ok",
    }


EVIDENCE_MARKERS = {"stale-clear-failed", "copy-failed"}


def read_evidence_marker(stage_dir: Path) -> str:
    marker = stage_dir / ".evidence-status"
    try:
        if not marker.is_file():
            return ""
        value = marker.read_text(encoding="utf-8").strip().splitlines()
    except OSError:
        return "untrusted-evidence"
    if not value:
        return ""
    first = value[0].strip()
    return first if first in EVIDENCE_MARKERS else "untrusted-evidence"


def summarize_stage(stage_id: str, stage_dir: Path) -> dict:
    result = {
        "id": stage_id,
        "dir": str(stage_dir),
        "status": "missing-report",
        "suites": [],
        "duplicates": [],
        "tests": 0,
        "passed": 0,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "files": 0,
        "parse_errors": 0,
        "parsed_suites": 0,
        "evidence_marker": read_evidence_marker(stage_dir),
    }
    marker = result["evidence_marker"]
    if not stage_dir.is_dir() or marker == "stale-clear-failed":
        # stale-clear-failed: leftovers may be old reports; do not read or count them.
        if marker:
            result["status"] = marker
        return result
    files = sorted(stage_dir.rglob("TEST-*.xml"))
    result["files"] = len(files)
    if not files:
        result["status"] = marker or "missing-report"
        return result

    by_name: dict[str, str] = {}
    for f in files:
        try:
            row = parse_suite(f)
        except Exception as exc:  # noqa: BLE001 - report boundary
            result["parse_errors"] += 1
            result["suites"].append(
                {
                    "source": str(f),
                    "name": "(unreadable)",
                    "tests": 0,
                    "passed": 0,
                    "failures": 0,
                    "errors": 0,
                    "skipped": 0,
                    "time": "",
                    "note": f"parse-error:{type(exc).__name__}",
                }
            )
            continue

        result["parsed_suites"] += 1
        if row["name"] in by_name:
            result["duplicates"].append(
                f"{row['name']} <- {by_name[row['name']]} then {row['source']}"
            )
        by_name[row["name"]] = row["source"]
        result["suites"].append(row)
        result["tests"] += row["tests"]
        result["passed"] += row["passed"]
        result["failures"] += row["failures"]
        result["errors"] += row["errors"]
        result["skipped"] += row["skipped"]

    if result["parse_errors"] and result["parsed_suites"] == 0:
        result["status"] = "parse-error"
    elif result["parse_errors"] and result["parsed_suites"] > 0:
        result["status"] = "partial-parse-error"
    elif result["failures"] or result["errors"]:
        result["status"] = "failed"
    elif result["duplicates"]:
        result["status"] = "duplicate-warning"
    elif (
        result["skipped"]
        and result["passed"] == 0
        and result["tests"] == result["skipped"]
        and result["tests"] > 0
    ):
        result["status"] = "skipped"
    else:
        result["status"] = "success"

    if marker:
        # Evidence handling failed (e.g. copy-failed): never report as complete evidence.
        result["status"] = marker
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence-root", required=True)
    ap.add_argument("--stages", required=True)
    ap.add_argument("--stage-outcomes", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    evidence_root = Path(args.evidence_root)
    stage_ids = [s.strip() for s in args.stages.split(",") if s.strip()]
    outcomes: dict[str, str] = {}
    if args.stage_outcomes:
        for part in args.stage_outcomes.split(","):
            part = part.strip()
            if not part or "=" not in part:
                continue
            k, v = part.split("=", 1)
            outcomes[k.strip()] = v.strip().lower()

    lines: list[str] = []
    lines.append("## SmartORM CI evidence")
    lines.append("")
    lines.append(
        "This summary aggregates preserved per-stage Surefire reports. "
        "It does not replace the job conclusion or claim publish/compatibility."
    )
    lines.append("")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    sha = os.environ.get("GITHUB_SHA", "")
    lines.append("### Run context")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("| --- | --- |")
    if repo and run_id:
        lines.append(
            f"| Workflow run | https://github.com/{repo}/actions/runs/{run_id} |"
        )
    if sha:
        lines.append(f"| Commit | `{sha}` |")
    lines.append("| Evidence root | `ci-evidence/surefire/` |")
    lines.append("| Artifact name | `surefire-reports` |")
    lines.append("")
    lines.append("### Stages")
    lines.append("")
    lines.append(
        "| Stage | Step outcome | Report status | Suites | Tests | Passed | Failed | Errors | Skipped |"
    )
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")

    any_failed_reports = False
    any_missing_when_needed = False
    any_parse_issues = False
    any_evidence_problem = False
    stage_results = []
    for stage_id in stage_ids:
        stage_dir = evidence_root / "surefire" / stage_id
        summary = summarize_stage(stage_id, stage_dir)
        step_out = outcomes.get(stage_id, "unknown")
        if summary["evidence_marker"]:
            # Evidence-handling failure marker takes precedence over not-run/missing.
            if summary["files"] == 0 and step_out in {"failure", "success"}:
                any_missing_when_needed = True
        elif step_out in {"skipped", "cancelled", "not-run"} and summary["files"] == 0:
            summary["status"] = "not-run"
        elif step_out in {"failure", "success"} and summary["files"] == 0:
            summary["status"] = "missing-report"
            any_missing_when_needed = True
        if summary["status"] == "failed":
            any_failed_reports = True
        if summary["status"] in {"parse-error", "partial-parse-error"}:
            any_parse_issues = True
        if summary["evidence_marker"]:
            any_evidence_problem = True
        stage_results.append((step_out, summary))
        lines.append(
            f"| `{stage_id}` | {step_out} | {summary['status']} | {len(summary['suites'])} | "
            f"{summary['tests']} | {summary['passed']} | {summary['failures']} | "
            f"{summary['errors']} | {summary['skipped']} |"
        )

    lines.append("")
    lines.append("### Suite details")
    lines.append("")
    for step_out, summary in stage_results:
        lines.append(f"#### `{summary['id']}`")
        lines.append("")
        if summary["status"] in {"missing-report", "not-run"} or (
            summary["status"] == "stale-clear-failed" and not summary["suites"]
        ):
            lines.append(f"- Report directory: `{summary['dir']}`")
            lines.append(f"- Status: **{summary['status']}** (step outcome: {step_out})")
            lines.append("")
            continue
        lines.append("| Suite | Tests | Passed | Failed | Errors | Skipped | Note |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | --- |")
        for row in summary["suites"]:
            lines.append(
                f"| `{row['name']}` | {row['tests']} | {row['passed']} | {row['failures']} | "
                f"{row['errors']} | {row['skipped']} | {row.get('note', 'ok')} |"
            )
        if summary["duplicates"]:
            lines.append("")
            lines.append("Duplicate suite names in this stage (would be ambiguous if flattened):")
            for d in summary["duplicates"]:
                lines.append(f"- {d}")
        if summary["parse_errors"]:
            lines.append("")
            lines.append(
                f"- Parse errors in this stage: {summary['parse_errors']} "
                f"(parsed suites: {summary['parsed_suites']})"
            )
        lines.append("")

    lines.append("### Consistency notes")
    lines.append("")
    lines.append(
        "- Raw XML is uploaded as artifact `surefire-reports` with per-stage subdirectories."
    )
    lines.append(
        "- Job conclusion remains the Actions gate; this summary only describes preserved reports."
    )
    lines.append(
        "- CI pass is not package publish and is not a full compatibility claim."
    )
    lines.append(
        "- Status口径: stale-clear-failed / copy-failed / untrusted-evidence / missing-report / not-run / "
        "parse-error / partial-parse-error / failed / duplicate-warning / skipped / success."
    )
    lines.append(
        "- Evidence completeness is separate from the job gate: missing reports, failed "
        "copies or uncleared old reports are reported as incomplete evidence, never as success."
    )
    if any_missing_when_needed:
        lines.append(
            "- At least one executed stage left no Surefire XML; treat report coverage as incomplete."
        )
    if any_failed_reports:
        lines.append(
            "- Parsed Surefire data includes failures/errors; confirm against the failing step logs."
        )
    if any_parse_issues:
        lines.append(
            "- One or more Surefire XML files could not be parsed; numeric totals omit those files."
        )
    if any_evidence_problem:
        lines.append(
            "- At least one stage is marked stale-clear-failed/copy-failed: its preserved "
            "reports are incomplete or untrusted; do not treat its counts as complete evidence."
        )
    lines.append("")

    text = "\n".join(lines) + "\n"
    out = args.out.strip()
    if out:
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Wrote {out_path}")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(text)
        print(f"Appended Job Summary ({len(text)} bytes)")
    elif not out:
        print(text)


if __name__ == "__main__":
    main()