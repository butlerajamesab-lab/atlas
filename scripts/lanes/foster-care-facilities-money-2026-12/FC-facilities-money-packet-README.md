# Foster care lane, agencies, facilities and money: the Washington packet (v1, 2026-12-23)

DRAFT. Not a notice. Nothing has been sent anywhere. Nothing here touches a hosted database or a live site.

This folder builds, prints, grades and tamper-tests the second packet of the foster care and child welfare lane:
**Washington: foster care agencies, facilities and money**. Courts and mandated reporting law are the first packet
(`scripts/lanes/foster-care-courts-2026-12/`). Guardians ad litem are their own lane. ICWA stays in the tribal lane's packet.

| File | What it does |
|---|---|
| `build_foster_care_facilities_money_bundle.py` | Builds the sealed bundle `wa-foster-care-facilities-money-2026-12-v1` from the 79 pinned files, on the shared core (`export-format/tools/bundle_core.py`). No model, no network, no clock in the seal. |
| `render_foster_care_facilities_money_readable.py` | Prints the public and the admin edition (PDF and HTML) from the sealed bundle. |
| `grade_foster_care_facilities_money_key.py` | Grades the bundle and both editions against the answer key. Shares no code with the builder. |
| `tamper_foster_care_facilities_money.py` | Breaks one thing at a time in a copy and checks that the grader, or the shared end checks, fail on it. |
| `proof/` | The results of the runs below. Counts only: no contractor name from outside the seven placement descriptions is in them. |

## What was measured (2026-12-23)

- **Answer key**: `docs/keys/foster-care/WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json` (sha256 `0fc82fe8…1f27`), committed before any builder code. Its own second count agrees on 146 of 146 items.
- **Seal**: `dedbdad6f188c74c03ddd898f6f0436b32171036e759d898dd9a03456ea12da2` (sha256 of the bundle's `SHA256SUMS`). 228 records (208 public, 20 admin), 9 quotes, 7 law rows, 8 findings (7 public, 1 admin), 12 named gaps, 0 flags.
- **Replay**: a second build from the same files is byte-identical (`proof/replay_result.txt`).
- **Grade**: 434 of 434 items match (`proof/grade_result.json`).
- **Tamper tests**: 85 of 85 behaved as expected: 1 control, 81 changes the grader must catch, 3 changes the shared end checks must catch (`proof/tamper_result.json`).
- **Shared end checks**: 11 of 12 in this lane's own run, with the source documents (`proof/end_checks_11_of_12.txt`). Check 9, the blocked-name list, is run by the thread that holds the list; its result is recorded with the placed bundle, not here.
- **Editions**: public 28 pages, admin 30 pages. The public edition leaves out 38 lines in 6 places and marks each place.

## What the packet holds

- Chapter 74.15 RCW, all 39 sections as the chapter's own list names them: a license is required (RCW 74.15.090), and in those sections' own text no use of 'roster', 'directory', 'website', 'publish', a word beginning 'list' or 'public' provides for a public list of who is licensed.
- The department's contact page of child placing agencies: 71 entries under its foster care headings (36 distinct names), 17 under its adoption-only headings, 53 distinct names on the page. It prints no license number, license status or capacity.
- The state's Agency Contracts files for fiscal years 2022 to 2025, the department's rows. In fiscal year 2024 a description is on every row; in fiscal year 2025 on none. Under seven placement descriptions in fiscal year 2024 there are 173 rows and 51 contractor names; all 156 rows under five of the descriptions are listed at $0.
- Children in reports to child protective services by the kind of person who reported, statewide, 2022, as the department's file prints them. Never by person.
- Children in out-of-home care on the last day of each state fiscal year, 1979 to 2023.
- Admin edition only: 20 agency names that are on both the contact page and a fiscal year 2024 placement contract, joined by name alone.

## What these checks do not show

- The grade shows the packet carries what the key expects. Whether the key is right rests on the key's own second count and on the pinned files, which anyone can read. Key v0.1 shows why that matters: its count of the contact page was wrong, its second count used the same rule and agreed with it, and the error was found only by reading the page (see `docs/keys/foster-care/FC-facilities-money-key-README.md`).
- The packet does not show that the state's files are complete. The contact page is not stated to be every licensed agency, and the contract list holds what the department entered.
- A listed contract amount is not what was paid. What was paid under any contract is not in these files (gap G02).
- No public roster of licensed group care facilities was found where this lane looked (gap G01). That is a statement about where it looked, not that none exists.
- The word counts cover the 39 sections of chapter 74.15 RCW and nothing else. The department's rules (chapters 110-145 and 110-147 WAC), the Public Records Act and federal law are not read (gap G06).
- The wording traps are patterns. Each tamper test shows a pattern fires on one planted sentence, not that it catches every way of saying the same thing.
- Trap X01 (names of children, parents, caregivers, reporters) is checked here by field name only. The blocked-name check is check 9.
- A name on both lists is a match by name alone. No official number joins the two lists, so it stays in the admin edition.

## Changes made while grading, and why

Each was a fault in a tool, found by a run, and none changed a number in the packet.

1. The builder first gave admin records the reason `name_only_match`. The shared end checks allow `name_only`. The builder now uses the shared word.
2. Four trap patterns in the grader fired on the packet's own honest lines: a field name holding "child-specific", the key's own must-say line "does not mean it is unlicensed", the department's reporter label "Law Enforcement/Corrections" (also the name of a contractor on another row), and "dropped" in the key's matching rule. Each pattern was narrowed to its trap, and each narrowed pattern has a tamper test that still fires.
3. The pattern for trap X12 could not read past the dot in "Chapter 74.15". A tamper test showed it; the pattern was fixed and the test now passes.
4. One tamper test (the cover's "second part" line) changed only one of the two places the cover says it. The test was wrong, not the grader, and now changes both.

Five things the builder does that the key does not ask for, each stated in the bundle's manifest (`beyond_key`): each agency name with its regions, each contractor name under the seven descriptions with its descriptions, the word counts for each of the 39 sections, the out-of-home care count for every fiscal year, and quotes of RCW 74.15.125 and 74.15.325.

## The contract files and the names rule

The four `des/agency_contracts_fy20NN_*_agency307.csv` files are among the 79 pinned files. They hold every contractor name the department entered, and some of those names may be individual people; the files do not say whether a person is a professional or a caregiver. This repository is public, so the files are not in it: they are kept with the project's pinned inputs, and the key folder holds their fingerprints.

- A contractor is named only when its row carries one of the seven placement descriptions. A name from any other row is counted and never written, in either edition, in a proof file or in a test's output.
- The two child-specific descriptions are shown as totals by description. No row's dates or amount, and no count of such rows, is put beside a facility's name.
- Contact staff, phone numbers and e-mail addresses on the contact page stay in the saved page and are not carried.
- The grader tests every contractor name from the other rows of all four files against the sealed files and both editions. A failure prints "withheld" unless `--show-private` is given. The tamper script plants one such name in a work folder, never prints it, and deletes the folder.

## To run it again

```
K=docs/keys/foster-care/WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json
L=scripts/lanes/foster-care-facilities-money-2026-12
python3 -I $L/build_foster_care_facilities_money_bundle.py WA <pinned_inputs_dir> export-format/tools <out>/wa-foster-care-facilities-money-2026-12-v1 $K
python3 -I $L/render_foster_care_facilities_money_readable.py <out>/wa-foster-care-facilities-money-2026-12-v1 public.pdf public
python3 -I $L/render_foster_care_facilities_money_readable.py <out>/wa-foster-care-facilities-money-2026-12-v1 admin.pdf admin
python3 -I $L/grade_foster_care_facilities_money_key.py $K <out>/wa-foster-care-facilities-money-2026-12-v1 --inputs <pinned_inputs_dir> --public public.html --admin admin.html
python3 -I $L/tamper_foster_care_facilities_money.py $K <out>/wa-foster-care-facilities-money-2026-12-v1 <pinned_inputs_dir> public.html admin.html export-format/tools <new work dir>
```

`<pinned_inputs_dir>` is the project's `foster-care-lane/wa-facilities-money-2026-12-v1/inputs/` folder (79 files and `RECEIPT.tsv`; fingerprints in `docs/keys/foster-care/pinned_inputs_facilities_money_sha256.txt`). The seal reproduces with the shared core at sha256 `99122dd5…9084`. The PDFs need node with playwright.

## To undo it

The packet is new files only. Removing this folder and the placed bundle folder, and running the registry's undo file for its row, puts everything back as it was. Keys v0.1 and v0.2 are untouched by it.

## Who decided what

Alexander approved the scope with courts first and facilities and money to follow (decision card, 2026-12-23 04:22 UTC) and the merge of key v0.1 for this part (decision card, 07:25 UTC). Key v0.2 and this packet were made after that merge under his standing rule that steps which can be undone go ahead on the recommended option. Merging them waits for his word.

Choices made by the lane that are his to change: the reporter counts sit in this part; child-specific contracts are shown as totals only; individual service contractors are not named; contact staff are not carried.

People harmed by the system are never named. No score, rank or rating. No statement of cause.
