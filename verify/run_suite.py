#!/usr/bin/env python3
"""Run deterministic verification benchmark assertions and emit structured JSON telemetry."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERIFY_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFY_DIR.parent
if str(VERIFY_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFY_DIR))

from mesh_check import evaluate_obj_text  # noqa: E402
from motion_check import evaluate_motion_dict  # noqa: E402
from pie_trace_check import evaluate_ue5_transaction  # noqa: E402


def _export_fixtures(cases: list[dict[str, Any]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for case in cases:
        cid = case["id"]
        if case["kind"] == "mesh":
            (out_dir / f"{cid}.obj").write_text(case["obj_text"], encoding="utf-8")
        elif case["kind"] == "motion":
            (out_dir / f"{cid}.json").write_text(json.dumps(case["motion"], indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute deterministic 3D/UE5 pipeline benchmark suite.")
    parser.add_argument(
        "--suite",
        type=Path,
        default=REPO_ROOT / "benchmarks" / "suite_cases.json",
        help="Path to mesh/motion suite definition JSON",
    )
    parser.add_argument(
        "--telemetry-suite",
        type=Path,
        default=REPO_ROOT / "benchmarks" / "ue5_iteration_telemetry.json",
        help="Path to sanitized UE5 PIE/transaction telemetry JSON",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO_ROOT / "telemetry_report.json",
        help="Path to write structured telemetry JSON",
    )
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any assertion mismatches expectation")
    parser.add_argument("--export-fixtures", type=Path, default=None, help="Optional folder to materialize raw .obj/.json fixtures")
    args = parser.parse_args()

    suite = json.loads(args.suite.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = list(suite["cases"])

    if args.export_fixtures:
        _export_fixtures(cases, args.export_fixtures)

    telemetry_dir = args.telemetry_suite.parent
    failure_taxonomy: list[dict[str, Any]] = []
    if args.telemetry_suite.exists():
        ue5_data = json.loads(args.telemetry_suite.read_text(encoding="utf-8"))
        cases.extend(ue5_data.get("transaction_cases", []))
        failure_taxonomy = ue5_data.get("observed_failure_telemetry", [])

    results: list[dict[str, Any]] = []
    matched_count = 0

    print(f"{'CASE ID':<38} {'KIND':<15} {'EXPECT':<6} {'ACTUAL':<6} {'MATCH':<5} FAILURE CODES")
    print("-" * 112)

    for case in cases:
        kind = case["kind"]
        thresholds = case.get("thresholds", {})
        if kind == "mesh":
            outcome = evaluate_obj_text(case["obj_text"], **thresholds)
        elif kind == "motion":
            outcome = evaluate_motion_dict(case["motion"], **thresholds)
        elif kind == "ue5_transaction":
            outcome = evaluate_ue5_transaction(case, base_dir=telemetry_dir)
        else:
            raise ValueError(f"Unsupported case kind: {kind}")

        expected_status = case["expected_status"]
        expected_codes = sorted(case.get("expected_failure_codes", []))
        actual_codes = sorted(outcome["failure_codes"])
        assertion_ok = (outcome["status"] == expected_status) and (actual_codes == expected_codes)
        if assertion_ok:
            matched_count += 1

        results.append(
            {
                "id": case["id"],
                "kind": kind,
                "description": case.get("description", ""),
                "expected_status": expected_status,
                "expected_failure_codes": expected_codes,
                "actual_status": outcome["status"],
                "actual_failure_codes": actual_codes,
                "assertion_matched": assertion_ok,
                "metrics": outcome["metrics"],
            }
        )

        codes_str = ",".join(actual_codes) if actual_codes else "-"
        print(
            f"{case['id']:<38} {kind:<15} {expected_status:<6} "
            f"{outcome['status']:<6} {str(assertion_ok):<5} {codes_str}"
        )

    report = {
        "suite_version": suite.get("suite_version", "1.0.0"),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(cases),
        "assertions_matched": matched_count,
        "assertions_failed": len(cases) - matched_count,
        "all_assertions_matched": matched_count == len(cases),
        "observed_failure_taxonomy_count": len(failure_taxonomy),
        "results": results,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("-" * 112)
    print(f"Summary: {matched_count}/{len(cases)} assertions matched. Telemetry saved to {args.report}")

    if args.strict and matched_count != len(cases):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
