# Pharmacy lane, WA, December 2026 (tools only; data lives in project files pharmacy-lane/wa-2026-12-v1/)

The keys are in docs/keys/pharmacy-lane/ and were committed before these tools ran.

| Tool | What it builds | Grade |
|---|---|---|
| run_pharm_tags.mjs | Binds each WA F605/F756/F757/F758 citation (CMS file) to its DSHS state copy by tag, CCN and form date, and reads the text layer. Needs state.mjs from the atlas-2567-verbatim lane (project files). | |
| ocr_run.py | OCRs scanned pages, left column only (rapidocr-onnxruntime, 200 dpi). | |
| assemble_pharm.py | Fills scanned pages with OCR (form header and footer dropped, stops at the next tag), compares the printed scope/severity with CMS, screens for personal names, and writes the SNF HCRIS FY2024 Worksheet A col 7 lines 11 and 49. | PHARMACY_LANE_KEY_v0.1: 9/9 |
| build_prescriber_lane.py | Names WA Part D 2024 prescribers and links them to WA psychiatric hospitals and nursing homes by official ID only (facility enrollment ASSOCIATE ID = reassignment Group PAC ID). The CMS record type is kept: Reassignment = benefits reassigned; Physician Assistant = employment. | PRESCRIBER_LANE_KEY_v0.1: 7/7 |

Patients are never named or identified. Residents appear only by the report's own labels. Part D counts from 1 to 10 are suppressed by CMS and stay blank, never zero. No scores, ranks or per-day rates.
