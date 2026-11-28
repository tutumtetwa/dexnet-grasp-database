"""Write docs/DATA_DICTIONARY.csv: every table and column of grasp_db.

    python tools/gen_data_dictionary.py            # needs the built database

Types, nullability and keys come from information_schema; the description is
the trailing "-- comment" on the column's line in schema/schema.sql, else
tools/dictionary_descriptions.py. Fails if any column is left without one.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etl.common import REPO_ROOT, connect  # noqa: E402
from tools.dictionary_descriptions import D as DESCRIPTIONS  # noqa: E402

TABLE_ROLE = {
    "dataset_sources": "reference", "grippers": "reference", "hand_models": "reference", "hand_joints": "reference",
    "metric_definitions": "reference", "simulation_protocols": "reference", "validity_checks": "reference",
    "grasp_planar_poses": "team (Dex-Net planar pose)", "team_allocation": "team (instructor allocation)",
}
GENERIC = {
    "ingest_run_id": "UUIDv4 of the ingest run that loaded the row (FK ingest_runs)",
    "object_id": "internal surrogate id of the object (never exported)",
    "grasp_id": "internal surrogate id of the grasp (never exported)",
    "scene_id": "internal surrogate id of the scene (never exported)",
}


def schema_comments() -> dict[tuple[str, str], str]:
    out, table = {}, None
    for line in (REPO_ROOT / "schema" / "schema.sql").read_text().splitlines():
        m = re.match(r"CREATE TABLE (\w+)", line)
        if m:
            table = m.group(1)
            continue
        m = re.match(r"\s+(\w+)\s+[A-Z].*?--\s*(.+)$", line)
        if table and m and not m.group(1).isupper():
            out[(table, m.group(1))] = m.group(2).strip()
    return out


def main() -> int:
    comments = schema_comments()
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT TABLE_NAME, COLUMN_NAME, ORDINAL_POSITION, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY"
                    " FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE()"
                    " AND TABLE_NAME IN (SELECT TABLE_NAME FROM information_schema.TABLES"
                    "  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE')"
                    " ORDER BY TABLE_NAME, ORDINAL_POSITION")
        cols = cur.fetchall()
        cur.execute("SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME"
                    " FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA = DATABASE()"
                    " AND REFERENCED_TABLE_NAME IS NOT NULL")
        fks = {(t, c): f"{rt}.{rc}" for t, c, rt, rc in cur.fetchall()}
        cur.execute("SELECT TABLE_NAME, TABLE_ROWS FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")
        _ = cur.fetchall()
    out = REPO_ROOT / "docs" / "DATA_DICTIONARY.csv"
    missing: list[str] = []
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["table_name", "table_role", "column_position", "column_name", "data_type", "nullable",
                    "key", "references", "description"])
        for t, c, pos, typ, nullable, key in cols:
            role = TABLE_ROLE.get(t, "data" if t not in ("ingest_runs", "ingest_run_files") else "provenance")
            desc = comments.get((t, c)) or DESCRIPTIONS.get((t, c)) or GENERIC.get(c, "")
            w.writerow([t, role, pos, c, typ, nullable, {"PRI": "PK", "UNI": "UK", "MUL": "index"}.get(key, ""),
                        fks.get((t, c), ""), desc])
            if not desc:
                missing.append(f"{t}.{c}")
    print(f"{len(cols)} columns -> {out}")
    if missing:
        print(f"columns without a description: {missing}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
