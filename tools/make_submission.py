"""Build the final submission ZIP (Project Instructions §18) from the committed repo.

    python tools/make_submission.py            # -> dist/team4_cs430_final.zip (+ .sha256)

* Content = every git-tracked file at HEAD (so nothing local or ignored leaks in),
  with exports/export_manifest.csv restored from its .csv.gz (byte-identical).
* Refuses to build if the worktree is dirty, or if the package would contain
  dataset files, a local config, absolute laptop paths, or SYN_ rows; checks
  that every export header equals its template.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "team4_cs430_final"
FORBIDDEN_SUFFIXES = (".npz", ".npy", ".h5", ".hdf5", ".zip", ".tar", ".gz", ".obj", ".stl")
TEXT_SUFFIXES = (".md", ".py", ".sql", ".csv", ".txt", ".env", ".toml", ".yaml", ".yml", ".json", ".gitignore", ".html", ".ini")
EXPORT_TEMPLATES = {
    "export_manifest.csv": "RESEARCH_EXPORT_MANIFEST_TEMPLATE.csv",
    "object_properties_export.csv": "RESEARCH_EXPORT_OBJECT_PROPERTIES_TEMPLATE.csv",
    "scene_links_export.csv": "RESEARCH_EXPORT_SCENE_LINKS_TEMPLATE.csv",
    "grasp_validity_export.csv": "RESEARCH_EXPORT_GRASP_VALIDITY_TEMPLATE.csv",
    "ingest_runs_export.csv": "RESEARCH_EXPORT_INGEST_RUNS_TEMPLATE.csv",
    "grasp_configurations_export.csv": "RESEARCH_EXPORT_GRASP_CONFIGURATIONS_TEMPLATE.csv",
}


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True)


def main() -> int:
    if git("status", "--porcelain").strip():
        raise SystemExit("worktree has uncommitted changes; commit first so the ZIP matches a commit")
    commit = git("rev-parse", "--short=12", "HEAD").strip()
    files = [f for f in git("ls-files").splitlines() if f]
    contents: dict[str, bytes] = {}
    for f in files:
        data = (ROOT / f).read_bytes()
        if f == "exports/export_manifest.csv.gz":
            contents["exports/export_manifest.csv"] = gzip.decompress(data)
            continue
        contents[f] = data

    problems = []
    for f, data in contents.items():
        if f.startswith("data/") or Path(f).name in ("config.local.env", ".env"):
            problems.append(f"local/data file: {f}")
        if f.lower().endswith(FORBIDDEN_SUFFIXES):
            problems.append(f"dataset/archive file type: {f}")
        if f.endswith(TEXT_SUFFIXES) or "." not in Path(f).name:
            text = data.decode("utf-8", errors="ignore")
            if re.search(r"/Users/|/home/[a-z]|[A-Z]:\\\\Users", text) and f != "tools/make_submission.py":
                problems.append(f"absolute path in {f}")
            if f.startswith("exports/") and f.endswith(".csv"):
                rows = csv.DictReader(io.StringIO(text))
                id_cols = [c for c in (rows.fieldnames or []) if c in ("source_object_id", "source_grasp_id", "source_scene_id")]
                if any(r[c].startswith("SYN_") for r in rows for c in id_cols):
                    problems.append(f"SYN_ rows in {f}")
            if re.search(r"(?i)^MYSQL_PASSWORD=(?!replace_me\s*$)\S+", text, re.M):
                problems.append(f"password value in {f}")
    for export, tpl in EXPORT_TEMPLATES.items():
        e, t = contents.get(f"exports/{export}"), contents.get(f"templates/{tpl}")
        if e is None or t is None:
            problems.append(f"missing exports/{export} or templates/{tpl}")
        elif e.split(b"\n", 1)[0] != t.split(b"\n", 1)[0]:
            problems.append(f"exports/{export} header differs from template")
    if problems:
        raise SystemExit("refusing to build:\n  " + "\n  ".join(problems))

    out = ROOT / "dist" / f"{NAME}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(contents):
            info = zipfile.ZipInfo(f"{NAME}/{f}", date_time=(2026, 12, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, contents[f])
        z.writestr(zipfile.ZipInfo(f"{NAME}/SUBMISSION_COMMIT.txt", date_time=(2026, 12, 1, 0, 0, 0)),
                   f"Built from github.com/tutumtetwa/dexnet-grasp-database commit {commit}\n")
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".zip.sha256").write_text(f"{sha}  {out.name}\n")
    print(f"{out.relative_to(ROOT)}: {len(contents) + 1} files, {out.stat().st_size:,} bytes, sha256 {sha[:16]}…, commit {commit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
