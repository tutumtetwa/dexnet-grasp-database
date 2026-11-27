# Decisions (Team 4, Dex-Net 2.1)

## Fixed by the contract (Project Instructions §12, §16) and implemented as written

| Topic | Contract rule | Where |
|---|---|---|
| Grasp key | `<subset>:<file_number>:<row_index>`, e.g. `dexnet_2.1_eps_10:00002:478` (5-digit file, 0-based row) | `etl/dexnet_parse.py` |
| Observation | one per datapoint; `source_observation_ref` = same form; `tensor_file_number`, `tensor_row_index`, `traj_id` columns; camera `dexnet21_rendered` | `observations` |
| Scene | `<subset>:pile_<pile_id>`, e.g. `dexnet_2.1_eps_10:pile_42`; kind `dexnet21_pile` | `scenes` |
| Scene membership | only objects grasped in ≥1 datapoint of the pile; `membership_basis = grasped_in_datapoint`; `pile_id_mappings.json` keys never split on `_` | `scene_objects` |
| Metrics | `dexnet21_supervisor_label` (binary; not success), `dexnet21_robust_epsilon` (higher; unit "not stated"; 0.002 threshold as metadata), `dexnet21_grasp_collision_metrics` (none; unit "unknown") | `schema/seed_reference_data.sql` |
| Physical properties | mass/density/friction rows, `source_variant_id` = '' (empty), NULL, `not_provided_by_source`, `not_stated_in_source`; `friction_coef` stays in metric metadata | importer |
| Pose | `planar_image`, never converted to 6-DoF | `grasps` |
| Validity checks | `load_pose_finite`, `load_planar_params_complete` (load time) | `grasp_validity_flags` |
| Exports | six files; header rows copied from the templates; empty field = NULL; no surrogate ids; numbers unrounded | `templates/`, `etl/export.py` |
| Reference rows | dataset codes, gripper IDs, metric names, protocols, checks, hand joints spelled as in the contract | `schema/seed_*.sql` |

## Our own decisions (where the contract leaves a choice)

| # | Topic | Decision | Why |
|---|---|---|---|
| 1 | Planar pose storage | Team table `grasp_planar_poses` (one typed column per `hand_poses` value), plus the same values as exact JSON in `grasps.pose_params_json` for the manifest's `grasp_pose_relpath_or_json` | Typed columns for queries; the JSON carries each unit in its key |
| 2 | Pose frames/unit | `pose_from_frame = gripper`, `pose_to_frame = depth_image`, `translation_unit = px` | §12.4: the pose is relative to the datapoint's depth image; centre is in pixels (depth in m and angles in rad are named in the JSON keys) |
| 3 | Proof of 100% load | Team table `team_allocation` keeps the instructor's exact per-object counts; import and validation fail on any mismatch | Makes "100% of the allocation" a checkable fact |
| 4 | Assets | Outer archive, inner subset ZIPs, README, configs and every tensor file are rows in `asset_files` (kinds `archive`, `readme`, `config`, `npz`, `depth`, `camera_metadata`) with SHA-256 | Every observation points at its depth asset; every file read is traceable |
| 5 | Mesh | `mesh_relpath` empty: the source mesh database is not distributed (`team_4.csv` mesh_reference) | Never invent geometry |
| 6 | Large export | `export_manifest.csv` (~144 MB) is committed as a byte-identical `.csv.gz` | GitHub's 100 MB file limit; submit the plain CSV in the course ZIP |
| 7 | Rerun | New run row, no data row touched. A changed SHA-256 stops the import; rebuild. | §12.5 |
| 8 | Templates | `RESEARCH_EXPORT_*_TEMPLATE.csv` recreated from the column lists in §16 (the template files themselves were not in our materials) | If the instructor's files differ, replace them; `etl/export.py` then follows them and fails on any missing column |
