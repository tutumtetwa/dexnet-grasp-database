"""Run every statement of a SQL file against the configured database and print a summary.

    python -m etl.run_sql sql/queries.sql

Uses the same connection settings as the ETL (config.local.env), so no separate
mysql-client login is needed. Exits non-zero on the first failing statement.
"""
from __future__ import annotations

import os
import re
import sys

from etl.build_db import split_sql
from etl.common import REPO_ROOT, connect, load_env


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        raise SystemExit(__doc__)
    load_env()
    db = os.environ.get("MYSQL_DB", "grasp_db")
    path = REPO_ROOT / argv[0] if not os.path.isabs(argv[0]) else argv[0]
    sql = open(path, encoding="utf-8").read()
    if db != "grasp_db":
        sql = re.sub(r"\bgrasp_db\b", db, sql)
    conn = connect()
    n_ok = 0
    with conn.cursor() as cur:
        for stmt in split_sql(sql):
            cur.execute(stmt)
            rows = cur.fetchall() if cur.description else ()
            first = " ".join(stmt.split())[:70]
            print(f"ok  {len(rows):>8,} rows  {first}")
            n_ok += 1
    conn.close()
    print(f"{n_ok} statements ran without error on {db}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
