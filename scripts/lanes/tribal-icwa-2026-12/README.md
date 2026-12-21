# Tribal health and ICWA lane: sealed bundle tools (Washington v2, 2026-12-21)

Builds the Washington tribal health and ICWA packet as one sealed bundle in export format 0.1-DRAFT, in the shape of the
elder-care v24 packet (cover, cited synopsis, one section per finding with the law, public and admin editions).
It is built on the shared tools in `export-format/tools/` (`bundle_core.py`, `check_bundle.py`, `pdf_readable.js`); nothing in them was changed.

The key and its separate recount (`docs/keys/tribal-health-icwa/`, PR 178, merged as e42d925) were on main before any of this code was written.

## Tools

- `build_tribal_icwa_bundle.py <STATE> <pinned inputs dir> <export-format tools dir> <bundle_dir>`: builds from the 22 pinned public files
  (each checked against its sha256). The state is a parameter; only WA has a source table so far.
- `render_tribal_icwa_readable.py <bundle_dir> <out.pdf> public|admin`: the two readable editions (HTML beside the PDF).
- `grade_tribal_icwa_key.py <key.json> <bundle_dir> --inputs <pinned> --public <public.html> --admin <admin.html> [--json out]`:
  grades the bundle and both editions against `WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json`. It shares no code with the builder.
- `tamper_tribal_icwa.py <grader> <key> <bundle_dir> <public.html> <admin.html> <pinned> <work_dir> <results.json>`: alters copies on purpose
  and records whether the item each change is aimed at fails.

The pinned inputs are in the platform archive under `files/tribal-lane/wa-2026-12-v1/inputs/` (placed and read back 2026-12-21, 30 of 30 files).

## Washington v2 result (`proof/`), current

- Seal `f22539a3e58bed44c159e2a4ea08cf4af62b2cdd12b1d7a2f2b3f9c49cf9ce40`; bundle `wa-tribal-health-icwa-2026-12-v2`; builder 0.2.0. Supersedes v1.
- Key grade: 122 of 122 items, with both editions (`proof/wa-v2-key-grade.json`).
- Shared end checks: 11 of 12 (`proof/wa-v2-end-checks.txt`). Check 9 needs the private blocked-names list, which the exports thread holds and runs. Until it is run, the packet is not complete by the format's own end condition.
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

The key lists seven findings; the bundle splits three of them so that each part with a different evidence footing carries its own edition and status
(F02A, F04B, F06A). The manifest's `finding_key_map` says which key finding each one belongs to.

## Decisions carried

- Alexander, 2026-12-21 (card): findings about a tribal government or its 638 program are held until a council-approval route exists.
  No tribe-operated clinic is listed in either edition; the hold is gap G07 and flag `tribal_run_items_held`.
- Public federal and state records only. No tribal-internal data, no Recognition Atlas entry, no tribal website capture.
- No child, parent, family member, reporter, tribal leader or tribal agent is named. DCYF's table of children by tribe is counted (rows, rows of 1 to 3) and never carried.
- When one region's figure for a question is a single case, that question's whole regional row is admin, so the single case can't be worked out from the others.
- No score, rank or rating. DCYF's own 70% grouping is not carried. 2025 results are not compared with earlier reviews (DCYF says they are not comparable).
- The 24-hour tribal contact is labeled DCYF policy everywhere it is printed; it is in neither chapter 13.38 RCW nor 25 CFR part 23.
- 'RCW 13.39.130' is shown as DCYF printed it; the law row quoted is RCW 13.38.130.

## Beyond the key (measured by the builder, disclosed)

- T13: DCYF's Appendix B splits Questions 1 to 9 by program type. Adding CPS and CFWS confirms Question 6 is 38 of 124 (the summary prints 38 of 125),
  and shows Question 7 adds to 63 of 133 against the summary's 63 of 143. Appendix B's own statewide cells disagree with their regions in Questions 4, 5, 7 and 8.
  The key has no item for this; it is printed as a table in report 01 and belongs in key v0.2.
- The six regional reports are narrative and are pinned but not parsed in v1.

## Gaps named in the packet

G01 IHS facility list (ihs.gov sends an incomplete certificate chain; not fetched), G02 HRSA data for urban Indian health programs, G03 AFCARS ICWA data,
G04 court records (never pulled), G05 DCYF's five earlier review reports, G06 the 2026 designated-agent list (56 of 58 pages are images), G07 tribal-run items held by decision.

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

## Not done in v1

- Check 9 (blocked names) has not been run on v2.
- No registry row has been written for this bundle.
- No records request has been drafted or sent. Nothing has been sent anywhere.
- Other states: the builder takes a state code, but only Washington has sources pinned.
