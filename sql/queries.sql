-- =====================================================================
-- queries.sql — Team 4 (Dex-Net 2.1): required queries A–H, then our own Q1–Q12.
-- Run:  mysql grasp_db < sql/queries.sql   (after build, import)
--
-- Rules followed everywhere:
--  * Grasp counts use COUNT(DISTINCT grasp_id) — metrics are long form.
--  * Aggregates stay WITHIN one named metric; metrics are never merged.
--  * dexnet21_supervisor_label = "planned by the Dex-Net 2.0 supervisor", NOT success.
--  * Planar grasps are never converted to 6-DoF.
-- =====================================================================
USE grasp_db;

-- ---------------------------------------------------------------------
-- A. Distinct objects and grasps by dataset
-- ---------------------------------------------------------------------
SELECT ds.dataset_code,
       COUNT(DISTINCT o.object_id) AS n_objects,
       COUNT(DISTINCT g.grasp_id)  AS n_grasps
FROM dataset_sources ds
LEFT JOIN objects o ON o.dataset_code = ds.dataset_code
LEFT JOIN grasps g  ON g.object_id = o.object_id
GROUP BY ds.dataset_code
ORDER BY ds.dataset_code;

-- ---------------------------------------------------------------------
-- B. Join dataset, object, gripper and grasp (first 20 rows)
-- ---------------------------------------------------------------------
SELECT ds.dataset_name, o.source_object_id, gr.gripper_id, gr.gripper_type,
       g.source_grasp_id, g.pose_representation, g.source_variant AS subset
FROM grasps g
JOIN objects o          ON o.object_id = g.object_id
JOIN dataset_sources ds ON ds.dataset_code = o.dataset_code
JOIN grippers gr        ON gr.gripper_id = g.gripper_id
ORDER BY o.source_object_id, g.source_grasp_id
LIMIT 20;

-- ---------------------------------------------------------------------
-- C. All candidates for one object, with its mesh path (contract §6: for Dex-Net the mesh
--    database isn't distributed, so the path is flagged 'missing'), planar pose, pile and depth
--    observation. @obj = the first object in allocation/team_4.csv (the spot-check
--    object in docs/QUERY_RESULTS.md); set it to any key in the allocation.
-- ---------------------------------------------------------------------
SET @obj = '1053d2629557ac822187df09898670a9';
SELECT g.source_grasp_id, p.center_row_px, p.center_col_px, p.depth_m, p.axis_angle_rad,
       p.approach_angle_rad, p.width_px, sc.source_scene_id,
       ob.source_observation_ref, ob.depth_relpath AS depth_image_file, ob.tensor_row_index AS depth_image_row,
       m.relative_path AS mesh_path, m.access_status AS mesh_access_status
FROM objects o
LEFT JOIN asset_files m   ON m.object_id = o.object_id AND m.asset_kind = 'mesh'
JOIN grasps g             ON g.object_id = o.object_id
JOIN grasp_planar_poses p ON p.grasp_id = g.grasp_id
JOIN observations ob      ON ob.observation_id = g.observation_id
JOIN scenes sc            ON sc.scene_id = ob.scene_id
WHERE o.dataset_code = 'dexnet21' AND o.source_object_id = @obj
ORDER BY g.source_grasp_id;

-- ---------------------------------------------------------------------
-- D. Aggregate within ONE named metric (robust epsilon), per subset
-- ---------------------------------------------------------------------
SELECT md.metric_name, md.preferred_direction,
       g.source_variant              AS subset,
       COUNT(DISTINCT gm.grasp_id)   AS n_grasps,
       MIN(gm.value_numeric)         AS min_value,
       AVG(gm.value_numeric)         AS mean_value,
       MAX(gm.value_numeric)         AS max_value
FROM grasp_metrics gm
JOIN metric_definitions md USING (metric_id)
JOIN grasps g              USING (grasp_id)
WHERE md.metric_name = 'dexnet21_robust_epsilon'
  AND gm.value_state = 'present'
GROUP BY md.metric_name, md.preferred_direction, g.source_variant
ORDER BY subset;

-- ---------------------------------------------------------------------
-- E. Missing units / frames / properties
-- ---------------------------------------------------------------------
-- E1. property rows whose value or unit is missing, by reason
SELECT p.property_name, p.value_state, p.unit_status, COUNT(*) AS n_rows,
       COUNT(DISTINCT p.object_id) AS n_objects
FROM object_physical_properties p
GROUP BY p.property_name, p.value_state, p.unit_status
ORDER BY p.property_name;

-- E2. objects missing any of the 3 required property rows (should be 0 rows)
SELECT o.source_object_id, COUNT(p.property_name) AS n_property_rows
FROM objects o
LEFT JOIN object_physical_properties p ON p.object_id = o.object_id
GROUP BY o.source_object_id
HAVING n_property_rows <> 3;

-- E3. metrics whose unit is not documented ('not stated in source' / 'unknown' as the contract records them)
SELECT metric_name, unit, preferred_direction FROM metric_definitions
WHERE dataset_code = 'dexnet21' AND unit IN ('not stated in source', 'unknown');

-- E4. grasp poses whose frame or unit is 'unknown' (contract marker), by dataset.
--     Expected for Team 4: 0 rows. Dex-Net poses record gripper -> depth_image in px
--     (docs/decisions.md #2); the depth and angle units are named in pose_params_json keys.
SELECT g.dataset_code, g.pose_from_frame, g.pose_to_frame, g.translation_unit, COUNT(*) AS n_grasps
FROM grasps g
WHERE 'unknown' IN (g.pose_from_frame, g.pose_to_frame, g.translation_unit)
GROUP BY g.dataset_code, g.pose_from_frame, g.pose_to_frame, g.translation_unit;

-- E5. observations whose camera pose frame is undocumented (the README doesn't define the
--     7-value camera_poses order), plus objects whose mesh asset is missing.
--     Expected for Team 4: 76,918 observations and 729 objects (both documented in docs/data_quality.md).
SELECT 'observations: camera_pose frame undocumented' AS gap, COUNT(*) AS n
FROM observations WHERE camera_pose_json IS NOT NULL
UNION ALL
SELECT 'objects: mesh asset missing', COUNT(DISTINCT a.object_id)
FROM asset_files a WHERE a.asset_kind = 'mesh' AND a.access_status IN ('missing', 'not_downloaded');

-- ---------------------------------------------------------------------
-- F. Duplicate keys; missing ingest lineage; (BODex != 3 stages: contract check, 0 for Dex-Net)
-- ---------------------------------------------------------------------
-- F1. duplicate contract natural keys (dataset_code, source_grasp_id). Expected: 0 rows
--     (UNIQUE uq_gr_nk also enforces it).
SELECT g.dataset_code, g.source_grasp_id, COUNT(*) AS n
FROM grasps g
GROUP BY g.dataset_code, g.source_grasp_id
HAVING n > 1;

-- F2. rows in every data table whose ingest_run_id points nowhere. Expected: 12 rows, all n_orphans = 0.
SELECT 'objects' AS tbl, COUNT(*) AS n_orphans FROM objects x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'team_allocation', COUNT(*) FROM team_allocation x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'split_assignments', COUNT(*) FROM split_assignments x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'object_physical_properties', COUNT(*) FROM object_physical_properties x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'scenes', COUNT(*) FROM scenes x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'scene_objects', COUNT(*) FROM scene_objects x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'observations', COUNT(*) FROM observations x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'grasps', COUNT(*) FROM grasps x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'grasp_planar_poses', COUNT(*) FROM grasp_planar_poses x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'grasp_metrics', COUNT(*) FROM grasp_metrics x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'grasp_validity_flags', COUNT(*) FROM grasp_validity_flags x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL
UNION ALL SELECT 'asset_files', COUNT(*) FROM asset_files x
  LEFT JOIN ingest_runs r USING (ingest_run_id) WHERE r.ingest_run_id IS NULL;

-- F2b. grasp source files that no ingest run recorded with a SHA-256. Expected: 0.
SELECT COUNT(DISTINCT g.source_file_relpath) AS unrecorded_source_files
FROM grasps g
WHERE NOT EXISTS (SELECT 1 FROM ingest_run_files f WHERE f.relative_path = g.source_file_relpath);

-- F3. BODex grasps without exactly 3 stages (contract check; 0 for Dex-Net)
SELECT COUNT(*) AS bodex_grasps_without_3_stages FROM (
  SELECT g.grasp_id FROM grasps g JOIN objects o USING (object_id)
  LEFT JOIN grasp_configurations c USING (grasp_id)
  WHERE o.dataset_code = 'bodex' GROUP BY g.grasp_id HAVING COUNT(c.stage) <> 3) d;

-- ---------------------------------------------------------------------
-- G. Validity outcomes per check code
-- ---------------------------------------------------------------------
SELECT vc.check_code,
       COUNT(f.grasp_id)  AS n_checked,
       SUM(f.passed)      AS n_passed,
       SUM(NOT f.passed)  AS n_failed
FROM validity_checks vc
LEFT JOIN grasp_validity_flags f ON f.check_code = vc.check_code
WHERE vc.dataset_code = 'dexnet21' OR vc.dataset_code IS NULL
GROUP BY vc.check_code
ORDER BY vc.check_code;

-- ---------------------------------------------------------------------
-- H. Produce the six exports (etl/export.py runs these and writes CSVs)
-- ---------------------------------------------------------------------
SELECT * FROM v_export_manifest;
SELECT * FROM v_export_object_properties;
SELECT * FROM v_export_scene_links;
SELECT * FROM v_export_grasp_validity;
SELECT * FROM v_export_ingest_runs;
SELECT * FROM v_export_grasp_configurations;   -- header only for Dex-Net

-- =====================================================================
-- Our own substantive queries
-- =====================================================================

-- Q1. Proof of 100% load: allocated vs loaded datapoints per split.
SELECT split, COUNT(*) AS objects, SUM(allocated_datapoints) AS allocated,
       SUM(loaded_datapoints) AS loaded, SUM(fully_loaded) AS objects_fully_loaded
FROM v_object_coverage
GROUP BY split
ORDER BY FIELD(split, 'train', 'val', 'test');

-- Q2. Datapoints per subset x course split (pivot).
SELECT g.source_variant AS subset,
       COUNT(DISTINCT CASE WHEN sa.split = 'train' THEN g.grasp_id END) AS train,
       COUNT(DISTINCT CASE WHEN sa.split = 'val'   THEN g.grasp_id END) AS val,
       COUNT(DISTINCT CASE WHEN sa.split = 'test'  THEN g.grasp_id END) AS test
FROM grasps g
JOIN split_assignments sa ON sa.object_id = g.object_id
GROUP BY g.source_variant
ORDER BY subset;

-- Q3. Share of grasps PLANNED BY THE SUPERVISOR per subset (one metric only).
--     As epsilon grows, more grasps are random, so this share should fall.
SELECT g.source_variant AS subset,
       COUNT(*) AS n_grasps,
       SUM(gm.value_numeric = 1) AS n_supervisor_planned,
       ROUND(100 * AVG(gm.value_numeric = 1), 2) AS pct_supervisor_planned
FROM grasp_metrics gm
JOIN metric_definitions md USING (metric_id)
JOIN grasps g USING (grasp_id)
WHERE md.metric_name = 'dexnet21_supervisor_label'
GROUP BY g.source_variant
ORDER BY subset;

-- Q4. Robust-epsilon deciles across all our grasps (window function, one metric).
SELECT decile, COUNT(*) AS n, MIN(v) AS from_value, MAX(v) AS to_value
FROM (
  SELECT gm.value_numeric AS v, NTILE(10) OVER (ORDER BY gm.value_numeric) AS decile
  FROM grasp_metrics gm JOIN metric_definitions md USING (metric_id)
  WHERE md.metric_name = 'dexnet21_robust_epsilon'
) t
GROUP BY decile ORDER BY decile;

-- Q5. Top 10 objects per course split by MEAN robust epsilon (objects with 50+ datapoints).
SELECT * FROM (
  SELECT sa.split, o.source_object_id, COUNT(*) AS n,
         AVG(gm.value_numeric) AS mean_robust_epsilon,
         RANK() OVER (PARTITION BY sa.split ORDER BY AVG(gm.value_numeric) DESC) AS rnk
  FROM grasp_metrics gm
  JOIN metric_definitions md USING (metric_id)
  JOIN grasps g USING (grasp_id)
  JOIN objects o USING (object_id)
  JOIN split_assignments sa USING (object_id)
  WHERE md.metric_name = 'dexnet21_robust_epsilon'
  GROUP BY sa.split, o.source_object_id
  HAVING n >= 50
) r WHERE rnk <= 10
ORDER BY FIELD(split, 'train', 'val', 'test'), rnk;

-- Q6. Piles that contain the most of OUR objects (scene links).
SELECT s.source_scene_id, s.source_subset, COUNT(DISTINCT so.object_id) AS our_objects_in_pile,
       COUNT(DISTINCT g.grasp_id) AS our_datapoints_in_pile
FROM scenes s
JOIN scene_objects so ON so.scene_id = s.scene_id
JOIN observations ob  ON ob.scene_id = s.scene_id
JOIN grasps g         ON g.observation_id = ob.observation_id
GROUP BY s.scene_id, s.source_scene_id, s.source_subset
ORDER BY our_objects_in_pile DESC, our_datapoints_in_pile DESC
LIMIT 15;

-- Q7. Objects that appear in the most piles, per subset.
SELECT o.source_object_id, s.source_subset, COUNT(DISTINCT so.scene_id) AS n_piles
FROM scene_objects so
JOIN scenes s  ON s.scene_id = so.scene_id
JOIN objects o ON o.object_id = so.object_id
GROUP BY o.source_object_id, s.source_subset
ORDER BY n_piles DESC
LIMIT 15;

-- Q8. DATA-QUALITY: does the supervisor label equal "robust epsilon >= 0.002"?
--     (README suggests thresholding; this compares two metrics side by side,
--     it does not merge them into a score.)
SELECT CAST(l.value_numeric AS UNSIGNED) AS supervisor_label,
       (e.value_numeric >= 0.002)        AS robust_eps_ge_0_002,
       COUNT(*) AS n_grasps
FROM grasp_metrics l
JOIN metric_definitions dl ON dl.metric_id = l.metric_id AND dl.metric_name = 'dexnet21_supervisor_label'
JOIN grasp_metrics e       ON e.grasp_id = l.grasp_id
JOIN metric_definitions de ON de.metric_id = e.metric_id AND de.metric_name = 'dexnet21_robust_epsilon'
GROUP BY 1, 2 ORDER BY 1, 2;

-- Q9. DATA-QUALITY: how often is the undocumented collision metric identical to robust epsilon?
SELECT g.source_variant AS subset,
       SUM(c.value_numeric = e.value_numeric)  AS identical,
       SUM(c.value_numeric <> e.value_numeric) AS different
FROM grasp_metrics c
JOIN metric_definitions dc ON dc.metric_id = c.metric_id AND dc.metric_name = 'dexnet21_grasp_collision_metrics'
JOIN grasp_metrics e       ON e.grasp_id = c.grasp_id
JOIN metric_definitions de ON de.metric_id = e.metric_id AND de.metric_name = 'dexnet21_robust_epsilon'
JOIN grasps g ON g.grasp_id = c.grasp_id
GROUP BY g.source_variant ORDER BY subset;

-- Q10. Planar parameter ranges per subset (units as the source states them).
SELECT g.source_variant AS subset,
       MIN(p.depth_m) AS min_depth_m, MAX(p.depth_m) AS max_depth_m,
       MIN(p.width_px) AS min_width_px, MAX(p.width_px) AS max_width_px,
       MIN(p.axis_angle_rad) AS min_axis_rad, MAX(p.axis_angle_rad) AS max_axis_rad
FROM grasp_planar_poses p JOIN grasps g USING (grasp_id)
GROUP BY g.source_variant ORDER BY subset;

-- Q11. Full lineage of one grasp: object -> datapoint -> files + checksums -> ingest run.
--      Traces the first grasp of the spot-check object @obj (set in query C).
SET @gk = (SELECT g.source_grasp_id FROM grasps g JOIN objects o ON o.object_id = g.object_id
           WHERE o.dataset_code = 'dexnet21' AND o.source_object_id = @obj
           ORDER BY g.source_grasp_id LIMIT 1);
SELECT o.source_object_id, g.source_grasp_id, g.source_file_relpath, g.source_row_index,
       f.sha256 AS hand_poses_sha256, ob.depth_relpath AS depth_image_file,
       r.ingest_run_id, r.script_name, r.script_version, r.started_at_utc, r.mysql_version
FROM grasps g
JOIN objects o       ON o.object_id = g.object_id
JOIN observations ob ON ob.observation_id = g.observation_id
JOIN ingest_runs r   ON r.ingest_run_id = g.ingest_run_id
LEFT JOIN ingest_run_files f ON f.ingest_run_id = r.ingest_run_id AND f.relative_path = g.source_file_relpath
WHERE g.source_grasp_id = @gk;

-- Q12. Ingest history: per run, files read and datapoints parsed/loaded/rejected.
SELECT r.ingest_run_id, r.started_at_utc, r.status, r.script_version,
       COUNT(f.relative_path) AS n_files, r.rows_parsed, r.rows_loaded, r.rows_rejected,
       (SELECT COUNT(*) FROM grasps g WHERE g.ingest_run_id = r.ingest_run_id) AS grasps_first_loaded_by_run
FROM ingest_runs r
LEFT JOIN ingest_run_files f USING (ingest_run_id)
GROUP BY r.ingest_run_id
ORDER BY r.started_at_utc;
