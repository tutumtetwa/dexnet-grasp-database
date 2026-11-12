# Data dictionary (Team 4, Dex-Net 2.1)

All tables are InnoDB with utf8mb4 and binary (case-sensitive) collation. "Internal" ids are AUTO_INCREMENT and never exported. Row counts are from the reference run.

## Reference tables (fixed seed rows, shared by all teams)

| Table | Columns |
|---|---|
| `dataset_sources` | `dataset_code` PK (`acronym`/`dexnet21`/`bodex`), name, version, homepage, citation, licence note |
| `grippers` | `gripper_id` PK (`yumi_5cm` for us), dataset, kind (`parallel_jaw`/`dexterous_hand`), display name |
| `hand_models`, `hand_joints` | BODex hands only (empty in use for Team 4) |
| `simulation_protocols` | `dexnet21_supervisor`: pybullet heaps + Dex-Net 2.0 supervisor, eps subsets |
| `metric_definitions` | `dexnet21_robust_epsilon` (continuous, higher is better), `dexnet21_supervisor_label` (binary, direction none: planned ≠ success), `dexnet21_grasp_collision_metric` (continuous, direction none, undocumented) |
| `validity_checks` | `load_pose_finite`, `load_planar_params_complete` apply to Dex-Net |

## Data tables

| Table | Rows | Columns |
|---|---:|---|
| `objects` | 729 | `object_id` internal · `dataset_code` + `source_object_id` UK (the `grasped_obj_keys` string, verbatim) |
| `team_allocation` | 729 | `object_id` PK · team · unit_type · `est_datapoints` (exact) · priority_rank · tier · source_file · mesh_reference · category_note · note |
| `split_assignments` | 729 | `split` (`train`/`val`/`test`) · `split_origin` = `primary_object_split_v1` · `source_official_split` (NULL: Dex-Net has none) |
| `object_physical_properties` | 2,187 | object × `none` variant × {mass, density, friction}: value NULL, unit NULL, `not_stated_in_source`, `not_provided_by_source` |
| `scenes` | 20,620 | `source_scene_id` = `<subset>:pile:<id>` · `scene_kind` = `pybullet_heap` · `source_subset` · `source_pile_id` · `source_member_keys` (all heap objects, any team, verbatim) |
| `scene_objects` | 37,532 | (scene, object) for our objects in each heap |
| `observations` | 76,918 | `source_observation_id` = the datapoint id · `modality` = `depth_image_tf_32x32` · `relative_path` (depth tensor file) · `source_row_index` · `source_traj_id` · `camera_intrinsics_json` (4 values) · `camera_pose_json` (7 values, frame undocumented) |
| `grasps` | 76,918 | `source_grasp_id` = `<subset>:<NNNNN>:<row>` (row 0-based) · `gripper_id` = `yumi_5cm` · `pose_representation` = `planar_image` · `source_variant` = subset · `source_file_relpath` (hand_poses file) · `source_row_index` · `observation_id` |
| `grasp_planar_poses` | 76,918 | `center_row_px`, `center_col_px` (pixels) · `depth_m` (metres from camera) · `axis_angle_rad` (from image x-axis) · `approach_angle_rad` (vs optical axis) · `width_px` (projected 5 cm gripper) |
| `grasp_metrics` | 230,754 | long form: grasp × metric · `value_numeric` (float32 source widened to DOUBLE, never rounded) · `value_state` |
| `grasp_validity_flags` | 153,836 | grasp × check · `passed` · `detail` |
| `grasp_configurations` | 0 | BODex only |
| `ingest_runs` | 1 per run | UUIDv4 · script name/version (git commit) · UTC start/finish · MySQL version · status · rows parsed/loaded/rejected · validation summary JSON |
| `ingest_run_files` | ~1,550 per run | relative path · SHA-256 · size · rows parsed/loaded/rejected · reject reason |
