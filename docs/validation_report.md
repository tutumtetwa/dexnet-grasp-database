# Validation report (Team 4, Dex-Net 2.1)

Generated 2026-11-28T19:14:50Z by `etl/validate.py`. Overall: **PASS**.

Allocated datapoints (team_4.csv): **76,918** · loaded grasps: **76,918** · allocated objects: **729**

## Stage counts per ingest run

`parsed` = datapoints read from the archive (all teams' rows), `loaded` = our allocated datapoints, `rejected` = allocated rows that could not be stored.

| ingest_run_id | status | started (UTC) | script version | parsed | loaded | rejected | files recorded |
|---|---|---|---|---:|---:|---:|---:|
| `8f30bea8-52ae-43c4-80c5-5f39f579d603` | succeeded | 2026-11-28T19:08:46Z | 5bd811ebe3cd | 153,835 | 76,918 | 0 | 1,564 |
| `593cdd26-1888-43e6-a767-13af98574ec6` | succeeded | 2026-11-28T19:11:53Z | 5bd811ebe3cd | 153,835 | 76,918 | 0 | 1,564 |

## Table row counts

| table | rows |
|---|---:|
| objects | 729 |
| team_allocation | 729 |
| split_assignments | 729 |
| object_physical_properties | 2,187 |
| scenes | 20,620 |
| scene_objects | 37,532 |
| observations | 76,918 |
| grasps | 76,918 |
| grasp_planar_poses | 76,918 |
| grasp_metrics | 230,754 |
| grasp_validity_flags | 153,836 |
| grasp_configurations | 0 |
| asset_files | 2,293 |
| ingest_runs | 2 |
| ingest_run_files | 3,128 |

| split | objects | grasps |
|---|---:|---:|
| train | 581 | 61,203 |
| val | 73 | 8,013 |
| test | 75 | 7,702 |

| subset | grasps |
|---|---:|
| dexnet_2.1_eps_10 | 8,233 |
| dexnet_2.1_eps_50 | 17,402 |
| dexnet_2.1_eps_90 | 51,283 |

## Hard integrity checks (must all be 0)

| check | count | result |
|---|---:|---|
| allocated objects with no grasps loaded | 0 | pass |
| objects whose loaded datapoints != allocated datapoints | 0 | pass |
| objects in the DB that are not in the allocation | 0 | pass |
| duplicate grasp natural keys | 0 | pass |
| source_grasp_id not in <subset>:<NNNNN>:<row> form (contract §12.3) | 0 | pass |
| source_scene_id not in <subset>:pile_<id> form (contract §12.7) | 0 | pass |
| observation ref differs from its grasp id or tensor position | 0 | pass |
| controlled values outside the contract (gripper, pose, frames, scene kind, basis, camera) | 0 | pass |
| grasp provenance columns disagree with its observation (variant, file, row) | 0 | pass |
| observation depth_relpath differs from its asset_files row | 0 | pass |
| grasp_planar_poses columns differ from pose_params_json | 0 | pass |
| grasps without exactly 3 Dex-Net metric rows | 0 | pass |
| supervisor label values other than 0/1 | 0 | pass |
| metrics from another dataset attached to a Dex-Net grasp | 0 | pass |
| grasps without a planar pose row | 0 | pass |
| grasps whose pose_representation is not planar_image | 0 | pass |
| grasps without an observation / scene | 0 | pass |
| grasp/scene pairs missing from scene_objects | 0 | pass |
| grasps without both load-time validity flags | 0 | pass |
| objects without a split assignment | 0 | pass |
| objects without exactly 3 physical-property rows | 0 | pass |
| invented physical-property values (Dex-Net provides none) | 0 | pass |
| observations whose depth tensor is not a recorded asset | 0 | pass |
| objects without exactly one mesh asset row flagged missing (mesh database not distributed) | 0 | pass |
| grasp source files not recorded in ingest_run_files | 0 | pass |
| same file path with different SHA-256 across runs | 0 | pass |
| data rows with dangling ingest_run_id | 0 | pass |
| SYN_ (synthetic) rows in graded tables | 0 | pass |
| absolute paths stored | 0 | pass |

## Per-grasp validity flags

A failed flag keeps the grasp and its metrics unchanged.

| check_code | checked | passed | failed |
|---|---:|---:|---:|
| load_planar_params_complete | 76,918 | 76,918 | 0 |
| load_pose_finite | 76,918 | 76,918 | 0 |

## Rejected rows / files

None.

## Dataset-level checks (reported, not fixed)

**Supervisor label vs README threshold (robust epsilon >= 0.002)**

| label | eps_ge_0_002 | COUNT(*) |
|---|---|---|
| 0 | 0 | 51,260 |
| 0 | 1 | 6,585 |
| 1 | 1 | 19,073 |

**Undocumented collision metric equal to robust epsilon**

| equal | COUNT(*) |
|---|---|
| 0 | 22,140 |
| 1 | 54,778 |

**Object key length (keys are verbatim; 31-char hex keys look like a dropped leading zero)**

| key_length | COUNT(*) |
|---|---|
| 2 | 1 |
| 3 | 2 |
| 4 | 1 |
| 5 | 2 |
| 6 | 1 |
| 7 | 1 |
| 9 | 1 |
| 10 | 3 |
| 11 | 2 |
| 12 | 3 |
| 13 | 5 |
| 14 | 4 |
| 15 | 4 |
| 16 | 10 |
| 17 | 5 |
| 18 | 7 |
| 19 | 5 |
| 20 | 4 |
| 21 | 7 |
| 22 | 5 |
| 23 | 4 |
| 24 | 3 |
| 25 | 3 |
| 27 | 1 |
| 29 | 2 |
| 30 | 8 |
| 31 | 58 |
| 32 | 577 |

Notes:
- `labels` = planned by the Dex-Net 2.0 supervisor, **not** success. Robust epsilon is stored raw; 0.002 is README metadata only.
- The collision metric is undocumented, so it is stored under its own name with direction `none` and is never used as a validity flag.
- Dex-Net has no per-object mass/density/friction: every object has 3 NULL rows with `not_provided_by_source`.
- Details and decisions: docs/data_quality.md, docs/decisions.md.

## Export stage (rows written per file)

`exported` = data rows written to each CSV (header excluded); `expected` = rows in its export view.

| file | expected (view) | exported | header = template | result |
|---|---:|---:|---|---|
| `export_manifest.csv` | 230,754 | 230,754 | yes | pass |
| `object_properties_export.csv` | 2,187 | 2,187 | yes | pass |
| `scene_links_export.csv` | 37,532 | 37,532 | yes | pass |
| `grasp_validity_export.csv` | 153,836 | 153,836 | yes | pass |
| `ingest_runs_export.csv` | 3,128 | 3,128 | yes | pass |
| `grasp_configurations_export.csv` | 0 | 0 | yes | pass |
