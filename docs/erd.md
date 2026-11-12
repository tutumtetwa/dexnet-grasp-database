# ER diagram (Team 4, Dex-Net 2.1)

This renders on GitHub (Mermaid). PK = primary key, UK = unique natural key, FK = foreign key.
Every data table also has `ingest_run_id → ingest_runs`. Most of those links are left out below to keep the diagram readable.
The tables used only by BODex (`grasp_configurations`, `hand_models`, `hand_joints`) exist so the eight team databases merge, but they're empty for Team 4.

```mermaid
erDiagram
    dataset_sources ||--o{ objects : "dataset_code"
    dataset_sources ||--o{ grippers : "dataset_code"
    dataset_sources ||--o{ metric_definitions : "dataset_code"
    dataset_sources ||--o{ scenes : "dataset_code"
    simulation_protocols ||--o{ metric_definitions : "protocol_code"

    objects ||--|| split_assignments : "1:1"
    objects ||--|| team_allocation : "1:1 (our table)"
    objects ||--|{ object_physical_properties : "3 rows, all NULL"
    objects ||--o{ grasps : "object_id"
    grippers ||--o{ grasps : "yumi_5cm"

    scenes ||--o{ scene_objects : "pile members (ours)"
    objects ||--o{ scene_objects : ""
    scenes ||--o{ observations : "depth image per datapoint"
    observations ||--|| grasps : "same datapoint"

    grasps ||--|| grasp_planar_poses : "6 planar params (our table)"
    grasps ||--|{ grasp_metrics : "3 metrics, long form"
    metric_definitions ||--o{ grasp_metrics : "metric_id"
    grasps ||--|{ grasp_validity_flags : "one per check"
    validity_checks ||--o{ grasp_validity_flags : "check_code"

    ingest_runs ||--o{ ingest_run_files : "files read + SHA-256"
    ingest_runs ||--o{ grasps : "lineage"

    objects {
        bigint object_id PK "internal"
        varchar dataset_code FK "UK1 = dexnet21"
        varchar source_object_id "UK1, grasped_obj_keys value"
    }
    scenes {
        bigint scene_id PK "internal"
        varchar source_scene_id "UK, subset:pile:id"
        varchar source_subset "eps_10/50/90"
        int source_pile_id
        text source_member_keys "pile_id_mappings.json"
    }
    observations {
        bigint observation_id PK "internal"
        bigint scene_id FK
        varchar source_observation_id "subset:NNNNN:row"
        varchar relative_path "depth_ims_tf_table_NNNNN.npz"
        int source_traj_id
        varchar camera_intrinsics_json
        varchar camera_pose_json
    }
    grasps {
        bigint grasp_id PK "internal"
        bigint object_id FK "UK1"
        varchar source_grasp_id "UK1, subset:NNNNN:row"
        varchar gripper_id FK "yumi_5cm"
        varchar pose_representation "planar_image"
        varchar source_variant "subset"
        varchar source_file_relpath "hand_poses_NNNNN.npz"
        int source_row_index "0-based"
        bigint observation_id FK
    }
    grasp_planar_poses {
        bigint grasp_id PK
        double center_row_px
        double center_col_px
        double depth_m
        double axis_angle_rad
        double approach_angle_rad
        double width_px
    }
    grasp_metrics {
        bigint grasp_id PK
        int metric_id PK
        double value_numeric
        varchar value_state
    }
    team_allocation {
        bigint object_id PK
        int est_datapoints "exact, used to prove 100%"
        varchar source_file
        varchar note
    }
    split_assignments {
        bigint object_id PK
        varchar split "train|val|test"
        varchar split_origin "primary_object_split_v1"
    }
    ingest_runs {
        char ingest_run_id PK "UUIDv4"
        varchar script_version
        bigint rows_parsed_loaded_rejected
    }
    ingest_run_files {
        char ingest_run_id PK
        varchar relative_path PK
        char sha256
        bigint size_bytes
    }
```
