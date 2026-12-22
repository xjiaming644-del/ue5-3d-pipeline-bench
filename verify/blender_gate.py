#!/usr/bin/env python3
"""Headless Blender quality gate for FBX/GLB/OBJ assets.

Usage:
  blender -b --factory-startup -P verify/blender_gate.py -- <mesh_path> --out report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Vector
except ImportError as exc:  # pragma: no cover - executed inside Blender
    raise SystemExit(
        "This script must be run inside Blender headless mode:\n"
        "  blender -b --factory-startup -P verify/blender_gate.py -- <mesh_path> --out report.json"
    ) from exc


def _parse_args() -> argparse.Namespace:
    argv = sys.argv
    script_args = argv[argv.index("--") + 1 :] if "--" in argv else []
    parser = argparse.ArgumentParser(description="Run headless Blender mesh integrity checks.")
    parser.add_argument("mesh_path", type=Path, help="Input .obj, .fbx, or .glb/.gltf file")
    parser.add_argument("--out", type=Path, default=Path("blender_report.json"))
    parser.add_argument("--max-tris", type=int, default=200000)
    return parser.parse_args(script_args)


def _import_mesh(path: Path) -> None:
    ext = path.suffix.lower()
    if ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        raise ValueError(f"Unsupported mesh extension: {ext}")


def main() -> int:
    args = _parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _import_mesh(args.mesh_path)

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    total_tris = 0
    open_edges = 0
    non_manifold_edges = 0
    missing_uv_objects: list[str] = []
    min_pt = Vector((float("inf"), float("inf"), float("inf")))
    max_pt = Vector((float("-inf"), float("-inf"), float("-inf")))

    for obj in meshes:
        if not obj.data.uv_layers:
            missing_uv_objects.append(obj.name)

        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.edges.ensure_lookup_table()
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        total_tris += len(bm.faces)
        for edge in bm.edges:
            if len(edge.link_faces) == 1:
                open_edges += 1
            elif len(edge.link_faces) > 2:
                non_manifold_edges += 1
        bm.free()

        for corner in obj.bound_box:
            world_corner = obj.matrix_world @ Vector(corner)
            min_pt.x = min(min_pt.x, world_corner.x)
            min_pt.y = min(min_pt.y, world_corner.y)
            min_pt.z = min(min_pt.z, world_corner.z)
            max_pt.x = max(max_pt.x, world_corner.x)
            max_pt.y = max(max_pt.y, world_corner.y)
            max_pt.z = max(max_pt.z, world_corner.z)

    failure_codes: list[str] = []
    if not meshes:
        failure_codes.append("NO_MESH_OBJECTS")
    if open_edges > 0:
        failure_codes.append("OPEN_BOUNDARY")
    if non_manifold_edges > 0:
        failure_codes.append("NON_MANIFOLD")
    if missing_uv_objects:
        failure_codes.append("MISSING_UV")
    if total_tris > args.max_tris:
        failure_codes.append("TRI_BUDGET_EXCEEDED")

    dims = [0.0, 0.0, 0.0] if not meshes else [
        round(max_pt.x - min_pt.x, 4),
        round(max_pt.y - min_pt.y, 4),
        round(max_pt.z - min_pt.z, 4),
    ]
    report = {
        "input": str(args.mesh_path),
        "status": "PASS" if not failure_codes else "FAIL",
        "metrics": {
            "mesh_object_count": len(meshes),
            "triangle_count": total_tris,
            "open_boundary_edges": open_edges,
            "non_manifold_edges": non_manifold_edges,
            "watertight": open_edges == 0 and non_manifold_edges == 0,
            "bbox_dims_scene_units": dims,
            "missing_uv_objects": missing_uv_objects,
        },
        "failure_codes": failure_codes,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
