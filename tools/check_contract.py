"""Check the database and templates against the instructor's SHARED_DATABASE_CONTRACT.md.

    python tools/check_contract.py path/to/SHARED_DATABASE_CONTRACT.md    # needs the built database

Compares, value by value: the six export headers (§7) with templates/ and exports/,
metric definitions (§4.2: name, dataset, source field, unit, direction, threshold),
gripper IDs and types (§4.5), validity checks (§4.7), dataset codes and versions (§4.1),
hand models and joint names (§4.9) and simulation protocol IDs, roles and masses (§4.10).
Writes docs/CONTRACT_CHECK.md and exits 1 on any mismatch. The contract file is the
instructor's and is not copied into this repo.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etl.common import REPO_ROOT, connect  # noqa: E402

EXPORTS = {"7.1": "MANIFEST", "7.2": "OBJECT_PROPERTIES", "7.3": "SCENE_LINKS", "7.4": "GRASP_VALIDITY",
           "7.5": "INGEST_RUNS", "7.6": "GRASP_CONFIGURATIONS"}
EXPORT_FILES = {"MANIFEST": "export_manifest.csv", "OBJECT_PROPERTIES": "object_properties_export.csv",
                "SCENE_LINKS": "scene_links_export.csv", "GRASP_VALIDITY": "grasp_validity_export.csv",
                "INGEST_RUNS": "ingest_runs_export.csv", "GRASP_CONFIGURATIONS": "grasp_configurations_export.csv"}


def plain(s: str) -> str:
    """Contract cell -> stored text: drop markdown backticks and bold."""
    return re.sub(r"\*\*|`", "", s).strip()


def table(text: str, heading: str) -> list[list[str]]:
    sec = text[text.index(heading):]
    rows = []
    for line in sec.splitlines()[1:]:
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not set("".join(cells)) <= set("-: "):
                rows.append(cells)
        elif rows:
            break
    return rows[1:]                                   # drop the header row


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        raise SystemExit(__doc__)
    text = Path(argv[0]).read_text(encoding="utf-8")
    version = re.findall(r"^\| (v[\d.]+) \| ([^|]+) \|", text, re.M)[-1]
    results: list[tuple[str, str, str, str]] = []     # (area, item, expected, found)

    def check(area, item, expected, found):
        results.append((area, item, str(expected), str(found)))

    for sec, name in EXPORTS.items():
        part = text[text.index(f"**{sec} "):]
        hdr = re.search(r"^`([a-z0-9_]+(?:,[a-z0-9_]+)+)`$", part, re.M).group(1)
        tpl = (REPO_ROOT / "templates" / f"RESEARCH_EXPORT_{name}_TEMPLATE.csv").read_text().splitlines()[0]
        check("§7 export header", f"templates/{name}", hdr, tpl)
        exp = REPO_ROOT / "exports" / EXPORT_FILES[name]
        if exp.exists():
            check("§7 export header", f"exports/{EXPORT_FILES[name]}", hdr, exp.open().readline().rstrip("\n"))

    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT dataset_code, source_version FROM dataset_sources")
        ds = dict(cur.fetchall())
        for code, ver, *_ in table(text, "### 4.1"):
            check("§4.1 dataset", plain(code), plain(ver), ds.get(plain(code)))

        cur.execute("SELECT metric_name, dataset_code, source_field, unit, preferred_direction, documented_threshold,"
                    " positives_only FROM metric_definitions")
        md = {r[0]: r for r in cur.fetchall()}
        for name, dataset, field, _meaning, unit, direction, _sentinel, threshold in table(text, "### 4.2"):
            n = plain(name)
            row = md.get(n)
            check("§4.2 metric", n, "present", "present" if row else "MISSING")
            if not row:
                continue
            check("§4.2 metric", f"{n} dataset", plain(dataset), row[1])
            if not n.startswith("bodex"):
                check("§4.2 metric", f"{n} source_field", plain(field), row[2])
            check("§4.2 metric", f"{n} unit", plain(unit), row[3])
            check("§4.2 metric", f"{n} direction", plain(direction), row[4])
            t = re.match(r"([\d.]+)", plain(threshold))
            check("§4.2 metric", f"{n} threshold", float(t.group(1)) if t else None, row[5])
            check("§4.2 metric", f"{n} positives_only", int(n == "bodex_sim_pass_6dir"), int(row[6]))

        cur.execute("SELECT gripper_id, dataset_code, gripper_type FROM grippers")
        gr = {r[0]: r for r in cur.fetchall()}
        for gid, dataset, _evidence, typ in table(text, "### 4.5"):
            g = plain(gid)
            check("§4.5 gripper", g, (plain(dataset), plain(typ).replace(" ", "_")),
                  (gr[g][1], gr[g][2]) if g in gr else "MISSING")

        cur.execute("SELECT check_code, IFNULL(dataset_code, 'all'), check_origin, scene_specific, fails_when"
                    " FROM validity_checks")
        vc = {r[0]: r for r in cur.fetchall()}
        for code, dataset, origin, scene, fails in table(text, "### 4.7"):
            c = plain(code)
            got = vc.get(c)
            check("§4.7 check", c, (plain(dataset), plain(origin), plain(scene) == "yes", plain(fails)),
                  (got[1], got[2], bool(got[3]), got[4]) if got else "MISSING")

        cur.execute("SELECT gripper_id, n_joints, config_width, model_file, synthesis_model_file FROM hand_models")
        hm = {r[0]: r for r in cur.fetchall()}
        for gid, n, width, model, synth in table(text, "### 4.9"):
            g = plain(gid)
            check("§4.9 hand model", g, (int(n), int(width), plain(model), plain(synth)),
                  hm[g][1:] if g in hm else "MISSING")
        cur.execute("SELECT gripper_id, GROUP_CONCAT(joint_name ORDER BY joint_index) FROM hand_joints GROUP BY 1")
        joints = dict(cur.fetchall())
        for gid in ("bodex_allegro_right", "bodex_leap_right", "bodex_shadow_right"):
            check("§4.9 hand joints", f"{gid} joint count", hm[gid][1], len(joints.get(gid, "").split(",")))
        for gid, first in (("bodex_shadow_right", "rh_FFJ4,rh_FFJ3,rh_FFJ2,rh_FFJ1"),
                           ("bodex_allegro_right", "ffj0,ffj1,ffj2,ffj3"),
                           ("bodex_leap_right", "if_mcp,if_rot,if_pip,if_dip")):
            check("§4.9 hand joints", f"{gid} first joints", first, ",".join(joints.get(gid, "").split(",")[:4]))

        cur.execute("SELECT protocol_id, protocol_role, object_mass_kg, mass_status FROM simulation_protocols")
        sp = {r[0]: r for r in cur.fetchall()}
        for pid, role, _src, mass, *_rest, status in table(text, "### 4.10"):
            p = plain(pid)
            kg = float(re.match(r"([\d.]+)", plain(mass)).group(1))
            check("§4.10 protocol", p, (plain(role), kg, plain(status)),
                  (sp[p][1], sp[p][2], sp[p][3]) if p in sp else "MISSING")
    conn.close()

    bad = [r for r in results if r[2] != r[3]]
    L = ["# Contract conformance check", "",
         f"Generated by `tools/check_contract.py` against the instructor's `SHARED_DATABASE_CONTRACT.md` "
         f"({version[0]}, {version[1].strip()}). **{len(results) - len(bad)} / {len(results)} checks match.**", "",
         "| area | item | contract | ours | match |", "|---|---|---|---|---|"]
    for area, item, e, f in results:
        L.append(f"| {area} | `{item}` | {e.replace('|', '/')} | {f.replace('|', '/')} | {'yes' if e == f else '**NO**'} |")
    L += ["", "Not compared by this script: free-text `meaning` and `source_evidence` wording (copied from the contract "
          "into `schema/seed_reference_data.sql`), and the synthesis joint names and limits in `hand_joints`, "
          "which the contract says come with `fusion_reference_ddl.sql` (not in our materials)."]
    (REPO_ROOT / "docs" / "CONTRACT_CHECK.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{len(results) - len(bad)}/{len(results)} contract checks match -> docs/CONTRACT_CHECK.md")
    for b in bad:
        print("MISMATCH", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
