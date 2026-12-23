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
