-- =====================================================================
-- views.sql — analysis views plus one view per research export.
-- Export views produce exactly the columns, in order, of the contract's
-- RESEARCH_EXPORT_*_TEMPLATE.csv files (Project Instructions §16).
-- They expose only natural keys, controlled values and ingest UUIDs.
-- =====================================================================
USE grasp_db;

-- ---------------- analysis views (our own) ----------------

-- One row per grasp with every natural key a researcher needs (a stable join).
CREATE OR REPLACE VIEW v_grasp_overview AS
SELECT o.dataset_code,
       o.source_object_id,
       g.source_grasp_id,
       g.gripper_id,
       gr.gripper_type,
       g.pose_representation,
       g.source_variant          AS source_subset,
       g.source_file_relpath,
       g.source_row_index,
       sc.source_scene_id,
       ob.source_observation_ref,
       sa.split,
       sa.split_origin,
       g.ingest_run_id
FROM grasps g
JOIN objects o              ON o.object_id = g.object_id
JOIN grippers gr            ON gr.gripper_id = g.gripper_id
JOIN split_assignments sa   ON sa.object_id = o.object_id
LEFT JOIN observations ob   ON ob.observation_id = g.observation_id
LEFT JOIN scenes sc         ON sc.scene_id = ob.scene_id;

-- One row per Dex-Net grasp: planar parameters plus each metric in its OWN
-- named column. Shown side by side, never combined into a score.
CREATE OR REPLACE VIEW v_dexnet_grasp_detail AS
SELECT o.source_object_id, g.source_grasp_id, g.source_variant AS source_subset, sa.split,
       sc.source_scene_id, ob.source_observation_ref,
       p.center_row_px, p.center_col_px, p.depth_m, p.axis_angle_rad, p.approach_angle_rad, p.width_px,
       MAX(CASE WHEN md.metric_name = 'dexnet21_robust_epsilon'          THEN gm.value_numeric END) AS dexnet21_robust_epsilon,
       MAX(CASE WHEN md.metric_name = 'dexnet21_supervisor_label'        THEN gm.value_numeric END) AS dexnet21_supervisor_label,
       MAX(CASE WHEN md.metric_name = 'dexnet21_grasp_collision_metrics' THEN gm.value_numeric END) AS dexnet21_grasp_collision_metrics
FROM grasps g
JOIN objects o             ON o.object_id = g.object_id
JOIN split_assignments sa  ON sa.object_id = o.object_id
JOIN observations ob       ON ob.observation_id = g.observation_id
JOIN scenes sc             ON sc.scene_id = ob.scene_id
JOIN grasp_planar_poses p  ON p.grasp_id = g.grasp_id
JOIN grasp_metrics gm      ON gm.grasp_id = g.grasp_id
JOIN metric_definitions md ON md.metric_id = gm.metric_id
WHERE o.dataset_code = 'dexnet21'
GROUP BY g.grasp_id, o.source_object_id, g.source_grasp_id, g.source_variant, sa.split, sc.source_scene_id,
         ob.source_observation_ref, p.center_row_px, p.center_col_px, p.depth_m, p.axis_angle_rad,
         p.approach_angle_rad, p.width_px;

-- Per-object coverage: loaded vs allocated datapoints, per-subset counts, piles.
CREATE OR REPLACE VIEW v_object_coverage AS
SELECT o.source_object_id,
       sa.split,
       ta.est_datapoints                                         AS allocated_datapoints,
       COUNT(g.grasp_id)                                          AS loaded_datapoints,
       SUM(g.source_variant = 'dexnet_2.1_eps_10')                AS n_eps_10,
       SUM(g.source_variant = 'dexnet_2.1_eps_50')                AS n_eps_50,
       SUM(g.source_variant = 'dexnet_2.1_eps_90')                AS n_eps_90,
       COUNT(DISTINCT ob.scene_id)                                AS n_piles,
       COUNT(g.grasp_id) = ta.est_datapoints                      AS fully_loaded
FROM objects o
JOIN team_allocation ta   ON ta.object_id = o.object_id
JOIN split_assignments sa ON sa.object_id = o.object_id
LEFT JOIN grasps g        ON g.object_id = o.object_id
LEFT JOIN observations ob ON ob.observation_id = g.observation_id
GROUP BY o.source_object_id, sa.split, ta.est_datapoints;

-- ---------------- export views (contract §16, exact column order) ----------------

-- export_manifest.csv — 25 columns, one row per grasp and metric (long form).
CREATE OR REPLACE VIEW v_export_manifest AS
SELECT ds.dataset_code                                       AS source_name,
       ds.source_version                                     AS source_version,
       o.source_object_id                                    AS source_object_id,
       g.source_grasp_id                                     AS source_grasp_id,
       g.gripper_id                                          AS gripper_id,
       NULL                                                  AS mesh_relpath,
       COALESCE(g.pose_params_json, CAST(g.pose_matrix_json AS CHAR),
                IF(g.pose_representation = 'floating_hand_qpos', 'grasp_configurations_export.csv', NULL))
                                                             AS grasp_pose_relpath_or_json,
       g.pose_representation                                 AS pose_representation,
       g.pose_from_frame                                     AS pose_from_frame,
       g.pose_to_frame                                       AS pose_to_frame,
       g.translation_unit                                    AS translation_unit,
       md.metric_name                                        AS metric_name,
       gm.value_numeric                                      AS metric_value,
       md.unit                                               AS metric_unit,
       md.preferred_direction                                AS metric_direction,
       IF(gm.value_state = 'invalid_sentinel', 'true', 'false') AS metric_invalid_flag,
       gm.value_state                                        AS metric_value_state,
       g.source_file_relpath                                 AS source_file_relpath,
       af.sha256                                             AS source_file_sha256,
       sc.source_scene_id                                    AS source_scene_id,
       ob.source_observation_ref                             AS source_observation_ref,
       sa.split                                              AS split,
       sa.split_origin                                       AS split_origin,
       sa.source_official_split                              AS source_official_split,
       gm.ingest_run_id                                      AS ingest_run_id
FROM grasp_metrics gm
JOIN metric_definitions md ON md.metric_id = gm.metric_id
JOIN grasps g              ON g.grasp_id = gm.grasp_id
JOIN objects o             ON o.object_id = g.object_id
JOIN dataset_sources ds    ON ds.dataset_code = o.dataset_code
JOIN split_assignments sa  ON sa.object_id = o.object_id
LEFT JOIN asset_files af   ON af.dataset_code = o.dataset_code AND af.relative_path = g.source_file_relpath
LEFT JOIN observations ob  ON ob.observation_id = g.observation_id
LEFT JOIN scenes sc        ON sc.scene_id = ob.scene_id;

-- object_properties_export.csv — 14 columns, one row per object, variant and property.
CREATE OR REPLACE VIEW v_export_object_properties AS
SELECT ds.dataset_code AS source_name, ds.source_version, o.source_object_id, p.source_variant_id,
       p.property_name, p.value, CAST(p.value_json AS CHAR) AS value_json, p.unit, p.unit_status, p.value_state,
       p.source_field, p.source_file_relpath, af.sha256 AS source_file_sha256, p.ingest_run_id
FROM object_physical_properties p
JOIN objects o          ON o.object_id = p.object_id
JOIN dataset_sources ds ON ds.dataset_code = o.dataset_code
LEFT JOIN asset_files af ON af.dataset_code = o.dataset_code AND af.relative_path = p.source_file_relpath;

-- scene_links_export.csv — 9 columns, one row per object in a Dex-Net 2.1 pile.
CREATE OR REPLACE VIEW v_export_scene_links AS
SELECT ds.dataset_code AS source_name, ds.source_version, s.source_scene_id, s.scene_kind,
       NULL AS source_official_split, o.source_object_id, so.source_object_index, so.membership_basis,
       so.ingest_run_id
FROM scene_objects so
JOIN scenes s           ON s.scene_id = so.scene_id
JOIN objects o          ON o.object_id = so.object_id
JOIN dataset_sources ds ON ds.dataset_code = s.dataset_code;

-- grasp_validity_export.csv — 10 columns, one row per grasp, check and (scene-specific) scene.
CREATE OR REPLACE VIEW v_export_grasp_validity AS
SELECT ds.dataset_code AS source_name, ds.source_version, o.source_object_id, g.source_grasp_id,
       f.check_code, vc.check_origin, sc.source_scene_id, f.source_value,
       IF(f.passed, 'true', 'false') AS passed, f.ingest_run_id
FROM grasp_validity_flags f
JOIN validity_checks vc ON vc.check_code = f.check_code
JOIN grasps g           ON g.grasp_id = f.grasp_id
JOIN objects o          ON o.object_id = g.object_id
JOIN dataset_sources ds ON ds.dataset_code = o.dataset_code
LEFT JOIN scenes sc     ON sc.scene_id = f.scene_id;

-- ingest_runs_export.csv — 13 columns, one row per ingest run and source file.
CREATE OR REPLACE VIEW v_export_ingest_runs AS
SELECT r.ingest_run_id, r.script_name, r.script_version,
       DATE_FORMAT(r.started_at_utc,  '%Y-%m-%dT%H:%i:%s.%fZ') AS started_at_utc,
       DATE_FORMAT(r.finished_at_utc, '%Y-%m-%dT%H:%i:%s.%fZ') AS finished_at_utc,
       r.mysql_version,
       f.relative_path AS source_file_relpath, f.sha256 AS source_file_sha256, f.size_bytes AS source_file_bytes,
       r.rows_parsed, r.rows_loaded, r.rows_rejected,
       CAST(r.validation_summary AS CHAR) AS validation_summary
FROM ingest_runs r
LEFT JOIN ingest_run_files f ON f.ingest_run_id = r.ingest_run_id;

-- grasp_configurations_export.csv — 16 columns, one row per BODex grasp and stage.
-- Header only for Dex-Net teams.
CREATE OR REPLACE VIEW v_export_grasp_configurations AS
SELECT ds.dataset_code AS source_name, ds.source_version, o.source_object_id, g.source_grasp_id, g.gripper_id,
       c.stage, c.root_tx, c.root_ty, c.root_tz, c.root_qw, c.root_qx, c.root_qy, c.root_qz,
       CAST(c.joint_values AS CHAR) AS joint_values_json, g.source_file_relpath, c.ingest_run_id
FROM grasp_configurations c
JOIN grasps g           ON g.grasp_id = c.grasp_id
JOIN objects o          ON o.object_id = g.object_id
JOIN dataset_sources ds ON ds.dataset_code = o.dataset_code
ORDER BY o.source_object_id, g.source_grasp_id, FIELD(c.stage, 'pregrasp', 'grasp', 'squeeze');
