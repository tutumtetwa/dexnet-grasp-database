"""Idempotent Dex-Net 2.1 importer for one team's allocation.

    python -m etl.import_dexnet --data-root data/dexnet --allocation allocation/team_4.csv

* Reads every tensor file in eps_10 / eps_50 / eps_90, keeps only the
  datapoints whose grasped_obj_keys value is in the allocation (the tensors mix
  both Dex-Net teams' objects), and loads them.
* One ingest_runs row (UUIDv4) per invocation. Every source file read is
  recorded in ingest_run_files with relative path, SHA-256 and size; depth
  image files are checksummed (they are referenced by observations, never copied).
* Upserts on natural keys: rerunning over the same files adds a run record and
  leaves every data row unchanged. Fails loudly on duplicate allocation ids, a
  changed file checksum, a split that differs from the stored one, or an
  allocated object missing from the archive.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import traceback
from collections import Counter
from pathlib import Path

import numpy as np

from etl import dexnet_parse as dp
from etl.common import IngestRun, connect, relpath, sha256_file

DATASET = "dexnet21"
GRIPPER = "yumi_5cm"
POSE_REPR = "planar_image"
SCENE_KIND = "pybullet_heap"
OBS_MODALITY = "depth_image_tf_32x32"
SPLIT_ORIGIN = "primary_object_split_v1"
NO_VARIANT = "none"          # Dex-Net objects have no scale/variant in the source

# NULL policy (lecture slide 16): Dex-Net has no per-object physical properties.
PROPERTIES = ("mass", "density", "friction")


def read_allocation(path: Path) -> list[dict]:
    rows, seen = [], set()
    with open(path, newline="", encoding="utf-8-sig") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            oid = (r.get("source_object_id") or "").strip()
            if not oid:
                raise SystemExit(f"{path}:{i}: missing source_object_id")
            if oid in seen:
                raise SystemExit(f"{path}:{i}: duplicate source_object_id {oid!r}")
            if r.get("dataset") != DATASET:
                raise SystemExit(f"{path}:{i}: dataset {r.get('dataset')!r} is not {DATASET}")
            if r.get("split") not in ("train", "val", "test"):
                raise SystemExit(f"{path}:{i}: split {r.get('split')!r} not in train/val/test")
            if r.get("split_origin") != SPLIT_ORIGIN:
                raise SystemExit(f"{path}:{i}: split_origin {r.get('split_origin')!r} is not {SPLIT_ORIGIN}")
            seen.add(oid)
            rows.append({"oid": oid, "team": int(r["team"]), "split": r["split"],
                         "official": (r.get("source_official_split") or "").strip() or None,
                         "unit_type": r["unit_type"], "est": int(r["est_grasps"]),
                         "rank": int(r["priority_rank"]) if r.get("priority_rank") else None,
                         "tier": r["tier"], "source_file": r["source_file"],
                         "mesh": r.get("mesh_reference") or None, "category": r.get("category") or None,
                         "note": r.get("note") or None})
    if not rows:
        raise SystemExit(f"{path}: allocation is empty")
    if len({r["team"] for r in rows}) != 1:
        raise SystemExit(f"{path}: rows for more than one team")
    return rows


def prior_sha(cur, rel: str) -> str | None:
    cur.execute("SELECT f.sha256 FROM ingest_run_files f JOIN ingest_runs r USING (ingest_run_id)"
                " WHERE f.relative_path=%s AND r.status='succeeded'"
                " ORDER BY r.started_at_utc DESC LIMIT 1", (rel,))
    row = cur.fetchone()
    return row[0] if row else None


class FileRecorder:
    """Checksums each source file once per run and refuses silently changed sources."""

    def __init__(self, run: IngestRun, cur, data_root: Path):
        self.run, self.cur, self.root, self.done = run, cur, data_root, set()

    def record(self, path: Path, parsed: int = 0, loaded: int = 0, rejected: int = 0, reason=None):
        rel = relpath(path, self.root)
        if rel in self.done:
            return rel
        sha = sha256_file(path)
        old = prior_sha(self.cur, rel)
        if old is not None and old != sha:
            raise SystemExit(f"{rel}: SHA-256 changed since an earlier run ({old[:12]} -> {sha[:12]}). "
                             "Source changed: drop the DB (python -m etl.build_db) and rebuild.")
        self.run.record_file(rel, sha, path.stat().st_size, parsed, loaded, rejected, reason)
        self.done.add(rel)
        return rel


def upsert_allocation(cur, run_id: str, alloc: list[dict]) -> dict[str, int]:
    cur.executemany(
        "INSERT INTO objects (dataset_code, source_object_id, ingest_run_id) VALUES (%s,%s,%s)"
        " ON DUPLICATE KEY UPDATE object_id = object_id",
        [(DATASET, a["oid"], run_id) for a in alloc])
    cur.execute("SELECT source_object_id, object_id FROM objects WHERE dataset_code=%s", (DATASET,))
    ids = dict(cur.fetchall())
    cur.execute("SELECT o.source_object_id, s.split FROM split_assignments s JOIN objects o USING (object_id)"
                " WHERE o.dataset_code=%s", (DATASET,))
    existing = dict(cur.fetchall())
    for a in alloc:
        if a["oid"] in existing and existing[a["oid"]] != a["split"]:
            raise SystemExit(f"split for {a['oid']} differs from the stored one ({existing[a['oid']]}); "
                             "splits are never changed. Rebuild if the allocation was reissued.")
    cur.executemany(
        "INSERT INTO split_assignments (object_id, split, split_origin, source_official_split, ingest_run_id)"
        " VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE object_id = object_id",
        [(ids[a["oid"]], a["split"], SPLIT_ORIGIN, a["official"], run_id) for a in alloc])
    cur.executemany(
        "INSERT INTO team_allocation (object_id, team, unit_type, est_datapoints, priority_rank, tier, source_file,"
        " mesh_reference, category_note, note, ingest_run_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
        " ON DUPLICATE KEY UPDATE object_id = object_id",
        [(ids[a["oid"]], a["team"], a["unit_type"], a["est"], a["rank"], a["tier"], a["source_file"],
          a["mesh"], a["category"], a["note"], run_id) for a in alloc])
    cur.executemany(
        "INSERT INTO object_physical_properties (object_id, source_variant, property_name, value_numeric, unit,"
        " unit_status, value_state, source_field, ingest_run_id)"
        " VALUES (%s,%s,%s,NULL,NULL,'not_stated_in_source','not_provided_by_source',NULL,%s)"
        " ON DUPLICATE KEY UPDATE object_id = object_id",
        [(ids[a["oid"]], NO_VARIANT, p, run_id) for a in alloc for p in PROPERTIES])
    return ids


def load_group(cur, run: IngestRun, rec: FileRecorder, root: Path, g: dp.FileGroup, ids: dict[str, int],
               metric_ids: dict[str, int], piles: dict[int, str]) -> tuple[int, int, list[str]]:
    """Loads one file group's allocated rows. Returns (loaded, rejected, reject reasons)."""
    a = g.arrays
    hp = a["hand_poses"]
    mine = [i for i, k in enumerate(g.keys) if k in ids]
    # Non-finite values cannot be stored in a MySQL DOUBLE: reject the row and say why.
    reasons, keep = [], []
    for i in mine:
        vals = np.concatenate([hp[i], a["camera_intrs"][i], a["camera_poses"][i],
                               [a["grasp_metrics"][i], a["grasp_collision_metrics"][i]]])
        if np.isfinite(vals).all():
            keep.append(i)
        else:
            reasons.append(f"row {i}: non-finite value")
    if not keep:
        return 0, len(reasons), reasons

    hp_rel = relpath(dp.tensor_path(root, g.subset, "hand_poses", g.num), root)
    depth_rel = relpath(dp.tensor_path(root, g.subset, "depth_ims_tf_table", g.num), root)

    # scenes (piles) and their objects
    pile_ids = sorted({int(a["pile_ids"][i]) for i in keep})
    cur.executemany(
        "INSERT INTO scenes (dataset_code, source_scene_id, scene_kind, source_subset, source_pile_id,"
        " source_member_keys, ingest_run_id) VALUES (%s,%s,%s,%s,%s,%s,%s)"
        " ON DUPLICATE KEY UPDATE scene_id = scene_id",
        [(DATASET, dp.source_scene_id(g.subset, p), SCENE_KIND, g.subset, p, piles.get(p), run.id)
         for p in pile_ids])
    cur.execute("SELECT source_pile_id, scene_id FROM scenes WHERE dataset_code=%s AND source_subset=%s"
                f" AND source_pile_id IN ({','.join(['%s'] * len(pile_ids))})", (DATASET, g.subset, *pile_ids))
    scene_of = dict(cur.fetchall())
    cur.executemany(
        "INSERT INTO scene_objects (scene_id, object_id, ingest_run_id) VALUES (%s,%s,%s)"
        " ON DUPLICATE KEY UPDATE scene_id = scene_id",
        sorted({(scene_of[int(a["pile_ids"][i])], ids[g.keys[i]], run.id) for i in keep}))

    # observations (one depth image per datapoint)
    sgid = {i: dp.source_grasp_id(g.subset, g.num, i) for i in keep}
    cur.executemany(
        "INSERT INTO observations (scene_id, source_observation_id, modality, relative_path, source_row_index,"
        " source_traj_id, camera_intrinsics_json, camera_pose_json, ingest_run_id)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE observation_id = observation_id",
        [(scene_of[int(a["pile_ids"][i])], sgid[i], OBS_MODALITY, depth_rel, i, int(a["traj_ids"][i]),
          dp.row_json(a["camera_intrs"][i]), dp.row_json(a["camera_poses"][i]), run.id) for i in keep])
    ph = ",".join(["%s"] * len(keep))
    cur.execute(f"SELECT source_observation_id, observation_id FROM observations"
                f" WHERE source_observation_id IN ({ph})", [sgid[i] for i in keep])
    obs_of = dict(cur.fetchall())

    # grasps
    cur.executemany(
        "INSERT INTO grasps (object_id, source_grasp_id, gripper_id, pose_representation, source_variant,"
        " source_file_relpath, source_row_index, observation_id, ingest_run_id)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE grasp_id = grasp_id",
        [(ids[g.keys[i]], sgid[i], GRIPPER, POSE_REPR, g.subset, hp_rel, i, obs_of[sgid[i]], run.id)
         for i in keep])
    cur.execute(f"SELECT source_grasp_id, grasp_id FROM grasps WHERE source_grasp_id IN ({ph})",
                [sgid[i] for i in keep])
    gid = dict(cur.fetchall())

    cur.executemany(
        "INSERT INTO grasp_planar_poses (grasp_id, center_row_px, center_col_px, depth_m, axis_angle_rad,"
        " approach_angle_rad, width_px, ingest_run_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
        " ON DUPLICATE KEY UPDATE grasp_id = grasp_id",
        [(gid[sgid[i]], *(float(v) for v in hp[i]), run.id) for i in keep])
    cur.executemany(
        "INSERT INTO grasp_metrics (grasp_id, metric_id, value_numeric, value_state, ingest_run_id)"
        " VALUES (%s,%s,%s,'present',%s) ON DUPLICATE KEY UPDATE grasp_id = grasp_id",
        [(gid[sgid[i]], metric_ids[m], float(a[attr][i]), run.id)
         for m, attr in dp.METRICS.items() for i in keep])
    sub = hp[keep]
    checks = {"load_pose_finite": dp.check_pose_finite(sub),
              "load_planar_params_complete": dp.check_planar_params_complete(sub)}
    cur.executemany(
        "INSERT INTO grasp_validity_flags (grasp_id, check_code, passed, detail, ingest_run_id)"
        " VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE grasp_id = grasp_id",
        [(gid[sgid[i]], code, bool(ok[j]), det[j], run.id)
         for code, (ok, det) in checks.items() for j, i in enumerate(keep)])
    return len(keep), len(reasons), reasons


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-root", required=True, type=Path,
                    help="folder holding dexnet_2.1_eps_10/ eps_50/ eps_90/ (unzipped)")
    ap.add_argument("--allocation", required=True, type=Path, help="the instructor's team_N.csv")
    args = ap.parse_args(argv)

    alloc = read_allocation(args.allocation)
    expected = {a["oid"]: a["est"] for a in alloc}
    conn = connect()
    run = IngestRun(conn, "etl/import_dexnet.py")
    print(f"ingest run {run.id}  ({len(alloc)} allocated objects, {sum(expected.values()):,} expected datapoints)")
    loaded_per_obj: Counter = Counter()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT metric_name, metric_id FROM metric_definitions WHERE dataset_code=%s", (DATASET,))
            metric_ids = dict(cur.fetchall())
            missing = set(dp.METRICS) - set(metric_ids)
            if missing:
                raise SystemExit(f"metric_definitions lacks {sorted(missing)}; run etl.build_db")
            ids = upsert_allocation(cur, run.id, alloc)
            ids = {k: v for k, v in ids.items() if k in expected}
        conn.commit()

        n_groups = 0
        for subset in dp.SUBSETS:
            nums = dp.file_numbers(args.data_root, subset)
            if not nums:
                raise SystemExit(f"no tensors found for {subset} under {args.data_root}")
            with conn.cursor() as cur:
                rec = FileRecorder(run, cur, args.data_root)
                sd = dp.subset_dir(args.data_root, subset)
                rec.record(sd / "pile_id_mappings.json")
                if (sd / "config.json").exists():
                    rec.record(sd / "config.json")
                piles = dp.load_pile_mappings(args.data_root, subset)
            conn.commit()
            for num in nums:
                with conn.cursor() as cur:
                    rec.cur = cur
                    g = dp.load_group(args.data_root, subset, num)
                    loaded, rejected, reasons = load_group(cur, run, rec, args.data_root, g, ids, metric_ids, piles)
                    loaded_per_obj.update(k for k in g.keys if k in ids)
                    for attr in dp.ROW_ATTRS:
                        rec.record(dp.tensor_path(args.data_root, subset, attr, num), g.n, loaded, rejected,
                                   "; ".join(reasons[:5]) or None)
                    for attr in dp.REFERENCE_ATTRS:
                        p = dp.tensor_path(args.data_root, subset, attr, num)
                        if p.exists():
                            rec.record(p)           # checksum only; referenced by observations
                conn.commit()
                n_groups += 1
            print(f"  {subset}: {len(nums)} file groups, {sum(loaded_per_obj.values()):,} allocated datapoints so far")

        short = {o: (loaded_per_obj[o], e) for o, e in expected.items() if loaded_per_obj[o] != e}
        if short:
            sample = list(short.items())[:5]
            raise SystemExit(f"{len(short)} allocated objects did not load exactly their allocated datapoint count, "
                             f"e.g. {sample}. Is the archive complete and unmodified?")
        # record_file counted rows once per attribute file; store true datapoint totals on the run.
        with conn.cursor() as cur:
            cur.execute("SELECT COALESCE(SUM(rows_parsed),0), COALESCE(SUM(rows_loaded),0), COALESCE(SUM(rows_rejected),0)"
                        " FROM ingest_run_files WHERE ingest_run_id=%s AND relative_path LIKE %s",
                        (run.id, "%/grasped_obj_keys_%"))
            run.parsed, run.loaded, run.rejected = (int(x) for x in cur.fetchone())
        run.finish("succeeded", {"file_groups": n_groups, "allocation_objects": len(alloc),
                                 "datapoints_expected": sum(expected.values()),
                                 "datapoints_loaded": sum(loaded_per_obj.values())})
    except BaseException as exc:
        conn.rollback()
        run.finish("failed", {"error": f"{type(exc).__name__}: {exc}"})
        if not isinstance(exc, SystemExit):
            traceback.print_exc()
        raise
    print(f"done: archive datapoints parsed={run.parsed:,}  allocated loaded={run.loaded:,}  rejected={run.rejected:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
