# Washington tribal health and ICWA answer key (v0.1)

Written 2026-12-21, **before any builder code exists** (Alexander's rule: the key comes first).
Lane: tribal health and ICWA (V-30). Washington is the proof set; every state follows with the same builder.

## Decided

- 2026-12-21 03:27 UTC, Alexander (decision card): scope approved. Findings about a tribal government or
  its 638 program are **held admin-only** until a council-approval route exists. Federal and state
  duty-holders are public.
- Lane rules: joins by official ID only (CCN, NPI, IHS facility ID); people harmed never named; no scores
  or ratings; v24 packet shape; public federal and state records only, never tribal-internal data;
  records requests drafted only; merges wait for his word.

## Files

| File | What it is |
|---|---|
| `WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json` | The key: totals T01-T12, findings F01-F07, law, gaps G01-G07, privacy rules, traps X01-X16, cover page, end condition. Values typed from reading the sources. |
| `tribal_icwa_key_recount_v1.py` | Independent recount from the pinned raw inputs. Shares no code with any builder. |
| `recount_v1_output.json` | Its output on the pinned inputs (every input's bytes and sha256 inside). Two runs were byte-identical. |
| `compare_key_to_recount_v1.py` | Compares the key with the recount, item by item. Result: **54 of 54 items match**. |
| `pinned_inputs_sha256.txt` | sha256 of the 22 pinned inputs. |

## How to check

```
python3 -I tribal_icwa_key_recount_v1.py <pinned_inputs_dir> out.json     # needs poppler (pdftotext, pdfimages, pdfinfo)
python3 -I compare_key_to_recount_v1.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json out.json
```

The pinned inputs are stored outside git (23 MB): project files `tribal-lane/wa-2026-12-v1/inputs/` and the
platform copy recorded in that folder's placement record. Check them against `pinned_inputs_sha256.txt`.

## Pinned inputs (22)

| Folder | Files | Where from |
|---|---|---|
| `dcyf/` | 2025 Statewide + Region 1-6 ICW case review reports, the 2025 addendum, the Reviewer's Guide (revised 2025-03-12), the ICW evaluation (2025-03-06) | www.dcyf.wa.gov (DCYF Indian Child Welfare page) |
| `law/` | RCW 13.38 combined chapter PDF (certified 7/12/2024); RCW Title 13 chapter list (read 2026-12-21); 25 CFR part 23 (eCFR, 2026-12-01); 25 U.S.C. chapter 21 (2023 edition) | lawfilesext.leg.wa.gov, app.leg.wa.gov, ecfr.gov, govinfo/uscode |
| `fr/` | 91 FR 30665 designated agents (PDF + API JSON); 91 FR 4102 tribal entities list; 90 FR 30950 (2025 agents, HTML text) | federalregister.gov, govinfo.gov |
| `cms/` | Hospital General Information (xubh-q36u, 2026-10-26); Provider of Services hospital file Q3 2026 | data.cms.gov |
| `hca/` | WA tribes and tribal clinics map, HCA 82-329 (9/25) | www.hca.wa.gov |
| `lighthouse/` | Read-only snapshot of the ICWA contact points Lighthouse serves, by state, with the SQL (2026-12-21 03:44 UTC) | Lighthouse Supabase |

## What the recount found that the key had to record

- **DCYF's own tables disagree with themselves twice.** Q6: regions add to 38 of 124, statewide printed
  38 of 125. Q14: regions add to 42 of 54, statewide printed 42 of 52. In both, DCYF's printed percentage
  (31%, 78%) follows the regional sum. The key prints DCYF's numbers as printed and names the mismatch
  (trap X15: never silently corrected).
- **DCYF's guide cites "RCW 13.39.130" three times** (Q23, Q24, Q26). Title 13 has no chapter 13.39;
  the qualified expert witness section is RCW 13.38.130 (trap X09).
- **The 24-hour tribal contact is DCYF policy.** Neither RCW 13.38 nor 25 CFR part 23 contains it (X02).
- **RCW 13.38.190 sets a duty to review and monitor but no frequency.** The 2019-2025 gap is a record
  fact, not a missed deadline (X16).
- **Lighthouse serves 0 ICWA contact points for Washington, Oregon or Idaho** under every matching rule
  tried (32, 48 and 106 points nationally), and none names the Portland office that 25 CFR 23.11(b)(11)
  requires. That is a platform correction (F05, admin); adding it live is Alexander's call.
- **Washington has no CMS-certified IHS or tribal hospital** (both CMS files). The 17 vs 18 national
  tribal count is a seam between two files (CCN 372023, POS only), not an error (X05).

## Gaps (must be named in every edition)

G01 IHS facility list not fetched (ihs.gov sends no intermediate certificate) · G02 HRSA urban Indian data ·
G03 AFCARS ICWA data (from 2028-10-01, licensed) · G04 court records (never) · G05 DCYF reviews before 2025 ·
G06 2026 agent list is images (OCR = admin) · G07 tribe-operated clinic findings held by decision.

## Not changed

No live database, no builder, no packet. This folder adds files only.

## Key v0.2 (2026-12-21): the IHS facility list

Written **before any builder code reads the IHS files**. v0.1 stays in place; v0.2 carries its items unchanged (22 groups, checked by `make_key_v0_2.py`) and adds the IHS list.

Alexander, 2026-12-21 05:39 UTC: "Download anything that you need." The files were fetched on his computer with certificate checking on, because the cloud proxy
rejects www.ihs.gov's incomplete certificate chain. 23 files with a receipt; every hash was rechecked after the copy into the project
(project files `tribal-lane/ihs-2026-12-21/`; hashes in `pinned_inputs_ihs_sha256.txt`).

| File | What it is |
|---|---|
| `WA_TRIBAL_HEALTH_ICWA_KEY_v0.2.json` | v0.1 plus totals T14-T17, findings F08 and F09, additions to F06, gaps G08 and G09 (G01 closed), traps X17-X21, two privacy rules. |
| `make_key_v0_2.py` | Writes v0.2 from v0.1 and checks that every other v0.1 item is carried unchanged. The new values are typed in it. |
| `tribal_icwa_key_recount_v2_ihs.py` | Independent recount of the IHS files. It reads the GeoJSON copy of the layer and the Excel file's raw XML. |
| `recount_v2_ihs_output.json` | Its output. Two runs were byte-identical. It holds no tribal-run row and no contact detail. |
| `compare_key_to_recount_v2_ihs.py` | Key against recount: **48 of 48 items match**. `compare_key_to_recount_v1.py` on the v0.2 key: 54 of 54 still match. |

What the IHS files show (each a key item):

- IHS's "Find Health Care" page holds no data. It embeds an ArcGIS app owned by `basemaps_IHS`, which reads one facility layer in the same ArcGIS organization. The chain page, app, web map, layer is checked from the saved files (T17).
- The layer: 1,150 active rows, 1,076 distinct facility IDs (ASUFAC), last edited 2026-12-18 (T14). Washington: 68 rows, 55 distinct IDs, no hospital (T15), which agrees with F06.
- A Washington row is listed only when three fields (ITU code, operated by, governance type) all say IHS or all say Urban: 3 IHS rows and 4 urban rows (F08).
  The 61 rows that any of those fields marks as tribal are counted and never listed (Alexander's decision of 2026-12-21).
- IHS's list disagrees with itself on who runs a site in 56 rows nationally and 4 in Washington (F09, counts only).
- The 2023 Excel file has 1,008 rows and 54 Washington rows (T16). The two files are printed as two sets of counts, never as a change in who runs a facility (X20).
- New gaps: no public crosswalk from ASUFAC to CCN or NPI (G08); no dated release of the live list (G09).
- The layer carries a contact name on 313 rows. No contact detail is carried anywhere (X18).

```
python3 -I tribal_icwa_key_recount_v2_ihs.py <ihs_inputs_dir> out.json
python3 -I compare_key_to_recount_v2_ihs.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.2.json out.json
```

Amended the same day, before any builder used v0.2: trap X19 (no join by name or address) contradicted the admin note on F06, which sets the HCA map labels
beside IHS rows by place name. X19 now allows that one comparison in the admin edition only, labeled name only (admin reason `name_only`), and the F06 note says it is not a join.

## Key v0.3 (2026-12-21): every Washington row of IHS's list is public

Written **before any builder code prints a tribally marked row or a contact field**. v0.2 stays in place; v0.3 carries its items unchanged
(51 groups, checked by `make_key_v0_3.py`) and makes one change.

Decided by Alexander on 2026-12-21:

- 08:59 UTC (project chat): only the Recognition cards, taken from unrecognized tribes' own home pages, wait for tribal council approval.
  "The rest of the tribal stuff should remain public view because it's to help people who are in that lane."
- 09:13 UTC (applies to every lane): "We're not hiding the people's names who are already called out in the government documentation."
- 09:55 UTC (decision card): "List clinics; findings ask first." All 68 rows are listed publicly, tribal clinics included.
  A finding about a tribe's own program still comes to him first.

| File | What it is |
|---|---|
| `WA_TRIBAL_HEALTH_ICWA_KEY_v0.3.json` | v0.2 with T15, F06 (admin note), F08, F09, G07, privacy rules 4, 6, 7 and traps X11, X17, X18, X21 changed; G10, G11 and X22 new. Every replaced text is kept under `changed_from_v0_2.replaced_text`. |
| `make_key_v0_3.py` | Writes v0.3 from v0.2 and the layer's Esri JSON copy, and checks that every other v0.2 item is carried unchanged. |
| `tribal_icwa_key_recount_v3_ihs.py` | Independent recount. It reads the GeoJSON copy with its own code and lists the 68 Washington rows as IHS prints them. |
| `recount_v3_ihs_output.json` | Its output. Two runs were byte-identical. |
| `compare_key_to_recount_v3_ihs.py` | Key against recount, row by row: **126 of 126 items match**. `compare_key_to_recount_v1.py` on the v0.3 key: 54 of 54 still match. |

What v0.3 sets:

- All 68 active Washington rows are listed in the public edition (55 distinct facility IDs). "Run by" is what IHS's three operator fields all say:
  IHS 3, tribal 57, urban 4, and 4 rows where the fields disagree, which print all three (F08, F09).
- 20 fields are printed for each row, as IHS prints them. Only outer spaces and line breaks inside a value are removed; spelling is untouched.
  The 68 rows have one fingerprint (sha256) that the builder's output must equal.
- Contacts are printed as IHS prints them: 33 rows carry a contact name (28 distinct), 35 carry a value in the e-mail field, 5 of which are a phone number.
- The four urban rows belong to two organizations: Seattle Indian Health Board (three clinics) and The Native Project (one).
- The list is a directory. It is not a finding about any tribe, tribal program or clinic (X17). An operator is never stated from anything but the
  three fields (X22).
- Still admin: the HCA map colours read by eye, set beside IHS rows by place name only (F06 admin part).
- New gaps: officers and board members of the two urban Indian organizations are not pulled yet (G10); no designated ICWA agent is listed by name
  yet (G11). Both are named in government documents and belong in a later version.

```
python3 -I tribal_icwa_key_recount_v3_ihs.py <ihs_download_dir> out.json
python3 -I compare_key_to_recount_v3_ihs.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.3.json out.json
```

`<ihs_download_dir>` is the whole IHS download (the 25 files of `pinned_inputs_ihs_sha256.txt`).

## Key v0.4 (2026-12-21): Washington entries of BIA's 2025 list of designated tribal agents

Written **before any builder code reads the list**. v0.3 stays in place; v0.4 carries its items unchanged (checked by `make_key_v0_4.py`) and makes one addition.

What reading the two notices showed, before anything was written:

- The list printed as text is the **2025** one (90 FR 30950, July 11, 2025). It is **no longer in force**: 91 FR 30665 says "The notice is effective May 26, 2026 and supersedes the list published on July 11, 2025."
- The list in force prints its entries as page images (56 of 58 PDF pages), and GPO's text copy of it omits them. Nothing in it is read here.
- BIA also keeps its own listing ("Find Agent" on bia.gov), which the 2026 notice says is updated every three months. It is a map application whose host this workspace cannot reach. Not fetched (G12).

So v0.4 carries the 2025 entries as a labeled, superseded directory. Nothing in it says who a tribe's designated agent is today.

| File | What it is |
|---|---|
| `WA_TRIBAL_HEALTH_ICWA_KEY_v0.4.json` | v0.3 with T18 (the 29 Washington entries, each cell as printed), F10 (public, a directory), G12 and traps X23 to X27 new; T09 (two lines added), G06, G11, privacy rule 4 and X11 reworded. Every replaced text is kept under `changed_from_v0_3.replaced_text`. |
| `make_key_v0_4.py` | Writes v0.4 from v0.3 and GPO's text copy of the notice (`fr_2025-13018.htm`, read by fixed column positions), and checks that every other v0.3 item is carried unchanged. |
| `tribal_icwa_key_recount_v4_agents.py` | Second reading, with its own code: GPO's PDF of the same notice, read by word positions on the page. |
| `recount_v4_agents_output.json` | Its output. Two runs were byte-identical. |
| `compare_key_to_recount_v4_agents.py` | Key against recount, cell by cell: **212 of 212 items match**. On the v0.4 key, `compare_key_to_recount_v1.py` still gives 54 of 54 and `compare_key_to_recount_v3_ihs.py` 126 of 126. |

What v0.4 sets:

- The Northwest Region table has 45 entries. 29 have a printed mailing address in Washington (8 on page 30965, 21 on page 30966); that is the only test for a Washington entry.
- Six cells are printed for each entry, as the Federal Register prints them: tribe, ICWA agent, mailing address, phone, fax, e-mail. The agent cell is printed whole; this lane does not split it into a name and a title. 3 entries print no fax number.
- The print rule is written out in T18: wrapped lines are joined, the dot leader and the cell's closing period are dropped, spelling is untouched. The 29 entries have one fingerprint (sha256) that the builder's output must equal.
- In the saved text copy, 19 of the 29 e-mail addresses stand in the page's own encoded form and 1 inside broken link markup. They are decoded by the page's own rule and compared with the PDF.
- **What the recount found:** GPO's two copies agree on 173 of 174 cells. For one entry the PDF prints only the first part of the e-mail address (`stephanie_`), and the text copy carries the whole address. The key records both (`copies_differ`), the packet must show both, and neither is called right (X27).
- The list has no ID. No entry is matched by tribe name or address to any other record (X25).
- No entry may be presented as a current agent, or printed without the statement that the list was superseded on 2026-05-26 (X23). No reading of the 2026 page images, by eye or by OCR, may appear in a public edition (X26).

```
python3 -I tribal_icwa_key_recount_v4_agents.py <2025-13018.pdf> > out.json      # needs poppler (pdftotext)
python3 -I compare_key_to_recount_v4_agents.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.4.json out.json
```

`<2025-13018.pdf>` is GPO's PDF, sha256 `2d22d1b84d0517376ab1440358e6e2d7642deca1940cb7eb0ee4d97cc1b64bb7`, kept in project files under `tribal-lane/fr-2025-13018-pdf/inputs/` with a receipt.

## Key v0.5 (2026-12-21): Washington rows of BIA's own current listing of designated ICWA agents

Written **before any builder code reads the listing**. v0.4 stays in place; v0.5 carries its items unchanged (checked by `make_key_v0_5.py`) and makes one addition.

Alexander allowed the two hosts on 2026-12-21, and the listing was fetched the same hour: 15 public files with a receipt
(`pinned_inputs_bia_agents_sha256.txt`; kept in project files under `tribal-lane/bia-icwa-agents-2026-12-21/`).
The chain from bia.gov's "Find Agent" link to the layer is read from the saved files and checked by both scripts.

| File | What it is |
|---|---|
| `WA_TRIBAL_HEALTH_ICWA_KEY_v0.5.json` | v0.4 with T19 (the 29 Washington rows, each field as BIA prints it), F11 (public, a directory), G13 and traps X28 to X30 new; G12 closed; G11, privacy rule 4 and X25 reworded. Every replaced text is kept under `changed_from_v0_4.replaced_text`. |
| `make_key_v0_5.py` | Writes v0.5 from v0.4 and the layer's Esri JSON copy, and checks that every other v0.4 item is carried unchanged. |
| `tribal_icwa_key_recount_v5_bia_agents.py` | Second reading, with its own code: the GeoJSON copy of the layer and BIA's companion table. |
| `recount_v5_bia_agents_output.json` | Its output. Two runs were byte-identical. |
| `compare_key_to_recount_v5_bia_agents.py` | Key against recount, row by row: **53 of 53 items match**. On the v0.5 key the earlier compares still give 54 of 54, 126 of 126 and 212 of 212. |

What v0.5 sets:

- The listing has 585 rows, data last edited 2026-10-28 15:53 UTC. 29 rows have a Washington address state; BIA's own State_Full field says Washington on the same 29 rows and no other.
- 14 fields are printed for each row, as BIA prints them: tribe name, agent, title, two phones, fax, two e-mail addresses, the address fields and the affiliation field. All 29 rows carry an agent, a title, a first phone and a first e-mail; 26 carry a fax.
- BIA's companion table holds the same 29 rows, field for field.
- It is a live view edited in place, with no dated release (G13). Every row must be printed with the last-edit date and the date it was read (X28).
- Washington's law sends notice to the agent "as published by the bureau of Indian affairs in the federal register" (RCW 13.38.070). The Federal Register list in force is page images and is not read, so nothing may say the listing and that list agree (G11, X28).
- The listing and the 2025 list are two tables. They are not matched row to row, and no change between them is stated (X25, X29, G13).

```
python3 -I tribal_icwa_key_recount_v5_bia_agents.py <bia_download_dir> > out.json
python3 -I compare_key_to_recount_v5_bia_agents.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.5.json out.json
```

## The file list of packet v5 (2026-12-22)

`pinned_inputs_packet_v5_sha256.txt` lists the 50 files packet v5 reads, with the path each has under the pinned inputs folder: the 22 of `pinned_inputs_sha256.txt`,
10 of the 25 of `pinned_inputs_ihs_sha256.txt`, GPO's PDF of the 2025 notice and its text copy of the 2026 notice, and the 15 BIA files with their receipt (stored as `bia/bia_agents_RECEIPT.tsv`,
because the IHS download has a `RECEIPT.tsv` of its own). The grader checks that the list names exactly the documents of the bundle.

Not restated in v0.4 or v0.5: the key's one-sentence `expected_end_condition` still reads as in v0.3 (T01 to T17, X01 to X22). The items themselves are complete, and the grader checks every one of them. To be restated in the next key version.

## Key v0.6 (2026-12-22): Washington entries of the list in force, read from its page pictures (admin only)

Written **before any builder code reads the reading**. v0.5 stays in place; v0.6 carries its items unchanged (checked by `make_key_v0_6.py`) and makes one addition.

The designated-agent list in force is 91 FR 30665 (effective 2026-05-26). The Federal Register prints its tables as page pictures, and GPO's text copy leaves them out,
so there is no text to read. What v0.6 adds is a **reading of the pictures**: the 29 Washington entries of the Northwest Region table, typed by Claude (an AI) line by line
while looking at the pictures, and laid cell by cell against a machine reading. **No person has checked it.** It goes into the admin edition only.

Decided 2026-12-22 12:35 UTC by the coordinator under Alexander's rule for reversible steps; Alexander was told at 12:37 UTC and can reverse it.

**This repository is public, so the cells are not here.** The key holds counts, each row's place on the page (pixel boxes) and a fingerprint of the reading.
The three reading files are kept in the project with the pinned inputs (`tribal-lane/fr-2026-10420-reading/`), named with their sha256 in `pinned_inputs_packet_v6_sha256.txt`.

| File | What it is |
|---|---|
| `WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json` | v0.5 with T20 (the reading's counts, positions, how each cell was read, fingerprint), F12 (admin, a directory) and traps X31 to X34 new; F10 line 2, F11 line 3, G06, G11, privacy rule 4 and X25 reworded; the one-sentence end condition restated. Every replaced text is kept under `changed_from_v0_5.replaced_text`. |
| `make_key_v0_6.py` | Writes v0.6 from v0.5, the PDF and the two reading files. It recomputes the table grid from the PDF's own pictures, checks the reading against it, and checks that every other v0.5 item is carried unchanged. Two runs were byte-identical. |
| `read_2026_list_grid.py` | Finds the ruled grid of the table by counting black pixels. It reads no letters. |
| `read_2026_list_machine.py` | Makes the two machine readings (cell by cell at 300 dpi; whole pages at 200 dpi). Needs `rapidocr-onnxruntime` 1.2.3. A second run of the cell reading gave the same text in all 50 table rows. |
| `tribal_icwa_key_recount_v6_list_in_force.py` | Second count, by other means: the whole-page machine reading, no grid, no typing. |
| `recount_v6_list_in_force_output.json` | Its output: counts and positions only. |
| `compare_key_to_recount_v6_list_in_force.py` | Key against the second count: **10 of 10 items match**. On the v0.6 key the earlier compares still give 54 of 54, 126 of 126, 212 of 212 and 53 of 53. |
| `pinned_inputs_packet_v6_sha256.txt` | The 53 files packet v6 reads: the 50 of packet v5 and the three reading files. |

What v0.6 sets:

- Each PDF page holds one embedded picture (300 dpi, one bit a pixel). The Northwest Region table is on PDF pages 33 to 37 (Federal Register pages 30697 to 30701): a header row and 45 entries. 29 entries have a Washington address (3, 4, 7, 10 and 5 a page). 3 of them print no fax number.
- 174 cells were typed. The machine's cell reading has the same characters in 133. The other 41 (4 tribe, 15 agent, 17 address, 5 e-mail; no phone, no fax) were looked at again, enlarged, and the typed reading was kept in all 41. The packet must show both readings for those 41 (X32).
- Each cell is kept as its printed lines. Lines are never joined.
- The reading is a third, separate table. No entry is matched by tribe name or address to BIA's listing or the 2025 list, and nothing says they agree, differ or changed (X25, X33).
- Nothing of the reading may appear in a public edition (X26, kept from v0.4).

What the checks can and cannot show:

- The second count agrees on how many Washington entries there are, where they sit and how many print no fax. It does not check one letter of the typed reading.
- Its report (not a pass mark): of 29 entries, the whole-page machine reading has the same phone digits as the typed reading in 27, the same fax digits in 26 and the same e-mail in 24. A difference is a reading fault of one of the two; the script cannot say which.
- Both machine readings come from the same engine. A second engine could not be installed in the workspace (its download host is not allowed).
- The key and the builder take the cells from the same reading file. So the grader can prove that the packet carries the reading unchanged. It cannot prove the reading is right. Only a person reading the Federal Register pages can.

```
python3 -I read_2026_list_machine.py cells <fr_2026-10420.pdf> <work dir> cells.json      # needs rapidocr-onnxruntime
python3 -I read_2026_list_machine.py pages <fr_2026-10420.pdf> <work dir> pages.json
python3 -I make_key_v0_6.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.5.json <fr_2026-10420.pdf> <work dir> <reading_by_claude.json> cells.json WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json
python3 -I tribal_icwa_key_recount_v6_list_in_force.py pages.json <reading_by_claude.json> out.json
python3 -I compare_key_to_recount_v6_list_in_force.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json out.json
```
