-- =====================================================================
-- seed_reference_data.sql — reference rows, spelled exactly as in
-- SHARED_DATABASE_CONTRACT.md v1.1 (published 2026-11-28), sections 4.1-4.10.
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
 ('bodex_shadow_right',  'bodex',    'dexterous_hand', 'Shadow right hand, MJCF assets/hand/shadow/right_hand.xml of DexGraspBench d9ea6cf (MuJoCo Menagerie shadow_hand, 9da3f77); 22 joints'),
 ('bodex_allegro_right', 'bodex',    'dexterous_hand', 'Allegro right hand, MJCF assets/hand/allegro/right_hand.xml of DexGraspBench d9ea6cf (Menagerie wonik_allegro); 16 joints'),
 ('bodex_leap_right',    'bodex',    'dexterous_hand', 'LEAP right hand, MJCF assets/hand/leap/right_hand.xml of DexGraspBench d9ea6cf (includes Menagerie leap_hand/right_hand.xml, 9da3f77); 16 joints')
AS new ON DUPLICATE KEY UPDATE source_evidence = new.source_evidence;

-- Contract §4.9. model_commit = DexGraspBench d9ea6cf282de1f463c20fa54b4f68d7025bad40e;
-- synthesis_model_file is in BODex commit 06b9a3c90870d33bde9d6c665d4ed2819471407e.
INSERT INTO hand_models (gripper_id, n_joints, config_width, root_layout, translation_unit, angle_unit, quaternion_order,
                         model_file, model_commit, menagerie_commit, synthesis_model_file, notes) VALUES
 ('bodex_shadow_right',  22, 29, 'tx,ty,tz,qw,qx,qy,qz', 'm', 'rad', 'wxyz', 'assets/hand/shadow/right_hand.xml',
  'd9ea6cf282de1f463c20fa54b4f68d7025bad40e', '9da3f77',
  'src/curobo/content/assets/robot/shadow_hand/right_sim.urdf',
  'In the MJCF model, joints J2 and J1 of each finger are coupled by a tendon.'),
 ('bodex_allegro_right', 16, 23, 'tx,ty,tz,qw,qx,qy,qz', 'm', 'rad', 'wxyz', 'assets/hand/allegro/right_hand.xml',
  'd9ea6cf282de1f463c20fa54b4f68d7025bad40e', NULL,
  'src/curobo/content/assets/robot/allegro_description/allegro_hand_description_right.urdf',
  'The URDF aliases are inferred from the model tree and limits.'),
 ('bodex_leap_right',    16, 23, 'tx,ty,tz,qw,qx,qy,qz', 'm', 'rad', 'wxyz', 'assets/hand/leap/right_hand.xml',
  'd9ea6cf282de1f463c20fa54b4f68d7025bad40e', '9da3f77',
  'src/curobo/content/assets/robot/leap_description/urdf/leap_hand_simplified.urdf',
  'The synthesis URDF and the MJCF model disagree on the limits of th_axl and th_mcp; check against the MJCF limits. The URDF aliases are inferred from the model tree and limits.')
AS new ON DUPLICATE KEY UPDATE model_file = new.model_file, model_commit = new.model_commit,
  menagerie_commit = new.menagerie_commit, synthesis_model_file = new.synthesis_model_file, notes = new.notes;

-- Contract §4.2, values copied exactly (markdown emphasis removed).
INSERT INTO metric_definitions (metric_name, dataset_code, source_field, meaning, unit, preferred_direction,
                                invalid_sentinel, documented_threshold, threshold_source, positives_only, evaluation_method) VALUES
 ('acronym_object_in_gripper', 'acronym', 'grasps/qualities/flex/object_in_gripper',
  'Simulated (FleX) outcome: 1 = object still in the gripper, 0 = not', 'none', 'binary', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_closing_linear', 'acronym', 'grasps/qualities/flex/object_motion_during_closing_linear',
  'Simulated object motion while closing (as named in the source)', 'not stated in source', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_closing_angular', 'acronym', 'grasps/qualities/flex/object_motion_during_closing_angular',
  'As above, angular', 'not stated in source', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_shaking_linear', 'acronym', 'grasps/qualities/flex/object_motion_during_shaking_linear',
  'Simulated object motion while shaking (as named in the source)', 'not stated in source', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('acronym_object_motion_during_shaking_angular', 'acronym', 'grasps/qualities/flex/object_motion_during_shaking_angular',
  'As above, angular', 'not stated in source', 'none', NULL, NULL, NULL, FALSE, 'NVIDIA FleX simulation'),
 ('dexnet21_supervisor_label', 'dexnet21', 'labels',
  '1 = the grasp was planned by the Dex-Net 2.0 algorithmic supervisor, 0 = random antipodal grasp. Not a success label',
  'none', 'binary', NULL, NULL, NULL, FALSE, 'Dex-Net 2.0 algorithmic supervisor (executed with probability 1 - epsilon)'),
 ('dexnet21_robust_epsilon', 'dexnet21', 'grasp_metrics',
  'Robust epsilon metric from the Dex-Net 2.0 graphical model (config.yaml: robust_ferrari_canny, friction_coef: 0.5)',
  'not stated in source', 'higher', NULL, 0.002, 'README: threshold to generate 0-1 labels',
  FALSE, 'config.yaml: robust_ferrari_canny (quality_method ferrari_canny_L1, robust_quasi_static), friction_coef: 0.5, sigma_friction_coef: 0.1'),
 ('dexnet21_grasp_collision_metrics', 'dexnet21', 'grasp_collision_metrics',
  'Undocumented in the source README; store the raw value only', 'unknown', 'none', NULL, NULL, NULL, FALSE, NULL),
 ('bodex_sim_pass_6dir', 'bodex',
  'presence of the grasp in succ_collect/<code>/floating/<variant>.npy (the files contain no metric field)',
  '1 = the grasp is in the released BODex success set. In the authors'' MuJoCo test it held the object within 5 cm and 15 degrees under a force or gravity applied in each of six directions (protocol: section 4.10; object mass unconfirmed). Positives only: failed grasps were not released, so every stored value is 1',
  'none', 'binary', NULL, NULL, NULL, TRUE, 'MuJoCo; see simulation_protocols (mass unconfirmed)')
AS new ON DUPLICATE KEY UPDATE meaning = new.meaning, unit = new.unit, source_field = new.source_field,
  threshold_source = new.threshold_source;

-- Contract §4.10: every value as the named source states it; NULL where the contract gives none.
INSERT INTO simulation_protocols (protocol_id, dataset_code, metric_name, protocol_role, source_reference, simulator,
  object_mass_kg, mass_status, gravity_mode, n_directions, hold_duration_s, trans_threshold_m, angle_threshold_deg,
  friction_tangential, friction_torsional, max_initial_penetration_m, timestep_s, notes) VALUES
 ('bodex_fc_paper', 'bodex', 'bodex_sim_pass_6dir', 'paper', 'BODex paper, arXiv 2412.16490 (v1-v3), Section V', 'MuJoCo',
  0.03, 'unconfirmed', 'gravity 9.8 m/s^2 applied in each of 6 directions', 6, 3.0, 0.05, 15, 0.6, 0.02, NULL, NULL,
  'Hold "more than 3 s" (stored as 3.0).'),
 ('dexgraspbench_fc_main_d9ea6cf', 'bodex', 'bodex_sim_pass_6dir', 'code_main', 'DexGraspBench main @ d9ea6cf, config/task/eval.yaml', 'MuJoCo',
  0.1, 'unconfirmed', 'gravity disabled; external force 10 m/s^2 x mass in each of 6 directions', 6, 2.0, 0.05, 15, 0.6, 0.02, 0.01, NULL,
  'Hold 2.0 s per direction; initial penetration <= 0.01 m.'),
 ('dexgraspbench_fc_baseline_9c961a4', 'bodex', 'bodex_sim_pass_6dir', 'code_baseline', 'DexGraspBench baseline @ 9c961a4, config/task/eval.yaml', 'MuJoCo',
  0.03, 'unconfirmed', 'gravity disabled; external force 10 m/s^2 x mass in each of 6 directions (as main)', 6, 2.0, 0.05, 15, 0.6, 0.02, 0.01, NULL,
  'As main except the object mass. Hold 2.0 s per direction.')
AS new ON DUPLICATE KEY UPDATE notes = new.notes;

-- Contract §4.7, fails_when copied exactly.
INSERT INTO validity_checks (check_code, dataset_code, check_origin, scene_specific, fails_when) VALUES
 ('load_pose_finite',                NULL,       'load_time', FALSE, 'any pose number (for BODex: any number of any of the three stages) is NaN or infinite'),
 ('load_rotation_orthonormal',       'acronym',  'load_time', FALSE, 'the 3x3 rotation R has max abs(R^T R - I) > 1e-4 or abs(det(R) - 1) > 1e-4'),
 ('load_planar_params_complete',     'dexnet21', 'load_time', FALSE, 'any of the six hand_poses values is missing'),
 ('bodex_quat_unit_norm',            'bodex',    'load_time', FALSE, 'for any stage, abs(sqrt(qw^2 + qx^2 + qy^2 + qz^2) - 1) > 1e-4'),
 ('bodex_squeeze_identity',          'bodex',    'load_time', FALSE, 'the squeeze root differs from the grasp root in any of its 7 numbers, or any squeeze joint differs from 2 x grasp - pregrasp of the same joint by more than 1e-6 rad (computed in DOUBLE)'),
 ('bodex_joints_within_mjcf_limits', 'bodex',    'load_time', FALSE, 'any pre-grasp or grasp joint value lies outside [mjcf_lower_rad - 1e-6, mjcf_upper_rad + 1e-6] of its hand_joints row. Squeeze values are not checked: the squeeze stage is a control target that can lie past the limits'),
 ('bodex_scene_path_matches_file',   'bodex',    'load_time', FALSE, 'the file''s scene_path is not assets/object/DGN_2k/scene_cfg/<code>/floating/<variant>.npy for the file''s own object code and scale variant')
AS new ON DUPLICATE KEY UPDATE fails_when = new.fails_when;
