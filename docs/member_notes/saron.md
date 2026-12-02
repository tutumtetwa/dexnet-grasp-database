# Saron Gebremichael: what I own and can explain

Project Instructions §21: every member can explain one SQL query and one integrity check aloud.

## My part of the project

I own the SQL queries (`sql/queries.sql`) and the validation script (`etl/validate.py`). The queries answer the assignment's questions (A–H) plus our own analysis queries Q1–Q12. The validation script runs a list of hard checks, where each check is a SQL query that must return 0, and writes `docs/validation_report.md` and `docs/VALIDATION_LOG.csv`. If any check isn't 0, it fails.

One decision I checked: no query merges different metrics or reports a "success rate". Each metric means something different, so every query that uses a metric filters on exactly one `metric_name`.

One thing I found: the planar pose is stored twice, as columns in `grasp_planar_poses` and as JSON in `pose_params_json`. The first comparison flagged 12,902 rows, but it turned out MySQL's JSON parser can be off by the last digit of a float, so the check compares with a tiny tolerance (1e-12). After that it's 0.

## My SQL query: Q3 (share of grasps planned by the supervisor per subset)

Q3 asks: in each subset, what share of grasps were planned by the supervisor (the grasp planner) instead of being sampled randomly? It joins `grasp_metrics` → `metric_definitions` (to pick only `dexnet21_supervisor_label`) → `grasps` (to group by subset).

Our result:

| subset | grasps | supervisor-planned | % |
|---|---:|---:|---:|
| eps_10 | 8,233 | 7,025 | 85.33 |
| eps_50 | 17,402 | 7,086 | 40.72 |
| eps_90 | 51,283 | 4,962 | 9.68 |

That matches how Dex-Net 2.1 was built: epsilon is the share of random grasps, so the higher the epsilon, the lower the supervisor share. This is not a success rate, because the label only says who planned the grasp.

## My integrity check: Exactly 3 metric rows per grasp; the label is not success

Every Dex-Net grasp must have exactly three metric rows: the supervisor label, robust epsilon and the collision metric. In `etl/validate.py`, "grasps without exactly 3 Dex-Net metric rows" groups `grasp_metrics` by grasp and counts any that don't have 3. Our result is 0 (`docs/validation_report.md`).

Two more checks back this up: "supervisor label values other than 0/1" = 0, and "metrics from another dataset attached to a Dex-Net grasp" = 0. In `metric_definitions`, the label is defined as "planned by the supervisor", not "succeeded", so nobody merging the eight databases can read it as a success label by mistake.

_Reviewed and confirmed by Saron Gebremichael._
