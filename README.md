# CS 430 Multi-Source Robotic Grasping Database: Team 4 (Dex-Net 2.1)

**Team 4:** Saron Gebremichael · Tutu Mtetwa · Eyael Lera
**Dataset family:** Dex-Net 2.1 (UC Berkeley AUTOLAB bin-picking datasets)
**Allocation:** `allocation/team_4.csv` (release 2026-11-05): 729 objects, 76,918 datapoints, 581 train / 73 val / 75 test objects
**Contract:** `SHARED_DATABASE_CONTRACT.md` v1.1 (instructor file, published 2026-11-28; same rules as *CS430 Project Instructions* §12 and §16). `docs/CONTRACT_CHECK.md` compares our database and templates with it value by value.

This repo loads **100% of our allocation** into MySQL 8 from the official archive. The load is reproducible and idempotent, and every row has provenance: an ingest UUID, a relative file path and a SHA-256. The repo also validates the data, runs the required SQL, and writes the six research exports with headers byte-identical to the contract templates.

| Reference run | |
|---|---|
| Allocated datapoints loaded | **76,918 / 76,918**, 0 rejected |
| Allocated objects loaded | **729 / 729**, each with exactly its allocated count |
| Validation | **PASS**: all hard checks = 0 (`docs/validation_report.md`, `docs/VALIDATION_LOG.csv`) |
| Rerun | adds a run record; 0 data rows changed |
| Exports | 6 CSVs, headers = `templates/RESEARCH_EXPORT_*_TEMPLATE.csv` |

> No dataset files are in this repo. Download them from the official source (§2).

## Who worked on what

| Member | Owns | Files | Query they explain | Integrity check they explain |
|---|---|---|---|---|
| **Tutu Mtetwa** | Database design and import | `schema/schema.sql`, `etl/import_dexnet.py`, `etl/build_db.py`, `docs/design_3nf.md`, `docs/erd.pdf` | Q11: full lineage of one grasp back to its source file and SHA-256 | Idempotent rerun / SHA-256 unchanged across runs |
| **Saron Gebremichael** | SQL and data quality | `sql/queries.sql`, `sql/views.sql`, `etl/validate.py`, `docs/QUALITY_CHECKLIST.md`, `docs/QUERY_RESULTS.md` | Q3: share of grasps planned by the supervisor per subset | Exactly 3 metric rows per grasp; the label is not a success label |
| **Eyael Lera** | Source, reproducibility and exports | `etl/inventory.py`, `etl/export.py`, `docs/SOURCE_INVENTORY.csv`, `exports/`, README §2–3, `docs/fresh_rebuild_test.md` | Q6: piles that contain the most of our objects | Loaded = allocated datapoints for every object |

Each member's own explanation is in `docs/member_notes/`, and the detailed log is in `docs/GROUP_CONTRIBUTIONS.md`.

## 1. Environment

| Component | Version tested |
|---|---|
| MySQL | 8.4.13 (8.0.29+ works) |
| Python | 3.10 |
| Packages | `requirements.txt` (numpy 1.26.4, PyMySQL 1.1.1, pytest 8.3.3) |
| OS | macOS 26; also Ubuntu 22.04 |

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp config.example.env config.local.env     # set MYSQL_* values; config.local.env is git-ignored
```

Any MySQL 8 server works. Create a user for the project once, as the MySQL admin (`etl.build_db` drops and recreates `grasp_db`, and the end-to-end test uses `grasp_db_test`, so the user needs rights on both):

```sql
CREATE USER 'cs430'@'%' IDENTIFIED BY 'choose_a_password';
GRANT ALL PRIVILEGES ON grasp_db.*      TO 'cs430'@'%';
GRANT ALL PRIVILEGES ON grasp_db_test.* TO 'cs430'@'%';
```

Then put that user and password in `config.local.env`. For a throwaway server you can skip the user and use root instead, e.g. `docker run -d -p 3306:3306 -e MYSQL_ALLOW_EMPTY_PASSWORD=yes mysql:8.4` with `MYSQL_USER=root` and an empty `MYSQL_PASSWORD=`. Every step below reads `config.local.env`, so no command needs a password typed in.

## 2. Get the source data

| File | Bytes | SHA-256 |
|---|---:|---|
| `dexnet_2.1.zip` | 678,345,647 | `a5cc862eb53af3084d5683cc99ab6aaf7d4c68a04969364aa8699229e417b25b` |

Instructor download location: <https://drive.google.com/file/d/1wuE83kMUteGhydJ5ZvmWxPnQGO2P4fXZ/view>

```bash
mkdir -p data/dexnet_download data/dexnet
curl -L -o data/dexnet_download/dexnet_2.1.zip \
  "https://drive.usercontent.google.com/download?id=1wuE83kMUteGhydJ5ZvmWxPnQGO2P4fXZ&export=download&confirm=t"
shasum -a 256 data/dexnet_download/dexnet_2.1.zip         # must equal a5cc862e…b25b (Linux: sha256sum)
unzip -l data/dexnet_download/dexnet_2.1.zip              # dry-run listing

cd data/dexnet
unzip -q ../dexnet_download/dexnet_2.1.zip 'dexnet_2.1/README.txt' 'dexnet_2.1/dexnet_2.1_eps_*.zip'
for s in 10 50 90; do
  unzip -q dexnet_2.1/dexnet_2.1_eps_$s.zip "dexnet_2.1_eps_$s/tensors/*" \
        "dexnet_2.1_eps_$s/pile_id_mappings.json" "dexnet_2.1_eps_$s/config.json" "dexnet_2.1_eps_$s/config.yaml"
done
cd ../..
```

The result is `data/dexnet/dexnet_2.1_eps_{10,50,90}/tensors/<field>_<NNNNN>.npz`, plus the three inner subset ZIPs and the README under `data/dexnet/dexnet_2.1/`. Every tensor loads with `allow_pickle=False`. `corl2017_experiments.zip` isn't needed.

## 3. Build, import, validate, query, export (exact order)

```bash
python -m etl.build_db             # DROP + CREATE grasp_db: schema, contract seed rows, hand joints, views
python -m etl.inventory --data-root data/dexnet --allocation allocation/team_4.csv \
       --archive data/dexnet_download/dexnet_2.1.zip --out docs/SOURCE_INVENTORY.csv
python -m etl.import_dexnet --data-root data/dexnet --allocation allocation/team_4.csv \
       --archive data/dexnet_download/dexnet_2.1.zip
python -m etl.validate             # docs/validation_report.md + docs/VALIDATION_LOG.csv; exit 1 on failure
python -m etl.run_sql sql/queries.sql   # A–H, Q1–Q12 (35 statements); exit 1 on any error
python -m etl.export --out exports  # six CSVs; header = template, reload + key checks; adds 'exported' counts to the validation report
python tools/gen_data_dictionary.py # docs/DATA_DICTIONARY.csv (fails if a column has no description)
python tools/gen_query_doc.py       # docs/QUERY_RESULTS.md: each query's tables, columns, rows + object spot-check
python tools/gen_erd.py             # docs/erd.md + docs/erd.html (print erd.html to docs/erd.pdf)
python tools/check_contract.py path/to/SHARED_DATABASE_CONTRACT.md   # docs/CONTRACT_CHECK.md; exit 1 on any mismatch
pytest -q                           # unit tests (no database needed)
GRASP_DB_TESTS=1 pytest -q          # adds the end-to-end test on a separate grasp_db_test database (synthetic fixture;
                                    # it never touches grasp_db, docs/ or exports/)
```

The import takes about one minute. It reads all 153,835 datapoints and keeps the 76,918 whose `grasped_obj_keys` value is in `team_4.csv`; the tensors mix Team 1's and Team 4's objects. Allocated rows that can't be stored are written to `docs/rejection_log.csv` (the reference run has none).

**Idempotence.** Running the import again records a new run and changes no data row. If a source file's SHA-256 has changed since an earlier run, the import stops; rebuild with `etl.build_db`. The import also fails if any allocated object doesn't load exactly its allocated count.

**Fresh-rebuild test (§18.2).** Latest run in `docs/fresh_rebuild_test.md`: a clean clone following only this README gives identical inventory and export content.

**Final package (§18).** `python tools/make_submission.py` builds `dist/team4_cs430_final.zip` from the committed files only, with the plain `export_manifest.csv` restored. It refuses to build if the package would contain dataset files, local config, absolute paths or `SYN_` rows, or if any export header differs from its template. The go/no-go status is in `docs/final_checklist.md`.

## 4. Reading the validation report

- **Hard checks** (all must be 0) cover 100% allocation coverage and exact per-object counts, contract ID formats, contract vocabulary, three metrics per grasp, a planar pose and observation per grasp, scene links, splits, property rows, no invented values, depth assets recorded, provenance (files recorded, stable checksums, no dangling ingest ids), no `SYN_` rows and no absolute paths.
- **Validity flags** (`load_pose_finite`, `load_planar_params_complete`) are reported as counts. A failed flag would keep the grasp and its metrics.
- **Dataset-level checks** are reported, never "fixed" (`docs/data_quality.md`).

## 5. Repository map

| Path | What |
|---|---|
| `schema/schema.sql` | 20 contract tables plus `grasp_planar_poses` and `team_allocation`, with keys and CHECK constraints |
| `schema/seed_reference_data.sql`, `schema/seed_hand_joints.sql` | contract reference rows (exact spellings); hand joints generated from the contract MJCFs |
| `sql/views.sql` | 3 analysis views and 6 export views (exact template columns) |
| `sql/queries.sql` | contract queries A–H and 12 of our own |
| `etl/` | `build_db`, `inventory`, `import_dexnet`, `dexnet_parse`, `validate`, `run_sql`, `export`, `common` |
| `tools/` | generators for the data dictionary, query results, ERD and hand-joint seed; `make_submission.py` (final ZIP) |
| `templates/` | the six `RESEARCH_EXPORT_*_TEMPLATE.csv` header files (contract §7; checked by `tools/check_contract.py`) |
| `docs/` | `CONTRACT_CHECK.md`, `QUALITY_CHECKLIST.md`, `QUERY_RESULTS.md`, `group_report.md`, `erd.pdf`/`erd.md`, 3NF, decisions, data quality, `SOURCE_INVENTORY.csv`, `DATA_DICTIONARY.csv`, `VALIDATION_LOG.csv`, `validation_report.md`, `rejection_log.csv`, `fresh_rebuild_test.md`, `final_checklist.md` |
| `exports/` | the six research CSVs (manifest gzipped, see `exports/README.md`) |
| `allocation/team_4.csv` | the instructor's allocation (unchanged) |
| `docs/GROUP_CONTRIBUTIONS.md` | who did what, with evidence |

## Citation and terms

Mahler and Goldberg, *Learning Deep Policies for Robot Bin Picking by Simulating Robust Grasping Sequences*, CoRL 2017. The Dex-Net 2.1 README has no licence statement, so the licence is recorded as unknown and the data isn't redistributed.
