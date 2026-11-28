# Data-quality log (Team 4, Dex-Net 2.1)

Every issue below was measured on **our loaded allocation** (76,918 datapoints, the committed reference run; see `docs/validation_report.md` for its date) unless stated otherwise. We never change source values. We store them as given, flag them, and document them here.

| # | Issue | Evidence | Count | Decision |
|---|---|---|---|---|
| 1 | **The supervisor label is not "robust epsilon ≥ 0.002".** The Dex-Net README says to threshold `grasp_metrics` at 0.002 "to generate the 0-1 labels", but the `labels` tensor disagrees. | Q8 · validation report | 6,585 grasps have ε ≥ 0.002 with label 0; there are no label-1 grasps below 0.002 | Both stored raw under separate metric names. Labels mean "planned by the supervisor" (per the lecture and README), never success. |
| 2 | **The collision metric is undocumented** (`grasp_collision_metrics`, not described in the README). | Q9 | equals robust epsilon in 54,778 of 76,918 rows (71%) | Stored as `dexnet21_grasp_collision_metrics` with direction `none`. Not used as a validity flag. |
| 3 | **Object keys come in inconsistent formats.** Most are 32-character hex hashes, but 31-character hex keys (which look like a dropped leading zero) and short "named" keys also appear. `team_4.csv` notes "key format hex_hash / named". | validation report (key length table) | 85 named-format keys in our allocation; lengths from 2 to 32 | Keys stored verbatim. We never pad or merge keys, and never match objects across datasets. |
| 4 | **No meshes.** The source mesh database (`gqcnn_train_dataset_3dnet_kit.hdf5`) is not distributed. | `team_4.csv` mesh_reference | 729/729 | The mesh reference is recorded as given in `team_allocation`. No geometry is invented. |
| 5 | **No per-object physical properties.** `friction_coef` in `config.json` is a metric parameter. | source README, config | 729 objects × 3 properties | NULL, `not_provided_by_source`, `not_stated_in_source` |
| 6 | **The camera pose frame and value order are undocumented** (`camera_poses`: 7 values). | source README | 76,918 | Stored verbatim as JSON on the observation, with no interpretation. |
| 7 | **The tensors mix Team 1's and Team 4's objects.** | import log | 153,835 parsed, 76,918 ours | Filtered by `grasped_obj_keys` ∈ `team_4.csv`. 100% match on per-object and per-subset counts. |
| 8 | **The supervisor share tracks ε as designed:** 85.3% / 40.7% / 9.7% planned in eps_10 / 50 / 90. | Q3 | — | A sanity check that the subsets and labels are wired correctly. |
| 9 | **Validity flags:** all planar parameters are finite and complete. | validation report | 0 failures / 76,918 | Nothing rejected. |
