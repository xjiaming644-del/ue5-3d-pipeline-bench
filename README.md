# ue5-3d-pipeline-bench

Deterministic, zero-dependency verification harness for **autonomous 3D asset and Unreal Engine 5 animation/scene pipelines**.

When AI agents iterate across multi-step CAD/CSG modeling, headless Blender UV/baking scripts, and UE5 skeletal retargeting, subtle failures often cascade silently across tool boundaries. This repository provides a reproducible CLI testbench that catches those regressions deterministically and emits structured JSON telemetry.

---

## Why Multi-Step 3D/UE5 Automation Fails

Common failure modes observed during autonomous asset and locomotion iteration:

1. **Broken Topology & Non-Manifold Geometry** — Missing caps (`OPEN_BOUNDARY`) or accidental T-junction fins (`NON_MANIFOLD`) that break boolean operations, collisions, and normal baking.
2. **Engine Scale & UV Distortion** — Unit-conversion slips (e.g., 1 cm vs 100 cm under UE5's `1 m = 100 cm` convention) and extreme texel stretching (`UV_STRETCH`) that pass casual visual inspection on a single hero angle.
3. **Skeletal Retargeting Drift** — In-place locomotion clips carrying hidden horizontal root/pelvis drift (`ROOT_DRIFT`), pelvis height jumps relative to idle (`PELVIS_HEIGHT_DELTA`), floating stance feet (`FOOT_GROUND_ERROR`), or head ceiling clipping (`HEAD_CLEARANCE_VIOLATION`).

---

## Quick Start (Python 3.10+, Standard Library Only)

```bash
python verify/run_suite.py --strict
```

The runner executes every regression case in `benchmarks/suite_cases.json`, compares actual `status` and `failure_codes` against expected assertions, and writes `telemetry_report.json`.

To materialize individual `.obj` and `.json` fixtures for standalone testing:

```bash
python verify/run_suite.py --strict --export-fixtures ./fixtures
python verify/mesh_check.py ./fixtures/mesh_pass_watertight_prop.obj
python verify/motion_check.py ./fixtures/motion_pass_inplace_locomotion.json
```

### Headless Blender Gate (Optional)

For full Blender `bmesh` validation of `.obj`, `.fbx`, or `.glb/.gltf` assets:

```bash
blender -b --factory-startup -P verify/blender_gate.py -- path/to/asset.glb --out blender_report.json
```

---

## Benchmark Suite Cases (`benchmarks/suite_cases.json`)

| Case ID | Kind | Expected Status | Expected Failure Codes | Purpose |
| --- | --- | --- | --- | --- |
| `mesh_pass_watertight_prop` | `mesh` | `PASS` | `-` | 100 cm watertight cube with clean unit-square UVs |
| `mesh_fail_non_manifold_open` | `mesh` | `FAIL` | `NON_MANIFOLD, OPEN_BOUNDARY` | Missing bottom face + T-junction fin |
| `mesh_fail_uv_stretch_and_scale` | `mesh` | `FAIL` | `SCALE_MISMATCH, UV_STRETCH` | 1 cm scale error + stretched top-face UVs |
| `motion_pass_inplace_locomotion` | `motion` | `PASS` | `-` | Grounded in-place locomotion within tolerance |
| `motion_fail_pelvis_drift_and_hover` | `motion` | `FAIL` | `FOOT_GROUND_ERROR, PELVIS_HEIGHT_DELTA, ROOT_DRIFT` | 420 cm horizontal drift, 18 cm drop, floating stance foot |

---

## Repository Structure

```text
.
├── .github/workflows/ci.yml      # GitHub Actions strict verification workflow
├── benchmarks/suite_cases.json   # Reproducible mesh & skeletal motion regression cases
├── verify/
│   ├── blender_gate.py           # Headless Blender bmesh gate (.obj/.fbx/.glb)
│   ├── mesh_check.py             # Watertightness, non-manifold, scale & UV stretch CLI
│   ├── motion_check.py           # Root drift, pelvis delta, foot contact & clearance CLI
│   └── run_suite.py              # Suite runner emitting structured telemetry_report.json
├── LICENSE
└── README.md
```

---

## Contact

Maintained by **Jiamin** (`api1.shop`) — `jiamin@api1.shop`.
License: MIT.
