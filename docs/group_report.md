# Group report: Team 4, Dex-Net 2.1

**Members:** Saron Gebremichael, Tutu Mtetwa, Eyael Lera
**Allocation:** `team_4.csv`: 729 Dex-Net 2.1 objects, 76,918 datapoints (581 train / 73 val / 75 test objects)
**Result:** 76,918 / 76,918 datapoints loaded from the official `dexnet_2.1.zip` (SHA-256 verified), 0 rejected. Validation passes, and the six exports match the contract templates.

## 1. Source

Dex-Net 2.1 (Mahler and Goldberg, CoRL 2017) is a simulated bin-picking dataset. Heaps of KIT/3DNet objects are simulated in pybullet, and a 5 cm ABB YuMi parallel-jaw gripper executes grasps. Each grasp is planned by the Dex-Net 2.0 supervisor with probability 1 − ε, and is a random antipodal grasp otherwise. The three subsets `dexnet_2.1_eps_10/50/90` hold 16,466 / 34,804 / 102,565 datapoints. Each datapoint is aligned across `tensors/<field>_NNNNN.npz` files by file number and row index. Our source inventory (`docs/SOURCE_INVENTORY.csv`) lists 1,564 files with their SHA-256, dtype and shape.

## 2. Design

The schema implements the contract's 20 logical tables and adds two team tables (ERD: `docs/erd.md`; every column: `docs/DATA_DICTIONARY.csv`):

- **`grasp_planar_poses`** keeps the six `hand_poses` values as typed columns with their documented units. A planar grasp is never converted to 6-DoF.
- **`team_allocation`** keeps the instructor's exact per-object counts, so "100% loaded" is a SQL check (validation, Q1).

**The joins.** A grasp references its object and gripper. Its datapoint is an observation, which references its pile (scene) and the depth tensor asset. Objects join to their split, so the split is inherited by every grasp and never copied. Metrics are long form, one row per (grasp, metric) with the meaning held in `metric_definitions`, so three differently meant values can't be mixed into one column.

**3NF.** Every non-key column depends on the whole key and nothing else (`docs/design_3nf.md`). The split depends on the object, pile facts on the pile, camera data on the observation, and metric semantics on the metric definition. Each of those lives in its own table. Four provenance columns are repeated on purpose because the contract defines them for every dataset; each has a hard check that keeps it equal to its source column (`docs/design_3nf.md`).

## 3. Import and provenance

`etl/import_dexnet.py` streams one tensor file group at a time, at most 1,000 rows. It keeps only allocated keys and commits per file. Each run starts with a UUIDv4 and records every file it reads (relative path, SHA-256, size) in `ingest_run_files` and `asset_files`. Inserts are upserts on natural keys, so a rerun adds a run record and changes no row. The import fails on duplicate allocation ids, a changed source checksum, a split that differs from the stored one, or any object that doesn't load exactly its allocated count.

## 4. What the metrics mean

| Metric | Meaning | Direction |
|---|---|---|
| `dexnet21_supervisor_label` | 1 = planned by the Dex-Net 2.0 supervisor, 0 = random antipodal. **Not success.** | binary |
| `dexnet21_robust_epsilon` | Robust epsilon (robust Ferrari-Canny, friction_coef 0.5). The 0.002 README threshold is metadata only. | higher |
| `dexnet21_grasp_collision_metrics` | Undocumented; raw value only | none |

No query averages across metrics or turns them into a score. The planner's share falls with ε as designed: **85.3% / 40.7% / 9.7%** for eps_10 / 50 / 90 (Q3).

## 5. Data-quality findings (details: `docs/data_quality.md`)

1. **The label isn't the README threshold.** 6,585 of our grasps have ε ≥ 0.002 but label 0, and no grasp with label 1 is below 0.002. That's consistent with "planned by the supervisor", not with a threshold. Both values are stored raw.
2. **The collision metric is undocumented.** It equals robust epsilon in 54,778 of 76,918 rows (71%).
3. **Key formats are inconsistent.** There are 32- and 31-character hex keys (a likely dropped leading zero) and 85 named keys, some containing `^`. All are stored verbatim. Keys from `pile_id_mappings.json` are never split on `_`.
4. **No meshes or physical properties** are distributed. The three property rows per object are NULL with `not_provided_by_source`, and `mesh_relpath` is empty.
5. **The camera pose frame is undocumented.** The values are stored verbatim on the observation.
6. **Piles mix splits:** 37,532 (pile, object) links. Depth images aren't split-pure, which matters for any later reuse.

## 6. Validation and SQL

`docs/validation_report.md` and `docs/VALIDATION_LOG.csv` record counts at every stage: parsed 153,835 → selected/loaded 76,918 → rejected 0 → exported (230,754 manifest rows). All hard checks are 0, and both load-time validity checks pass for every grasp. `sql/queries.sql` contains contract queries A–H, 12 of our own (Q1–Q12) and 3 analysis views plus 6 export views. A test runs every statement against a freshly loaded test database.

## 7. Reproducibility

`README.md` alone rebuilds everything: download, checksum, extract, build, import, validate, query, export. The committed outputs come from a rebuild on a clean working tree at the commit tagged `reference-run`, and each ingest run's `script_version` is that commit's hash.

## 8. What we don't claim

That a label of 1 means success. That the simulation measured physical success. Any object mass or friction. That depth images are split-pure.
