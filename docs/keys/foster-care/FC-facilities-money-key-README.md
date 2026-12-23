# Foster care lane, second part: agencies, facilities and money (Washington). Answer key v0.1

This key was written before any builder code for this part. It is documents only: nothing here builds a packet, and nothing reaches a database or a live site.

| File | What it is |
|---|---|
| `WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.1.json` | The key: 8 groups of totals, 8 findings (7 public, 1 admin), 12 named gaps, 5 privacy rules, 16 traps. sha256 `a660f537bd474acb2f5bd43b72bb3b83c879c965e7b3152382fbd103fa7b9166`. |
| `make_key_facilities_money_v0_1.py` | Writes the key. Every value in it is typed by hand; it reads no data file. |
| `foster_care_facilities_money_key_recount_v1.py` | The second count. Reads only the pinned files and shares no code with the key's file. |
| `recount_facilities_money_v1_output.json` | What the second count printed. Two runs were byte for byte the same. |
| `compare_facilities_money_key_to_recount_v1.py` | Sets the key beside the second count, leaf by leaf, whole value against whole value: 138 of 138 agree. The key also states the receipt's sha256, so a different set of saved files fails the comparison even if its totals are the same. |
| `pinned_inputs_facilities_money_sha256.txt` | The 79 pinned files: path, sha256, bytes. |

## What it rests on

79 official files saved on 2026-12-23 between 06:49 and 06:58 UTC, kept with the project's files under `foster-care-lane/wa-facilities-money-2026-12-v1/inputs/` with a receipt that gives each file's address, time and sha256 (receipt sha256 `2dfc49d286e94328ba5830385c715e0848073188f716b45cea20cc4b9f3c78d1`):

- The Department of Children, Youth, and Families' contact page of child placing agencies, its six regional lists and its kinship list.
- The department's rows in the Department of Enterprise Services' Agency Contracts files on data.wa.gov, fiscal years 2022 to 2025.
- All 39 sections of chapter 74.15 RCW as the chapter's own list names them, and eight other sections.
- Six of the department's open data files (reports by kind of reporter, children in out-of-home care, and its performance measures).

## What the key says, in short

- A license is required to receive or place children (RCW 74.15.090). In the 39 sections of the licensing chapter the words roster, directory and website appear 0 times. No public roster of licensed group care facilities was found in the places this lane looked. That is a named gap, not a claim that none exists.
- The department's contact page lists 35 distinct foster care agencies in 64 entries across 6 regions. It prints no license number, status or capacity.
- In the fiscal year 2025 contract file the description is blank on all 2,640 of the department's rows. In fiscal year 2024 it is filled on all 2,369.
- In fiscal year 2024, every row under Behavior Rehabilitation Services (34), Child Placing Agency (61), Special CPA Group Receiving Care (37), Emergent Placement Services (16) and Medically Fragile Youth Services (8) is listed at $0. What was paid under those contracts is not in the file.
- Children in reports to child protective services are counted by the kind of person who reported. A child can be counted more than once, so the rows are never added and no percentage is taken.

## What it does not show

- The second count proves the typed values match the pinned files. It does not prove the pinned files are complete or that the state entered them correctly.
- A count of words covers the 39 sections of one chapter. The department's rules and other law are not read (gap G06).
- A listed contract amount is not money spent. The four fiscal years are filled differently and are not a trend.
- The word list that marks a contractor name as an organization is a rough sorter, used only to count names that are not printed. It does not decide who is a person.

## Privacy

The state's contract files may name individual people whose role the file does not state. They are public records, but they are not in this repository, and the key, the second count and its output hold counts only. A contractor is named only when its row says it is an agency or a facility (seven descriptions). Child-specific contracts are shown as totals. No child, parent, foster parent, relative caregiver or reporter is named.

## To check it

```
python3 -I foster_care_facilities_money_key_recount_v1.py <pinned inputs dir> out.json
python3 -I compare_facilities_money_key_to_recount_v1.py WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.1.json out.json
```

## Choices made by the lane, for Alexander to change

1. Reports by kind of reporter (finding F06) sit in this key because their source turned up while pinning this part. They belong with the mandated-reporting findings and can move to the courts packet at its next version.
2. Child-specific contracts are shown as totals only.
3. Individual people who hold service contracts under other descriptions are not named in this part.

## Key v0.2 (2026-12-23, written before any builder code for this part)

v0.1 stays in this folder as merged. v0.2 widens one word test in the licensing chapter:

- v0.1 counted 'roster', 'directory', 'website' and 'publish' in the 39 sections of chapter 74.15 RCW. It did not count 'list' or 'public'.
- A word beginning 'list' appears twice. RCW 74.15.040 says the department shall maintain a list of applicants through which placement may be undertaken. That is a list of people applying to be a foster family home, and the section does not say it is public. RCW 74.15.325 says criteria "as listed in subsection (2)".
- 'public' appears five times (sections 010, 020, 030): public and private facilities, public agencies, a public or tribal agency, public high schools. None is about making a record public.
- F01 keeps its title and gains two facts, one law cite and two must-say lines. Trap X17 is added.

The value first typed for 'list' was 1. The second count found the second place (section 325), and the key was corrected before anything was built from it.

Files: `WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json`, `make_key_facilities_money_v0_2.py` (typed changes on top of v0.1), `foster_care_facilities_money_key_recount_v2_additions.py` (its own reader of the 39 sections), `recount_facilities_money_v2_output.json`.

```
python3 -I make_key_facilities_money_v0_2.py WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json
python3 -I foster_care_facilities_money_key_recount_v2_additions.py <pinned_inputs_dir> recount_facilities_money_v1_output.json recount_facilities_money_v2_output.json
python3 -I compare_facilities_money_key_to_recount_v1.py WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json recount_facilities_money_v2_output.json
```

Result: 146 of 146 items agree; two runs of the second count are byte-identical; with 'list' set back to 1 in the second count the compare reports one item less and exits 1.

What this does not prove: the word test covers the 39 sections of one chapter. The department's rules, the Public Records Act and other chapters are still not read (G06).

### A correction of the merged key: the contact page counts

Key v0.1 counted the department's contact page wrongly, and v0.2 restates it.

- v0.1's rule took "the line before a Contact: line" as one entry. Read against the page, it missed nine entries that have no "Contact:" label, and counted three second contact lines as entries (their "name" was a phone line).
- The key and its second count shared that rule. They agreed with each other, 137 of 137, and were both wrong. Agreement between two counts that use one rule shows the rule was applied the same way twice. It does not show the rule is right.
- v0.1 said 64 entries under the foster care headings and 15 under the adoption-only headings, 35 and 50 distinct names, and 18 names on both lists. The page has 71 and 17 entries, 36 and 53 distinct names, and 20 names on both lists.
- v0.2's values were typed from reading the page section by section, where an entry is a heading under a region heading. The second count reads the page's h3 and h4 headings with its own reader and agrees. The page's markup is not uniform: one agency (Region 3) is marked as a region-level heading and one region heading (adoption-only, Region 3) as an agency-level heading. Both are read for what they say.
- Contact staff, phone numbers and e-mail addresses are no longer carried into the packet. Agency names and regions are.
- Trap X18 keeps v0.1's numbers out of the packet.

No packet was built from v0.1. The numbers had been reported to Alexander and on the scope page; both are corrected.
