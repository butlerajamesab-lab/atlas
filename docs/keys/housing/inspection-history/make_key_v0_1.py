import json
r = json.load(open('recount_v1_output.json'))
K = {"key_id": "export.key.us-housing-inspection-history-2026-12", "key_version": "0.1", "written": "2026-12-23",
 "status": "DRAFT. Not frozen. No builder code exists. Building waits for Alexander's word.", "written_before_run": True,
 "question": "How did the inspection score HUD published for the same property change over its last three inspections, and which properties had two scores under 60 in a row?",
 "why": "The current packets hold one score per property (HUD User file of April 8, 2026), so a second low score in a row cannot be shown. HUD's December 1, 2026 file prints up to three inspections per property.",
 "sources": {
  "excel": {"url": "https://www.hud.gov/sites/default/files/Housing/documents/MF-Inspection-Report.xls", "sha256": "4f218ef53d199cd76b03fa5448df612d3d38661631349af2e32396595ea2e4be", "bytes": 8365568, "page": "https://www.hud.gov/stat/mfh/inspection-scores"},
  "pdf": {"url": "https://www.hud.gov/sites/default/files/Housing/documents/MF-Inspection-Report.pdf", "sha256": "b75fb8090c287074b23ed0b8952031ed133ee83f339d6c76e35b420576b695c3", "bytes": 17881920},
  "letters": "77 FR 47708 (August 9, 2012), https://www.govinfo.gov/content/pkg/FR-2012-08-09/pdf/2012-19335.pdf",
  "rule": "24 CFR 5.711(i), saved copy ecfr_24cfr5.711_2026-12-01.xml"},
 "join": "HUD's own REMS property ID, exact. An official ID match, no address or name used.",
 "rules": {
  "R1_order": "Inspections are ordered by the date HUD prints, not by column: nine rows of the Excel edition are not newest first.",
  "R2_date": "HUD's column says Release Date. It equals the inspection date in the April file on nearly every shared inspection. The packet prints HUD's column name and says this.",
  "R3_editions": "HUD's Excel and PDF of the same day do not list the same properties. Each lists about 760 the other lacks. A property in either is carried, naming the edition. Where the two print different inspections for one property, both are shown and the property is in no count.",
  "R4_no_score": "An inspection ID with no score or no date is counted as such, never as a score of 0.",
  "R5_letters": "On older inspections HUD adds a letter and an asterisk: a, no health and safety deficiency; b, non-life-threatening only; c, at least one life-threatening deficiency; asterisk, at least one inoperable or missing smoke detector. Scores without a letter say nothing about health and safety: not known, never none.",
  "R6_scheme": "Two scores in a row can come from two inspection standards (UPCS with letters, NSPIRE without). The scheme of each is shown beside the pair.",
  "R7_rule": "24 CFR 5.711(i): two successive scores under 60 MAY be referred to HUD's Enforcement Center; 30 or less SHALL be referred. The file does not say whether any referral happened: not known. No property is said to have broken a rule.",
  "R8_old": "Some latest scores are many years old. The date stands beside every score, and counts of two in a row are given by year of the latest.",
  "R9_no_rank": "HUD's published score. No sorting, ranking, coloring, average or trend line by us.",
  "R10_april": "The April score stays in the record. A newer score is added beside it. A property missing from both December editions keeps its April score, marked not listed in December."},
 "must_not_appear": ["a score of 0 for a missing score", "an unlettered score described as free of hazards", "a referral, penalty or violation inferred from a score", "any property tied by name or address", "public housing in these counts: this file is multifamily only"],
 "gaps": ["Public housing: no file with past inspections is held. HUD User lists public housing score files for 2011, 2015, 2016, 2018, 2019, 2020, 2021 and August 2025, but its site answers scripted downloads with a browser check.", "Multifamily inspections older than the last three: the same HUD User years.", "Whether HUD referred any property to its Enforcement Center."],
 "expected": {k: v for k, v in r.items() if k != 'different'}, "editions_different": r['different'],
 "checks": {"recount": "recount_v1.py reads the Excel and the PDF edition separately; 25,972 of the 25,980 properties in both agree on every scored, dated inspection.", "still_needed_before_build": "a second recount written separately, and per-state totals restated for each slice."}}
json.dump(K, open('US_HOUSING_INSPECTION_HISTORY_KEY_v0.1.json', 'w'), indent=1)
