# Foster care lane, agency part: the department's own performance record (Washington). Answer key v0.1

This key was written before any builder code for this part. It is documents only: nothing here builds a packet, and nothing reaches a database or a live site. It does not change the courts key or the facilities and money key.

| File | What it is |
|---|---|
| `WA_FOSTER_CARE_AGENCY_KEY_v0.1.json` | The key: 15 groups of totals, 10 findings (all public), 15 named gaps, 5 privacy rules, 20 traps. sha256 `35c3e4acb965e9d6629be4ebedabacb6a6372f0287476f77de7d5c35f40d7cd5`. |
| `make_key_agency_v0_1.py` | Writes the key. The numbers were read from the pinned files and set down in this script as fixed values; the script reads no data file. |
| `foster_care_agency_key_recount_v1.py` | The second count. Reads only the pinned files, shares no code with the key's script, and finds its rows a different way (below). |
| `recount_agency_v1_output.json` | What the second count printed. Two runs were byte for byte the same. |
| `compare_agency_key_to_recount_v1.py` | Sets the key beside the second count, leaf by leaf, whole value against whole value: 516 of 516 agree. The key states the receipt's sha256, so a different set of saved files fails the compare. |
| `pinned_inputs_agency_sha256.txt` | The 17 pinned files: path, sha256, bytes. |

## What it rests on

17 official files, kept with the project's files under `foster-care-lane/wa-agency-2026-12-v1/inputs/` with a receipt that gives each file's address, time and sha256 (receipt sha256 `b9d3c919a183103f1848303b64ee265c4bd967d91ea831579e7cf632a7978a28`). Eight were saved on 2026-12-23 between 06:49 and 06:58 UTC and are the same bytes as in the facilities and money input set. Nine were saved between 08:48 and 08:52 UTC.

- The Department of Children, Youth, and Families' file "CW Agency Performance Dashboard Summary Data" on data.wa.gov (6,464 rows, 24 measures, state fiscal years 2017 to 2026, rows last updated 2026-11-03), with its description file.
- Two more of the department's files: children in out-of-home care on the last day of each fiscal year (1979 to 2023), and the Safe Reduction file (fiscal years 2019 to 2025).
- WAC 110-30-0070 and the full chapter 110-30 WAC; RCW 26.44.030; RCW 74.13.031; 42 U.S.C. 624 in the 2023 edition of the Code.
- Department policies 2310 (contact with children after a report), 4420 (monthly visits), 2200 (intake) and 4260 (placement moves), and two department pages that describe its dashboards.

Outside check: on 2026-12-23 at 08:52 UTC the State's data server, asked for its own count of rows by measure, answered 24 measures and 6,464 rows, the same count for each measure as the saved file.

## What the key says, in short

- The rule says an in-person response within 24 hours for emergent reports and 72 hours for nonemergent ones (WAC 110-30-0070). For fiscal year 2026 the file counts 20,224 of 21,152 as compliant under 24 Hours and 36,017 of 36,864 under 72 Hours. The file does not define compliant, and does not say whether one unit is a report, a child or a visit. The procedures are on the department's intranet.
- The law says a private face-to-face visit each month (RCW 74.13.031(8)). The file counts 7,266 months with made visits of 7,398 required for fiscal year 2026. It does not say whose visits, and its six region rows add to 8,243, not 7,398.
- In 7 of the 24 measures, among them the three harm in care measures, there is more than one row for the same year and category and nothing to tell the rows apart. They are shown as lowest and highest, never as one number.
- Placement moves per 1,000 days are given under four labels for fiscal years 2017 to 2025. There are no rows for 2026.
- The response rate's Total row is the six regions and a row labeled "Region 100" added together, in all 10 years. The file does not say what Region 100 is.
- Two of the department's files give different counts of children in out-of-home care in each of the 7 years they share.
- The file's own note says numbers below 10 are replaced by -99. The file holds no -99 and 50 numbers from 0 to 9, in 40 rows. None of those rows is printed.

## How the second count differs from the key

The key's values were read by column name and by the statewide labels. The second count reads columns by position and finds the statewide row by size (the largest denominator, or the largest count), finds region rows by their number, groups rows by sorting, works out rates with whole numbers, and takes page text with an HTML parser. Its two ways of finding the statewide row disagreed 0 times.

A third look changed the key before it was finished. Adding the six region rows and setting them beside the statewide row showed that three measures do not add, that the response rate's Total row counts "Region 100" on top of the six regions, and that the file holds numbers below 10 its note says are hidden. Findings F02, F05 and F10 and totals T13 and T14 come from that look.

An automated review of the pull request found that the compare checked a value's type only at the top, so inside a list False passed for 0. That was confirmed by replay (516 of 516 with a False in the second count), the compare now checks type and length at every depth, and a False and a 20224.0 inside a list are both caught. The key and the second count did not change. The two older compare scripts in this folder have the same gap and are not changed here.

Six wrong values were then put into a copy of the key (a count off by one, a rate with one more digit, 50 turned to 5, 10 turned to 1, 0 turned to False, and an added leaf). The compare caught all six.

## What it does not show

- The second count proves the values match the pinned files. It does not prove the department's file is complete or right.
- The file gives labels, not definitions. The definitions are in dashboards on public.tableau.com, which the build machine could not reach (gap G01).
- The rule was read as it stands now. It was last amended effective June 5, 2026, and the earlier text was not read (gap G03). 42 U.S.C. 624 was read in the 2023 edition.
- No statement is made that any child was left unseen or harmed, that the State meets or misses the federal visit standard, or why any number differs from another.
- Nothing is held for the admin edition in this version. Both editions are still built.

## Privacy

Every input is a public file of totals. The key names no child, parent, caregiver, reporter or employee. Statewide rows only, plus the file's race and ethnicity labels for two measures that carry no counts. No row for one region or one age is printed, no number below 10, and no row that holds one.

## Run it again

```
python3 -I make_key_agency_v0_1.py WA_FOSTER_CARE_AGENCY_KEY_v0.1.json
python3 -I foster_care_agency_key_recount_v1.py <pinned inputs folder> recount_agency_v1_output.json
python3 -I compare_agency_key_to_recount_v1.py WA_FOSTER_CARE_AGENCY_KEY_v0.1.json recount_agency_v1_output.json
```

## Undo

Documents only. Reverting the commit removes the key; nothing else depends on it yet.

## Key v0.2 (2026-12-23, written before any builder code)

v0.1 was merged on Alexander's word at 09:10 UTC on 2026-12-23. After that the project's second reader read the 17 pinned sources first and the key second, and wrote down nine places where the key said more than, less than, or something other than the law, the rule or the policies (project files, `second-reader/fc-agency-key-v0.1-check-2026-12-23.md`). The lane checked each one against the pinned text. All nine held. v0.2 carries the corrections. No count in v0.1 changes, and v0.1 stays in this folder as merged.

What changed, in plain words:

1. **How long an investigation may run.** v0.1 counted the words and used them nowhere. The rule (WAC 110-30-0070(1)(b)) joins its two conditions for going past 90 days with "or". The statute (RCW 26.44.030(13)(a)) joins them with "and". The 60 calendar days are in the rule only. New finding F11 sets the two side by side and draws no conclusion. None of the file's 24 measures is a length of investigation (gap G16).
2. **Where the 24 and 72 hours are written.** v0.1 gave RCW 26.44.030(13)(a) as law for the first contact. That subsection is about investigations, and the saved section prints no time for seeing a child at all. The hours are in the rule and in policy 2310. F01 now says so.
3. **Other 24s and 72s.** The statute has 24 and 72 hours for notice between the department and law enforcement, and the rule's chapter has "seventy-two hours" four times for the court. Trap X21 keeps them from being lifted as the time to see a child.
4. **The department's own dashboard.** Two pictures were saved after v0.1 was written. The first calls the measure "Percent Seen in Timeframe" and draws a line labeled "State Target 95% or greater". The file's statewide 24 Hours rate reads 94.6 for fiscal year 2023; the other 29 statewide first contact rates read 95.0 or more. Where the target comes from is not in anything read (gap G18). The second picture titles the response rate "per 1,000 Children and Youth (Age 0-17)".
5. **A quotation cut short.** F03 now gives the whole sentence of RCW 74.13.031(8), which ends with the legislature's intent "as defined in RCW 74.13.010 and 74.15.010".
6. **Policies 2310 and 4420** are now in F01 and F02 in their own words, as policy.
7. **The rule's chapter** is now used: WAC 110-30-0060 in F05; "emergent" is defined in none of the texts read (gap G17); the rule's reference to subsection (15) for anonymous reports, where the saved statute has the word "anonymous" 0 times (F11).
8. **The unannounced visit** is now given with the statute's two limits.
9. **Smaller points:** the four items of RCW 74.13.031(2); the federal wording in full; the dashboard page's data source line; the placement moves, which do not add to All Placements either; the rule's history note in its own words; and where the extra first contact records sit (the statewide Total row only).

### The second count for v0.2

`foster_care_agency_key_recount_v2_additions.py` takes the v1 second count as it stands and adds the four new groups (T15 to T18). It cuts tags by pattern where the v1 count uses a parser, reads the data file by column position, and opens each picture from inside its `.zip`. The compare reads 617 of 617 (597 of 597 on the first draft of v0.2, before the second reading described below). Nine wrong values put into a copy of the first draft were each caught (596 of 597, exit 1), and five more put into the final key were each caught (616 of 617, exit 1): a 0 turned to 1, a subsection number, a 4 turned to 3, a rate with one more digit, a False inside a list, a float for a whole number, the wrong picture fingerprint, a map rate, and 1 for True. The key rebuilds byte for byte, and so does the second count.

### The second reading of v0.2

The new wording was the lane's own, so the second reader tested it the same way before any merge was asked for: sources first, including the second dashboard picture, then the draft (project files, `second-reader/fc-agency-key-v0.2-check-2026-12-23.md`). Every number and every quotation tested held. Nine points did not, and each is now in the key:

1. F11 said the rule points to subsection (15) and that the statute has the word "anonymous" 0 times. Both are true, and together they read as if the statute had no limit on such reports. It has one, at subsection (11), in other words: if the department is unable to learn who made the report, it "shall only investigate cases in which" one of three things is so. F11 now gives (11).
2. F01 said the file's 94.6 for fiscal year 2023 is under 95 and that the other 29 statewide rates are 95.0 or more. Both hold (19,149 of 20,247). But the picture draws the target across all ten years and does not say since when it applied, and "the other 29" counted statewide rows only: the file's 180 region rows for first contact hold 11 under 95.0 (9 under 24 Hours in fiscal years 2023 to 2026, 2 under Total in 2023). Both are now said. No region is named.
3. The first picture's map scale is labeled "Compliance", 95.0 to 99.1. That is the dashboard's word and is now in the block, F01, G01 and X04.
4. A script cannot see what a map prints. The key no longer says the second count checks the map; it checks the file's six rates, and people set the map beside them.
5. Both pictures have now been read by two readers.
6. G19 now says "among"; the saved texts point to many more sections than the six it names.
7. G17 names the two nearest things that were read.
8. "Seventy-two hours" is 4 in lower case and 5 whatever the case. Both are in T15.
9. The "decided" entries give Alexander's exact words where the lane holds them, and mark the other as a paraphrase.

### What a script cannot check here

Words in a picture. The block `read_by_eye_from_two_dashboard_pictures` holds what was read by eye. Each picture was read by the lane and, separately, by the second reader, and the readings match. The second count checks each picture's bytes and fingerprint and works out the data file's six region rates. It cannot see a map: the six rates read from each map by eye were set beside the file's six by two readers, and they are the same.

Each picture is kept exactly as fetched inside a `.zip` in project files (`foster-care-lane/wa-agency-2026-12-v1/dashboard-read/`). Saving a loose `.png` into the project's shared folder adds a metadata block to the file, so a loose picture there no longer has the fetched bytes.

### Still not shown

- The dashboards' other tabs, their Notes tabs and the pages behind their "Info" buttons were not read (gap G01).
- A second reading tests wording against the saved sources. It does not show the department's file is complete or right.
- The earlier text of the rule and of the statute, and the sections named in gap G19, were not read.

### Run v0.2 again

```
python3 -I make_key_agency_v0_2.py WA_FOSTER_CARE_AGENCY_KEY_v0.2.json
python3 -I foster_care_agency_key_recount_v2_additions.py <pinned inputs folder> <dashboard-read folder> recount_agency_v1_output.json recount_agency_v2_output.json
python3 -I compare_agency_key_to_recount_v1.py WA_FOSTER_CARE_AGENCY_KEY_v0.2.json recount_agency_v2_output.json
```

### Undo v0.2

Documents only. Reverting the commit leaves v0.1 as the key; nothing is built on either yet.

## Key v0.3 (2026-12-24, first contact corrected)

v0.2 gave the first contact rates as the department's open data file prints them. The department also prints first contact in its yearly quality assurance reports to the Legislature. Since fiscal year 2023 the two are far apart:

| Fiscal year | 24 hours: yearly report | 24 hours: data file | 72 hours: yearly report | 72 hours: data file |
|---|---|---|---|---|
| 2021 | 98.1 | 98.1 | 98.5 | 98.4 |
| 2022 | 96.5 | 96.6 | 97.8 | 97.9 |
| 2023 | 81.3 | 94.6 | 89.4 | 96.8 |
| 2024 | 80.4 | 95.0 | 90.3 | 97.5 |
| 2025 | 80.8 | 95.8 | 91.2 | 98.0 |

From 2023 on, the yearly report's 24-hour line carries the note "(As of 12/2022, time extensions and attempted contacts are no longer counted as compliant)". The lane reads this as the data file going on counting something the yearly report stopped counting. **The department has not said so.** The key marks it as the lane's reading and says what it rests on.

Alexander said yes to this correction while the rest of the lane stays paused. Nothing else in the key changes: T01 to T18 are the same as in v0.2, and so are findings F02 to F11.

| File | What it is |
|---|---|
| `WA_FOSTER_CARE_AGENCY_KEY_v0.3.json` | The key: 22 groups of totals, 12 findings, 23 named gaps, 36 traps. |
| `make_key_agency_v0_3.py` | Writes v0.3 from v0.2 and the typed changes. |
| `foster_care_agency_key_recount_v3_additions.py` | The second count for the three new groups (T19 to T21). |
| `recount_agency_v3_output.json` | What it printed. |

### What it corrects

1. **F01** no longer gives the file's rates alone, and F12 (new) sets the two sources side by side for five years.
2. **A line in v0.2 was wrong.** It said "nothing read says 95 was the target in fiscal year 2023". The yearly report for 2023 prints "> 95%". The reports for 2021 and 2022 print "> 98.5%" and "> 97%".
3. **Gaps G01, G02, G07 and G18** say what is now known. G20 to G23 are new: how the file counts attempts, the missing counts behind the yearly rates, the seven other measures not yet set side by side, and two sets of calendar 2023 figures in one report that do not match.
4. **Traps X28 to X36** stop the easy mistakes: printing the file's rate alone, giving the lane's reading as the department's words, calling either rate false, or reading the fall in 2023 as children being seen less often when the counting changed that year.

### How it was checked

- The key's values were typed from the pages' text and read again by eye from pictures of the pages. The second count finds each table by its ruled lines, picks rows by their first cell, and works out every difference, sum and share itself. 681 of 681 items agree.
- 18 wrong values put into copies of the key were each caught (14 of them in the first draft as well).
- Every quotation from the six reports was looked up in the reports' own text and found.
- Both scripts give the same bytes when run again.

### The second reading of v0.3

The second reader read the six reports first and the first draft of v0.3 after (project files, `second-reader/foster-care-key-v0.3-check-2026-12-24.md`). Every rate, count and quotation held. Eight points of wording or missing text did not, and all eight are now in the key. The two that matter most:

1. **The federal report says more, on pages the lane had not read.** Page 275 of the PDF says that when extensions were included, administrative data from FamLink, the department's case system, "looked very different which was deceiving to staff and leadership". Page 295 says one internal dashboard, the CW Management Dashboard, was changed so that extensions and attempts no longer count. Neither page mentions the public data file.
2. **F01 still let the file's rates look settled.** It said the file's other 29 rates read 95.0 or more, without saying that the yearly reports' six rates for 2023 to 2025 are all under 95. It says so now.

### Still not shown

- Which rate is right, or why both are published. Only the department can say.
- The counts behind the yearly reports' rates; the reports print none.
- Fiscal year 2026 in a yearly report; none was found.
- Most of the 412-page federal report, which was searched by word and not read.

### Run v0.3 again

```
python3 -I make_key_agency_v0_3.py WA_FOSTER_CARE_AGENCY_KEY_v0.3.json
python3 -I foster_care_agency_key_recount_v3_additions.py <pinned inputs folder> <first-contact-reports folder> recount_agency_v2_output.json recount_agency_v3_output.json
python3 -I compare_agency_key_to_recount_v1.py WA_FOSTER_CARE_AGENCY_KEY_v0.3.json recount_agency_v3_output.json
```

The second count needs `pypdf` and `pdfplumber`.

### Undo v0.3

Documents only. Reverting the commit leaves v0.2 as the key. The packet built from v0.2 was never placed, and it is to be built again from v0.3 before it is used.
