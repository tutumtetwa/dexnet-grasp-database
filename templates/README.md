# Export templates

Copy the instructor's six export templates here, using the exact file names:

- export_manifest.csv
- object_properties_export.csv
- scene_links_export.csv
- grasp_validity_export.csv
- ingest_runs_export.csv
- grasp_configurations_export.csv

`etl/export.py` reads the header row of each template and writes columns in
that order. It stops with an error if a view (`sql/views.sql`) is missing a
template column. Rename that column in the view to match.
