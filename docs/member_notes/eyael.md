# Eyael Lera: what I own and can explain

Project Instructions §21: every member can explain one SQL query and one integrity check aloud.

## My part of the project

I own the source and reproducibility side (README §2–3, `etl/inventory.py`) and the exports (`etl/export.py`). The inventory script lists every file inside `dexnet_2.1.zip` (1,564 files) with its size and SHA-256 in `docs/SOURCE_INVENTORY.csv`, so anyone can check they have the same archive (678,345,647 bytes). The export script writes the six contract CSVs in `exports/` from the export views.

One decision I made: every export is sorted by its natural key, so running the export twice gives byte-identical files. Our fresh-clone rebuild test (`docs/fresh_rebuild_test.md`) confirmed the exports came out identical, apart from the random run ID.

One thing I found: the export headers must match the instructor's templates exactly, character for character. `tools/check_contract.py` compares all six headers with `SHARED_DATABASE_CONTRACT.md`, and they all match (`docs/CONTRACT_CHECK.md`).

## My SQL query: Q6 (piles that contain the most of our objects)

In Dex-Net 2.1 each datapoint comes from a simulated pile of objects. Q6 asks: which piles contain the most of our objects? It joins `scenes` → `scene_objects` (which objects are in each pile) → `observations` → `grasps` (our datapoints from that pile), then sorts by the number of our objects.

The top piles are all in the eps_90 subset, for example `dexnet_2.1_eps_90:pile_3693` with 7 of our objects and 41 of our datapoints. That makes sense because eps_90 is our biggest subset (51,283 of 76,918 datapoints). In total we have 20,620 piles and 37,532 pile-object links.

## My integrity check: Loaded = allocated per object

This check makes sure we loaded exactly what the instructor assigned us, with nothing missing and nothing extra. In `etl/validate.py`, "objects whose loaded datapoints != allocated datapoints" compares, for every object in `team_allocation`, the number of grasps loaded with the number in `allocation/team_4.csv`. Two related checks are "allocated objects with no grasps loaded" and "objects in the DB that are not in the allocation".

All three are 0, and the totals match: 729 objects and 76,918 datapoints, allocated and loaded (`docs/validation_report.md`, Q1). For example, the spot-check object `1053d262…` has 19/36/83 datapoints in eps_10/50/90 in both the allocation and the database (`docs/QUERY_RESULTS.md`).

_Reviewed and confirmed by Eyael Lera._
