#!/usr/bin/env python3
"""Aggregate stage Surefire XML into GitHub Actions Job Summary Markdown.

Does not change test selection or gate semantics. Reads only preserved report
directories written by the workflow.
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
    }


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
    }
    if not stage_dir.is_dir():
        return result
    files = sorted(stage_dir.rglob("TEST-*.xml"))
    result["files"] = len(files)
    if not files:
        result["status"] = "missing-report"
        return result

    by_name: dict[str, str] = {}
    for f in files:
        try:
            row = parse_suite(f)
        except Exception as exc:  # noqa: BLE001 - report boundary
            result["suites"].append(
                {
                    "name": "(unreadable)",
                    "tests": 0,
                    "passed": 0,
                    "failures": 0,
                    "errors": 0,
                    "skipped": 0,
                    "note": f"parse-error:{type(exc).__name__}",
                    "source": str(f),
                }
            )
            continue
        if row["name"] in by_name:
            result["duplicates"].append(
                f"{row['name']} <- {by_name[row['name']]} then {row['source']}"
            )
        by_name[row["name"]] = row["source"]
        row["note"] = "ok"
        result["suites"].append(row)
        result["tests"] += row["tests"]
        result["passed"] += row["passed"]
        result["failures"] += row["failures"]
        result["errors"] += row["errors"]
        result["skipped"] += row["skipped"]

    if result["failures"] or result["errors"]:
        result["status"] = "failed"
    elif result["duplicates"]:
        result["status"] = "duplicate-warning"
    elif result["skipped"] and result["passed"] == 0 and result["tests"] == result["skipped"]:
        result["status"] = "skipped"
    else:
        result["status"] = "success"
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--evidence-root",
        required=True,
        help="Root containing per-stage Surefire directories",
    )
    ap.add_argument(
        "--stages",
        required=True,
        help="Comma-separated stage ids under evidence-root/surefire/<id>",
    )
    ap.add_argument(
        "--stage-outcomes",
        default="",
        help="Comma-separated stage=outcome pairs from workflow steps "
        "(success|failure|skipped|cancelled|not-run)",
    )
    ap.add_argument("--out", default="", help="Optional markdown output path")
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
    stage_results = []
    for stage_id in stage_ids:
        stage_dir = evidence_root / "surefire" / stage_id
        summary = summarize_stage(stage_id, stage_dir)
        step_out = outcomes.get(stage_id, "unknown")
        # If the step did not run / was skipped / cancelled, missing reports are expected.
        if step_out in {"skipped", "cancelled", "not-run"}:
            if summary["files"] == 0:
                summary["status"] = "not-run"
        if step_out == "failure" and summary["files"] == 0:
            summary["status"] = "missing-report"
            any_missing_when_needed = True
        if step_out == "success" and summary["files"] == 0:
            summary["status"] = "missing-report"
            any_missing_when_needed = True
        if summary["status"] == "failed":
            any_failed_reports = True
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
        if summary["status"] in {"missing-report", "not-run"}:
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
    if any_missing_when_needed:
        lines.append(
            "- At least one executed stage left no Surefire XML; treat report coverage as incomplete."
        )
    if any_failed_reports:
        lines.append(
            "- Parsed Surefire data includes failures/errors; confirm against the failing step logs."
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