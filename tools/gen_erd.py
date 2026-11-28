"""Generate docs/erd.md (Mermaid) and docs/erd.html from the live schema, so the ERD can't drift from schema.sql.

    python tools/gen_erd.py                # needs the built database
    # then print docs/erd.html to docs/erd.pdf (see README §5), e.g. headless Chrome:
    #   "<chrome>" --headless --no-pdf-header-footer --print-to-pdf=docs/erd.pdf docs/erd.html

Every table and every column is drawn, with PK / FK / UK markers. Relationship
cardinality comes from the keys: a foreign key that is itself unique is 1:0..1,
otherwise 1:0..n; a nullable foreign key makes the parent side optional.
Cardinalities the schema can't express (e.g. exactly 3 BODex stages) are listed
under the diagram with the check that enforces them.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from etl.common import REPO_ROOT, connect  # noqa: E402

RULES = [
    ("objects → object_physical_properties", "exactly 3 rows (mass, density, friction)",
     "validation: objects without exactly 3 physical-property rows"),
    ("objects → split_assignments, team_allocation", "exactly 1 each", "PK = object_id; validation checks"),
    ("objects → asset_files (kind 'mesh')", "exactly 1, flagged missing (Dex-Net meshes not distributed)",
     "validation: objects without exactly one mesh asset row"),
    ("Dex-Net grasp → grasp_metrics", "exactly 3 (supervisor label, robust epsilon, collision metric)",
     "validation: grasps without exactly 3 Dex-Net metric rows"),
    ("Dex-Net grasp → observation", "exactly 1 (one grasp per datapoint)",
     "grasps.observation_id UNIQUE + CHECK ck_g_obs"),
    ("Dex-Net grasp → grasp_planar_poses", "exactly 1", "PK = grasp_id; validation check"),
    ("grasp → grasp_validity_flags", "one per applicable check (2 for Dex-Net)", "validation check"),
    ("BODex grasp → grasp_configurations", "exactly 3 (pregrasp, grasp, squeeze); 0 for Dex-Net",
     "PK (grasp_id, stage); query F3"),
    ("every data row → ingest_runs", "exactly 1 (UUIDv4)", "NOT NULL FK ingest_run_id on every data table"),
]


CORE = ["objects", "split_assignments", "team_allocation", "object_physical_properties", "asset_files", "scenes",
        "scene_objects", "observations", "grasps", "grasp_planar_poses", "grasp_metrics", "metric_definitions",
        "grasp_validity_flags", "validity_checks", "ingest_runs", "ingest_run_files"]


def entity_lines(t, cs, fk_cols, uk_cols) -> list[str]:
    out = [f"    {t} {{"]
    for c, typ, key in cs:
        marks = [m for m, ok in (("PK", key == "PRI"), ("FK", c in fk_cols[t]),
                                 ("UK", c in uk_cols.get(t, set()) and key != "PRI")) if ok]
        out.append(f"        {typ} {c}{' ' + ','.join(marks) if marks else ''}")
    return out + ["    }"]


def rel_line(child, pairs, uniques, nullable) -> str:
    child_cols = tuple(c for c, _ in pairs)
    unique = any(set(k) <= set(child_cols) for k in uniques[child])
    left = "|o" if any(nullable[(child, c)] for c in child_cols) else "||"
    return f'    {pairs[0][1]} {left}--{"o|" if unique else "o{"} {child} : "{", ".join(child_cols)}"'


def core_diagram(by_table, fk_cols, uk_cols, rels, uniques, nullable) -> str:
    lines = ["erDiagram"]
    for t in CORE:
        lines += entity_lines(t, by_table[t], fk_cols, uk_cols)
    for (child, _), pairs in sorted(rels.items()):
        if child in CORE and pairs[0][1] in CORE:
            lines.append(rel_line(child, pairs, uniques, nullable))
    return "\n".join(lines)


def main() -> int:
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY FROM information_schema.COLUMNS"
                    " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN (SELECT TABLE_NAME FROM information_schema.TABLES"
                    " WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE') ORDER BY TABLE_NAME, ORDINAL_POSITION")
        cols = cur.fetchall()
        cur.execute("SELECT k.TABLE_NAME, k.COLUMN_NAME, k.REFERENCED_TABLE_NAME, k.CONSTRAINT_NAME"
                    " FROM information_schema.KEY_COLUMN_USAGE k WHERE k.TABLE_SCHEMA = DATABASE()"
                    " AND k.REFERENCED_TABLE_NAME IS NOT NULL ORDER BY k.TABLE_NAME, k.CONSTRAINT_NAME, k.ORDINAL_POSITION")
        fks = cur.fetchall()
        cur.execute("SELECT s.TABLE_NAME, s.INDEX_NAME, GROUP_CONCAT(s.COLUMN_NAME ORDER BY s.SEQ_IN_INDEX)"
                    " FROM information_schema.STATISTICS s WHERE s.TABLE_SCHEMA = DATABASE() AND s.NON_UNIQUE = 0"
                    " GROUP BY s.TABLE_NAME, s.INDEX_NAME")
        uniques = defaultdict(list)
        for t, _, c in cur.fetchall():
            uniques[t].append(tuple(c.split(",")))
    conn.close()

    nullable = {(t, c): n == "YES" for t, c, _, n, _ in cols}
    fk_cols = defaultdict(set)
    rels = defaultdict(list)                       # (child, constraint) -> [(col, parent)]
    for t, c, rt, name in fks:
        fk_cols[t].add(c)
        rels[(t, name)].append((c, rt))
    uk_cols = {t: {c for key in ks if key != ("PRIMARY",) for c in key} for t, ks in uniques.items()}

    L = ["# ER diagram (Team 4, Dex-Net 2.1)", "",
         "Generated by `tools/gen_erd.py` from the live schema (`schema/schema.sql`), so every one of the "
         f"{len({c[0] for c in cols})} tables and every column is shown. PK = primary key, FK = foreign key, "
         "UK = part of a unique key (natural key). The PDF version is `docs/erd.pdf` (page 1: the 16 core tables; page 2: all tables).", "",
         "Tables used only by BODex (`grasp_configurations`, `hand_models`, `hand_joints`, `simulation_protocols`) "
         "and ACRONYM exist so the eight team databases merge; `grasp_configurations` is empty for Team 4.", "",
         "```mermaid", "erDiagram"]
    by_table = defaultdict(list)
    for t, c, typ, _, key in cols:
        by_table[t].append((c, typ, key))
    for t, cs in by_table.items():
        L.append(f"    {t} {{")
        for c, typ, key in cs:
            marks = [m for m, ok in (("PK", key == "PRI"), ("FK", c in fk_cols[t]), ("UK", c in uk_cols.get(t, set())
                                                                                       and key != "PRI")) if ok]
            L.append(f"        {typ} {c}{' ' + ','.join(marks) if marks else ''}")
        L.append("    }")
    for (child, _), pairs in sorted(rels.items()):
        child_cols = tuple(c for c, _ in pairs)
        parent = pairs[0][1]
        unique = any(set(k) <= set(child_cols) for k in uniques[child])
        optional_parent = any(nullable[(child, c)] for c in child_cols)
        left = "|o" if optional_parent else "||"
        right = "o|" if unique else "o{"
        L.append(f'    {parent} {left}--{right} {child} : "{", ".join(child_cols)}"')
    L += ["```", "", "## Cardinalities enforced beyond the foreign keys", "",
          "| relationship | cardinality | enforced by |", "|---|---|---|"]
    L += [f"| {a} | {b} | {c} |" for a, b, c in RULES]
    (REPO_ROOT / "docs" / "erd.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    mermaid = "\n".join(L[L.index("```mermaid") + 1:L.index("```", L.index("```mermaid") + 1)])
    core = core_diagram(by_table, fk_cols, uk_cols, rels, uniques, nullable)
    rows = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in RULES)
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>ERD: Team 4 (Dex-Net 2.1)</title>
<style>@page {{ size: 24in 18in; margin: 0.4in }} body {{ font-family: Helvetica, Arial, sans-serif }}
.page {{ page-break-after: always; break-inside: avoid }} .mermaid svg {{ max-width: 100% !important; max-height: 15.4in; width: auto; height: auto }}
table {{ border-collapse: collapse; font-size: 16px }} td, th {{ border: 1px solid #999; padding: 4px 10px }}</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script></head><body>
<div class="page"><h1>Page 1. Core tables that hold Team 4's data (Dex-Net 2.1)</h1>
<p>{len(CORE)} of the {len(by_table)} tables, with every column. Reference-only tables (dataset_sources, grippers,
hand_models, hand_joints, simulation_protocols) and the BODex-only grasp_configurations are on page 2.</p>
<pre class="mermaid">{core}</pre></div>
<div class="page"><h1>Page 2. Full schema: all {len(by_table)} tables, generated from schema/schema.sql</h1>
<pre class="mermaid">{mermaid}</pre></div>
<div><h2>Cardinalities enforced beyond the foreign keys</h2>
<table><tr><th>relationship</th><th>cardinality</th><th>enforced by</th></tr>{rows}</table></div>
<script>mermaid.initialize({{startOnLoad: true, er: {{useMaxWidth: true}}, maxTextSize: 200000}});</script>
</body></html>"""
    (REPO_ROOT / "docs" / "erd.html").write_text(html, encoding="utf-8")
    print(f"{len(by_table)} tables, {len(rels)} relationships -> docs/erd.md, docs/erd.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
