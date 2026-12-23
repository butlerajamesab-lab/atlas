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
| `WA_GUARDIAN_AD_LITEM_KEY_v0.1.json` | The key: totals T01-T11, findings F01-F12, gaps G01-G13, privacy rules, traps X01-X16, cover page, end condition. |
| `make_key_gal_v0_1.py` | Writes the key. Every value in it was typed from reading the pinned sources; it opens no source file. |
| `gal_key_recount_v1.py` | Independent recount from the pinned files. Shares no code with the key writer or any builder. Writes no name, phone number or e-mail address. |
| `recount_gal_v1_output.json` | Its output (every input's bytes and sha256 inside). Two runs were byte-identical. |
| `compare_gal_key_to_recount_v1.py` | Compares the key with the recount, leaf by leaf, whole value against whole value. Result: **132 of 132 items match**. |
| `pinned_inputs_gal_sha256.txt` | The 25 files the recount reads, with sha256 and bytes. The key states this list's own sha256. |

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

## The inputs (25 files)

| What | Files | Where from | How it got here |
|---|---|---|---|
| Revised Code of Washington: 13.34.100, .102, .105, .107, .108; 26.12.175, .177, .183; 2.56.030 | 9 | lawfilesext.leg.wa.gov | Pinned 2026-12-23 by the foster care lane |
| Court rules GALR 1 and GALR 7 | 2 | www.courts.wa.gov | Same |
| State courts office, Guardian ad Litem (GAL) and Court Visitor program pages | 7 + receipt | www.courts.wa.gov | Fetched 2026-12-23, 07:42 to 07:43 UTC, by this lane |
| Whatcom County: four page readings and their receipt | 4 + receipt | www.whatcomcounty.us | Read 2026-12-23, 07:30 to 07:31 UTC, through the Claude app's browser on Alexander's computer, because the county site refuses the cloud machine. A reading is the page's text as the browser returned it, saved by Claude. |
| Whatcom County: second read | 1 | same | 2026-12-23, 07:50 UTC. A script in the same browser fetched each page again, tested the 24 quoted sentences this key uses, and read the registry table's cells from the page structure. Its answer was copied into a file by Claude. |

## How the registry numbers were counted three ways

1. The key's values were typed after reading the saved registry reading by eye.
2. The recount parses the saved reading: a row is a pair of dollar amounts next to each other.
3. The second read took the table's cells from the live page's structure.

All three give 8 people, the same eight retainers, the same eight hourly rates, 2 marked inactive and 2
marked mentor. The first two share the saved reading; the third does not.

## What the recount found that the first draft had wrong

- The recount's first parse of the registry's column names split the page at the wrong bracket and returned
  three extra lines. The key was right (checked by eye and against the page structure); the recount was
  fixed. Nothing in the key changed.

## What this key does not prove

- **One county, one day.** The registry page changes. Nothing here is a statewide count.
- **The county's documents are not read.** Its two guardian ad litem policies, its local court rules, two
  orders and two application forms are fingerprinted only. So nothing here says the county breaks the
  statewide grievance rule, has no time limit, or charges outside the statute (traps X05, X10).
- **A posted fee is not a payment.** Nothing here says what anyone was charged or paid (trap X07).
- **"Not found" is not "does not exist".** No statewide roster was found on the seven state pages read (trap X06).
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
