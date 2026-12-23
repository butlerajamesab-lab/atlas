# City code violations at HUD-assisted housing: answer key v0.7 (draft)

Key first. Alexander saw v0.3 on 2026-12-22 and said "Go." on 2026-12-23 (03:47 UTC). v0.4 to v0.6 were committed before any builder code; v0.7 corrects one Los Angeles reason count that v0.6 copied from the older recount.

- Current: `US_HOUSING_CITY_CODE_KEY_v0.7.json`, `city_code_rows_recount_v6.json`, `city_code_recount_v6_output.json`, and `second_recount.py`, written apart from the first.
- The builder's layer is `export-format/tools/housing_city_code.py`; `grade_city_layer.py` grades a bundle, `split_city_layer.py` proves everything outside the layer is unchanged, `tamper_city_layer.py` runs the altered copies.

- `US_HOUSING_CITY_CODE_KEY_v0.3.json`: what the layer must show, must not show, and the numbers it must reproduce.
- `city_code_recount_v3_output.json`: the raw recount behind every number, with the sha256 of each raw file.
- `run_all.sh <HUD workbook> <empty folder>`: the whole recount from a fresh pull, in order, ending with a key built from that pull in the same folder. It never writes into this folder.
- Raw files as pulled on 2026-12-22 (gzip): project files `housing-lane/city-code-2026-12-22/`. City files change daily, so a new pull will not give the same counts. To repeat these counts offline, unpack the raw files into `<folder>/raw`, set `CV_DIR=<folder>`, and run only `match.py` and `final.py`.
- v0.1 and v0.2 and their recount outputs are kept as history. Each later key says what it corrected (`restated_from_...`).
- `test_match.py` holds the address rule tests.

No city file prints a HUD property number, so every tie rests on the address, and where the city prints coordinates, on the map location too. None is an official ID match.

Undo: the national key v0.10 and the fifth-version slices read this folder; go back to national key v0.9 and the fourth versions before removing it.
