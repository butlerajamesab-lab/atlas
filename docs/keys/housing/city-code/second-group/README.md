# City code violations, second group of cities: draft answer key

`US_HOUSING_CITY_CODE_KEY_v0.8-draft.json` holds the proposed cities, rules, traps and counts. Nothing is built from it. It extends key v0.7, which is unchanged.

Run from a working folder with a `raw/` folder: `arc.py <cle|det|lou|col|ind>`, `ckan.py <pit|hou|hou_old>`, `stl.py`, `geo8.py`, `mf.py <HUD contracts workbook>` (needs openpyxl; `stl.py` needs pyproj), then `match8.py`, `second8.py` (separate code) and `make_key.py`. The match rules come from `../match.py`, unchanged.

Owner names, inspector names, notes, findings and letter text are not saved. St. Louis's feed sends them, and `stl.py` drops them before writing its file. Raw copies are in project files under `housing-lane/city-code-2026-12-23-second-group/raw/`.
