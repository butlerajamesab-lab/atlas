# Guardian ad litem lane: Washington answer key (v0.1)

Written 2026-12-23, **before any builder code exists** (Alexander's rule: the key comes first).
No packet has been built from this key. Whatcom County is the first county example.

The guardian ad litem lane follows one role, the person a court appoints to speak for a child's best
interests, through every kind of case where the role appears. It is separate from the foster care lane.

## Decided

- 2026-12-23 07:40 UTC, Alexander (project chat, talk-to-text): "And guarding ad litem is another lane.
  I think I blurred the line a little bit."
- 2026-12-23 07:49 UTC, Alexander (decision card, "Yes, as written"): the scope is approved. Children's cases
  in family law (Title 26 RCW) and dependency (Title 13 RCW) come first. Guardianship cases (Title 11 RCW)
  are named as a later addition.
- **Not decided.** The card did not ask whether the registry's names are printed or only counted, or whether
  family court becomes its own slice. Until Alexander confirms the named list, this repository and every
  edition carry counts and posted fees only.

## What this key builds on

The law and court rules were pinned and keyed by the foster care lane (`docs/keys/foster-care/`,
`WA_FOSTER_CARE_COURTS_KEY` v0.2, pull requests 209 and 213). This key reads the same pinned files and
does not pull them again. It **cites** that key's findings F02 to F05 by their identifiers and gives them no
new identifier and no new number. It takes over three of that key's gaps: G01 (Whatcom County's pages),
G04 (no public list of removals) and G11 (who pays in a dependency case).

## Files

| File | What it is |
|---|---|
| `WA_GUARDIAN_AD_LITEM_KEY_v0.1.json` | The key: totals T01-T11, findings F01-F12, gaps G01-G15, privacy rules, traps X01-X20, cover page, end condition, and a record of what was corrected before merge. |
| `make_key_gal_v0_1.py` | Writes the key. Every value in it was typed from reading the pinned sources; it opens no source file. |
| `gal_key_recount_v1.py` | Independent recount from the pinned files. Shares no code with the key writer or any builder. Writes no name, phone number or e-mail address. |
| `recount_gal_v1_output.json` | Its output (every input's bytes and sha256 inside). Two runs were byte-identical. |
| `compare_gal_key_to_recount_v1.py` | Compares the key with the recount, leaf by leaf, whole value against whole value. Result: **189 of 189 items match** (137 before the corrections below; 52 items were added). |
| `pinned_inputs_gal_sha256.txt` | The 26 files the recount reads, with sha256 and bytes. The key states this list's own sha256. |

## How to check

```
P=<project files>
python3 -I gal_key_recount_v1.py \
  $P/foster-care-lane/wa-courts-2026-12-v1/inputs \
  $P/guardian-ad-litem-lane/wa-2026-12-v1/inputs \
  $P/foster-care-lane/wa-whatcom-2026-12-v1 \
  $P/guardian-ad-litem-lane/wa-2026-12-v1/whatcom-second-read/second-read-2026-12-23.json \
  out.json                                                   # needs poppler (pdftotext)
python3 -I compare_gal_key_to_recount_v1.py WA_GUARDIAN_AD_LITEM_KEY_v0.1.json out.json
```

The pinned files are stored outside git, in project files. Check them against `pinned_inputs_gal_sha256.txt`.

## The inputs (26 files)

| What | Files | Where from | How it got here |
|---|---|---|---|
| Revised Code of Washington: 13.34.100, .102, .105, .107, .108; 26.12.175, .177, .183; 2.56.030 | 9 | lawfilesext.leg.wa.gov | Pinned 2026-12-23 by the foster care lane |
| Court rules GALR 1 and GALR 7 | 2 | www.courts.wa.gov | Same |
| State courts office, Guardian ad Litem (GAL) and Court Visitor program pages | 7 + receipt | www.courts.wa.gov | Fetched 2026-12-23, 07:42 to 07:43 UTC, by this lane |
| Whatcom County: four page readings and their receipt | 4 + receipt | www.whatcomcounty.us | Read 2026-12-23, 07:30 to 07:31 UTC, through the Claude app's browser on Alexander's computer, because the county site refuses the cloud machine. A reading is the page's text as the browser returned it, saved by Claude. |
| Whatcom County: second read | 1 | same | 2026-12-23, 07:50 UTC. A script in the same browser fetched each page again, tested the 24 quoted sentences this key uses, and read the registry table's cells from the page structure. Its answer was copied into a file by Claude. |
| Whatcom County: structure read | 1 | same | 2026-12-23, 08:01 UTC. A script counted the complaint page's lists and the registry page's menu from the page's own list structure. Its answers were copied into a file by Claude. |

## Corrected before merge: a second reader's reading of the law

On 2026-12-23 a second reader, who did not write this key, read the eleven pinned law and rule files first,
wrote their own answers, and only then opened this key (commit bb9dd14). Their report is in project files:
`second-reader/gal-key-law-check-2026-12-23.md`, with their answers written beforehand beside it.

Their result: every counted value in T01 to T05 and in T07's statute rows matched their own reading. Nine
differences were in the findings' wording or in what the key left out. The key writer then checked each of
the nine against the pinned text. **All nine hold, and all nine are corrected in this commit.** None is disputed.

| # | Where | What the key said | What the pinned text says | Now |
|---|---|---|---|---|
| 1 | F09 | Gave "except as provided by local court rule" as a reason the county's who-pays presumption may not conflict | That sentence closes RCW 26.12.183 and RCW 13.34.108, which set the hourly rate and maximum. The who-pays sentence, RCW 26.12.175(1)(d), has no such exception ("local court rule" appears 0 times in that section) | F09 no longer leans on it. T03 counts it. Trap X18. Gap G14 (Title 11 payer law not pinned) |
| 2 | F04, F12 | "None is a bar number, licence number or any other official number" | Item (g) in both statutes: "the name of the court and the cause number of any case in which the court has removed the person for cause" | "No number that identifies the guardian", and item (g) is quoted. T04 counts "cause number" (1 and 1). Trap X17. The lane still carries no cause number |
| 2 | F04 | Title said "the record a guardian must keep"; home address and phone given as the whole exclusion | "Each guardian ad litem program shall maintain" the record; a guardian outside a program gives it to the court. The exclusion is "identifying information that may be used to harm a guardian ad litem, such as" those two | Title and text follow the statute |
| 3 | F03 | "the court sets the hourly rate and a maximum" | "the maximum amount the guardian ad litem ... may charge without additional court review and approval", set "in the order of appointment or at the earliest date" and before billing. RCW 26.12.183 also covers an investigator and excepts the subregistry | Quoted; four values added to T03. Trap X19 |
| 4 | F03 | "the county only if both parents are indigent" | "The court may order either or both parents to pay ... If both parents are indigent, the county shall bear the cost". The word only is not in the sentence | The statute's words are quoted; T03 counts "only" in (1)(d): 0 |
| 5 | F02 | One wording for removal and substitution in both titles | Family law: "has been found to have misrepresented"; ground "inappropriate or unqualified". Dependency: "misrepresents ... pursuant to a grievance procedure established by the court"; ground "lacks the necessary expertise for the proceeding" | Each title's own words, in T02 and F02. Trap X20 |
| 6 | F01 | Left out the next sentence of RCW 13.34.100(1) | "The requirement of a guardian ad litem may be deemed satisfied if the child is represented by an independent attorney in the proceedings." | Quoted in F01; counted in T01, with "shall immediately appoint the person recommended by the program" (1 and 1) |
| 7 | F07 | Left out when training is required and who must be given the curriculum | "prior to their appointment"; "shall be made available July 1, 2008" and "to all superior court judges, court personnel, and all persons who act as guardians ad litem" | Carried in T07 and F07 |
| 8 | F05, F11 | GALR 7 (c), (d), (f) and the second half of (h) not carried; no version line; GALR 1's reach incomplete | Fair treatment including appearance-of-fairness and conflict; room for volunteer program procedures; a way for the guardian to respond; "and of any sanctions issued"; "Amended effective December 10, 2024" | Carried in T05, F05 and F11 |
| 9 | F05 | The statute behind GALR 7 not carried | Note under RCW 13.34.100 [2000 c 124 s 16]: "Each superior court shall adopt rules ..." | Quoted in F05; in T05 |

One thing found while correcting: for the new count of the word "response" on the saved complaint page
reading, 5 was typed and the recount returned 6. Counted again by eye, sentence by sentence, it is 6
(one sentence holds the word twice). The key now says 6.

What the second reader did **not** check, in their own words of limit: the state courts office items (T06),
the Whatcom items (T08 to T11), the non-statute rows of T07, and the pinned copies against the live law
pages. They did not run the recount.

**The correction itself was then checked by the second reader** (commit 426398b, read-only, against the pinned
text). Of the 52 values the correction added, 45 are in the law items (T01 4, T02 6, T03 11, T04 8, T05 9,
T07 7) and all 45 match their reading. The 17 passages that F01 to F05 and F07 now put in quotation marks all
appear word for word in the pinned files. The other 7 added values are word counts on the saved Whatcom
complaint page reading (T11); the second reader did not check those, so they rest on the key writer's count
and the recount only.

## What was checked by a separate reading, and what was not

A second count that uses the same rule as the first can agree with it and both be wrong. That happened in
the foster care lane on 2026-12-23. So each part of this key is marked with how far its check is separate.

| Part of the key | Typed by eye from | Second count | A check that does not share the rule or the copy | What is still not separate |
|---|---|---|---|---|
| Registry: 8 people, fees, inactive, mentor, education (T09) | The saved reading | Parses the saved reading: a row is a pair of dollar amounts side by side | **Yes.** The table's cells read from the live page's structure (second read) | One day's page |
| Registry menu: five other lists (T09) | The saved reading | Line split of the saved reading | **Yes.** Link texts from the live page (structure read) | |
| Complaint page: 8 grounds, 3 choices, 4 outcomes (T11) | The saved reading | Line split and sentence split of the saved reading | **Yes.** List items counted from the live page's list structure; the outcomes sentence taken from the live page (structure read) | The first structure script picked the wrong list and returned 3; the second took the innermost list and returned 8. Both answers are kept in the file |
| Quoted sentences on the four county pages (T07, T10, T11) | The saved reading | Looks for the same sentences in the saved reading | **Yes, for presence.** All 24 were found on the live pages (second read) | The sentences were chosen by the same reader, so a sentence this key did not think to quote is not covered |
| Words absent from the complaint page: public, appeal, 25, 60 (T11) | The saved reading | Counted in the saved reading | **Partly.** Counted again in the live page's main block, with the same word patterns | A time limit written another way would be missed by both |
| Statutes and court rules (T01 to T05) | The pinned text, read in full | Looks for phrases and counts lettered items in the same pinned text | **Yes, as of the correction.** A second reader read the eleven pinned files on their own before opening the key: all counted values in T01 to T05 and T07's statute rows matched, and nine wording differences were found and corrected (section above). Also, for "no payer in the dependency sections", a wider search (pay, paid, cost, fee, compensation, expense, county, fund, charge, rate, volunteer) was run and every hit was read; none names a payer | Of the 52 values the correction added, the second reader checked the 45 law ones (all match); the 7 word counts on the saved Whatcom complaint reading (T11) were not checked by them. Both readers read the pinned copies, not the live pages |
| State courts office pages (T06) | The seven pinned pages, read in full | Phrase tests on the same pages | **Partly.** A wider search (statewide, roster, database, list of, central, number) found nothing in the pages' main text | Same reader |

In short: every number taken from Whatcom County's pages was counted again from the live page by a different
rule. The readings of the law were first made by one reader with a phrase check; a second reader then read the
same pinned files on their own and found nine places where the wording was wrong or incomplete, though every
count matched. That is the measure of what 137 of 137 was worth on its own: the counts were right and two
findings still said something the law does not say.

## What the recount found that the first draft had wrong

- The recount's first parse of the registry's column names split the page at the wrong bracket and returned
  three extra lines. The key was right (checked by eye and against the page structure); the recount was
  fixed. Nothing in the key changed.
- The by-eye pass after the first commit found that the count "may appoint a guardian ad litem: 0" for the
  dependency statute, though true as a phrase count, could be read as "no may at all". RCW 13.34.100(2) says
  the court "may appoint a suitable person to act as guardian ad litem" where volunteers run short. T01 and
  F01 now carry that.

## What this key does not prove

- **One county, one day.** The registry page changes. Nothing here is a statewide count.
- **The county's documents are not read.** Its two guardian ad litem policies, its local court rules, two
  orders and two application forms are fingerprinted only. So nothing here says the county breaks the
  statewide grievance rule, has no time limit, or charges outside the statute (traps X05, X10).
- **A posted fee is not a payment.** Nothing here says what anyone was charged or paid (trap X07).
- **"Not found" is not "does not exist".** No statewide roster was found on the seven state pages read (trap X06).
- **The pinned law files have not been compared with the live pages since they were saved** (2026-12-23,
  04:28 UTC). Both readers read the pinned copies (gap G15).
- **No person has compared the saved readings with the live pages.** A script checked the quoted sentences
  and the table. The wording checks prove the quoted words are in the pinned text; they do not prove what a
  court would hold the words to mean.
- **The two page fingerprints that changed between reads are not explained.** Two of the four pages had the
  same size but a different sha256 the second time. The likely cause is that the site scrambles e-mail
  addresses per request; that was not proven.

## Privacy

This repository is public. The key, the recount and its output hold no guardian's name, no phone number and
no e-mail address, and no child, parent, complainant or case. The saved registry reading, which does hold the
names and contact details as the county prints them, stays in project files and is never copied here.
Being listed on a registry, or being marked inactive, says nothing about wrongdoing.

## Next

Version 0.2 adds the Whatcom documents once they are read, before any finding about them is stated. Then the
other 38 counties, one at a time, the same way. A builder comes only after that key.
