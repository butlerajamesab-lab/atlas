# City code violations, second group of cities

**Current:** `../US_HOUSING_CITY_CODE_KEY_v0.8.json` (all 15 cities) and `../../national/US_HOUSING_FEDERAL_SLICE_KEY_v0.11.json`. Alexander chose "Build all seven" on 2026-12-23 05:59 UTC.

`US_HOUSING_CITY_CODE_KEY_v0.8-draft.json` is the draft he read. It is kept as it was, and three details in it are superseded: it counted file rows, not cases, for Columbus and Indianapolis, and it called Louisville's file "2026 only" when it holds the last 30 days. No count of matched properties changed.

Run from a working folder with a `raw/` folder: `arc.py <cle|det|lou|col|ind>`, `ckan.py <pit>`, `stl.py`, `geo8.py`, `mf.py <HUD contracts workbook>`, `descriptions.py`, then per city `final8.py <city> <out>` and `second_rows8.py <city> <out>/part_<city>.json` (separate code), then `merge8.py <first round pull> <this pull> <out>`. The match rules come from `../match.py`, unchanged. `match8.py`, `second8.py` and `make_key.py` made the draft.

Owner names, inspector names, notes, findings, letter text and unit numbers are not saved. St. Louis's feed sends some of them, and `stl.py` drops them before writing its file. Raw copies are in project files under `housing-lane/city-code-2026-12-23-second-group/`.
