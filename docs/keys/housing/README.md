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
- `WA_HOUSING_BUNDLE_KEY_v0.2.json` (2026-12-20): restates two items of v0.1 and changes nothing else; v0.1 stays
  as written and is still graded. T18: v0.1 gave 23,845 with unit "code records (recordnum)", but that is the row
  count; record 1046769-VI sits on two rows that differ only in street line and ZIP, so the distinct recordnum count
  is 23,844 (Requests 23,246, Cases 598), and "of" is 253,825 recordnum on 253,828 rows. T13: the score value is
  named `hud_published_points`, because bundle field names never hold score-like words. Found by the first build;
  confirmed by the second recount below, not copied from the bundle.
- `housing_key_recount_v2.py` and `housing_key_recount_v2_output.json`: the second independent recount. It counts
  T18 by recordnum with the row counts beside it; every other section matches recount v1 exactly.
- `grade_housing_key.py`: the grader, now reading every expected value from the key given (its first version typed
  v0.1's numbers into the record recounts, so a restated key could not pass them). Grading the first Washington
  bundle (seal c3f552589161...): v0.1 70/72, failing only T18 and its recount; v0.2 72/72. Its record recounts and
  checks read the key; its traps (X01 to X16) are the Washington key's own, and each state's key will carry its own.
  Two checks tightened after the code review on this pull request (2026-12-20): the privacy check now reads every
  field name in every sealed data file and the manifest, not only the records (X16 says "any sealed file"); and X10
  now requires each name or address match record itself, its spine rows and its records_spine rows to be labeled
  shared_detail_not_identity and admin-only, with every match record covered, so an empty spine can no longer pass.
  Proof: five altered copies of the bundle (a banned field on an entity, a banned field in records_spine, one match
  record made public, every match spine row removed, one records_spine match row made public) each pass the earlier
  grader and fail the fixed one on the right check. The sealed bundle still grades v0.1 70/72 and v0.2 72/72.

Alexander's standing rule (2026-12-20 03:23 UTC): Washington is the proof set, and the same lane goes to every
state. The builder (project files `export-format/tools/build_housing_bundle.py --state XX`) runs the national files
for any state; a state's own pieces live in `housing_state_<st>.py`. A second state gets its own key, written and
committed before its bundle is built.

The raw inputs and their manifest (source, retrieval date, size, sha256) are in the project files folder
`housing-lane/wa-2026-12-v1/`. Two large CSVs are stored gzipped there; gunzip them before running.

What v1 does not hold, and why, is listed in the key under `expected_gaps_must_name`. No county parcel file
is held yet, so v1 makes no parcel join.

## Key v0.3 (2026-12-20), written before the second edition is built

`WA_HOUSING_BUNDLE_KEY_v0.3.json` carries every item of v0.2 unchanged and adds two requirements:
- a plain-language synopsis, `report/00-synopsis.md`, first among the reports and at the front of both readable editions
  (Alexander, 2026-12-20 07:36 UTC: every vertical lane's bundle opens with an easily readable synopsis). Its
  at-a-glance numbers must equal the key's totals, it carries no rate or ranking word, and no line rests on an
  admin-only item;
- S04: no machine-local path in any sealed file, with S01's replay built from a copy of the inputs in another folder
  (code review on PR 159: builder 0.2.0 wrote the input list's project-files path into data/documents.json).

The grader grades SYN, SYN_FRONT and S04 only when the key asks for them, so v0.1 and v0.2 grade as before. On the
sealed first edition it gives v0.3 70/72 (no synopsis, and its documents list holds the project-files path), as expected.

Correction before the second edition was graded (2026-12-20): SYN_FRONT looked for the text "01. Record", but report 01's
heading is "01. The record"; it now finds report 01 by its heading tag. The second edition (seal 2d122d7c...) grades
v0.3 75/75, v0.2 72/72 and v0.1 70/72 (T18 only), and a replay built from another folder gives the same SHA256SUMS.
