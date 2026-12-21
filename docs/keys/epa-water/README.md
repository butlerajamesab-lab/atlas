# Washington EPA water answer key (v0.1)

Written 2026-12-21, **before any builder code exists** (Alexander's rule: the key comes first).
Lane: EPA water (discharge permits and drinking water). Washington is the proof set; every state
follows with the same extract and recount, which already take the state as an argument.

## Decided

- 2026-12-21 10:06 UTC, Alexander (decision card): the first EPA set leads with water, meaning discharge
  permits and drinking water.
- Lane reading of the tribal lane decision of 2026-12-21 03:27 UTC (his to change): systems and facilities
  EPA marks as tribal are counted and never listed; violation findings on them are admin-only; the
  duty-holder for them is EPA Region 10.
- Lane rules: joins by official ID only (permit number, EPA registry ID, PWSID); no scores or rankings;
  an unknown is never zero; system-side names from an official record are named, people harmed never;
  v24 packet shape; merges wait for his word.

## Files

| File | What it is |
|---|---|
| `WA_EPA_WATER_KEY_v0.1.json` | The key: totals P01-P09 and D01-D09, references R01-R03, findings F01-F08, law, EPA's own definitions, gaps G01-G09, privacy rules, traps X01-X18, cover page, end condition. |
| `extract_state_inputs_v1.py` | Cuts one state's rows out of EPA's two dated bulk zips and writes a manifest with checksums. |
| `epa_water_key_recount_v1.py` | Independent recount from the pinned extracts. Shares no code with any builder. Never reads the clock. |
| `recount_v1_output.json` | Its output on the pinned inputs (every input's bytes and sha256 inside). Two runs were byte-identical. |
| `compare_key_to_recount_v1.py` | Compares the key with the recount, and checks every law quote, EPA definition and reference figure against the pinned files. Result: **111 of 111 items match**. Five altered copies of the key were each caught. |
| `pinned_inputs_sha256.txt` | sha256 of the 22 pinned inputs. |
| `source_zips_sha256.txt` | sha256 of EPA's two bulk zips as downloaded 2026-12-21 (not stored: 362 MB and 558 MB). |

How the key's values were set: typed from the recount's first run and from the Dec 21 first look taken
through a different EPA service, then compared by the script. The key is the agreement to hold the
builder to, not a second measurement.

## How to check

```
python3 -I extract_state_inputs_v1.py WA npdes_downloads.zip SDWA_latest_downloads.zip pinned/WA
python3 -I epa_water_key_recount_v1.py WA pinned/WA 2026-12-20 out.json
python3 -I compare_key_to_recount_v1.py WA_EPA_WATER_KEY_v0.1.json out.json pinned     # needs poppler (pdftotext)
```

The pinned inputs are stored outside git (126 MB unzipped): project files `epa-lane/wa-2026-12-v1/inputs/`
(the violations extract is gzipped there; its sha256 in `pinned_inputs_sha256.txt` is of the unzipped file).
Check them against `pinned_inputs_sha256.txt`.

## Pinned inputs (22)

| Folder | Files | Where from |
|---|---|---|
| `WA/` | Washington rows of ICIS_PERMITS, ICIS_FACILITIES (file dated 2026-12-20); SDWA_PUB_WATER_SYSTEMS, SDWA_VIOLATIONS_ENFORCEMENT, SDWA_SERVICE_AREAS, SDWA_GEOGRAPHIC_AREAS, SDWA_PN_VIOLATION_ASSOC (2026 third quarter); SDWA_REF_CODE_VALUES whole; the extract manifest | echo.epa.gov/files/echodownloads (npdes_downloads.zip, SDWA_latest_downloads.zip) |
| `law/` | 40 CFR 122.46, 122.6, 122.21, 141.203 (eCFR as of 2026-12-17); 33 U.S.C. 1342 and 42 U.S.C. 300g-3 (U.S. Code 2024 edition); WAC 173-220-180 | ecfr.gov, govinfo.gov, app.leg.wa.gov |
| `dict/` | EPA's ICIS-NPDES and SDWA download summaries (field and code definitions) | echo.epa.gov/tools/data-downloads |
| `ref/` | EPA's NPDES Permit Status Reports page and three FY 2025 backlog reports (state-issued, EPA-issued, tribal), based on ICIS data as of 2025-10-01 | www.epa.gov/npdes |

## What the recount found that the key had to record

- **277 of the 436 individual discharge permits in force are administratively continued** (63.5%), 68 of
  them major facilities. 143 are five years or more past their end date; 52 are more than ten.
  A continued permit is in effect and enforceable (40 CFR 122.6, WAC 173-220-180(5)). These are a record
  of how long the terms have stood, not breaches (trap X05).
- **EPA's own published report agrees in size.** As of 2025-10-01 EPA counted 268 of 382 state-issued
  Washington permits backlogged (70.2%). The key keeps the two dates apart (trap X11).
- **Two EPA services gave identical permit figures**, the dated bulk file and the live Envirofacts service.
- **Version 0 is the current permit version.** Taking the highest version number gives 342 (trap X01).
- **The drinking water first look did not carry into the key.** It came from Envirofacts, whose status
  codes are undefined in EPA's pages and whose table holds 48,218 rows for Washington. The dated file holds
  173,188 distinct violations and uses a status field EPA defines. One figure ties the two together:
  Envirofacts' code O (26 violations, 13 systems) equals Addressed plus Unaddressed here.
- **The violation file is not one row per violation.** It repeats a violation once per linked enforcement
  action and holds 7,466 enforcement-only rows (traps X02, X03).
- **8 health-based violations at 8 active systems are Unaddressed, 18 at 5 systems are Addressed.** For 7
  of the 18, every linked formal action is dated before the violation's own period began. The key states
  that as a fact about the record's links and gives no reason (trap X17).
- **8,513 health-based violations on active systems are Archived**, which EPA defines as not Resolved and
  more than five years old. Not the same as resolved (trap X15).
- **Systems under EPA Region 10 primacy: 143, all primacy type Tribal.** 35 Unaddressed health-based
  violations at 16 active systems. Counted, never listed; the finding is admin-only (F08, gap G09).
- **Four WA-numbered individual permits sit in Oregon** in EPA's facility file (trap X12).

## Not checked (named gaps)

Ecology's PARIS (G01); application dates, so timeliness of renewals (G02); whether public notice was
given (G03); Washington Health's Sentry (G05); monitoring reports and enforcement under the permits (G06).
