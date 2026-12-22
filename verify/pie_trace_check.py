#!/usr/bin/env python3
"""Deterministic checker for UE5 PIE walkthrough traces, hinge sweeps, and SHA-256 rollback transactions."""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
from typing import Any


def evaluate_pie_trace_csv(
    csv_text: str,
    *,
    expected_waypoints: list[int] | None = None,
    max_fall_samples: int = 0,
    min_arm_cm: float = 80.0,
) -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    rows = list(reader)
    if not rows:
        return {
            "status": "FAIL",
            "metrics": {
                "row_count": 0,
                "duration_s": 0.0,
                "waypoints_seen": [],
                "missing_waypoints": sorted(expected_waypoints or []),
                "fall_samples": 0,
                "min_arm_cm": 0.0,
            },
            "failure_codes": ["EMPTY_TRACE"],
        }

    fall_samples = 0
    seen_waypoints: set[int] = set()
    min_arm = float("inf")
    times: list[float] = []

    for row in rows:
        times.append(float(row["t"]))
        seen_waypoints.add(int(row["index"]))
        if int(row["fall"]) != 0:
            fall_samples += 1
        arm_val = float(row["arm"])
        if arm_val < min_arm:
            min_arm = arm_val

    duration_s = round(max(times) - min(times), 3) if times else 0.0
    expected_set = set(expected_waypoints or [])
    missing_waypoints = sorted(expected_set - seen_waypoints)

    failure_codes: list[str] = []
    if fall_samples > max_fall_samples:
        failure_codes.append("FALL_DETECTED")
    if missing_waypoints:
        failure_codes.append("INCOMPLETE_WAYPOINTS")
    if min_arm < min_arm_cm:
        failure_codes.append("CAMERA_ARM_CLIP")

    return {
        "status": "PASS" if not failure_codes else "FAIL",
        "metrics": {
            "row_count": len(rows),
            "duration_s": duration_s,
            "waypoint_count": len(seen_waypoints),
            "missing_waypoints": missing_waypoints,
            "fall_samples": fall_samples,
            "min_arm_cm": round(min_arm, 3),
        },
        "failure_codes": failure_codes,
    }


def evaluate_ue5_transaction(case: dict[str, Any], *, base_dir: Path | None = None) -> dict[str, Any]:
    if "trace_csv_file" in case:
        if base_dir is None:
            raise ValueError("base_dir is required when trace_csv_file is specified")
        csv_text = (base_dir / case["trace_csv_file"]).read_text(encoding="utf-8")
    else:
        csv_text = case.get("inline_csv", "")

    trace_res = evaluate_pie_trace_csv(
        csv_text,
        expected_waypoints=case.get("expected_waypoints"),
        max_fall_samples=int(case.get("max_fall_samples", 0)),
        min_arm_cm=float(case.get("min_arm_cm", 80.0)),
    )

    failure_codes = list(trace_res["failure_codes"])
    metrics: dict[str, Any] = dict(trace_res["metrics"])

    hinge = case.get("hinge_sweep")
    if hinge is not None:
        hinge_ok = (
            hinge.get("closed") == "BLOCK"
            and hinge.get("open") == "CLEAR"
            and hinge.get("reclosed") == "BLOCK"
        )
        metrics["hinge_invariant_ok"] = hinge_ok
        if not hinge_ok:
            failure_codes.append("HINGE_INVARIANT_BROKEN")

    door_sweeps = case.get("door_sweeps")
    if door_sweeps is not None:
        total = int(door_sweeps["total"])
        clear = int(door_sweeps["clear"])
        metrics["door_sweeps_clear"] = f"{clear}/{total}"
        if clear < total:
            failure_codes.append("DOOR_SWEEP_BLOCKED")

    hashes = case.get("hashes")
    if hashes is not None:
        rollback_ok = hashes.get("rollback") == hashes.get("baseline")
        patch_ok = hashes.get("reconstructed") == hashes.get("modified")
        metrics["rollback_hash_match"] = rollback_ok
        metrics["patch_hash_match"] = patch_ok
        if not rollback_ok:
            failure_codes.append("ROLLBACK_HASH_MISMATCH")
        if not patch_ok:
            failure_codes.append("PATCH_HASH_MISMATCH")

    failure_codes = sorted(set(failure_codes))
    return {
        "status": "PASS" if not failure_codes else "FAIL",
        "metrics": metrics,
        "failure_codes": failure_codes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a UE5 PIE walkthrough CSV trace.")
    parser.add_argument("csv_path", type=Path, help="Path to PIE walkthrough CSV")
    parser.add_argument("--expected-waypoint-count", type=int, default=0)
    parser.add_argument("--max-fall-samples", type=int, default=0)
    parser.add_argument("--min-arm-cm", type=float, default=80.0)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    expected = list(range(args.expected_waypoint_count)) if args.expected_waypoint_count > 0 else None
    result = evaluate_pie_trace_csv(
        args.csv_path.read_text(encoding="utf-8"),
        expected_waypoints=expected,
        max_fall_samples=args.max_fall_samples,
        min_arm_cm=args.min_arm_cm,
    )
    payload = json.dumps(result, indent=2)
    if args.out:
        args.out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
