# ue5-3d-pipeline-bench

Deterministic, zero-dependency verification harness for **autonomous 3D asset and Unreal Engine 5 animation/scene pipelines**.

- **Live Overview (GitHub Pages):** https://xjiaming644-del.github.io/ue5-3d-pipeline-bench/
- **End-to-End Production Context:** Concept reference frames generated via [`api1.shop`](https://api1.shop) feed into Tripo / Sculta / headless Blender asset construction, followed by iterative UE5 scene assembly, PIE walkthrough validation, hinge collision sweeps, MRQ rendering, and SHA-256 rollback verification.

---

## Why Multi-Step 3D/UE5 Automation Fails

Across **21 verified level iterations** (`6,627 -> 6,852` actors), multi-step autonomous loops break most frequently at tool boundaries:

1. **Topology & UV Regressions** — Missing caps (`OPEN_BOUNDARY`), T-junction fins (`NON_MANIFOLD`), unit-scale slips (`1 cm` vs `100 cm`), and stretched UVs (`UV_STRETCH`).
2. **Skeletal Retargeting Drift** — Hidden horizontal root/pelvis drift (`ROOT_DRIFT`), pelvis height jumps (`PELVIS_HEIGHT_DELTA`), floating stance feet (`FOOT_GROUND_ERROR`), and ceiling clipping (`HEAD_CLEARANCE_VIOLATION`).
3. **UE5 Scene & Transaction Failures** — Headless `-nullrhi` shader limitations, shell rollback tool incompatibilities, binary patch path mismatches, and contaminated GPU telemetry when concurrent editor processes run.

---

## Quick Start (Python 3.10+, Standard Library Only)

```bash
python verify/run_suite.py --strict
```

Runs all **8 deterministic assertions** (3 mesh checks, 2 skeletal motion checks, and 3 UE5 PIE/transaction checks) and writes structured telemetry to `telemetry_report.json`.

### Standalone CLI Checkers

```bash
# Export raw .obj and .json fixtures for standalone inspection
python verify/run_suite.py --strict --export-fixtures ./fixtures
python verify/mesh_check.py ./fixtures/mesh_pass_watertight_prop.obj
python verify/motion_check.py ./fixtures/motion_pass_inplace_locomotion.json

# Validate the downsampled real UE5 PIE walkthrough trace (79 rows, waypoints 0..16)
python verify/pie_trace_check.py benchmarks/sample_pie_walk.csv --expected-waypoint-count 17

# Optional headless Blender bmesh check
blender -b --factory-startup -P verify/blender_gate.py -- path/to/asset.glb --out blender_report.json
```

---

## Benchmark Suite Cases (8/8 Assertions)

| Case ID | Kind | Expect | Expected Failure Codes | Purpose |
| --- | --- | --- | --- | --- |
| `mesh_pass_watertight_prop` | `mesh` | `PASS` | `-` | 100 cm watertight cube with clean unit-square UVs |
| `mesh_fail_non_manifold_open` | `mesh` | `FAIL` | `NON_MANIFOLD, OPEN_BOUNDARY` | Missing bottom face + T-junction fin |
| `mesh_fail_uv_stretch_and_scale` | `mesh` | `FAIL` | `SCALE_MISMATCH, UV_STRETCH` | 1 cm scale error + stretched top-face UVs |
| `motion_pass_inplace_locomotion` | `motion` | `PASS` | `-` | Grounded in-place locomotion within tolerance |
| `motion_fail_pelvis_drift_and_hover` | `motion` | `FAIL` | `FOOT_GROUND_ERROR, PELVIS_HEIGHT_DELTA, ROOT_DRIFT` | 420 cm drift, 18 cm drop, floating stance foot |
| `ue5_pie_pass_courtyard_v21` | `ue5_transaction` | `PASS` | `-` | Real downsampled PIE trace (`fall=0`, 17/17 waypoints), hinge `BLOCK/CLEAR/BLOCK`, SHA-256 rollback match |
| `ue5_pie_fail_fall_and_stuck_hinge` | `ue5_transaction` | `FAIL` | `DOOR_SWEEP_BLOCKED, FALL_DETECTED, HINGE_INVARIANT_BROKEN, INCOMPLETE_WAYPOINTS` | Regression: fall-through, stuck open hinge, missing waypoint |
| `ue5_tx_fail_rollback_mismatch` | `ue5_transaction` | `FAIL` | `PATCH_HASH_MISMATCH, ROLLBACK_HASH_MISMATCH` | Regression: corrupted rollback / patch reconstruction digest |

---

## Observed Real-World Failure Telemetry (`benchmarks/ue5_iteration_telemetry.json`)

Sanitized from iterative `courtyard_v15 -> v21` production runs (all internal paths and asset names removed):

| Failure Code | Stage | Root Cause | Verified Mitigation |
| --- | --- | --- | --- |
| `UE_NULLRHI_MATERIAL_RECOMPILE` | `headless_commandlet` | `v18` exited `-1`: `recompile_material` unavailable under `-nullrhi` | Save materials cleanly and let MRQ compile with active RHI |
| `MINGIT_SHELL_ROLLBACK_EXIT_127` | `binary_rollback` | Minimal POSIX `sh.exe` lacked `dirname`, `cp`, `chmod` | Replaced with native PowerShell rollback script; SHA-256 restored |
| `PATCH_RECONSTRUCT_PATH_MISMATCH` | `diff_reconstruction` | Root-level `git apply --check` exited `1` (missing target filename) | Applied binary patch in isolated scratch dir; verified SHA-256 |
| `CONCURRENT_EDITOR_GPU_CONTAMINATION` | `gpu_telemetry` | Concurrent `UnrealEditor` skewed GPU util (`71%`/`95%`) & mem (`~5949 MiB`) | Flagged non-attributable; FPS/VRAM/multiplayer explicitly listed as unmeasured |

---

## Repository Structure

```text
.
├── .github/workflows/ci.yml                # GitHub Actions strict 8/8 verification CI
├── benchmarks/
│   ├── sample_pie_walk.csv                 # Downsampled real UE5 PIE walkthrough (79 rows, 0 falls)
│   ├── suite_cases.json                    # Mesh & skeletal motion regression cases
│   └── ue5_iteration_telemetry.json        # Sanitized v15->v21 metrics, failures & tx assertions
├── docs/
│   └── index.html                          # Zero-dependency GitHub Pages showcase
├── verify/
│   ├── blender_gate.py                     # Headless Blender bmesh gate (.obj/.fbx/.glb)
│   ├── mesh_check.py                       # Watertightness, non-manifold, scale & UV stretch CLI
│   ├── motion_check.py                     # Root drift, pelvis delta, foot contact & clearance CLI
│   ├── pie_trace_check.py                  # PIE CSV trace, hinge sweep & SHA-256 rollback gate
│   └── run_suite.py                        # Suite runner emitting structured telemetry_report.json
├── LICENSE
└── README.md
```

---

## Contact

Maintained by **Jiamin** (`API1 Interactive Lab`) — `jiamin@api1.shop`  
Concept image/video generation studio: [`api1.shop`](https://api1.shop) · License: MIT.
