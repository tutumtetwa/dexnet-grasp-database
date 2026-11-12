# Design and 3NF justification (Team 4, Dex-Net 2.1)

## How the Dex-Net 2.1 source maps to the tables

One **datapoint** = the same row index `i` in the same file number `NNNNN` across a subset's attribute files (`dexnet_2.1_<subset>/tensors/<attribute>_<NNNNN>.npz`).

| Source | Table.column |
|---|---|
| `grasped_obj_keys[i]` | `objects.source_object_id` (filtered to `team_4.csv`) |
| subset, file number, row | `grasps.source_grasp_id = <subset>:<NNNNN>:<row>`, `grasps.source_variant`, `source_row_index` |
| `hand_poses[i]` (6 values) | `grasp_planar_poses` (one column per documented value, units from README) |
| `grasp_metrics[i]` | `grasp_metrics` row, `dexnet21_robust_epsilon` |
| `labels[i]` | `grasp_metrics` row, `dexnet21_supervisor_label` (planned by supervisor, NOT success) |
| `grasp_collision_metrics[i]` | `grasp_metrics` row, `dexnet21_grasp_collision_metrics` (undocumented, direction `none`) |
| `pile_ids[i]` + `pile_id_mappings.json` | `scenes` (`<subset>:pile_<id>`, member keys verbatim), `scene_objects` |
| `depth_ims_tf_table[i]`, `traj_ids[i]`, `camera_intrs[i]`, `camera_poses[i]` | `observations` (image referenced by file + row, never copied) |
| `team_4.csv` row | `team_allocation`, `split_assignments` |
| every file read | `ingest_run_files` (relative path, SHA-256, size, rows parsed/loaded/rejected) |

## Functional dependencies and normal form

| Table | Key | Main FDs | Why it's 3NF |
|---|---|---|---|
| `objects` | (dataset_code, source_object_id) | → ingest_run_id | Only one non-key attribute. |
| `split_assignments` | object_id | → split, split_origin | The split depends on the object. Grasps inherit it by join, so it isn't copied onto 76,918 rows. |
| `team_allocation` | object_id | → est_datapoints, priority, note, … | Allocation facts depend on the object only. |
| `object_physical_properties` | (object_id, source_variant, property_name) | → value, unit, unit_status, value_state | Long form. Each property's NULL reason sits on its own row. |
| `scenes` | (dataset_code, source_scene_id) | → subset, pile_id, member keys | Pile facts depend on the pile, not on any grasp. Pile ids restart per subset, so the subset is part of the key. |
| `scene_objects` | (scene_id, object_id) | — | Pure many-to-many between piles and objects. |
| `observations` | observation_id; UK (scene_id, source_observation_ref) | → depth file, row, traj, camera intrinsics and pose | Camera data belongs to the image capture, not the grasp or the object. |
| `grasps` | (object_id, source_grasp_id) | → gripper, subset, file, row, observation | `source_variant` repeats the subset prefix of `source_grasp_id`. That's deliberate: an indexed filter column, written from the same parse. |
| `grasp_planar_poses` | grasp_id | → 6 planar values | 1:1 with grasps. Kept separate so the shared `grasps` table works for all three pose representations without nullable columns for each. |
| `grasp_metrics` | (grasp_id, metric_id) | → value, value_state | Each metric's meaning (unit, direction, protocol) depends on metric_id only, and lives in `metric_definitions`. |
| `grasp_validity_flags` | (grasp_id, check_code) | → passed, detail | Check meaning and tolerance live in `validity_checks`. |
| `ingest_run_files` | (ingest_run_id, relative_path) | → sha256, size, row counts | Depends on the run and the file. |

### Why two extra tables

- **`grasp_planar_poses`**: the contract keeps the three grasp representations apart and forbids converting between them. A separate 1:1 table holds the six planar values with their documented units, and the BODex-only `grasp_configurations` stays untouched.
- **`team_allocation`**: storing the instructor's exact per-object datapoint counts lets a single SQL check prove that 100% of the allocation loaded (validation hard check, query Q1).

### Why metrics are long form

There are three metrics with different meanings: a quality score, a "supervisor planned" flag and an undocumented collision value. Separate rows keyed by `metric_id` make it impossible to accidentally average them into one "quality" column. `v_dexnet_grasp_detail` shows them side by side in named columns, never combined.

## Merge safety

- Natural keys (`dataset_code`, `source_object_id`, `source_grasp_id`, `source_scene_id`) are globally unique across all teams. `AUTO_INCREMENT` ids never appear in exports.
- Team 1 and Team 4 share piles. Both teams derive the same `source_scene_id` (`<subset>:pile_<id>`) from the same source files, so pile rows merge cleanly.
- Controlled values are CHECK-constrained and case-sensitive (utf8mb4_bin).
