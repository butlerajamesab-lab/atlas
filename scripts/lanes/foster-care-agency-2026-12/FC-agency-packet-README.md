# Foster care lane, the child welfare agency's own record: the Washington packet (v1, 2027-01-02)

DRAFT. Not a notice. Nothing has been sent anywhere. Nothing here touches a hosted database or a live site.

This folder builds, prints, grades and tamper-tests the third packet of the foster care and child welfare lane:
**Washington: the child welfare agency's own performance record**. Courts are the first packet, agencies, facilities and money the second.
Guardians ad litem are their own lane (`scripts/lanes/guardian-ad-litem-2026-12/`).

**Why it is needed.** Answer key v0.3 was finished and merged with no packet built from it. A builder made from key v0.2 was paused on 2026-12-23
and never placed in this repository. Key v0.3 then corrected the first contact rates: the department prints two different rates for the same years.

| File | What it does |
|---|---|
| `build_foster_care_agency_bundle.py` | Builds the sealed bundle `wa-foster-care-agency-2026-12-v1` from the pinned files, on the shared core (`export-format/tools/bundle_core.py`, unchanged). No model, no network, no clock in the seal. |
| `render_foster_care_agency_readable.py` | Prints the public and the admin edition (PDF and HTML) from the sealed bundle. |
| `grade_foster_care_agency_key.py` | Grades the bundle and both editions against the answer key. Shares no code with the builder. |
| `tamper_foster_care_agency.py` | Breaks one thing at a time in a copy and checks that the grader fails on it. |
| `proof/` | The results of the runs below. |

## What was measured (2027-01-02)

- **Answer key**: `docs/keys/foster-care/WA_FOSTER_CARE_AGENCY_KEY_v0.3.json` (sha256 `0cfba051…e7a0`).
- **Seal**: `74033bc1e9d068e167d3168a1ae8c01475bc3a6d9f1b76c631e55f648b9e0659`. 217 records, 64 quotes, 12 findings, 23 named gaps, 0 flags.
- **Replay**: a second build from the same files is byte-identical (`proof/replay_result.txt`).
- **Grade**: 913 of 913 items match (`proof/grade_result.json`).
- **Tamper tests**: 162 of 162 caught, each by the item meant to catch it (`proof/tamper_result.json`).
- **Shared end checks**: 11 of 12 (`proof/end_checks_11_of_12.txt`). Check 9 needs the blocked-name list, which is held elsewhere. It has not been run.
- **Editions**: public 50 pages, admin 50 pages, the same lines in both.

## What changed from the paused draft, and why

The paused draft was first rebuilt unchanged against key v0.2. It gave its recorded seal (`1da69630…82a5`), so the starting point is the same one. Then:

1. **Six of the department's reports are read too** (five yearly reports to the Legislature and the 2025 Annual Progress and Services Report), because key v0.3 counts totals T19 to T21 from them. The builder reads them with pypdf, the grader with pdftotext.
2. **Both first contact rates stand side by side.** For fiscal years 2023, 2024 and 2025 the yearly reports print 81.3, 80.4 and 80.8 for 24 hours; the data file prints 94.6, 95.0 and 95.8. Wherever the packet prints one for a year, the other is with it.
3. **Finding 12 is new**, and stands directly after finding 1. Finding 1's title and words follow key v0.3.
4. **Gaps G20 to G23 are new**; G01, G02, G07 and G18 follow the key's new wording.
5. **New traps X28 to X36**, with tamper tests for each.

## What these checks do not show

- The grade shows the packet carries what the key expects. Whether the key is right rests on its own second count and on the pinned files.
- **Why the two first contact rates differ is not known.** The yearly reports say extensions and attempted contacts stopped counting as compliant as of 12/2022. Nothing read says how the data file counts them (gap G20).
- The file does not define 'compliant', and nothing here shows what happened to any child (gaps G01, G07).
- The December 2022 memo was not found or read (gap G02).
- Two sets of calendar year 2023 figures stand in one federal report, and neither is called the right one (gap G23).
- Words from two dashboard pictures were read by eye. No script counted them.
- The other gaps are in report 03 and on the cover, all 23 by name.
- The wording traps are patterns. A tamper test shows a pattern fires on one planted sentence, not on every way of saying it.

## Changes made while grading, and why

Each was a fault in a check, found by a run. None changed a number in the packet or its seal.

1. Four wording traps fired on the packet's own honest lines. The patterns were narrowed, and one label now prints both yearly rates.
2. Four tamper tests were not caught on the first full run (158 of 162). Two were faults in the grader: a table row with no word such as 'compliant' was not tested for the missing yearly rate, and 'attempted' slipped past the pattern for 'attempt'. One was a fault in the test, which changed a year whose two rates are the same. One was both: the test could not find its region cell, and the grader missed a region's number at the end of a sentence. All were fixed, the packet was graded again, and the full run was repeated: 162 of 162.

## Names rule

No child, parent, foster parent, relative caregiver, family member, reporter or caseworker is named. Statewide rows only. No single region and no number below 10 is shown.
The reports carry staff names in their headings; none is carried here, and the grader tests for them without printing them.

## To run it again

```
K=docs/keys/foster-care/WA_FOSTER_CARE_AGENCY_KEY_v0.3.json
L=scripts/lanes/foster-care-agency-2026-12
I=<pinned>/foster-care-lane/wa-agency-2026-12-v1
python3 -I $L/build_foster_care_agency_bundle.py WA $I/inputs $I/dashboard-read $I/first-contact-reports export-format/tools <out>/bundle $K
python3 -I $L/render_foster_care_agency_readable.py <out>/bundle public.pdf public
python3 -I $L/render_foster_care_agency_readable.py <out>/bundle admin.pdf admin
python3 -I $L/grade_foster_care_agency_key.py $K <out>/bundle --inputs $I/inputs --pictures $I/dashboard-read --reports $I/first-contact-reports --public public.html --admin admin.html
python3 -I $L/tamper_foster_care_agency.py $K <out>/bundle $I/inputs $I/dashboard-read $I/first-contact-reports public.html admin.html export-format/tools <new work dir>
```

The pinned files are not in this repository. Their fingerprints are in `docs/keys/foster-care/pinned_inputs_agency_sha256.txt`, and they are kept with the project's pinned inputs.
Needs python with pypdf, poppler's pdftotext, and node with playwright.

## To undo it

The packet is new files only. Delete this folder, or revert the commit. The keys, the shared core and the other packets are untouched, and no bundle has been placed anywhere.

## Who decided what

Alexander approved the scope (decision card, 2026-12-23 04:22 UTC), the merges of keys v0.1 and v0.2, and the correction that became key v0.3 (2026-12-24 03:59 UTC), and said yes to building this packet (project chat, 2027-01-02).
Choices made by the lane that are Alexander's to change: finding 12 stands second, and both editions carry the same lines.
