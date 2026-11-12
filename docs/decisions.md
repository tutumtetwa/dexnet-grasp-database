# Design decisions (Team 4, Dex-Net 2.1)

The contract v1.1 document and the six export templates were not available to us, so the team decided each open point below and applied it consistently. If the instructor's contract or templates say otherwise, the "change point" column names the one place to edit.

| # | Topic | Decision | Why | Change point |
|---|---|---|---|---|
| 1 | Grasp key | `source_grasp_id = <subset>:<NNNNN>:<row>` (e.g. `eps_50:00012:417`), row 0-based, file number 5 digits | Lecture slide 12 format, verbatim | `etl/dexnet_parse.py::source_grasp_id` |
| 2 | Export columns | Our draft headers (25/14/9/10/13/16 columns, the lecture's counts), natural keys only | No templates were provided. The counts match the lecture. | Drop templates into `templates/`. `etl/export.py` then uses their headers and fails loudly on any missing column. |
| 3 | Planar pose storage | Separate 1:1 table `grasp_planar_poses`, one column per documented `hand_poses` value, units from the source README | Keeps the three pose representations apart; never converted | `sql/schema.sql` |
| 4 | Collision metric | `dexnet21_grasp_collision_metric`, continuous, no unit, direction `none` | Undocumented in the source README; the lecture says direction `none` and not a validity flag | `sql/seed_reference.sql` |
| 5 | Scenes | One scene per pile per subset: `<subset>:pile:<pile_id>`, kind `pybullet_heap`, member keys verbatim from `pile_id_mappings.json`. `scene_objects` and `scene_links_export.csv` list only our allocated objects. | Pile ids restart per subset. Team 1 derives the same ids, so piles merge. | `etl/import_dexnet.py` |
| 6 | Observations | One per datapoint (`depth_image_tf_32x32`), referencing the depth tensor file and row. Camera intrinsics and pose stored verbatim as JSON. | No large raw media; camera frame is undocumented | `etl/import_dexnet.py` |
| 7 | Property variant | One variant named `none` per object, so 3 NULL rows (`mass`, `density`, `friction`) per object | Dex-Net objects have no scales or variants; NULL policy requires the rows | `etl/import_dexnet.py::NO_VARIANT` |
| 8 | Supervisor label | Metric `dexnet21_supervisor_label`, binary, direction `none` | "Planned by the supervisor" is not a quality ranking or success (lecture slide 5) | `sql/seed_reference.sql` |
| 9 | Proof of 100% load | `team_allocation` stores the instructor's exact per-object counts. Import and validation fail unless every object matches. | Turns "we loaded everything" into a checkable fact | `sql/schema.sql`, `etl/validate.py` |
| 10 | Large export | `export_manifest.csv` (102 MB) is committed as a byte-identical `.csv.gz` | GitHub rejects files over 100 MB | Put the plain CSV in the course ZIP (`gunzip -k`) |
| 11 | Rerun semantics | Rerun = new run row, no data row touched. A changed file SHA-256 stops the import; rebuild from scratch. | Lecture slide 17 | `etl/import_dexnet.py` |
| 12 | Depth tensors | Checksummed and recorded in `ingest_run_files` (rows 0 = referenced, not parsed) | Provenance for every file an observation points to | `etl/import_dexnet.py` |
| 13 | Physical-property units | `unit` NULL, `unit_status = not_stated_in_source` | No values exist, so no units | — |
| 14 | BODex/ACRONYM seed rows | Kept the names the lecture states, so all eight team databases share reference rows | Merge compatibility | `sql/seed_reference.sql` |
