"""Write the six contract export CSVs (Project Instructions §16), then verify them.

    python -m etl.export --out exports

* Header = the first line of templates/RESEARCH_EXPORT_*_TEMPLATE.csv, copied
  exactly. A template column missing from the view is a hard error.
* Rows ordered by the natural key. UTF-8, header row, commas; empty field = NULL; Python repr for doubles (no rounding).
* After writing: header must equal the template byte-for-byte, the row count must
  equal the view, natural keys must be unique, every ingest_run_id must resolve,
  and no key column may hold a bare integer (surrogate id leak).
* Files over 95 MB also get a byte-identical .csv.gz (GitHub's 100 MB limit).
* Records the "exported" stage (rows per file vs. the view) in
  docs/validation_report.md and docs/VALIDATION_LOG.csv, so the report shows
  parsed / loaded / rejected / exported counts (§18). Run it after etl.validate.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import shutil
import sys
from pathlib import Path

from etl.common import REPO_ROOT, connect

TEMPLATES = REPO_ROOT / "templates"
GZIP_OVER_BYTES = 95 * 1024 * 1024

# export file -> (view, template, natural key columns)
EXPORTS = {
    "export_manifest.csv": ("v_export_manifest", "RESEARCH_EXPORT_MANIFEST_TEMPLATE.csv",
                            ("source_name", "source_object_id", "source_grasp_id", "metric_name")),
    "object_properties_export.csv": ("v_export_object_properties", "RESEARCH_EXPORT_OBJECT_PROPERTIES_TEMPLATE.csv",
                                     ("source_name", "source_object_id", "source_variant_id", "property_name")),
    "scene_links_export.csv": ("v_export_scene_links", "RESEARCH_EXPORT_SCENE_LINKS_TEMPLATE.csv",
                               ("source_name", "source_scene_id", "source_object_id")),
    "grasp_validity_export.csv": ("v_export_grasp_validity", "RESEARCH_EXPORT_GRASP_VALIDITY_TEMPLATE.csv",
                                  ("source_name", "source_object_id", "source_grasp_id", "check_code", "source_scene_id")),
    "ingest_runs_export.csv": ("v_export_ingest_runs", "RESEARCH_EXPORT_INGEST_RUNS_TEMPLATE.csv",
                               ("ingest_run_id", "source_file_relpath")),
    "grasp_configurations_export.csv": ("v_export_grasp_configurations",
                                        "RESEARCH_EXPORT_GRASP_CONFIGURATIONS_TEMPLATE.csv",
                                        ("source_name", "source_object_id", "source_grasp_id", "stage")),
}
REPORT = REPO_ROOT / "docs" / "validation_report.md"
VALIDATION_LOG = REPO_ROOT / "docs" / "VALIDATION_LOG.csv"
EXPORT_SECTION = "## Export stage (rows written per file)"
KEY_COLUMNS = {"source_object_id", "source_grasp_id", "source_scene_id", "source_observation_ref"}


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8")
    return str(v)


def template_header_line(name: str) -> str:
    path = TEMPLATES / name
    if not path.exists():
        raise SystemExit(f"missing template {path}")
    return path.read_text(encoding="utf-8").splitlines()[0]


def export_one(conn, out: Path, name: str, view: str, template: str, keys: tuple[str, ...]) -> int:
    line = template_header_line(template)
    header = next(csv.reader([line]))
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM {view} LIMIT 0")
        view_cols = [d[0] for d in cur.description]
    missing = [c for c in header if c not in view_cols]
    if missing:
        raise SystemExit(f"{name}: template columns not produced by {view}: {missing}")
    import pymysql.cursors
    n = 0
    with conn.cursor(pymysql.cursors.SSCursor) as cur, open(out / name, "w", newline="", encoding="utf-8") as f:
        f.write(line + "\n")                       # exact template header line
        w = csv.writer(f, lineterminator="\n")
        # Deterministic row order (natural key), so a second export is byte-identical (§1 stage 10).
        order = ", ".join(f"`{c}`" for c in keys)
        cur.execute(f"SELECT {', '.join(f'`{c}`' for c in header)} FROM {view} ORDER BY {order}")
        for row in cur:
            w.writerow([fmt(v) for v in row])
            n += 1
    return n


def verify(conn, out: Path, name: str, view: str, template: str, keys: tuple[str, ...]) -> list[str]:
    problems = []
    path = out / name
    with open(path, encoding="utf-8") as f:
        first = f.readline().rstrip("\n")
    if first != template_header_line(template):
        problems.append("header differs from template")
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM {view}")
        n_db = cur.fetchone()[0]
        cur.execute("SELECT ingest_run_id FROM ingest_runs")
        runs = {r[0] for r in cur.fetchall()}
    if len(rows) != n_db:
        problems.append(f"row count {len(rows)} != view {n_db}")
    seen = set()
    for r in rows:
        k = tuple(r[c] for c in keys)
        if k in seen:
            problems.append(f"duplicate natural key {k}")
            break
        seen.add(k)
    if rows and "ingest_run_id" in rows[0] and {r["ingest_run_id"] for r in rows} - runs:
        problems.append("ingest_run_id values not in ingest_runs")
    leaked = [c for c in KEY_COLUMNS & set(rows[0] if rows else {}) if any(r[c].isdigit() for r in rows)]
    if leaked:
        problems.append(f"bare integers in key columns {leaked} (surrogate ids?)")
    return problems


def record_export_stage(conn, results: list[tuple[str, int, int, list[str]]], report: Path, log: Path) -> None:
    """Replace any earlier export section/rows with this run's counts (rerun-safe)."""
    with conn.cursor() as cur:
        cur.execute("SELECT ingest_run_id FROM ingest_runs ORDER BY started_at_utc DESC, ingest_run_id LIMIT 1")
        row = cur.fetchone()
    run = row[0] if row else ""
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if report.exists():
        text = report.read_text(encoding="utf-8")
        text = text.split("\n" + EXPORT_SECTION)[0].rstrip("\n")
        lines = [text, "", EXPORT_SECTION, "",
                 "`exported` = data rows written to each CSV (header excluded); `expected` = rows in its export view.", "",
                 "| file | expected (view) | exported | header = template | result |", "|---|---:|---:|---|---|"]
        for name, n_view, n_file, problems in results:
            lines.append(f"| `{name}` | {n_view:,} | {n_file:,} | {'yes' if 'header differs from template' not in problems else 'NO'} "
                         f"| {'pass' if not problems else 'FAIL: ' + '; '.join(problems)} |")
        report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if log.exists():
        with open(log, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.reader(f) if len(r) < 3 or r[2] != "export"]
        rows += [[stamp, run, "export", f"rows_exported {name}", n_view, n_file, "pass" if not problems else "FAIL"]
                 for name, n_view, n_file, problems in results]
        with open(log, "w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "exports")
    ap.add_argument("--report", type=Path, default=REPORT)
    ap.add_argument("--log", type=Path, default=VALIDATION_LOG)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    conn = connect()
    failed = False
    results = []
    for name, (view, template, keys) in EXPORTS.items():
        n = export_one(conn, args.out, name, view, template, keys)
        problems = verify(conn, args.out, name, view, template, keys)
        print(f"{name:34s} {n:>10,d} rows  header=template  {'OK' if not problems else 'FAIL: ' + '; '.join(problems)}")
        failed |= bool(problems)
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {view}")
            results.append((name, cur.fetchone()[0], n, problems))
        path = args.out / name
        if path.stat().st_size > GZIP_OVER_BYTES:
            with open(path, "rb") as fi, gzip.GzipFile(path.with_suffix(".csv.gz"), "wb", compresslevel=9, mtime=0) as fo:
                shutil.copyfileobj(fi, fo)
            print(f"{'':34s} > 95 MB: also wrote {name}.gz")
    record_export_stage(conn, results, args.report, args.log)
    conn.commit()
    conn.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
