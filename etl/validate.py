"""Run integrity checks and write validation_report.md (Dex-Net 2.1, Team 4).

    python -m etl.validate [--report validation_report.md]

Exit code 1 if any HARD check fails. Per-grasp validity flags and the
dataset-level observations are reported as counts; a failed flag keeps the
grasp and its metrics (lecture slide 18).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from etl.common import REPO_ROOT, connect, utcnow

COUNTS = [
    ("objects", "SELECT COUNT(*) FROM objects"),
    ("team_allocation", "SELECT COUNT(*) FROM team_allocation"),
    ("split_assignments", "SELECT COUNT(*) FROM split_assignments"),
    ("object_physical_properties", "SELECT COUNT(*) FROM object_physical_properties"),
    ("scenes", "SELECT COUNT(*) FROM scenes"),
    ("scene_objects", "SELECT COUNT(*) FROM scene_objects"),
    ("observations", "SELECT COUNT(*) FROM observations"),
    ("grasps", "SELECT COUNT(*) FROM grasps"),
    ("grasp_planar_poses", "SELECT COUNT(*) FROM grasp_planar_poses"),
    ("grasp_metrics", "SELECT COUNT(*) FROM grasp_metrics"),
    ("grasp_validity_flags", "SELECT COUNT(*) FROM grasp_validity_flags"),
    ("grasp_configurations", "SELECT COUNT(*) FROM grasp_configurations"),
    ("asset_files", "SELECT COUNT(*) FROM asset_files"),
    ("ingest_runs", "SELECT COUNT(*) FROM ingest_runs"),
    ("ingest_run_files", "SELECT COUNT(*) FROM ingest_run_files"),
]
VALIDATION_LOG = REPO_ROOT / "docs" / "VALIDATION_LOG.csv"

DATA_TABLES = ["objects", "team_allocation", "split_assignments", "object_physical_properties", "scenes",
               "scene_objects", "observations", "grasps", "grasp_planar_poses", "grasp_metrics",
               "grasp_validity_flags", "asset_files"]

# (name, SQL returning one number that must be 0)
HARD_CHECKS = [
    ("allocated objects with no grasps loaded",
     "SELECT COUNT(*) FROM team_allocation ta WHERE NOT EXISTS (SELECT 1 FROM grasps g WHERE g.object_id = ta.object_id)"),
    ("objects whose loaded datapoints != allocated datapoints",
     "SELECT COUNT(*) FROM (SELECT ta.object_id FROM team_allocation ta LEFT JOIN grasps g USING (object_id)"
     " GROUP BY ta.object_id, ta.est_datapoints HAVING COUNT(g.grasp_id) <> ta.est_datapoints) d"),
    ("objects in the DB that are not in the allocation",
     "SELECT COUNT(*) FROM objects o LEFT JOIN team_allocation ta USING (object_id) WHERE ta.object_id IS NULL"),
    ("duplicate grasp natural keys",
     "SELECT COUNT(*) FROM (SELECT dataset_code, source_grasp_id FROM grasps GROUP BY 1,2 HAVING COUNT(*)>1) d"),
    ("source_grasp_id not in <subset>:<NNNNN>:<row> form (contract §12.3)",
     "SELECT COUNT(*) FROM grasps WHERE NOT REGEXP_LIKE(source_grasp_id,"
     " '^dexnet_2[.]1_eps_(10|50|90):[0-9]{5}:(0|[1-9][0-9]*)$', 'c')"),
    ("source_scene_id not in <subset>:pile_<id> form (contract §12.7)",
     "SELECT COUNT(*) FROM scenes WHERE NOT REGEXP_LIKE(source_scene_id, '^dexnet_2[.]1_eps_(10|50|90):pile_[0-9]+$', 'c')"),
    ("observation ref differs from its grasp id or tensor position",
     "SELECT COUNT(*) FROM grasps g JOIN observations ob USING (observation_id) WHERE ob.source_observation_ref <> g.source_grasp_id"
     " OR ob.source_observation_ref <> CONCAT(ob.source_subset, ':', LPAD(ob.tensor_file_number, 5, '0'), ':', ob.tensor_row_index)"),
    ("controlled values outside the contract (gripper, pose, frames, scene kind, basis, camera)",
     "SELECT (SELECT COUNT(*) FROM grasps WHERE gripper_id <> 'yumi_5cm' OR pose_representation <> 'planar_image'"
     " OR dataset_code <> 'dexnet21' OR pose_from_frame <> 'gripper' OR pose_to_frame <> 'depth_image' OR translation_unit <> 'px')"
     " + (SELECT COUNT(*) FROM scenes WHERE scene_kind <> 'dexnet21_pile')"
     " + (SELECT COUNT(*) FROM scene_objects WHERE membership_basis <> 'grasped_in_datapoint')"
     " + (SELECT COUNT(*) FROM observations WHERE camera <> 'dexnet21_rendered')"),
    # Deliberately repeated columns (docs/design_3nf.md §3) must agree with the row they repeat.
    ("grasp provenance columns disagree with its observation (variant, file, row)",
     "SELECT COUNT(*) FROM grasps g JOIN observations ob USING (observation_id) WHERE g.source_variant <> ob.source_subset"
     " OR g.source_row_index <> ob.tensor_row_index OR g.source_file_relpath <>"
     " CONCAT(ob.source_subset, '/tensors/hand_poses_', LPAD(ob.tensor_file_number, 5, '0'), '.npz')"),
    ("observation depth_relpath differs from its asset_files row",
     "SELECT COUNT(*) FROM observations ob LEFT JOIN asset_files a ON a.asset_file_id = ob.depth_asset_file_id"
     " WHERE a.relative_path IS NULL OR a.relative_path <> ob.depth_relpath"),
    ("grasp_planar_poses columns differ from pose_params_json",
     "SELECT COUNT(*) FROM grasps g JOIN grasp_planar_poses p USING (grasp_id) JOIN JSON_TABLE(CAST(g.pose_params_json AS JSON), '$'"
     " COLUMNS (r DOUBLE PATH '$.center_row_px', c DOUBLE PATH '$.center_col_px', d DOUBLE PATH '$.depth_m',"
     " a DOUBLE PATH '$.axis_angle_rad', ap DOUBLE PATH '$.approach_angle_rad', w DOUBLE PATH '$.width_px')) j"
     # MySQL's JSON parser may land 1 ulp from the stored double (contract §12.9), so allow 1e-12 relative.
     " WHERE " + " OR ".join(f"NOT (ABS(p.{c} - j.{a}) <= 1e-12 * GREATEST(1, ABS(j.{a})))" for c, a in
                             (("center_row_px", "r"), ("center_col_px", "c"), ("depth_m", "d"), ("axis_angle_rad", "a"),
                              ("approach_angle_rad", "ap"), ("width_px", "w")))),
    ("grasps without exactly 3 Dex-Net metric rows",
     "SELECT COUNT(*) FROM (SELECT g.grasp_id FROM grasps g LEFT JOIN grasp_metrics m USING (grasp_id)"
     " GROUP BY g.grasp_id HAVING COUNT(m.metric_id) <> 3) d"),
    ("supervisor label values other than 0/1",
     "SELECT COUNT(*) FROM grasp_metrics m JOIN metric_definitions d USING (metric_id)"
     " WHERE d.metric_name='dexnet21_supervisor_label' AND m.value_numeric NOT IN (0,1)"),
    ("metrics from another dataset attached to a Dex-Net grasp",
     "SELECT COUNT(*) FROM grasp_metrics m JOIN metric_definitions d USING (metric_id)"
     " JOIN grasps g USING (grasp_id) JOIN objects o USING (object_id) WHERE d.dataset_code <> o.dataset_code"),
    ("grasps without a planar pose row",
     "SELECT COUNT(*) FROM grasps g LEFT JOIN grasp_planar_poses p USING (grasp_id) WHERE p.grasp_id IS NULL"),
    ("grasps whose pose_representation is not planar_image",
     "SELECT COUNT(*) FROM grasps WHERE pose_representation <> 'planar_image'"),
    ("grasps without an observation / scene",
     "SELECT COUNT(*) FROM grasps g LEFT JOIN observations ob USING (observation_id) WHERE ob.observation_id IS NULL"),
    ("grasp/scene pairs missing from scene_objects",
     "SELECT COUNT(*) FROM (SELECT DISTINCT ob.scene_id, g.object_id FROM grasps g JOIN observations ob USING (observation_id)) p"
     " LEFT JOIN scene_objects so ON so.scene_id = p.scene_id AND so.object_id = p.object_id WHERE so.scene_id IS NULL"),
    ("grasps without both load-time validity flags",
     "SELECT COUNT(*) FROM (SELECT g.grasp_id FROM grasps g LEFT JOIN grasp_validity_flags f USING (grasp_id)"
     " GROUP BY g.grasp_id HAVING COUNT(f.check_code) <> 2) d"),
    ("objects without a split assignment",
     "SELECT COUNT(*) FROM objects o LEFT JOIN split_assignments s USING (object_id) WHERE s.object_id IS NULL"),
    ("objects without exactly 3 physical-property rows",
     "SELECT COUNT(*) FROM (SELECT o.object_id FROM objects o LEFT JOIN object_physical_properties p USING (object_id)"
     " GROUP BY o.object_id HAVING COUNT(p.property_name) <> 3) d"),
    ("invented physical-property values (Dex-Net provides none)",
     "SELECT COUNT(*) FROM object_physical_properties WHERE value IS NOT NULL OR value_json IS NOT NULL OR unit IS NOT NULL"
     " OR value_state <> 'not_provided_by_source' OR source_variant_id <> ''"),
    ("observations whose depth tensor is not a recorded asset",
     "SELECT COUNT(*) FROM observations ob LEFT JOIN asset_files af ON af.asset_file_id = ob.depth_asset_file_id"
     " WHERE af.asset_file_id IS NULL OR af.relative_path <> ob.depth_relpath"),
    ("objects without exactly one mesh asset row flagged missing (mesh database not distributed)",
     "SELECT COUNT(*) FROM objects o WHERE (SELECT COUNT(*) FROM asset_files a WHERE a.object_id = o.object_id"
     " AND a.asset_kind = 'mesh' AND a.access_status = 'missing' AND a.sha256 IS NULL) <> 1"),
    ("grasp source files not recorded in ingest_run_files",
     "SELECT COUNT(DISTINCT g.source_file_relpath) FROM grasps g WHERE NOT EXISTS"
     " (SELECT 1 FROM ingest_run_files f WHERE f.relative_path = g.source_file_relpath)"),
    ("same file path with different SHA-256 across runs",
     "SELECT COUNT(*) FROM (SELECT relative_path FROM ingest_run_files GROUP BY 1 HAVING COUNT(DISTINCT sha256) > 1) d"),
    ("data rows with dangling ingest_run_id",
     "SELECT " + " + ".join(f"(SELECT COUNT(*) FROM {t} x LEFT JOIN ingest_runs r USING (ingest_run_id)"
                            f" WHERE r.ingest_run_id IS NULL)" for t in DATA_TABLES)),
    ("SYN_ (synthetic) rows in graded tables",
     "SELECT (SELECT COUNT(*) FROM objects WHERE source_object_id LIKE 'SYN\\_%')"
     " + (SELECT COUNT(*) FROM grasps WHERE source_grasp_id LIKE 'SYN\\_%')"),
    ("absolute paths stored",
     "SELECT (SELECT COUNT(*) FROM grasps WHERE source_file_relpath LIKE '/%' OR source_file_relpath LIKE '_:%')"
     " + (SELECT COUNT(*) FROM ingest_run_files WHERE relative_path LIKE '/%' OR relative_path LIKE '_:%')"
     " + (SELECT COUNT(*) FROM observations WHERE depth_relpath LIKE '/%' OR depth_relpath LIKE '_:%')"
     " + (SELECT COUNT(*) FROM asset_files WHERE relative_path LIKE '/%' OR relative_path LIKE '_:%')"),
]

# Dataset-level observations (reported, never "fixed"): (name, SQL returning rows)
DATASET_CHECKS = [
    ("Supervisor label vs README threshold (robust epsilon >= 0.002)",
     "SELECT CAST(l.value_numeric AS UNSIGNED) AS label, (e.value_numeric >= 0.002) AS eps_ge_0_002, COUNT(*)"
     " FROM grasp_metrics l JOIN metric_definitions dl ON dl.metric_id = l.metric_id AND dl.metric_name='dexnet21_supervisor_label'"
     " JOIN grasp_metrics e ON e.grasp_id = l.grasp_id JOIN metric_definitions de ON de.metric_id = e.metric_id"
     " AND de.metric_name='dexnet21_robust_epsilon' GROUP BY 1,2 ORDER BY 1,2"),
    ("Undocumented collision metric equal to robust epsilon",
     "SELECT (c.value_numeric = e.value_numeric) AS equal, COUNT(*)"
     " FROM grasp_metrics c JOIN metric_definitions dc ON dc.metric_id = c.metric_id AND dc.metric_name='dexnet21_grasp_collision_metrics'"
     " JOIN grasp_metrics e ON e.grasp_id = c.grasp_id JOIN metric_definitions de ON de.metric_id = e.metric_id"
     " AND de.metric_name='dexnet21_robust_epsilon' GROUP BY 1 ORDER BY 1"),
    ("Object key length (keys are verbatim; 31-char hex keys look like a dropped leading zero)",
     "SELECT CHAR_LENGTH(source_object_id) AS key_length, COUNT(*) FROM objects GROUP BY 1 ORDER BY 1"),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", type=Path, default=REPO_ROOT / "docs" / "validation_report.md")
    ap.add_argument("--log", type=Path, default=VALIDATION_LOG)
    args = ap.parse_args(argv)
    conn = connect()
    with conn.cursor() as cur:
        counts = {}
        for name, sql in COUNTS:
            cur.execute(sql)
            counts[name] = cur.fetchone()[0]
        hard = {}
        for name, sql in HARD_CHECKS:
            cur.execute(sql)
            hard[name] = int(cur.fetchone()[0])
        cur.execute("SELECT f.check_code, COUNT(*), SUM(f.passed), SUM(NOT f.passed) FROM grasp_validity_flags f"
                    " GROUP BY f.check_code ORDER BY f.check_code")
        flags = cur.fetchall()
        cur.execute("SELECT sa.split, COUNT(DISTINCT o.object_id), COUNT(g.grasp_id) FROM objects o"
                    " JOIN split_assignments sa USING (object_id) LEFT JOIN grasps g USING (object_id)"
                    " GROUP BY sa.split ORDER BY FIELD(sa.split,'train','val','test')")
        per_split = cur.fetchall()
        cur.execute("SELECT source_variant, COUNT(*) FROM grasps GROUP BY 1 ORDER BY 1")
        per_subset = cur.fetchall()
        cur.execute("SELECT COALESCE(SUM(est_datapoints),0) FROM team_allocation")
        allocated = int(cur.fetchone()[0])
        cur.execute("SELECT ingest_run_id, status, DATE_FORMAT(started_at_utc,'%Y-%m-%dT%H:%i:%sZ'), script_version,"
                    " rows_parsed, rows_loaded, rows_rejected,"
                    " (SELECT COUNT(*) FROM ingest_run_files f WHERE f.ingest_run_id = r.ingest_run_id)"
                    " FROM ingest_runs r ORDER BY started_at_utc")
        runs = cur.fetchall()
        cur.execute("SELECT relative_path, rows_parsed, rows_loaded, rows_rejected, reject_reason"
                    " FROM ingest_run_files WHERE rows_rejected > 0 OR reject_reason IS NOT NULL")
        rejects = cur.fetchall()
        dataset = []
        for name, sql in DATASET_CHECKS:
            cur.execute(sql)
            dataset.append((name, [d[0] for d in cur.description], cur.fetchall()))

    ok = all(v == 0 for v in hard.values())
    L = ["# Validation report (Team 4, Dex-Net 2.1)", "",
         f"Generated {utcnow().isoformat(timespec='seconds')}Z by `etl/validate.py`. "
         f"Overall: **{'PASS' if ok else 'FAIL'}**.", "",
         f"Allocated datapoints (team_4.csv): **{allocated:,}** · loaded grasps: **{counts['grasps']:,}** · "
         f"allocated objects: **{counts['team_allocation']:,}**", "",
         "## Stage counts per ingest run", "",
         "`parsed` = datapoints read from the archive (all teams' rows), `loaded` = our allocated datapoints, "
         "`rejected` = allocated rows that could not be stored.", "",
         "| ingest_run_id | status | started (UTC) | script version | parsed | loaded | rejected | files recorded |",
         "|---|---|---|---|---:|---:|---:|---:|"]
    L += [f"| `{r[0]}` | {r[1]} | {r[2]} | {r[3]} | {r[4]:,} | {r[5]:,} | {r[6]:,} | {r[7]:,} |" for r in runs]
    L += ["", "## Table row counts", "", "| table | rows |", "|---|---:|"]
    L += [f"| {k} | {v:,} |" for k, v in counts.items()]
    L += ["", "| split | objects | grasps |", "|---|---:|---:|"]
    L += [f"| {s} | {n:,} | {g:,} |" for s, n, g in per_split]
    L += ["", "| subset | grasps |", "|---|---:|"]
    L += [f"| {s} | {n:,} |" for s, n in per_subset]
    L += ["", "## Hard integrity checks (must all be 0)", "", "| check | count | result |", "|---|---:|---|"]
    L += [f"| {k} | {v:,} | {'pass' if v == 0 else '**FAIL**'} |" for k, v in hard.items()]
    L += ["", "## Per-grasp validity flags", "",
          "A failed flag keeps the grasp and its metrics unchanged.", "",
          "| check_code | checked | passed | failed |", "|---|---:|---:|---:|"]
    L += [f"| {c} | {n:,} | {int(p):,} | {int(f):,} |" for c, n, p, f in flags]
    L += ["", "## Rejected rows / files", ""]
    if rejects:
        L += ["| file | parsed | loaded | rejected | reason |", "|---|---:|---:|---:|---|"]
        L += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4] or ''} |" for r in rejects]
    else:
        L.append("None.")
    L += ["", "## Dataset-level checks (reported, not fixed)", ""]
    for name, cols, rows in dataset:
        L += [f"**{name}**", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        L += ["| " + " | ".join(f"{v:,}" if isinstance(v, int) else str(v) for v in r) + " |" for r in rows]
        L.append("")
    L += ["Notes:",
          "- `labels` = planned by the Dex-Net 2.0 supervisor, **not** success. Robust epsilon is stored raw; 0.002 is README metadata only.",
          "- The collision metric is undocumented, so it is stored under its own name with direction `none` and is never used as a validity flag.",
          "- Dex-Net has no per-object mass/density/friction: every object has 3 NULL rows with `not_provided_by_source`.",
          "- Details and decisions: docs/data_quality.md, docs/decisions.md.", ""]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(L))
    import csv as _csv
    stamp = utcnow().isoformat(timespec="seconds") + "Z"
    latest_run = runs[-1][0] if runs else ""
    with open(args.log, "w", newline="", encoding="utf-8") as f:
        w = _csv.writer(f, lineterminator="\n")
        w.writerow(["checked_at_utc", "ingest_run_id", "stage", "check", "expected", "observed", "result"])
        for r in runs:
            w.writerow([stamp, r[0], "import", "rows_parsed (archive datapoints)", "", r[4], "info"])
            w.writerow([stamp, r[0], "import", "rows_loaded (allocated datapoints)", allocated, r[5],
                        "pass" if r[5] == allocated else "FAIL"])
            w.writerow([stamp, r[0], "import", "rows_rejected", 0, r[6], "pass" if r[6] == 0 else "review"])
        for k, v in counts.items():
            w.writerow([stamp, latest_run, "load", f"row count {k}", "", v, "info"])
        for k, v in hard.items():
            w.writerow([stamp, latest_run, "integrity", k, 0, v, "pass" if v == 0 else "FAIL"])
        for c, n, p_, f_ in flags:
            w.writerow([stamp, latest_run, "validity_flag", c, n, int(p_), "pass" if int(f_) == 0 else "flagged"])
        for name, cols, rows in dataset:
            for r in rows:
                w.writerow([stamp, latest_run, "dataset_level", f"{name} | " + ", ".join(f"{c}={v}" for c, v in zip(cols, r[:-1])),
                            "", r[-1], "info"])

    with conn.cursor() as cur:
        cur.execute("SELECT ingest_run_id FROM ingest_runs ORDER BY started_at_utc DESC LIMIT 1")
        latest = cur.fetchone()
        if latest:
            cur.execute("UPDATE ingest_runs SET validation_summary = JSON_SET(COALESCE(validation_summary, JSON_OBJECT()),"
                        " '$.validation', CAST(%s AS JSON)) WHERE ingest_run_id=%s",
                        (json.dumps({"pass": ok, "hard_checks": hard}), latest[0]))
    conn.commit()
    conn.close()
    print(f"validation {'PASS' if ok else 'FAIL'} -> {args.report}")
    for k, v in hard.items():
        if v:
            print(f"  FAIL {k}: {v}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
