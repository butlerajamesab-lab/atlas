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

## Every other state: national key v0.1 (2026-12-20), written before any national slice is built

Alexander's rule (2026-12-20 03:23 UTC): "If it's done in one state, it has to be done in all the states." Washington is
the proof set. `national/` holds the key for the 51 other jurisdictions (49 states, DC, Puerto Rico), each a sealed
bundle built from the national files only; Washington keeps its own deep line (wa-housing-2026-12-v2, key v0.3).

- `national/pulls/`: the scripts that fetched the national inputs on 2026-12-20: CFPB mortgage complaints per state
  (curl; each of the 52 files equals CFPB's own state count), HMDA lender lists and action counts for 2024 and 2025,
  one USAspending pull of FY2025 direct payments for programs 14.195, 14.157, 14.181 and 14.856 (27,085 rows,
  27,079 Award IDs), and all award years and transactions for every contract of the 110 properties on the Section 8
  file whose published score is 30 or less.
- `national/housing_key_recount_us_v1.py` and its output: the independent recount, per jurisdiction, of T01 to T16,
  T22 and T23 in the Washington key's shape. On Washington it agrees with key v0.3 on all 18 totals (the national
  program pull gives the same 489 award records, field for field, as Washington's per-contract search).
- `national/housing_key_recount_us_v1_rollup.py` and its output: what no slice holds, from the same files. The 52
  members hold 23,573 of HUD's 23,621 Section 8 properties; the rest are 23 with a blank state_code and 25 in Guam,
  the Northern Mariana Islands and the U.S. Virgin Islands (American Samoa has tax-credit projects only). Of the
  27,079 award IDs, 26,524 sit on contracts at member properties; 28 on territory contracts; 26 equal a contract
  number with no suffix and stay out under the contract-number-plus-hyphen rule, as in Washington; 212 have no hyphen
  and 289 have a prefix that is no HUD contract number.
- `national/make_us_housing_key_v0_1.py`: writes the key from the two recount outputs and checks the Washington
  regression; nothing is read from a builder or a bundle.
- `national/US_HOUSING_FEDERAL_SLICE_KEY_v0.1.json`: the key. Per jurisdiction: 18 totals and 5 or 6 findings (the
  30-or-less finding only where T13 is above 0). Shared: 6 law rows, 10 gaps (the referral gap only where T13 is above 0;
  no "not yet pulled" gap anywhere), privacy rules, traps NX01 to NX18, the cover and synopsis rules, seal checks S01 to S04,
  and the roll-up's expectations. Not frozen (freezing is Alexander's call).
- `national/grade_housing_national.py`: the grader for one slice (`--state XX`), adapted from the Washington grader before
  any build. It also fails a slice that carries a total, finding or law row the key does not state, so no Washington piece
  can ride into another state.

### National key v0.2 (2026-12-20), written before the slices are rebuilt

The first national run found one defect in key v0.1: recount v1 wrote UPCS inspection IDs, which HUD's files store as
numbers, with a trailing ".0" (709104.0) in T13's inspection_id. HUD's ID is 709104. `national/housing_key_recount_us_v2.py`
reads every inspection ID the way it reads property IDs; its output differs from v1 in exactly 9 values (T13 inspection_id in
AL, DC, FL, IL, MO, ND, NY, OH, PA) and nowhere else. `national/US_HOUSING_FEDERAL_SLICE_KEY_v0.2.json` (written by
`national/make_us_housing_key_v0_2.py`) carries every item of v0.1 and lists the 9 restated values under `restated_from_v0_1`.
v0.1 stays as written and is still graded. The same run also found three builder defects (fixed in builder 0.4.1, not in the
key): HUD owner and agent names with a line break split report tables; HMDA's two published counts differ by a few records in
11 jurisdictions and stopped those builds; a finding resting on one record (admin-only) was cited in the public synopsis.
Same-day transactions after an inspection are now listed in the key's stated order.

### The 51 slices and the roll-up, built 2026-12-20

- Builder `export-format/tools/build_housing_bundle.py` 0.4.1 (sha256 5a7e877059ba...). Kept beside it: 0.3.1 as
  `build_housing_bundle_a3eedf95.py` (built nothing national; its Washington output is wa-housing-2026-12-v2 except the builder
  block) and 0.4.0 as `build_housing_bundle_daa505b7.py` (the first national run, whose failures found the defects listed above;
  nothing it built was kept).
- Washington regression (`national/proof/wa-regression-builder-0.4.1.json`): Washington built with 0.4.1 from the same pinned
  inputs gives all 17 data and report files byte for byte the same as the sealed wa-housing-2026-12-v2; only the manifest's
  builder block differs.
- Every slice (`national/proof/national-slices-results.json`): 12 of 12 shared checks; every graded item against key v0.2
  (67 to 69 items per slice); a second build from another folder, with the input list renamed, gives the same SHA256SUMS.
  Against key v0.1 each slice fails only NX12 (its manifest names v0.2), plus T13 in the 9 jurisdictions whose inspection
  IDs v0.2 restated. Nothing else differs.
- The roll-up: `export-format/tools/build_housing_rollup.py` 0.1.1 (seal e0770bb492e8...; 0.1.0 kept as `build_housing_rollup_3884cd57.py`, whose roll-up was never placed) pins all 52 members by seal (the 51 slices and
  wa-housing-2026-12-v2), reads a member's totals only after its manifest matches its own SHA256SUMS line, and stops if any
  sum over the members differs from the same count on the national file (properties, contracts, both inspection files,
  tax-credit projects, award records, CFPB complaints; all agree). It carries no rows and no findings, and opens with a
  plain-language synopsis. 12 of 12 checks; `national/grade_housing_rollup.py` (written for the key's rollup block):
  39 of 39 against v0.2, 38 of 39 against v0.1 (R_KEY_NAMED only). Replay identical. Six altered copies (a total, a gap,
  a pin seal, an award class, a carried row, Washington pinned by its first edition's seal) each fail the grader. `export-format/tools/render_housing_rollup_readable.py`
  prints its one readable edition (the slice renderer is unchanged; its helpers are copied).
- `national/scripts/`: the session's staging, run and placement scripts (they name the session's scratch paths).

### Code review on PR 162 (Codex, 2026-12-20), each finding checked

- **Washington counts in two national definition texts (real; text only).** In keys v0.1 and v0.2, `totals_defined` describes
  T04 as owners of "the 431 <ST> properties" and T12 as codes on "the 489 award records": Washington's counts, carried over
  because the generator's text replacement missed them. No value is affected: every jurisdiction's expected values come from
  its own recount, the grader compares values, and each slice's own total text names its own counts (CT: "the 409 CT
  properties"). Keys are not edited after a build, so the two texts are corrected in the next key version, not in place.
- **HMDA's two counts differ in 11 jurisdictions (real; handled by builder 0.4.1).** The filer list and the action
  aggregation, both published by the FFIEC, differ by a few hundred records in 2025 for CA, FL, IN, LA, MI, MN, MS, SC, TN, UT
  and VA (MI: 418,530 by action, 417,940 by filer). The difference is the source's own, so it cannot be reconciled here; the
  key records both under `hmda_check`, and builder 0.4.1 (in this PR) states both numbers in T23's rule instead of stopping.
  Those 11 slices pass T23.
- **The award pull could stop quietly on an empty page (real; the pull made was complete).** `pulls/pull_usa_programs.py`
  ends a program's loop on an empty page without checking the count. The pull these slices use read every row:
  `pulls/usa_fy25_pbra_programs.jsonl.meta.json` records rows read equal to USAspending's starting count for all four programs
  (19,546; 3,362; 3,990; 187). The script stays as run, because every slice pins its bytes; `scripts/stage_state.py` and
  `scripts/stage_rollup.py` now refuse to stage a pull whose rows read differ from that count for any program (tested with a
  short count), and staging the real pull gives the same input lists as before.
- **The roll-up accepted any Washington edition with the same totals (real; fixed in roll-up builder 0.1.1).** Builder 0.1.0
  checked a member's manifest against its own SHA256SUMS but not Washington's seal against the edition the key pins
  (`scope.washington.seal`, wa-housing-2026-12-v2); WA v1 has the same totals. 0.1.1 stops unless the seal matches (tested with
  WA v1), and the roll-up grader adds R_WA_EDITION. The 0.1.0 roll-up had pinned the right edition, and was never placed; the
  0.1.1 roll-up is the one placed.

### Placed 2026-12-20

The compact set is in project files under export-format/bundles/<folder>/: each slice's bundle.zip (every sealed file byte for
byte), export_meta.json, both PDFs, check and grade results, and a README; the roll-up folder whole. 431 files, 188,695,835
bytes, each read back right after copying and again ten seconds later (0 failures); per-file record in project files
housing-lane/national-2026-12-v1/placement-record.json. The copy-out thread sweeps it into the archive bucket.

## Key v0.4: the elder-care v24 packet format (2026-12-20)

Alexander, 18:31 UTC, about the WA elder-care v24 readable edition: "All lanes should be like this. Look this output this is
amazing." Key `WA_HOUSING_BUNDLE_KEY_v0.4.json` is written and committed before builder 0.5.0 or any renderer change. It
carries every v0.3 item unchanged except one restated rule (the readable synopsis now prints its citation codes as small grey
codes, as v24 does), and adds:

- **T24**, how many of the 431 HUD Section 8 properties carry each kind of linked record;
- **expected_cross_vector**: a sealed `data/cross_vector.json` with a property-by-property view (431 rows, in property_id
  order), the overlap of every pair of property-touching findings (15 pairs, zeros included; pairs with the admin-only Seattle
  address finding are admin-only), and the view's not_shown list;
- **expected_entity_tables**: the rows each finding's page must name (33 owners, 65 agents, 30 properties with 34 misplaced
  awards, 7 properties and developments at 59, 1 property at 30 or less, 46 addresses admin-only);
- **packet_format** P01-P12 (cover, cited synopsis, how to read, record in numbers, findings at a glance and label rules, one
  page per finding with its law and entities, the vectors side by side, named as HUD lists them, gaps, sources with full
  sha256, how to check, two editions) and traps X17-X20.

Every value comes from `housing_key_recount_crossvector_v1.py` (mode `wa`) over the same pinned raw files; output in
`housing_key_recount_crossvector_v1_wa_output.json`; key written by `make_wa_housing_key_v0_4.py`. The same recount runs in mode
`us` for the national key v0.3, which is written after WA v3 is built so it can pin WA v3's seal.

## Results in the v24 format, and what the runs found (2026-12-20)

**Washington v3** (`wa-housing-2026-12-v3`, seal `13e080e8912ec980...`, builder `da9e533d`, supersedes v2): 12 of 12 shared
checks, 102 of 102 items of key v0.4, the same seal when rebuilt from copied inputs in another folder. Public edition 53 pages,
admin 61. Thirteen altered copies (overlap number, row order, an award sum, a dropped finding link, an admin code or an admin
page in the public edition, "linked" or "rank" in the vectors text, a dropped entity row, the property table out of order, the
synopsis codes removed, a grid box changed, and a synopsis line resting on a record only an admin-only finding holds) each fail
the item aimed at them (`national/proof/wa-v3-tamper-results.json`, script `national/scripts/tamper_wa.py`). Built again with
the earlier builder `76132873`, every sealed file but the manifest's builder field is identical
(`national/proof/wa-regression-builder-da9e533d.json`).

**The 51 national slices, v2** (`<st>-housing-federal-2026-12-v2`, each superseding its v1 by seal), graded by
`national/grade_housing_national.py` with the shared packet checks in `housing_packet_checks.py`:

- National key v0.3 (written before any v2 build) listed no admin-only findings. The first pass stopped at 29 slices: the
  bundles rightly put the score-59 finding behind the admin gate in HI, IA and ID, where it rests on a single record
  (Alexander's rule, 2026-12-19 09:21 UTC). Key **v0.4** states the rule and the five jurisdictions it touches (HI, IA, ID,
  NV, VT). The same pass showed the renderer dropping the synopsis table (fixed; the grader now requires every printed code),
  and that the v1 slices' synopsis listed the single property of that admin-only finding in its table (builder fix; the
  grader now fails any synopsis line resting on such a record). The v1 slices placed earlier carry that defect.
- Graded against v0.4, 49 of 51 passed every item (`national/proof/national-v2-first-pass-key-v0.4.json`). Texas was the
  grader's misreading: a HUD property name holds another property's ID ("PARADISE GARDENS (also see 800501061)"); the grader
  now counts only IDs that open a cell or a list item, which agrees with the key in all 102 entity tables. Ohio was the key's
  error: its spot row wrote a $0 award sum for a property with no award record. Key **v0.5** restates it as blank with the
  reason (unknown is never written as zero).
- Reading the PDFs found one more defect the grader did not yet test: the five public editions said the single-record
  finding "rests on address text alone". The renderer now gives each held-back finding its own reason, and the grader's P12
  fails the old wording (checked on the old Hawaii render). Washington's editions are byte-identical after the change.
- Rebuilt naming key v0.5: all 51 pass 12 of 12 checks and every key item (95 to 97), with the same seal on replay
  (`national/proof/national-v2-results.json`).

**Roll-up v2** (`us-housing-federal-2026-12-v2`, seal `2a9522f65a83c3e7...`, builder 0.2.0, supersedes v1, pins the 51 v2
slices and Washington v3): 12 of 12 checks, 41 of 41 items of key v0.5, same seal on replay; six altered copies fail
(`national/proof/rollup-v2-tamper-results.json`). The readable edition now prints the cited synopsis and how to check.

The shared checker used was project files' `check_bundle.py` `98d03219` (the pharmacy lane's additive change); atlas's
`4f1a2f9a` gives byte-identical results on Hawaii, Texas, Ohio and the roll-up.

## Exclusions and federal court cases (2026-12-21)

Alexander, 2026-12-20 23:33 UTC, answering five proposed additions to the lane ("Let's fucking move"). The first two are
built: HUD's exclusions on SAM.gov's current exclusion list, and the federal courts' own civil case file for nature of
suit 443 (which the codebook names "Civil Rights Accommodations": housing and public accommodation claims together).

**Sources**, each fingerprinted in the input lists: SAM.gov Exclusions Public Extract V2 (release 26354); the Federal
Judicial Center's Integrated Data Base, civil cases filed 1988 onward (`cv88on_0.zip`), cut to nature of suit 443 by
`exclusions-courts/filter_idb_nos_v2.py` (32,365 rows); the FJC civil codebook; 2 CFR parts 180 and 2424 (eCFR,
2026-12-01); 42 U.S.C. 3613 and 3614 (GPO).

**Keys first.** `WA_HOUSING_BUNDLE_KEY_v0.5.json` (0ef54a0) and `national/US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json`
(19dc933) were committed before the builder that satisfies them, from the independent recounts in `exclusions-courts/`
(`recount_exclusions_v2.py`, `recount_courts_v2.py`). They add totals T25 to T30, five findings, five gaps and traps X21 to
X31 (national NX23 to NX33).

**Decided for this layer** (disclosed in the keys and each README; reversible on Alexander's word):

- Excluded individuals are counted, never named, and their SAM Numbers, UEIs and addresses are not carried. HUD's rules let
  it exclude the people its programs serve, subsidized tenants among them (2 CFR 2424.995(h), 2424.1017), so an individual
  record cannot be shown to be a business actor. Firms are named as SAM lists them, including a firm SAM files under its
  owner's name.
- Court party names are kept only where the organization rule accepts them, and only in the admin edition (each rests on
  one row of the court file). A docket number is carried only where the first plaintiff is an organization or the United
  States is the plaintiff.
- The court file's amount demanded and amount received are never read (the codebook warns against the amount received).
- A HUD owner or agent name equal to a court defendant or an excluded firm is a shared name only
  (`shared_detail_not_identity`), admin edition, never counted as the same organization. No official ID ties a SAM firm or
  a court party to a HUD participant ID.

**Washington v4** (`wa-housing-2026-12-v4`, seal `298293e379823001...`, builder 0.6.0 `969e038e`, supersedes v3):
12 of 12 shared checks, 129 of 129 items of key v0.5, same seal on a replay from another folder
(`exclusions-courts/proof/`). Every v3 record, finding, gap, quote, law row, entity and total is in v4 unchanged
(`wa-v3-to-v4-carry-forward.json`; the one v3 document replaced is the input list). 20 altered copies each fail the item
aimed at them (`wa-v4-tamper-results.json`, script `scripts/tamper_wa_v4.py`); that run found one real gap in the grader,
closed by the new item XC_PUBLIC_COURT_NAMES (a court name in the public edition).

**The 51 slices, v3** (`<st>-housing-federal-2026-12-v3`, each superseding its v2 by seal): all pass 12 of 12 checks and
every item of key v0.6 (120 to 125), with the same seal on replay (`national/proof/national-v3-results.json`, which also
keeps each slice's first-run result).

**Roll-up v3** (`us-housing-federal-2026-12-v3`, seal `936cbe43f7b4eb3f...`, builder 0.3.0 `5d98d0a6`, pins the 51 v3 slices
and Washington v4): the builder stops unless the members' exclusions and court records sum to the national files less what
lies outside them (GU 1, VI 6 and 9 with no state; GU 11, MP 10, VI 29). 12 of 12 checks, 57 of 57 items, same seal on
replay; 12 altered copies fail and the unaltered copy passes (`national/proof/rollup-v3-tamper-results.json`).

**What the first runs got wrong.** Fourteen slices failed an item on their first run (AR, AZ, CA, CO, CT, DC, FL, GA, HI,
IL, MA, MO, NJ, PA; the items are kept in `national/proof/national-v3-results.json`), and NV, OH and NY failed on a later
pass while the screen was being corrected. Every failure was the name screen or a grader item misreading the bundle, never
the data, and no seal changed in fixing them. The readings, each marked in `housing_xc_checks.py` or
`exclusions-courts/scripts/make_screen_060.py` with the slice that first showed it: place names, street addresses and
"attorney general" read as people's names (CT, DC, DE, GA, HI); an excluded owner's name inside a firm name SAM lists (IL,
MA); a company's court name that holds a common person's name (NJ); court names cut at 30 characters that are the start of
a housing authority's name (NV, OH); a council's short court name against the bundle's own "the Fair Housing Act" (PA); the
builder's own description of a stream, and upper-case court names against ordinary prose (FL); a form that is part of an
organization or property name another record carries (AR, AZ); a company name holding the word "clean" read as the bundle
calling a record clean (AZ); a shorter form of an accepted court organization's own name (the Oregon pilot). After the last
fix every slice was graded again with one checker file.

**A correction of my own.** Two comments in `housing_xc_checks.py` and the screen builder quoted real names as examples.
They were removed before any commit, and the compiled code of each file is byte for byte the same before and after
(marshal of `compile()`; checker bytecode sha256 `0861302432b1c61c...`). Washington, all 51 slices and Washington's tamper
run were then graded again with the cleaned file, so every result names `housing_xc_checks.py` `c47d21cb181e`, the file
committed here. Rule kept from it: no real name is quoted as an example in code, keys or notes.

The screen lists themselves hold names and are scratch: they are built by `make_screen_060.py` from the raw files at check
time and are never placed or committed. The shared checker used was project files' `check_bundle.py` `98d03219`.

### Code review on PR 181 (Codex, 2026-12-21): a check that was not run must not read as 0

The finding was real. Builder 0.6.0 wrote all three kinds into total T30 whenever either new input was present, so a
bundle built with the court file but without the exclusion extract carried "award recipient UEI on the exclusion list: 0"
and "owner or agent name equal to an excluded firm: 0", and T29 carried `excluded_name_hits` as 0 names; a bundle with the
extract but without the court file carried the court kind as 0. Neither check had run. That breaks the lane's own rule
that unknown is never written as zero. No sealed bundle took that path: all 53 current housing bundles were built with
both inputs.

**Builder 0.6.1** (`export-format/tools/build_housing_bundle.py`, sha256 `89b491c4683ccd01...`; 0.6.0 is kept beside it as
`build_housing_bundle_969e038e.py`, the builder Washington v4 and the 51 v3 slices name). With one of the two inputs
read and the other not: T30 lists a kind only when its input was read and its rule says which input was not read; T29
carries `excluded_name_hits` only when the extract was read; the input not read is a named gap (type `input_not_read`,
flag raised); the synopsis and report 01 say so in a cited line, their headings name only what was read, and the
synopsis's method line describes only the check that ran. In the per-property view 0.6.0 was already right: the
exclusions cell says "not checked" without the extract, and the court cell is not written without the court file.

**Proof on the real Washington inputs** (`exclusions-courts/scripts/prove_builder_061.py`, result
`exclusions-courts/proof/builder-0.6.1-proof.json`; eight builds, nothing made up, the one-input cases made by taking the
other input out of the input list):

- Both inputs: 0.6.0 reproduces the sealed Washington v4 seal `298293e379823001...`. 0.6.1 writes the same 21 files; only
  `manifest.json` differs, in `builder_sha256` and `builder_version` alone (and so `SHA256SUMS` and the seal note). Every
  data file and report is byte for byte the same. The sealed bundles therefore stand as built, and are not rebuilt.
- Neither input: the same, byte for byte apart from the builder fields; no total, gap or line of the new layer appears.
- Courts only and exclusions only: 0.6.0 shows the defect (the absent kinds as 0); 0.6.1 leaves them out, keeps every kind
  that was read at the same value, changes no other total, lists the one named gap, and passes 12 of 12 shared checks with
  the flag `input_not_read` raised. The one-input bundles are test builds: never placed, never registered.

The grader has no item for a one-input bundle yet, because no key describes one: both current keys require both inputs.
The first key that allows a state to lack one of them must carry the item before that state is built (key first).

### Where the superseded housing folders are (2026-12-21)

Alexander, 2026-12-21 03:27 UTC: project files keep only the most current data. The backup thread removed the 53
superseded housing folders (the 51 v2 slices, `us-housing-federal-2026-12-v2`, `wa-housing-2026-12-v3`) from project files
at 06:30 UTC, after proving each of the 409 files in the bucket `luminari-project-archive` by size and ETag; nothing was
deleted from the bucket (record: project files `storage-cleanup/SUPERSEDED-REMOVED-2026-12-21.tsv`). Two finished proof
scripts read `export-format/bundles/wa-housing-2026-12-v3/bundle` from project files: `national/scripts/tamper_rollup_v3.py`
(two of its twelve altered copies) and `exclusions-courts/scripts/compare_wa_v3_v4.py` (the carry-forward proof, which
takes the folder as an argument). Their results are kept here. To run either again, restore that folder first from the
bucket prefix `files/export-format/bundles/wa-housing-2026-12-v3/`.

The registry record of this layer's rows is `docs/registry/sealed-bundle-registry/` file 19 (160 housing rows, 53 current).

## Key v0.6: King County land and owners (written 2026-12-21, before any build)

Why: the spine of the housing lane is land and owners, county + parcel number + address, with HUD as an overlay
(Alexander, 2026-12-20 00:15 UTC, Vector A, King County first). The county's sites were allowed on 2026-12-21 at
05:36 UTC; the decline recorded on Dec 20 was an accidental tap (his words, 05:35 UTC).

Order kept, as for every version: raw files pinned, then an independent recount, then the key, then (not yet) the build.

- `king-county/recount_king_county_v1.py` reads only the raw county zips (apartment complexes, parcels, tax accounts,
  sales, lookup) and, for the address and name checks, the HUD, tax-credit, Seattle and Attorney General files the
  fourth edition pins. It imports nothing from the builder. Output: `king-county/king_county_recount_v1_output.json`.
- `king-county/key_items_king_county.py` holds the items (totals T31 to T42, findings f14 to f22, law passages, gaps,
  privacy rules, traps X32 to X45, entity tables, stream counts). Every value is read from the recount output.
- `make_wa_housing_key_v0_6.py` writes `WA_HOUSING_BUNDLE_KEY_v0.6.json` from v0.5 and the recount output;
  `carry_check.py` passes (every v0.5 item is in v0.6 unchanged).

What the recount found before the key was written: naming a tax-mail group by its lowest parcel number alone gave 16
groups a shared name, because a parcel with tax accounts at two addresses sits in two groups. The naming rule was fixed
(order by lowest parcel, then the parcel list, then the address key; `#1`, `#2` where a lowest parcel is shared) and
the recount run again; no other value changed.

Official IDs: a parcel is `county_parcel:53033:<10 digits>` (a parcel number is unique only inside its county); a sale is
`county_sale:53033:<excise tax number>` (the county's own identifier for a sale row is excise tax number + parcel). No
official ID ties a parcel to a HUD property, a tax-credit project, a Seattle record or an Attorney General complaint, so
those ties are address or name text, labeled `shared_detail_not_identity`, admin edition only.

Choices made by the builder of this layer, stated in the key (`decided_king_county`) and Alexander's to reverse:
buyer and seller names are kept only for parties the deed-party organization rule accepts (people, trusts and estates
are counted, never kept); the tax account file's attention line is never read and its mailing address is read only to
group parcels, never kept; a complex's name is carried only for 5 or more units; the latest deed record's buyer is
called the latest recorded buyer, never the owner (the county's bulk account file carries no taxpayer name).

Three wordings of the fourth edition are restated openly for the fifth (`restated_from_v0_5`): the county-parcels gap
(now "the other 38 counties"), the excise-tax-sales gap, and the lines saying county land records were not reached.
No total or finding of v0.1 to v0.5 changes. The key also requires that a build without the King County inputs gives
the fourth edition's data and reports byte for byte.

## Washington fifth version: King County land and owners (built 2026-12-21, after key v0.6)

Built with builder 0.7.0 (`export-format/tools/build_housing_bundle.py`), the Washington profile and the county module
`housing_county_wa_king.py`. Seal `547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0`; it supersedes
the fourth version by seal. The commands are in `king-county/scripts/wa_v5_final.sh`.

What was run, and the result of each (files under `king-county/proof/`):

- Shared checks: 12 of 12 (`wa-v5-end-check-result.json`). 118 names screened, 0 found.
- Key v0.6: 174 of 174 graded, nothing ungraded (`wa-v5-grade-result-key-v0.6.json`). A second build from a copied
  inputs folder, run from another directory, gives the same seal.
- Nothing sealed before changes (`wa-v4-to-v5-carry-result.json`, script `scripts/compare_wa_v4_v5.py`): all 91,746
  records of the fourth version are in the fifth unchanged, with every quote, law row, entity and total; 69,401 records
  are new. Two gaps and one not-shown line in each of two findings are restated, as key v0.6 says.
- The builder's switch (`builder-070-no-county-result.json`, script `scripts/prove_builder_070.py`): from the fourth
  version's inputs, builder 0.7.0 writes the fourth version's data and reports byte for byte (only the builder's own
  fingerprint fields differ), and each of the 51 other jurisdictions rebuilt with 0.7.0 equals its sealed slice in the
  same way. So no slice was rebuilt for this version.
- The fourth version reads the same under the new grader and renderer (`wa-v4-reads-the-same-result.json`, script
  `scripts/prove_v4_reads_the_same.py`): both editions render to the same bytes, and the grade is 129 of 129 with every
  item's detail unchanged.
- Altered copies: `scripts/tamper_wa_v5.py` holds 51 tests (the 20 of the fourth version and 31 for the county layer).
  Result (`wa-v5-tamper-results.json`, run ended 2026-12-21 10:18 UTC): the unaltered copy passes every graded item
  (173 of 173; the run grades without the second build, so the replay item is not among them) and all 51 altered
  copies fail the item each was written to trip.

Readings of the grader corrected on runs before the final grade, each stated in the code beside its check with the run
that showed it: X10, X37, X39 (twice), XC_PACKET and the two gap lists. None changed a value in the bundle. The first
build and the final build have the same seal.

Known limits of this version, stated in its README and report:

- A party the deed-party organization rule keeps is carried as recorded; one-word refused parties are covered by the
  structured checks only.
- The court layer's organization rule refuses city names that the county rule keeps.
- County shared-detail records that touch no HUD property have no spine row yet.
- The fourth version's public edition said "address text alone" for a held finding that rests on name text; the fifth
  says "address or name text alone".

### Roll-up wording restated (national key v0.7, written before any fourth roll-up)

The first three roll-ups said state and city records "are sourced only for Washington so far" and listed county parcels
and sales, business registries, manufactured-home community registries and eviction filings among them. Washington's
own bundle lists the last three as gaps and held no county parcels before its fifth version. That sentence was the
roll-up builder's wording, not a key item. `national/US_HOUSING_FEDERAL_SLICE_KEY_v0.7.json` (generator
`national/make_us_housing_key_v0_7.py`) pins Washington's fifth version, names the fourth roll-up, and requires the
restated gap: what is held for Washington only, what is held for one county only (King County), and what is held for
no state. No number changes. Roll-up builder 0.4.0 writes the new wording only when the key asks for it; 0.3.0 is kept
as `build_housing_rollup_5d98d0a6.py`.

### People's names: the choices of key v0.6 are reversed in the next version

Alexander, 2026-12-21 09:13 UTC: to connect the vectors the bundles need all the involved people, the owners and the
board members, and the names government documents already call out are not hidden. The fifth version still follows
key v0.6 (organizations only on deeds, no attention line, no Seattle property contact, excluded individuals and
individual court parties counted). A check of the sealed fifth version found these system-side names left out: 57,573
deed party entries (people, trusts and estates), with no buyer shown on 1,983 of 8,518 latest deed records; the
property contact on 28,829 of 29,920 Seattle registrations; the person HUD lists beside an owner or agent
organization (kept as a field, never printed or made an entity); the tax account's attention line; 12 individuals HUD
excluded with a Washington address; individual court parties.

The exclusion-list caution in keys v0.5 and v0.6 ("HUD's rules let subsidized tenants be excluded") rested on the
rule's wording alone (2 CFR 2424.995(h), 2424.1017). Checked on 2026-12-21: of the 1,876 HUD individual rows in the
extract, none mentions a tenant, Section 8, a voucher or public housing in its comments or cross-reference, and HUD's
inspector general's closed-case summary for 2018 shows tenant cases ending in prosecution, restitution or eviction
referral, never debarment. The next Washington key restates these choices openly before any build: people whom a
government record names on the system side are named; tenants, residents, complainants and applicants stay counts.

### Fourth roll-up (built 2026-12-21, after national key v0.7 was committed in cbf8f6b)

Seal `162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05`; it pins the 51 v3 slices, unchanged, and
Washington's fifth version, and supersedes the third roll-up by seal. Commands: `national/scripts/rollup_v4_final.sh`.

- Shared checks 12 of 12 (`national/proof/rollup-v4-check-result.json`); a second build from a copied inputs folder, run
  from another directory, gives the same seal.
- National key v0.7: 64 of 64 (`national/proof/rollup-v4-grade-key-v0.7.json`). The grader's new items are made only
  when the key holds the v0.7 roll-up block; the third roll-up regrades to its sealed grade item for item (the grader of
  the third roll-up is kept as `national/grade_housing_rollup_5ad7bf7e.py`).
- Roll-up builder 0.4.0 with key v0.6 and Washington's fourth version rebuilds the third roll-up byte for byte, apart
  from its own fingerprint (`national/proof/rollup-builder-040-result.json`, script `prove_rollup_builder_040.py`).
- Against the third roll-up, the only differences are the restated gap (and its ID where reports cite it), the two
  synopsis lines that follow from it, Washington's pin, the superseded roll-up and the key named. All 11 totals are equal.
- Altered copies: 24 of 24 caught (`national/proof/rollup-v4-tamper-results.json`, script `tamper_rollup_v4.py`). The
  first run caught 23: a sentence saying a business registry is held for Washington, added to a gap text whose other
  sentence holds the word "not", passed a line-level reading. The grader now reads sentence by sentence; the bundle did
  not change, and both roll-ups were graded again after the correction.

### Names key v0.8, frozen 2026-12-21 (before the sixth Washington version is built for sealing)

`WA_HOUSING_BUNDLE_KEY_v0.8.json` (generator `make_wa_housing_key_v0_8.py`, which reads key v0.7 and
`names/names_recount_v2_output.json`; the recount is `names/recount_names_v2.py`, which reads only the raw files).
Frozen on Alexander's word, written in the housing thread at 12:31 UTC ("merge Then freeze your key"): the file does not
change after the commit that adds it, and a correction is a new key version that names what it restates.

Key v0.7 was written before any build. Scratch builds of the names layer, never sealed or placed, and their first grade
(195 of 202 against v0.7) then showed seven points of v0.7 to be wrong or incomplete. v0.8 restates each with the old
text beside the new (`restated_from_v0_7`), and every other line of v0.7 is carried unchanged (the generator's carry
check lists the only paths allowed to differ). No expected number comes from a build; each comes from the recount.

- The wording fault: the deed and court organization rules read the words of a name and nothing else, so a name a rule
  does not read as an organization is not thereby shown to be a person. The kind is now
  `person_or_unrecognized_organization`, the packet must say "No party is called a person on the rule alone", and trap
  X56 fails any line that calls such a party a person as a fact. Measured on the raw files: of 46,877 such deed entries,
  3,416 are one word, 308 hold a digit and 238 hold an ampersand. HUD's and SAM.gov's own word "individual" stays, since
  that is the source's classification.
- The rule document `names/housing-names-rule-2026-12-21.md` said "a person, a trust or an estate" and "not an
  organization". It is amended to say what the rules read; Alexander's quoted words in it are untouched. The first text
  is in git history (5ae3d1e); the key records both fingerprints.
- T43 now counts the named sellers on distress-marked sales (248 entries on 192 sales). They stay named. Decided by the
  builder, his to reverse.
- A HUD individual's entity is the participant ID: 6 records, 5 distinct IDs.
- The screen list stays complete (every tenant-category name, every refused first-listed court name). Five protected
  name strings are also text inside a name a county or city file publishes about someone on the system side (1 from the
  tenant category, 4 court defendants in private cases, 0 plaintiffs). Each is carried as that source writes it, never
  from the complaint or court file and never tied to a complaint or a case. Decided by the builder, his to reverse.
- The public edition leaves out the three admin-only counts (T48 to T50).

The builder, reader and grader changes that key v0.8 grades are not in this commit. They follow with the sixth version,
its replay from another folder, the proof that a build without the rule document gives the fifth version's bytes, and
the altered-copy tests.

## National key v0.8: the names layer for every state (2026-12-21, written before any build)

`national/US_HOUSING_FEDERAL_SLICE_KEY_v0.8.json`, written by `national/make_us_housing_key_v0_8.py` from key v0.7, the frozen
Washington key v0.8, the every-state recount (`names/names_recount_v2_output.json`), the screen-list recount
(`national/names_recount_us_v1_output.json`), the third-version seals and the builder 0.8.0 proof. No number is typed.

- Each of the 51 slices moves to a fourth version and gains T46 (individuals HUD lists as or beside an owner or agent), T47
  (individuals HUD excluded, by SAM Number) and T48 (first-listed defendants in United States Fair Housing Act cases, admin
  edition). Members' sums: 64 owner-side and 79 agent-side pairs; 1,866 excluded individuals named, 0 held back, of 1,876
  on the file (4 outside the members, 6 with no two-letter state).
- Rules, kind wording and traps are copied from the frozen Washington key; NX28 and NX29 are restated and NX34 to NX42 added.
- Deed, tax-account and city contact names stay a county and city gap in every slice.
- Stated openly, Alexander's to reverse: in CA and IL a screen-list string is also text inside a name the slice carries from
  another government record (4 strings, 3 as whole words; 2 are plaintiff-side, 1 of them as whole words). The excluded
  individual is named as SAM.gov lists the row; the court party stays counted and unnamed; no record ties one to the other.
- The generator's last step checks that every other v0.7 item is carried unchanged.

## The names editions, built and graded (2026-12-21 to 2026-12-22)

| Set | Seal | Shared checks | Key v0.8 | Altered copies |
| --- | --- | --- | --- | --- |
| Washington, sixth version | `a79a0cf7e214` | 12 of 12 | 205 of 205 | 81 of 81 caught |
| 51 slices, fourth version | `national/proof/national-v4-results.json` | 12 of 12 each | every graded item, each slice | 27 of 27 caught (Alabama) |
| US roll-up, fifth version | `d9bcc229bb29` | 12 of 12 | 79 of 79 | 45 of 45 caught, and the unaltered copy passes |

Every bundle gives the same seal when built again from another folder.

What the runs found. None of it changed a sealed count or name:

- **Our wording, fixed by a rebuild before anything was placed.** The first sixth-version build (builder 0.8.0) and the reader
  called a first-listed court defendant "an individual". The organization rule cannot show that. Builder 0.8.1 and the reader
  restate it, and X56 and NX41 now read every report line, finding, gap and edition for it.
- **Checker readings, corrected with the bundles unchanged.** Florida: a refused court entry is also a phrase of the builder's
  own stream descriptions in the manifest, so it is left off the screen and counted apart. Illinois: a refused form is the start
  of a named defendant's own name, so inside that name the text is the named defendant (BLOCKED, NX29, check 9). The two copies
  of `housing_xc_checks.py` are kept identical. All 51 slices and Washington were graded again with the final files.
- **Roll-up grader.** U01 cites the roll-up's own input list, which gained the rule document, so that citation is compared by
  what it is. A gap's "Usually from" tail points at a source and claims nothing held, so it is not read as a claim. An altered copy
  showed that "held for no state" could be satisfied by the board-members line, so the phrase must now stand in the sentence
  that names the business registry. The fourth roll-up still grades 64 of 64 with the changed grader.
- **24 of the 81 Washington tests ran twice.** The machine stopped their graders for lack of memory. They were run again
  alone with the same grader, and the result marks each one.

### Found before the slices were placed (2026-12-22): participant ID 0 is a placeholder, not an agent or an owner

HUD's property file writes participant ID `0`, with every other field of that owner or agent blank, where it lists none. The
builder and our own recount both read it as an ID. Measured on the sealed v4 slices and Washington v6: 72 properties in 35
jurisdictions carry agent ID 0 (3 in Washington) and 18 properties in 12 carry owner ID 0. So T04 and T05 count one owner or
agent too many where it appears, and where it sits on two or more properties the portfolio findings show one "agent 0" or
"owner 0" across them. Every housing edition since the first has this, the current ones included. The Prism lane found the
Washington case. The v4 slices and the fifth roll-up built with it were never placed.

### Participant ID 0 corrected (2026-12-22): keys v0.9, builder 0.9.0, Washington v7, the 51 v4 slices and roll-up v5

- **Order.** Keys v0.9 (Washington and national) were committed before any rebuild (9b4963c, 34bc4b1), from corrected recounts of HUD's raw file.
  `restated_from_v0_8` lists every value that moves: 3 totals in Washington, 233 values in 34 of the 51 slices. Washington key v0.8 stays frozen.
- **Correct first, then place** was the coordinator's call on this lane's recommendation (2026-12-22 11:43 UTC). It is Alexander's to reverse.
- **Rule.** ID `0` means HUD lists none. It is never an owner, an agent, an entity, an explorer row or part of a count. The property's record keeps
  HUD's `0`, and T04 and T05 say how many properties have none listed. Three of these rows (AZ, NC, NY) hold a contact email and nothing else.
- **Nothing else moved.** `names/proof/none-listed-changes-v0.9.json` compares each old build with its corrected one, item by item.
- **Also in this build:** address matches are labeled `address_only` (they said `name_only`; still admin-only), and two compact files for the
  explorer repeat sealed rows (`data/explorer_index.json.gz`, `data/records_spine.json.gz`).
- **Found while grading.** The new compact files crashed one Washington check, and several privacy screens would have read them as scrambled bytes
  and passed them unread. Every screen now opens them, and Washington and all 51 slices were graded on the corrected screens.
- **Tests.** Traps X57 to X59 and NX43 to NX45. `national/scripts/tamper_none_listed.py` puts in 18 defects, each caught by the check it is aimed at.
- The earlier editions stay sealed as they were, with `HOUSING-CORRECTION-2026-12-22.md` beside them.

### Placed (2026-12-22)

- Washington v7: 81 of 81 altered copies caught (`names/proof/tamper-wa-v7-all-result.json`).
- Washington v7, the 51 v4 slices and roll-up v5 are in the bucket and the registry, all current (registry files 36 and 37).
- Name check 9 was also run with the exports lane's private list, a single given name. 45 slices and the roll-up have no match. In MO, OR, RI, TX, PA and SC every match is a street, a place or a person on HUD's exclusion list (`names/name-check/`). For those six the shared checker still prints FAIL with that list; the script explains each match and is not a check 9 PASS.
- In Washington v7, 62 rows share that given name: 47 King County deed parties, 11 Seattle rental contacts and 4 name groups. No list held by either lane can tell identity from a given name. Alexander's answer, 2026-12-22: "I want to make sure that names are named if the document names it." The rows stay as the records print them, and v7 was released exactly as built.

### City code records in seven states (2026-12-23): city key v0.7, national key v0.10, builder 0.10.0, v5 slices and roll-up v6

- **Go.** Alexander saw key v0.3 and its counts, chose "Public, with a label" on 2026-12-22 and said "Go." on 2026-12-23 (03:47 UTC).
- **Order.** City keys v0.4 to v0.6 were committed before any builder code, and national key v0.10 before the final builds. A second recount,
  written apart from the first, agrees on all 221 comparisons. City files change daily, so the raw pull is kept in project files
  (`housing-lane/city-code-2026-12-23/raw/`).
- **What it adds.** City code records of New York City, Chicago, Los Angeles, San Francisco, Boston, Philadelphia, Austin and Cincinnati, set beside
  HUD's addresses. Address and map location both matching (within 250 metres) is public with the label "address and map location match, not an
  official ID". Address alone is admin only. The other 44 slices and Washington v7 are not rebuilt.
- **Numbers.** 1,119 of 2,031 HUD-assisted properties, and 2,778 of 9,367 public housing addresses, have a city record on both details. The 2,501
  told to Alexander on 2026-12-22 counted each city's main file only (2,494 after the later corrections); New York's separate public housing file adds the rest.
- **Not known, never 0.** Cincinnati's and Los Angeles's files do not say which records are violations. Los Angeles prints no map point, so no match
  there can be checked. The city key prints 0 in those places; the national key and the bundles say "not known".
- **Corrected after the first full pass.** Those zeros; the phrase "largest cities", which was not true of the eight; and one Los Angeles reason count
  that key v0.6 had copied from an older recount (v0.7, found when the grader compared the California bundle with the key).
- **Proof.** Everything outside the city layer equals the v4 slices (`city-code/split_city_layer.py`) and still passes the national grader. The city
  layer passes 22 of 22 items in every state, and 66 of 66 altered copies were caught. Roll-up v6: 88 of 88 items, 58 of 58 altered copies.
- **Limits.** Cincinnati's own file fell from 774,879 rows to 627,696 on 2026-12-22, and the current file is the one used. HUD gives one address for a
  property that can have many buildings, so the counts are a floor, and an address without a record is not shown to be free of violations.
- **Undo.** Mark the v4 slices and roll-up v5 current again (registry undo file 40). They stay sealed in the bucket.
