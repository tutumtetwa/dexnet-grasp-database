# Allocation (from the instructor)

`team_4.csv` is copied unchanged from `student_allocation_release_2026-11-05`. Its SHA-256 is `b299d5977cf86bc700a4089a272a40c4c89e3d1475a632e0ec6beaee06af08b6`, matching the release's `SHA256SUMS`.

- 729 rows, one per Dex-Net 2.1 object key (`unit_type = object`)
- `split`: 581 train / 73 val / 75 test (`primary_object_split_v1`), recorded exactly and never recomputed
- `est_grasps` is the exact datapoint count per object (76,918 in total). The importer fails unless every object loads exactly this many.

Don't edit this file. If the instructor reissues it, replace it, rebuild the database (`python -m etl.build_db`) and import again.
