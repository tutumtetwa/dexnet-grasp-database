# CS 430 Multi-Source Robotic Grasping Database: Team 4 (Dex-Net 2.1)

**Team 4:** Saron Gebremichael · Tutu Mtetwa · Eyael Lera
**Dataset family:** Dex-Net 2.1 (UC Berkeley bin-picking dataset)
**Allocation:** `allocation/team_4.csv` from `student_allocation_release_2026-11-05`: 729 objects, 76,918 datapoints (581 train / 73 val / 75 test objects)

This repo loads **100% of our allocation** into MySQL 8 from the official archive. The load is reproducible and idempotent, and every row keeps full provenance: ingest UUID, relative file path and SHA-256. The repo also validates the data, runs the required queries, and writes the six contract export CSVs.

| Result of the reference run | |
|---|---|
| Allocated datapoints loaded | **76,918 / 76,918** (0 rejected) |
| Allocated objects loaded | **729 / 729**, each with exactly its allocated count |
| Validation | **PASS** (21 hard checks = 0) · see `validation_report.md` |
| Rerun | adds a run record; 0 data rows changed |
| Exports | 6 CSVs in `exports/` (the manifest is gzipped, see `exports/README.md`) |

> Dataset files are **not** in this repo. Download them from the official source below.

## 1. Environment

| Component | Version tested |
|---|---|
| MySQL | 8.4.13 (any 8.0.16+ works; CHECK constraints must be enforced) |
| Python | 3.10 |
| Python packages | `requirements.txt` (numpy 1.26.4, PyMySQL 1.1.1, pytest 8.3.3) |
| OS | macOS 26 (also works on Ubuntu 22.04) |

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # set MYSQL_HOST/PORT/USER/PASSWORD; .env is git-ignored
```

Start MySQL 8 any way you like, for example:

```bash
docker run -d --name grasp-mysql -p 3306:3306 -e MYSQL_ALLOW_EMPTY_PASSWORD=yes mysql:8.4
# or: brew install mysql@8.4 && brew services start mysql@8.4
```

## 2. Get the source data (official archive, verify the checksum)

| File | Bytes | SHA-256 |
|---|---:|---|
| `dexnet_2.1.zip` | 678,345,647 | `a5cc862eb53af3084d5683cc99ab6aaf7d4c68a04969364aa8699229e417b25b` |

Source: <https://drive.google.com/file/d/1wuE83kMUteGhydJ5ZvmWxPnQGO2P4fXZ/view> (link and checksum from the instructor's allocation README).

```bash
mkdir -p data/dexnet_download data/dexnet
curl -L -o data/dexnet_download/dexnet_2.1.zip \
  "https://drive.usercontent.google.com/download?id=1wuE83kMUteGhydJ5ZvmWxPnQGO2P4fXZ&export=download&confirm=t"
shasum -a 256 data/dexnet_download/dexnet_2.1.zip      # must equal a5cc862e…b25b

cd data/dexnet
unzip -q ../dexnet_download/dexnet_2.1.zip 'dexnet_2.1/README.txt' 'dexnet_2.1/dexnet_2.1_eps_*.zip'
for s in 10 50 90; do
  unzip -q dexnet_2.1/dexnet_2.1_eps_$s.zip "dexnet_2.1_eps_$s/tensors/*" \
        "dexnet_2.1_eps_$s/pile_id_mappings.json" "dexnet_2.1_eps_$s/config.json"
done
cd ../..
```

That gives `data/dexnet/dexnet_2.1_eps_{10,50,90}/tensors/<attribute>_<NNNNN>.npz`. All tensors load with `allow_pickle=False`.

The allocation file is already in `allocation/team_4.csv` (SHA-256 `b299d597…af08b6`, matching the release's `SHA256SUMS`).

## 3. Build, import, validate, query, export (exact order)

```bash
python -m etl.build_db                                   # DROPS + recreates grasp_db: schema, reference seed, views
python -m etl.inventory --data-root data/dexnet --allocation allocation/team_4.csv \
       --archive data/dexnet_download/dexnet_2.1.zip --out docs/source_inventory.csv
python -m etl.import_dexnet --data-root data/dexnet --allocation allocation/team_4.csv
python -m etl.validate                                   # writes validation_report.md; exit 1 on a hard failure
mysql -h 127.0.0.1 -P 3306 -u root grasp_db < sql/queries.sql   # A–H + our Q1–Q12
python -m etl.export --out exports                       # six CSVs + reload check (+ .gz if > 95 MB)
pytest -q                                                # unit tests (GRASP_DB_TESTS=1 adds end-to-end)
```

The import takes about 1 minute. It reads all 153,835 datapoints in the archive and keeps the 76,918 whose `grasped_obj_keys` value is in `team_4.csv`. The tensors mix Team 1's and Team 4's objects.

**Idempotence:** running `import_dexnet` again adds a new `ingest_runs` row and changes no data row. If a source file's SHA-256 differs from an earlier run, the importer stops. In that case, rebuild with `etl.build_db` and import again. If any allocated object doesn't load exactly its allocated datapoint count, the import fails.

**Fresh-rebuild test:** on a clean machine, follow this README top to bottom. Then compare `validation_report.md` (counts) and `docs/source_inventory.csv` (checksums) with the committed versions.

## 4. Reading the validation report

- **Hard checks** must all be 0. They cover 100% allocation coverage, exact per-object counts, duplicate keys, 3 metrics per grasp, a planar pose and an observation for every grasp, scene links, split and property rows, no invented values, provenance (files recorded, checksums stable, no dangling ingest ids), no `SYN_` rows and no absolute paths.
- **Per-grasp validity flags** (`load_pose_finite`, `load_planar_params_complete`) are counts. A failed flag would keep the grasp and its metrics.
- **Dataset-level checks** are observations we report but never "fix" (see `docs/data_quality.md`): label vs the README's 0.002 threshold, the undocumented collision metric, and key formats.

## 5. Repository map

| Path | What |
|---|---|
| `sql/schema.sql` | 20 contract tables plus 2 of our own (`grasp_planar_poses`, `team_allocation`), keys and CHECK constraints |
| `sql/seed_reference.sql` | fixed reference rows (datasets, grippers, hands, metrics, protocols, checks) |
| `sql/views.sql` | 3 analysis views and 6 export views |
| `sql/queries.sql` | required A–H plus 12 of our own |
| `etl/` | `build_db`, `inventory`, `import_dexnet`, `dexnet_parse`, `validate`, `export`, `common` |
| `tests/` | unit tests; `GRASP_DB_TESTS=1` runs import → rerun → validate → export on a throwaway DB |
| `docs/` | ERD, 3NF write-up, data dictionary, data-quality log, decisions, source inventory |
| `validation_report.md` | output of the reference run |
| `exports/` | the six CSVs |
| `allocation/team_4.csv` | the instructor's allocation (unchanged) |
| `GROUP_CONTRIBUTIONS.md` | who did what |

## 6. Rules we follow (lecture and contract v1.1)

- `dexnet21_supervisor_label` = "planned by the Dex-Net 2.0 supervisor", **not success**. Robust epsilon is stored raw; 0.002 is metadata.
- Metrics are never merged, averaged together or turned into one score. Each keeps its own name, unit and direction.
- Planar image-space grasps are never converted to 6-DoF.
- Dex-Net has no per-object mass, density or friction. These are NULL with `not_provided_by_source`, and `friction_coef` in `config.json` is a metric parameter.
- Splits come exactly from `team_4.csv` (`primary_object_split_v1`). Nothing is recomputed.
- Global keys use `dataset_code` plus source ids. `AUTO_INCREMENT` ids never leave the database.
- The repo contains no dataset files, credentials or absolute paths.

## Citation

Jeffrey Mahler and Ken Goldberg. *Learning Deep Policies for Robot Bin Picking by Simulating Robust Grasping Sequences.* CoRL 2017.
