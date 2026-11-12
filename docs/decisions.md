# Decisions and open questions (Team 4, Dex-Net 2.1)

Items marked **ASK** need an answer from the instructor or the contract v1.1 document. The code is written so each answer is a one-line change.

| # | Topic | What we did | Status |
|---|---|---|---|
| 1 | Grasp key | `source_grasp_id = <subset>:<NNNNN>:<row>` (e.g. `eps_50:00012:417`), row 0-based, file number 5 digits. It is unique on its own, and also unique per object. | Matches the lecture (slide 12) |
| 2 | Export columns | Draft columns sized to the lecture's counts (25/14/9/10/13/16). `etl/export.py` switches to the template headers automatically once they're in `templates/`. | **ASK**: get the six templates |
| 3 | Planar pose storage | Our own 1:1 table `grasp_planar_poses` with one column per documented `hand_poses` value. Never converted. | **ASK** whether the contract has a fixed table for planar params |
| 4 | Collision metric name | `dexnet21_grasp_collision_metric`, direction `none`, continuous, no unit | **ASK**: confirm the contract name |
| 5 | Scenes | One scene per pile per subset: `<subset>:pile:<pile_id>`, kind `pybullet_heap`, member keys verbatim from `pile_id_mappings.json`. `scene_objects` lists only our allocated objects. | **ASK** whether scene_links should include Team 1's pile members |
| 6 | Observations | One per datapoint (`depth_image_tf_32x32`), referencing the depth tensor file and row. Camera intrinsics and pose are stored verbatim as JSON. Images are not copied. | Matches "no large raw media" |
| 7 | Physical properties variant | Dex-Net has no variants, so we use one variant named `none`, giving 3 NULL rows per object. | **ASK**: confirm the variant token |
| 8 | Supervisor label direction | `none`: "planned by supervisor" is not a quality ranking | Per lecture slide 5 |
| 9 | Allocation table | `team_allocation` stores the instructor's exact counts so validation can prove the 100% load | Our design choice |
| 10 | Large export | `export_manifest.csv` is 102 MB, over GitHub's 100 MB limit. A byte-identical `.csv.gz` is committed instead (`gunzip -k`). | Submit the plain CSV in the course ZIP if required |
| 11 | Rerun semantics | Rerun = new run row, no data row touched. A changed file SHA-256 stops the import; rebuild from scratch. | Matches slide 17 |
| 12 | Depth tensors | Checksummed and recorded in `ingest_run_files` (rows 0 = referenced, not parsed) | Provenance for observations |
