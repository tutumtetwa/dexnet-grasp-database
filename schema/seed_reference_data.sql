-- =====================================================================
-- seed_reference_data.sql — reference rows, spelled exactly as in
-- SHARED_DATABASE_CONTRACT v1.1 (Project Instructions §12.4, §12.8, §12.10, §12.11).
-- Idempotent: safe to run more than once. hand_joints rows are in
-- seed_hand_joints.sql (generated from the contract's MJCF files).
-- =====================================================================
USE grasp_db;

INSERT INTO dataset_sources (dataset_code, source_version, dataset_name, source_url, license_note, retrieval_snapshot, citation) VALUES
 ('acronym', 'acronym.tar.gz', 'ACRONYM grasp archive (NVIDIA)', 'https://github.com/NVlabs/acronym',
  'Dataset CC BY-NC 4.0; code MIT. ShapeNetSem meshes have separate rights. Do not redistribute.', NULL,
  'Eppner, Mousavian, Fox. ACRONYM: A Large-Scale Grasp Dataset Based on Simulation. ICRA 2021.'),
 ('dexnet21', 'dexnet_2.1.zip', 'Dex-Net 2.1 bin-picking datasets (UC Berkeley AUTOLAB)',
  'https://berkeleyautomation.github.io/dex-net/',
  'unknown: the Dex-Net 2.1 README contains no licence statement. Do not redistribute.',
  'dexnet_2.1.zip 678,345,647 bytes, SHA-256 a5cc862eb53af3084d5683cc99ab6aaf7d4c68a04969364aa8699229e417b25b',
  'Mahler, Goldberg. Learning Deep Policies for Robot Bin Picking by Simulating Robust Grasping Sequences. CoRL 2017.'),
 ('bodex', 'bodex_hf_7f25e59b', 'BODex floating-hand grasps (Hugging Face JiayiChenPKU/BODex)',
  'https://huggingface.co/datasets/JiayiChenPKU/BODex',
  'CC BY-NC 4.0 (dataset card). Upstream mesh terms unconfirmed. Do not redistribute.',
  'revision 7f25e59b111ef3405aea242199ec3e07f2965c13',
  'Chen, Ke, Wang. BODex: Scalable and Efficient Robotic Dexterous Grasp Synthesis Using Bilevel Optimization. ICRA 2025.')
AS new ON DUPLICATE KEY UPDATE source_version = new.source_version;

INSERT INTO grippers (gripper_id, dataset_code, gripper_type, source_evidence) VALUES
 ('franka_panda',        'acronym',  'parallel_jaw',   'HDF5 gripper/type = panda; gripper/configuration holds the source value (unit not stated)'),
 ('yumi_5cm',            'dexnet21', 'parallel_jaw',   'README: 5 cm width, custom ABB YuMi grippers; config.yaml: gripper: yumi_metal_spline'),
 ('bodex_shadow_right',  'bodex',    'dexterous_hand', 'Shadow right hand, MJCF assets/hand/shadow/right_hand.xml of DexGraspBench d9ea6cf; 22 joints'),
 ('bodex_allegro_right', 'bodex',    'dexterous_hand', 'Allegro right hand, MJCF assets/hand/allegro/right_hand.xml of DexGraspBench d9ea6cf; 16 joints'),
 ('bodex_leap_right',    'bodex',    'dexterous_hand', 'LEAP right hand, MJCF assets/hand/leap/right_hand.xml of DexGraspBench d9ea6cf; 16 joints')
AS new ON DUPLICATE KEY UPDATE source_evidence = new.source_evidence;

INSERT INTO hand_models (gripper_id, n_joints, config_width, root_layout, translation_unit, angle_unit, quaternion_order,
                         mjcf_model_file, mjcf_model_commit, synthesis_model_file) VALUES
 ('bodex_shadow_right',  22, 29, 'tx,ty,tz,qw,qx,qy,qz', 'm', 'rad', 'wxyz', 'assets/hand/shadow/right_hand.xml',  'DexGraspBench d9ea6cf', NULL),
 ('bodex_allegro_right', 16, 23, 'tx,ty,tz,qw,qx,qy,qz', 'm', 'rad', 'wxyz', 'assets/hand/allegro/right_hand.xml', 'DexGraspBench d9ea6cf', NULL),
 ('bodex_leap_right',    16, 23, 'tx,ty,tz,qw,qx,qy,qz', 'm', 'rad', 'wxyz', 'assets/hand/leap/right_hand.xml',    'DexGraspBench d9ea6cf', NULL)
AS new ON DUPLICATE KEY UPDATE n_joints = new.n_joints;

INSERT INTO simulation_protocols (protocol_id, dataset_code, source, protocol_role, object_mass_kg, mass_status,
                                  position_threshold_m, angle_threshold_deg, notes) VALUES
 ('bodex_fc_paper', 'bodex', 'BODex paper, Section V', 'paper', 0.03, 'unconfirmed', 0.05, 15,
  'gravity 9.8 m/s2 in each of 6 directions; hold "more than 3 s"'),
 ('dexgraspbench_fc_main_d9ea6cf', 'bodex', 'DexGraspBench main@d9ea6cf', 'code_main', 0.1, 'unconfirmed', 0.05, 15,
  'external force in each of 6 directions, 2.0 s each'),
 ('dexgraspbench_fc_baseline_9c961a4', 'bodex', 'DexGraspBench baseline@9c961a4', 'code_baseline', 0.03, 'unconfirmed', 0.05, 15,
  'as main')
AS new ON DUPLICATE KEY UPDATE notes = new.notes;

INSERT INTO metric_definitions (metric_name, dataset_code, source_field, meaning, unit, preferred_direction,
                                invalid_sentinel, documented_threshold, threshold_source, positives_only, evaluation_method) VALUES
 ('acronym_object_in_gripper', 'acronym', 'grasps/qualities/flex/object_in_gripper',
  'Simulated (FleX) outcome: 1 = object still in the gripper, 0 = not', 'none', 'binary', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_closing_linear', 'acronym', 'grasps/qualities/flex/object_motion_during_closing_linear',
  'Simulated object motion while closing, as named in the source', 'not stated', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_closing_angular', 'acronym', 'grasps/qualities/flex/object_motion_during_closing_angular',
  'As above, angular', 'not stated', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_shaking_linear', 'acronym', 'grasps/qualities/flex/object_motion_during_shaking_linear',
  'Simulated object motion while shaking, as named in the source', 'not stated', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_shaking_angular', 'acronym', 'grasps/qualities/flex/object_motion_during_shaking_angular',
  'As above, angular', 'not stated', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('dexnet21_supervisor_label', 'dexnet21', 'labels',
  '1 = planned by the Dex-Net 2.0 algorithmic supervisor, 0 = random antipodal grasp. Not a success label.',
  'none', 'binary', NULL, NULL, NULL, FALSE, 'Dex-Net 2.0 algorithmic supervisor (executed with probability 1 - epsilon)'),
 ('dexnet21_robust_epsilon', 'dexnet21', 'grasp_metrics',
  'Robust epsilon from the Dex-Net 2.0 graphical model', 'not stated', 'higher', NULL, 0.002, 'README',
  FALSE, 'config.yaml: robust_ferrari_canny (quality_method ferrari_canny_L1, robust_quasi_static), friction_coef: 0.5, sigma_friction_coef: 0.1'),
 ('dexnet21_grasp_collision_metrics', 'dexnet21', 'grasp_collision_metrics',
  'Undocumented in the source README; raw value only', 'unknown', 'none', NULL, NULL, NULL, FALSE, NULL),
 ('bodex_sim_pass_6dir', 'bodex', NULL,
  '1 = the grasp is in the released BODex success set (held within 5 cm and 15 degrees under a load in each of six directions; object mass unconfirmed). Presence in succ_collect.',
  'none', 'binary', NULL, NULL, NULL, TRUE, 'MuJoCo; see simulation_protocols (mass unconfirmed)')
AS new ON DUPLICATE KEY UPDATE meaning = new.meaning;

INSERT INTO validity_checks (check_code, dataset_code, check_origin, scene_specific, fails_when) VALUES
 ('load_pose_finite',                NULL,       'load_time', FALSE, 'any pose number (for BODex: any number of any of the three stages) is NaN or infinite'),
 ('load_rotation_orthonormal',       'acronym',  'load_time', FALSE, 'the 3x3 rotation R has max|R^T R - I| > 1e-4 or |det R - 1| > 1e-4'),
 ('load_planar_params_complete',     'dexnet21', 'load_time', FALSE, 'any of the six hand_poses values is missing'),
 ('bodex_quat_unit_norm',            'bodex',    'load_time', FALSE, 'for any stage, |sqrt(qw^2+qx^2+qy^2+qz^2) - 1| > 1e-4'),
 ('bodex_squeeze_identity',          'bodex',    'load_time', FALSE, 'the squeeze root differs from the grasp root in any of its 7 numbers, or any squeeze joint differs from 2*grasp - pregrasp by more than 1e-6 rad'),
 ('bodex_joints_within_mjcf_limits', 'bodex',    'load_time', FALSE, 'any pre-grasp or grasp joint lies outside [mjcf_lower_rad - 1e-6, mjcf_upper_rad + 1e-6] (squeeze not checked)'),
 ('bodex_scene_path_matches_file',   'bodex',    'load_time', FALSE, 'scene_path is not assets/object/DGN_2k/scene_cfg/<code>/floating/<variant>.npy for the file''s own code and variant')
AS new ON DUPLICATE KEY UPDATE fails_when = new.fails_when;
