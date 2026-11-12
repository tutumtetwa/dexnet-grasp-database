"""Write the six contract export CSVs, then reload them and check.

    python -m etl.export --out exports

Header order comes from templates/<file> when that template exists (copy
the instructor's templates there); otherwise the draft view columns are
used and a warning is printed. A template column missing from the view
is a hard error.

Format: UTF-8, header row, commas, empty field = NULL. Floats are written
with Python repr (shortest exact round-trip), so nothing is rounded.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import shutil
import sys
from pathlib import Path

from etl.common import REPO_ROOT, connect

EXPORTS = {
    # file name: (view, natural key columns used for the reload check, expected column count)
    "export_manifest.csv": ("v_export_manifest", ("dataset_code", "source_object_id", "source_grasp_id", "metric_name"), 25),
    "object_properties_export.csv": ("v_export_object_properties", ("dataset_code", "source_object_id", "source_variant", "property_name"), 14),
    "scene_links_export.csv": ("v_export_scene_links", ("dataset_code", "source_scene_id", "source_object_id"), 9),
    "grasp_validity_export.csv": ("v_export_grasp_validity", ("dataset_code", "source_object_id", "source_grasp_id", "check_code"), 10),
    "ingest_runs_export.csv": ("v_export_ingest_runs", ("ingest_run_id", "file_relative_path"), 13),
    "grasp_configurations_export.csv": ("v_export_grasp_configurations", ("dataset_code", "source_object_id", "source_grasp_id", "stage"), 16),
}
TEMPLATES = REPO_ROOT / "templates"
# GitHub rejects files over 100 MB: larger exports also get a byte-identical .csv.gz
# (the plain .csv is git-ignored; `gunzip -k` restores it exactly).
GZIP_OVER_BYTES = 95 * 1024 * 1024


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8")
    return str(v)


def header_for(name: str, view_cols: list[str], expected: int) -> tuple[list[str], bool]:
    tpl = TEMPLATES / name
    if tpl.exists():
        with open(tpl, newline="", encoding="utf-8-sig") as f:
            header = next(csv.reader(f))
        missing = [c for c in header if c not in view_cols]
        if missing:
            raise SystemExit(f"{name}: template columns not produced by the view: {missing}")
        return header, True
    if len(view_cols) != expected:
        raise SystemExit(f"{name}: draft view has {len(view_cols)} columns, lecture says {expected}")
    return view_cols, False


def export_one(conn, out: Path, name: str, view: str, expected: int) -> tuple[int, bool]:
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM {view} LIMIT 0")
        view_cols = [d[0] for d in cur.description]
    header, from_tpl = header_for(name, view_cols, expected)
    cols_sql = ", ".join(f"`{c}`" for c in header)
    n = 0
    import pymysql.cursors
    with conn.cursor(pymysql.cursors.SSCursor) as cur, \
            open(out / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        cur.execute(f"SELECT {cols_sql} FROM {view}")
        for row in cur:
            w.writerow([fmt(v) for v in row])
            n += 1
    return n, from_tpl


def reload_check(conn, out: Path, name: str, view: str, keys: tuple[str, ...]) -> list[str]:
    problems = []
    with open(out / name, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM {view}")
        n_db = cur.fetchone()[0]
    if len(rows) != n_db:
        problems.append(f"row count {len(rows)} != view {n_db}")
    present = [k for k in keys if k in (reader.fieldnames or [])]
    seen = set()
    for r in rows:
        k = tuple(r[c] for c in present)
        if k in seen:
            problems.append(f"duplicate natural key {k}")
            break
        seen.add(k)
    if rows and "ingest_run_id" in (reader.fieldnames or []):
        with conn.cursor() as cur:
            cur.execute("SELECT ingest_run_id FROM ingest_runs")
            runs = {r[0] for r in cur.fetchall()}
        bad = {r["ingest_run_id"] for r in rows} - runs
        if bad:
            problems.append(f"{len(bad)} ingest_run_id values not in ingest_runs")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "exports")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    conn = connect()
    failed = False
    for name, (view, keys, expected) in EXPORTS.items():
        n, from_tpl = export_one(conn, args.out, name, view, expected)
        problems = reload_check(conn, args.out, name, view, keys)
        src = "template header" if from_tpl else "DRAFT header (no template yet)"
        status = "OK" if not problems else "FAIL: " + "; ".join(problems)
        print(f"{name:36s} {n:>12,d} rows  [{src}]  reload {status}")
        failed |= bool(problems)
        path = args.out / name
        if path.stat().st_size > GZIP_OVER_BYTES:
            with open(path, "rb") as fi, gzip.GzipFile(path.with_suffix(".csv.gz"), "wb", compresslevel=9, mtime=0) as fo:
                shutil.copyfileobj(fi, fo)
            print(f"{'':36s} > 95 MB: also wrote {name}.gz for GitHub")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
