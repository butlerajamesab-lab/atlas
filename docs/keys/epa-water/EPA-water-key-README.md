# Washington EPA water answer key (v0.6, supersedes v0.5 and earlier)

**Added in v0.6 (2026-12-22).** Permit visits (total P11, finding F10), formal enforcement under the permits (P12, F11)
and complete sanitary surveys (D13, F12), cut by `extract_oversight_inputs_v1.py` from the same two EPA zips. Every v0.5
total is unchanged. A blank in EPA's file is printed as none recorded, never as none done. Inspectors' comments are left
out at the cut, so they are not in any input, key or packet.

**Two wordings corrected in v0.6; no earlier count changes.** (1) EPA's 2026Q3 is a FISCAL quarter, April to June 2026.
Earlier versions printed "2026 third quarter" without saying so. The first counts in the plan of 2026-12-22 measured
surveys back from September 30 and gave 1,053 and 1,980 community systems; from June 30 the counts are 1,191 (three
years) and 2,105 (five years) of 2,309. (2) Version 2 of the packet says EPA's dictionary has no description of
AGENCY_TYPE_CODE. It has one (ST6 State, EP6 U.S. EPA), and it matches the reading used.

**Correction in v0.5 (2026-12-22).** v0.4 found the water systems EPA runs directly by the state EPA lists them as
serving. EPA leaves that field blank on some systems, so they were missed. 50 more systems under Region 10 are tied to
Washington another way: 23 by EPA's own tribe code, whose description names a tribe in Washington (9 active), and 27
only because their ID numbers begin 1053 (2 active). Two of the 9 carry an Unaddressed health-based violation: Fort
Okanogan Interpretive Center and Vosper Place Subdivision. v0.5 shows the 50 in their own labeled group (total D12,
finding F09) and never adds them to the 143. An ID number is a pattern, not an EPA definition, and is labeled so. No
v0.4 total changed. The packet built on v0.4 is short by these systems and is not to be passed on.

**Correction in v0.4 (2026-12-22).** v0.3 required the packet to say that "EPA's record holds no formal action"
on the violations marked Unaddressed. That was too broad. EPA's drinking water file links none, but EPA's separate
federal case file holds formal orders at 5 of the 24 systems named. All 6 system-and-order pairs are dated before the
violations listed began, so no count changed. v0.4 narrows the sentence, lists the orders (total D11) in EPA's own
words, and restates gaps G08 and G09. A packet had already been built on v0.3; it was marked unfinished and is
rebuilt on v0.4.

v0.1 to v0.3 were written 2026-12-21, **before any builder code existed** (Alexander's rule: the key comes first).
v0.4 was committed before the builder was changed to match it.
Lane: EPA water (discharge permits and drinking water). Washington is the proof set; every state
follows with the same extract and recount, which already take the state as an argument.

## Decided

- 2026-12-22 18:05 UTC, Alexander (decision card, this lane): "Yes, all three, Washington first." Inspections,
  enforcement and water system surveys are added, key first; he sees Washington before any other state; inspectors'
  free-text comments stay out.
- 2026-12-21 10:06 UTC, Alexander (decision card): the first EPA set leads with water, meaning discharge
  permits and drinking water.
- 2026-12-21 08:59 UTC, Alexander (project chat): only the Recognition cards wait for tribal council
  approval. "The rest of the tribal stuff should remain public view because it's to help people who are
  in that lane." So v0.2 lists the systems and permits EPA marks as tribal, by ID and name as EPA's file
  prints them. v0.1 had counted them and never listed them; that was this lane's reading of an earlier
  decision and it was wrong against his later words.
- 2026-12-21 09:13 UTC, Alexander (every lane): names a government document prints are not hidden. A water
  system's administrative contact name is carried as EPA's file prints it. E-mail, phone, fax and street
  address are still left out (lane choice, his to change).
- 2026-12-21 09:55 UTC, Alexander (decision card, tribal health lane): list publicly; a finding about a
  tribe's own program comes to him first. So this lane asked him before naming which Region 10 systems
  carry the Unaddressed violations.
- 2026-12-21 11:49 UTC, Alexander (decision card, this lane): "Name them, same as state systems." Key v0.3
  names the 16 systems with their violations.
- 2026-12-22 12:19 UTC, Alexander (decision card, this lane): correct the sentence about formal action,
  "Fix it and show the orders." Key v0.4.
- 2026-12-22 13:02 UTC, the project's coordinator, on this lane's recommendation (not Alexander's words, and his to
  change): the systems EPA does not list under a state get their own labeled group. Key v0.5.
- Lane rules: joins by official ID only (permit number, EPA registry ID, PWSID); no scores or rankings;
  an unknown is never zero; system-side names from an official record are named, people harmed never;
  v24 packet shape; merges wait for his word.

## Files

| File | What it is |
|---|---|
| `WA_EPA_WATER_KEY_v0.5.json` | **The current key.** v0.4 plus total D12, finding F09, gap G12, trap X23 and four more EPA definitions. Its `changes_from_v0.4` section lists every change. Every v0.4 total is unchanged. |
| `extract_unlisted_region_systems_v1.py` | Cuts the EPA-run systems the first cut misses out of the same EPA zips, with the reason each is kept. |
| `WA_EPA_WATER_KEY_v0.4.json` | Superseded, kept unchanged. v0.3 with the correction above: total D11, two more sentences each in F05 and F08, gap G11, traps X20 to X22. Its `changes_from_v0.3` section lists every change. Every v0.3 total is unchanged. |
| `extract_federal_case_inputs_v1.py` | Cuts the federal cases tied by EPA facility ID to the state's water systems out of EPA's case file, and the facility IDs out of EPA's water system search. |
| `WA_EPA_WATER_KEY_v0.3.json` | Superseded, kept unchanged. Everything in v0.2, plus the 16 Region 10 systems with Unaddressed health-based violations and the one with an Addressed violation, each named with its violations by rule and code. Its `changes_from_v0.2` section lists every change. Every v0.2 total is unchanged. |
| `WA_EPA_WATER_KEY_v0.2.json` | Superseded before any builder existed, kept unchanged. Totals P01-P09 and D01-D09, references R01-R03, findings F01-F08, law and EPA's definitions (each with a word-for-word quote and its pinned file), gaps G01-G10, privacy rules, traps X01-X18, cover page, end condition. Its `changes_from_v0.1` section lists every change. Every v0.1 total is unchanged. |
| `WA_EPA_WATER_KEY_v0.2_annex_region10_systems.tsv` | The 143 water systems under EPA Region 10 primacy, as EPA's file names them (ID, name, activity, type, owner type, population estimate). The key holds its sha256. |
| `WA_EPA_WATER_KEY_v0.1.json` | The first key, kept unchanged. Superseded before any builder existed. |
| `extract_state_inputs_v1.py` | Cuts one state's rows out of EPA's two dated bulk zips and writes a manifest with checksums. |
| `epa_water_key_recount_v1.py` | Independent recount from the pinned extracts. Shares no code with any builder. Never reads the clock. |
| `recount_v1_output.json` | Its output on the pinned inputs (every input's bytes and sha256 inside). Two runs were byte-identical. For v0.2 the recount gained four values (the listed permits and systems); the 64 earlier values are unchanged. |
| `compare_key_to_recount_v1.py` | Compares a key with the recount, and checks every law quote, EPA definition and reference figure **the key states** against the pinned files. Result for v0.5: **220 of 220 items match** (v0.4: 196 of 196; v0.3: 170 of 170; v0.2: 129 of 129). Fifteen altered copies of v0.2, eight of v0.3, eight of v0.4 and twelve of v0.5 were each caught. |

### Correction to the checker (2026-12-21, from automated review of pull request 183)

The first checker reported 111 of 111 for v0.1, and two of its checks were weaker than that number said:

1. It looked for law and definition sentences typed into the checker itself, not for what the key says.
   A key that said "50 years" would still have passed.
2. It compared drinking water rule counts without their rule codes. A count moved to another rule
   would still have passed.

Both are fixed: quotes and rule names are now read from the key. Under the fixed checker **v0.1 scores
103 of 109**. The six misses are law and definition entries that paraphrase and offer no exact quote, so
they cannot be checked. v0.2 gives every entry a word-for-word quote. Altered copies now caught include
"5 years" changed to "50", version "0" changed to "99", a rule relabelled with the same count, a listed
permit dropped or renamed, and a row removed from the systems list.
| `pinned_inputs_sha256.txt` | sha256 of the 36 pinned inputs. |
| `source_zips_sha256.txt` | sha256 of EPA's two bulk zips as downloaded 2026-12-21 (not stored: 362 MB and 558 MB). |

How the key's values were set: typed from the recount's first run and from the Dec 21 first look taken
through a different EPA service, then compared by the script. The key is the agreement to hold the
builder to, not a second measurement.

## How to check

```
python3 -I extract_state_inputs_v1.py WA npdes_downloads.zip SDWA_latest_downloads.zip pinned/WA
python3 -I extract_federal_case_inputs_v1.py WA pinned/WA case_downloads.zip SDWA_system_search_download.zip
python3 -I extract_unlisted_region_systems_v1.py WA 10 pinned/WA SDWA_latest_downloads.zip SDWA_system_search_download.zip case_downloads.zip
python3 -I epa_water_key_recount_v1.py WA pinned/WA 2026-12-20 out.json
python3 -I compare_key_to_recount_v1.py WA_EPA_WATER_KEY_v0.5.json out.json pinned     # needs poppler (pdftotext)
```

The pinned inputs are stored outside git (126 MB unzipped): project files `epa-lane/wa-2026-12-v1/inputs/`
(the violations extract is gzipped there; its sha256 in `pinned_inputs_sha256.txt` is of the unzipped file).
Check them against `pinned_inputs_sha256.txt`.

## Pinned inputs (36)

| Folder | Files | Where from |
|---|---|---|
| `WA/` | Washington rows of ICIS_PERMITS, ICIS_FACILITIES (file dated 2026-12-20); SDWA_PUB_WATER_SYSTEMS, SDWA_VIOLATIONS_ENFORCEMENT, SDWA_SERVICE_AREAS, SDWA_GEOGRAPHIC_AREAS, SDWA_PN_VIOLATION_ASSOC (2026 third quarter); SDWA_REF_CODE_VALUES whole; the extract manifest | echo.epa.gov/files/echodownloads (npdes_downloads.zip, SDWA_latest_downloads.zip) |
| `WA/` (v0.4) | SDWA_SYSTEM_SEARCH_IDS (system ID to EPA facility ID, file dated 2026-10-23); CASE_FACILITIES, CASE_ENFORCEMENTS, CASE_MILESTONES, CASE_ENFORCEMENT_TYPE (EPA's federal cases, dated 2026-12-19); their extract manifest | echo.epa.gov/files/echodownloads (SDWA_system_search_download.zip, case_downloads.zip) |
| `WA/` (v0.5) | The `_UNLISTED` files: systems, areas, violations, public-notice links, facility IDs and federal case rows of the 50 systems; SDWA_REF_ANSI_AREAS for Washington; their extract manifest | the same zips |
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
- **Systems under EPA Region 10 primacy: 143, all primacy type Tribal.** EPA's owner type is Native
  American for 108 of them; 35 are private, federal, local or state owned, so the key never calls all 143
  "tribal systems". All 143 are listed in the annex. 35 Unaddressed health-based violations stand at 16
  active systems in EPA's own record, and from v0.3 the 16 are named with their violations (F08, public).
  26 are under the Ground Water Rule (failure to address a deficiency), 5 are lead service line inventory
  violations and 4 are startup-procedure violations under the Revised Total Coliform Rule. None has a
  formal enforcement action linked; 2 have an informal one. EPA's owner type for the 16 is Native American
  for 10, private for 5 and state for 1.
- **29 of those 35 are linked to a public-notice violation in EPA's file.** None of the 26 at state
  systems is. The key states the link and gives no reason.
- **Nine continued permits sit at tribal facility type, all EPA-issued**, end dates from 2014 to 2026. They
  are listed in the key by permit number and name. A continued permit is in effect and enforceable
  (40 CFR 122.6(b)); reissuing these is EPA's duty.
- **One law reading is not pinned.** 42 U.S.C. 300g-3(a)(2) speaks of a period in which "a State" lacks
  primary enforcement responsibility. That EPA acts under that paragraph for systems in Indian country is
  not pinned to an EPA source, so the key quotes the text and asserts nothing more (gap G10).
- **Four WA-numbered individual permits sit in Oregon** in EPA's facility file (trap X12).

## Not checked (named gaps)

Ecology's PARIS (G01); application dates, so timeliness of renewals (G02); whether public notice was
given (G03); Washington Health's Sentry (G05); monitoring reports and enforcement under the permits (G06);
why a violation at a Region 10 system stands Unaddressed, since EPA Region 10's own files were not read (G09);
the Indian country reading of 300g-3 (G10); an EPA-run system in Washington that carries no state, no tribe code
and no 1053 number (G12).

## Version 0.7 (January 2, 2027): two system names left out

Alexander, decision card, 2027-01-02 09:28 UTC: the water packets also leave out every name the Explorer withholds. Two Washington water systems are on that list (WA5318650, WA5319001).
`make_wa_epa_water_key_v0_7.py` writes v0.7 from v0.6: every count is the same, and `[name left out]` stands where those two names stood. The list is pinned as
`us/US_EPA_WATER_annex_system_names_left_out_v0.6.tsv` (kept in `every-state/`). `compare_key_to_recount_v1.py` still belongs with v0.6: the recount prints EPA's names, so it would differ from v0.7 at those two rows only.
Version 0.6, the recount output and the packets already in the private archive still hold both names.

Later on January 2, 2027: version 0.7 is not in use. Alexander (project thread, 2027-01-02 11:04 UTC) wants no name left out of the exported audits, so Washington's packet is again version 3, built and checked with key v0.6.
Version 0.7 and its list stay so names can be obscured later; commit a983f66 holds the scripts that go with them.

## Version 0.8 (January 2, 2027): contact details and inspectors' comments added

In use. Washington's packet is version 5, built and checked with `WA_EPA_WATER_KEY_v0.8.json`, which `every-state/make_us_epa_water_key_v0_9.py` writes from v0.6 with every count kept. It adds
water system contact details, facility street addresses and inspectors' comments on complete surveys. None of Washington's permits is on the list of permits for one home, and none of its comments holds a listed name.
The words behind it, the counts and how to undo it are in `every-state/EPA-every-state-key-README.md`, version 0.9.
