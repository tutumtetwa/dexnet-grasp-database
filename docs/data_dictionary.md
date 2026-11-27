# Data dictionary (Team 4, Dex-Net 2.1)

The full, column-by-column dictionary is **`docs/DATA_DICTIONARY.csv`**. It has 190 columns across 22 tables, with type, nullability, key, foreign-key target and description. `python tools/gen_data_dictionary.py` generates it from the live schema and the comments in `schema/schema.sql`.

Summary of the tables Team 4 fills (row counts from the reference run):

| Table | Rows | One row per | Key columns |
|---|---:|---|---|
| `objects` | 729 | allocated object | UK (`dataset_code`, `source_object_id` = `grasped_obj_keys` value, verbatim) |
| `team_allocation` | 729 | object (team table) | `est_datapoints` = the instructor's exact count |
| `split_assignments` | 729 | object | `split`, `split_origin` = `primary_object_split_v1`; `source_official_split` NULL |
| `object_physical_properties` | 2,187 | object × `''` variant × {mass, density, friction} | all NULL, `not_provided_by_source`, `not_stated_in_source` |
| `asset_files` | 1,564 | source file (archive, inner zips, README, configs, tensors) | kind, original location, relative path, SHA-256, size, `available` |
| `scenes` | 20,620 | pile per subset | `source_scene_id` = `<subset>:pile_<id>`, kind `dexnet21_pile` |
| `scene_objects` | 37,532 | (pile, our object grasped in it) | `membership_basis` = `grasped_in_datapoint` |
| `observations` | 76,918 | datapoint | `source_observation_ref` = `<subset>:<NNNNN>:<row>`, tensor file/row, `traj_id`, camera `dexnet21_rendered`, depth asset |
| `grasps` | 76,918 | datapoint grasp | `source_grasp_id` (= observation ref), `yumi_5cm`, `planar_image`, frames/unit, `pose_params_json`, `observation_id` |
| `grasp_planar_poses` | 76,918 | grasp (team table) | `center_row_px`, `center_col_px`, `depth_m`, `axis_angle_rad`, `approach_angle_rad`, `width_px` |
| `grasp_metrics` | 230,754 | grasp × metric (long form) | `value_numeric` (float32 widened to DOUBLE exactly), `value_state` |
| `grasp_validity_flags` | 153,836 | grasp × check | `passed`, `detail`; `scene_id`/`source_value` NULL for load-time checks |
| `ingest_runs` / `ingest_run_files` | 1 per run / 1,564 per run | run / file read | UUIDv4, git version, UTC times, counts; path, SHA-256, size |

Reference tables (`dataset_sources`, `grippers`, `hand_models`, `hand_joints`, `metric_definitions`, `simulation_protocols`, `validity_checks`) hold the contract's rows exactly. `grasp_configurations` is BODex-only and empty here.
