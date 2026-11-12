"""Pure parsing and validity checks for Dex-Net 2.1 tensors (no database code).

Archive layout (README.txt inside dexnet_2.1.zip; contract §12.3/§12.7):
    <subset>/tensors/<attribute>_<NNNNN>.npz
    subset = dexnet_2.1_eps_10 | dexnet_2.1_eps_50 | dexnet_2.1_eps_90
Each .npz holds one array 'arr_0'. The same file number and row index across
attributes is one datapoint. Files hold 1,000 datapoints except the last.

All tensors load with allow_pickle=False (plain numeric / fixed-width bytes).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SUBSETS = ("dexnet_2.1_eps_10", "dexnet_2.1_eps_50", "dexnet_2.1_eps_90")

# Attributes the importer reads row by row (all must have the same length).
ROW_ATTRS = ("grasped_obj_keys", "hand_poses", "labels", "grasp_metrics",
             "grasp_collision_metrics", "pile_ids", "traj_ids", "camera_intrs", "camera_poses")
# Referenced by observations but never parsed or copied (checksummed only).
REFERENCE_ATTRS = ("depth_ims_tf_table",)

PLANAR_COLS = ("center_row_px", "center_col_px", "depth_m", "axis_angle_rad",
               "approach_angle_rad", "width_px")

# metric_name -> attribute holding its value
METRICS = {
    "dexnet21_robust_epsilon": "grasp_metrics",
    "dexnet21_supervisor_label": "labels",
    "dexnet21_grasp_collision_metrics": "grasp_collision_metrics",
}


class DexnetFileError(Exception):
    """A tensor file group cannot be used (missing file, misaligned rows, bad shape)."""


def subset_dir(root: Path, subset: str) -> Path:
    return Path(root) / subset


def tensor_path(root: Path, subset: str, attr: str, num: int) -> Path:
    return subset_dir(root, subset) / "tensors" / f"{attr}_{num:05d}.npz"


def file_numbers(root: Path, subset: str) -> list[int]:
    d = subset_dir(root, subset) / "tensors"
    nums = []
    for f in d.glob("grasped_obj_keys_*.npz"):
        m = re.fullmatch(r"grasped_obj_keys_(\d{5})\.npz", f.name)
        if m:
            nums.append(int(m.group(1)))
    return sorted(nums)


def source_grasp_id(subset: str, num: int, row: int) -> str:
    """Contract §12.3: <subset>:<file_number>:<row_index>, e.g. dexnet_2.1_eps_10:00002:478.
    Also the observation's source_observation_ref (§12.7)."""
    if subset not in SUBSETS:
        raise ValueError(f"unknown subset {subset!r}")
    if not 0 <= num <= 99999 or row < 0:
        raise ValueError("file number must be 0..99999 and row >= 0")
    return f"{subset}:{num:05d}:{row}"


def source_scene_id(subset: str, pile_id: int) -> str:
    """Contract §12.7: <subset>:pile_<pile_id>, e.g. dexnet_2.1_eps_10:pile_42 (pile ids restart per subset)."""
    return f"{subset}:pile_{int(pile_id)}"


def load_array(path: Path) -> np.ndarray:
    with np.load(path, allow_pickle=False) as z:
        if list(z.keys()) != ["arr_0"]:
            raise DexnetFileError(f"{path.name}: expected one array 'arr_0', found {list(z.keys())}")
        return z["arr_0"]


def decode_keys(arr: np.ndarray) -> list[str]:
    if arr.dtype.kind == "S":
        return [x.decode("ascii").strip() for x in arr]
    if arr.dtype.kind == "U":
        return [str(x).strip() for x in arr]
    raise DexnetFileError(f"grasped_obj_keys has dtype {arr.dtype}, expected bytes/str")


@dataclass
class FileGroup:
    subset: str
    num: int
    keys: list[str]
    arrays: dict[str, np.ndarray]

    @property
    def n(self) -> int:
        return len(self.keys)


def load_group(root: Path, subset: str, num: int) -> FileGroup:
    arrays = {}
    for attr in ROW_ATTRS:
        p = tensor_path(root, subset, attr, num)
        if not p.exists():
            raise DexnetFileError(f"missing {p.name}")
        arrays[attr] = load_array(p)
    n = arrays["grasped_obj_keys"].shape[0]
    lengths = {a: v.shape[0] for a, v in arrays.items()}
    if len(set(lengths.values())) != 1:
        raise DexnetFileError(f"{subset} file {num:05d}: row counts differ {lengths}")
    expected = {"hand_poses": (n, 6), "labels": (n,), "grasp_metrics": (n,),
                "grasp_collision_metrics": (n,), "pile_ids": (n,), "traj_ids": (n,),
                "camera_intrs": (n, 4), "camera_poses": (n, 7)}
    for attr, shape in expected.items():
        if arrays[attr].shape != shape:
            raise DexnetFileError(f"{attr}_{num:05d}: shape {arrays[attr].shape}, expected {shape}")
    return FileGroup(subset, num, decode_keys(arrays["grasped_obj_keys"]), arrays)


def load_pile_mappings(root: Path, subset: str) -> dict[int, str]:
    """pile_id_mappings.json maps '<key>_<key>_...' -> pile id. Returns pile id -> members string."""
    p = subset_dir(root, subset) / "pile_id_mappings.json"
    data = json.loads(p.read_text())
    out: dict[int, str] = {}
    for members, pid in data.items():
        pid = int(pid)
        if pid in out and out[pid] != members:
            raise DexnetFileError(f"{subset}: pile id {pid} maps to two member lists")
        out[pid] = members
    return out


def pose_params_json(row: np.ndarray) -> str:
    """The six hand_poses values as JSON with their documented meaning and unit in each key."""
    return json.dumps({k: float(v) for k, v in zip(PLANAR_COLS, row)})


def row_json(row: np.ndarray) -> str:
    """Exact JSON array of a float row (float32 widened to Python float; nothing rounded)."""
    return json.dumps([float(v) for v in row])


# ----------------------------------------------------------------------
# Validity checks (vectorised). Each returns (passed: bool[n], detail: list[str|None])
# ----------------------------------------------------------------------
def check_pose_finite(hand_poses: np.ndarray):
    ok = np.isfinite(hand_poses).all(axis=1)
    det = []
    for i, o in enumerate(ok):
        det.append(None if o else "non-finite in columns " +
                   ",".join(PLANAR_COLS[j] for j in np.flatnonzero(~np.isfinite(hand_poses[i]))))
    return ok, det


def check_planar_params_complete(hand_poses: np.ndarray):
    """All six planar parameters present (6 columns, none NaN)."""
    if hand_poses.ndim != 2 or hand_poses.shape[1] != 6:
        return np.zeros(hand_poses.shape[0], bool), ["hand_poses row does not have 6 values"] * hand_poses.shape[0]
    ok = ~np.isnan(hand_poses).any(axis=1)
    return ok, [None if o else "missing planar parameter(s)" for o in ok]
