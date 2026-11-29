# Fresh-rebuild test (Project Instructions §18.2)

**Latest run:** 2026-11-28 · **Commit tested:** `1bb6b95` (code at tag `reference-run` = `4a56aba`, aligned with `SHARED_DATABASE_CONTRACT.md`), from a fresh `git clone`. Earlier runs on 2026-11-12 (`cf5ff4f`), 2026-11-27 (`fb6dd0f`) and 2026-11-28 (`4fc1d78`, `f5a3216`) gave the same results.

Procedure, following **only** `README.md`:

1. Clean clone, new virtualenv, `pip install -r requirements.txt`, `config.local.env` from `config.example.env`, and an **empty database** (`grasp_db_fresh`).
2. Archive `dexnet_2.1.zip` with SHA-256 verified as `a5cc862e…b25b`, then extracted with the README's `unzip` commands.
3. `etl.build_db` → `etl.inventory` → `etl.import_dexnet` → `etl.validate` → `etl.run_sql sql/queries.sql` → `etl.export` → `tools/gen_data_dictionary.py` → `tools/gen_query_doc.py` → `tools/gen_erd.py` → `tools/check_contract.py` → `pytest` (unit, then `GRASP_DB_TESTS=1` end-to-end).

Results compared with the committed reference run:

| Check | Result |
|---|---|
| Import | 153,835 parsed · **76,918 loaded** · 0 rejected |
| Validation | **PASS** (all hard checks 0) |
| `sql/queries.sql` | 35 statements ran without error |
| Query spot-check (`docs/QUERY_RESULTS.md`) | PASS; every query result identical except the run UUID |
| Tests | `pytest -q`: 7 passed, 2 skipped (DB tests off); end-to-end: **9 passed** |
| `docs/SOURCE_INVENTORY.csv` | **byte-identical** (all 1,564 SHA-256 values match) |
| `docs/DATA_DICTIONARY.csv` | **byte-identical** (203 columns, all described) |
| `docs/CONTRACT_CHECK.md` | **byte-identical**: 101 / 101 contract checks match |
| `docs/erd.md` | **byte-identical** (22 tables, 42 relationships) |
| `export_manifest.csv` | header identical · 230,754 rows · **same content in the same order** (ignoring the per-run `ingest_run_id`) |
| `object_properties_export.csv` | header identical · 2,187 rows · same content, same order |
| `scene_links_export.csv` | header identical · 37,532 rows · same content, same order |
| `grasp_validity_export.csv` | header identical · 153,836 rows · same content, same order |
| `grasp_configurations_export.csv` | header identical · 0 rows (header only) |
| `ingest_runs_export.csv` | header identical · 1,564 rows (1 run; the reference has 3,128 from 2 runs, because it was imported twice to show idempotence; new UUID and timestamps by design) |

Exports are ordered by their natural keys, so a second export of the same database is byte-identical (checked on the reference database). The README never asks for an absolute path.
