# Washington housing evidence lane: answer keys

Housing is the third domain (V-01 in the spines inventory). Alexander decided the scope on 2026-12-20:
the spine is land and owners, HUD Section 8, public housing and tax credits are Overlay 1, and four
areas hang off the spine (market-rate owners and sales; manufactured-home communities; city registries,
code records, state subsidies and tax breaks; evictions and the mortgage and foreclosure sub-lane).

- `WA_HOUSING_BUNDLE_KEY_v0.1.json`: the answer key, written before any housing builder exists. Not frozen
  (freezing is Alexander's call).
- `housing_key_recount_v1.py`: the independent recount over the pinned raw files.
  Run: `python3 -I housing_key_recount_v1.py <inputs_dir> out.json`.
- `housing_key_recount_v1_output.json`: its output on the pinned inputs (all 44 key values match).

The raw inputs and their manifest (source, retrieval date, size, sha256) are in the project files folder
`housing-lane/wa-2026-12-v1/`. Two large CSVs are stored gzipped there; gunzip them before running.

What v1 does not hold, and why, is listed in the key under `expected_gaps_must_name`. No county parcel file
is held yet, so v1 makes no parcel join.
