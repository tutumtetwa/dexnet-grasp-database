# Export templates

The six `RESEARCH_EXPORT_*_TEMPLATE.csv` files hold the header row of each research export, as listed in *CS430 Project Instructions* §16 and `SHARED_DATABASE_CONTRACT.md` §7 (v1.1); `tools/check_contract.py` confirms they are identical:

| Template | Export | Columns |
|---|---|---:|
| `RESEARCH_EXPORT_MANIFEST_TEMPLATE.csv` | `export_manifest.csv` | 25 |
| `RESEARCH_EXPORT_OBJECT_PROPERTIES_TEMPLATE.csv` | `object_properties_export.csv` | 14 |
| `RESEARCH_EXPORT_SCENE_LINKS_TEMPLATE.csv` | `scene_links_export.csv` | 9 |
| `RESEARCH_EXPORT_GRASP_VALIDITY_TEMPLATE.csv` | `grasp_validity_export.csv` | 10 |
| `RESEARCH_EXPORT_INGEST_RUNS_TEMPLATE.csv` | `ingest_runs_export.csv` | 13 |
| `RESEARCH_EXPORT_GRASP_CONFIGURATIONS_TEMPLATE.csv` | `grasp_configurations_export.csv` | 16 |

`etl/export.py` copies the first line of each template as the export header, and checks after writing that the two are byte-identical. If the instructor's own template files arrive, overwrite these with them and rerun `python -m etl.export`.
