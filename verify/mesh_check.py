#!/usr/bin/env python3
"""Deterministic geometry, scale, and UV gate for OBJ meshes (UE5 1m = 100cm convention)."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any


def _parse_obj_text(text: str) -> tuple[list[tuple[float, float, float]], list[tuple[float, float]], list[list[tuple[int, int | None]]]]:
    vertices: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    faces: list[list[tuple[int, int | None]]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]
        if tag == "v" and len(parts) >= 4:
            vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif tag == "vt" and len(parts) >= 3:
            uvs.append((float(parts[1]), float(parts[2])))
        elif tag == "f" and len(parts) >= 4:
            face: list[tuple[int, int | None]] = []
            for token in parts[1:]:
                idx_parts = token.split("/")
                v_idx = int(idx_parts[0])
                v_idx = v_idx - 1 if v_idx > 0 else len(vertices) + v_idx
                vt_idx: int | None = None
                if len(idx_parts) >= 2 and idx_parts[1] != "":
                    raw_vt = int(idx_parts[1])
                    vt_idx = raw_vt - 1 if raw_vt > 0 else len(uvs) + raw_vt
                face.append((v_idx, vt_idx))
            faces.append(face)

    return vertices, uvs, faces


def _tri_area_3d(a: tuple[float, float, float], b: tuple[float, float, float], c: tuple[float, float, float]) -> float:
    ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    cx = ab[1] * ac[2] - ab[2] * ac[1]
    cy = ab[2] * ac[0] - ab[0] * ac[2]
    cz = ab[0] * ac[1] - ab[1] * ac[0]
    return 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)


def _tri_area_2d(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    return 0.5 * abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))


def evaluate_obj_text(
    obj_text: str,
    *,
    min_dim_cm: float = 10.0,
    max_dim_cm: float = 10000.0,
    max_uv_stretch_ratio: float = 2.5,
    require_uvs_in_unit_square: bool = True,
) -> dict[str, Any]:
    vertices, uvs, faces = _parse_obj_text(obj_text)
    failure_codes: list[str] = []

    if not vertices or not faces:
        return {
            "status": "FAIL",
            "metrics": {
                "vertex_count": len(vertices),
                "face_count": len(faces),
                "open_boundary_edges": 0,
                "non_manifold_edges": 0,
                "watertight": False,
                "bbox_dims_cm": [0.0, 0.0, 0.0],
                "uv_stretch_ratio": None,
                "uv_out_of_bounds_count": 0,
            },
            "failure_codes": ["EMPTY_MESH"],
        }

    edge_counts: Counter[tuple[int, int]] = Counter()
    tri_ratios: list[float] = []
    degenerate_uv_tris = 0

    for face in faces:
        n = len(face)
        for i in range(n):
            v0 = face[i][0]
            v1 = face[(i + 1) % n][0]
            edge = (v0, v1) if v0 < v1 else (v1, v0)
            edge_counts[edge] += 1

        # Fan-triangulate polygons for area/UV distortion checks
        for i in range(1, n - 1):
            c0, c1, c2 = face[0], face[i], face[i + 1]
            a3 = _tri_area_3d(vertices[c0[0]], vertices[c1[0]], vertices[c2[0]])
            if a3 <= 1e-9:
                continue
            if c0[1] is not None and c1[1] is not None and c2[1] is not None:
                a2 = _tri_area_2d(uvs[c0[1]], uvs[c1[1]], uvs[c2[1]])
                if a2 <= 1e-12:
                    degenerate_uv_tris += 1
                else:
                    tri_ratios.append(a3 / a2)

    open_boundary_edges = sum(1 for count in edge_counts.values() if count == 1)
    non_manifold_edges = sum(1 for count in edge_counts.values() if count > 2)
    watertight = (open_boundary_edges == 0) and (non_manifold_edges == 0)

    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    bbox_dims = [
        round(max(xs) - min(xs), 4),
        round(max(ys) - min(ys), 4),
        round(max(zs) - min(zs), 4),
    ]
    max_dim = max(bbox_dims)

    uv_out_of_bounds_count = sum(
        1 for (u, v) in uvs if u < -1e-6 or u > 1.0 + 1e-6 or v < -1e-6 or v > 1.0 + 1e-6
    )

    if tri_ratios:
        sorted_ratios = sorted(tri_ratios)
        mid = len(sorted_ratios) // 2
        if len(sorted_ratios) % 2 == 1:
            median_ratio = sorted_ratios[mid]
        else:
            median_ratio = 0.5 * (sorted_ratios[mid - 1] + sorted_ratios[mid])
        max_dev = max(max(r / median_ratio, median_ratio / r) for r in sorted_ratios)
        uv_stretch_ratio = round(max_dev, 4)
    else:
        uv_stretch_ratio = None

    if open_boundary_edges > 0:
        failure_codes.append("OPEN_BOUNDARY")
    if non_manifold_edges > 0:
        failure_codes.append("NON_MANIFOLD")
    if max_dim < min_dim_cm or max_dim > max_dim_cm:
        failure_codes.append("SCALE_MISMATCH")
    if not uvs:
        failure_codes.append("MISSING_UV")
    elif degenerate_uv_tris > 0 or (uv_stretch_ratio is not None and uv_stretch_ratio > max_uv_stretch_ratio):
        failure_codes.append("UV_STRETCH")
    if require_uvs_in_unit_square and uv_out_of_bounds_count > 0:
        failure_codes.append("UV_OUT_OF_BOUNDS")

    return {
        "status": "PASS" if not failure_codes else "FAIL",
        "metrics": {
            "vertex_count": len(vertices),
            "face_count": len(faces),
            "open_boundary_edges": open_boundary_edges,
            "non_manifold_edges": non_manifold_edges,
            "watertight": watertight,
            "bbox_dims_cm": bbox_dims,
            "uv_stretch_ratio": uv_stretch_ratio,
            "degenerate_uv_tris": degenerate_uv_tris,
            "uv_out_of_bounds_count": uv_out_of_bounds_count,
        },
        "failure_codes": failure_codes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an OBJ mesh for watertightness, scale, and UV integrity.")
    parser.add_argument("obj_path", type=Path, help="Path to input .obj file")
    parser.add_argument("--min-dim-cm", type=float, default=10.0)
    parser.add_argument("--max-dim-cm", type=float, default=10000.0)
    parser.add_argument("--max-uv-stretch", type=float, default=2.5)
    parser.add_argument("--allow-udim", action="store_true", help="Do not fail UVs outside [0, 1]")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args()

    result = evaluate_obj_text(
        args.obj_path.read_text(encoding="utf-8"),
        min_dim_cm=args.min_dim_cm,
        max_dim_cm=args.max_dim_cm,
        max_uv_stretch_ratio=args.max_uv_stretch,
        require_uvs_in_unit_square=not args.allow_udim,
    )
    payload = json.dumps(result, indent=2)
    if args.out:
        args.out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
