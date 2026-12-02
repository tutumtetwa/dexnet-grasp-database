# Tutu Mtetwa: what I own and can explain

Project Instructions §21: every member can explain one SQL query and one integrity check aloud.

## My part of the project

I own the schema (`schema/schema.sql`) and the importer (`etl/import_dexnet.py`). The importer opens `dexnet_2.1.zip` without unpacking it to disk, reads the tensor files for the three subsets (eps_10, eps_50, eps_90), keeps only the 76,918 datapoints allocated to Team 4 in `allocation/team_4.csv`, and loads each one as an object → pile (scene) → observation → grasp, with its planar pose, three metric rows and two validity flags.

One decision I made: a grasp's natural key is `(dataset_code, source_grasp_id)`, where `source_grasp_id` is `<subset>:<file number>:<row>` (for example `dexnet_2.1_eps_10:00000:134`). Dex-Net has no grasp IDs of its own, so this points straight back to the exact row in the exact file, and it's the contract's natural key, so the eight team databases can merge without collisions.

One thing I found: the archive holds 153,835 datapoints in total, but only 76,918 are ours, so the importer has to filter by object key. The reference run shows parsed 153,835, loaded 76,918, rejected 0.

## My SQL query: Q11 (full lineage of one grasp)

Q11 answers "where exactly did this grasp come from?" It takes the first grasp of our spot-check object `1053d2629557ac822187df09898670a9` and joins `grasps` → `objects` → `observations` → `ingest_runs` → `ingest_run_files`.

The result is one row: grasp `dexnet_2.1_eps_10:00000:134` came from row 134 of `dexnet_2.1_eps_10/tensors/hand_poses_00000.npz`, whose SHA-256 starts `ac653429…`, and its depth image is in `depth_ims_tf_table_00000.npz`. It was loaded by `etl/import_dexnet.py` at commit `4a56aba65a0b` on MySQL 8.4.13. So anyone can go from a row in our database back to the original file and prove it's the same file.

## My integrity check: Idempotent rerun / SHA-256

This check makes sure that running the import twice doesn't duplicate or change anything. The importer uses the natural keys with upserts, and every run records each file it read with its SHA-256 in `ingest_run_files`.

In the reference run we imported twice on purpose. There are 2 `ingest_runs` rows (Q12), both loading 76,918, but the grasp count is still 76,918. In `etl/validate.py` / `docs/validation_report.md`, "duplicate grasp natural keys" = 0 and "same file path with different SHA-256 across runs" = 0. That last one also proves the source files didn't change between runs.
