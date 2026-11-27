# Fresh-rebuild test (Project Instructions §18.2)

**Latest run:** 2026-11-27 · **Commit tested:** `fb6dd0f` (fresh `git clone`, after moving to the §18.1 folder tree). An earlier run on 2026-11-12 at `cf5ff4f` gave the same results.

Procedure, following **only** `README.md`:

1. Clean clone, new virtualenv, `pip install -r requirements.txt`, `config.local.env` from `config.example.env`, and an **empty database** (`grasp_db_fresh`).
2. Archive `dexnet_2.1.zip` with SHA-256 verified as `a5cc862e…b25b`, then extracted with the README's `unzip` commands.
3. `etl.build_db` → `etl.inventory` → `etl.import_dexnet` → `etl.validate` → `sql/queries.sql` → `etl.export` → `pytest` (unit, then `GRASP_DB_TESTS=1` end-to-end).

Results compared with the committed reference run:

| Check | Result |
|---|---|
| Import | 153,835 parsed · **76,918 loaded** · 0 rejected |
| Validation | **PASS** (all hard checks 0) |
| `sql/queries.sql` | all statements ran without error |
| Tests | `pytest -q`: 7 passed, 2 skipped (DB tests off); end-to-end: **9 passed** |
| `docs/SOURCE_INVENTORY.csv` | **byte-identical** (all 1,564 SHA-256 values match) |
| Export stage in `validation_report.md` | exported = view count for all six files |
| `export_manifest.csv` | header identical · 230,754 rows · **content identical** (ignoring the per-run `ingest_run_id`) |
| `object_properties_export.csv` | header identical · 2,187 rows · content identical |
| `scene_links_export.csv` | header identical · 37,532 rows · content identical |
| `grasp_validity_export.csv` | header identical · 153,836 rows · content identical |
| `grasp_configurations_export.csv` | header identical · 0 rows (header only) |
| `ingest_runs_export.csv` | header identical · 1,564 rows (1 run; the reference has 3,128 from 2 runs, because it was imported twice to show idempotence; new UUID and timestamps by design) |

The README never asks for an absolute path.
