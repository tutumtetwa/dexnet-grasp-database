# Quality checklist (Project Instructions §19): Team 4, Dex-Net 2.1

Every required check from §19, with where it is shown to hold. Counts come from the reference run (`docs/validation_report.md`, `docs/VALIDATION_LOG.csv`). Items that apply only to ACRONYM or BODex are marked "n/a (Dex-Net)", with the reason.

| # | Required check | Status | Evidence |
|---|---|---|---|
| 1 | Actual source acquired; source and version URL documented | ✅ | `dexnet_2.1.zip` (678,345,647 bytes, SHA-256 `a5cc862e…b25b`) from the instructor's download location; README §2; `docs/SOURCE_INVENTORY.csv` (version, url, original_location columns) |
| 2 | Source file inventory and SHA-256 recorded | ✅ | `docs/SOURCE_INVENTORY.csv`: 1,564 files, each with bytes and SHA-256; `ingest_run_files`: 1,564 files per run |
| 3 | Original IDs preserved, no collisions inside `(dataset, original_id)` | ✅ | Object keys stored verbatim (`grasped_obj_keys`); grasp ids `dexnet_2.1_eps_NN:<file>:<row>`; hard check "duplicate grasp natural keys" = 0; unique keys in `schema/schema.sql` |
| 4 | Imported from actual research files; synthetic fixture excluded | ✅ | All rows come from the archive tensors (`etl/import_dexnet.py`); hard check "SYN_ (synthetic) rows in graded tables" = 0; `tools/make_submission.py` refuses `SYN_` ids in export ID columns |
| 5 | Foreign keys satisfy referential integrity | ✅ | InnoDB foreign keys on every link (`schema/schema.sql`); hard checks: no grasp without observation/scene, no dangling `ingest_run_id`, no grasp/scene pair missing from `scene_objects` |
| 6 | Row counts at input, selected, loaded, rejected, final-export stages | ✅ | `docs/validation_report.md`: parsed 153,835 → selected/loaded 76,918 → rejected 0 ("Stage counts per ingest run"), and rows written per export file ("Export stage"); the same stages are in `docs/VALIDATION_LOG.csv` (`import`, `load`, `export`) |
| 7 | Duplicate re-import is idempotent | ✅ | The reference run imported twice: 2 `ingest_runs` rows, 0 data rows changed; hard checks "duplicate grasp natural keys" = 0 and "same file path with different SHA-256 across runs" = 0 |
| 8 | Coordinates, frames and units recorded or marked unknown | ✅ | `pose_from_frame = gripper`, `pose_to_frame = depth_image`, `translation_unit = px`; the unit is named in each pose JSON key (depth in m, angle in rad); the undocumented `camera_poses` frame is stored verbatim and flagged (`docs/data_quality.md` #6, `docs/decisions.md` #2) |
| 9 | Geometry scale paths present, or missingness documented | ✅ (documented missing) | Dex-Net 2.1 doesn't distribute meshes; `mesh_relpath` is empty and the `team_4.csv` mesh reference is kept in `team_allocation` (`docs/data_quality.md` #4, `docs/decisions.md` #5) |
| 10 | No mass, friction or contact-force values fabricated | ✅ | Hard check "invented physical-property values (Dex-Net provides none)" = 0 |
| 11 | Every object has mass, density and friction rows; NULL with `not_provided_by_source` / `not_stated_in_source` | ✅ | 729 objects × 3 = 2,187 `object_physical_properties` rows, all NULL, `value_state = not_provided_by_source`, `unit_status = not_stated_in_source`; hard check "objects without exactly 3 physical-property rows" = 0 |
| 12 | Scene, pile and observation links follow the contract (every Dex-Net grasp linked to its datapoint) | ✅ | 76,918 observations, one per grasp; 20,620 piles (`dexnet21_pile`); 37,532 `scene_objects` rows; hard checks on observation refs, scene id format and missing links = 0 |
| 13 | Every BODex grasp has three configuration rows; joint arrays in `hand_joints` order; quaternions w-first | n/a (Dex-Net) | Dex-Net 2.1 has no hand configurations, so `grasp_configurations` is empty and `grasp_configurations_export.csv` is header-only (contract §16). The hand-joint reference rows are still seeded from the contract MJCFs (`schema/seed_hand_joints.sql`) |
| 14 | Only contract controlled values used | ✅ | CHECK constraints on vocabulary columns (`schema/schema.sql`); hard check "controlled values outside the contract" = 0; seed rows spelled as in contract §12 (`schema/seed_reference_data.sql`) |
| 15 | Every exported `gripper_id` is a contract gripper ID | ✅ | `gripper_id` values come from the contract seed rows; hard check "controlled values outside the contract (gripper, …)" = 0; `etl/export.py` also fails if a key column holds a bare integer (surrogate-id leak) |
| 16 | Metric semantics: the Dex-Net 2.1 label is not a success label | ✅ | `dexnet21_supervisor_label` is defined as "planned by the supervisor", not success (`metric_definitions`); no query merges metrics or reports a success rate (`sql/queries.sql` Q3 uses one metric only); hard check "metrics from another dataset attached to a Dex-Net grasp" = 0. (`bodex_sim_pass_6dir` doesn't apply to Dex-Net) |
| 17 | Validity flags stored in `grasp_validity_flags`, separate from metrics, for every grasp | ✅ | `load_pose_finite` and `load_planar_params_complete` × 76,918 grasps (153,836 rows); hard check "grasps without both load-time validity flags" = 0 |
| 18 | Every data row references an ingest run (UUIDv4); every file read is listed with SHA-256 | ✅ | `ck_run_uuid` CHECK; hard checks "data rows with dangling ingest_run_id" = 0 and "grasp source files not recorded in ingest_run_files" = 0 |
| 19 | All asset paths relative and reproducible; missing external assets flagged | ✅ | Hard check "absolute paths stored" = 0; "observations whose depth tensor is not a recorded asset" = 0; missing meshes flagged (#9) |
| 20 | Query tests run; at least two views | ✅ | `sql/queries.sql` (A–H, Q1–Q12); 3 analysis views plus 6 export views (`sql/views.sql`); the end-to-end test in `tests/test_dexnet.py` runs every statement |
| 21 | Six exports reconstruct IDs, label meaning, properties, scene links, configurations, flags, asset paths and lineage | ✅ | `exports/*.csv`: headers byte-identical to `templates/`; `etl/export.py` checks the row count against the view, unique natural keys and that every `ingest_run_id` resolves |
| 22 | Every object's split matches the instructor's assignment; all grasps of an object share it | ✅ | 581 train / 73 val / 75 test objects, exactly as in `allocation/team_4.csv`; hard check "objects without a split assignment" = 0; each grasp inherits its object's split. (BODex `source_official_split` doesn't apply) |

## Claims we don't make (§19)

- The supervisor label is not a measured or simulated success rate. We don't report "x% succeed".
- Robust epsilon is not proof of force closure, and we don't call it one.
- We have no contact-force, mass or friction labels, and we don't claim any.
- The dataset files aren't redistributed: they aren't in the repo or the ZIP, and the licence is recorded as unknown (§22).
