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

DATA_TABLES = ["objects", "team_allocation", "split_assignments", "object_physical_properties", "scenes",
               "scene_objects", "observations", "grasps", "grasp_planar_poses", "grasp_metrics",
               "grasp_validity_flags"]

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
     "SELECT COUNT(*) FROM (SELECT object_id, source_grasp_id FROM grasps GROUP BY 1,2 HAVING COUNT(*)>1) d"),
    ("source_grasp_id not in <subset>:<NNNNN>:<row> form",
     "SELECT COUNT(*) FROM grasps WHERE NOT REGEXP_LIKE(source_grasp_id, '^eps_(10|50|90):[0-9]{5}:(0|[1-9][0-9]*)$', 'c')"),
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
     "SELECT COUNT(*) FROM object_physical_properties WHERE value_numeric IS NOT NULL OR unit IS NOT NULL"),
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
     " + (SELECT COUNT(*) FROM observations WHERE relative_path LIKE '/%' OR relative_path LIKE '_:%')"),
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
     " FROM grasp_metrics c JOIN metric_definitions dc ON dc.metric_id = c.metric_id AND dc.metric_name='dexnet21_grasp_collision_metric'"
     " JOIN grasp_metrics e ON e.grasp_id = c.grasp_id JOIN metric_definitions de ON de.metric_id = e.metric_id"
     " AND de.metric_name='dexnet21_robust_epsilon' GROUP BY 1 ORDER BY 1"),
    ("Object key length (keys are verbatim; 31-char hex keys look like a dropped leading zero)",
     "SELECT CHAR_LENGTH(source_object_id) AS key_length, COUNT(*) FROM objects GROUP BY 1 ORDER BY 1"),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", type=Path, default=REPO_ROOT / "validation_report.md")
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
    args.report.write_text("\n".join(L))

    with conn.cursor() as cur:
        cur.execute("SELECT ingest_run_id FROM ingest_runs ORDER BY started_at_utc DESC LIMIT 1")
        latest = cur.fetchone()
        if latest:
            cur.execute("UPDATE ingest_runs SET validation_summary = JSON_SET(COALESCE(validation_summary, JSON_OBJECT()),"
                        " '$.validation', CAST(%s AS JSON)) WHERE ingest_run_id=%s",
                        (json.dumps({"pass": ok, "hard_checks": hard}), latest[0]))
    conn.commit()
    print(f"validation {'PASS' if ok else 'FAIL'} -> {args.report}")
    for k, v in hard.items():
        if v:
            print(f"  FAIL {k}: {v}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
