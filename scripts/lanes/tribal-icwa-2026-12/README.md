# Tribal health and ICWA lane: sealed bundle tools (Washington v6, 2026-12-22)

Builds the Washington tribal health and ICWA packet as one sealed bundle in export format 0.1-DRAFT, in the shape of the
elder-care v24 packet (cover, cited synopsis, one section per finding with the law, public and admin editions).
It is built on the shared tools in `export-format/tools/` (`bundle_core.py`, `check_bundle.py`, `pdf_readable.js`); nothing in them was changed.

The key and its separate recount (`docs/keys/tribal-health-icwa/`, PR 178, merged as e42d925) were on main before any of this code was written.
Key v0.2 (the IHS facility list) and its own recount were committed (0545253, 9e1ef5a; merged in PR 179 as fd3d25f) before the builder read that list.
Key v0.3 (every Washington row of that list is public, with the contact IHS prints) and its recount were committed (5824ae5) before the builder printed a tribally marked row or a contact field.
Key v0.4 (the Washington entries of the superseded 2025 Federal Register list of designated agents) and key v0.5 (the Washington rows of BIA's own current listing),
each with its own recount, were committed (1e6dcd2, a74aab7) before the builder read either list.
Key v0.6 (the Washington entries of the list in force, as read from its page pictures, for the admin edition only) and its own second count were committed (e1f9110)
before the builder, the renderer or the grader changed (65baf68).

## Tools

- `build_tribal_icwa_bundle.py <STATE> <pinned inputs dir> <export-format tools dir> <bundle_dir>`: builds from 53 pinned files
  (each checked against its sha256; 22 as at first, 10 from the IHS download, GPO's PDF of the 2025 notice and its text copy of the 2026 notice, the 15 BIA files with their receipt,
  and the three files of this lane's own reading of the 2026 list, which are not government files and are labeled so).
  All 53 are listed in `docs/keys/tribal-health-icwa/pinned_inputs_packet_v6_sha256.txt`. Needs poppler and openpyxl. The state is a parameter; only WA has a source table so far.
- `render_tribal_icwa_readable.py <bundle_dir> <out.pdf> public|admin`: the two readable editions (HTML beside the PDF).
- `grade_tribal_icwa_key.py <key.json> <bundle_dir> --inputs <pinned> --public <public.html> --admin <admin.html> [--json out] [--show-reading]`:
  grades the bundle and both editions against `WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json`. It shares no code with the builder. For the IHS items it reads the pinned layer itself and compares every listed row with it, field for field;
  for BIA's listing it reads the pinned layer file, the count endpoint, the GeoJSON copy, the companion table and the receipt; for the 2025 list it compares every entry with the key's print and looks the phones and e-mails up in GPO's PDF;
  for the reading of the list in force it compares every record and every printed cell with the pinned reading files, line for line. A failure detail that would print a cell of the reading is withheld,
  because this repository is public and the reading is admin only; `--show-reading` prints it for a private run. The grader does not stop on a bundle that carries no reading: the items fail.
- `tamper_tribal_icwa.py <grader> <key> <bundle_dir> <public.html> <admin.html> <pinned> <work_dir> <results.json>`: alters copies on purpose
  and records whether the item each change is aimed at fails. It runs four tests at a time (`TAMPER_WORKERS` changes that). Some tests print a value of a row outside Washington into a copy, or write a sentence about a named agent,
  which this lane never does, so delete the work directory after the run.
  From test 83 on, some tests print a line of the unchecked reading into the public edition of a copy: one more reason to delete the work directory. No test description or result prints a cell.

The pinned inputs are in the platform archive under `files/tribal-lane/wa-2026-12-v1/inputs/` (placed and read back 2026-12-21, 30 of 30 files) and
`files/tribal-lane/ihs-2026-12-21/inputs/` (the whole IHS download, 25 files, read back 27 of 27 with its manifest and README; the builder reads 10 of them, laid out as an `ihs/` folder beside the others).
The three reading files are in project files under `tribal-lane/fr-2026-10420-reading/` with a receipt, and are pinned as an `fr26reading/` folder. They are not in this repository.

**Replaying a seal from main (measured 2026-12-22, 13:40 UTC).** The shared `export-format/tools/bundle_core.py` changed on main (a7bc54d, the housing lane) after v6 was built, and main keeps the earlier one as `bundle_core_88ff591d.py`.
The manifest records the core's sha256, so the core is part of the seal:

- Built with a tools folder in which `bundle_core.py` is that pinned copy, v6 reproduces its seal (`d4ead8aa...c189`), byte for byte.
- Built with main's new core, v6 differs in one manifest line (`core_sha256`) and so in `SHA256SUMS`, the seal (`194d32fa...bd8f`) and `export_meta.json`. Every other sealed file is byte-identical.
- Main's newer `check_bundle.py` gives the v6 bundle the same result as the one it was checked with (11 of 12 in the lane's own run).

v5 and the versions before it were built on the same pinned core; they were not rebuilt for this note. Nothing in this lane's tools was changed for it.

## Washington v6 result (`proof/`), current

v6 changes one thing: the Washington entries of the Federal Register list of designated agents that is in force (91 FR 30665, effective 2026-05-26) are carried as read from the page pictures,
in the admin edition only. **No person has checked the reading.** Nothing else in the record changed, and the public edition prints none of it.

Why, and who decided (2026-12-22):

- Washington's law sends notice to the agent "as published by the bureau of Indian affairs in the federal register" (RCW 13.38.070). That list prints its entries as pictures of pages, and v5 could only say it was not read.
- 12:35 UTC: the coordinator's call, under Alexander's standing rule for steps that can be undone: read the list in force for the admin edition, key first, and look at every doubtful cell before anything is marked read.
  It is not Alexander's own decision; he was told the same hour and can reverse it. Undoing it is one registry step (v5 back to current); nothing public changed.
- The single-evidence rule (Alexander, 2026-12-19) puts an item that rests on a reading alone behind the admin gate. That is why this is admin only (reason `ocr_only`) and a candidate, not a found fact.

How the entries were read:

- Each PDF page of the notice holds one 300 dpi picture. The table has ruled lines, so the grid of cells is found by counting pixels (`docs/keys/tribal-health-icwa/read_2026_list_grid.py`): 45 entries in the Northwest Region table, 29 with a Washington address.
- Each of the 174 cells (29 entries, 6 cells) was typed by Claude, an AI, looking at the picture, line by line as printed. A machine reading of each cell (RapidOCR, 300 dpi) stands beside it.
  The machine reads the same characters in 133 cells. In the other 41 (tribe 4, agent 15, mailing address 17, e-mail 5, phone 0, fax 0) the picture was looked at again, enlarged, and the typed reading was kept; both readings are printed.
- A second engine could not be installed (its download host is not on the allowed list), so both machine readings come from one engine. No host was asked for.

Result:

- Seal `d4ead8aad59200a3be4e11da9a5eb4218c643a42bc252c53bdbef451c814c189`; bundle `wa-tribal-health-icwa-2026-12-v6`; builder 0.6.0. Supersedes v5 (the manifest's `supersedes` is v5's seal). v5 was not wrong: it said the list in force was not read.
- Key grade: 377 of 377 items against key v0.6, with both editions (`proof/wa-v6-key-grade.json`). v5 under the same grader and key: 328 of 377; every one of the 49 failed items is about the reading, a line about the list in force that key v0.6 reworded,
  the key version, the version replaced, the recount commands or the file lists (`proof/wa-v5-regrade-with-v6-grader.json`).
  Of the 314 items v5 was graded on, 300 stand under the same name and v6 passes each; the other 14 were reworded for key v0.6 (F10's line on the list in force, X01, X06, X11, X12, X17, X26, the file list and the two version lines) and v6 passes the reworded items.
- **What the grade shows, and what it does not.** The key holds counts, positions on the page and one fingerprint of the reading (`326a4718384876aa9f95671f059f74ab2a18cf329c1d138cc78a3c537590cdd4`); it holds no cell, because this repository is public.
  The builder and the grader both take the cells from the same pinned reading file. So the grade shows that the packet carries that file unchanged, prints every cell line for line in the admin edition, and prints none of it in the public edition.
  It does not show that the reading is right. Only a person reading the Federal Register pages can show that.
- Shared end checks: 11 of 12 in the lane's own run (`proof/wa-v6-end-checks.txt`). Check 9 (blocked names) was run by the exports thread, which holds the private list, on 2026-12-22 (13:32 UTC), with the four agent name fields of the three agent streams declared as official system-side name fields: 0 found for any protected person in the sealed bundle and in both edition HTML files; all 12 pass.
- Replay: a second build from the same inputs is byte-identical in every sealed file, and both edition HTML files are byte-identical.
- Tamper: 108 of 108 altered copies caught, each by the item it was aimed at (`proof/wa-v6-tamper-results.json`). 82 tests are carried from v5 (three re-aimed at a reworded item); 26 are new, for the reading.
- Recounts against key v0.6: 54 of 54, 126 of 126, 212 of 212, 53 of 53 as before, and the second count of the list in force 10 of 10 (`tribal_icwa_key_recount_v6_list_in_force.py`: positions, totals, and how a whole-page machine reading stands beside the typed one;
  it reports phone 27, fax 26 and e-mail 24 of 29 the same, and concludes nothing from that).
- 411 records (382 in v5, plus the 29 admin records of the reading), 14 findings (10 public, 4 admin), 11 gaps, 13 law rows, 53 documents. Public PDF 44 pages, admin PDF 58 pages.
- The public edition against v5's: the only lines that differ are the lines about the list in force, the names of the key and the file list, the seal, the counts of lines left out, and the title of the new finding with a note that the part is left out.

What v6 changes:

- F12 (admin, a candidate) is the reading: one small table per entry under its Federal Register page and row, with the typed cell, the machine reading where it differs, and "same" where it does not. Every heading says it was read from the page picture and that no person has checked it.
- An entry is named by its page and its row on the page, an ID system labeled as not official. It is a separate table: no entry is matched by tribe name or address to BIA's listing or to the 2025 list, and nothing is said about whether they agree.
- It is a directory, not a finding about any tribe, tribal program or person, and it has no duty-holder. No entry outside Washington is carried.
- G06 now says the list in force is read, unchecked, for the admin edition only, and that no public statement is made of what it prints. G11 says what is carried and where. F10 and F11 keep their warning: before sending a notice, check the Federal Register page itself.
- A cell's printed lines are kept as lines. In the records they are joined with the mark " ⏎ "; the editions break the line there.

Seen and not acted on:

- The 16 Northwest entries outside Washington, and the other regions of the notice, are not read.
- A person's check of the 174 cells against the five Federal Register pages would let the reading stand as read. It has not been asked of anyone.
- In the second table of the 2025 list the phone and fax columns are still narrow in the PDF.

## Washington v5 result, superseded by v6

v5 changes one thing: the designated ICWA agents are named, from two government sources, each as its source prints it. Nothing else in the record changed.

What turned up on the way, and what was decided (2026-12-21):

- The last designated-agent list the Federal Register printed as text is the 2025 one (90 FR 30950), and it is superseded: 91 FR 30665 "is effective May 26, 2026 and supersedes the list published on July 11, 2025".
  The list in force prints its entries as page images (56 of its 58 pages), and GPO's text copy leaves them out.
- The 2026 notice says BIA keeps the list on bia.gov and updates it every three months. That listing is a public map application. Alexander allowed its two hosts (about 11:58 and 12:00 UTC), and 15 files were saved with a receipt.
- Three rules this lane set for itself, his to strike: the listing and the 2025 list are two tables, never matched row to row; no statement of change between them; nothing says the listing is what the Federal Register list in force prints
  (RCW 13.38.070 points to the Federal Register list). No reading of the 2026 page images is in either edition.

Result:

- Seal `d8332f7242f377eb38b7235c37da7bc6ab4acbd6ba1fc70d72f7fe2b2bdebb0e`; bundle `wa-tribal-health-icwa-2026-12-v5`; builder 0.5.0. Supersedes v4 (the manifest's `supersedes` is v4's seal). v4 was not wrong: it named no agent and said so (gap G11).
- Key grade: 314 of 314 items against key v0.5, with both editions (`proof/wa-v5-key-grade.json`). v4 under the same grader and key: 235 of 314; every one of the 79 failed items is about the two agent tables, the list in force, the gaps that changed,
  the key version, the version replaced or the file lists (`proof/wa-v4-regrade-with-v5-grader.json`).
  Of the 209 items v4 was graded on, 196 stand under the same name and v5 passes each; the other 13 were reworded for key v0.5 (X01, X11, X12, X17, one privacy line, the recount commands and the two version lines) and v5 passes the reworded items.
- BIA's listing: 585 rows, data last edited 2026-10-28 15:53 UTC, read 2026-12-21; 29 rows with a Washington address, 14 fields each, fingerprint `9399637a4c6ea1ab8bcaed98d29fd353c383aa494e8ba68ad46f0f3ad7ac8443`.
  The key holds it (Esri JSON copy), the recount reproduces it (GeoJSON copy and the companion table), the builder states it, and the grader recomputes it from the bundle's records and from the pinned layer file.
- The 2025 list: 45 entries in the Northwest Region table, 29 with a Washington mailing address (8 on page 30965, 21 on page 30966), fingerprint `56c15c424d2942ced11f6b254d0f4110474afb7040170244d3e143b4c6f69a31`.
  The key read GPO's text copy, the recount read GPO's PDF by word positions, the builder reads the text copy by its own column cuts and the PDF's e-mail cells, and the grader looks every phone and e-mail up in the PDF.
  GPO's two copies print one e-mail cell differently (the PDF prints only the first part of the address). Both are shown; neither is called the right one.
- Shared end checks: 11 of 12 in the lane's own run (`proof/wa-v5-end-checks.txt`). Check 9 (blocked names) was run by the exports thread, which holds the private list, on 2026-12-22 (11:44 to 11:46 UTC), with the two agent name fields declared as official system-side name fields (`--system-name-streams`): 0 found for any protected person in the sealed bundle and in both edition HTML files; all 12 pass.
- Replay: a second build from the same inputs is byte-identical in every sealed file, and both edition HTML files are byte-identical.
- Tamper: 82 of 82 altered copies caught, each by the item it was aimed at (`proof/wa-v5-tamper-results.json`). 46 tests are carried from v4 (one re-aimed at a reworded item); 36 are new, for the two agent tables.
- Recounts, run as the packet prints them, against key v0.5: 54 of 54 (22 files), 126 of 126 (IHS download), 212 of 212 (GPO's PDF of the 2025 notice), 53 of 53 (BIA download); each output byte-identical to the committed one.
- 382 records (324 in v4, plus 29 rows of BIA's listing and 29 entries of the 2025 list), 13 findings (10 public, 3 admin), 11 gaps, 13 law rows, 50 documents. Public PDF 44 pages, admin PDF 49 pages.

What v5 changes:

- F11 (public) is BIA's own listing for Washington: 29 rows in three tables (agent and title; mailing address; phones, fax and e-mail), each table under a caption with the date the data was last edited and the date it was read.
  A row stands on BIA's row number only.
- F10 (public) is the Washington part of the 2025 Federal Register list, printed after the listing in two tables. Every row carries its own status cell, "superseded 2026-05-26", and every caption says so.
  The agent cell is printed whole; it is not split into a name and a title.
- Both are directories: neither is a finding about any tribe, tribal program or person, and neither has a duty-holder. An agent, a tribe or an agent's e-mail address stands only inside a row; no sentence is written about one.
- G12 (the listing not fetched) is closed. G06 now says the list in force is not read. G11 now says what is carried instead. G13 is new: BIA publishes no dated release of its listing, so nothing can say when a row changed.
- The cover's decision note adds that he allowed the two sites the listing is read from.

Seen and not acted on:

- Three names that BIA's listing prints as agents are also printed by IHS's list as a clinic contact. Each stands in its own row and the packet does not connect them. Under the link rule a link by name alone would be an admin candidate; none is made here.
- The key's one-sentence `expected_end_condition` was not restated in v0.4 or v0.5 and still reads as in v0.3 (T01 to T17, X01 to X22). The key's items are complete, and the grader checks all of them; the sentence is to be restated in the next key version.
- In the second table of the 2025 list the phone and fax columns are narrow in the PDF and the numbers wrap. Readable; a layout change would not touch the seal.

## Washington v4 result, superseded by v5

v4 changes one thing: every active Washington row of IHS's facility list is carried and printed as IHS prints it, tribally run clinics included, with the contact IHS prints.

Decided by Alexander on 2026-12-21, after v3:

- 08:59 UTC: only the Recognition cards, taken from unrecognized tribes' own home pages, wait for tribal council approval. "The rest of the tribal stuff should remain public view because it's to help people who are in that lane."
- 09:13 UTC, for every lane: "We're not hiding the people's names who are already called out in the government documentation."
- 09:55 UTC (decision card): "List clinics; findings ask first." A finding about a tribe's own program still comes to him first.

Result:

- Seal `92ec34e3a0f600a8926362dfab128ab984d8bdb865d90997e9404cc8a8113998`; bundle `wa-tribal-health-icwa-2026-12-v4`; builder 0.4.0. Supersedes v3 (the manifest's `supersedes` is v3's seal). v3 was not wrong: it held 61 rows and every contact under the earlier decision as this lane read it.
- Key grade: 209 of 209 items against key v0.3, with both editions (`proof/wa-v4-key-grade.json`). v3 under the same grader and key: 161 of 209; every failed item is about the listed rows, the contacts, the two new gaps, the key version or the version replaced (`proof/wa-v3-regrade-with-v4-grader.json`).
- The 68 rows as printed have one fingerprint, `ebd7da490ee61e196d5ee19c5dcfd7bf7998009f9c44ab9586a73d40f9531d31`. The key holds it (from the layer's Esri JSON copy), the recount reproduces it (from the GeoJSON copy), the builder states it, and the grader recomputes it twice: from the bundle's records and from the pinned layer.
- Shared end checks: 11 of 12 in the lane's own run (`proof/wa-v4-end-checks.txt`). Check 9 (blocked names) needs the private list held by the exports thread, which ran it on 2026-12-21 (10:25 UTC): 0 found in the sealed bundle, all 12 pass, and 0 found in both edition HTML files.
- Replay: a second build from the same inputs is byte-identical in every sealed file, and both edition HTML files are byte-identical.
- Tamper: 46 of 46 altered copies caught, each by the item it was aimed at (`proof/wa-v4-tamper-results.json`). 32 tests are carried from v3 (three of them re-aimed at a reworded item); 7 that tested the old hold were replaced by tests of the new rules; 7 are new.
- Recounts, run as the packet prints them: `tribal_icwa_key_recount_v1.py` on the 22 files 54 of 54, output byte-identical to the committed one; `tribal_icwa_key_recount_v3_ihs.py` on the 25-file download 126 of 126, row by row, output byte-identical to the committed one.
- 324 records (263 in v3, plus the 61 rows v3 counted), 11 findings (8 public, 3 admin), 10 gaps, 13 law rows, 32 documents. Public PDF 32 pages, admin PDF 35 pages.

What v4 changes:

- F08 (public) is now the whole directory: 68 rows, 55 facility IDs, 20 fields each, in three tables (who runs each site; where it is and when it is open; how to reach it). "Run by" is what IHS's three operator fields all say: a tribe 57, IHS 3, an urban Indian organization 4, and 4 rows where the fields disagree.
- F09 (public) shows the 4 Washington rows where the fields disagree, with the three fields as IHS prints them. Nothing is corrected.
- Contacts are printed as IHS prints them: 33 rows carry a contact name (28 distinct) and 35 a value in the e-mail field, 5 of which are a phone number. No row or contact of another state is carried.
- The four urban rows belong to two organizations: Seattle Indian Health Board (three clinics) and The Native Project (one).
- A tribe or a tribally run clinic is named only inside the directory tables. No sentence, finding, gap or total names one, and no finding has one as its duty-holder (trap X17). Who runs a site is never stated from anything but the three fields (X22).
- F06A (admin) sets the four HCA labels read as IHS-operated beside every Washington row that carries the label's place name: two stand beside rows IHS's fields mark IHS, two beside rows they mark tribal. It stays a candidate and concludes nothing.
- G07 now says: no finding about a tribal government's own program is made; any such finding goes to Alexander first. New gaps: G10 (officers and board members of the two urban Indian organizations, not pulled) and G11 (no designated ICWA agent listed by name yet).
- The PDF pages: up to v3 the browser shrank every page to about 70% by itself, because one long address was wider than the page. Long addresses can now break across lines, and the page scale is set on purpose at 80%, so the wide tables fit and stay readable. Table rows are kept whole across pages.

## Washington v3 result, superseded by v4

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
| F08 Washington sites in IHS's own facility list: all 68 rows (key v0.3) | F08 | public |
| F09 where IHS's list disagrees with itself, with the 4 Washington rows shown (key v0.3) | F09 | public |

The key lists nine findings; the bundle splits three of them so that each part with a different evidence footing carries its own edition and status
(F02A, F04B, F06A). The manifest's `finding_key_map` says which key finding each one belongs to.

## Decisions carried

- Alexander, 2026-12-21, 03:27 UTC (card): scope approved; findings about a tribal government or its 638 program held. Up to v3 this lane read that strictly and listed no tribally run clinic.
- Alexander, 2026-12-21, 08:59, 09:13 and 09:55 UTC: only the Recognition cards wait for a tribal council; names a government document prints are not hidden; "List clinics; findings ask first."
  From v4 every Washington row of IHS's list is public with its contact. The hold that remains is gap G07 and flag `tribal_program_findings_ask_first`: a finding about a tribe's own program goes to him first.
- Alexander, 2026-12-21, about 11:58 and 12:00 UTC (network cards): www.arcgis.com and services1.arcgis.com allowed, so that BIA's listing of designated agents could be read.
- Two rules this lane had kept on its own were dropped on his words: "no contact from IHS's list is carried" and "leader and agent names are not printed". A name is printed only as a government document prints it.
- IHS's live list and its 2023 Excel file are two sets of counts; the difference is never described as a change in who runs a site.
- Public federal and state records only. No tribal-internal data, no Recognition Atlas entry, no tribal website capture.
- No child, parent, family member or reporter is named. DCYF's table of children by tribe is counted (rows, rows of 1 to 3) and never carried; a tribe's name stands only in a row of IHS's directory, never beside a figure.
- No tribal leader or designated agent is listed by name yet (gap G11); when one is, it will be as the Federal Register prints it.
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
G04 court records (never pulled), G05 DCYF's five earlier review reports, G06 the 2026 designated-agent list (56 of 58 pages are images), G07 no finding about a tribal government's own program without Alexander's word,
G08 no public crosswalk from the IHS facility ID to a CCN or NPI, G09 no dated release of IHS's live list, G10 officers and board members of the two urban Indian organizations, G11 designated ICWA agents by name.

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

11. v4, first grade against key v0.3: 204 of 206, then 208 of 209. The builder was not changed for any of these; the grader was:
   - X01 (table of children by tribe): the old test asked that no tribe name from DCYF's Table 1 stand anywhere, as a stand-in for "no figure by tribe". IHS's directory names tribes, so 21 names matched. **Grader rewritten** to say what the trap means: a name from that table may stand in a row of the IHS directory and nowhere else (no other record, quote, finding, gap, total, entity or line), and no directory row carries a count of children or cases. Tamper test 09 still prints such a name outside the directory and is caught.
   - X18 (contact fields in records): again matched the Lighthouse records' "ICWA Contact Points" field. **Grader fixed**: the test is on records drawn from the IHS list, as in item 8.
   - X01 (no count field on a directory row): the pattern "count" matched the field "County". **Grader fixed**: whole words.
   - The items that tested the old hold (X17 names and cities of tribal rows, X18 no contact anywhere, the listing rule, F09 lists no row, X07 "Puyallup" nowhere, X10 no map label word in public, X11 no e-mail anywhere) were replaced by items for key v0.3, written from the key's reworded traps. Each replaced trap text is kept in the key under `changed_from_v0_2.replaced_text`.

Key v0.3 was not changed by any of this.

12. v5, first grade against key v0.5: 308 of 313, then 314 of 314. The builder was not changed for any of these; the grader was:
   - X11 (records from BIA's files): the test for "a BIA file" matched any ArcGIS address, and IHS's layer is on ArcGIS too. **Grader fixed**: BIA's organization ID, from the key.
   - X11 (an agent named only in a row): three agents' names also stand in IHS's list, as the contact IHS prints for a clinic. **Grader restated**: a name may stand in a row of any of the three directories, and a new item checks that no record, finding or line sets an agent row and an IHS row together.
   - X23 (nothing presented as today's agent): the pattern matched the packet's own sentence "a designated agent is named only as ... prints the name". **Grader fixed**.
   - X29 (nothing compares the two tables): the pattern matched a manifest key about GPO's two copies of the one 2025 notice. **Grader fixed**: keys about the copies are not a comparison of the two tables.
   - The file list `pinned_inputs_packet_v5_sha256.txt`, which the editions name, had not been written yet. **Written**, and the grader checks that it lists exactly the bundle's documents.
13. v5, first tamper run: 3 of the first 60 altered copies were missed, and one new test stopped with a fault of its own.
   - A record of a row outside Washington stopped the grader (it looked the record up in the spine with no fallback). **Grader fixed**: a missing spine row fails the item; the grader goes on.
   - Removing the dates from one table's caption, or "superseded" from another's, was not noticed, because the note under the caption says the same. **Grader fixed**: the caption is the heading itself; a note does not stand in for it.
   - The faulty test looked for a fax number that only the 2025 list prints; there is none (every 2025 fax is also in BIA's listing). **Test fixed**: it takes a phone, fax or e-mail that only the 2025 list prints.
   - A later run missed one more: moving the 2025 list ahead of BIA's listing in report 02 was not noticed, because the order check found both titles in the summary table first. **Grader fixed**: it reads the section headings.
   - The test that prints a phone number of a Northwest entry outside Washington found none, because GPO's PDF prints phone numbers with an en dash. **Test fixed**, and the grader's check now counts either spelling, with or without the space.
   - The tool now runs four tests at a time, goes on past a test that cannot make its change (counted as not caught), and can re-run chosen tests (`TAMPER_ONLY`); a result from a partial run says so.
   The bundle and both editions were not changed by any of this (same seal). Final run: 82 of 82.

Keys v0.4 and v0.5 were not changed by any of this.

14. v6, the earlier grader on the new packet: 297 of 314, as expected (the 17 failed items said the list in force was not read). Two things turned up while the grader was extended:
   - Its failure details printed cells of the reading (names and e-mail addresses), and grade files are committed here, in a public repository. **Grader fixed**: a detail that would print a cell is withheld unless `--show-reading` is given. No grade file with a cell was committed.
   - First run of the extended grader: 376 of 377. One agent cell holds quotation marks, and the renderer sets quoted runs in their own tag, so the cell did not compare equal in the admin edition. **Grader fixed**: that edition is compared without the straight quotation marks. The packet did not change.
   - Two new checks looked at the first record of the reading only. **Grader fixed**: every record.
15. v6, grading v5 under the new grader: the grader stopped with an error on a bundle that has no total for the reading. **Grader fixed**: the items fail and the grader goes on (328 of 377).
   An altered-copy run that was under way was stopped unread, because the grader had changed, and run again from the start: 108 of 108 in one run. The bundle and both editions were not changed by any of this (same seal).

Key v0.6 was not changed by any of this.

## Not done in v6

- No person has checked the reading of the list in force. Until one has, it stays in the admin edition and nothing public says what that list prints.
- The officers and board members of the two urban Indian organizations are not pulled (G10). The Atlas lane's Form 990 pull is the source, joined by EIN; a link from an IHS row to a filing would rest on name and address.
- The labels HCA's map colours as tribe-operated clinics were not read.
- The exclusions check (key F07) is not built; with no ASUFAC to CCN or NPI crosswalk it has no official ID to join on (G08).
- No records request has been drafted or sent. Nothing has been sent anywhere.
- Other states: the builder takes a state code, but only Washington has sources pinned.
