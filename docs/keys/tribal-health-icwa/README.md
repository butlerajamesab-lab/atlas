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
