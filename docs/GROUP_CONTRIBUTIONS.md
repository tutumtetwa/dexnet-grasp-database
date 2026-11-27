# Group contributions (Team 4)

Team: Saron Gebremichael, Tutu Mtetwa, Eyael Lera. Dataset: Dex-Net 2.1.

Each member can explain at least one SQL query and one integrity check (Project Instructions §7, §21).

## Owners

| Area | Owner | Files |
|---|---|---|
| Source acquisition, checksums, inventory, dataset profile | **Eyael Lera** | README §2, `etl/inventory.py`, `docs/SOURCE_INVENTORY.csv` |
| Schema, ERD, 3NF justification, reference seeds | **Tutu Mtetwa** | `schema/schema.sql`, `schema/seed_*.sql`, `docs/erd.md` / `erd.pdf`, `docs/design_3nf.md` |
| ETL import and provenance (ingest runs, idempotent rerun) | **Tutu Mtetwa** | `etl/import_dexnet.py`, `etl/dexnet_parse.py`, `etl/common.py` |
| SQL queries and views | **Saron Gebremichael** | `sql/queries.sql`, `sql/views.sql` |
| Validation, data-quality log, metric semantics | **Saron Gebremichael** | `etl/validate.py`, `docs/validation_report.md`, `docs/VALIDATION_LOG.csv`, `docs/data_quality.md` |
| Exports and template headers | **Eyael Lera** | `etl/export.py`, `templates/`, `exports/` |
| README, fresh-rebuild test, final package | **All three** | `README.md`, `docs/final_checklist.md`, `tools/make_submission.py` |
| Nov 12 presentation | Eyael (slides 1–3), Tutu (4–5), Saron (6–9) | slides and speaker notes |

## Query and check each member explains

| Member | SQL query | Integrity check |
|---|---|---|
| Eyael Lera | **Q6**: piles that contain the most of our objects (scene links) | **Loaded = allocated per object** (validation: "objects whose loaded datapoints != allocated datapoints" = 0) |
| Tutu Mtetwa | **Q11**: full lineage of one grasp (object → datapoint → file SHA-256 → ingest run) | **Idempotent rerun / SHA-256** (rerun changes 0 rows; a changed checksum stops the import) |
| Saron Gebremichael | **Q3**: share of grasps planned by the supervisor per subset (one metric only) | **Exactly 3 metric rows per grasp**, and the label is never read as success |

## Log of work done

Each member adds their own entries, in their own words, with evidence (commit hash, file or query label).

| Date | Member | What | Evidence |
|---|---|---|---|
| 2026-11-09 | Tutu | Repo scaffold: schema, reference seed, ETL framework, validation, export, queries, docs, tests | (pre-repo) |
| 2026-11-12 | Tutu | Allocation received (Team 4, Dex-Net 2.1). Dex-Net importer, inventory, queries, docs; full load 76,918/76,918, validation PASS, exports | commits 4c6e1f6, 75b9bd7 |
| 2026-11-12 | Tutu | Aligned schema, IDs, vocabulary and the six export headers with contract v1.1 (Project Instructions §12, §16); data dictionary, validation log, group report | commit 4178bf0 |
| 2026-11-12 | Eyael, Tutu, Saron | Nov 12 milestone presentation (slides 1–3 / 4–5 / 6–9) | slides at cs430-bodex-milestone.vercel.app |
| 2026-11-27 | Tutu | Matched the §18.1 folder tree (`schema/`, `docs/GROUP_CONTRIBUTIONS.md`), added `docs/QUALITY_CHECKLIST.md` (§19) and the exported-stage counts, fixed `pytest` from a fresh clone (`pytest.ini`), reran the full load and the fresh-rebuild test | see `git log` for 2026-11-27 |
