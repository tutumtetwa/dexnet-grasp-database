# Final go / no-go checklist (Project Instructions §24)

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Allocation CSV used unchanged; 100% of allocated objects/files loaded | ✅ | `allocation/team_4.csv` SHA-256 `b299d597…af08b6` = release `SHA256SUMS`; 729/729 objects, 76,918/76,918 datapoints (`docs/validation_report.md`, Q1) |
| 2 | Checksums recorded; no dataset files inside the ZIP | ✅ | `docs/SOURCE_INVENTORY.csv` (1,564 files), `ingest_run_files`; `tools/make_submission.py` refuses `.npz/.npy/.zip/.h5` and `data/` |
| 3 | Reference tables seeded with contract spellings only | ✅ | `schema/seed_reference_data.sql`, `schema/seed_hand_joints.sql`; `docs/CONTRACT_CHECK.md`: all values match `SHARED_DATABASE_CONTRACT.md` §4 |
| 4 | Ingest runs use UUIDv4; file hashes present; rejection log exists | ✅ | `ck_run_uuid` CHECK; `ingest_run_files`; `docs/rejection_log.csv` (header only: 0 rejected) |
| 5 | Idempotent rerun demonstrated (no duplicate natural keys) | ✅ | reference run imported twice: 2 run rows, 0 data rows changed; hard check "duplicate grasp natural keys" = 0 |
| 6 | All required validity flags written; metrics not rewritten by flags | ✅ | `load_pose_finite`, `load_planar_params_complete` × 76,918 grasps (query G) |
| 7 | Label meanings preserved; no cross-metric quality score | ✅ | `metric_definitions`; supervisor label = planned, not success; no query averages across metrics |
| 8 | Queries A–H, ≥8 own queries, ≥2 views present and smoke-tested | ✅ | `sql/queries.sql` (A–H, Q1–Q12), 3 analysis + 6 export views; `python -m etl.run_sql` and the end-to-end test run every statement; results in `docs/QUERY_RESULTS.md` |
| 9 | Six exports present; headers match templates; no surrogate IDs; empty files header-only | ✅ | `etl/export.py` checks header = template byte-for-byte and scans key columns for bare integers; `grasp_configurations_export.csv` is header only |
| 10 | README rebuild succeeds in a fresh environment | ✅ | `docs/fresh_rebuild_test.md`: clean clone, identical export content and checksums |
| 11 | ERD, data dictionary, inventory, validation report, group report, contributions included | ✅ | `docs/erd.pdf`, `docs/DATA_DICTIONARY.csv`, `docs/SOURCE_INVENTORY.csv`, `docs/validation_report.md`, `docs/VALIDATION_LOG.csv`, `docs/group_report.md`, `docs/GROUP_CONTRIBUTIONS.md` |
| 12 | No passwords, no absolute laptop paths, no `SYN_` rows | ✅ | `config.local.env` git-ignored; `tools/make_submission.py` scans every text file for absolute home-directory paths and every export ID column for `SYN_` ids; validation hard checks for SYN_ rows and absolute paths = 0 |
| 13 | Nov 12 slides/notes retained | ✅ | deck and speaker notes kept (presenter view) |
| 14 | Dec 1 deadline met; submission channel confirmed with the instructor | ⏳ | **To do by the team:** confirm the channel (still "to be confirmed" in §18), then upload `team4_cs430_final.zip` |

## Quality checklist (§19): items specific to Dex-Net

- Every Dex-Net grasp is linked to its datapoint (observation) and pile (scene). There are no orphans (hard checks).
- No mass, friction or force values were fabricated. Every object has 3 NULL property rows with `not_provided_by_source`.
- Frames and units are recorded: `gripper` → `depth_image`, `px`, with the unit in each JSON key. Undocumented camera frames are stored verbatim and flagged in `docs/data_quality.md`.
- Splits match the instructor's assignment, and every grasp inherits its object's split.
