"""Inventory the Dex-Net 2.1 source files: path, size, SHA-256, dtype, shape, rows, our rows.

    python -m etl.inventory --data-root data/dexnet --allocation allocation/team_4.csv \
        --archive data/dexnet_download/dexnet_2.1.zip --out docs/source_inventory.csv

Read-only (no database). TODO(template): match SOURCE_INVENTORY_TEMPLATE.csv columns.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import numpy as np

from etl import dexnet_parse as dp
from etl.common import relpath, sha256_file
from etl.import_dexnet import read_allocation

COLUMNS = ["relative_path", "dataset_code", "subset", "attribute", "file_number", "size_bytes", "sha256",
           "dtype", "shape", "n_rows", "n_allocated_rows", "note"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-root", required=True, type=Path)
    ap.add_argument("--allocation", required=True, type=Path)
    ap.add_argument("--archive", type=Path, help="outer dexnet_2.1.zip (optional, checksummed)")
    ap.add_argument("--out", type=Path, default=Path("docs/source_inventory.csv"))
    args = ap.parse_args(argv)
    ours = {a["oid"] for a in read_allocation(args.allocation)}
    rows = []
    if args.archive and args.archive.exists():
        rows.append({"relative_path": args.archive.name, "dataset_code": "dexnet21", "attribute": "archive",
                     "size_bytes": args.archive.stat().st_size, "sha256": sha256_file(args.archive),
                     "note": "outer archive; instructor SHA-256 a5cc862e…b25b"})
    for subset in dp.SUBSETS:
        sd = dp.subset_dir(args.data_root, subset)
        for extra in ("pile_id_mappings.json", "config.json"):
            p = sd / extra
            if p.exists():
                rows.append({"relative_path": relpath(p, args.data_root), "dataset_code": "dexnet21", "subset": subset,
                             "attribute": extra, "size_bytes": p.stat().st_size, "sha256": sha256_file(p)})
        for num in dp.file_numbers(args.data_root, subset):
            keys = dp.decode_keys(dp.load_array(dp.tensor_path(args.data_root, subset, "grasped_obj_keys", num)))
            mine = sum(1 for k in keys if k in ours)
            for f in sorted((sd / "tensors").glob(f"*_{num:05d}.npz")):
                attr = re.sub(r"_\d{5}\.npz$", "", f.name)
                a = dp.load_array(f)
                rows.append({"relative_path": relpath(f, args.data_root), "dataset_code": "dexnet21", "subset": subset,
                             "attribute": attr, "file_number": f"{num:05d}", "size_bytes": f.stat().st_size,
                             "sha256": sha256_file(f), "dtype": str(a.dtype), "shape": "x".join(map(str, a.shape)),
                             "n_rows": a.shape[0], "n_allocated_rows": mine,
                             "note": "referenced only (not loaded)" if attr in dp.REFERENCE_ATTRS else ""})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} files -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
