"""Shared helpers: DB connection, ingest-run lineage, hashing, paths."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_VERSION = "1.1"


def load_env(paths=(REPO_ROOT / "config.local.env", REPO_ROOT / ".env")) -> None:
    """Minimal KEY=VALUE loader for the git-ignored config.local.env (or .env).
    Real environment variables take precedence. MYSQL_DATABASE is accepted as an alias of MYSQL_DB."""
    for path in paths:
        if not Path(path).exists():
            continue
        for line in Path(path).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
    if "MYSQL_DATABASE" in os.environ:
        os.environ.setdefault("MYSQL_DB", os.environ["MYSQL_DATABASE"])


def connect(database: str | None = "", **overrides):
    import pymysql

    load_env()
    if database == "":
        database = os.environ.get("MYSQL_DB", "grasp_db")
    params = dict(
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ.get("MYSQL_USER", "root"),
        password=os.environ.get("MYSQL_PASSWORD", ""),
        database=database,
        charset="utf8mb4",
        autocommit=False,
        local_infile=False,
    )
    params.update(overrides)
    return pymysql.connect(**params)


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def relpath(path: Path, root: Path) -> str:
    """POSIX path relative to the data root. Refuses paths outside it."""
    rel = Path(os.path.relpath(Path(path).resolve(), Path(root).resolve()))
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"{path} is not inside data root {root}")
    return rel.as_posix()


def script_version() -> str:
    try:
        sha = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "--short=12", "HEAD"],
            stderr=subprocess.DEVNULL, text=True).strip()
        dirty = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "diff", "--quiet", "HEAD", "--", "etl", "sql"],
            stderr=subprocess.DEVNULL).returncode != 0
        return sha + ("-dirty" if dirty else "")
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unversioned"


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


class IngestRun:
    """One ingest_runs row. Created at run start with a fresh UUIDv4."""

    def __init__(self, conn, script_name: str):
        self.conn = conn
        self.id = str(uuid.uuid4())  # lowercase, 36 chars
        self.script_name = script_name
        self.parsed = self.loaded = self.rejected = 0
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION()")
            mysql_version = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO ingest_runs (ingest_run_id, script_name, script_version, started_at_utc,"
                " mysql_version, status) VALUES (%s,%s,%s,%s,%s,'running')",
                (self.id, script_name, script_version(), utcnow(), mysql_version))
        conn.commit()

    def record_file(self, rel: str, sha: str, size: int, parsed: int, loaded: int,
                    rejected: int, reason: str | None = None) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ingest_run_files (ingest_run_id, relative_path, sha256, size_bytes,"
                " rows_parsed, rows_loaded, rows_rejected, reject_reason) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (self.id, rel, sha, size, parsed, loaded, rejected, reason))
        self.parsed += parsed
        self.loaded += loaded
        self.rejected += rejected

    def finish(self, status: str, summary: dict | None = None) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                "UPDATE ingest_runs SET status=%s, finished_at_utc=%s, rows_parsed=%s, rows_loaded=%s,"
                " rows_rejected=%s, validation_summary=%s WHERE ingest_run_id=%s",
                (status, utcnow(), self.parsed, self.loaded, self.rejected,
                 json.dumps(summary) if summary is not None else None, self.id))
        self.conn.commit()
