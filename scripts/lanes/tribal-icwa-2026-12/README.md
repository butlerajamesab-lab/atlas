# Tribal health and ICWA lane: sealed bundle tools (Washington v3, 2026-12-21)

Builds the Washington tribal health and ICWA packet as one sealed bundle in export format 0.1-DRAFT, in the shape of the
elder-care v24 packet (cover, cited synopsis, one section per finding with the law, public and admin editions).
It is built on the shared tools in `export-format/tools/` (`bundle_core.py`, `check_bundle.py`, `pdf_readable.js`); nothing in them was changed.

The key and its separate recount (`docs/keys/tribal-health-icwa/`, PR 178, merged as e42d925) were on main before any of this code was written.
Key v0.2 (the IHS facility list) and its own recount were committed (0545253, 9e1ef5a; merged in PR 179 as fd3d25f) before the builder read that list.

## Tools

- `build_tribal_icwa_bundle.py <STATE> <pinned inputs dir> <export-format tools dir> <bundle_dir>`: builds from the 32 pinned public files
  (each checked against its sha256; 22 as before and 10 from the IHS download). Needs poppler and openpyxl. The state is a parameter; only WA has a source table so far.
- `render_tribal_icwa_readable.py <bundle_dir> <out.pdf> public|admin`: the two readable editions (HTML beside the PDF).
- `grade_tribal_icwa_key.py <key.json> <bundle_dir> --inputs <pinned> --public <public.html> --admin <admin.html> [--json out]`:
  grades the bundle and both editions against `WA_TRIBAL_HEALTH_ICWA_KEY_v0.2.json`. It shares no code with the builder, and for the IHS traps it reads the pinned layer itself.
- `tamper_tribal_icwa.py <grader> <key> <bundle_dir> <public.html> <admin.html> <pinned> <work_dir> <results.json>`: alters copies on purpose
  and records whether the item each change is aimed at fails. Tests 23 onward print a row of the pinned IHS layer into a copy, so delete the work directory after the run.

The pinned inputs are in the platform archive under `files/tribal-lane/wa-2026-12-v1/inputs/` (placed and read back 2026-12-21, 30 of 30 files) and
`files/tribal-lane/ihs-2026-12-21/inputs/` (the whole IHS download, 25 files, read back 27 of 27 with its manifest and README; the builder reads 10 of them, laid out as an `ihs/` folder beside the others).

## Washington v3 result (`proof/`), current

v3 adds IHS's own facility list, fetched on Alexander's computer on 2026-12-21 (the cloud proxy rejects www.ihs.gov's certificate chain; certificate checking stayed on).

- Seal `a85bdcd8f50e478291dccf62ff1227e548ed99e1a38d6c650c8f7aae62cfad12`; bundle `wa-tribal-health-icwa-2026-12-v3`; builder 0.3.0. Supersedes v2 (the manifest's `supersedes` is v2's seal).
- Key grade: 172 of 172 items against key v0.2, with both editions (`proof/wa-v3-key-grade.json`). v2 under the same grader and key: 127 of 172; every failed item is about the IHS list, its gaps, the key version or the version replaced (`proof/wa-v2-regrade-with-v3-grader.json`).
- Shared end checks: 11 of 12 in the lane's own run (`proof/wa-v3-end-checks.txt`). Check 9 (blocked names) was then run on v3 by the exports thread, which holds the private list: 0 found, so all 12 pass; both edition HTML files were scanned too, 0 found.
- Replay: a second build from the same inputs is byte-identical in every sealed file, and both edition HTML files are byte-identical.
- Tamper: 39 of 39 altered copies caught, each by the item it was aimed at (`proof/wa-v3-tamper-results.json`): the 22 earlier tests, 16 new ones on the IHS items, and one from code review on PR 182.
- Recounts, run as the packet prints them: `tribal_icwa_key_recount_v1.py` 54 of 54; `tribal_icwa_key_recount_v2_ihs.py` on the 25-file download 48 of 48, its output byte-identical to the committed one.
- 263 records, 11 findings (8 public, 3 admin), 8 gaps, 13 law rows, 32 documents. Public PDF 19 pages, admin PDF 22 pages.

What v3 adds:

- F08 (public): the 7 Washington rows of IHS's list that all three of its operator fields (ITU_CODE, OPERATED_BY, LOCATION_TYPE) mark as run by IHS (3) or by an urban Indian organization (4), each on its IHS facility ID (ASUFAC).
  The list has 68 active Washington rows (55 facility IDs) and no hospital. The 61 rows that any of the three fields marks as tribal are counted and never carried, in either edition.
- F09 (public): those three fields disagree in 56 of 1,150 rows nationwide and 4 of 68 in Washington. Counts only.
- F06 gains IHS's own confirmation that Washington has no hospital on the list. F06A (admin) gains the HCA map labels set beside IHS rows by place name only, labeled as not a join.
- G01 (list not fetched) is closed and shown as closed. New gaps: G08 (no public ASUFAC to CCN or NPI crosswalk) and G09 (no dated release of the live list).
- The live list and IHS's 2023 Excel file are printed as two sets of counts. Nothing is said about a change, transfer or trend between them.
- No contact name, e-mail, phone or fax from the list is read into any record. The grader checks every such value of all 1,150 rows against every bundle file and both editions.

## Washington v2 result, superseded by v3

- Seal `f22539a3e58bed44c159e2a4ea08cf4af62b2cdd12b1d7a2f2b3f9c49cf9ce40`; bundle `wa-tribal-health-icwa-2026-12-v2`; builder 0.2.0 (commit 59fd338). Superseded v1. Nothing in it was wrong; it named the IHS list as missing.
- Key grade: 122 of 122 items, with both editions (`proof/wa-v2-key-grade.json`).
- Shared end checks: 11 of 12 here (`proof/wa-v2-end-checks.txt`); check 9 was then run by the exports thread on 2026-12-21 with 0 names found, so all 12 passed.
- Replay: a second build from the same inputs is byte-identical in every sealed file, and both edition HTML files are byte-identical.
- Tamper: 22 of 22 altered copies caught, each by the item it was aimed at (`proof/wa-v2-tamper-results.json`).
- 254 records, 9 findings (6 public, 3 admin), 7 gaps, 13 law rows, 22 documents. Public PDF 16 pages, admin PDF 19 pages.

## Washington v1, superseded: a defect in its public edition

v1 (builder 0.1.0 at commit fc008f0, seal `2cd8b687809ac933366e8ea3f634d87de5a45078e692ec0d7a62db9447c0a501`) graded 119 of 119 under the grader of that commit,
and it was wrong. Its public edition printed two rows of the "record in numbers" table that carry the figures of admin-only findings: the Lighthouse snapshot counts
(T08, the substance of F05) and the HCA map colour counts (T07, the substance of F06A). The total rows cited only their documents, and the renderer holds a line only when it
cites an admin record, finding or quote. The grader's probes did not look at the totals table, so it passed. Code review on PR 179 found it.

- Fix in the builder: a total drawn from admin-only records cites those records, so the public edition holds the row with them. Nothing else in the record changed.
- Fix in the grader: three new items (admin-drawn totals are in the admin edition only; no admin-only finding's figures in the public edition; the printed grade command carries `--inputs`).
  Under the new grader v1 scores 119 of 122 (`proof/wa-v1-regrade-with-v2-grader.json`), failing exactly those three.
- New tamper test 22 puts the Lighthouse total row back into the public edition; it is caught.
- The second review finding: the grade command printed in both editions left out the required `--inputs` argument. Fixed in the renderer.
- v1's public PDF was shown to Alexander only. It was not registered, not merged and not sent anywhere. v1's proof files are kept as the record of what was claimed.

## What the packet holds, against the key

| Key finding | Bundle finding(s) | Edition |
|---|---|---|
| F01 notice to the tribe (Q19-Q22) | F01 | public |
| F02 qualified expert witness (Q23-Q25; Q26 single case) | F02 public; F02A (Q26, 0 of 1) admin, single_record | both |
| F03 placement preferences (Q27, Q28) | F03 | public |
| F04 DCYF's monitoring record; Q6 and Q14 table mismatches | F04; F04B (the mismatches as their own finding) | public |
| F05 Luminari's own ICWA routing for Washington | F05 | admin, single_record (one read-only snapshot) |
| F06 Washington has no CMS-certified IHS or tribal hospital | F06 public; F06A (HCA map colours read by eye, candidate) admin | both |
| F07 exclusions check | no finding; named as a gap (not built) | both |
| F08 Washington sites in IHS's list run by IHS or an urban Indian organization (key v0.2) | F08 | public |
| F09 where IHS's list disagrees with itself (key v0.2) | F09 | public |

The key lists nine findings; the bundle splits three of them so that each part with a different evidence footing carries its own edition and status
(F02A, F04B, F06A). The manifest's `finding_key_map` says which key finding each one belongs to.

## Decisions carried

- Alexander, 2026-12-21 (card): findings about a tribal government or its 638 program are held until a council-approval route exists.
  No tribe-operated clinic is listed in either edition; the hold is gap G07 and flag `tribal_run_items_held`.
  For IHS's list this is read strictly: a row that any of the three operator fields marks as tribal is counted and never carried. Alexander was told this rule is his to change (2026-12-21).
- No contact name, e-mail, phone or fax from IHS's list is carried anywhere.
- IHS's live list and its 2023 Excel file are two sets of counts; the difference is never described as a change in who runs a site.
- Public federal and state records only. No tribal-internal data, no Recognition Atlas entry, no tribal website capture.
- No child, parent, family member, reporter, tribal leader or tribal agent is named. DCYF's table of children by tribe is counted (rows, rows of 1 to 3) and never carried.
- When one region's figure for a question is a single case, that question's whole regional row is admin, so the single case can't be worked out from the others.
- No score, rank or rating. DCYF's own 70% grouping is not carried. 2025 results are not compared with earlier reviews (DCYF says they are not comparable).
- The 24-hour tribal contact is labeled DCYF policy everywhere it is printed; it is in neither chapter 13.38 RCW nor 25 CFR part 23.
- 'RCW 13.39.130' is shown as DCYF printed it; the law row quoted is RCW 13.38.130.

## Beyond the key (measured by the builder, disclosed)

- T13: DCYF's Appendix B splits Questions 1 to 9 by program type. Adding CPS and CFWS confirms Question 6 is 38 of 124 (the summary prints 38 of 125),
  and shows Question 7 adds to 63 of 133 against the summary's 63 of 143. Appendix B's own statewide cells disagree with their regions in Questions 4, 5, 7 and 8.
  Neither key version has an item for this; it is printed as a table in report 01 and belongs in the next key version.
- The six regional reports are narrative and are pinned but not parsed in v1.

## Gaps named in the packet

G01 (IHS facility list not fetched) is closed in v3 and shown as closed. Named: G02 HRSA data for urban Indian health programs, G03 AFCARS ICWA data,
G04 court records (never pulled), G05 DCYF's five earlier review reports, G06 the 2026 designated-agent list (56 of 58 pages are images), G07 tribal-run items held by decision,
G08 no public crosswalk from the IHS facility ID to a CCN or NPI, G09 no dated release of IHS's live list.

## Grader corrections, disclosed

The grader was written after the key and after the builder's first run. First grade: 113 of 119. The six failures and what changed:

1. Two items (24-hour contact labeled policy): the total row "The phrase '24 hours' in the law texts" did not say policy. **Builder wording fixed**; the row now says the contact is DCYF policy.
2. X09 ('RCW 13.39.130' always shown as DCYF's printing): the F02 statement said "the statute DCYF's guide prints as". **Builder wording fixed**; the statement now says "as printed in DCYF's guide" and names the right section.
3. X03 (no comparison with earlier reviews): the word stem "improv" matched the CMS file's web address ("quality-improvement-and-evaluation-system"). **Grader fixed**: web addresses are set aside before the test. The rule did not change.
4. X04 (public regional rows all there): the row pattern also matched the Appendix B and mismatch tables (35 rows counted, 24 expected). **Grader fixed**: a regional row is six region cells followed by its record codes.
5. Editions (admin holds what public leaves out): the probe '0 of 1' matched '0 of 10', and 'Portland Regional Director' is law text that is rightly public. **Grader fixed**: the probes are a whole single-case cell, the snapshot table's 'Naming Portland' column and an HCA map label.
6. Found by the tamper run: removing the 25 CFR 23.11(a) law row stopped the grader with an error instead of failing the item. **Grader fixed**: a missing law row now fails its items. The test is kept as tamper test 06.

The key was not changed.

7. Found by code review on PR 179 (see "Washington v1, superseded" above): the grader did not test the totals table for admin-only figures, and did not test the printed grade command. **Grader fixed**: three items added.

8. v3, first grade against key v0.2: 166 of 171. The five failures and what changed:
   - X17 (cities): the new admin table printed a separate "place name" column taken from HCA's labels, and the trap test found a city standing outside a map label. **Builder fixed**: the column is gone; the label stands alone.
   - X04 (no single-case cell in public): the pattern matched "56 of 1" inside "56 of 1,150 rows". **Grader fixed**: a cell's second number may not run on into more digits. The rule did not change.
   - X18 (contact values): the list has a contact "name" that is the single word "Information", which matched ordinary text. **Grader fixed**: a contact value is tested when it has two or more words, an @ or a digit.
   - X18 (contact fields in records): the pattern matched the Lighthouse records' "ICWA Contact Points" field. **Grader fixed**: the test is on records drawn from the IHS list.
   - X20 (no change wording): the phrase "nothing here says when a row changed" was only half set aside. **Grader fixed**.
9. Found by running the printed commands: the IHS recount needs the whole 25-file download (it checks every receipt line), not the 10-file `ihs/` folder the builder reads. The editions printed the wrong folder. **Renderer fixed**, and the grader has an item for it (172 items).

10. Found by code review on PR 182: my X04 fix in item 8 went too far. It let any comma after a single-case cell through, so "0 of 1, according to the review" in public prose would have passed. **Grader fixed**: only a comma that runs on into more digits (as in "1,150") is set aside. Tamper test 39 prints exactly that sentence; it is caught. The bundle and both editions are unchanged (same seal).

Key v0.2 was not changed by any of this.

## Not done in v3

- No registry row has been written for this bundle (v2 has none either; one write will mark v2 superseded and v3 current after the read-back and check 9).
- The exclusions check (key F07) is not built; with no ASUFAC to CCN or NPI crosswalk it has no official ID to join on (G08).
- No records request has been drafted or sent. Nothing has been sent anywhere.
- Other states: the builder takes a state code, but only Washington has sources pinned.
