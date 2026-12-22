# City code violations at HUD-assisted housing: answer key v0.3 (draft)

Key first. No builder code exists for this layer, and none is written until Alexander has seen the key.

- `US_HOUSING_CITY_CODE_KEY_v0.3.json`: what the layer must show, must not show, and the numbers it must reproduce.
- `city_code_recount_v3_output.json`: the raw recount behind every number, with the sha256 of each raw file.
- `run_all.sh <HUD workbook> <empty folder>`: the whole recount from a fresh pull, in order, ending with a key built from that pull in the same folder. It never writes into this folder.
- Raw files as pulled on 2026-12-22 (gzip): project files `housing-lane/city-code-2026-12-22/`. City files change daily, so a new pull will not give the same counts. To repeat these counts offline, unpack the raw files into `<folder>/raw`, set `CV_DIR=<folder>`, and run only `match.py` and `final.py`.
- v0.1 and v0.2 and their recount outputs are kept as history. Each later key says what it corrected (`restated_from_...`).
- `test_match.py` holds the address rule tests.

No city file prints a HUD property number, so every tie rests on the address, and where the city prints coordinates, on the map location too. None is an official ID match.

Undo: remove this folder. Nothing else reads it.
