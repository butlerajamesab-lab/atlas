# Guardian ad litem lane: the Washington packet (v1, 2027-01-02)

DRAFT, and the reading behind it is not finished. Not a notice. Nothing has been sent anywhere. Nothing here touches a hosted database or a live site.

This folder builds, prints, grades and tamper-tests **Washington: guardians ad litem**: what the law, the statewide court rule, one county read closely
(Whatcom) and the local rules of 31 superior courts print about guardians ad litem in family law and dependency cases.

**Why it is needed.** Answer key v0.5 was merged and no packet existed. **Why it is a draft:** the key's own README says a builder should come after more
reading. That reading has not been done. The cover names what is unread, so nobody takes the packet for finished.

| File | What it does |
|---|---|
| `build_guardian_ad_litem_bundle.py` | Builds the sealed bundle `wa-guardian-ad-litem-2026-12-v1` from the 72 pinned files, on the shared core (`export-format/tools/bundle_core.py`, unchanged). No model, no network, no clock in the seal. |
| `guardian_ad_litem_packet_words.json` | The wording of the findings, gaps and cover. It follows the key word for word, with a `{name}` where a counted number or a list of courts goes. |
| `render_guardian_ad_litem_readable.py` | Prints the public and the admin edition (PDF and HTML) from the sealed bundle. |
| `grade_guardian_ad_litem_key.py` | Grades the bundle and both editions against the answer key. Shares no code with the builder. |
| `tamper_guardian_ad_litem.py` | Breaks one thing at a time in a copy and checks that the grader fails on it. |
| `proof/` | The results of the runs below. |

## What was measured (2027-01-02)

- **Answer key**: `docs/keys/guardian-ad-litem/WA_GUARDIAN_AD_LITEM_KEY_v0.5.json` (sha256 `129ebb25…f496`).
- **Seal**: `209c871c4612198f10e33474a3f88f15448bcc69c7d44cd708a6a77588e0cbcb`. 89 records, 225 quotes (31 of them law or statewide rule), 27 findings, 27 named gaps, 0 flags.
- **Replay**: a second build from the same files is byte-identical (`proof/replay_result.txt`).
- **Grade**: 1,604 of 1,604 items match (`proof/grade_result.json`).
- **Tamper tests**: 112 of 112 caught, each by the item meant to catch it (`proof/tamper_result.json`).
- **Shared end checks**: 11 of 12 (`proof/end_checks_11_of_12.txt`). Check 9 needs the blocked-name list, which is held elsewhere. It has not been run.
- **Editions**: public 64 pages, admin 64 pages, the same lines in both.

## What is counted here and what is carried

- **Counted here**: every number, yes or no, and list of courts, 314 of the key's 317 values. The builder reads none of them from the key.
- **Carried from the key**: the sentences. The grade for wording therefore shows that the words were carried faithfully, not that a second writer reached them. What tests the words against the world is the quotes: every passage in single quotes is looked up in its source while the packet is built, and again by the grader with a different reading of the same file.
- **Three values are carried, not counted**: how many sentences the key's second count checked, two in T17 and one in T20. They are marked in report 01 and in the manifest.

## What these checks do not show

- **Not read**: Spokane's rules (G20); five Whatcom County documents (G01); policies that the rules of Clallam, Island, King, Asotin/Columbia/Garfield and Pierce point to (G27); any rules file from cover to cover (G25). All 27 gaps are on the cover by name.
- **That any court breaks the statewide rule.** The packet sets words beside words. Nobody with authority to decide has been asked.
- **What any court does with a complaint.** No count of complaints or outcomes was found (G06).
- **That a hosted file is the rule in force today** (G21).
- Four rules files are pictures of pages and were read by machine. Each passage from them is marked, and only a few pages were checked by eye (G24).
- No finding names who holds a duty, because the key does not.
- The wording traps are patterns. A tamper test shows a pattern fires on one planted sentence, not on every way of saying it.

## Changes made while building and grading, and why

None changed a number the key expects.

1. One phrase the builder searched for in Kitsap's rules also stands in its rule on custody investigators (page 52). The phrase was made longer so that it finds only the guardian rule (page 76).
2. Several traps fired on the key's own titles and on phrases such as 'best interests' and 'the court's own list'. The patterns were narrowed, and each trap still has a tamper test that fires.
3. One family name on the county's registry is also an everyday word. The names test now looks for it written as a name.
4. Two tamper tests were not caught at first: one named the wrong group of totals, and the check on finding 10's visibility could not fail. Both were fixed and the full run repeated.

## Names rule

- No child, parent, family member, complainant, volunteer or guardian is named, in any edition, in this folder or in `proof/`.
- The saved reading of Whatcom County's registry holds names, phone numbers and e-mail addresses. The builder counts its rows and carries counts and posted fees only. The grader looks for each of those values everywhere and prints "withheld" on a hit. The tamper script plants one of each in a work folder and deletes it.
- Guardians' names stay out until Alexander confirms the named list.

## To run it again

```
K=docs/keys/guardian-ad-litem
L=scripts/lanes/guardian-ad-litem-2026-12
python3 -I $L/build_guardian_ad_litem_bundle.py WA <pinned_root> $K/pinned_inputs_gal_v0_5_sha256.txt export-format/tools <out>/bundle $K/WA_GUARDIAN_AD_LITEM_KEY_v0.5.json
python3 -I $L/render_guardian_ad_litem_readable.py <out>/bundle public.pdf public
python3 -I $L/render_guardian_ad_litem_readable.py <out>/bundle admin.pdf admin
python3 -I $L/grade_guardian_ad_litem_key.py $K/WA_GUARDIAN_AD_LITEM_KEY_v0.5.json <out>/bundle --root <pinned_root> --public public.html --admin admin.html
python3 -I $L/tamper_guardian_ad_litem.py $K/WA_GUARDIAN_AD_LITEM_KEY_v0.5.json <out>/bundle <pinned_root> public.html admin.html <new work dir>
```

`<pinned_root>` holds `foster-care-lane/` and `guardian-ad-litem-lane/` as the pinned list names them. Those files are not in this repository.
Needs python with pypdf, poppler's pdftotext, and node with playwright.

## To undo it

The packet is new files only. Delete this folder, or revert the commit. The key, the shared core and the other packets are untouched, and no bundle has been placed anywhere.

## Who decided what

Alexander said yes to building this packet (project chat, 2027-01-02). Building it as a draft before the remaining reading was the lane's choice, told to Alexander the same day, and is theirs to change.
Other choices that are theirs: both editions carry the same lines; guardianship cases under Title 11 RCW stay out, as they chose on 2026-12-23.
