# Pharmacy lane, WA, December 2026 (tools only; data lives in project files pharmacy-lane/wa-2026-12-v1/, -v2/ and -v3/)

The keys are in docs/keys/pharmacy-lane/ and were committed before these tools ran.

| Tool | What it builds | Grade |
|---|---|---|
| run_pharm_tags.mjs | Binds each WA F605/F756/F757/F758 citation (CMS file) to its DSHS state copy by tag, CCN and form date, and reads the text layer. Needs state.mjs from the atlas-2567-verbatim lane (project files). | |
| ocr_run.py | OCRs scanned pages, left column only (rapidocr-onnxruntime, 200 dpi). | |
| assemble_pharm.py | Fills scanned pages with OCR (form header and footer dropped, stops at the next tag), compares the printed scope/severity with CMS, screens for personal names, and writes the SNF HCRIS FY2024 Worksheet A col 7 lines 11 and 49. | PHARMACY_LANE_KEY_v0.1: 9/9 |
| build_prescriber_lane.py | Names WA Part D 2024 prescribers and links them to WA psychiatric hospitals and nursing homes by official ID only (facility enrollment ASSOCIATE ID = reassignment Group PAC ID). The CMS record type is kept: Reassignment = benefits reassigned; Physician Assistant = employment. | PRESCRIBER_LANE_KEY_v0.1: 7/7 |
| build_prescriber_lane_v2.py | Adds address matches (label shared_detail, never identity) and the CMS-flagged Part D by-drug rows for linked prescribers. | PRESCRIBER_LANE_KEY_v0.2: 15/15 |
| build_prescriber_lane_v3.py | Puts each named WA prescriber's own CMS numbers (Opioid_Prscrbr_Rate; opioid claims per opioid beneficiary; antipsychotic 65+ claims per beneficiary) beside the WA median for the same CMS specialty (Prscrbr_Type). No median for a specialty with fewer than 11 prescribers who have a value. Side by side only: no rank, difference, ratio or flag word. Carries the v2 files unchanged. | PRESCRIBER_LANE_KEY_v0.3: 9/9 |
| build_prescriber_payments_v1.py | Joins CMS Open Payments program year 2024 (general, research, ownership) to the named WA Part D prescribers by NPI only, with prescriber lane v3's rate columns beside them. Names only from Part D; no recipient address or free-text context column; a prescriber with no record has 0 records and blank dollars. Output: project files pharmacy-lane/wa-2026-12-v1/industry-payments/. | PRESCRIBER_PAYMENTS_KEY_v0.1: 15/15 |
| build_hospital_drug_citations_v1.py | Every WA hospital citation in CMS's QCOR hospital CMS-2567 file under the drug provisions 42 CFR 482.23(c), 482.25, 485.618(b)(1), 485.635(a)(3)(iv), (a)(3)(v) and (d)(3), with the full statement text. Reads the xlsx with openpyxl; checks each citation's CFR line (or eCFR wording) against its provision; holds a statement that trips the nursing-home name screen. Output: project files pharmacy-lane/wa-2026-12-v1/hospitals/. | HOSPITAL_DRUG_CITATIONS_KEY_v0.1: 17/17 |

Patients are never named or identified. Residents appear only by the report's own labels. Part D counts from 1 to 10 are suppressed by CMS and stay blank, never zero. No scores, ranks or per-day rates.
