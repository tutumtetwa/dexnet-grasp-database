"""Create the database from scratch: schema/schema.sql, schema/seed_*.sql, sql/views.sql.

    python -m etl.build_db            # DROPS and recreates $MYSQL_DB (default grasp_db)

Runs the SQL files through PyMySQL so no mysql CLI is required.
"""
from __future__ import annotations

import os
import re
import sys

from etl.common import REPO_ROOT, connect, load_env

FILES = ["schema/schema.sql", "schema/seed_reference_data.sql", "schema/seed_hand_joints.sql", "sql/views.sql"]


def split_sql(text: str) -> list[str]:
    """Split on ; at end of line, ignoring -- comments (our SQL has no procedures)."""
    lines = [re.sub(r";\s*--.*$", ";", l) for l in text.splitlines() if not l.strip().startswith("--")]
    parts = re.split(r";\s*$", "\n".join(lines), flags=re.M)
    return [p.strip() for p in parts if p.strip()]


def run_files(db_name: str, files=FILES) -> None:
    conn = connect(database=None, autocommit=True)
    with conn.cursor() as cur:
        for rel in files:
            sql = (REPO_ROOT / rel).read_text()
            if db_name != "grasp_db":
                sql = re.sub(r"\bgrasp_db\b", db_name, sql)
            for stmt in split_sql(sql):
                cur.execute(stmt)
    conn.close()


def main() -> int:
    load_env()
    db = os.environ.get("MYSQL_DB", "grasp_db")
    run_files(db)
    print(f"built {db}: schema + reference seed + views")
    return 0


if __name__ == "__main__":
    sys.exit(main())
