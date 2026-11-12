-- =====================================================================
-- views.sql — analysis views plus one view per research export.
-- Export views expose ONLY natural keys, contract codes and ingest UUIDs
-- (never surrogate AUTO_INCREMENT ids).
--
-- TODO(templates): the export column lists below are DRAFTS sized to the
-- lecture's counts (25/14/9/10/13/16). etl/export.py takes the header
-- from templates/<file>.csv when present and fails if a view lacks a
-- template column, so rename columns here to match the templates.
-- =====================================================================
USE grasp_db;

-- ---------------- analysis views (our own) ----------------

-- One row per grasp with every natural key a researcher needs.
CREATE OR REPLACE VIEW v_grasp_overview AS
SELECT o.dataset_code,
       o.source_object_id,
       g.source_grasp_id,
       CONCAT(o.dataset_code, '/', o.source_object_id, '/', g.source_grasp_id) AS global_grasp_key,
       g.gripper_id,
       g.pose_representation,
       g.source_variant          AS source_subset,
       g.source_file_relpath,
       g.source_row_index,
       sc.source_scene_id,
       ob.source_observation_id,
       sa.split,
       sa.split_origin,
       g.ingest_run_id
FROM grasps g
JOIN objects o              ON o.object_id = g.object_id
JOIN split_assignments sa   ON sa.object_id = o.object_id
LEFT JOIN observations ob   ON ob.observation_id = g.observation_id
LEFT JOIN scenes sc         ON sc.scene_id = ob.scene_id;

-- One row per Dex-Net grasp: planar parameters plus each metric in its OWN
-- named column. Metrics are shown side by side, never combined into a score.
CREATE OR REPLACE VIEW v_dexnet_grasp_detail AS
SELECT v.global_grasp_key, v.source_object_id, v.source_grasp_id, v.source_subset, v.split,
       v.source_scene_id,
       p.center_row_px, p.center_col_px, p.depth_m, p.axis_angle_rad, p.approach_angle_rad, p.width_px,
       MAX(CASE WHEN md.metric_name = 'dexnet21_robust_epsilon'         THEN gm.value_numeric END) AS dexnet21_robust_epsilon,
       MAX(CASE WHEN md.metric_name = 'dexnet21_supervisor_label'       THEN gm.value_numeric END) AS dexnet21_supervisor_label,
       MAX(CASE WHEN md.metric_name = 'dexnet21_grasp_collision_metric' THEN gm.value_numeric END) AS dexnet21_grasp_collision_metric
FROM v_grasp_overview v
JOIN objects o            ON o.dataset_code = v.dataset_code AND o.source_object_id = v.source_object_id
JOIN grasps g             ON g.object_id = o.object_id AND g.source_grasp_id = v.source_grasp_id
JOIN grasp_planar_poses p ON p.grasp_id = g.grasp_id
JOIN grasp_metrics gm     ON gm.grasp_id = g.grasp_id
JOIN metric_definitions md ON md.metric_id = gm.metric_id
WHERE v.dataset_code = 'dexnet21'
GROUP BY v.global_grasp_key, v.source_object_id, v.source_grasp_id, v.source_subset, v.split, v.source_scene_id,
         p.center_row_px, p.center_col_px, p.depth_m, p.axis_angle_rad, p.approach_angle_rad, p.width_px;

-- Per-object coverage: loaded vs allocated datapoints, per-subset counts, piles.
CREATE OR REPLACE VIEW v_object_coverage AS
SELECT o.source_object_id,
       sa.split,
       ta.est_datapoints                                       AS allocated_datapoints,
       COUNT(g.grasp_id)                                        AS loaded_datapoints,
       SUM(g.source_variant = 'eps_10')                         AS n_eps_10,
       SUM(g.source_variant = 'eps_50')                         AS n_eps_50,
       SUM(g.source_variant = 'eps_90')                         AS n_eps_90,
       COUNT(DISTINCT ob.scene_id)                              AS n_piles,
       COUNT(g.grasp_id) = ta.est_datapoints                    AS fully_loaded
FROM objects o
JOIN team_allocation ta   ON ta.object_id = o.object_id
JOIN split_assignments sa ON sa.object_id = o.object_id
LEFT JOIN grasps g        ON g.object_id = o.object_id
LEFT JOIN observations ob ON ob.observation_id = g.observation_id
GROUP BY o.source_object_id, sa.split, ta.est_datapoints;

-- ---------------- export views (contract files) ----------------

-- export_manifest.csv — one row per grasp and metric (long form). 25 cols.
CREATE OR REPLACE VIEW v_export_manifest AS
SELECT o.dataset_code,
       o.source_object_id,
       g.source_grasp_id,
       CONCAT(o.dataset_code, '/', o.source_object_id, '/', g.source_grasp_id) AS global_grasp_key,
       g.gripper_id,
       g.pose_representation,
       g.source_variant  AS source_subset,
       g.source_file_relpath,
       g.source_row_index,
       sc.source_scene_id,
       ob.source_observation_id,
       md.metric_name,
       gm.value_numeric AS metric_value,
       gm.value_state,
       md.unit          AS metric_unit,
       md.direction     AS metric_direction,
       md.invalid_sentinel,
       md.protocol_code,
       sa.split,
       sa.split_origin,
       sa.source_official_split,
       (SELECT COUNT(*) FROM grasp_validity_flags f WHERE f.grasp_id = g.grasp_id AND NOT f.passed) AS n_validity_failed,
       gm.ingest_run_id,
       (SELECT f.sha256 FROM ingest_run_files f WHERE f.relative_path = g.source_file_relpath
         ORDER BY f.ingest_run_id LIMIT 1) AS source_file_sha256,
       '1.1'     AS contract_version
FROM grasp_metrics gm
JOIN metric_definitions md ON md.metric_id = gm.metric_id
JOIN grasps g              ON g.grasp_id = gm.grasp_id
JOIN objects o             ON o.object_id = g.object_id
JOIN split_assignments sa  ON sa.object_id = o.object_id
LEFT JOIN observations ob  ON ob.observation_id = g.observation_id
LEFT JOIN scenes sc        ON sc.scene_id = ob.scene_id;

-- object_properties_export.csv — one row per object, variant, property. 14 cols.
CREATE OR REPLACE VIEW v_export_object_properties AS
SELECT o.dataset_code, o.source_object_id, p.source_variant, p.property_name,
       p.value_numeric, p.unit, p.unit_status, p.value_state, p.source_field,
       sa.split, sa.split_origin, sa.source_official_split,
       p.ingest_run_id, '1.1' AS contract_version
FROM object_physical_properties p
JOIN objects o            ON o.object_id = p.object_id
JOIN split_assignments sa ON sa.object_id = o.object_id;

-- scene_links_export.csv — one row per object in a scene/pile. 9 cols.
CREATE OR REPLACE VIEW v_export_scene_links AS
SELECT s.dataset_code, s.source_scene_id, s.scene_kind, s.source_subset, s.source_pile_id,
       o.source_object_id,
       (SELECT COUNT(*) FROM grasps g JOIN observations ob ON ob.observation_id = g.observation_id
         WHERE ob.scene_id = s.scene_id AND g.object_id = o.object_id) AS n_datapoints,
       so.ingest_run_id, '1.1' AS contract_version
FROM scene_objects so
JOIN scenes s  ON s.scene_id = so.scene_id
JOIN objects o ON o.object_id = so.object_id;

-- grasp_validity_export.csv — one row per grasp and check. 10 cols.
CREATE OR REPLACE VIEW v_export_grasp_validity AS
SELECT o.dataset_code, o.source_object_id, g.source_grasp_id,
       CONCAT(o.dataset_code, '/', o.source_object_id, '/', g.source_grasp_id) AS global_grasp_key,
       f.check_code, IF(f.passed, 'true', 'false') AS passed, f.detail,
       sc.source_scene_id, f.ingest_run_id, '1.1' AS contract_version
FROM grasp_validity_flags f
JOIN grasps g  ON g.grasp_id = f.grasp_id
JOIN objects o ON o.object_id = g.object_id
LEFT JOIN observations ob ON ob.observation_id = g.observation_id
LEFT JOIN scenes sc       ON sc.scene_id = ob.scene_id;

-- ingest_runs_export.csv — one row per ingest run and source file. 13 cols.
CREATE OR REPLACE VIEW v_export_ingest_runs AS
SELECT r.ingest_run_id, r.script_name, r.script_version,
       DATE_FORMAT(r.started_at_utc,  '%Y-%m-%dT%H:%i:%s.%fZ') AS started_at_utc,
       DATE_FORMAT(r.finished_at_utc, '%Y-%m-%dT%H:%i:%s.%fZ') AS finished_at_utc,
       r.mysql_version, r.status,
       r.rows_parsed AS run_rows_parsed, r.rows_loaded AS run_rows_loaded, r.rows_rejected AS run_rows_rejected,
       f.relative_path AS file_relative_path, f.sha256 AS file_sha256, f.size_bytes AS file_size_bytes
FROM ingest_runs r
LEFT JOIN ingest_run_files f ON f.ingest_run_id = r.ingest_run_id;

-- grasp_configurations_export.csv — one row per BODex grasp and stage. 16 cols.
-- Dex-Net has no hand configurations, so this file is header-only for Team 4.
CREATE OR REPLACE VIEW v_export_grasp_configurations AS
SELECT o.dataset_code, o.source_object_id, g.source_grasp_id,
       CONCAT(o.dataset_code, '/', o.source_object_id, '/', g.source_grasp_id) AS global_grasp_key,
       hm.hand_model_id, c.stage, c.stage_order,
       c.root_x, c.root_y, c.root_z, c.quat_w, c.quat_x, c.quat_y, c.quat_z,
       c.joint_values AS joint_values_json, c.ingest_run_id
FROM grasp_configurations c
JOIN grasps g       ON g.grasp_id = c.grasp_id
JOIN objects o      ON o.object_id = g.object_id
JOIN hand_models hm ON hm.gripper_id = g.gripper_id;
