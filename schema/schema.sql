-- =====================================================================
-- CS 430 Multi-Source Robotic Grasping Database — Team 4 (Dex-Net 2.1)
-- schema.sql — MySQL 8.0.29+ / 8.4 (CHECK constraints and JSON enforced)
--
-- Implements the 20 logical tables of SHARED_DATABASE_CONTRACT v1.1
-- (Project Instructions §12) plus two team tables:
--   grasp_planar_poses  Dex-Net hand_poses as typed columns (1:1 with grasps)
--   team_allocation     the instructor's team_4.csv rows (proves 100% load)
--
-- Surrogate AUTO_INCREMENT ids are INTERNAL ONLY. Exports carry natural keys,
-- controlled values and ingest-run UUIDs. Controlled values are lowercase and
-- case-sensitive (utf8mb4_bin). Numeric source values are DOUBLE, never FLOAT.
-- =====================================================================

DROP DATABASE IF EXISTS grasp_db;
CREATE DATABASE grasp_db CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE grasp_db;

-- ---------------------------------------------------------------------
-- Provenance
-- ---------------------------------------------------------------------
CREATE TABLE ingest_runs (
    ingest_run_id       CHAR(36)      NOT NULL,   -- UUIDv4, lowercase
    script_name         VARCHAR(128)  NOT NULL,
    script_version      VARCHAR(64)   NOT NULL,   -- git commit hash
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
    reject_reason   VARCHAR(1024) NULL,
    PRIMARY KEY (ingest_run_id, relative_path),
    KEY ix_irf_rel (relative_path),
    CONSTRAINT fk_irf_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_irf_sha  CHECK (REGEXP_LIKE(sha256, '^[0-9a-f]{64}$', 'c')),
    CONSTRAINT ck_irf_rel  CHECK (relative_path NOT LIKE '/%' AND relative_path NOT LIKE '%..%'),
    CONSTRAINT ck_irf_size CHECK (size_bytes >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Reference tables (contract seed rows; see seed_reference_data.sql)
-- ---------------------------------------------------------------------
CREATE TABLE dataset_sources (
    dataset_code        VARCHAR(16)   NOT NULL,   -- = export source_name
    source_version      VARCHAR(64)   NOT NULL,   -- = export source_version
    dataset_name        VARCHAR(128)  NOT NULL,
    source_url          VARCHAR(512)  NULL,
    license_note        VARCHAR(1024) NULL,
    retrieval_snapshot  VARCHAR(255)  NULL,
    citation            VARCHAR(1024) NULL,
    PRIMARY KEY (dataset_code),
    CONSTRAINT ck_ds_code CHECK (dataset_code IN ('acronym','dexnet21','bodex'))
) ENGINE=InnoDB;

CREATE TABLE grippers (
    gripper_id      VARCHAR(32)   NOT NULL,
    dataset_code    VARCHAR(16)   NOT NULL,
    gripper_type    VARCHAR(16)   NOT NULL,
    source_evidence VARCHAR(512)  NOT NULL,
    PRIMARY KEY (gripper_id),
    CONSTRAINT fk_gr_ds FOREIGN KEY (dataset_code) REFERENCES dataset_sources (dataset_code),
    CONSTRAINT ck_gr_type CHECK (gripper_type IN ('parallel_jaw','dexterous_hand'))
) ENGINE=InnoDB;

-- One row per dexterous hand (contract §12.10). BODex only.
CREATE TABLE hand_models (
    gripper_id          VARCHAR(32)  NOT NULL,
    n_joints            SMALLINT     NOT NULL,
    config_width        SMALLINT     NOT NULL,
    root_layout         VARCHAR(32)  NOT NULL,
    translation_unit    VARCHAR(8)   NOT NULL,
    angle_unit          VARCHAR(8)   NOT NULL,
    quaternion_order    VARCHAR(8)   NOT NULL,
    model_file          VARCHAR(255) NOT NULL,   -- MJCF in DexGraspBench (contract §4.9)
    model_commit        VARCHAR(64)  NOT NULL,   -- DexGraspBench commit, full hash
    menagerie_commit    VARCHAR(64)  NULL,       -- MuJoCo Menagerie commit, where the contract names one
    synthesis_model_file VARCHAR(255) NULL,      -- URDF BODex used for synthesis (BODex commit 06b9a3c)
    notes               VARCHAR(512) NULL,
    PRIMARY KEY (gripper_id),
    CONSTRAINT fk_hm_gr    FOREIGN KEY (gripper_id) REFERENCES grippers (gripper_id),
    CONSTRAINT ck_hm_width CHECK (config_width = n_joints + 7),
    CONSTRAINT ck_hm_quat  CHECK (quaternion_order = 'wxyz')
) ENGINE=InnoDB;

CREATE TABLE hand_joints (
    gripper_id              VARCHAR(32)  NOT NULL,
    joint_index             SMALLINT     NOT NULL,   -- source column 7 + joint_index
    joint_name              VARCHAR(64)  NOT NULL,   -- MJCF name
    mjcf_lower_rad          DOUBLE       NULL,
    mjcf_upper_rad          DOUBLE       NULL,
    synthesis_joint_name    VARCHAR(64)  NULL,
    synthesis_lower_rad     DOUBLE       NULL,
    synthesis_upper_rad     DOUBLE       NULL,
    synthesis_alias_status  VARCHAR(16)  NULL,   -- same_name or inferred (contract §4.9)
    PRIMARY KEY (gripper_id, joint_index),
    UNIQUE KEY uq_hj_name (gripper_id, joint_name),
    CONSTRAINT fk_hj_hm FOREIGN KEY (gripper_id) REFERENCES hand_models (gripper_id),
    CONSTRAINT ck_hj_idx CHECK (joint_index >= 0),
    CONSTRAINT ck_hj_alias CHECK (synthesis_alias_status IS NULL OR synthesis_alias_status IN ('same_name','inferred'))
) ENGINE=InnoDB;

-- Documented protocols that may have produced bodex_sim_pass_6dir (§12.11).
CREATE TABLE simulation_protocols (
    protocol_id               VARCHAR(64)   NOT NULL,
    dataset_code              VARCHAR(16)   NOT NULL,
    metric_name               VARCHAR(64)   NOT NULL,   -- the metric this protocol may have produced
    protocol_role             VARCHAR(16)   NOT NULL,
    source_reference          VARCHAR(255)  NOT NULL,
    simulator                 VARCHAR(32)   NULL,
    object_mass_kg            DOUBLE        NULL,
    mass_status               VARCHAR(16)   NOT NULL,
    gravity_mode              VARCHAR(128)  NULL,
    n_directions              SMALLINT      NULL,
    hold_duration_s           DOUBLE        NULL,
    trans_threshold_m         DOUBLE        NULL,
    angle_threshold_deg       DOUBLE        NULL,
    friction_tangential       DOUBLE        NULL,
    friction_torsional        DOUBLE        NULL,
    max_initial_penetration_m DOUBLE        NULL,
    timestep_s                DOUBLE        NULL,
    notes                     VARCHAR(512)  NULL,
    PRIMARY KEY (protocol_id),
    CONSTRAINT fk_sp_ds   FOREIGN KEY (dataset_code) REFERENCES dataset_sources (dataset_code),
    CONSTRAINT ck_sp_role CHECK (protocol_role IN ('paper','code_main','code_baseline')),
    CONSTRAINT ck_sp_mass CHECK (mass_status IN ('confirmed','unconfirmed'))
) ENGINE=InnoDB;

CREATE TABLE metric_definitions (
    metric_id            INT           NOT NULL AUTO_INCREMENT,  -- internal only
    metric_name          VARCHAR(64)   NOT NULL,
    dataset_code         VARCHAR(16)   NOT NULL,
    source_field         VARCHAR(255)  NULL,
    meaning              VARCHAR(1024) NOT NULL,
    unit                 VARCHAR(32)   NOT NULL,   -- as the contract records it: 'none', 'not stated in source', 'unknown'
    preferred_direction  VARCHAR(8)    NOT NULL,
    invalid_sentinel     DOUBLE        NULL,
    documented_threshold DOUBLE        NULL,       -- metadata only; never applied
    threshold_source     VARCHAR(128)  NULL,
    positives_only       BOOLEAN       NOT NULL DEFAULT FALSE,
    evaluation_method    VARCHAR(512)  NULL,
    PRIMARY KEY (metric_id),
    UNIQUE KEY uq_md_name (metric_name),
    CONSTRAINT fk_md_ds  FOREIGN KEY (dataset_code) REFERENCES dataset_sources (dataset_code),
    CONSTRAINT ck_md_dir CHECK (preferred_direction IN ('higher','lower','binary','none')),
    CONSTRAINT ck_md_ns  CHECK (metric_name LIKE CONCAT(dataset_code, '\\_%'))
) ENGINE=InnoDB;

ALTER TABLE simulation_protocols
    ADD CONSTRAINT fk_sp_md FOREIGN KEY (metric_name) REFERENCES metric_definitions (metric_name);

CREATE TABLE validity_checks (
    check_code      VARCHAR(64)   NOT NULL,
    dataset_code    VARCHAR(16)   NULL,          -- NULL = all datasets
    check_origin    VARCHAR(16)   NOT NULL,
    scene_specific  BOOLEAN       NOT NULL DEFAULT FALSE,
    fails_when      VARCHAR(512)  NOT NULL,
    PRIMARY KEY (check_code),
    CONSTRAINT fk_vc_ds CHECK (dataset_code IS NULL OR dataset_code IN ('acronym','dexnet21','bodex')),
    CONSTRAINT ck_vc_origin CHECK (check_origin IN ('load_time','source'))
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Data tables (every row references the ingest run that loaded it)
-- ---------------------------------------------------------------------
CREATE TABLE objects (
    object_id         BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    dataset_code      VARCHAR(16)   NOT NULL,
    source_object_id  VARCHAR(255)  NOT NULL,   -- Dex-Net: grasped_obj_keys value, verbatim
    source_category   VARCHAR(255)  NULL,
    geometry_reference VARCHAR(512) NULL,
    ingest_run_id     CHAR(36)      NOT NULL,
    PRIMARY KEY (object_id),
    UNIQUE KEY uq_obj_nk (dataset_code, source_object_id),
    UNIQUE KEY uq_obj_ds (object_id, dataset_code),   -- target of grasps' composite FK
    CONSTRAINT fk_obj_ds  FOREIGN KEY (dataset_code)  REFERENCES dataset_sources (dataset_code),
    CONSTRAINT fk_obj_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;

-- One row per (object, source variant, property), even when the source has no value.
CREATE TABLE object_physical_properties (
    object_id           BIGINT        NOT NULL,
    source_variant_id   VARCHAR(64)   NOT NULL,   -- Dex-Net: '' (empty string)
    property_name       VARCHAR(16)   NOT NULL,
    value               DOUBLE        NULL,
    value_json          JSON          NULL,
    unit                VARCHAR(32)   NULL,
    unit_status         VARCHAR(32)   NOT NULL,
    value_state         VARCHAR(32)   NOT NULL,
    source_field        VARCHAR(255)  NULL,
    source_file_relpath VARCHAR(512)  NULL,
    ingest_run_id       CHAR(36)      NOT NULL,
    PRIMARY KEY (object_id, source_variant_id, property_name),
    CONSTRAINT fk_opp_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_opp_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_opp_prop  CHECK (property_name IN ('mass','density','friction','scale','volume','center_of_mass','inertia')),
    CONSTRAINT ck_opp_state CHECK (value_state IN ('present','not_provided_by_source','set_by_protocol','unavailable','unknown')),
    CONSTRAINT ck_opp_ustat CHECK (unit_status IN ('source_documented','not_stated_in_source')),
    CONSTRAINT ck_opp_null  CHECK (value_state = 'present' OR (value IS NULL AND value_json IS NULL)),
    CONSTRAINT ck_opp_unit  CHECK (unit_status = 'source_documented' OR unit IS NULL)
) ENGINE=InnoDB;

-- Files and external paths (archives, tensors, configs). Never the bytes themselves.
CREATE TABLE asset_files (
    asset_file_id     BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    dataset_code      VARCHAR(16)   NOT NULL,
    object_id         BIGINT        NULL,          -- NULL for shared assets (archives, tensor files)
    asset_kind        VARCHAR(24)   NOT NULL,
    original_location VARCHAR(512)  NOT NULL,      -- archive::inner path as distributed
    relative_path     VARCHAR(512)  NOT NULL,      -- relative to the data root; for a missing mesh, the pseudo-path <hdf5 file>::<object key>
    sha256            CHAR(64)      NULL,
    size_bytes        BIGINT        NULL,
    access_status     VARCHAR(16)   NOT NULL,
    ingest_run_id     CHAR(36)      NOT NULL,
    PRIMARY KEY (asset_file_id),
    UNIQUE KEY uq_af_nk (dataset_code, relative_path),
    CONSTRAINT fk_af_ds  FOREIGN KEY (dataset_code)  REFERENCES dataset_sources (dataset_code),
    CONSTRAINT fk_af_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_af_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_af_kind CHECK (asset_kind IN ('archive','hdf5','npz','npy','mesh','sdf','urdf','mjcf','rgb','depth',
                                                'pointcloud','camera_metadata','config','readme')),
    CONSTRAINT ck_af_acc  CHECK (access_status IN ('available','not_downloaded','missing','restricted')),
    CONSTRAINT ck_af_rel  CHECK (relative_path NOT LIKE '/%' AND relative_path NOT LIKE '%..%')
) ENGINE=InnoDB;

-- 1:1 with objects. Recorded exactly as assigned by the instructor.
CREATE TABLE split_assignments (
    object_id               BIGINT       NOT NULL,
    split                   VARCHAR(8)   NOT NULL,
    split_origin            VARCHAR(64)  NOT NULL,
    source_official_split   VARCHAR(8)   NULL,     -- BODex only; NULL for Dex-Net
    ingest_run_id           CHAR(36)     NOT NULL,
    PRIMARY KEY (object_id),
    CONSTRAINT fk_sa_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_sa_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_sa_split  CHECK (split IN ('train','val','test')),
    CONSTRAINT ck_sa_origin CHECK (split_origin = 'primary_object_split_v1'),
    CONSTRAINT ck_sa_off    CHECK (source_official_split IS NULL OR source_official_split IN ('train','test'))
) ENGINE=InnoDB;

-- Dex-Net 2.1 pile: source_scene_id = <subset>:pile_<pile_id>, e.g. dexnet_2.1_eps_10:pile_42
CREATE TABLE scenes (
    scene_id            BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    dataset_code        VARCHAR(16)   NOT NULL,
    source_scene_id     VARCHAR(255)  NOT NULL,
    scene_kind          VARCHAR(32)   NOT NULL,
    source_subset       VARCHAR(32)   NOT NULL,
    source_pile_id      INT           NOT NULL,
    source_member_keys  TEXT          NULL,      -- pile_id_mappings.json key, verbatim (never split on '_')
    ingest_run_id       CHAR(36)      NOT NULL,
    PRIMARY KEY (scene_id),
    UNIQUE KEY uq_sc_nk (dataset_code, source_scene_id),
    UNIQUE KEY uq_sc_pile (dataset_code, source_subset, source_pile_id),
    CONSTRAINT fk_sc_ds   FOREIGN KEY (dataset_code)  REFERENCES dataset_sources (dataset_code),
    CONSTRAINT fk_sc_run  FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_sc_kind CHECK (scene_kind = 'dexnet21_pile')
) ENGINE=InnoDB;

-- Objects grasped in at least one datapoint of the pile.
CREATE TABLE scene_objects (
    scene_id             BIGINT       NOT NULL,
    object_id            BIGINT       NOT NULL,
    membership_basis     VARCHAR(32)  NOT NULL,
    source_object_index  INT          NULL,      -- always NULL in contract v1.1
    ingest_run_id        CHAR(36)     NOT NULL,
    PRIMARY KEY (scene_id, object_id),
    CONSTRAINT fk_so_sc  FOREIGN KEY (scene_id)      REFERENCES scenes (scene_id),
    CONSTRAINT fk_so_obj FOREIGN KEY (object_id)     REFERENCES objects (object_id),
    CONSTRAINT fk_so_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_so_basis CHECK (membership_basis = 'grasped_in_datapoint')
) ENGINE=InnoDB;

-- Dex-Net 2.1 datapoint: source_observation_ref = <subset>:<file_number>:<row_index>
CREATE TABLE observations (
    observation_id          BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    scene_id                BIGINT        NOT NULL,
    source_observation_ref  VARCHAR(64)   NOT NULL,
    source_subset           VARCHAR(32)   NOT NULL,
    tensor_file_number      INT           NOT NULL,
    tensor_row_index        INT           NOT NULL,
    traj_id                 INT           NULL,
    camera                  VARCHAR(32)   NOT NULL,
    depth_asset_file_id     BIGINT        NULL,
    depth_relpath           VARCHAR(512)  NOT NULL,  -- depth_ims_tf_table_NNNNN.npz (row = tensor_row_index)
    camera_intrinsics_json  JSON          NULL,      -- camera_intrs row, verbatim
    camera_pose_json        JSON          NULL,      -- camera_poses row, verbatim (frame undocumented)
    ingest_run_id           CHAR(36)      NOT NULL,
    PRIMARY KEY (observation_id),
    UNIQUE KEY uq_obs_nk (source_observation_ref),
    UNIQUE KEY uq_obs_pos (source_subset, tensor_file_number, tensor_row_index),
    CONSTRAINT fk_obs_sc  FOREIGN KEY (scene_id)            REFERENCES scenes (scene_id),
    CONSTRAINT fk_obs_af  FOREIGN KEY (depth_asset_file_id) REFERENCES asset_files (asset_file_id),
    CONSTRAINT fk_obs_run FOREIGN KEY (ingest_run_id)       REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_obs_cam CHECK (camera = 'dexnet21_rendered'),
    CONSTRAINT ck_obs_pos CHECK (tensor_file_number BETWEEN 0 AND 99999 AND tensor_row_index >= 0)
) ENGINE=InnoDB;

CREATE TABLE grasps (
    grasp_id              BIGINT        NOT NULL AUTO_INCREMENT,  -- internal only
    dataset_code          VARCHAR(16)   NOT NULL,   -- with source_grasp_id: the contract natural key (§11.1)
    object_id             BIGINT        NOT NULL,
    source_grasp_id       VARCHAR(255)  NOT NULL,   -- dexnet21: <subset>:<NNNNN>:<row>
    gripper_id            VARCHAR(32)   NOT NULL,
    pose_representation   VARCHAR(24)   NOT NULL,
    pose_from_frame       VARCHAR(32)   NOT NULL,   -- or 'unknown'
    pose_to_frame         VARCHAR(32)   NOT NULL,   -- or 'unknown'
    translation_unit      VARCHAR(16)   NOT NULL,   -- or 'unknown'
    pose_matrix_json      JSON          NULL,       -- ACRONYM 4x4; NULL otherwise
    pose_params_json      TEXT          NULL,       -- Dex-Net planar params as exact JSON text
    source_variant        VARCHAR(64)   NULL,       -- Dex-Net: subset
    source_file_relpath   VARCHAR(512)  NOT NULL,
    source_row_index      INT           NOT NULL,
    observation_id        BIGINT        NULL,       -- required for Dex-Net
    ingest_run_id         CHAR(36)      NOT NULL,
    PRIMARY KEY (grasp_id),
    UNIQUE KEY uq_gr_nk (dataset_code, source_grasp_id),
    UNIQUE KEY uq_gr_obs (observation_id),            -- a Dex-Net datapoint holds exactly one grasp
    KEY ix_gr_obj (object_id, dataset_code),
    KEY ix_gr_gripper (gripper_id),
    CONSTRAINT fk_g_ds  FOREIGN KEY (dataset_code)   REFERENCES dataset_sources (dataset_code),
    CONSTRAINT fk_g_obj FOREIGN KEY (object_id, dataset_code) REFERENCES objects (object_id, dataset_code),
    CONSTRAINT fk_g_gr  FOREIGN KEY (gripper_id)     REFERENCES grippers (gripper_id),
    CONSTRAINT fk_g_obs FOREIGN KEY (observation_id) REFERENCES observations (observation_id),
    CONSTRAINT fk_g_run FOREIGN KEY (ingest_run_id)  REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_g_pose CHECK (pose_representation IN ('6dof_se3','planar_image','floating_hand_qpos')),
    CONSTRAINT ck_g_obs  CHECK (pose_representation <> 'planar_image' OR observation_id IS NOT NULL),
    CONSTRAINT ck_g_row  CHECK (source_row_index >= 0)
) ENGINE=InnoDB;

-- Team table: Dex-Net hand_poses as typed columns (units from the source README).
-- Never converted to or compared with 6dof_se3.
CREATE TABLE grasp_planar_poses (
    grasp_id            BIGINT   NOT NULL,
    center_row_px       DOUBLE   NOT NULL,   -- col 0
    center_col_px       DOUBLE   NOT NULL,   -- col 1
    depth_m             DOUBLE   NOT NULL,   -- col 2
    axis_angle_rad      DOUBLE   NOT NULL,   -- col 3
    approach_angle_rad  DOUBLE   NOT NULL,   -- col 4
    width_px            DOUBLE   NOT NULL,   -- col 5
    ingest_run_id       CHAR(36) NOT NULL,
    PRIMARY KEY (grasp_id),
    CONSTRAINT fk_gpp_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gpp_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id)
) ENGINE=InnoDB;

-- Team table: the instructor's allocation row per object (team_4.csv).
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

-- BODex only: one row per grasp and stage (§12.9). Empty for Team 4.
CREATE TABLE grasp_configurations (
    grasp_id        BIGINT      NOT NULL,
    stage           VARCHAR(16) NOT NULL,
    root_tx         DOUBLE      NOT NULL,
    root_ty         DOUBLE      NOT NULL,
    root_tz         DOUBLE      NOT NULL,
    root_qw         DOUBLE      NOT NULL,
    root_qx         DOUBLE      NOT NULL,
    root_qy         DOUBLE      NOT NULL,
    root_qz         DOUBLE      NOT NULL,
    joint_values    JSON        NOT NULL,
    ingest_run_id   CHAR(36)    NOT NULL,
    PRIMARY KEY (grasp_id, stage),
    CONSTRAINT fk_gc_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gc_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_gc_stage CHECK (stage IN ('pregrasp','grasp','squeeze')),
    CONSTRAINT ck_gc_json  CHECK (JSON_TYPE(joint_values) = 'ARRAY')
) ENGINE=InnoDB;

-- Long form: one row per (grasp, metric). The original scalar as written.
CREATE TABLE grasp_metrics (
    grasp_id        BIGINT      NOT NULL,
    metric_id       INT         NOT NULL,
    value_numeric   DOUBLE      NULL,
    value_state     VARCHAR(16) NOT NULL,
    ingest_run_id   CHAR(36)    NOT NULL,
    PRIMARY KEY (grasp_id, metric_id),
    KEY ix_gm_metric (metric_id),
    CONSTRAINT fk_gm_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gm_md  FOREIGN KEY (metric_id)     REFERENCES metric_definitions (metric_id),
    CONSTRAINT fk_gm_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_gm_state CHECK (value_state IN ('present','invalid_sentinel','not_applicable','unknown','unavailable')),
    CONSTRAINT ck_gm_null  CHECK (value_state NOT IN ('present','invalid_sentinel') OR value_numeric IS NOT NULL)
) ENGINE=InnoDB;

-- A failed flag never removes the grasp or rewrites its metric.
CREATE TABLE grasp_validity_flags (
    grasp_id        BIGINT        NOT NULL,
    check_code      VARCHAR(64)   NOT NULL,
    scene_key       BIGINT        NOT NULL DEFAULT 0,   -- 0 = not scene-specific (part of the PK)
    scene_id        BIGINT        NULL,                 -- only for scene-specific checks
    source_value    VARCHAR(255)  NULL,                 -- raw source value; NULL for load-time checks
    passed          BOOLEAN       NOT NULL,
    detail          VARCHAR(1024) NULL,
    ingest_run_id   CHAR(36)      NOT NULL,
    PRIMARY KEY (grasp_id, check_code, scene_key),
    KEY ix_gvf_check (check_code, passed),
    CONSTRAINT fk_gvf_g   FOREIGN KEY (grasp_id)      REFERENCES grasps (grasp_id),
    CONSTRAINT fk_gvf_vc  FOREIGN KEY (check_code)    REFERENCES validity_checks (check_code),
    CONSTRAINT fk_gvf_sc  FOREIGN KEY (scene_id)      REFERENCES scenes (scene_id),
    CONSTRAINT fk_gvf_run FOREIGN KEY (ingest_run_id) REFERENCES ingest_runs (ingest_run_id),
    CONSTRAINT ck_gvf_scene CHECK ((scene_id IS NULL AND scene_key = 0) OR scene_key = scene_id)
) ENGINE=InnoDB;
