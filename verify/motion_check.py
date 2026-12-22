#!/usr/bin/env python3
"""Deterministic animation trajectory gate for root/pelvis drift, foot contact, and ceiling clearance."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def evaluate_motion_dict(
    data: dict[str, Any],
    *,
    max_root_drift_cm: float = 15.0,
    max_pelvis_height_delta_cm: float = 8.0,
    max_foot_ground_error_cm: float = 3.0,
) -> dict[str, Any]:
    frames: list[dict[str, Any]] = data.get("frames", [])
    fps = float(data.get("fps", 30.0))
    idle_pelvis_z = data.get("idle_pelvis_z_cm")

    if not frames:
        return {
            "status": "FAIL",
            "metrics": {
                "fps": fps,
                "frame_count": 0,
                "root_drift_cm": 0.0,
                "pelvis_height_delta_cm": 0.0,
                "foot_ground_error_cm": 0.0,
                "head_clearance_violations": 0,
            },
            "failure_codes": ["EMPTY_MOTION"],
        }

    ref_x, ref_y, ref_z = (float(v) for v in frames[0]["pelvis_xyz_cm"])
    if idle_pelvis_z is None:
        idle_pelvis_z = ref_z
    else:
        idle_pelvis_z = float(idle_pelvis_z)

    max_drift = 0.0
    max_height_delta = 0.0
    max_foot_error = 0.0
    head_violations = 0

    for frame in frames:
        px, py, pz = (float(v) for v in frame["pelvis_xyz_cm"])
        drift_xy = math.hypot(px - ref_x, py - ref_y)
        if drift_xy > max_drift:
            max_drift = drift_xy

        height_delta = abs(pz - idle_pelvis_z)
        if height_delta > max_height_delta:
            max_height_delta = height_delta

        stance = str(frame.get("stance_foot", "both")).lower()
        lf = float(frame["left_foot_z_cm"])
        rf = float(frame["right_foot_z_cm"])
        if stance == "left":
            foot_err = abs(lf)
        elif stance == "right":
            foot_err = abs(rf)
        else:
            foot_err = min(abs(lf), abs(rf))
        if foot_err > max_foot_error:
            max_foot_error = foot_err

        ceiling_z = frame.get("ceiling_z_cm")
        head_z = frame.get("head_z_cm")
        if ceiling_z is not None and head_z is not None and float(head_z) > float(ceiling_z):
            head_violations += 1

    failure_codes: list[str] = []
    if max_drift > max_root_drift_cm:
        failure_codes.append("ROOT_DRIFT")
    if max_height_delta > max_pelvis_height_delta_cm:
        failure_codes.append("PELVIS_HEIGHT_DELTA")
    if max_foot_error > max_foot_ground_error_cm:
        failure_codes.append("FOOT_GROUND_ERROR")
    if head_violations > 0:
        failure_codes.append("HEAD_CLEARANCE_VIOLATION")

    return {
        "status": "PASS" if not failure_codes else "FAIL",
        "metrics": {
            "fps": fps,
            "frame_count": len(frames),
            "root_drift_cm": round(max_drift, 3),
            "pelvis_height_delta_cm": round(max_height_delta, 3),
            "foot_ground_error_cm": round(max_foot_error, 3),
            "head_clearance_violations": head_violations,
        },
        "failure_codes": failure_codes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate sampled bone trajectories for drift and contact gates.")
    parser.add_argument("motion_json", type=Path, help="Path to sampled trajectory JSON")
    parser.add_argument("--max-root-drift-cm", type=float, default=15.0)
    parser.add_argument("--max-pelvis-delta-cm", type=float, default=8.0)
    parser.add_argument("--max-foot-error-cm", type=float, default=3.0)
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args()

    data = json.loads(args.motion_json.read_text(encoding="utf-8"))
    result = evaluate_motion_dict(
        data,
        max_root_drift_cm=args.max_root_drift_cm,
        max_pelvis_height_delta_cm=args.max_pelvis_delta_cm,
        max_foot_ground_error_cm=args.max_foot_error_cm,
    )
    payload = json.dumps(result, indent=2)
    if args.out:
        args.out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
