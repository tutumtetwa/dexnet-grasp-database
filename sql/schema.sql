-- =====================================================================
-- CS 430 Multi-Source Robotic Grasping Database — Team 4 (Dex-Net 2.1)
-- schema.sql — MySQL 8.0.16+ (CHECK constraints are enforced)
--
-- 20 logical tables from shared contract v1.1:
--   Reference (7): dataset_sources, grippers, hand_models, hand_joints,
--                  metric_definitions, simulation_protocols, validity_checks
--   Data (13):     objects, object_physical_properties, asset_files, grasps,
--                  grasp_configurations, grasp_metrics, grasp_validity_flags,
--                  scenes, scene_objects, observations, split_assignments,
--                  ingest_runs, ingest_run_files
--
-- Surrogate AUTO_INCREMENT ids are INTERNAL ONLY. Every export uses
-- natural keys (dataset_code + source ids) and ingest UUIDs.
-- Controlled values are lowercase and case-sensitive (utf8mb4_bin).
--
-- TODO(contract v1.1): diff every column below against the contract and
-- rename to match exactly before Dec 1.
-- =====================================================================

DROP DATABASE IF EXISTS grasp_db;
CREATE DATABASE grasp_db CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE grasp_db;

-- ---------------------------------------------------------------------
-- Provenance (created first: every data table references ingest_runs)
-- ---------------------------------------------------------------------
CREATE TABLE ingest_runs (
    ingest_run_id       CHAR(36)      NOT NULL,   -- UUIDv4, lowercase
    script_name         VARCHAR(128)  NOT NULL,
    script_version      VARCHAR(64)   NOT NULL,   -- git commit / tag
    started_at_utc      DATETIME(6)   NOT NULL,
    finished_at_utc     DATETIME(6)   NULL,
    mysql_version       VARCHAR(64)   NOT NULL,
    status              VARCHAR(16)   NOT NULL,
    rows_parsed         BIGINT        NOT NULL DEFAULT 0,
    rows_loaded         BIGINT        NOT NULL DEFAULT 0,
    rows_rejected       BIGINT        NOT NULL DEFAULT 0,
    validation_summary  JSON          NULL,
    PRIMARY KEY (ingest_run_id),
    CONSTRAINT ck_run_uuid   CHECK (REGEXP_LIKE(ingest_run_id,
        '^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$', 'c')),
    CONSTRAINT ck_run_status CHECK (status IN ('running','succeeded','failed')),
    CONSTRAINT ck_run_counts CHECK (rows_parsed >= 0 AND rows_loaded >= 0 AND rows_rejected >= 0)
) ENGINE=InnoDB;

CREATE TABLE ingest_run_files (
    ingest_run_id   CHAR(36)      NOT NULL,
    relative_path   VARCHAR(512)  NOT NULL,
    sha256          CHAR(64)      NOT NULL,
    size_bytes      BIGINT        NOT NULL,
    rows_parsed     BIGINT        NOT NULL DEFAULT 0,
    rows_loaded     BIGINT        NOT NULL DEFAULT 0,
    rows_rejected   BIGINT        NOT NULL DEFAULT 0,
    reject_reason   VARCHAR(512)  NULL,
    PRIMARY KEY (ingest_run_id, relative_path),
    KEY ix_irf_rel (relative_path),
    CONSTRAINT fk_irf_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_irf_sha  CHECK (REGEXP_LIKE(sha256, '^[0-9a-f]{64}$', 'c')),
    CONSTRAINT ck_irf_rel  CHECK (relative_path NOT LIKE '/%' AND relative_path NOT LIKE '%:\\\\%'
                                  AND relative_path NOT LIKE '%..%'),
    CONSTRAINT ck_irf_size CHECK (size_bytes >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Reference tables (fixed seed rows; see seed_reference.sql)
-- ---------------------------------------------------------------------
CREATE TABLE dataset_sources (
    dataset_code    VARCHAR(16)   NOT NULL,
    dataset_name    VARCHAR(128)  NOT NULL,
    source_version  VARCHAR(64)   NULL,
    homepage_url    VARCHAR(512)  NULL,
    citation        VARCHAR(1024) NULL,
    licence_note    VARCHAR(512)  NULL,
    PRIMARY KEY (dataset_code),
    CONSTRAINT ck_ds_code CHECK (dataset_code IN ('acronym','dexnet21','bodex'))
) ENGINE=InnoDB;

CREATE TABLE grippers (
    gripper_id      VARCHAR(32)   NOT NULL,
    dataset_code    VARCHAR(16)   NOT NULL,
    gripper_kind    VARCHAR(16)   NOT NULL,
    display_name    VARCHAR(128)  NOT NULL,
    PRIMARY KEY (gripper_id),
    CONSTRAINT fk_gr_ds FOREIGN KEY (dataset_code) REFERENCES dataset_sources (dataset_code),
    CONSTRAINT ck_gr_kind CHECK (gripper_kind IN ('parallel_jaw','dexterous_hand'))
) ENGINE=InnoDB;

-- 1:1 with a dexterous-hand gripper. Frame/unit/quaternion order live
-- here (they depend on the hand model, not on any single grasp row).
CREATE TABLE hand_models (
    hand_model_id         VARCHAR(32)  NOT NULL,
    gripper_id            VARCHAR(32)  NOT NULL,
    hand_short_name       VARCHAR(16)  NOT NULL,   -- token used in source ids/paths
    joint_count           SMALLINT     NOT NULL,
    qpos_width            SMALLINT     NOT NULL,
    root_position_unit    VARCHAR(8)   NOT NULL,
    root_reference_frame  VARCHAR(32)  NOT NULL,
    quaternion_order      VARCHAR(8)   NOT NULL,
    joint_angle_unit      VARCHAR(8)   NOT NULL,
    PRIMARY KEY (hand_model_id),
    UNIQUE KEY uq_hm_gripper (gripper_id),
    UNIQUE KEY uq_hm_short (hand_short_name),
    CONSTRAINT fk_hm_gr FOREIGN KEY (gripper_id) REFERENCES grippers (gripper_id),
    CONSTRAINT ck_hm_width CHECK (qpos_width = joint_count + 7),
    CONSTRAINT ck_hm_quat  CHECK (quaternion_order IN ('wxyz','xyzw'))
) ENGINE=InnoDB;

-- One row per joint, in qpos order. Seeded from the official MJCF files
-- by etl/seed_hand_joints.py (limits are never typed in by hand).
CREATE TABLE hand_joints (
    hand_model_id     VARCHAR(32)   NOT NULL,
    joint_index       SMALLINT      NOT NULL,    -- 0-based, qpos column = 7 + joint_index
    joint_name        VARCHAR(64)   NOT NULL,
    lower_limit_rad   DOUBLE        NULL,
    upper_limit_rad   DOUBLE        NULL,
    limit_source      VARCHAR(512)  NOT NULL,    -- relative MJCF path
    limit_source_sha256 CHAR(64)    NOT NULL,
    PRIMARY KEY (hand_model_id, joint_index),
    UNIQUE KEY uq_hj_name (hand_model_id, joint_name),
    CONSTRAINT fk_hj_hm FOREIGN KEY (hand_model_id) REFERENCES hand_models (hand_model_id),
    CONSTRAINT ck_hj_idx CHECK (joint_index >= 0),
    CONSTRAINT ck_hj_lim CHECK (lower_limit_rad IS NULL OR upper_limit_rad IS NULL
                                OR lower_limit_rad <= upper_limit_rad)
) ENGINE=InnoDB;

CREATE TABLE simulation_protocols (
    protocol_code   VARCHAR(64)   NOT NULL,
    dataset_code    VARCHAR(16)   NOT NULL,
    simulator       VARCHAR(64)   NOT NULL,
    description     VARCHAR(1024) NOT NULL,
    open_questions  VARCHAR(1024) NULL,
    PRIMARY KEY (protocol_code),
    CONSTRAINT fk_sp_ds FOREIGN KEY (dataset_code) REFERENCES dataset_sources (dataset_code)
) ENGINE=InnoDB;

CREATE TABLE metric_definitions (
    metric_id         INT           NOT NULL AUTO_INCREMENT,  -- internal only
    metric_name       VARCHAR(64)   NOT NULL,
    dataset_code      VARCHAR(16)   NOT NULL,
    protocol_code     VARCHAR(64)   NULL,
    value_type        VARCHAR(16)   NOT NULL,
    unit              VARCHAR(32)   NULL,
    direction         VARCHAR(24)   NOT NULL,
    invalid_sentinel  DOUBLE        NULL,
    description       VARCHAR(1024) NOT NULL,
    PRIMARY KEY (metric_id),
    UNIQUE KEY uq_md_name (metric_name),
    CONSTRAINT fk_md_ds FOREIGN KEY (dataset_code) REFERENCES dataset_sources (dataset_code),
    CONSTRAINT fk_md_sp FOREIGN KEY (protocol_code) REFERENCES simulation_protocols (protocol_code),
    CONSTRAINT ck_md_type CHECK (value_type IN ('binary','continuous')),
    CONSTRAINT ck_md_dir  CHECK (direction IN ('higher_is_better','lower_is_better','none')),
    -- metric names are namespaced by dataset so they can never be merged
    CONSTRAINT ck_md_ns   CHECK (metric_name LIKE CONCAT(dataset_code, '\\_%'))
) ENGINE=InnoDB;

CREATE TABLE validity_checks (
    check_code      VARCHAR(64)   NOT NULL,
    dataset_code    VARCHAR(16)   NULL,          -- NULL = applies to all datasets
    tolerance       DOUBLE        NULL,
    description     VARCHAR(1024) NOT NULL,
    PRIMARY KEY (check_code),
    CONSTRAINT fk_vc_ds FOREIGN KEY (dataset_code) REFERENCES dataset_sources (dataset_code)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Data tables
-- ---------------------------------------------------------------------
CREATE TABLE objects (
    object_id         BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    dataset_code      VARCHAR(16)   NOT NULL,
    source_object_id  VARCHAR(255)  NOT NULL,   -- BODex object code, verbatim
    ingest_run_id     CHAR(36)      NOT NULL,
    PRIMARY KEY (object_id),
    UNIQUE KEY uq_obj_nk (dataset_code, source_object_id),
    CONSTRAINT fk_obj_ds  FOREIGN KEY (dataset_code)  REFERENCES dataset_sources (dataset_code),
    CONSTRAINT fk_obj_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;

-- One row per (object, source variant, property) — even when the source
-- has no value. Never filled from defaults, averages or other datasets.
CREATE TABLE object_physical_properties (
    object_id       BIGINT        NOT NULL,
    source_variant  VARCHAR(64)   NOT NULL,   -- BODex: scale file stem, e.g. scale010
    property_name   VARCHAR(16)   NOT NULL,
    value_numeric   DOUBLE        NULL,
    unit            VARCHAR(32)   NULL,
    unit_status     VARCHAR(32)   NOT NULL,
    value_state     VARCHAR(32)   NOT NULL,
    source_field    VARCHAR(255)  NULL,
    ingest_run_id   CHAR(36)      NOT NULL,
    PRIMARY KEY (object_id, source_variant, property_name),
    CONSTRAINT fk_opp_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_opp_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_opp_prop  CHECK (property_name IN ('mass','density','friction')),
    CONSTRAINT ck_opp_state CHECK (value_state IN ('present','not_provided_by_source','set_by_protocol')),
    CONSTRAINT ck_opp_ustat CHECK (unit_status IN ('stated_in_source','not_stated_in_source','not_applicable')),
    CONSTRAINT ck_opp_null  CHECK ((value_state = 'present') = (value_numeric IS NOT NULL)),
    CONSTRAINT ck_opp_unit  CHECK (unit_status = 'stated_in_source' OR unit IS NULL)
) ENGINE=InnoDB;

CREATE TABLE asset_files (
    asset_file_id   BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    object_id       BIGINT        NOT NULL,
    asset_role      VARCHAR(32)   NOT NULL,
    relative_path   VARCHAR(512)  NOT NULL,   -- reference only; files are never redistributed
    sha256          CHAR(64)      NULL,
    size_bytes      BIGINT        NULL,
    ingest_run_id   CHAR(36)      NOT NULL,
    PRIMARY KEY (asset_file_id),
    UNIQUE KEY uq_af_nk (object_id, relative_path),
    CONSTRAINT fk_af_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_af_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_af_role CHECK (asset_role IN ('grasp_source','mesh','scene_config','depth_image')),
    CONSTRAINT ck_af_rel  CHECK (relative_path NOT LIKE '/%' AND relative_path NOT LIKE '%..%')
) ENGINE=InnoDB;

-- 1:1 with objects. Recorded exactly as assigned by the instructor.
CREATE TABLE split_assignments (
    object_id               BIGINT       NOT NULL,
    split                   VARCHAR(8)   NOT NULL,
    split_origin            VARCHAR(64)  NOT NULL,
    source_official_split   VARCHAR(8)   NULL,     -- BODex official train/test, unchanged
    ingest_run_id           CHAR(36)     NOT NULL,
    PRIMARY KEY (object_id),
    CONSTRAINT fk_sa_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_sa_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_sa_split CHECK (split IN ('train','val','test')),
    CONSTRAINT ck_sa_off   CHECK (source_official_split IS NULL OR source_official_split IN ('train','test'))
) ENGINE=InnoDB;

-- Dex-Net 2.1: one scene = one simulated pybullet heap (pile) within one
-- subset. source_scene_id = <subset>:pile:<pile_id> (pile ids restart per subset).
CREATE TABLE scenes (
    scene_id          BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    dataset_code      VARCHAR(16)   NOT NULL,
    source_scene_id   VARCHAR(255)  NOT NULL,
    scene_kind        VARCHAR(32)   NOT NULL,
    source_subset     VARCHAR(16)   NULL,      -- eps_10 | eps_50 | eps_90
    source_pile_id    INT           NULL,
    source_member_keys TEXT         NULL,      -- verbatim pile_id_mappings.json key (all objects in the heap, any team)
    ingest_run_id     CHAR(36)      NOT NULL,
    PRIMARY KEY (scene_id),
    UNIQUE KEY uq_sc_nk (dataset_code, source_scene_id),
    CONSTRAINT fk_sc_ds  FOREIGN KEY (dataset_code)  REFERENCES dataset_sources (dataset_code),
    CONSTRAINT fk_sc_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;

CREATE TABLE scene_objects (
    scene_id        BIGINT    NOT NULL,
    object_id       BIGINT    NOT NULL,
    ingest_run_id   CHAR(36)  NOT NULL,
    PRIMARY KEY (scene_id, object_id),
    CONSTRAINT fk_so_sc  FOREIGN KEY (scene_id)      REFERENCES scenes (scene_id),
    CONSTRAINT fk_so_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_so_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;

CREATE TABLE observations (
    observation_id          BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    scene_id                BIGINT        NOT NULL,
    source_observation_id   VARCHAR(255)  NOT NULL,   -- <subset>:<NNNNN>:<row>, same datapoint as the grasp
    modality                VARCHAR(32)   NOT NULL,
    relative_path           VARCHAR(512)  NULL,       -- depth_ims_tf_table_NNNNN.npz (referenced, never copied)
    source_row_index        INT           NULL,
    source_traj_id          INT           NULL,       -- traj_ids tensor, verbatim
    camera_intrinsics_json  VARCHAR(255)  NULL,       -- camera_intrs row, verbatim (4 values; semantics per source)
    camera_pose_json        VARCHAR(512)  NULL,       -- camera_poses row, verbatim (7 values; frame/order undocumented)
    ingest_run_id           CHAR(36)      NOT NULL,
    PRIMARY KEY (observation_id),
    UNIQUE KEY uq_obs_nk (scene_id, source_observation_id),
    KEY ix_obs_src (source_observation_id),
    CONSTRAINT fk_obs_sc  FOREIGN KEY (scene_id)      REFERENCES scenes (scene_id),
    CONSTRAINT fk_obs_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;

CREATE TABLE grasps (
    grasp_id              BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    object_id             BIGINT        NOT NULL,
    source_grasp_id       VARCHAR(255)  NOT NULL,  -- dexnet21: <subset>:<NNNNN>:<row>; bodex: <hand>:<variant>:<row>
    gripper_id            VARCHAR(32)   NOT NULL,
    pose_representation   VARCHAR(24)   NOT NULL,
    source_variant        VARCHAR(64)   NOT NULL,
    source_file_relpath   VARCHAR(512)  NOT NULL,
    source_row_index      INT           NOT NULL,
    source_scene_path     VARCHAR(512)  NULL,      -- BODex scene_path, verbatim
    observation_id        BIGINT        NULL,      -- Dex-Net only
    ingest_run_id         CHAR(36)      NOT NULL,
    PRIMARY KEY (grasp_id),
    UNIQUE KEY uq_gr_nk (object_id, source_grasp_id),
    KEY ix_gr_src (source_grasp_id),
    KEY ix_gr_gripper (gripper_id),
    KEY ix_gr_run (ingest_run_id),
    CONSTRAINT fk_g_obj FOREIGN KEY (object_id)      REFERENCES objects (object_id),
    CONSTRAINT fk_g_gr  FOREIGN KEY (gripper_id)     REFERENCES grippers (gripper_id),
    CONSTRAINT fk_g_obs FOREIGN KEY (observation_id) REFERENCES observations (observation_id),
    CONSTRAINT fk_g_run FOREIGN KEY (ingest_run_id)  REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_g_pose CHECK (pose_representation IN ('6dof_se3','planar_image','floating_hand_qpos')),
    CONSTRAINT ck_g_row  CHECK (source_row_index >= 0)
) ENGINE=InnoDB;

-- Dex-Net 2.1 planar image-space grasp (hand_poses row). One row per grasp.
-- Never converted to 6-DoF; units exactly as the source README states.
CREATE TABLE grasp_planar_poses (
    grasp_id            BIGINT   NOT NULL,
    center_row_px       DOUBLE   NOT NULL,   -- col 0
    center_col_px       DOUBLE   NOT NULL,   -- col 1
    depth_m             DOUBLE   NOT NULL,   -- col 2, metres from camera
    axis_angle_rad      DOUBLE   NOT NULL,   -- col 3, from image x-axis
    approach_angle_rad  DOUBLE   NOT NULL,   -- col 4, relative to optical axis
    width_px            DOUBLE   NOT NULL,   -- col 5, gripper width projected (5 cm YuMi)
    ingest_run_id       CHAR(36) NOT NULL,
    PRIMARY KEY (grasp_id),
    CONSTRAINT fk_gpp_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gpp_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;

-- The instructor's allocation row for each object (team_4.csv), kept so we can
-- prove 100% of the allocation loaded. est_datapoints is exact for Dex-Net.
CREATE TABLE team_allocation (
    object_id          BIGINT        NOT NULL,
    team               TINYINT       NOT NULL,
    unit_type          VARCHAR(32)   NOT NULL,
    est_datapoints     INT           NOT NULL,
    priority_rank      INT           NULL,
    tier               VARCHAR(16)   NOT NULL,
    source_file        VARCHAR(512)  NOT NULL,
    mesh_reference     VARCHAR(512)  NULL,
    category_note      VARCHAR(255)  NULL,
    note               VARCHAR(1024) NULL,
    ingest_run_id      CHAR(36)      NOT NULL,
    PRIMARY KEY (object_id),
    CONSTRAINT fk_ta_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_ta_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_ta_est CHECK (est_datapoints >= 0)
) ENGINE=InnoDB;

-- BODex: exactly 3 stages per grasp. One JSON array of joint angles per
-- stage, stored as the exact text written by Python's json.dumps (shortest
-- round-trip float repr) so no digit is ever rounded by the server.
CREATE TABLE grasp_configurations (
    grasp_id        BIGINT      NOT NULL,
    stage           VARCHAR(16) NOT NULL,
    stage_order     TINYINT     NOT NULL,
    root_x          DOUBLE      NOT NULL,
    root_y          DOUBLE      NOT NULL,
    root_z          DOUBLE      NOT NULL,
    quat_w          DOUBLE      NOT NULL,
    quat_x          DOUBLE      NOT NULL,
    quat_y          DOUBLE      NOT NULL,
    quat_z          DOUBLE      NOT NULL,
    joint_values    MEDIUMTEXT  NOT NULL,
    joint_count     SMALLINT    NOT NULL,
    ingest_run_id   CHAR(36)    NOT NULL,
    PRIMARY KEY (grasp_id, stage),
    UNIQUE KEY uq_gc_order (grasp_id, stage_order),
    CONSTRAINT fk_gc_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gc_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_gc_stage CHECK ((stage, stage_order) IN (('pregrasp',0),('grasp',1),('squeeze',2))),
    CONSTRAINT ck_gc_json  CHECK (JSON_VALID(joint_values) AND JSON_TYPE(CAST(joint_values AS JSON)) = 'ARRAY'
                                  AND JSON_LENGTH(joint_values) = joint_count)
) ENGINE=InnoDB;

-- Long form: one row per grasp and metric. Source values as written.
CREATE TABLE grasp_metrics (
    grasp_id        BIGINT      NOT NULL,
    metric_id       INT         NOT NULL,
    value_numeric   DOUBLE      NULL,
    value_state     VARCHAR(32) NOT NULL,
    ingest_run_id   CHAR(36)    NOT NULL,
    PRIMARY KEY (grasp_id, metric_id),
    KEY ix_gm_metric (metric_id),
    CONSTRAINT fk_gm_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gm_md  FOREIGN KEY (metric_id)     REFERENCES metric_definitions (metric_id),
    CONSTRAINT fk_gm_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_gm_state CHECK (value_state IN ('present','not_provided_by_source','invalid_sentinel')),
    CONSTRAINT ck_gm_null  CHECK ((value_state = 'not_provided_by_source') = (value_numeric IS NULL))
) ENGINE=InnoDB;

-- A failed flag never removes the grasp or rewrites its metric.
CREATE TABLE grasp_validity_flags (
    grasp_id        BIGINT        NOT NULL,
    check_code      VARCHAR(64)   NOT NULL,
    passed          BOOLEAN       NOT NULL,
    detail          VARCHAR(1024) NULL,
    ingest_run_id   CHAR(36)      NOT NULL,
    PRIMARY KEY (grasp_id, check_code),
    KEY ix_gvf_check (check_code, passed),
    CONSTRAINT fk_gvf_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gvf_vc  FOREIGN KEY (check_code)    REFERENCES validity_checks (check_code),
    CONSTRAINT fk_gvf_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;
