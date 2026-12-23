# Guardian ad litem lane: Washington answer key (v0.1, v0.2 and v0.3, each on top of the last)

**The current key is v0.3.** It corrects v0.2 after a second reader read the two Whatcom County documents; see
the last section before "Next". Where v0.3 and an earlier section differ, v0.3 is right.

**Version 0.2 (2026-12-23) adds Whatcom County's guardian ad litem policy and local court rules.** It is the
last section of this page. Version 0.1's files are unchanged and everything below describes v0.1 unless it says
otherwise.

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
- **(v0.1; changed by v0.2, last section.) The county's documents are not read.** Its two guardian ad litem policies, its local court rules, two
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

## Next (as written for v0.1)

Version 0.2 adds the Whatcom documents once they are read, before any finding about them is stated. Then the
other 38 counties, one at a time, the same way. A builder comes only after that key.

## Version 0.2: Whatcom County's policy and local rules (2026-12-23)

### What happened

Version 0.1 had fingerprinted seven county documents and read none (gap G01). On 2026-12-23 at 08:49 and 08:50 UTC
Alexander downloaded two of them from the county's own links and attached them to the project thread: the
guardian ad litem policy (WCO 9.00 to 9.07, 14 pages) and the local court rules effective September 1, 2025
(81 pages). Both files have the same sha256 and size that were recorded when the county's pages were first read
at 07:31 UTC. They are in project files under `guardian-ad-litem-lane/wa-2026-12-v1/whatcom-documents/` with a
receipt, and are not copied into this repository.

Version 0.2 was written from them before any finding about them was stated anywhere, and before any builder.

### Files added (v0.1's files are untouched)

| File | What it is |
|---|---|
| `WA_GUARDIAN_AD_LITEM_KEY_v0.2.json` | The key: v0.1 plus totals T12 and T13, findings F13 to F18, gaps G16 to G18, traps X21 to X27, and a `changes_from_v0_1` block that lists every v0.1 row that changed, with its old text. |
| `make_key_gal_v0_2.py` | Loads the v0.1 key and applies the typed changes. Opens no source file. |
| `gal_key_recount_v2.py` | Runs `gal_key_recount_v1.py` unchanged for T01 to T11, then derives T12 and T13 from the two PDFs a second way. |
| `recount_gal_v2_output.json` | Its output. Two runs were byte-identical. |
| `compare_gal_key_to_recount_v2.py` | Leaf-by-leaf compare, plus a check that every v0.1 total, finding, gap, trap and rule is still there and differs only where the key says so. |
| `pinned_inputs_gal_v0_2_sha256.txt` | The 29 files the recount reads: v0.1's 26, the two PDFs and their receipt. |

### How to check

```
P=<project files>
python3 -I gal_key_recount_v2.py \
  $P/foster-care-lane/wa-courts-2026-12-v1/inputs \
  $P/guardian-ad-litem-lane/wa-2026-12-v1/inputs \
  $P/foster-care-lane/wa-whatcom-2026-12-v1 \
  $P/guardian-ad-litem-lane/wa-2026-12-v1/whatcom-second-read/second-read-2026-12-23.json \
  $P/guardian-ad-litem-lane/wa-2026-12-v1/whatcom-documents \
  out.json
python3 -I compare_gal_key_to_recount_v2.py WA_GUARDIAN_AD_LITEM_KEY_v0.2.json out.json WA_GUARDIAN_AD_LITEM_KEY_v0.1.json
```

Result: **370 of 370 items match.** That is 175 leaves in T01 to T11 (the same 175 as v0.1), 61 in T12, 47 in T13,
20 of the recount's own checks, 3 input checks, and 64 carried-forward checks (every v0.1 total, finding, gap, trap
and rule present, and nothing deleted). Nine changed values were tried and each was caught: five new values, one
deleted v0.1 finding, one v0.1 finding reworded without being listed, one changed v0.1 total, one dropped v0.1 trap.

### What the two documents add

- **The time limits are in the local rules.** The county's web page follows local rules WCGAL 7.1 to 7.4 and
  stops. Rules 7.5 to 7.7 print confidentiality until merit, 25 days for a pending case and 60 days after a case
  concludes, and the removal notice to the state courts office (finding F13).
- **The pending-case decline is in the rule too.** WCGAL 7.3 a) has the committee "decline to review" a
  complaint about a case "then pending in the court". WCGAL 7.6 a) gives 25 days "if a case is pending". The key
  shows both and does not say which governs (F13, traps X05, X22).
- **Words the grievance rules do not use.** appeal, public, conflict, fairness, CASA, volunteer, sanction: 0 times
  each in WCGAL 7.1 to 7.7 (F14). This is a word count, not a finding that the county fails GALR 7.
- **Dependency cases.** Local rule WCJuCR 2.4: the court first seeks a volunteer from its CASA program, "managed by
  judicial (GR 29) employees", and "does not have a 'Guardian ad litem program' as that term is defined in RCW
  13.34.030 (13)". The state statute puts the background record on the program (F15).
- **A number exists on paper, not in public.** The policy's application asks for a "license or professional
  enrollment number". The public registry page prints none, and the policy makes the application available "to
  parties upon request" (F16). Finding F12 stands: nothing pinned joins a guardian to another slice.
- **Screening.** The policy bars anyone with "a finding on his/her record from APS/CPS ... or criminal conviction"
  and asks for State Patrol forms "including fingerprinting" (F17). Nothing public shows a check was done.
- **Payment.** The policy's required order language and local rule WCSPR 94.01 (F18). The web page's sentences on
  an equal share and on a privately represented party being presumed able to pay are in neither document (F09 as
  changed, trap X24).

### v0.1 rows that changed (old text kept in the key)

| Row | Why |
|---|---|
| F09 `does_not_show` | It named the policy and local rules as unread. They are read; the presumption is in neither. |
| F11 `does_not_show` | The time limit the web summary leaves out is in WCGAL 7.6. |
| F12 | A pointer to F16 added. Its words are unchanged. |
| G01 | Five documents are unread now, not seven. |
| G07 | WCJuCR 2.4 is read; who pays in a dependency case is still not stated. |
| X05 | The trap now also bars "has no time limit" for the right reason: the rule prints one. |
| Cover page line 4 | "not read yet" became "the policy and local rules are read; five other county documents are not". |

No row was deleted.

### What was checked by a separate reading, and what was not

| Part | Typed from | Recount | Separate reading? |
|---|---|---|---|
| T12, the local rules | The guardian pages read by eye (34, 35, 52 to 55, 71), page images viewed for 54, 55 and 71 | pdftotext, phrases, list counts, word counts; printed page numbers equal PDF pages | **No.** One reader. A second reader has not read this document. |
| T13, the policy | All 14 pages read; page images viewed for 8 and 12 | pdftotext, phrases, lettered-list counts, word counts | **No.** One reader. |
| The 42 passages quoted from a document in the new and changed findings, gaps and trap X05 | The documents and the pinned law | A separate throwaway check found 41 word for word in a pinned source | The 42nd, the policy's fee maximum, has a stray mark inside it in the extracted text and was checked on the page image instead. |
| The rest of the local rules (74 pages) | Not read | Searched by word only | No (gap G18). |

The lesson recorded for v0.1 applies here unchanged: 370 of 370 proves the counts and that the quoted words are
in the documents. It does not prove the findings' sentences say what the documents mean. That needs a reader who
did not write them.

### What v0.2 does not prove

- That the county breaks the statewide rule, or meets it.
- That any rule or policy is applied as written. No count of complaints, outcomes, checks or payments is public.
- Anything about the five county documents still unread (the older policy, two orders, two applications).
- What RCW 13.34.030(13) or GR 29 say (not pinned, gap G16), or whether RCW 11.88.090 is in force (gap G17).

### Privacy

The new files hold no guardian's name, phone number or e-mail address (checked against the saved registry
reading's 8 e-mail addresses, 8 phone numbers and capitalised words: no address, no number, and the only
words in common are Guardianship, Minor and Visitor, from the page's menu). Local rule WCSPR 94.01 prints a court
mailbox for strike list requests; it is not carried (trap X23). No child, parent, complainant or case appears.

### Undo

Revert the commit. Version 0.1's seven files are untouched, and no builder, packet or registry row depends on v0.2.

## Version 0.3: corrections after the second reading (2026-12-23)

### What happened

Key v0.2 was merged at 09:08:50 UTC on Alexander's word ("merge.", 09:08:28 UTC). He had been told no second
reader had read the two documents yet. The second reading arrived at 09:09:40 UTC. The reader had read all 14 pages
of the policy and all 81 pages of the local rules on their own, written their answers, and only then opened the key.
Their report is in project files, `second-reader/gal-key-v0.2-whatcom-check-2026-12-23.md`.

**Every count they recounted matched, and so did every quoted passage they checked. Ten differences were in what
the findings said or left out.** Each was checked against the documents and the pinned law. All ten hold. This is
the same lesson as v0.1, a second time: 370 of 370 was true and a finding still gave a reason the law does not give.

### The ten differences

| # | Row | What v0.2 said or left out | What the sources say |
|---|---|---|---|
| 1 | F18 | Used "except as provided by local court rule" as the reason the county's order language is not shown to conflict with the statute | The words about a maximum are in the **policy**, WCO 9.05. The one local court rule on these guardians, WCSPR 94.01, prints no rate, maximum or scale. Whether a policy counts as a local court rule is not said in anything pinned. Same sentence, same mistake as F09 before v0.1 was merged (new trap X28) |
| 2 | F18 | Described the retainer form of the order | That form prints no maximum. Also: "The total amount awarded shall be at the discretion of the court" |
| 3 | F15 | Set the local rule beside RCW 13.34.100(3) only | The rule tracks subsection (2), which ends "Another party to the proceeding or the party's employee or representative shall not be so appointed." Shown beside the rule's "who may be a judicial employee"; no conflict is claimed (trap X31) |
| 4 | F14 | Tested seven words | GALR 7 opens with grievances "made by or against guardians ad litem or court visitors under Titles, 11, 13, and 26 RCW". The local rules cover "complaints about Guardians ad Litem", never say "court visitor", and every outcome acts on a registry that excludes CASA programs. So the documents do not show what the committee can do about a dependency guardian (trap X30) |
| 5 | F14 | Said the word CASA is absent | True of the grievance rules; the same document's WCJuCR 2.4 names the court's own CASA program. F14 now points to F15 |
| 6 | new F19 | Carried three true-or-false values | Who removes is printed three ways: rule 7.4 b) "recommend to the Presiding Judge" and "at the discretion of the Committee"; policy 9.02 G; policy 9.01 F "sole discretion of the ... committee and/or ... Bench" |
| 7 | F19, G18 | Not said | Policy 9.02 G's last sentence stops mid-way, as published: "after review of a complaint or". Confirmed on the page by both readers |
| 8 | F17 | Title said the screening is "stricter"; quoted the any-conviction bar | Three paragraphs on, the policy also prints "shall not have been convicted of a felony". Both are now quoted and the title is neutral (trap X29) |
| 9 | F16 | The policy's "upon request" | Now beside RCW 26.12.175(3): "Upon appointment, the guardian ad litem ... shall provide the parties or their attorneys with a copy of the background information record" |
| 10 | F13, F18, G18, G19 | Smaller | The clock inside the 25 days; six months to file against no deadline in GALR 7; "RCW 26.12.175(d)" is as printed and the paragraph is (1)(d); the rules' own "(d)(8)" pointer lands on "Lay Guardian Training" and the appointment paragraph is (d)(10); GALR 7 "Adopted effective November 27, 2001"; the policy's file name |

One point is stated differently from the report. It says the policy's text layer "was made by machine reading of
a scan". What is pinned shows the file was last written by Adobe Acrobat's Paper Capture plug-in and that its page
pictures are blank; it does not show whether the words were recognised from paper or were digital to begin with.
v0.2's README did not mention this at all, and it should have. Gap G18 now says what is known and what is not.

### Files added (v0.1's and v0.2's files are untouched)

| File | What it is |
|---|---|
| `WA_GUARDIAN_AD_LITEM_KEY_v0.3.json` | v0.2 plus total T14, finding F19, gap G19, traps X28 to X31, a `corrected_after_second_reading` block, and `changes_from_v0_2` with the old text of the twelve fields that changed. |
| `make_key_gal_v0_3.py` | Loads the v0.2 key and applies the typed changes. Opens no source file. |
| `gal_key_recount_v3.py` | Runs `gal_key_recount_v2.py` unchanged for T01 to T13, then derives T14 from the same 29 pinned files. |
| `recount_gal_v3_output.json` | Its output. Two runs were byte-identical. |
| `compare_gal_key_to_recount_v3.py` | Same compare, against v0.2: every v0.2 total, finding, gap, trap, rule, input list, scope and cover page still there, and a row differs only where the key says so. |

Run it with the same arguments as v2, then
`python3 -I compare_gal_key_to_recount_v3.py WA_GUARDIAN_AD_LITEM_KEY_v0.3.json out.json WA_GUARDIAN_AD_LITEM_KEY_v0.2.json`.

Result: **427 of 427 items match.** 283 leaves in T01 to T13 (the same as v0.2), 33 in T14, 22 checks, 3 input
checks, 86 carried-forward checks. Nine changed values were tried and each was caught. Of 72 passages quoted in the
changed rows, 70 are word for word in a pinned source; one is the fee maximum checked on the page image; one is a
file name.

### What is still not checked

- **Nobody but the writer has read v0.3.** The second reader read v0.2. The added sentences quote the sources and
  the recount finds each quote, but the lesson above is that this is not the same as a second reading.
- The second reader did not read RCW 13.34.030, GR 29 or GR 7 (none is pinned), did not check whether RCW 11.88.090
  or chapter 26.10 RCW is in force, compared one policy page with its picture (the writer compared three), and did
  not re-read T01 to T11 or traps X01 to X20.
- Five county documents are still unread.

### Undo

Revert the commit. v0.1's and v0.2's files are untouched and nothing depends on v0.3.

## Version 0.4: the wider look at every superior court's rules (2026-12-23)

### What happened

After v0.3 was merged, Alexander wrote in the project thread (09:20 UTC): "You should also take a wider look at this
because Whatcom County is just one county that has to follow the same rules and laws that are stipulated across all
the counties." The writer took that to mean (a paraphrase): put every county's local guardian ad litem complaint
rules beside the same statewide rule, GALR 7, key first, and state no finding before the key exists.

**Nobody but the writer has read this version.** Three earlier versions of this key had every count right and
wording wrong until a second reader read the source. A second reading of v0.4 has been asked for and is not back.

### Where the rules come from

The state courts site keeps one list of every superior court's local rules
(`https://www.courts.wa.gov/court_rules/?fa=court_rules.localsupbycrt`). It lists 32 superior courts whose names
cover all 39 counties. It hosts the rules file for 26 of them (King County has three files) and links out to the
county's own site for six: Benton/Franklin, Lewis, Spokane, Thurston, Whatcom and Whitman. Whatcom's file was
already read for v0.2. The other five county sites are closed to the machine this was written on, so **five courts
covering six counties are not read** (gap G20).

The page itself says: "Questions about rule accuracy or whether the rules are current and complete should be
directed to the local court." and "this site is not always made aware of local changes." Every finding carries that.

The list page, King's sub-page and the 28 rules files were saved on 2026-12-23 between 09:21 and 09:30 UTC into
project files, `guardian-ad-litem-lane/wa-counties-2026-12-v1/inputs/state-courts-site/`, with `RECEIPT.tsv` (address,
time, size, fingerprint; every answer HTTP 200). Four files are page pictures with no text layer (Asotin/Columbia/
Garfield, Chelan, Kittitas, Klickitat/Skamania). Their words were read by machine (tesseract 5.3.4) and saved in
`derived/ocr/`, one text file per court. The files are not in this repository.

### What v0.4 adds

| Row | What it holds |
|---|---|
| T15 | The state list: 32 courts, 39 counties, 26 hosted, 6 link-outs, the page's two caveat sentences. |
| T16 | One row per rules file (29: the 28 hosted files and Whatcom's): pages, where the words come from, and nine word tests. |
| T17 | The groups the findings rest on, as lists of courts, and how many quoted sentences were checked. |
| F20 | Where each court's rules can be read, and the state site's own caveat. |
| F21 | What was tested and what was not: 27 courts, 33 counties, 1,754 pages; five courts not read. |
| F22 | Seven courts' rules print the sentence Whatcom prints: decline to review a complaint about a pending case. Six of the seven also print a 25-day sentence. Snohomish prints a version with a choice. |
| F23 | Six courts' rules say the trial judge is kept uninformed of the complaint. |
| F24 | Eleven other courts print a 25-day limit; who handles a pending-case complaint differs (a judge, a motion in the case, a committee). |
| F25 | Ten courts' hosted rules print no 25-day sentence for a guardian complaint. This is not a statement that they have no limit (trap X32). |
| G20 to G25 | The five courts not read; currency of the hosted files; county policies not read; only the complaint rules compared; four machine-read files; no second reading yet. |
| X32 to X38 | No "has no procedure" from a missing sentence; no "breaks GALR 7"; no ranking; no "all 39 counties"; no machine-read quote shown as verified; no "complaints are refused"; nothing made of the Whatcom link's wording. |

Every finding sets a court's printed words beside GALR 7's printed words and says what that does not show. None says
a court breaks the rule.

### Files added (earlier files are untouched)

| File | What it is |
|---|---|
| `WA_GUARDIAN_AD_LITEM_KEY_v0.4.json` | v0.3 plus T15 to T17, F20 to F25, G20 to G25, X32 to X38 and `changes_from_v0_3`. |
| `make_key_gal_v0_4.py` | Loads the v0.3 key and adds the typed values. Opens no source file. |
| `gal_key_recount_v4.py` | Runs `gal_key_recount_v3.py` unchanged for T01 to T14, then derives T15 to T17 from the saved files and checks that each quoted sentence is in its file. |
| `recount_gal_v4_output.json` | Its output. Two runs were byte-identical. |
| `compare_gal_key_to_recount_v4.py` | Same compare, against v0.3: every v0.3 total, finding, gap, trap and rule is still there and unchanged; the parts that changed (status, input list, cover page, end condition, decided) are listed with their old text. |
| `pinned_inputs_gal_v0_4_sha256.txt` | 63 files: the 29 of v0.2 and v0.3, the 28 rules files, the 2 list pages and the 4 machine readings. Written with `sha256sum`, not by the recount. |

### How to check

```
python3 -I gal_key_recount_v4.py <courts_inputs_dir> <gal_inputs_dir> <whatcom_dir> <second_read.json> \
    <whatcom_documents_dir> <wa_counties_dir> out.json
python3 -I compare_gal_key_to_recount_v4.py WA_GUARDIAN_AD_LITEM_KEY_v0.4.json out.json WA_GUARDIAN_AD_LITEM_KEY_v0.3.json
```

Result: **800 of 800 items match.** 316 leaves in T01 to T14 (the same as v0.3), 13 in T15, 319 in T16, 20 in T17,
24 checks, 3 input checks, 105 carried-forward and change-record checks. Eleven changed values were tried and each
was caught.

### How the two counts differ, and the one place they disagreed

The values typed into the key came from a first survey that took each file's words with `pdftotext` in layout
mode, the whole file at once. The recount takes them in plain mode, page by page, and was written separately. Both
were written by the same person on the same day, so this is a check on counting, not on reading.

They disagreed once. Snohomish's rules print "twenty-" at the end of one line and "five (25) days" on the next.
Plain mode joins the two halves into one word, and the recount's first pattern missed it (1 where the survey had 2).
The page prints two such sentences; the recount's pattern was widened and the key's value, 2, stands.

### Quoted sentences

The findings quote 73 sentences or parts of sentences. The recount finds each one word for word in its file. Six
come from machine-read files, on four pages: Chelan 61, Asotin/Columbia/Garfield 14, Klickitat/Skamania 24 and
Kittitas 14. The writer checked those pages, and Chelan's page 62, by eye on the page pictures. That is one reader.

### What v0.4 does not prove

- Anything about Benton/Franklin, Lewis, Spokane, Thurston or Whitman.
- That a hosted file is the rule in force today.
- That a court has no time limit or no complaint procedure. GALR 7 lets a rule "set out or refer to policies and
  procedures", and only Whatcom's policy has been read. The 25 and 60 tests look for those numbers next to the words
  complaint or grievance; a limit worded another way is not caught (Grays Harbor and Pacific/Wahkiakum add "five
  additional business days" for a concluded case and print no 60).
- That any court breaks GALR 7, or has ever declined a complaint. Nothing read shows what any court did.
- What a file says outside the words tested. No file was read cover to cover.

### Privacy

No person is named. No phone number, e-mail address or postal address is carried (Chelan's rule prints a postal
address for complaints; it is not quoted). No case, family, child, parent or complainant is named in anything quoted or counted here.

### Undo

Revert this pull request. v0.3 and its files are untouched and stay the current key.


## Version 0.5: four more courts, from their own county sites (2026-12-23)

### What happened

Key v0.4 was merged at 09:55:37 UTC on Alexander's word ("= merge.", 09:55:01 UTC). He had been told that no second
reader had read it and when that reading was due. At 09:47 and 09:50 UTC he had allowed the county court sites that
were closed to the machine this is written on. Four of the five courts are now read: Benton/Franklin, Lewis,
Thurston and Whitman. **Spokane is not**: its site answers the machine with a robot check (HTTP 403), which was not
worked around.

A second reader then read the guardian complaint rules of all 31 courts first, wrote their own answers, and opened the
key (commit 6a45f88) after that. **Every court list, quoted sentence, page number and the page total matched. Eight
places left nearby text out.** Each was checked against the court's file, all eight hold, and all are corrected below,
before the merge. **Nobody but the writer has read the corrections themselves.**

### What the second reading corrected

| # | Rows | What had been left out |
|---|---|---|
| 1 | F23, F24 | Yakima prints a second rule (LGuR 2(d)(2)) that sends a pending-case grievance to the assigned judge by motion |
| 2 | F22, F27 (new) | Seven more courts besides Snohomish print something separate for volunteer or dependency (Title 13) guardians |
| 3 | F22 | Skagit's rule 7.11 (September 1, 2026): after the trial court removes the guardian, the complaint and the order may go to the Committee |
| 4 | F25 | Grant's sentence opens "Unless otherwise directed by the Presiding Judge for good cause" |
| 5 | F25, G27 (new) | Pierce's file points to two administrative policies on the court's website |
| 6 | F24, X42 (new) | In Kitsap and Mason the committee's 25 days begin only if the judge finds merit and sends the matter on |
| 7 | F26 | Benton/Franklin's 45 days is in the pending-case paragraph only; both courts let times change for good cause; Thurston also allows a motion at any time before a different judge |
| 8 | F23 | Snohomish's rule 7.1(b)(4) recuses a committee judge who has the case and keeps that judge uninformed |

Smaller: Pacific/Wahkiakum's pointer to sections (A) and (B) in F24; G24 and G25 now say what two readers have read.

Two things are stated differently from the report. It calls Yakima's LGuR 2 a rule for minor guardianship cases; the
grievance paragraph also names the family law calendar for Title 26 cases, so F23 names the registry and does not limit
the paragraph. And F27 adds two facts the report does not have: Cowlitz page 45 puts child advocates appointed under
Titles 11 or 26 under rule 8, and Chelan's Title 13 heading sends the complaint to the same procedure as F22.

### What changed

| Row | Was (v0.4) | Now |
|---|---|---|
| F21 | 27 courts, 33 counties, 1,754 pages; five courts not read | 31 courts, 38 counties, 1,991 pages; one court (Spokane) not read |
| F22 | Seven courts print the decline sentence, six of them with a 25-day sentence | Nine and eight: Lewis and Whitman print both |
| F23 | Six courts print that the trial judge is kept uninformed | Seven: Lewis prints it |
| F24 | Eleven other courts print a 25-day limit | Still eleven; wording corrected as above |
| F25 | Ten courts' files print no 25-day sentence | Twelve: Benton/Franklin and Thurston |
| F26 (new) | | What Benton/Franklin and Thurston print instead. Benton/Franklin: "will endeavor to issue the final decision no later than forty-five (45) days after filing." Thurston: steps in court days, and a pending case is referred "to the Family Court Chief Judge" |
| F27 (new) | | Eight courts print something separate for volunteer, child advocate or dependency guardians |
| T18 to T21 (new) | | What was saved; the same nine word tests on the four files; the groups across all 31 courts; the PDF page of each sentence added after the second reading. T17 stays as the 27 courts of v0.4 |
| G20, G21, G25, X35 | Five courts not read | One court not read |
| G26, G27, X39 to X42 (new) | | Whitman's file is dated 2025; policies the rules point to and this key has not read; the 45 days never shown without "will endeavor to" or as a breach; nothing made of Spokane's refusal; one rule never shown as a court's whole procedure; Kitsap's and Mason's 25 days never shown as running from filing |

No row is deleted. Every changed field keeps its old text in `changes_from_v0_4`. No finding says any court breaks GALR 7.

### Files added (earlier files are untouched)

`WA_GUARDIAN_AD_LITEM_KEY_v0.5.json`, `make_key_gal_v0_5.py`, `gal_key_recount_v5.py` (runs v4 unchanged, then T18 to
T21), `recount_gal_v5_output.json`, `compare_gal_key_to_recount_v5.py`, `pinned_inputs_gal_v0_5_sha256.txt` (72 files:
v0.4's 63, four rules files, four county pages, one receipt).

### How to check

Same arguments as v4 for the recount, then
`python3 -I compare_gal_key_to_recount_v5.py WA_GUARDIAN_AD_LITEM_KEY_v0.5.json out.json WA_GUARDIAN_AD_LITEM_KEY_v0.4.json`.

Result: **942 of 942 items match** (917 of 917 before the corrections). 668 leaves in T01 to T17 (the same as v0.4), 12
in T18, 44 in T19, 14 in T20, 18 in T21, 28 checks, 3 input checks, 155 carried-forward and change-record checks. Two recount runs were byte-identical. Eleven
changed values were tried and each was caught. 15 quoted sentences from the four files are found word for word, and 26
passages quoted after the second reading are each found on exactly one page of the court's file.

The first survey and the recount disagreed once. Lewis prints "twenty five (25) days" with a space and no hyphen; the
survey's pattern wanted the hyphen and found 0, the recount found 1. The page (PDF page 14) prints one such sentence,
so the key says 1. Both scripts were written by the same person on the same day: a check on counting, not on reading.

### What v0.5 does not prove

Everything listed under v0.4, and: anything about Spokane; whether "will endeavor to" is a limit; whether Thurston's
steps add up to more or fewer than 25 days (no sum is made); whether Whitman's 2025 rules are still in force; what the
volunteer programs' own procedures say.

### Undo

Revert the pull request. v0.4's files are untouched and stay the current key.

## Next

As written for v0.3: "The five county documents still unread, each before any finding about it. Then the other 38
counties, one at a time, the same way. A builder comes only after that key."

As of v0.5: a second reader's reading of the corrections; Spokane; the policies in G27; the five
Whatcom documents still unread; each court's own effective date; county policies where a rule refers to one. A
builder comes only after that.
