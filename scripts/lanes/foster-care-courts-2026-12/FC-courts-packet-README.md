# Foster care lane, courts part: the Washington packet (v1, 2026-12-23)

DRAFT. Not a notice. Nothing has been sent anywhere. Nothing here touches a hosted database or a live site.

This folder builds, prints, grades and tamper-tests the first packet of the foster care and child welfare lane:
**Washington: courts, guardians ad litem and mandated reporting**. Facilities, child placing agencies, owners and
federal dollars are the next part and are not in it. ICWA stays in the tribal lane's packet and is reused, not rebuilt.

| File | What it does |
|---|---|
| `build_foster_care_courts_bundle.py` | Builds the sealed bundle `wa-foster-care-courts-2026-12-v1` from the 114 pinned files, on the shared core (`export-format/tools/bundle_core.py`). No model, no network, no clock in the seal. |
| `render_foster_care_courts_readable.py` | Prints the public and the admin edition (PDF and HTML) from the sealed bundle. |
| `grade_foster_care_courts_key.py` | Grades the bundle and both editions against the answer key. Shares no code with the builder. |
| `tamper_foster_care_courts.py` | Breaks one thing at a time in a copy and checks that the grader, or the shared end checks, fail on it. |
| `proof/` | The results of the runs below. |

## What was measured (2026-12-23)

- **Answer key**: `docs/keys/foster-care/WA_FOSTER_CARE_COURTS_KEY_v0.2.json`, committed before any builder code. Its own second count agrees on 176 of 176 items.
- **Seal**: `26fc7d5ad97c92e5fa2f28931eef936c551e55b9f5ca47bf7ea428f9fa1d12ad` (sha256 of the bundle's `SHA256SUMS`). 188 records, 96 quotes, 74 law rows, 15 findings (14 public, 1 admin), 13 named gaps, 0 flags.
- **Replay**: a second build from the same files is byte-identical (`proof/replay_result.txt`).
- **Grade**: 618 of 618 items match (`proof/grade_result.json`).
- **Tamper tests**: 75 of 75 behaved as expected: 1 control, 71 changes the grader must catch, 3 changes the shared end checks must catch (`proof/tamper_result.json`). The first run had 73. A review of pull request 213 then showed that the grader looked for each printed total anywhere in its row, so a 0 changed to 999 or a 53 changed to 153 still passed. The grader now compares the whole value cell, and those two cases are tests 74 and 75. Under the exact comparison the sealed packet still grades 618 of 618 and the grade file is byte for byte the same; the seal did not change, since the builder was not touched.
- **Shared end checks**: 11 of 12 in this lane's own run (`proof/end_checks_11_of_12.txt`). Check 9, the blocked-name list, is run by the thread that holds the list; its result is recorded with the placed bundle, not here.
- **Editions**: public 32 pages, admin 33 pages. The public edition leaves out 62 lines in 10 places and marks each place.

## What these checks do not show

- The grade shows the packet carries what the key expects. Whether the key is right rests on the key's own second count and on the pinned files, which anyone can read.
- A count of words in a section of law is a count and nothing more. A count of 0 covers only the sections named beside it. Chapter 43.43 RCW, each county's registry rules, GR 33 and case law are not read (gap G05).
- The wording traps are patterns. Each tamper test shows a pattern fires on one planted sentence, not that it catches every way of saying the same thing.
- Trap X01 (names of children, parents, family members, reporters) is checked here by field name only. The blocked-name check is check 9.
- The local rules pass is a machine word count. No person has read those 26 files, and 4 of them have no text layer. It is in the admin edition only.
- The three press and watchdog items are leads. No official record supports them yet, and they are in the admin edition only.
- Whatcom County's own pages are not in the packet: the county site refused the cloud machine (gap G01). The packet holds only what state sources say about Whatcom County.
- Current county-by-county timeliness sits on a Tableau Public dashboard that was not pulled (gap G02). The 53 percent is the courts' 2021 statewide figure.

## What changed from key v0.1 to v0.2, and why

Three items were restated from the pinned sources before the builder was written. v0.1 stays as merged in pull request 209.

1. **Finding 08.** v0.1's title said the law requires a count of who had a lawyer. The pinned sections require the form in each case (RCW 26.09.231) and that the form record who had a lawyer (RCW 26.18.230). They do not say who must publish a count or how often. Title and one must-say line restated; trap X19 added.
2. **Finding 02.** The legislature's 2017 finding printed under RCW 13.34.100 ("there is no requirement that a county must act on that information") is added to what the finding must say.
3. **Finding 10.** The docket's rows under "Public Cases" count complaints closed, not judges, cases or sanctions. Labels restated; trap X20 added.

Four things the builder does that the key does not ask for, each stated in the bundle's manifest (`beyond_key`): the contribution counts for each of the 39 counties, the staffing columns for each of the 32 courts, the filings table for each of the 39 county courts, and four more quoted sentences of law (two beside the one-judge courts, two on fees).

One wording choice made while building: the 2021 report's sentence prints its change as "increased 6%". The chart above it prints 47 for 2020 and 53 for 2021, so the packet says 6 points and prints both.

## The campaign contribution file

`pdc/pdc_contributions_judge_offices_kv7h-kjye.csv` is one of the 114 pinned files. It holds contributors' names and addresses as the state's Public Disclosure Commission publishes them. This repository is public, so the file is not in it: it is kept with the project's pinned inputs, and the key folder holds its fingerprint. The builder reads eight columns, counts, and writes no contributor text. The grader checks that no individual contributor's name and no contributor's address from the file is anywhere in the sealed files or the editions. Proof files print no contributor value; the tamper script plants one name and one address in a work folder, never prints them, and deletes the folder.

## To run it again

```
K=docs/keys/foster-care/WA_FOSTER_CARE_COURTS_KEY_v0.2.json
L=scripts/lanes/foster-care-courts-2026-12
python3 -I $L/build_foster_care_courts_bundle.py WA <pinned_inputs_dir> export-format/tools <out>/wa-foster-care-courts-2026-12-v1 $K
python3 -I $L/render_foster_care_courts_readable.py <out>/wa-foster-care-courts-2026-12-v1 public.pdf public
python3 -I $L/render_foster_care_courts_readable.py <out>/wa-foster-care-courts-2026-12-v1 admin.pdf admin
python3 -I $L/grade_foster_care_courts_key.py $K <out>/wa-foster-care-courts-2026-12-v1 --inputs <pinned_inputs_dir> --public public.html --admin admin.html
python3 -I $L/tamper_foster_care_courts.py $K <out>/wa-foster-care-courts-2026-12-v1 <pinned_inputs_dir> public.html admin.html export-format/tools <new work dir>
```

`<pinned_inputs_dir>` is the project's `foster-care-lane/wa-courts-2026-12-v1/inputs/` folder (114 files and `RECEIPT.tsv`; fingerprints in `docs/keys/foster-care/pinned_inputs_sha256.txt`). The seal reproduces with the shared core at sha256 `99122dd5…9084`. Needs `pdftotext` (the build recorded version 24.02.0) and, for the PDFs, node with playwright.

## To undo it

The packet is new files only. Removing this folder and the placed bundle folder, and running the registry's undo file for its row, puts everything back as it was. Key v0.1 is untouched.

## Who decided what

Alexander approved the scope with courts and guardians ad litem first (decision card, 2026-12-23 04:22 UTC) and the merge of key v0.1 (decision card, 05:26 UTC). The packet was started after that merge under his standing rule that steps which can be undone go ahead on the recommended option. Merging this folder waits for his word.

People harmed by the system are never named. No campaign contributor is named. No score, rank or rating. No statement of cause.
