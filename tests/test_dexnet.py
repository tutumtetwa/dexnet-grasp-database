"""Tests. Fixture tensors are synthetic, written to a temp dir, use SYN_ object
keys, and only ever load into the throwaway database grasp_db_test. They are
never graded data.

    pytest -q                       # unit tests only
    GRASP_DB_TESTS=1 pytest -q      # + end-to-end against local MySQL ($MYSQL_PORT)
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import numpy as np
import pytest

from etl import dexnet_parse as dp

ALLOC_HEADER = ["team", "team_size", "dataset", "unit_type", "source_object_id", "scene_id", "category", "scale",
                "split", "split_origin", "source_official_split", "source_file", "mesh_reference", "est_grasps",
                "est_bytes", "id_status", "priority_rank", "tier", "note"]


def write_subset(root: Path, subset: str, files: list[list[str]], rng: np.random.Generator, pile_of=None):
    """files: one list of object keys per tensor file. Writes all attributes, aligned by row."""
    t = root / subset / "tensors"
    t.mkdir(parents=True, exist_ok=True)
    piles = {}
    for num, keys in enumerate(files):
        n = len(keys)
        pid = np.array([pile_of(k) if pile_of else 0 for k in keys], np.uint32)
        for k, p in zip(keys, pid):
            piles.setdefault(int(p), set()).add(k)
        hp = np.column_stack([rng.integers(0, 600, n), rng.integers(0, 600, n), rng.uniform(.5, .8, n),
                              rng.uniform(-3, 3, n), rng.uniform(-.2, .2, n), rng.integers(20, 60, n)]).astype(np.float32)
        eps = rng.uniform(0, .005, n).astype(np.float32)
        arrays = {
            "grasped_obj_keys": np.array([k.encode() for k in keys], dtype="S32"),
            "hand_poses": hp, "labels": (eps > .003).astype(np.uint32), "grasp_metrics": eps,
            "grasp_collision_metrics": eps.copy(), "pile_ids": pid, "traj_ids": np.zeros(n, np.uint32),
            "camera_intrs": np.tile(np.float32([527.1, 527.1, 299, 299]), (n, 1)),
            "camera_poses": rng.normal(size=(n, 7)).astype(np.float32),
            "depth_ims_tf_table": rng.uniform(.6, .8, (n, 32, 32, 1)).astype(np.float32),
        }
        for attr, arr in arrays.items():
            np.savez_compressed(t / f"{attr}_{num:05d}.npz", arr)
    mapping = {"_".join(sorted(ks)): pid for pid, ks in piles.items()}
    (root / subset / "pile_id_mappings.json").write_text(json.dumps(mapping))
    (root / subset / "config.json").write_text(json.dumps({"friction_coef": 0.5}))


def write_allocation(path: Path, counts: dict[str, int], splits: dict[str, str]):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ALLOC_HEADER)
        w.writeheader()
        for k, n in counts.items():
            w.writerow({"team": 4, "team_size": 3, "dataset": "dexnet21", "unit_type": "object",
                        "source_object_id": k, "split": splits[k], "split_origin": "primary_object_split_v1",
                        "source_file": "dexnet_2.1.zip::fixture", "est_grasps": n, "id_status": "real",
                        "priority_rank": 1, "tier": "required", "category": "", "note": "fixture"})


# ---------------------------------------------------------------- unit tests
def test_source_ids():
    # contract §12.3 / §12.7 examples, verbatim
    assert dp.source_grasp_id("dexnet_2.1_eps_10", 2, 478) == "dexnet_2.1_eps_10:00002:478"
    assert dp.source_scene_id("dexnet_2.1_eps_10", 42) == "dexnet_2.1_eps_10:pile_42"
    with pytest.raises(ValueError):
        dp.source_grasp_id("eps_10", 0, 0)
    with pytest.raises(ValueError):
        dp.source_grasp_id("dexnet_2.1_eps_10", 0, -1)


def test_load_group_aligned(tmp_path):
    rng = np.random.default_rng(0)
    write_subset(tmp_path, "dexnet_2.1_eps_10", [["SYN_a", "SYN_b", "SYN_a"]], rng)
    assert dp.file_numbers(tmp_path, "dexnet_2.1_eps_10") == [0]
    g = dp.load_group(tmp_path, "dexnet_2.1_eps_10", 0)
    assert g.n == 3 and g.keys == ["SYN_a", "SYN_b", "SYN_a"]
    assert g.arrays["hand_poses"].shape == (3, 6)


def test_misaligned_files_rejected(tmp_path):
    rng = np.random.default_rng(1)
    write_subset(tmp_path, "dexnet_2.1_eps_10", [["SYN_a", "SYN_b"]], rng)
    np.savez_compressed(tmp_path / "dexnet_2.1_eps_10/tensors/labels_00000.npz", np.zeros(5, np.uint32))
    with pytest.raises(dp.DexnetFileError, match="row counts differ"):
        dp.load_group(tmp_path, "dexnet_2.1_eps_10", 0)


def test_pickled_npz_refused(tmp_path):
    p = tmp_path / "x.npz"
    np.savez(p, np.array([{"evil": 1}], dtype=object))
    with pytest.raises(ValueError):
        dp.load_array(p)        # allow_pickle=False


def test_planar_checks():
    hp = np.array([[1, 2, .7, .1, 0, 40], [1, np.nan, .7, .1, 0, 40], [1, 2, np.inf, .1, 0, 40]], float)
    ok, det = dp.check_pose_finite(hp)
    assert ok.tolist() == [True, False, False] and "center_col_px" in det[1] and "depth_m" in det[2]
    ok, _ = dp.check_planar_params_complete(hp)
    assert ok.tolist() == [True, False, True]       # inf is present (flagged by load_pose_finite instead)


def test_row_json_exact():
    row = np.float32([0.1, 1 / 3, 527.078369140625])
    assert json.loads(dp.row_json(row)) == [float(x) for x in row]


def test_pile_mappings(tmp_path):
    rng = np.random.default_rng(2)
    write_subset(tmp_path, "dexnet_2.1_eps_50", [["SYN_a", "SYN_b"]], rng, pile_of=lambda k: 7)
    assert dp.load_pile_mappings(tmp_path, "dexnet_2.1_eps_50") == {7: "SYN_a_SYN_b"}


# ---------------------------------------------------------------- end to end
e2e = pytest.mark.skipif(os.environ.get("GRASP_DB_TESTS") != "1", reason="set GRASP_DB_TESTS=1")


@e2e
def test_end_to_end_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv("MYSQL_DB", "grasp_db_test")
    from etl import build_db, export, import_dexnet, validate
    from etl.common import connect

    build_db.run_files("grasp_db_test")
    rng = np.random.default_rng(7)
    data = tmp_path / "data"
    pile = lambda k: {"SYN_a": 1, "SYN_b": 1, "SYN_x": 2}.get(k, 3)
    # SYN_x belongs to the "other" Dex-Net team and must be skipped.
    write_subset(data, "dexnet_2.1_eps_10", [["SYN_a", "SYN_x", "SYN_b"], ["SYN_a"]], rng, pile)
    write_subset(data, "dexnet_2.1_eps_50", [["SYN_x", "SYN_c"]], rng, pile)
    write_subset(data, "dexnet_2.1_eps_90", [["SYN_c", "SYN_a"]], rng, pile)
    alloc = tmp_path / "team_4.csv"
    write_allocation(alloc, {"SYN_a": 3, "SYN_b": 1, "SYN_c": 2}, {"SYN_a": "train", "SYN_b": "val", "SYN_c": "test"})

    conn = connect()

    def counts():
        out = {}
        with conn.cursor() as cur:
            for t in ("objects", "grasps", "grasp_planar_poses", "grasp_metrics", "grasp_validity_flags",
                      "observations", "scenes", "scene_objects", "object_physical_properties", "ingest_runs"):
                cur.execute(f"SELECT COUNT(*) FROM {t}")
                out[t] = cur.fetchone()[0]
        conn.commit()
        return out

    args = ["--data-root", str(data), "--allocation", str(alloc), "--rejection-log", str(tmp_path / "rej.csv")]
    assert import_dexnet.main(args) == 0
    first = counts()
    assert first["grasps"] == 6 and first["grasp_planar_poses"] == 6 and first["observations"] == 6
    assert first["grasp_metrics"] == 18 and first["grasp_validity_flags"] == 12
    assert first["object_physical_properties"] == 9 and first["objects"] == 3
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM grasps WHERE source_grasp_id = 'dexnet_2.1_eps_10:00000:1'")  # SYN_x row
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT source_grasp_id FROM grasps ORDER BY source_grasp_id LIMIT 1")
        assert cur.fetchone()[0] == "dexnet_2.1_eps_10:00000:0"
        cur.execute("SELECT DISTINCT source_scene_id FROM scenes ORDER BY 1")
        assert [r[0] for r in cur.fetchall()][:1] == ["dexnet_2.1_eps_10:pile_1"]
        cur.execute("SELECT COUNT(*) FROM object_physical_properties WHERE source_variant_id = ''")
        assert cur.fetchone()[0] == 9
    conn.commit()

    assert import_dexnet.main(args) == 0               # rerun: nothing duplicated
    second = counts()
    assert {k: v for k, v in second.items() if k != "ingest_runs"} == \
           {k: v for k, v in first.items() if k != "ingest_runs"}
    assert second["ingest_runs"] == first["ingest_runs"] + 1

    # The only hard failure must be the guard that catches our SYN_ fixtures.
    assert validate.main(["--report", str(tmp_path / "v.md"), "--log", str(tmp_path / "log.csv")]) == 1
    fails = [l for l in (tmp_path / "v.md").read_text().splitlines() if l.startswith("|") and "**FAIL**" in l]
    assert len(fails) == 1 and "SYN_" in fails[0]

    out = tmp_path / "exports"
    assert export.main(["--out", str(out), "--report", str(tmp_path / "v.md"), "--log", str(tmp_path / "log.csv")]) == 0
    rows = lambda n: list(csv.reader(open(out / n)))
    assert len(rows("grasp_configurations_export.csv")) == 1          # header only for Dex-Net
    assert len(rows("export_manifest.csv")) == 1 + 18
    assert len(rows("scene_links_export.csv")) > 1
    from etl.export import EXPORTS, template_header_line
    for name, (_, tpl, _) in EXPORTS.items():                          # headers byte-identical to templates
        assert (out / name).read_text().splitlines()[0] == template_header_line(tpl)
    man = list(csv.DictReader(open(out / "export_manifest.csv")))
    assert {r["metric_name"] for r in man} == {"dexnet21_robust_epsilon", "dexnet21_supervisor_label",
                                               "dexnet21_grasp_collision_metrics"}
    assert all(r["source_observation_ref"] == r["source_grasp_id"] for r in man)
    assert {r["metric_direction"] for r in man} == {"higher", "binary", "none"}

    # every statement in sql/queries.sql runs on the loaded test database
    import re
    from etl.common import REPO_ROOT
    sql = re.sub(r"\bgrasp_db\b", "grasp_db_test", (REPO_ROOT / "sql" / "queries.sql").read_text())
    with conn.cursor() as cur:
        for stmt in build_db.split_sql(sql):
            cur.execute(stmt)
            cur.fetchall()
    conn.commit()
    conn.close()          # release metadata locks so the next test can drop the test DB


@e2e
def test_allocated_object_missing_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("MYSQL_DB", "grasp_db_test")
    from etl import build_db, import_dexnet
    build_db.run_files("grasp_db_test")
    rng = np.random.default_rng(8)
    data = tmp_path / "data"
    for s in dp.SUBSETS:
        write_subset(data, s, [["SYN_a"]], rng)
    alloc = tmp_path / "team_4.csv"
    write_allocation(alloc, {"SYN_a": 3, "SYN_missing": 5}, {"SYN_a": "train", "SYN_missing": "test"})
    with pytest.raises(SystemExit, match="did not load exactly"):
        import_dexnet.main(["--data-root", str(data), "--allocation", str(alloc),
                            "--rejection-log", str(tmp_path / "rej.csv")])
