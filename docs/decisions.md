# Decisions (Team 4, Dex-Net 2.1)

## Fixed by the contract (`SHARED_DATABASE_CONTRACT.md` v1.1; Project Instructions §12, §16) and implemented as written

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
| 5 | Mesh | `mesh_relpath` empty; each object gets one `asset_files` row (kind `mesh`, `access_status = missing`, no SHA-256) whose path is the pseudo-path `gqcnn_train_dataset_3dnet_kit.hdf5::<object key>`: the key inside the undistributed mesh database (`team_4.csv` mesh_reference), not a real file | Never invent geometry, but make the gap queryable (§19); hard check + query E5 |
| 6 | Large export | `export_manifest.csv` (~144 MB) is committed as a byte-identical `.csv.gz` | GitHub's 100 MB file limit; submit the plain CSV in the course ZIP |
| 7 | Rerun | New run row, no data row touched. A changed SHA-256 stops the import; rebuild. | §12.5 |
| 8 | Templates | `RESEARCH_EXPORT_*_TEMPLATE.csv` built from the column lists in Project Instructions §16 before the template files reached us; on 2026-11-28 `tools/check_contract.py` confirmed all six headers are identical to `SHARED_DATABASE_CONTRACT.md` §7 | Header = contract, character for character (`docs/CONTRACT_CHECK.md`) |
| 9 | Grasp natural key | `grasps` carries `dataset_code`; UNIQUE (dataset_code, source_grasp_id) and UNIQUE (observation_id). A rerun that meets an existing key for a different object or datapoint stops the import | §11.1 step 2; §12.5 "fail loudly" |
| 10 | Non-finite source values | An allocated datapoint with NaN/inf in its pose, camera or metric values would be rejected and written to `docs/rejection_log.csv` (with its run counts), because MySQL DOUBLE can't store NaN. `load_pose_finite` is still recorded for every loaded grasp. The reference run found **0** such rows, so no grasp was dropped | Rejecting only what can't be stored (§12.5); revisit if the other Dex-Net team stores NULL + flag instead |
| 11 | Frame and unit strings | `gripper` → `depth_image`, `px` are our names: the contract leaves Dex-Net frames open and says to record them or mark them `unknown` (§12.13 rule 6). Depth (m) and angles (rad) are named in the pose JSON keys | Recorded, not unknown, because the README defines them. To agree with Team 1 (also Dex-Net) before the merge |
| 12 | Hand reference rows | `hand_models` follows contract §4.9: model file and full DexGraspBench commit, Menagerie commit where named, synthesis URDF (BODex 06b9a3c) and the contract's notes. `hand_joints` names and MJCF limits come from the DexGraspBench d9ea6cf MJCFs and match the contract's joint order; `synthesis_joint_name`, `synthesis_*_rad` and `synthesis_alias_status` stay NULL because the contract says those rows come with `fusion_reference_ddl.sql`, which we haven't received | BODex-only tables, with no grasps for Team 4. Load the DDL's rows verbatim if it is published |
| 13 | `simulation_protocols` columns | The 18 columns of contract §4.10, values from its table; `simulator = 'MuJoCo'` (the §4.2 metric meaning names the authors' MuJoCo test); `timestep_s` NULL because the contract gives none; FK `metric_name` → `metric_definitions` | Contract §4.10 |
