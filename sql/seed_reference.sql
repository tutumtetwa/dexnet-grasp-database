-- =====================================================================
-- seed_reference.sql — fixed reference rows from the shared contract.
-- Idempotent: safe to run more than once.
--
-- TODO(contract v1.1): replace this file with the contract's own seed rows
-- if one is provided. Rows below come only from the Nov 2 project lecture;
-- anything the lecture does not state is left NULL rather than guessed.
-- hand_joints is NOT seeded here: run etl/seed_hand_joints.py against the
-- official MJCF files so joint names and limits come from the source.
-- =====================================================================
USE grasp_db;

INSERT INTO dataset_sources (dataset_code, dataset_name, source_version, homepage_url, citation, licence_note) VALUES
 ('acronym',  'ACRONYM',     NULL, NULL, NULL, NULL),
 ('dexnet21', 'Dex-Net 2.1', NULL, NULL, NULL, 'Licence unconfirmed (lecture, slide 25)'),
 ('bodex',    'BODex',       NULL, 'https://pku-epic.github.io/BODex',
  'Chen et al., BODex: Scalable and Efficient Robotic Dexterous Grasp Synthesis Using Bilevel Optimization, ICRA 2025. arXiv:2412.16490',
  'Upstream mesh terms not checked (lecture, slide 25). Do not redistribute.')
AS new ON DUPLICATE KEY UPDATE dataset_name = new.dataset_name;

INSERT INTO grippers (gripper_id, dataset_code, gripper_kind, display_name) VALUES
 ('franka_panda',        'acronym',  'parallel_jaw',   'Franka Panda'),
 ('yumi_5cm',            'dexnet21', 'parallel_jaw',   'ABB YuMi 5 cm'),
 ('bodex_shadow_right',  'bodex',    'dexterous_hand', 'Shadow Hand (right)'),
 ('bodex_allegro_right', 'bodex',    'dexterous_hand', 'Allegro Hand (right)'),
 ('bodex_leap_right',    'bodex',    'dexterous_hand', 'LEAP Hand (right)')
AS new ON DUPLICATE KEY UPDATE display_name = new.display_name;

-- J and width from lecture slide 15; root pose metres, object frame, wxyz (slide 6).
INSERT INTO hand_models (hand_model_id, gripper_id, hand_short_name, joint_count, qpos_width,
                         root_position_unit, root_reference_frame, quaternion_order, joint_angle_unit) VALUES
 ('bodex_shadow_right',  'bodex_shadow_right',  'shadow',  22, 29, 'm', 'object', 'wxyz', 'rad'),
 ('bodex_allegro_right', 'bodex_allegro_right', 'allegro', 16, 23, 'm', 'object', 'wxyz', 'rad'),
 ('bodex_leap_right',    'bodex_leap_right',    'leap',    16, 23, 'm', 'object', 'wxyz', 'rad')
AS new ON DUPLICATE KEY UPDATE joint_count = new.joint_count;

INSERT INTO simulation_protocols (protocol_code, dataset_code, simulator, description, open_questions) VALUES
 ('bodex_mujoco_6dir', 'bodex', 'MuJoCo',
  'Authors'' MuJoCo test: grasp is held under an external load applied in 6 directions. Only grasps that passed were released.',
  'Test mass unconfirmed (30 g or 100 g). Friction set by protocol, value not confirmed.'),
 ('acronym_flex', 'acronym', 'FleX', 'ACRONYM FleX shaking simulation.', NULL),
 ('dexnet21_supervisor', 'dexnet21', 'pybullet heaps + Dex-Net 2.0 supervisor', 'Dex-Net 2.1 bin picking: heaps of KIT/3DNet objects simulated in pybullet; grasps planned by the Dex-Net 2.0 robust supervisor with probability 1-epsilon, random antipodal grasp with probability epsilon (subsets eps_10/50/90). Robust epsilon per the Dex-Net 2.0 graphical model.', 'friction_coef in config.json is a metric parameter, not an object property.')
AS new ON DUPLICATE KEY UPDATE description = new.description;

-- Only metric names stated in the lecture. TODO(contract): add the other
-- ACRONYM metrics under their contract names (owned by the ACRONYM teams).
INSERT INTO metric_definitions (metric_name, dataset_code, protocol_code, value_type, unit, direction, invalid_sentinel, description) VALUES
 ('bodex_sim_pass_6dir', 'bodex', 'bodex_mujoco_6dir', 'binary', NULL, 'higher_is_better', NULL,
  '1 = held under load in 6 directions in the authors'' MuJoCo test. Positives only: failures were not released, so no success rate can be computed.'),
 ('acronym_object_in_gripper', 'acronym', 'acronym_flex', 'binary', NULL, 'higher_is_better', NULL,
  '1 = object still in gripper after FleX simulation. Simulated outcome, not physical success.'),
 ('dexnet21_robust_epsilon', 'dexnet21', 'dexnet21_supervisor', 'continuous', NULL, 'higher_is_better', NULL,
  'Robust epsilon quality, stored raw. README threshold 0.002 is metadata.'),
 ('dexnet21_supervisor_label', 'dexnet21', 'dexnet21_supervisor', 'binary', NULL, 'none', NULL,
  '1 = planned by the Dex-Net 2.0 supervisor. Not success.'),
 ('dexnet21_grasp_collision_metric', 'dexnet21', 'dexnet21_supervisor', 'continuous', NULL, 'none', NULL,
  'grasp_collision_metrics tensor, stored raw. Undocumented in the Dex-Net 2.1 README, so direction is none and it is NOT a validity flag. TODO(contract): confirm metric name.')
AS new ON DUPLICATE KEY UPDATE description = new.description;

INSERT INTO validity_checks (check_code, dataset_code, tolerance, description) VALUES
 ('load_pose_finite',                 NULL,       NULL,   'Every pose / qpos value is finite (no NaN or Inf).'),
 ('load_rotation_orthonormal',        'acronym',  NULL,   'ACRONYM rotation block R is orthonormal.'),
 ('load_planar_params_complete',      'dexnet21', NULL,   'Dex-Net planar grasp has all six hand_poses values.'),
 ('bodex_quat_unit_norm',             'bodex',    1e-4,   '| ||q|| - 1 | <= 1e-4 at every stage.'),
 ('bodex_squeeze_identity',           'bodex',    1e-5,   'max |squeeze - (2*grasp - pregrasp)| <= tolerance over the joint columns (qpos 7..). Root pose is excluded: squeeze reuses the grasp root.'),
 ('bodex_joints_within_mjcf_limits',  'bodex',    1e-6,   'Every joint angle lies within the MJCF joint range (hand_joints), at every stage.'),
 ('bodex_scene_path_matches_file',    'bodex',    NULL,   'scene_path stored in the .npy names the same object code and scale as the file path.')
AS new ON DUPLICATE KEY UPDATE description = new.description;
