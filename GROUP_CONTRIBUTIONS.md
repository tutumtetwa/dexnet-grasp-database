# Group contributions (Team 4)

Team: Saron Gebremichael, Tutu Mtetwa, Eyael Lera. Dataset: Dex-Net 2.1.

Each member must be able to explain at least one SQL query and one integrity check (lecture, slide 7).

## Owners (edit to match what you agree)

| Area | Owner |
|---|---|
| Schema, ERD, 3NF write-up (`sql/schema.sql`, `docs/erd.md`, `docs/design_3nf.md`) | TBD |
| ETL: download, inventory, import (`etl/`) | TBD |
| Validation and data-quality log (`etl/validate.py`, `docs/data_quality.md`) | TBD |
| SQL queries and views (`sql/queries.sql`, `sql/views.sql`) | TBD |
| Exports, README, final packaging | TBD |

## Query and check each member will explain

| Member | SQL query | Integrity check |
|---|---|---|
| Saron | TBD (e.g. Q3 supervisor share per subset) | TBD (e.g. 3 metric rows per grasp) |
| Eyael | TBD (e.g. Q6 piles with most of our objects) | TBD (e.g. loaded = allocated per object) |
| Tutu | TBD (e.g. Q11 lineage of one grasp) | TBD (e.g. idempotent rerun / SHA-256) |

## Log of work done

Fill this in as work happens, in your own words, with evidence (commit hash, file or query label) for each entry.

| Date | Member | What | Evidence |
|---|---|---|---|
| 2026-11-09 | Tutu | Repo scaffold: schema, reference seed, ETL framework, validation, export, queries, docs, tests | (pre-repo) |
| 2026-11-12 | Tutu | Allocation received (Team 4, Dex-Net 2.1). Dex-Net importer, inventory, queries, docs; full load 76,918/76,918, validation PASS, exports | commits 4c6e1f6, 75b9bd7 |
| 2026-11-12 | Tutu | Aligned schema, IDs, vocabulary and the six export headers with contract v1.1 (Project Instructions §12, §16); data dictionary, validation log, group report | commit 4178bf0 |
