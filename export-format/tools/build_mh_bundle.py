#!/usr/bin/env python3
"""Mental health facilities bundle, WA with national counts beside it (CMS Q3 2026 files).

Domain plug-in on bundle_core.py. Written after the answer key
(WA_MENTAL_HEALTH_BUNDLE_KEY_v0.1.json, committed first) and without reading it.
v2 (0.2.0): written after key v0.2 was committed (atlas b65f376). Adds the other IPF measures
already held, WA hours beside the state totals, hospital cost-report pharmacy lines (the
mental-health side of the shared pharmacy lane), five law sections and six gaps. The national
'most states' organization list of v1 is replaced by the WA owner organizations in name
order: a list cut at the top 10 by count is a ranking.
v3 (0.3.0): written after key v0.3 was committed (atlas f996eda, grader fix c6832f0). Scope decided
by Alexander on 2026-12-18 (card 'Build it with all of them'): every facility list that can be
reached, jails included, each labeled by its source. Adds the WA general hospitals with
psychiatric unit beds, QCOR CMS-2567 citations (the inspectors' words for the restraint,
pharmacy and drug-administration tags at the psychiatric hospitals; whole-hospital counts at
general hospitals), SAMHSA FindTreatment records (self-reported), WA DOH open-data credential
counts (partial, no names), and DSHS Trueblood totals for people held in jail awaiting
competency services (person-days, never people; no case detail).
v4 (0.4.0): written after key v0.4 was committed (atlas a7c1783), on Alexander's card of 2026-12-18
06:37 UTC ('Build v4, no per-day ratio'), to close the gaps found against the Domain 2 brief. Adds the
label facility_self_reported_unverified on every CMS psychiatric quality record, four limits printed
inside the quality section (chemical restraint and polypharmacy not measured, ward drugs inside the
daily rate, no report is not evidence), Disability Rights Washington report records (no report text;
one title that names a person is held), and counts for CMS drug flags, Part D by drug, NPPES
specialties, address matches and official-ID links. Named prescriber rows stay in the pharmacy lane
(prescriber lane v2); the bundle carries counts only, because frozen keys v0.2 and v0.3 bar prescriber
rows here. No drug cost per patient-day is computed.
v5 (0.5.0): written after key v0.5 was committed (atlas 5296452, T53 restated 9443d09), on Alexander's words of 2026-12-18 19:07 UTC:
'All prescribers need to be in the bundle.' Every WA prescriber with Medicare Part D claims in 2024 is
carried as a record, exactly as the pharmacy lane published the row (prescriber lane v1 and v2 files,
byte-identical), with the official-ID links, the address links (shared_detail) and the CMS-flagged Part D
by-drug rows for linked prescribers. Names come from CMS Part D and NPPES as published. Owner files are not
joined to prescribers, by name or by ID, and no prescriber is described as an owner. Nothing else changes.
v6 (0.6.0): written after key v0.6 was committed (atlas dbb408a), on Alexander's words of 2026-12-18 19:40 UTC: the
owners are to be named ('The owners are the ones who are condoning this activity'), with linkage known for sure
(19:39 UTC). Adds the individuals in the CMS owner file for the active WA psychiatric hospitals, named as CMS lists
them (role, association date, city and state; no street address or ZIP); links an owner-file individual to a WA
Part D prescriber only by official ID (owner PAC ID = PECOS_ASCT_CNTL_ID in the Medicare FFS Public Provider
Enrollment file, whose row gives the NPI); and keeps exact-name matches with no ID bridge as same-name leads labeled
shared_detail_not_identity. An exact-name match whose owner PAC ID leads to another NPI is ruled out and only counted.
v7 (0.7.0): written after key v0.8 was committed (atlas e0e9ada), on Alexander's card choice of 2026-12-19 09:24 UTC,
'Clean slice first'. The records are v6's, unchanged. Adds the explorer files of the Prism cross-vector explorer plan
(his yes 09:23 UTC) from the shared module export-format/tools/slice_parts.py, the same code as the WA elder-care
slice: data/slim_index.json, data/spine.json (ownership spine: owner rows keyed by ASSOCIATE ID - OWNER; same-name
prescriber leads keyed by NPI, admin) and data/records_spine.json; visibility on findings and quotes; total T60 and
one gap (owner rows for the 24 general hospitals with psychiatric unit beds are not carried).
v8 (0.8.0): written after key v0.9 was committed (atlas 8783214). One change: data/slim_index.json declares
facility_entity_ids, the exact 33 CCNs that facility_total (T29) counts (the 9 active psychiatric hospitals and the 24
general hospitals with psychiatric unit beds). Found in the Prism lane's review: the slim index lists 2,790 CCNs
nationwide, so a viewer could not tell which ones make up the 33. Records, findings, quotes and spine are v7's.
v9 (0.9.0): written after key v0.10 was committed (atlas 06badfb, b416797), on Alexander's adoption of the exclusions
spine (Prism S-8) on 2026-12-19 at 09:20 UTC and his "Lets move" at 22:04 UTC. One change: the exclusions spine. The
rows of the HHS OIG current exclusion list (LEIE UPDATED.csv, already held for T19) whose NPI equals a WA Part D
prescriber's NPI are taken in as records (names, UPIN, birth date and address left out), joined to the prescriber by
NPI only, public, and counted against the WA Part D prescribers (T53), never the hospitals. Totals T61 and T62, one
report section, three gaps. The LEIE file is read as UTF-8 here (T19 still reads it as before, by NPI only).
v10 (0.10.0): written after key v0.11 was committed (atlas 94335b9), on the Prism lane's ask after installing v9 (its
exclusions key X04). One change: the Part D record of each excluded prescriber joins the exclusions spine (one public
official_id row each, keyed by the NPI, name as the Part D record lists it), so the explorer shows the prescribing year
beside the exclusion date from records_spine, which now carries each record's release (shared module 41555fa5).
v11 (0.11.0): written after key v0.12 was committed, on the Prism lane's ask (00:22 UTC 2026-12-20) on Alexander's
word that the prescriber spine comes first (prism key explorer-prescriber-spine 8ba46a5). One change: the prescriber
spine. Each official-ID link record whose facility is a roster hospital (T50) becomes one public official_id spine row,
keyed by the prescriber's NPI and pointing at the hospital CCN, named as the record lists the prescriber; the slim
index declares the 33 roster hospitals as its population; total T63 and one report section. Records are v10's.
v12 (0.12.0): written after key v0.13 was committed (atlas 45a8198), on the outside review Alexander pasted at 02:16 UTC
2026-12-20. One change: who runs the state psychiatric hospitals, from law. RCW 72.01.050(1) and RCW 72.23.020, read from
app.leg.wa.gov 2026-12-20, become documents and law rows; the gap that said the operator was not yet quoted from law closes;
one line under the psychiatric hospitals table ties the law to 504003 and 504004 by name and place (the law has no CCN).
v13 (0.13.0): written after key v0.15 was committed (atlas 527caa7), on the Prism lane's ask (03:09 UTC 2026-12-20) on
Alexander's word at 03:06 UTC (prism key explorer-public-money-spine 45e711f). One change: the public money spine. Each
FY2024 hospital cost report record already sealed (T26) at a roster hospital becomes one public official_id spine row,
keyed by the hospital CCN; the slim index declares the 33 roster hospitals as its population; total T64, one report
section and one gap (the 24 unit hospitals' cost reports are in the same CMS file and not carried). Records are v12's.
v14 (0.14.0): written after key v0.16 was committed, on Alexander's "Yes both" (2026-12-20 03:44 UTC, relayed by the
Prism lane). One change: the FY2024 cost reports of the 24 general hospitals with psychiatric unit beds become records
(stream hcris_unit_hospital_cost_report_lines, labeled whole_hospital_not_psych_unit) and money spine rows, so the
money spine covers 33 of the 33 roster hospitals. They carry Worksheet A column 7 of lines 15, 73 and 40 (the form's
Subprovider - IPF, quoted). T64 restated, T65, the money section restated; the not-carried gap closes and one gap
says the amounts cover the whole hospital. Every v13 record is kept.
v15 (0.15.0): written after key v0.17 was committed (atlas dc014da), on Alexander's wider-roster direction (2026-12-20
03:17 UTC) and the Prism lane's key explorer-directory-listings 0.1 (prism 5186521). One change: the 328 SAMHSA
FindTreatment listings sealed since v3 become their own population in a new explorer spine, 'directory', beside the
33-hospital CCN roster and never added to it. SAMHSA publishes no facility ID, so a listing's population id is this
bundle's record id ('samhsa:' + record_id) and no listing is joined to a hospital. The only directory spine rows are
address matches (the address key above) to roster hospitals: admin, shared_detail_not_identity, counted in no total.
Totals T66 and T67 and one report section. Records, quotes, gaps and totals T01 to T65 are v14's.
v16 (0.16.0): written after key v0.18 was pushed, on Alexander's words of 2026-12-20 07:36 UTC ("Every lane, vertical lane
should have a human readable easily readable synopsis attached to the front of the packet bundle"). One change: a plain-language
synopsis, report/00-synopsis.md, inside the seal. Every line cites what it rests on (shared check 7) and every number in it is read
from the sealed totals, findings and documents of this same build. Every v15 data file, total and report 01 to 04 is unchanged.
v17 (0.17.0): written after key v0.19 was pushed (atlas 42d319e), on Alexander's wider-roster direction (2026-12-20 03:17 UTC) and
his rule that WA is the proof set (03:23 UTC). One change: the NPPES organization provider numbers (entity type 2, active) whose
primary business practice location is in Washington and that hold a NUCC mental health code in any taxonomy slot become their own
population in a new explorer spine, 'provider_number', beside the CCN roster and never added to it. Each code's meaning is read from
NUCC's code set 26.1 (a new document). A link row joins a provider number to a roster hospital only through the CMS hospital
enrollment row (2026-11-12) that carries both the NPI and the CCN; the unit hospitals' rows that a link points to are carried in their
own stream, cms_unit_hospital_enrollment. Totals T68 to T71, one gap, one report 01 section and the synopsis lines that name them.
Every v16 record, quote, finding, law row and total T01 to T67 stays as sealed.
v18 (0.18.0): written after key v0.23 was pushed (atlas 106f9ec), on Alexander's wider-roster direction (2026-12-20 03:17 UTC) and
his rule that WA is the proof set (03:23 UTC). One change: the residential settings that DSHS lists with a behavior support contract
or as an enhanced services facility become their own population in a new explorer spine, 'residential_support', beside the CCN roster
and never added to it: the enhanced services facilities on DSHS's locator, the adult family homes whose contract list holds 'Expanded
Community Services' and the assisted living facilities whose contract list holds 'Assisted Living Services ECS', one record per
license, as DSHS lists them (contact person, telephone, fax and mailing address left out). No setting is joined to a hospital: no
DSHS list carries a CCN or NPI and no listed address equals a roster hospital's address key, so the spine holds no link rows. What
each contract covers and who may be served are quoted from WAC 388-106-0336 and 0338 and RCW 70.97.010. Seven documents, seven law
rows, one DSHS statement, totals T72 to T77, one gap, one report 01 section and the synopsis lines that name the settings. Every v17
record, quote, finding, law row and total T01 to T71 stays as sealed.
v19 (0.19.0): written after key v0.24 was pushed (atlas fc0c3a8), on Alexander's word about the WA elder-care v24 packet
(2026-12-20 18:31 UTC: "All lanes should be like this."). One change: the hospital-by-hospital cross-vector view of that packet.
data/cross_vector.json lays 11 record types side by side for each of the 33 roster hospitals, every cell citing the records it
rests on (a blank says why: a known zero, or a source not carried for the general hospitals), and counts the hospitals that each
pair of findings shares. Psychiatric hospitals and general hospitals with psychiatric unit beds are counted apart. Totals T78 to
T80, one report 01 section and synopsis section 6. Every v18 record, quote, finding, gap, law row, document, spine row and total
T01 to T77 stays as sealed.
v20 (0.20.0): written after key v0.25 was pushed (atlas 85adef3), on Alexander's names rule (a system actor that a government file
names is named; only people harmed by the system are protected) and the Prism lane's names check of 2026-12-21. One change: each of
the 9 OIG exclusion (LEIE) records carries the four name fields the OIG file prints (LASTNAME, FIRSTNAME, MIDNAME, BUSNAME), so its
record id is new; report 01's exclusion table prints that name in its own column and the line about what each row carries says so;
the LEIE row of the exclusions spine carries the name. UPIN, birth date and address stay out, and the NPI stays the only join. The
builder also takes the national slices' rule for a bed count the POS record leaves empty: the cell reads "blank on the record",
never 0 (no WA row has one, so no WA line changes). Every other v19 record, quote, finding, gap, law row, document, spine row,
total and report line stays as sealed. 0.19.0 is kept beside this file as build_mh_bundle_0.19.0.py.

Usage: python3 -I build_mh_bundle.py <inputs_dir> <private_dir> <out_dir>
  inputs_dir  : lane inputs (cms/, pdc/, law/, guidance/, api/)
  private_dir : public files kept out of the project because they name people
                (CMS hospital owners file, OIG LEIE); only organization rows and counts are used
"""
import csv, collections, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle_core as core
from bundle_core import Bundle, S, fmtv, markup_text, norm

IN, PRIV, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
P = lambda *a: os.path.join(IN, *a)
CMS, GOV, OFR, LRC = ('Centers for Medicare & Medicaid Services', 'U.S. Government Publishing Office (govinfo), United States Code 2024 edition',
                      'Office of the Federal Register (eCFR versioner API)', 'Office of the Law Revision Counsel')
ECFR = 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-07/title-42.xml?section='
USC = 'https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-'
PSY = {'04': 'Psychiatric', '24': "Medicaid Only Children's Psychiatric", '25': 'Medicaid Only Psychiatric Hospitals'}
AO = {'0': 'not accredited', '1': 'The Joint Commission (JC)', '2': 'AOA/HFAP', '3': 'DNV', '7': 'ACHC', '9': 'CIHQ'}
CTRL = {'01': 'church', '02': 'private not-for-profit', '03': 'other', '04': 'private for-profit', '05': 'federal',
        '06': 'state', '07': 'local', '08': 'hospital district or authority', '09': 'physician ownership', '10': 'tribal'}
TERM = {'00': 'active', '01': 'voluntary: merger, closure', '02': 'voluntary: dissatisfaction with reimbursement',
        '03': 'voluntary: risk of involuntary termination', '04': 'voluntary: other reason', '05': 'involuntary: failure to meet health/safety requirements',
        '06': 'involuntary: failure to meet agreement', '07': 'other: provider status change'}
FILE_DATE = '20261001'   # POS Q3 2026 processing date
ymd = lambda s: f'{s[:4]}-{s[4:6]}-{s[6:]}' if len(s) == 8 else s

K4 = {'drug_flag_rule': ('A Part D row is antipsychotic or opioid when its brand and generic pair carries Antpsyct_Drug_Flag or Opioid_Drug_Flag = Y in the national rows of '
                        'Part D Prescribers by Geography and Drug 2024. Read at the pair, because Buprenorphine and Buprenorphine Hcl carry Y on some pairs and N on others.'),
      'address_key': ('Street line 1 and city, uppercased; every character other than A-Z and 0-9 becomes a space. House number = the first token made only of digits. '
                      'Street core = the first later token that is not a direction word (N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST), '
                      'with FIRST to TWENTIETH written as 1ST to 20TH. City tokens with MT written MOUNT. Key = house number | street core | city. A match is a shared address, '
                      'labeled shared_detail, and is not proof that the person works there.')}
b = Bundle('Mental health facilities, WA with national counts, CMS Q3 2026, with every reachable WA list', os.path.abspath(__file__),
           'export.bundle_builder.mental_health_facilities', '0.20.0',
           {'state': 'WA', 'national_beside': True, 'facility_kinds': ['psychiatric hospital (POS subtypes 04, 24, 25)', 'psychiatric residential treatment facility (iQIES provider type 4)'],
            'facility_kinds_v3': ['general and critical access hospitals with psychiatric unit beds (POS PSYCH_UNIT_BED_CNT above 0)', 'QCOR hospital CMS-2567 citations',
                                  'SAMHSA FindTreatment.gov records (self-reported)', 'WA DOH open-data facility credential rows (counts only)',
                                  'DSHS Trueblood totals for people held in jail awaiting competency services (totals only)'],
            'facility_kinds_v4': ['Disability Rights Washington reports (records without report text)', 'CMS Part D drug flags and Part D by drug, counts only',
                                  'NPPES psychiatry, psychiatric nurse practitioner and geriatric medicine records, counts only', 'address matches and official-ID links, counts only'],
            'facility_kinds_v5': ['every WA prescriber with Medicare Part D claims in 2024, as records (Alexander, 2026-12-18 19:07 UTC)',
                                  'official-ID link records, address link records (shared_detail) and CMS-flagged Part D by-drug records for linked prescribers'],
            'facility_kinds_v6': ['individuals in the CMS owner file for the active WA psychiatric hospitals, named as CMS lists them (Alexander, 2026-12-18 19:40 UTC)',
                                  'owner-to-prescriber links by official ID (owner PAC ID to NPI through the Medicare provider enrollment file); same-name leads labeled shared_detail_not_identity'],
            'answer_key': 'export.key.wa-mental-health-facilities-cms-2026q3 v0.25 (written and pushed before this builder version, atlas 85adef3; older keys stay frozen; v19 was built under key v0.24, atlas fc0c3a8, though this field still named v0.23 there; until v17 it still named v0.6)'})
V4LABEL = {'label': 'facility_self_reported_unverified'}

# ── documents ────────────────────────────────────────────────────────────
D = b.doc
D('pos', P('cms', 'pos_qies_hospital_and_other_Q3_2026.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-10/e5a8afbb-a1f4-4d3b-bdb9-3968e194da0e/Hospital_and_other.DATA.Q3_2026.csv', 'POS Q3 2026 (file modified 2026-10-14)', '2026-12-18')
D('iqies', P('cms', 'pos_iqies_Q3_2026.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-10/d7e32873-6bf0-4719-9048-376972900d5c/POS_iQIES.DATA.Q3_2026.csv', 'POS iQIES Q3 2026 (processing date 10/01/2026)', '2026-12-18')
D('layout', P('cms', 'qies_pos_other_layout_MAR23.pdf'), 'cms_record_layout_pdf', CMS,
  'https://data.cms.gov/sites/default/files/2023-07/0ca58d5d-7914-4532-b22d-41741d3e6151/P.QWB.POSQ.OTHER.LAYOUT.MAR23.pdf', 'POS record layout dated 04/02/2023', '2026-12-18')
D('dict', P('cms', 'iqies_pos_data_dictionary_Oct2026.xlsx'), 'cms_data_dictionary_xlsx', CMS,
  'https://data.cms.gov/sites/default/files/2026-11/dd404bad-f893-4c80-b472-ab600bee1405/iQIES%20POS%20Data%20Dictionary%20Oct2026.xlsx', 'iQIES POS data dictionary October 2026', '2026-12-18')
D('enr', P('cms', 'hospital_enrollments_2026.11.12.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-11/68a679e0-ec3c-4c6f-98cf-566084547755/Hospital_Enrollments_2026.11.12.csv', 'Hospital enrollments 2026-11-12', '2026-12-18')
D('own', os.path.join(PRIV, 'hospital_owners_2026.11.12.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-11/937b8468-6c43-423e-bdd0-853e3e969020/Hospital_Owners_2026.11.12.csv', 'Hospital all owners 2026-11-12', '2026-12-18')
D('ipf', P('pdc', 'ipf_quality_by_facility__q9vs-r7wp__2026-10-19.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/provider-data/sites/default/files/resources/e56cdbea2d002358610ebdb957cb35de_1792599830/IPFQR_QualityMeasures_Facility.csv', 'Provider Data Catalog q9vs-r7wp, modified 2026-10-19', '2026-12-18')
D('ipfs', P('pdc', 'ipf_quality_by_state__dc76-gh7x__2026-10-19.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/provider-data/sites/default/files/resources/aaf5b6168e889e217580d86b5c443c6d_1792599842/IPFQR_QualityMeasures_State.csv', 'Provider Data Catalog dc76-gh7x, modified 2026-10-19', '2026-12-18')
D('ipfn', P('pdc', 'ipf_quality_national__s5xg-sys6__2026-10-19.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/provider-data/sites/default/files/resources/463e16600bec8c0aeb75ebfaef253ab7_1792599837/IPFQR_QualityMeasures_National.csv', 'Provider Data Catalog s5xg-sys6, modified 2026-10-19', '2026-12-18')
D('leie', os.path.join(PRIV, 'leie_UPDATED.csv'), 'oig_release_file', 'HHS Office of Inspector General',
  'https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv', 'LEIE UPDATED.csv (file modified 2026-12-10)', '2026-12-18')
D('names', P('api', 'name_matches_2026-12-18.json'), 'derived_api_read', 'Derived in this lane from api.open.fec.gov (Schedule A, committees) and api.regulations.gov (v4 comments)',
  'https://api.open.fec.gov/v1/ ; https://api.regulations.gov/v4/', 'API reads 2026-12-18', '2026-12-18')
for sec in ['482.13', '482.60', '488.7', '489.53', '441.151', '483.374']:
    D('cfr' + sec, P('law', f'ecfr_42cfr_{sec}.xml'), 'ecfr_section_xml', OFR, ECFR + sec,
      'point in time 2026-12-07 (title 42 latest issue; same bytes at 2026-12-09 and 2026-12-15)', '2026-12-17' if sec in ('482.13', '482.60', '441.151', '483.374') else '2026-12-18')
D('usc1395bb', P('law', 'usc42_1395bb.htm'), 'us_code_section_html', GOV, USC + 'chap7-subchapXVIII-partE-sec1395bb.htm', 'United States Code, 2024 edition', '2026-12-18')
D('usc1396d', P('law', 'usc42_1396d.htm'), 'us_code_section_html', GOV, USC + 'chap7-subchapXIX-sec1396d.htm', 'United States Code, 2024 edition', '2026-12-18')
D('usc10805', P('law', 'usc42_10805.htm'), 'us_code_section_html', GOV, USC + 'chap114-subchapI-partA-sec10805.htm', 'United States Code, 2024 edition', '2026-12-17')
D('cfr412.433', P('law', 'ecfr_42cfr_412.433.xml'), 'ecfr_section_xml', OFR, 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-15/title-42.xml?part=412&section=412.433',
  'point in time 2026-12-15', '2026-12-18')
WALEG = 'Washington State Legislature (app.leg.wa.gov)'
D('rcw71.24.035', P('law', 'rcw_71.24.035.html'), 'state_statute_html', WALEG, 'https://app.leg.wa.gov/RCW/default.aspx?cite=71.24.035', 'RCW as served 2026-12-18', '2026-12-18')
D('rcw71.24.025', P('law', 'rcw_71.24.025.html'), 'state_statute_html', WALEG, 'https://app.leg.wa.gov/RCW/default.aspx?cite=71.24.025', 'RCW as served 2026-12-18', '2026-12-18')
# v12 (key v0.13): who runs the state psychiatric hospitals, from law
D('rcw72.01.050', P('law', 'rcw_72.01.050.html'), 'state_statute_html', WALEG, 'https://app.leg.wa.gov/RCW/default.aspx?cite=72.01.050', 'RCW as served 2026-12-20', '2026-12-20')
D('rcw72.23.020', P('law', 'rcw_72.23.020.html'), 'state_statute_html', WALEG, 'https://app.leg.wa.gov/RCW/default.aspx?cite=72.23.020', 'RCW as served 2026-12-20', '2026-12-20')
# v18 (key v0.23): the DSHS residential settings with behavior support contracts, and the rules that say what the contracts cover
DSHS = 'Washington State Department of Social and Health Services'
D('rcw70.97.010', P('law', 'rcw_70.97.010.html'), 'state_statute_html', WALEG, 'https://app.leg.wa.gov/RCW/default.aspx?cite=70.97.010', 'RCW as served 2026-12-20', '2026-12-20')
D('wac388-106-0336', P('law', 'wac_388-106-0336.html'), 'state_rule_html', WALEG, 'https://app.leg.wa.gov/WAC/default.aspx?cite=388-106-0336', 'WAC as served 2026-12-20', '2026-12-20')
D('wac388-106-0338', P('law', 'wac_388-106-0338.html'), 'state_rule_html', WALEG, 'https://app.leg.wa.gov/WAC/default.aspx?cite=388-106-0338', 'WAC as served 2026-12-20', '2026-12-20')
D('dshs_afh', P('dshs', 'afh_all_counties_2026-12-20.csv'), 'agency_lookup_csv', DSHS, 'https://fortress.wa.gov/dshs/adsaapps/lookup/AFHAdvResults.aspx',
  'DSHS adult family home lookup, search by county (every county), CSV output, read 2026-12-20', '2026-12-20')
D('dshs_alf', P('dshs', 'alf_all_counties_2026-12-20.csv'), 'agency_lookup_csv', DSHS, 'https://fortress.wa.gov/dshs/adsaapps/lookup/BHAdvResults.aspx',
  'DSHS assisted living facility lookup, search by county (every county), CSV output, read 2026-12-20', '2026-12-20')
D('dshs_esf', P('dshs', 'esf_locator_2026-12-20.html'), 'agency_web_page', DSHS, 'https://fortress.wa.gov/dshs/adsaapps/lookup/ESFLookup.aspx',
  'DSHS Enhanced Services Facilities Locator as served 2026-12-20', '2026-12-20')
D('dshs_contracts', P('dshs', 'residential-ltc-specialty-contracts_2026-12-20.html'), 'agency_web_page', DSHS,
  'https://www.dshs.wa.gov/residential-long-term-care-facilities-specialty-contracts',
  'DSHS page "Residential Long-Term Care Facilities Specialty Contracts" as served 2026-12-20', '2026-12-20')
D('hcris', P('cms', 'HOSP10FY2024.ZIP'), 'cms_release_file', CMS, 'https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2024.ZIP',
  'HCRIS hospital cost reports, form 2552-10, fiscal year 2024 file (members dated 2026-10-02)', '2026-12-18')
D('form2552', P('guidance', 'R25P240f.pdf'), 'cms_manual_pdf', CMS, 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240f.pdf)',
  'Provider Reimbursement Manual Part 2, chapter 40, Rev. 25: form CMS-2552-10 (02-2026)', '2026-12-18')
D('instr2552', P('guidance', 'R25P240i.pdf'), 'cms_manual_pdf', CMS, 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240i.pdf)',
  'Provider Reimbursement Manual Part 2, chapter 40, Rev. 25: instructions', '2026-12-18')
D('cmspage', P('guidance', 'cms_psychiatric_hospitals_page.html'), 'cms_web_page', CMS,
  'https://www.cms.gov/medicare/health-safety-standards/certification-compliance/psychiatric-hospitals', 'page as served 2026-12-18 (Last-Modified header 2026-12-18 00:34 GMT)', '2026-12-18')
D('ai2005', P('guidance', 'admin-info-20-05-hospitalpsych.pdf'), 'cms_guidance_pdf', CMS,
  'https://cms.gov/files/document/admin-info-20-05-hospitalpsych.pdf', 'Admin Info 20-05-Hospital/Psych, January 13, 2020', '2026-12-18')
D('qso2519', P('guidance', 'qso-25-19-all.pdf'), 'cms_guidance_pdf', CMS,
  'https://www.cms.gov/files/document/qso-25-19-all.pdf', 'QSO-25-19-ALL, June 18, 2025', '2026-12-18')
# v3 documents
D('qcor', P('qcor', 'Hospital_2567s_2010_to_2026YTD.xlsx'), 'cms_release_file', CMS, 'https://qcor.cms.gov/downloadHospital2567',
  'QCOR hospital CMS-2567 file, 2010 to 2026 YTD (served 2026-12-18; Content-Length 249,545,899)', '2026-12-18')
D('qcorwa', P('qcor', 'wa-hospital-2567-rows.jsonl'), 'derived_extract', 'Derived in this lane from the QCOR file (qcor_extract.py: every row whose State/Territory is WA, header first)',
  'project files atlas-mental-health/qcor-hospital-2567/release-2026-12-16/', 'WA rows of the QCOR file above', '2026-12-18')
SAMHSA = 'Substance Abuse and Mental Health Services Administration (FindTreatment.gov)'
D('samhsa', P('samhsa', 'findtreatment_exportsAsJson_v2_WA_mh_2026-12-18.json'), 'api_read', SAMHSA,
  'https://findtreatment.gov/locator/exportsAsJson/v2?sAddr="47.6062,-122.3321"&limitType=0&limitValue=15&sType=mh&pageSize=2000&page=1&sort=0',
  'API read 2026-12-18 (Washington, state ID 15; mental health facilities)', '2026-12-18')
D('samhsaguide', P('samhsa', 'FindTreatment-Developer-Guide.pdf'), 'agency_api_guide_pdf', SAMHSA, 'https://findtreatment.gov/assets/FindTreatment-Developer-Guide.pdf',
  'FindTreatment.gov API developer guide, August 17, 2026', '2026-12-18')
DOHP = 'Washington State Department of Health (data.wa.gov, public domain)'
D('dohmeta', P('state', 'doh_qxh8-f4bd_view_metadata.json'), 'open_data_metadata', DOHP, 'https://data.wa.gov/api/views/qxh8-f4bd.json',
  'Health Care Provider Credential Data, rows updated 2026-12-17 (metadata trimmed to name, attribution, license, description, column names)', '2026-12-18')
D('doh', os.path.join(PRIV, 'doh_facility_credentials_qxh8-f4bd.json'), 'open_data_extract', DOHP,
  "https://data.wa.gov/resource/qxh8-f4bd.json?$where=credentialtype in (8 facility credential types)&$order=credentialnumber&$limit=50000",
  'read 2026-12-18 (kept private: rows hold applicants\' names; only counts are carried)', '2026-12-18')
DSHS = 'Washington State Department of Social and Health Services'
TBURL = 'https://www.dshs.wa.gov/sites/default/files/2026-11/'
D('tb', P('state', 'Trueblood-Report-2026-11.pdf'), 'agency_court_report_pdf', DSHS, TBURL + 'Trueblood-Report-2026-11.pdf',
  'Trueblood et al. v. DSHS monthly report, submitted November 30, 2026 (covers October 2026)', '2026-12-18')
D('tbj', os.path.join(PRIV, 'Trueblood-Report-2026-11-App-J.xlsx'), 'agency_court_report_xlsx', DSHS, TBURL + 'Trueblood-Report-2026-11-App-J.xlsx',
  'Appendix J, jail-based contempt fines (kept private: its case sheet lists court orders; only the summary sheet is read)', '2026-12-18')
D('tbi', os.path.join(PRIV, 'Trueblood-Report-2026-11-App-I.xlsx'), 'agency_court_report_xlsx', DSHS, TBURL + 'Trueblood-Report-2026-11-App-I.xlsx',
  'Appendix I, inpatient contempt fines (kept private: its case sheet lists court orders; only the summary sheet is read)', '2026-12-18')
D('rcw10.77.605', P('law', 'rcw_10.77.605.html'), 'state_statute_html', WALEG,
  'https://app.leg.wa.gov/RCW/default.aspx?cite=10.77.605', 'RCW as served 2026-12-18 (recodified from 10.77.068 by 2025 c 358 s 2)', '2026-12-18')
# v4 documents
ECFR16 = 'https://www.ecfr.gov/api/versioner/v1/full/2026-12-16/title-42.xml?part={}&section={}'
for sec in ['409.10', '412.402', '412.404']:
    D('cfr' + sec, P('law', f'ecfr_42cfr_{sec}.xml'), 'ecfr_section_xml', OFR, ECFR16.format(sec.split('.')[0], sec), 'point in time 2026-12-16 (title 42 latest issue)', '2026-12-18')
D('ipfmeta', P('pdc', 'ipf_quality_by_facility__q9vs-r7wp.metadata.json'), 'cms_dataset_metadata', CMS, 'https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/q9vs-r7wp',
  'Provider Data Catalog dataset metadata for q9vs-r7wp, modified 2026-10-19', '2026-12-18')
DRWP = 'Disability Rights Washington (the WA protection and advocacy system)'
D('drwidx', P('drw', 'reports.html'), 'advocacy_web_page', DRWP, 'https://disabilityrightswa.org/reports', 'reports page as served 2026-12-18', '2026-12-18')
import hashlib as _hl, html as _html
# report pages whose title names a person subjected to the system: counted, never named (slug kept only as a hash)
DRW_HELD = {'f8040eb962a418e1a2428fd2ca4517c47ef9b17493aef9c8e8477a07da9023f3'}
drw_idx_html = open(b.doc_paths['drwidx'], encoding='utf-8', errors='replace').read()
drw_pages = []
for n in sorted(os.listdir(P('drw', 'pages'))):
    s_ = open(P('drw', 'pages', n), encoding='utf-8', errors='replace').read()
    slug = n[:-5]
    held = _hl.sha256(slug.encode()).hexdigest() in DRW_HELD
    href = sorted(set(re.findall(r'href="(https://disabilityrightswa\.org/[^"]*/' + re.escape(slug) + r'/)"', drw_idx_html)))
    if len(href) != 1:
        raise core.BuildError('DRW page not on the reports page: ' + ('held page' if held else slug))
    pdfs = sorted(set(re.findall(r'https://disabilityrightswa\.org/wp-content/uploads/[^"\'\s<>]+?\.pdf', s_)))
    drw_pages.append({'slug': slug, 'held': held, 'url': href[0], 'title': _html.unescape(re.search(r'<title>(.*?)</title>', s_, re.S).group(1)).strip(),
                      'date': (re.findall(r'"datePublished":"([^"]+)"', s_) or [''])[0], 'pdfs': pdfs})
    if not held:
        D('drwp:' + slug, P('drw', 'pages', n), 'advocacy_web_page', DRWP, href[0], 'report page as served 2026-12-18', '2026-12-18')
        for u in pdfs:
            k = 'drwpdf:' + u
            if k not in b.doc_by_key:
                D(k, P('drw', 'pdf', u.split('/wp-content/uploads/')[1].replace('/', '_')), 'advocacy_report_pdf', DRWP, u, 'PDF linked from the report page', '2026-12-18')
D('geo', P('partd', 'MUP_DPR_RY26_P04_V10_DY24_Geo.csv'), 'cms_release_file', CMS, 'https://data.cms.gov/provider-summary-by-type-of-service/medicare-part-d-prescribers/medicare-part-d-prescribers-by-geography-and-drug',
  'Medicare Part D Prescribers - by Geography and Drug, data year 2024', '2026-12-18')
D('npibn', P('partd', 'MUP_DPR_RY26_P04_V10_DY24_NPIBN.csv'), 'cms_release_file', CMS, 'https://data.cms.gov/provider-summary-by-type-of-service/medicare-part-d-prescribers/medicare-part-d-prescribers-by-provider-and-drug',
  'Medicare Part D Prescribers - by Provider and Drug, data year 2024', '2026-12-18')
D('partdmeth', P('partd', 'MUP_DPR_RY26_20260421_Methodology_508.pdf'), 'cms_methodology_pdf', CMS, 'https://data.cms.gov/resources/medicare-part-d-prescribers-methodology',
  'Medicare Part D Prescribers datasets, methodological overview, April 2026', '2026-12-18')
D('nppes', P('nppes', 'NPPES_Data_Dissemination_December_2026_V2.zip'), 'cms_release_file', CMS, 'https://download.cms.gov/nppes/NPPES_Data_Dissemination_December_2026_V2.zip',
  'NPPES full replacement monthly file, December 2026 (members dated 2026-12-13)', '2026-12-18')
D('nucc', P('nucc', 'nucc_taxonomy_261.csv'), 'code_set_csv', 'National Uniform Claim Committee', 'https://www.nucc.org/images/stories/CSV/nucc_taxonomy_261.csv',
  'Health Care Provider Taxonomy code set, version 26.1', '2026-12-20', expect_sha='0615cce1dac2fae75e8a0497657fd3ad81f9505c829fb6129a6551583f4fe0fb')
D('nh', P('nh', 'NH_ProviderInfo_Nov2026.csv'), 'cms_release_file', CMS, 'https://data.cms.gov/provider-data/dataset/4pq5-n9py',
  'Nursing home provider information, November 2026 release', '2026-12-18')
PHL = 'Derived in the pharmacy lane (prescriber lane v2, key PRESCRIBER_LANE_KEY_v0.2, atlas a7c1783)'
D('plinks', P('pharmacy', 'wa-prescriber-facility-links.csv'), 'derived_extract', PHL, 'project files pharmacy-lane/wa-2026-12-v2/prescribers/', 'official-ID links (carried byte-identical from prescriber lane v1)', '2026-12-18')
D('paddr', P('pharmacy', 'wa-prescriber-address-links.csv'), 'derived_extract', PHL, 'project files pharmacy-lane/wa-2026-12-v2/prescribers/', 'address links, labeled shared_detail', '2026-12-18')
D('pprescr', P('pharmacy', 'wa-prescribers-partd-2024.csv'), 'derived_extract', PHL, 'project files pharmacy-lane/wa-2026-12-v2/prescribers/', 'WA prescribers with Part D claims in 2024 (carried byte-identical from prescriber lane v1)', '2026-12-18')
D('ppef', P('ppef', 'PPEF_Enrollment_Extract_2026.09.29.csv'), 'cms_release_file', CMS,
  'https://data.cms.gov/sites/default/files/2026-09/b840a66b-6781-4630-9238-d056ecd633ce/PPEF_Enrollment_Extract_2026.09.29.csv',
  'Medicare Fee-For-Service Public Provider Enrollment, extract 2026-09-29 (dataset release 2026-10-01): NPI and PECOS associate control ID (PAC ID) per enrollment', '2026-12-18')
D('pflag', P('pharmacy', 'wa-linked-prescribers-flagged-drugs-2024.csv'), 'derived_extract', PHL, 'project files pharmacy-lane/wa-2026-12-v2/prescribers/', 'Part D by drug rows with a CMS flag, linked prescribers only', '2026-12-18')


def pdf_pages(path, layout=True):
    out = subprocess.run(['pdftotext'] + (['-layout'] if layout else []) + [path, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    return [norm(p) for p in out.split('\f')]


# ── quotes: law ─────────────────────────────────────────────────────────
XRULE = 'found in the file text with markup removed, entities unescaped and whitespace collapsed'
PRULE = 'found in poppler pdftotext -layout text of the cited page, whitespace collapsed'
T = {k: markup_text(b.doc_paths[k]) for k in b.doc_by_key if k.startswith(('cfr', 'usc', 'rcw')) or k == 'cmspage'}
L = b.law_row
L('42 U.S.C. 1395bb(b)', 'usc1395bb', '42 U.S.C. 1395bb(b) (Social Security Act section 1865(b))',
  'The Secretary may not disclose any accreditation survey (other than a survey with respect to a home health agency or, beginning on December 27, 2020, a hospice program) made and released to the Secretary by the American Osteopathic Association or any other national accreditation body, of an entity accredited by such body, except that the Secretary may disclose such a survey and information related to such a survey to the extent such survey and information relate to an enforcement action taken by the Secretary.',
  T['usc1395bb'], 'govinfo USCODE-2024, read 2026-12-18', XRULE)
L('42 CFR 488.7(b)', 'cfr488.7', '42 CFR 488.7(b)',
  "(b) With the exception of home health agency and hospice program surveys, general disclosure of an accrediting organization's survey information is prohibited under section 1865(b) of the Act. CMS may publicly disclose an accreditation survey and information related to the survey, upon written request, to the extent that the accreditation survey and survey information are related to an enforcement action taken by CMS.",
  T['cfr488.7'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 CFR 482.60', 'cfr482.60', '42 CFR 482.60',
  'Psychiatric hospital must— (a) Be primarily engaged in providing, by or under the supervision of a doctor of medicine or osteopathy, psychiatric services for the diagnosis and treatment of mentally ill persons; (b) Meet the conditions of participation specified in §§ 482.1 through 482.23 and §§ 482.25 through 482.57; (c) Maintain clinical records on all patients, including records sufficient to permit CMS to determine the degree and intensity of treatment furnished to Medicare beneficiaries, as specified in § 482.61; and (d) Meet the staffing requirements specified in § 482.62.',
  T['cfr482.60'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane) and 2026-12-18', XRULE)
L('42 CFR 482.13(e)', 'cfr482.13', '42 CFR 482.13(e)',
  '(e) Standard: Restraint or seclusion. All patients have the right to be free from physical or mental abuse, and corporal punishment. All patients have the right to be free from restraint or seclusion, of any form, imposed as a means of coercion, discipline, convenience, or retaliation by staff. Restraint or seclusion may only be imposed to ensure the immediate physical safety of the patient, a staff member, or others and must be discontinued at the earliest possible time.',
  T['cfr482.13'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane) and 2026-12-18', XRULE)
L('42 CFR 482.13(g)(1)', 'cfr482.13', '42 CFR 482.13(g) and (g)(1)',
  "(g) Standard: Death reporting requirements: Hospitals must report deaths associated with the use of seclusion or restraint. (1) With the exception of deaths described under paragraph (g)(2) of this section, the hospital must report the following information to CMS by telephone, facsimile, or electronically, as determined by CMS, no later than the close of business on the next business day following knowledge of the patient's death:",
  T['cfr482.13'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane) and 2026-12-18', XRULE)
L('42 CFR 489.53(a)', 'cfr489.53', '42 CFR 489.53(a) opening words',
  '(a) Basis for termination of agreement. CMS may terminate the agreement with any provider if CMS finds that any of the following failings is attributable to that provider,',
  T['cfr489.53'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 CFR 489.53(a)(3)', 'cfr489.53', '42 CFR 489.53(a)(3) first sentence',
  '(3) It no longer meets the appropriate conditions of participation or requirements (for SNFs and NFs) set forth elsewhere in this chapter.',
  T['cfr489.53'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 U.S.C. 1396d(i)', 'usc1396d', '42 U.S.C. 1396d(i)',
  'The term "institution for mental diseases" means a hospital, nursing facility, or other institution of more than 16 beds, that is primarily engaged in providing diagnosis, treatment, or care of persons with mental diseases, including medical attention, nursing care, and related services.',
  T['usc1396d'], 'govinfo USCODE-2024, read 2026-12-18', XRULE)
L('42 CFR 441.151(a)', 'cfr441.151', '42 CFR 441.151(a)(1)-(2)(ii)',
  '(a) Inpatient psychiatric services for individuals under age 21 must be: (1) Provided under the direction of a physician; (2) Provided by— (i) A psychiatric hospital that undergoes a State survey to determine whether the hospital meets the requirements for participation in Medicare as a psychiatric hospital as specified in § 482.60 of this chapter, or is accredited by a national organization whose psychiatric hospital accrediting program has been approved by CMS;',
  T['cfr441.151'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane)', XRULE)
L('42 CFR 483.374(b)', 'cfr483.374', '42 CFR 483.374(b) opening',
  "(b) Reporting of serious occurrences. The facility must report each serious occurrence to both the State Medicaid agency and, unless prohibited by State law, the State-designated Protection and Advocacy system. Serious occurrences that must be reported include a resident's death, a serious injury to a resident as defined in § 483.352 of this part, and a resident's suicide attempt.",
  T['cfr483.374'], 'eCFR point in time 2026-12-07, read 2026-12-17 (Prism lane)', XRULE)
L('42 U.S.C. 10805(a)(1)', 'usc10805', '42 U.S.C. 10805(a)(1)(A)-(B)',
  'shall— (1) have the authority to— (A) investigate incidents of abuse and neglect of individuals with mental illness if the incidents are reported to the system or if there is probable cause to believe that the incidents occurred; (B) pursue administrative, legal, and other appropriate remedies to ensure the protection of individuals with mental illness who are receiving care or treatment in the State;',
  T['usc10805'], 'govinfo USCODE-2024, read 2026-12-17 (Prism lane)', XRULE)

L('42 CFR 483.374(c)', 'cfr483.374', '42 CFR 483.374(c)',
  "(c) Reporting of deaths. In addition to the reporting requirements contained in paragraph (b) of this section, facilities must report the death of any resident to the Centers for Medicare & Medicaid Services (CMS) regional office. (1) Staff must report the death of any resident to the CMS regional office by no later than close of business the next business day after the resident's death.",
  T['cfr483.374'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 CFR 412.433(a)', 'cfr412.433', '42 CFR 412.433(a)',
  '(a) Statutory authority. Section 1886(s)(4) of the Act requires the Secretary to implement a quality reporting program for inpatient psychiatric hospitals and psychiatric units. Under section 1886(s)(4) of the Act, for an IPF paid under the IPF PPS that fails to submit data required for the quality measures and standardized patient assessment data selected by the Secretary in a form and manner and at a time specified by the Secretary, we reduce the otherwise applicable annual update to the standard Federal rate by 2.0 percentage points with respect to the applicable fiscal year.',
  T['cfr412.433'], 'eCFR point in time 2026-12-15, read 2026-12-18', XRULE)
L('42 CFR 412.433(b)', 'cfr412.433', '42 CFR 412.433(b)',
  '(b) Participation in the IPFQR Program. To participate in the IPFQR Program, an IPF (as defined under § 412.402) that is paid under the IPF PPS must: (1) Register and maintain an account on the CMS-designated information system before beginning to report data, identification of a security official is necessary to complete such registration; and (2) Submit a notice of participation (NOP).',
  T['cfr412.433'], 'eCFR point in time 2026-12-15, read 2026-12-18', XRULE)
L('RCW 71.24.035(1)', 'rcw71.24.035', 'RCW 71.24.035(1)',
  '(1) The authority is designated as the state behavioral health authority which includes recognition as the single state authority for substance use disorders, state opioid treatment authority, and state mental health authority.',
  T['rcw71.24.035'], 'app.leg.wa.gov, read 2026-12-18', XRULE)
L('RCW 71.24.025(6)', 'rcw71.24.025', 'RCW 71.24.025(6)',
  '(6) "Authority" means the Washington state health care authority.',
  T['rcw71.24.025'], 'app.leg.wa.gov, read 2026-12-18', XRULE)
L('RCW 10.77.605(1)(b)', 'rcw10.77.605', 'RCW 10.77.605(1)(b)(i)',
  '(b) The legislature establishes a performance target of 14 days or fewer for the following services related to competency to stand trial, when access to the services is legally authorized: (i) To complete a competency evaluation in jail and distribute the evaluation report;',
  T['rcw10.77.605'], 'app.leg.wa.gov, read 2026-12-18', XRULE)
L('RCW 10.77.605(2)(b)', 'rcw10.77.605', 'RCW 10.77.605(2)(b)',
  "(b) A maximum time limit of 14 days as measured from the department's receipt of the court order, or a maximum time limit of 21 days as measured from signature of the court order, whichever is shorter, is established to complete the services specified in subsection (1)(b) of this section, subject to the limitations under subsection (9) of this section.",
  T['rcw10.77.605'], 'app.leg.wa.gov, read 2026-12-18', XRULE)
# v12 law rows (key v0.13)
L('RCW 72.01.050(1)', 'rcw72.01.050', 'RCW 72.01.050(1)',
  '(1) The secretary of social and health services shall have full power to manage and govern the following public institutions: The western state hospital, the eastern state hospital, the northern state hospital, Lakeland Village, the Rainier school, and such other institutions as authorized by law, subject only to the limitations contained in laws relating to the management of such institutions.',
  T['rcw72.01.050'], 'app.leg.wa.gov, read 2026-12-20', XRULE)
L('RCW 72.23.020', 'rcw72.23.020', 'RCW 72.23.020',
  'There are hereby permanently located and established the following state hospitals: Western state hospital at Fort Steilacoom, Pierce county; eastern state hospital at Medical Lake, Spokane county; and the child study and treatment center at Fort Steilacoom, Pierce county.',
  T['rcw72.23.020'], 'app.leg.wa.gov, read 2026-12-20', XRULE)
# v18 law rows (key v0.23): cut from the saved pages by their opening and closing words, each found exactly once
def _cut(text, start, end):
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise core.BuildError('rule text not found once: ' + start[:60])
    return text[text.index(start):text.index(end) + len(end)]
T['wac388-106-0336'] = markup_text(b.doc_paths['wac388-106-0336'])
T['wac388-106-0338'] = markup_text(b.doc_paths['wac388-106-0338'])
T['dshs_contracts'] = markup_text(b.doc_paths['dshs_contracts'])
_w36, _w38, _r97 = T['wac388-106-0336'], T['wac388-106-0338'], T['rcw70.97.010']
_q1 = _cut(_w36, 'You may receive the following services under the residential support waiver:', 'Coordination and collaboration with a contracted behavior support provider; (2)')[:-4]
if not _q1.endswith('behavior support provider;'):
    raise core.BuildError('WAC 388-106-0336(1) cut')
LAW23 = [('WAC 388-106-0336(1)', 'wac388-106-0336', 'opening words and subsection (1)', _q1),
         ('WAC 388-106-0336(2)', 'wac388-106-0336', 'subsection (2)', _cut(_w36, '(2) Adult family homes with a specialized behavior support contract', 'six to eight hours a day of individualized staff time;')),
         ('WAC 388-106-0336(3)', 'wac388-106-0336', 'subsection (3)', _cut(_w36, '(3) Assisted living facilities with a community stability support contract', 'On-site staffing ratios and professional staffing as described in the contract;')),
         ('WAC 388-106-0336(4)', 'wac388-106-0336', 'subsection (4)', _cut(_w36, '(4) Enhanced services facilities that will provide:', 'as described in WAC 388-107-0230 through 388-107-0270 ;')),
         ('WAC 388-106-0338(1)', 'wac388-106-0338', 'subsection (1), criteria (a) to (g)', _cut(_w38, '(1) You are eligible for services funded by the residential support waiver if', 'supervision, and behavioral supports to adults with challenging behaviors.')),
         ('RCW 70.97.010(5)', 'rcw70.97.010', 'subsection (5)', _cut(_r97, '(5) "Enhanced services facility" means', 'for whom acute inpatient treatment is not medically necessary.')),
         ('RCW 70.97.010(6)', 'rcw70.97.010', 'subsection (6)', _cut(_r97, '(6) "Expanded community services program" means', 'at risk for hospitalization at state hospital geriatric units.'))]
for _c, _k, _loc, _q in LAW23:
    L(_c, _k, _loc, _q, T[_k], 'app.leg.wa.gov, read 2026-12-20', XRULE)
Q_ESF = b.quote('dshs_contracts', "section 'Enhanced Services Facilities (ESFs)'",
                _cut(T['dshs_contracts'], 'ESFs only accept clients discharging', 'clients on the State hospital waiting list.'), 'agency_definition', T['dshs_contracts'], XRULE)
# v4 law rows (key v0.4)
L('42 CFR 412.402 (Federal per diem base rate)', 'cfr412.402', '42 CFR 412.402, definition of Federal per diem base rate',
  'Federal per diem base rate means the payment based on the average routine operating, ancillary, and capital-related cost of 1 day of hospital inpatient services in an inpatient psychiatric facility.',
  T['cfr412.402'], 'eCFR point in time 2026-12-16, read 2026-12-18', XRULE)
L('42 CFR 412.404(d)(1)', 'cfr412.404', '42 CFR 412.404(d)(1) first sentence',
  '(1) Subject to the provisions of § 412.422, the applicable payments made under this subpart are payment in full for all inpatient hospital services, as specified in § 409.10 of this chapter.',
  T['cfr412.404'], 'eCFR point in time 2026-12-16, read 2026-12-18', XRULE)
L('42 CFR 409.10(a)(5)', 'cfr409.10', '42 CFR 409.10(a), item (5)', '(5) Drugs, biologicals, supplies, appliances, and equipment.',
  T['cfr409.10'], 'eCFR point in time 2026-12-16, read 2026-12-18', XRULE)
L('42 CFR 482.13(e)(1)(i)(B)', 'cfr482.13', '42 CFR 482.13(e)(1)(i)(B)',
  "(B) A drug or medication when it is used as a restriction to manage the patient's behavior or restrict the patient's freedom of movement and is not a standard treatment or dosage for the patient's condition.",
  T['cfr482.13'], 'eCFR point in time 2026-12-07, read 2026-12-18', XRULE)
L('42 CFR 412.433(d)', 'cfr412.433', '42 CFR 412.433(d) first sentence',
  '(d) Submission of IPFQR Program data. In general, except as provided in paragraph (f) of this section, IPFs that participate in the IPFQR Program must submit to CMS data on measures selected under section 1886(s)(4)(D) of the Act and specified non-measure data, including standardized patient assessment data under section 1886(4)(E) of the Act, in a form and manner, and at a time specified by CMS.',
  T['cfr412.433'], 'eCFR point in time 2026-12-15 (same bytes at 2026-12-16), read 2026-12-18', XRULE)
L('42 CFR 412.433(g)', 'cfr412.433', '42 CFR 412.433(g) first sentence',
  '(g) Public reporting of IPFQR Program data. Data that an IPF submits to CMS for the IPFQR Program will be made publicly available on a CMS website after providing the IPF an opportunity to review the data to be made public.',
  T['cfr412.433'], 'eCFR point in time 2026-12-15 (same bytes at 2026-12-16), read 2026-12-18', XRULE)

# ── quotes: CMS guidance and code meanings ───────────────────────────────
G = {}
G['cmspage'] = b.quote('cmspage', 'CMS Psychiatric Hospitals web page, paragraph on accredited psychiatric hospitals',
                       'Psychiatric hospitals participating in Medicare and accredited by AoA or JCAHO under their hospital accreditation programs or under JCAHO’s consolidated standards for adult psychiatric facilities are deemed to meet the Medicare requirements for hospitals, with the exception of the special medical record and staffing requirements.',
                       'cms_guidance', T['cmspage'], XRULE)
ai = pdf_pages(b.doc_paths['ai2005'])
G['ai2005'] = b.quote('ai2005', 'Admin Info 20-05-Hospital/Psych, page 1', 'Currently, the SA surveys the hospital requirements in all non- deemed psychiatric hospitals as well as during validation and complaint surveys of deemed psychiatric hospitals.',
                      'cms_guidance', ai[0], PRULE)
qso = pdf_pages(b.doc_paths['qso2519'])
G['qso2519'] = b.quote('qso2519', 'QSO-25-19-ALL, page 1', 'This guidance does not apply to Accrediting Organization (AO) survey findings, except those related to surveys of Hospice and Home Health Agencies.',
                       'cms_guidance', qso[0], PRULE)
lay = pdf_pages(b.doc_paths['layout'])
C = {}
C['sub'] = b.quote('layout', 'PDF page 1 (hospital category 01, PRVDR_CTGRY_SBTYP_CD)', "04=Psychiatric 05=Rehabilitation", 'code_meaning', lay[0], PRULE)
C['sub2'] = b.quote('layout', 'PDF page 1 (hospital category 01, PRVDR_CTGRY_SBTYP_CD)', "24=Medicaid Only Children's Psychiatric 25=Medicaid Only Psychiatric Hospitals", 'code_meaning', lay[0], PRULE)
C['term'] = b.quote('layout', 'PDF page 28 (hospital category 01, PGM_TRMNTN_CD)', '00=ACTIVE PROVIDER 01=VOLUNTARY-MERGER, CLOSURE', 'code_meaning', lay[27], PRULE)
frm = ' '.join(pdf_pages(b.doc_paths['form2552'])); ins = ' '.join(pdf_pages(b.doc_paths['instr2552']))
C['hc15'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 15', '15 01500 Pharmacy', 'code_meaning', frm, PRULE)
C['hc73'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 73', '73 07300 Drugs Charged to Patients', 'code_meaning', frm, PRULE)
C['hccol7'] = b.quote('instr2552', 'section 4013, Worksheet A, column 7', 'Column 7--Adjust the amounts in column 5 by the amounts in column 6 (increase or decrease), and extend the net balances to column 7.', 'code_meaning', ins, PRULE)
C['hc40'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 40', '40 04000 Subprovider - IPF', 'code_meaning', frm, PRULE)   # v14
C['term05'] = b.quote('layout', 'PDF page 28 (hospital category 01, PGM_TRMNTN_CD)', '05=INVOLUNTARY-FAILURE TO MEET HEALTH/SAFETY REQ 06=INVOLUNTARY-FAILURE TO MEET AGREEMENT', 'code_meaning', lay[27], PRULE)
C['ctrl'] = b.quote('layout', 'PDF page 29 (hospital category 01, GNRL_CNTL_TYPE_CD)', '04=PRIVATE (FOR PROFIT) 05=FEDERAL 06=STATE 07=LOCAL', 'code_meaning', lay[28], PRULE)
C['acr'] = b.quote('layout', 'PDF page 32 (hospital category 01, ACRDTN_TYPE_CD)',
                   'Indicates an accrediting organization deeming the provider. If a provider is deemed by multiple accrediting organizations then the accrediting organization with the earliest active deeming effective date is displayed in this field.',
                   'code_meaning', lay[31], PRULE)
C['acr2'] = b.quote('layout', 'PDF page 32 (hospital category 01, ACRDTN_TYPE_CD)', 'VALUES: 0=NOT ACCREDITED 1=JC 2=AOA/HFAP 3=DNV 7=ACHC 9=CIHQ', 'code_meaning', lay[31], PRULE)
import zipfile as _z, xml.etree.ElementTree as _et
def xlsx_row_text(path, sheet_name, row_num):
    # minimal reader: shared strings + the named sheet, row text joined by ' | '
    z = _z.ZipFile(path); ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    sst = [norm(''.join(t.text or '' for t in si.iter('{%s}t' % ns['m']))) for si in _et.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', ns)]
    wb = _et.fromstring(z.read('xl/workbook.xml'))
    rels = _et.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    rid = [s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id') for s in wb.find('m:sheets', ns) if s.get('name') == sheet_name][0]
    target = [r.get('Target') for r in rels if r.get('Id') == rid][0].lstrip('/')
    sh = _et.fromstring(z.read(target if target.startswith('xl/') else 'xl/' + target))
    for row in sh.iter('{%s}row' % ns['m']):
        if row.get('r') == str(row_num):
            vals = []
            for c in row.findall('m:c', ns):
                v = c.find('m:v', ns); isv = c.find('m:is', ns)
                if c.get('t') == 's' and v is not None: vals.append(sst[int(v.text)])
                elif isv is not None: vals.append(norm(''.join(t.text or '' for t in isv.iter('{%s}t' % ns['m']))))
                elif v is not None: vals.append(v.text)
            return ' | '.join(vals)
    return ''
C['prtf'] = b.quote('dict', 'sheet M1, row 3', '4 | Psychiatric Residential Treatment Facility', 'code_meaning',
                    xlsx_row_text(b.doc_paths['dict'], 'M1', 3), 'found in the cell values of the cited sheet row, joined with " | "')
# v3 quotes
XROW = 'found in the cell values of the cited sheet row, joined with " | "'
C['psyunit'] = b.quote('layout', 'PDF page 41 (hospital category 01, PSYCH_UNIT_BED_CNT)',
                       'Description: Number of beds in a Prospective Payment System (PPS) -exempt psychiatric unit of a hospital. SAS Name: PSYCH_UNIT_BED_CNT', 'code_meaning', lay[40], PRULE)
gd = pdf_pages(b.doc_paths['samhsaguide'])
G['samhsa15'] = b.quote('samhsaguide', 'page 9, Table 3, state ID table', 'Washington 15', 'code_meaning', gd[8], PRULE)
tbp = pdf_pages(b.doc_paths['tb'])
G['tbeval'] = b.quote('tb', 'page 7, average monthly jail-based evaluation orders signed for July 2022-September 2026', 'o WSH: 450.4 o ESH: 101.0 o Both hospitals: 551.5', 'agency_figure', tbp[6], PRULE)
G['tbrest'] = b.quote('tb', 'page 7, average monthly restoration orders signed for July 2022-September 2026', 'o WSH: 113.9 o ESH: 32.4 o Both hospitals: 146.3', 'agency_figure', tbp[6], PRULE)
G['tbsteil'] = b.quote('tb', 'page 57, section on DSHS Behavioral Health & Treatment Center data', 'DSHS Behavioral Health & Treatment Center – Steilacoom Unit is presented in Table 16 below', 'agency_figure', tbp[56], PRULE)
jnote = xlsx_row_text(b.doc_paths['tbj'], 'Oct2026 In-Jail Fines Summary', 11)
inote = xlsx_row_text(b.doc_paths['tbi'], 'Inpatient Oct2026 Fines Summary', 10)
G['tbpdj'] = b.quote('tbj', 'sheet Oct2026 In-Jail Fines Summary, row 11, data note 3', 'Therefore, number of cases in this report represent the number of person-days for which fines are assessed.', 'agency_definition', jnote, XROW)
G['tbpdi'] = b.quote('tbi', 'sheet Inpatient Oct2026 Fines Summary, row 10, data note 3', 'Therefore, number of cases in this report represent the number of person-days for which fines are assessed.', 'agency_definition', inote, XROW)
G['tbfinej'] = b.quote('tbj', 'sheet Oct2026 In-Jail Fines Summary, row 11, data note 1',
                       'DSHS shall pay a fine for each day spent waiting in-jail beyond the shorter of a) fourteen days from their receipt of the court order for in-jail competency evaluation, or b) twenty-one days from the date the court order for in-jail competency evaluation was signed', 'agency_definition', jnote, XROW)

# ── records ──────────────────────────────────────────────────────────────
def rows(path):
    enc = 'utf-8-sig' if path.endswith('.csv') and '/pdc/' in path else 'latin-1'
    with open(path, encoding=enc, newline='') as f:
        yield from csv.DictReader(f)

POS_KEEP = ['PRVDR_NUM', 'FAC_NAME', 'ST_ADR', 'CITY_NAME', 'STATE_CD', 'ZIP_CD', 'PRVDR_CTGRY_CD', 'PRVDR_CTGRY_SBTYP_CD', 'PGM_TRMNTN_CD',
            'TRMNTN_EXPRTN_DT', 'CRTFCTN_DT', 'CRTFCTN_ACTN_TYPE_CD', 'ORGNL_PRTCPTN_DT', 'GNRL_CNTL_TYPE_CD', 'ACRDTN_TYPE_CD',
            'ACRDTN_EFCTV_DT', 'ACRDTN_EXPRTN_DT', 'BED_CNT', 'CRTFD_BED_CNT', 'CHOW_CNT', 'CHOW_DT']
b.columns_kept['cms_pos_psych_hospital'] = POS_KEEP
pos = {}
for r in rows(b.doc_paths['pos']):
    if r['PRVDR_CTGRY_CD'] == '01' and r['PRVDR_CTGRY_SBTYP_CD'] in PSY:
        f = {k: r[k] for k in POS_KEEP}
        pos[r['PRVDR_NUM']] = (f, b.record('cms_pos_psych_hospital', 'POS Q3 2026', r['PRVDR_NUM'], 'cms_ccn', r['FAC_NAME'], f, 'pos'))
active = {c: v for c, v in pos.items() if v[0]['PGM_TRMNTN_CD'] == '00'}
wa_all = {c: v for c, v in pos.items() if v[0]['STATE_CD'] == 'WA'}
wa = {c: v for c, v in active.items() if v[0]['STATE_CD'] == 'WA'}
deemed = {c: v for c, v in active.items() if v[0]['ACRDTN_TYPE_CD'] not in ('0', '')}
wa_deemed = {c: v for c, v in wa.items() if c in deemed}
stale = {c for c, v in deemed.items() if v[0]['ACRDTN_EXPRTN_DT'] and v[0]['ACRDTN_EXPRTN_DT'] < FILE_DATE}

PRTF_KEEP = ['prvdr_num', 'fac_name', 'st_adr', 'city_name', 'state_cd', 'zip_cd', 'prvdr_type_id', 'prvdr_sbtyp_id', 'pgm_trmntn_cd',
             'trmntn_exprtn_dt', 'crtfctn_dt', 'orgnl_prtcptn_dt', 'acrdtn_type_cd', 'control_type', 'bed_cnt', 'crtfd_bed_cnt', 'processing_date']
b.columns_kept['cms_iqies_prtf'] = PRTF_KEEP
prtf = {}
for r in rows(b.doc_paths['iqies']):
    if r['prvdr_type_id'] == '4':
        f = {k: r[k] for k in PRTF_KEEP}
        prtf[r['prvdr_num']] = (f, b.record('cms_iqies_prtf', 'POS iQIES Q3 2026', r['prvdr_num'], 'cms_ccn', r['fac_name'], f, 'iqies'))
if len(prtf) != sum(1 for r in rows(b.doc_paths['iqies']) if r['prvdr_type_id'] == '4'):
    b.flag('duplicate_prtf_ccn')

# v2: the other measures CMS publishes in the same file (readmission columns are left out: they carry a CMS category label)
IPF_MORE = ('SMD ', 'SUB-2', 'SUB-3', 'TOB-3', 'TR-1 ', 'FAPH', 'MedCont', 'IMM-2')
IPF_MEAS = ['SMD %', 'SUB-2 %', 'SUB-3 %', 'TOB-3 %', 'TR-1 %', 'FAPH-7 %', 'FAPH-30 %', 'MedCont %', 'IMM-2 %']
IPF_KEEP_BASE = ['Facility ID', 'Facility Name', 'City/Town', 'State', 'ZIP Code', 'County/Parish']
ipf = {}
for r in rows(b.doc_paths['ipf']):
    keep = IPF_KEEP_BASE + [k for k in r if (k.startswith(('HBIPS-2 Overall', 'HBIPS-3 Overall') + IPF_MORE) or k in ('Start Date', 'End Date', 'Flu Season Start Date', 'Flu Season End Date'))
                            and not k.startswith('READM')]
    f = {k: r[k] for k in keep}
    ipf[r['Facility ID']] = (f, b.record('cms_ipf_quality_facility', 'IPFQR 2026-10-19', r['Facility ID'], 'cms_ccn', r['Facility Name'], f, 'ipf', extra=V4LABEL))
b.columns_kept['cms_ipf_quality_facility'] = keep
area = {}
for r in rows(b.doc_paths['ipfs']):
    if r['State'] == 'WA':
        f = {k: r[k] for k in r if k == 'State' or 'HBIPS-2' in k or 'HBIPS-3' in k}
        area['WA'] = (f, b.record('cms_ipf_quality_area', 'IPFQR 2026-10-19', 'WA', 'usps_state', 'Washington', f, 'ipfs', extra=V4LABEL))
for r in rows(b.doc_paths['ipfn']):
    f = {k: r[k] for k in r if 'HBIPS-2' in k or 'HBIPS-3' in k}
    area['US'] = (f, b.record('cms_ipf_quality_area', 'IPFQR 2026-10-19', 'US', 'nation', 'United States', f, 'ipfn', extra=V4LABEL))
b.columns_kept['cms_ipf_quality_area'] = 'State plus every HBIPS-2 and HBIPS-3 column'

ENR_KEEP = ['ENROLLMENT ID', 'ENROLLMENT STATE', 'PROVIDER TYPE TEXT', 'NPI', 'CCN', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'DOING BUSINESS AS NAME',
            'INCORPORATION DATE', 'INCORPORATION STATE', 'ORGANIZATION TYPE STRUCTURE', 'PROPRIETARY NONPROFIT', 'CITY', 'STATE', 'ZIP CODE', 'SUBGROUP - PSYCHIATRIC']
b.columns_kept['cms_hospital_enrollment'] = ENR_KEEP
enr_all = [r for r in rows(b.doc_paths['enr']) if r['CCN'] in pos]
enr_by = collections.defaultdict(list)
for r in enr_all:
    enr_by[r['CCN']].append(r)
eid2ccn = {r['ENROLLMENT ID']: r['CCN'] for r in enr_all}
wa_enr = {}
for c in sorted(wa):
    for r in enr_by.get(c, []):
        f = {k: r[k] for k in ENR_KEEP}
        wa_enr.setdefault(c, []).append(b.record('cms_hospital_enrollment', '2026-11-12', c, 'cms_ccn', wa[c][0]['FAC_NAME'], f, 'enr'))

OWN_KEEP = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
            'ASSOCIATION DATE - OWNER', 'ORGANIZATION NAME - OWNER', 'DOING BUSINESS AS NAME - OWNER', 'CITY - OWNER', 'STATE - OWNER',
            'PERCENTAGE OWNERSHIP', 'CREATED FOR ACQUISITION - OWNER', 'CORPORATION - OWNER', 'LLC - OWNER', 'HOLDING COMPANY - OWNER',
            'INVESTMENT FIRM - OWNER', 'FOR PROFIT - OWNER', 'NON PROFIT - OWNER', 'PRIVATE EQUITY COMPANY - OWNER', 'REIT - OWNER',
            'CHAIN HOME OFFICE - OWNER', 'OWNED BY ANOTHER ORG OR IND - OWNER']
b.columns_kept['cms_hospital_owner_org'] = OWN_KEEP + ['(rows with TYPE - OWNER = I are carried in cms_hospital_owner_individual from v6)']
OWN_KEEP_I = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
              'ASSOCIATION DATE - OWNER', 'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER', 'TITLE - OWNER', 'CITY - OWNER', 'STATE - OWNER',
              'PERCENTAGE OWNERSHIP']
b.columns_kept['cms_hospital_owner_individual'] = OWN_KEEP_I + ['(no ADDRESS LINE 1 - OWNER, ADDRESS LINE 2 - OWNER or ZIP CODE - OWNER)']
own_active = [r for r in rows(b.doc_paths['own']) if r['ENROLLMENT ID'] in eid2ccn and eid2ccn[r['ENROLLMENT ID']] in active]
CTRL_ROLES = ('34', '35', '43')
org_rows = [r for r in own_active if r['TYPE - OWNER'] == 'O' and r['ROLE CODE - OWNER'] in CTRL_ROLES]
org_ccns, org_states = collections.defaultdict(set), collections.defaultdict(set)
for r in org_rows:
    c = eid2ccn[r['ENROLLMENT ID']]
    org_ccns[r['ORGANIZATION NAME - OWNER']].add(c); org_states[r['ORGANIZATION NAME - OWNER']].add(active[c][0]['STATE_CD'])
wa_own = collections.defaultdict(list)
for r in own_active:
    c = eid2ccn[r['ENROLLMENT ID']]
    if c in wa and r['TYPE - OWNER'] == 'O':
        f = {k: r[k] for k in OWN_KEEP}
        wa_own[c].append(b.record('cms_hospital_owner_org', '2026-11-12', c, 'cms_ccn', wa[c][0]['FAC_NAME'], f, 'own'))
wa_ind_rows = sum(1 for r in own_active if eid2ccn[r['ENROLLMENT ID']] in wa and r['TYPE - OWNER'] == 'I')
# v6: the individuals, named as CMS lists them (no street address or ZIP)
wa_ind = collections.defaultdict(list)
for r in sorted((r for r in own_active if eid2ccn[r['ENROLLMENT ID']] in wa and r['TYPE - OWNER'] == 'I'),
                key=lambda r: (eid2ccn[r['ENROLLMENT ID']], r['LAST NAME - OWNER'], r['FIRST NAME - OWNER'], r['ASSOCIATE ID - OWNER'], r['ROLE CODE - OWNER'])):
    c = eid2ccn[r['ENROLLMENT ID']]
    wa_ind[c].append(b.record('cms_hospital_owner_individual', '2026-11-12', c, 'cms_ccn', wa[c][0]['FAC_NAME'], {k: r[k] for k in OWN_KEEP_I}, 'own',
                              extra={'label': 'cms_owner_file_as_published'}))
wa_org_ctrl = [r for r in org_rows if eid2ccn[r['ENROLLMENT ID']] in wa]
pe_ccns = {eid2ccn[r['ENROLLMENT ID']] for r in own_active if r['PRIVATE EQUITY COMPANY - OWNER'] == 'Y'}
reit_ccns = {eid2ccn[r['ENROLLMENT ID']] for r in own_active if r['REIT - OWNER'] == 'Y'}

# OIG exclusion list, by NPI (an official identifier)
npis = {r['NPI'] for r in enr_all if r['NPI']}
leie_hits = [r for r in rows(b.doc_paths['leie']) if r['NPI'] in npis]

# name matches (shared detail, not identity)
nm = json.load(open(b.doc_paths['names']))
cms_owner_assoc = {r['ORGANIZATION NAME - OWNER']: r['ASSOCIATE ID - OWNER'] for r in own_active if r['TYPE - OWNER'] == 'O'}
canon_n = lambda s: re.sub(r'[^A-Z0-9 ]', '', ' '.join((s or '').upper().split())).strip()
assoc_by_canon = {canon_n(k): (k, v) for k, v in cms_owner_assoc.items()}
name_recs = []
for x in nm['fec_schedule_a']:
    for m in x['exact_matches']:
        cms_name, assoc = assoc_by_canon[canon_n(x['name_checked'])]
        f = {'source': 'FEC Schedule A', 'cms_name_as_listed': cms_name, 'api_name_as_listed': m['contributor_name'], 'api_entity_type': m['entity_type'],
             'recipient_committee_id': m['recipient_committee_id'], 'recipient_committee_name': m['recipient_committee_name'],
             'date': m['contribution_receipt_date'], 'amount_usd': m['contribution_receipt_amount'], 'fec_sub_id': m['sub_id'],
             'fec_image_number': m['image_number'], 'filing_pdf': m['pdf_url'], 'request': x['request']}
        name_recs.append(b.record('org_name_match', 'read 2026-12-18', assoc, 'cms_pecos_associate_id', cms_name, f, 'names',
                                  extra={'label': 'shared_detail_not_identity'}, layer='L2'))
for x in nm['regulations_gov']:
    for m in x['exact_matches']:
        cms_name, assoc = assoc_by_canon[canon_n(m['cms_name_equal'])]
        f = {'source': 'Regulations.gov comment', 'cms_name_as_listed': cms_name, 'api_name_as_listed': m['organization'],
             'comment_id': m['comment_id'], 'docket': m['docket'], 'date': m['posted_date'][:10], 'request': m['request']}
        rid = core.sha_s('org_name_match|' + json.dumps(f, sort_keys=True, ensure_ascii=False))
        if rid not in b.rec_by_id:
            name_recs.append(b.record('org_name_match', 'read 2026-12-18', assoc, 'cms_pecos_associate_id', cms_name, f, 'names',
                                      extra={'label': 'shared_detail_not_identity'}, layer='L2'))
fec_rows = sum(len(x['exact_matches']) for x in nm['fec_schedule_a'])
fec_cmte = sum(len(x['exact_matches']) for x in nm['fec_committees'])
regs_rows = len({m['comment_id'] for x in nm['regulations_gov'] for m in x['exact_matches']})

# HCRIS hospital cost reports (mental-health side of the shared pharmacy lane): lines as filed, blanks kept blank
import zipfile as _zf, io as _io
hc_rpt, hc_val = {}, collections.defaultdict(dict)
with _zf.ZipFile(b.doc_paths['hcris']) as z:
    names = {n.split('_')[-1].split('.')[0]: n for n in z.namelist()}
    for row in csv.reader(_io.TextIOWrapper(z.open(names['rpt']), encoding='latin-1')):
        if row[2] in wa_all:
            hc_rpt[row[0]] = row
    for row in csv.reader(_io.TextIOWrapper(z.open(names['nmrc']), encoding='latin-1')):
        if row[0] in hc_rpt and row[1] == 'A000000' and row[2] in ('01500', '07300') and row[3] == '00700':
            hc_val[row[0]][row[2]] = row[4]
HC_STATUS = {'1': 'as submitted', '2': 'settled without audit', '3': 'settled with audit', '4': 'reopened', '5': 'amended'}
hc = {}
for rn, row in sorted(hc_rpt.items(), key=lambda x: (x[1][2], x[1][5])):
    f = {'CCN': row[2], 'Report record number': rn, 'Fiscal year begin': row[5], 'Fiscal year end': row[6], 'Report status code': row[4],
         'Wkst A line 15 Pharmacy, col 7 net expenses for allocation': hc_val[rn].get('01500', ''),
         'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation': hc_val[rn].get('07300', '')}
    hc[rn] = (f, b.record('hcris_hosp_pharmacy_lines', 'HCRIS FY2024 (2552-10)', row[2], 'cms_ccn', wa_all[row[2]][0]['FAC_NAME'], f, 'hcris',
                         extra={'code_quote_ids': [C['hc15'], C['hc73'], C['hccol7']]}))
b.columns_kept['hcris_hosp_pharmacy_lines'] = 'report header fields and Worksheet A column 7 of lines 15 and 73 only; blank means no amount on that line, not zero'
hc_without = sorted(c for c in wa_all if c not in {v[0]['CCN'] for v in hc.values()})

# v3: WA general and critical access hospitals with psychiatric unit beds (POS)
UNIT_KEEP = ['PRVDR_NUM', 'FAC_NAME', 'ST_ADR', 'CITY_NAME', 'STATE_CD', 'ZIP_CD', 'PRVDR_CTGRY_CD', 'PRVDR_CTGRY_SBTYP_CD', 'PGM_TRMNTN_CD',
             'GNRL_CNTL_TYPE_CD', 'BED_CNT', 'PSYCH_UNIT_BED_CNT', 'PSYCH_UNIT_SW', 'PSYCH_UNIT_TRMNTN_CD']
b.columns_kept['cms_pos_psych_unit_hospital'] = UNIT_KEEP
def _int(x):
    return int(x) if (x or '').strip().isdigit() else 0
unit = {}
for r in rows(b.doc_paths['pos']):
    if r['STATE_CD'] == 'WA' and r['PRVDR_CTGRY_CD'] == '01' and r['PRVDR_CTGRY_SBTYP_CD'] not in PSY and r['PGM_TRMNTN_CD'] == '00' and _int(r['PSYCH_UNIT_BED_CNT']) > 0:
        f = {k: r[k] for k in UNIT_KEEP}
        unit[r['PRVDR_NUM']] = (f, b.record('cms_pos_psych_unit_hospital', 'POS Q3 2026', r['PRVDR_NUM'], 'cms_ccn', r['FAC_NAME'], f, 'pos',
                                            extra={'code_quote_ids': [C['psyunit']]}))
unit_ipf = sorted(c for c in unit if c in ipf); unit_noipf = sorted(c for c in unit if c not in ipf)
wa_stcah = cnt_ = collections.Counter(r['PRVDR_CTGRY_SBTYP_CD'] for r in rows(b.doc_paths['pos'])
                                       if r['STATE_CD'] == 'WA' and r['PRVDR_CTGRY_CD'] == '01' and r['PGM_TRMNTN_CD'] == '00')

# v3: QCOR CMS-2567 rows (from the WA extract of the QCOR file)
with open(b.doc_paths['qcorwa'], encoding='utf-8') as fh:
    QH = json.loads(fh.readline())['header']
    qrows = [dict(zip(QH, json.loads(l)), _row=i) for i, l in enumerate(fh, 1)]
qn = lambda t: int(t[1:]) if t[:1] == 'A' and t[1:].isdigit() else -1
QFAM = {'restraint or seclusion (A0154 to A0214)': lambda t: 154 <= qn(t) <= 214,
        'pharmaceutical services (A0489 to A0509)': lambda t: 489 <= qn(t) <= 509,
        'drug administration (A0405, A0406)': lambda t: t in ('A0405', 'A0406')}
fam_of = lambda t: next((k for k, fn in QFAM.items() if fn(t)), '')
q_psy = [r for r in qrows if r['CCN'] in wa_all]
q_psy_cit = [r for r in q_psy if r['Deficiency Tag Type'] != 'Memo']
q_unit = [r for r in qrows if r['CCN'] in unit]
q_unit_cit = [r for r in q_unit if r['Deficiency Tag Type'] != 'Memo']
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')
blocked = [n.strip().lower() for n in open(os.path.join(PRIV, 'blocked_names.txt')) if n.strip() and not n.startswith('#')]
Q_KEEP = ['CCN', 'Facility Name', 'Survey Date', 'Survey Type', 'Survey Event ID', 'Deficiency Tag', 'Deficiency Description', 'Deficiency Tag Type']
TXT = 'Statement of Deficiency Text (parts 1 to 4 joined)'
b.columns_kept['qcor_psych_citation'] = Q_KEEP + ['row number in the WA extract', TXT + ' (only for the three tag groups of T32; withheld when the name screen holds the row)']
q_rec, q_held = {}, []
for r in sorted(q_psy_cit, key=lambda r: r['_row']):
    f = {k: r[k] for k in Q_KEEP}
    f['row number in the WA extract'] = r['_row']
    extra = {'tag_group': fam_of(r['Deficiency Tag']) or 'other'}
    if fam_of(r['Deficiency Tag']):
        txt = ''.join(r.get(f'Statement of Deficiency Text (Part {i})', '') or '' for i in (1, 2, 3, 4)).strip()
        if HON.search(txt) or any(n in txt.lower() for n in blocked):
            extra['label'] = 'held: name screen (inspector text withheld)'; q_held.append(r['_row'])
        else:
            f[TXT] = txt
    q_rec[r['_row']] = b.record('qcor_psych_citation', 'QCOR 2010 to 2026 YTD', r['CCN'], 'cms_ccn', wa_all[r['CCN']][0]['FAC_NAME'], f, 'qcorwa', extra=extra)
q_fam_rows = [r for r in q_psy_cit if fam_of(r['Deficiency Tag'])]
def qblock(rs_all, rs_cit):
    return {'fam': {k: [sum(1 for r in rs_cit if fn(r['Deficiency Tag'])), len({r['CCN'] for r in rs_cit if fn(r['Deficiency Tag'])})] for k, fn in QFAM.items()}}
qpb, qub = qblock(q_psy, q_psy_cit), qblock(q_unit, q_unit_cit)
q_per_psy = collections.Counter(r['CCN'] for r in q_psy_cit)
UQ_KEEP = ['CCN', 'Citations, whole hospital', 'Restraint or seclusion citations (A0154 to A0214)', 'Pharmaceutical services citations (A0489 to A0509)',
           'Drug administration citations (A0405, A0406)', 'Survey events', 'First survey date', 'Last survey date']
b.columns_kept['qcor_unit_hospital_counts'] = UQ_KEEP + ['(counts over the whole hospital: the QCOR file does not separate the psychiatric unit)']
uq = {}
for c in sorted(unit):
    rs = [r for r in q_unit if r['CCN'] == c]; cs = [r for r in rs if r['Deficiency Tag Type'] != 'Memo']
    vals = [c, len(cs)] + [sum(1 for r in cs if fn(r['Deficiency Tag'])) for fn in QFAM.values()] + \
           [len({r['Survey Event ID'] for r in rs}), min((r['Survey Date'] for r in rs), default=''), max((r['Survey Date'] for r in rs), default='')]
    f = dict(zip(UQ_KEEP, vals))
    uq[c] = (f, b.record('qcor_unit_hospital_counts', 'QCOR 2010 to 2026 YTD', c, 'cms_ccn', unit[c][0]['FAC_NAME'], f, 'qcorwa'))

# v3: SAMHSA FindTreatment records (self-reported; no CCN or license number, never joined)
sm = json.load(open(b.doc_paths['samhsa']))
sm_wa = [x for x in sm['rows'] if x['state'] == 'WA']
SVC = {'FT': 'Facility Type', 'SET': 'Service Setting', 'TC': 'Type of Care', 'FOP': 'Facility Operation', 'LCA': 'License/Certification/Accreditation'}
def svc(x, code):
    return [t.strip() for s_ in x['services'] if s_['f2'] == code for t in s_['f3'].split(';') if t.strip()]
S_KEEP = ['locator row (as returned)', 'name1', 'name2', 'street1', 'city', 'state', 'zip'] + list(SVC.values())
b.columns_kept['samhsa_findtreatment_wa_mh'] = S_KEEP + ['(phone, intake, website, coordinates and the other service lists are left out)']
sm_rec = {}
for x in sm_wa:
    f = {'locator row (as returned)': x['_irow'], 'name1': x['name1'], 'name2': x['name2'] or '', 'street1': x['street1'], 'city': x['city'], 'state': x['state'], 'zip': x['zip']}
    for code, label in SVC.items():
        f[label] = '; '.join(svc(x, code))
    ent = f"samhsa: {x['name1']} | {x['name2'] or ''} | {x['street1']} | {x['city']}"
    sm_rec[x['_irow']] = (f, b.record('samhsa_findtreatment_wa_mh', 'read 2026-12-18', ent, 'samhsa_name_and_address_as_listed', x['name1'], f, 'samhsa',
                                      extra={'label': 'self_reported_to_samhsa_not_joined'}))
sm_ft = collections.Counter(t for x in sm_wa for t in svc(x, 'FT'))
sm_set = collections.Counter(t for x in sm_wa for t in svc(x, 'SET'))

# v3: WA DOH open-data facility credentials: counts only (rows hold applicants' names)
doh = json.load(open(b.doc_paths['doh']))
doh_c = collections.Counter((x['credentialtype'], x['status']) for x in doh)
b.columns_kept['wa_doh_credential_counts'] = ['Credential type', 'Status', 'Credential rows', '(no row-level field is carried: the rows hold applicants\' names or a placeholder, never a facility name)']
for (ct, st), n_ in sorted(doh_c.items()):
    b.record('wa_doh_credential_counts', 'read 2026-12-18', 'WA DOH open data qxh8-f4bd', 'open_data_dataset', 'Health Care Provider Credential Data',
             {'Credential type': ct, 'Status': st, 'Credential rows': n_}, 'doh')

# v3: DSHS Trueblood totals (summary sheets and published averages only)
b.columns_kept['dshs_trueblood_totals'] = 'published monthly averages and the fines summary rows only; no case sheet, court order, name or narrative is read into the bundle'
tb_rec = {}
for key, meas, q in (('eval', 'Average monthly jail-based competency evaluation orders signed, July 2022 to September 2026', G['tbeval']),
                     ('rest', 'Average monthly restoration orders signed, July 2022 to September 2026', G['tbrest'])):
    vals = re.findall(r'[\d.]+', next(x['quote_text'] for x in b.quotes if x['quote_id'] == q))
    f = {'Measure': meas, 'Western State Hospital': vals[0], 'Eastern State Hospital': vals[1], 'Both hospitals': vals[2]}
    tb_rec[key] = (f, b.record('dshs_trueblood_totals', 'report submitted 2026-11-30', 'DSHS Trueblood report 2026-11', 'agency_report', 'Trueblood monthly report', f, 'tb',
                              extra={'quote_ids': [q]}))
J_COLS = ['Person-days at $750', 'Dollars at $750', 'Person-days at $1,500', 'Dollars at $1,500', 'Person-days total', 'Dollars total']
I_COLS = ['Person-days at $500, inpatient evaluations', 'Dollars at $500, inpatient evaluations', 'Person-days at $500, restorations', 'Dollars at $500, restorations',
          'Person-days at $1,000, inpatient evaluations', 'Dollars at $1,000, inpatient evaluations', 'Person-days at $1,000, restorations', 'Dollars at $1,000, restorations',
          'Person-days total', 'Dollars total']
for key, dk, sheet, rows_, cols, q in (('jail', 'tbj', 'Oct2026 In-Jail Fines Summary', (7, 8, 9), J_COLS, G['tbpdj']), ('inpt', 'tbi', 'Inpatient Oct2026 Fines Summary', (7, 8, 9), I_COLS, G['tbpdi'])):
    for rn in rows_:
        cells = xlsx_row_text(b.doc_paths[dk], sheet, rn).split(' | ')
        f = {'Sheet': sheet, 'Site': cells[0]}
        f.update({c: int(v) for c, v in zip(cols, cells[1:])})
        tb_rec[(key, cells[0])] = (f, b.record('dshs_trueblood_totals', 'report submitted 2026-11-30', 'DSHS Trueblood report 2026-11', 'agency_report', 'Trueblood monthly report', f, dk,
                                              extra={'quote_ids': [q]}))

# ── v4: DRW report records (no report text), drug flags, Part D by drug, NPPES, links (counts only) ──
ROSTER = dict(sorted({**{c: v[0]['FAC_NAME'] for c, v in wa_all.items()}, **{c: v[0]['FAC_NAME'] for c, v in unit.items()}}.items()))
assert len(ROSTER) == 36, len(ROSTER)
G['ipfmeta'] = b.quote('ipfmeta', 'dataset description', 'This dataset includes provider-level data for quality measures included under the IPFQR program, including HBIPS, SUB, TOB, Transition Record (TR), Screening for Metabolic Disorders (SMD), FAPH, IMM, Readmissions (READM), and Medication Continuation',
                       'cms_guidance', norm(open(b.doc_paths['ipfmeta'], encoding='utf-8').read()), 'found in the metadata JSON text, whitespace collapsed')
def rows8(path):
    with open(path, encoding='utf-8-sig', newline='') as fh:
        return list(csv.DictReader(fh))
mth = pdf_pages(b.doc_paths['partdmeth'])
def mquote(text):
    pg = [i for i, t_ in enumerate(mth) if norm(text) in t_]
    if len(pg) != 1:
        raise core.BuildError('methodology quote not on exactly one page: ' + text[:60])
    return b.quote('partdmeth', f'Part D Prescribers methodological overview, PDF page {pg[0] + 1}', text, 'cms_guidance', mth[pg[0]], PRULE)
G['pdpde'] = mquote('with information on prescription drug events (PDEs) incurred by Medicare beneficiaries with a Part D prescription drug plan.')
G['pd11'] = mquote('Drugs for which an individual provider had fewer than 11 claims are also excluded from the detail data file.')
G['pdsup'] = mquote('are suppressed if the value is between 1 and 10')
drw_rec, drw_named, drw_pdf_n = [], {}, set()
for p in drw_pages:
    hit = set()
    for u in p['pdfs']:
        drw_pdf_n.add(u)
        t_ = ' '.join(subprocess.run(['pdftotext', P('drw', 'pdf', u.split('/wp-content/uploads/')[1].replace('/', '_')), '-'],
                                     capture_output=True, text=True, errors='replace', check=True).stdout.split()).upper()
        hit |= {c for c, nm_ in ROSTER.items() if re.search(r'(?<![A-Z])' + re.escape(nm_.upper()) + r'(?![A-Z])', t_)}
    if hit:
        drw_named[p['slug']] = sorted(hit)
    f = {'Report page': 'held' if p['held'] else p['url'], 'Title as listed': 'held: the title names a person subjected to the system' if p['held'] else p['title'],
         'Date published (as listed)': p['date'], 'PDFs linked': len(p['pdfs']), 'WA roster hospitals named by exact CMS POS name': ', '.join(sorted(hit))}
    eid = 'drw:held-' + str(sum(1 for x in drw_rec if x[0]['Report page'] == 'held') + 1) if p['held'] else 'drw:' + p['slug']
    drw_rec.append((f, b.record('drw_report', 'DRW reports page, read 2026-12-18', eid, 'drw_report_page', f['Title as listed'], f, 'drwidx' if p['held'] else 'drwp:' + p['slug'])))
b.columns_kept['drw_report'] = 'page, title, date, PDF count, roster hospitals named; no report text (the reports tell individual stories)'
ap_y, op_y, pair_n = set(), set(), set()
for r in rows8(b.doc_paths['geo']):
    if r['Prscrbr_Geo_Lvl'] == 'National':
        pr = (r['Brnd_Name'], r['Gnrc_Name']); pair_n.add(pr)
        if r['Antpsyct_Drug_Flag'] == 'Y': ap_y.add(pr)
        if r['Opioid_Drug_Flag'] == 'Y': op_y.add(pr)
op_mixed = sorted({g for _, g in op_y} & {g for bn, g in pair_n - op_y})
pd_all = pd_wa = 0; pd_ap, pd_ap_p, pd_op, pd_op_p = 0, set(), 0, set()
with open(b.doc_paths['npibn'], encoding='utf-8', newline='') as fh:
    rd = csv.reader(fh); hdr = next(rd); ix = {k: i for i, k in enumerate(hdr)}
    for r in rd:
        pd_all += 1
        if r[ix['Prscrbr_State_Abrvtn']] != 'WA':
            continue
        pd_wa += 1; pr = (r[ix['Brnd_Name']], r[ix['Gnrc_Name']])
        if pr in ap_y: pd_ap += 1; pd_ap_p.add(r[ix['Prscrbr_NPI']])
        if pr in op_y: pd_op += 1; pd_op_p.add(r[ix['Prscrbr_NPI']])
import io as _io, zipfile as _zf
TAX3 = ['2084P0800X', '363LP0808X', '207QG0300X']
zz = _zf.ZipFile(b.doc_paths['nppes'])
mem = [n for n in zz.namelist() if re.fullmatch(r'npidata_pfile_\d+-\d+\.csv', n)][0]
plm = [n for n in zz.namelist() if re.fullmatch(r'pl_pfile_\d+-\d+\.csv', n)][0]
npp, npp_wa = {}, set()
# v17: NPPES organization provider numbers with a NUCC mental health code, read in the same pass (key v0.19 provider_number spine)
ORG_IN = ['261QM0801X', '261QM0850X', '261QM0855X', '273R00000X', '283Q00000X', '320800000X', '322D00000X', '323P00000X']
ORG_LEFT = ['320600000X', '320700000X', '320900000X', '324500000X', '3245S0500X']
ORG_KEEP = (['NPI', 'Entity Type Code', 'Provider Organization Name (Legal Business Name)', 'Provider Other Organization Name',
             'Provider Other Organization Name Type Code', 'Provider Business Practice Location Address City Name',
             'Provider Business Practice Location Address State Name', 'Provider Business Practice Location Address Postal Code',
             'Provider Enumeration Date', 'Last Update Date', 'NPI Deactivation Date', 'NPI Reactivation Date']
            + [f'Healthcare Provider Taxonomy Code_{i}' for i in range(1, 16)] + [f'Healthcare Provider Primary Taxonomy Switch_{i}' for i in range(1, 16)]
            + ['Is Organization Subpart', 'Parent Organization LBN', 'Certification Date'])
_mdy = lambda s: (s[6:10] + s[0:2] + s[3:5]) if len(s) == 10 else ''
org_wa, org_left, org_inactive = {}, collections.Counter(), 0
with zz.open(mem) as fh:
    rd = csv.reader(_io.TextIOWrapper(fh, encoding='utf-8', newline='')); hdr = next(rd); ix = {k: i for i, k in enumerate(hdr)}
    tc = [ix[f'Healthcare Provider Taxonomy Code_{i}'] for i in range(1, 16)]
    tsw = [ix[f'Healthcare Provider Primary Taxonomy Switch_{i}'] for i in range(1, 16)]
    for r in rd:
        if r[ix['Entity Type Code']] == '1':
            hit = [t for t in TAX3 if t in {r[c] for c in tc}]
            if hit:
                npp[r[ix['NPI']]] = hit
                if r[ix['Provider Business Practice Location Address State Name']] == 'WA':
                    npp_wa.add(r[ix['NPI']])
        elif r[ix['Entity Type Code']] == '2' and r[ix['Provider Business Practice Location Address State Name']] == 'WA':
            held_ = {r[c] for c in tc if r[c]}
            if not (held_ & set(ORG_IN + ORG_LEFT)):
                continue
            d_, a_ = _mdy(r[ix['NPI Deactivation Date']]), _mdy(r[ix['NPI Reactivation Date']])
            if d_ and not (a_ and a_ >= d_):
                org_inactive += 1
                continue
            if held_ & set(ORG_IN):
                if r[ix['NPI']] in org_wa:
                    raise core.BuildError('NPI repeated in the NPPES file: ' + r[ix['NPI']])
                org_wa[r[ix['NPI']]] = ({k: r[ix[k]] for k in ORG_KEEP}, any(r[c] in ORG_IN and r[s] == 'Y' for c, s in zip(tc, tsw)))
            else:
                org_left.update(held_ & set(ORG_LEFT))
with zz.open(plm) as fh:
    rd = csv.reader(_io.TextIOWrapper(fh, encoding='utf-8', newline='')); hdr = next(rd); ix = {k: i for i, k in enumerate(hdr)}
    for r in rd:
        if r[ix['NPI']] in npp and r[ix['Provider Secondary Practice Location Address - State Name']] == 'WA':
            npp_wa.add(r[ix['NPI']])
addr = rows8(b.doc_paths['paddr']); offl = rows8(b.doc_paths['plinks']); pflag = rows8(b.doc_paths['pflag'])
addr_r = [x for x in addr if x['facility_ccn'] in ROSTER]; addr_h = [x for x in addr if x['facility_kind'] == 'nursing home']
nh_wa = [x for x in rows8(b.doc_paths['nh']) if x['State'] == 'WA']
off_r = [x for x in offl if x['facility_ccn'] in ROSTER]
tied_off, tied_addr = {x['prescriber_npi'] for x in off_r}, {x['prescriber_npi'] for x in addr_r}
tied = tied_off | tied_addr
fl_t = [x for x in pflag if x['Prscrbr_NPI'] in tied]

# ── v5: every WA Part D prescriber, and the lane's link and by-drug rows, as records (fields exactly as the lane published them) ──
pd_lane = rows8(b.doc_paths['pprescr'])
if len({x['Prscrbr_NPI'] for x in pd_lane}) != len(pd_lane):
    raise core.BuildError('NPI repeated in the Part D prescriber file')
OFF_LABEL = {'Reassignment': 'official_id_reassignment', 'Physician Assistant': 'official_id_physician_assistant_record'}
pname = lambda f, l: ' '.join(x for x in (f.strip(), l.strip()) if x)
for x in sorted(pd_lane, key=lambda x: x['Prscrbr_NPI']):
    b.record('partd_prescriber_2024', 'Part D Prescribers by Provider, data year 2024 (release 2026)', x['Prscrbr_NPI'], 'npi',
             pname(x['Prscrbr_First_Name'], x['Prscrbr_Last_Org_Name']), dict(x), 'pprescr', extra={'label': 'cms_part_d_as_published'})
for x in sorted(offl, key=lambda x: (x['prescriber_npi'], x['facility_ccn'])):
    if x['cms_record_type'] not in OFF_LABEL:
        raise core.BuildError('official-ID link with an unknown CMS record type: ' + x['cms_record_type'])
    b.record('prescriber_official_id_link', 'reassignment file 2026-12-01; enrollment files 2026-11-12', x['prescriber_npi'], 'npi',
             x['prescriber_name'], dict(x), 'plinks', extra={'label': OFF_LABEL[x['cms_record_type']]})
for x in sorted(addr, key=lambda x: (x['prescriber_npi'], x['facility_ccn'], x['nppes_location_kind'])):
    if x['link_basis'] != 'shared_detail':
        raise core.BuildError('address link without the shared_detail basis')
    b.record('prescriber_address_link', 'NPPES December 2026', x['prescriber_npi'], 'npi', x['name_in_nppes'], dict(x), 'paddr',
             extra={'label': 'shared_detail'})
for x in sorted(pflag, key=lambda x: (x['Prscrbr_NPI'], x['Brnd_Name'], x['Gnrc_Name'])):
    b.record('partd_by_drug_flagged_2024', 'Part D Prescribers by Provider and Drug, data year 2024 (release 2026)', x['Prscrbr_NPI'], 'npi',
             pname(x['Prscrbr_First_Name'], x['Prscrbr_Last_Org_Name']), dict(x), 'pflag', extra={'label': 'cms_flag_' + x['cms_drug_flag']})
num = lambda v: float(v) if v else 0.0

# ── v9: the exclusions spine. LEIE rows whose NPI equals a WA Part D prescriber's NPI, as records (by NPI only, never a name) ──
LEIE_NAMES = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME']   # v20 (key v0.25): the name fields as the OIG file prints them
LEIE_KEEP = LEIE_NAMES + ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
b.columns_kept['oig_leie_exclusion_prescriber'] = LEIE_KEEP + ['(UPIN, birth date and address left out)']
def leie_name(f):
    """key v0.25 name_as_listed_rule: the business name when the OIG list prints one; else LASTNAME, then FIRSTNAME and MIDNAME, a blank part dropped"""
    if f['BUSNAME'].strip():
        return f['BUSNAME'].strip()
    rest = ' '.join(x for x in (f['FIRSTNAME'].strip(), f['MIDNAME'].strip()) if x)
    return f['LASTNAME'].strip() + (', ' + rest if rest else '')
LEIE_TYPES = ['1128b4', '1128a1', '1128a3']
_pd_npis = {x['Prscrbr_NPI'] for x in pd_lane}
_pd_rid = {r['entity_id']: r['record_id'] for r in b.records if r['stream'] == 'partd_prescriber_2024'}
_leie_rx = sorted(({k: x[k] for k in LEIE_KEEP} for x in rows8(b.doc_paths['leie']) if x['NPI'] in _pd_npis),
                  key=lambda f: (f['NPI'], f['EXCLTYPE'], f['EXCLDATE']))
if any(f['REINDATE'].strip('0') or f['WAIVERDATE'].strip('0') for f in _leie_rx):
    raise core.BuildError('an LEIE row on the current list shows a reinstatement or waiver date: the report line would be wrong')
if {f['EXCLTYPE'] for f in _leie_rx} - set(LEIE_TYPES):
    raise core.BuildError('an exclusion type outside T62: ' + str(sorted({f['EXCLTYPE'] for f in _leie_rx} - set(LEIE_TYPES))))
leie_rx_recs = [b.record('oig_leie_exclusion_prescriber', 'LEIE UPDATED.csv (file modified 2026-12-10)', f['NPI'], 'npi', '', f, 'leie',
                         extra={'label': 'oig_list_as_published'}) for f in _leie_rx]
_iso = lambda d_: f'{d_[0:4]}-{d_[4:6]}-{d_[6:8]}'

# ── v6: owner-file individuals linked to WA prescribers by official ID; exact-name matches without an ID bridge kept as leads ──
own_psych_ind = [r for r in rows(b.doc_paths['own']) if r['ENROLLMENT ID'] in eid2ccn and r['TYPE - OWNER'] == 'I']
own_pacs = {r['ASSOCIATE ID - OWNER'] for r in own_psych_ind}
pac_npis = collections.defaultdict(set)
for x in rows(b.doc_paths['ppef']):
    if x['PECOS_ASCT_CNTL_ID'] in own_pacs and x['NPI']:
        pac_npis[x['PECOS_ASCT_CNTL_ID']].add(x['NPI'])
pd_by = {x['Prscrbr_NPI']: x for x in pd_lane}
hosp = lambda c: (pos[c][0]['FAC_NAME'], pos[c][0]['STATE_CD'], pos[c][0]['PGM_TRMNTN_CD'])
id_link_recs = []
for r in sorted(own_psych_ind, key=lambda r: (r['ASSOCIATE ID - OWNER'], r['ENROLLMENT ID'], r['ROLE CODE - OWNER'])):
    for n_ in sorted(pac_npis.get(r['ASSOCIATE ID - OWNER'], ())):
        if n_ not in pd_by:
            continue
        c = eid2ccn[r['ENROLLMENT ID']]
        f = {'Prscrbr_NPI': n_, 'Prscrbr_First_Name': pd_by[n_]['Prscrbr_First_Name'], 'Prscrbr_Last_Org_Name': pd_by[n_]['Prscrbr_Last_Org_Name'],
             'ASSOCIATE ID - OWNER': r['ASSOCIATE ID - OWNER'], 'FIRST NAME - OWNER': r['FIRST NAME - OWNER'], 'MIDDLE NAME - OWNER': r['MIDDLE NAME - OWNER'],
             'LAST NAME - OWNER': r['LAST NAME - OWNER'], 'ROLE CODE - OWNER': r['ROLE CODE - OWNER'], 'ROLE TEXT - OWNER': r['ROLE TEXT - OWNER'],
             'ASSOCIATION DATE - OWNER': r['ASSOCIATION DATE - OWNER'], 'ENROLLMENT ID': r['ENROLLMENT ID'], 'CCN': c,
             'Hospital name (POS)': hosp(c)[0], 'Hospital state (POS)': hosp(c)[1], 'Hospital termination code (POS)': hosp(c)[2],
             'NPIs for this PAC ID in the enrollment file': '; '.join(sorted(pac_npis[r['ASSOCIATE ID - OWNER']])),
             'link': 'the owner PAC ID in the CMS owner file is the PECOS associate control ID of this NPI in the Medicare provider enrollment file: the same person by official ID'}
        id_link_recs.append(b.record('prescriber_owner_official_id_link', 'owner file 2026-11-12; enrollment extract 2026-09-29', n_, 'npi',
                                     pname(pd_by[n_]['Prscrbr_First_Name'], pd_by[n_]['Prscrbr_Last_Org_Name']), f, 'ppef', extra={'label': 'official_id_pac_npi'}))
nm_ = lambda a, z: ' '.join((a + ' ' + z).upper().split())
pd_by_name = collections.defaultdict(list)
for x in pd_lane:
    pd_by_name[nm_(x['Prscrbr_First_Name'], x['Prscrbr_Last_Org_Name'])].append(x['Prscrbr_NPI'])
match_cat, lead_rows = collections.defaultdict(set), collections.defaultdict(list)
for r in own_psych_ind:
    for n_ in pd_by_name.get(nm_(r['FIRST NAME - OWNER'], r['LAST NAME - OWNER']), []):
        ids = pac_npis.get(r['ASSOCIATE ID - OWNER'], set())
        cat = 'id_same' if n_ in ids else ('id_other' if ids else 'no_id')
        match_cat[cat].add(n_)
        if cat == 'no_id':
            lead_rows[(n_, r['ASSOCIATE ID - OWNER'])].append(r)
m_same = match_cat['id_same']; m_lead = match_cat['no_id'] - m_same; m_ruled = match_cat['id_other'] - m_same - match_cat['no_id']
m_all = m_same | m_lead | m_ruled
lead_recs = []
for (n_, pac), rs in sorted(lead_rows.items()):
    if n_ not in m_lead:
        continue
    f = {'Prscrbr_NPI': n_, 'Prscrbr_First_Name': pd_by[n_]['Prscrbr_First_Name'], 'Prscrbr_Last_Org_Name': pd_by[n_]['Prscrbr_Last_Org_Name'],
         'ASSOCIATE ID - OWNER': pac, 'FIRST NAME - OWNER': ' / '.join(sorted({r['FIRST NAME - OWNER'] for r in rs})),
         'MIDDLE NAME - OWNER': ' / '.join(sorted({r['MIDDLE NAME - OWNER'] for r in rs if r['MIDDLE NAME - OWNER']})),
         'LAST NAME - OWNER': ' / '.join(sorted({r['LAST NAME - OWNER'] for r in rs})), 'Owner rows in the file': str(len(rs)),
         'Hospitals and roles in the owner file': '; '.join(sorted({f"{eid2ccn[r['ENROLLMENT ID']]} {hosp(eid2ccn[r['ENROLLMENT ID']])[1]} {r['ROLE TEXT - OWNER']}" for r in rs})),
         'ID check': 'this owner PAC ID has no row in the Medicare provider enrollment file (extract 2026-09-29), so no NPI can be compared',
         'link': 'same first and last name only; not shown to be the same person'}
    lead_recs.append(b.record('prescriber_owner_name_match', 'owner file 2026-11-12; Part D 2024', n_, 'npi',
                              pname(pd_by[n_]['Prscrbr_First_Name'], pd_by[n_]['Prscrbr_Last_Org_Name']), f, 'own', extra={'label': 'shared_detail_not_identity'}))
wa_ind_all = [r for c in wa_ind for r in wa_ind[c]]
wa_roles = collections.Counter(b.rec_by_id[r]['fields']['ROLE TEXT - OWNER'] for r in wa_ind_all)
ipf_lab = [r for r in b.records if r['stream'] in ('cms_ipf_quality_facility', 'cms_ipf_quality_area')]
assert all(r.get('label') == V4LABEL['label'] for r in ipf_lab)

# ── totals (report 01) ───────────────────────────────────────────────────
cnt = collections.Counter
wa_ctrl = cnt(v[0]['GNRL_CNTL_TYPE_CD'] for v in wa.values())
wa_term = {c: v for c, v in wa_all.items() if c not in wa}
ao = cnt(v[0]['ACRDTN_TYPE_CD'] for v in deemed.values())
term = cnt(v[0]['PGM_TRMNTN_CD'] for v in pos.values())
ipf_wa = [i for i, v in ipf.items() if v[0]['State'] == 'WA']
act_no_ipf = sorted(c for c in active if c not in ipf)
term_ipf = sorted(c for c in pos if c not in active and c in ipf)
prtf_act = {c: v for c, v in prtf.items() if v[0]['pgm_trmntn_cd'] == '00'}
rule_pos = 'POS hospital file, PRVDR_CTGRY_CD 01 and PRVDR_CTGRY_SBTYP_CD in 04, 24, 25'
b.total('T01', 'WA psychiatric hospital CCNs on the POS hospital file, all statuses', len(wa_all), 'hospitals (CCN)', rule_pos + '; STATE_CD WA', ['pos'])
b.total('T02', 'WA psychiatric hospitals active (termination code 00)', len(wa), 'hospitals (CCN)', 'T01 with PGM_TRMNTN_CD 00: ' + ', '.join(sorted(wa)), ['pos'])
b.total('T03', 'Beds listed (BED_CNT) at the active WA psychiatric hospitals', sum(int(v[0]['BED_CNT'] or 0) for v in wa.values()), 'beds', 'sum of BED_CNT over T02', ['pos'])
b.total('T04', 'WA active by ownership type code: private for-profit (04) / private not-for-profit (02) / state (06)', [wa_ctrl['04'], wa_ctrl['02'], wa_ctrl['06']], 'hospitals (CCN)', 'GNRL_CNTL_TYPE_CD over T02', ['pos', 'layout'])
b.total('T05', 'WA active deemed by an accrediting organization / of active (accreditation code ' + ', '.join(sorted({v[0]['ACRDTN_TYPE_CD'] for v in wa_deemed.values()})) + ' = ' + ', '.join(sorted({AO[v[0]['ACRDTN_TYPE_CD']] for v in wa_deemed.values()})) + ')',
        [len(wa_deemed), len(wa)], 'hospitals (CCN)', 'ACRDTN_TYPE_CD not 0 over T02', ['pos', 'layout'])
b.total('T06', 'WA psychiatric hospital CCNs terminated / of those code 05 involuntary health-safety / code 01 voluntary merger-closure',
        [len(wa_term), sum(1 for v in wa_term.values() if v[0]['PGM_TRMNTN_CD'] == '05'), sum(1 for v in wa_term.values() if v[0]['PGM_TRMNTN_CD'] == '01')], 'hospitals (CCN)', 'T01 with PGM_TRMNTN_CD not 00: ' + ', '.join(sorted(wa_term)), ['pos', 'layout'])
b.total('T07', 'National psychiatric hospital CCNs all statuses / active / jurisdictions with an active one', [len(pos), len(active), len({v[0]['STATE_CD'] for v in active.values()})], 'hospitals (CCN); jurisdictions', rule_pos, ['pos'])
b.total('T08', 'National active deemed / not deemed / deemed by The Joint Commission / DNV / CIHQ / ACHC', [len(deemed), len(active) - len(deemed), ao['1'], ao['3'], ao['9'], ao['7']], 'hospitals (CCN)', 'ACRDTN_TYPE_CD over active', ['pos', 'layout'])
b.total('T09', 'National psychiatric hospital CCNs with termination code 05 (involuntary, health/safety) / code 06 (involuntary, agreement)', [term['05'], term['06']], 'hospitals (CCN)', 'PGM_TRMNTN_CD over all statuses', ['pos', 'layout'])
b.total('T10', 'National active state-run (06) / of those deemed / active private for-profit (04)', [sum(1 for v in active.values() if v[0]['GNRL_CNTL_TYPE_CD'] == '06'), sum(1 for v in deemed.values() if v[0]['GNRL_CNTL_TYPE_CD'] == '06'), sum(1 for v in active.values() if v[0]['GNRL_CNTL_TYPE_CD'] == '04')], 'hospitals (CCN)', 'GNRL_CNTL_TYPE_CD over active', ['pos', 'layout'])
b.total('T11', 'IPF quality file facility rows national / WA / WA rows that are psychiatric hospitals / WA rows that are general-hospital psychiatric units', [len(ipf), len(ipf_wa), sum(1 for i in ipf_wa if i in pos), sum(1 for i in ipf_wa if i not in pos)], 'facility rows (CCN)', 'Facility ID joined to the POS psychiatric hospital CCNs', ['ipf', 'pos'])
b.total('T12', 'Active psychiatric hospitals with an IPF quality row / without one / WA without one', [len(active) - len(act_no_ipf), len(act_no_ipf), sum(1 for c in act_no_ipf if c in wa)], 'hospitals (CCN)', 'active CCN found as Facility ID', ['ipf', 'pos'])
b.total('T13', 'Terminated psychiatric hospital CCNs that still have an IPF quality row (measure period ' + next(iter(ipf.values()))[0].get('Start Date', '?') + ' to ' + next(iter(ipf.values()))[0].get('End Date', '?') + '); termination dates ' + ', '.join(f"{c} {ymd(pos[c][0]['TRMNTN_EXPRTN_DT'])}" for c in term_ipf),
        [len(term_ipf)], 'hospitals (CCN)', 'CCN with PGM_TRMNTN_CD not 00 found as Facility ID', ['ipf', 'pos'])
wa_a, us_a = area['WA'][0], area['US'][0]
b.total('T14', 'Hours of physical restraint (HBIPS-2) and seclusion (HBIPS-3) per 1,000 patient hours as CMS published them: WA state HBIPS-2 / WA state HBIPS-3 / national HBIPS-2 / national HBIPS-3',
        [wa_a['S HBIPS-2 Overall Rate Per 1000'], wa_a['S HBIPS-3 Overall Rate Per 1000'], us_a['N HBIPS-2 Overall Rate Per 1000'], us_a['N HBIPS-3 Overall Rate Per 1000']],
        'hours per 1,000 patient hours (CMS published value)', 'published state and national rows, values copied, not recomputed', ['ipfs', 'ipfn'])
b.total('T15', 'Psychiatric Residential Treatment Facilities on the iQIES POS file: national rows / active / states with an active one / WA rows', [len(prtf), len(prtf_act), len({v[0]['state_cd'] for v in prtf_act.values()}), sum(1 for v in prtf.values() if v[0]['state_cd'] == 'WA')], 'facilities (CCN); states', 'prvdr_type_id 4; active = pgm_trmntn_cd 00', ['iqies', 'dict'])
b.total('T16', 'Active psychiatric hospitals with a CMS enrollment row / of active / distinct organization owners (owner type O, roles 34, 35, 43) / of those named at hospitals in more than one state', [sum(1 for c in active if c in enr_by), len(active), len(org_ccns), sum(1 for s in org_states.values() if len(s) > 1)], 'hospitals (CCN); organizations', 'enrollment CCN; owner rows joined by ENROLLMENT ID; organization name as listed', ['enr', 'own'])
b.total('T17', 'WA active hospitals with organization owner rows / of active / distinct organizations / individual owner rows (named in T57)', [len({eid2ccn[r['ENROLLMENT ID']] for r in wa_org_ctrl}), len(wa), len({r['ORGANIZATION NAME - OWNER'] for r in wa_org_ctrl}), wa_ind_rows], 'hospitals (CCN); organizations; owner rows', 'roles 34, 35, 43 for organizations; individual rows counted only', ['enr', 'own'])
b.total('T18', 'Active psychiatric hospitals with any owner self-declared as a private-equity company / as a REIT', [len(pe_ccns), len(reit_ccns)], 'hospitals (CCN)', 'PRIVATE EQUITY COMPANY - OWNER = Y / REIT - OWNER = Y; a blank box proves nothing', ['own'])
b.total('T19', 'Psychiatric hospital enrollment NPIs checked against the OIG exclusion list / found there', [len(npis), len(leie_hits)], 'NPIs', 'exact NPI equality', ['enr', 'leie'])
b.total('T20', 'Exact organization-name matches: FEC Schedule A contributor rows / FEC committees naming the organization / Regulations.gov comments whose filer organization equals the name', [fec_rows, fec_cmte, regs_rows], 'records (shared_detail_not_identity)', 'punctuation-insensitive equality of organization names only', ['names'])
b.total('T21', 'Active deemed hospitals whose accreditation expiry date in the file is before 2026-10-01: national / WA', [len(stale), sum(1 for c in stale if c in wa)], 'hospitals (CCN)', 'ACRDTN_EXPRTN_DT before the file processing date; still counted as deemed', ['pos'])

# v2 totals (key v0.2)
wa_ipf_rows = [ipf[i][0] for i in sorted(ipf_wa)]
b.total('T22', 'WA IPF quality rows with a published value, per held measure: ' + ', '.join(m.replace(' %', '') for m in IPF_MEAS),
        [sum(1 for f in wa_ipf_rows if re.fullmatch(r'[0-9.]+', f.get(m, '') or '')) for m in IPF_MEAS], 'rows (of 18)', 'a numeric value in the measure column; blanks and footnoted rows not counted', ['ipf'])
wa_a0 = area['WA'][0]
b.total('T23', 'WA hours of physical restraint: CMS state file / sum of the 18 WA facility rows / 500064 Harborview',
        [wa_a0['S HBIPS-2 Overall Num'], f"{sum(float(f['HBIPS-2 Overall Num'] or 0) for f in wa_ipf_rows):.2f}", ipf['500064'][0]['HBIPS-2 Overall Num']],
        'hours', 'HBIPS-2 Overall Num as CMS published it; the state figure pools all 18 WA rows', ['ipfs', 'ipf'])
b.total('T24', 'WA hours of seclusion: CMS state file / sum of the 18 WA facility rows / 500064 Harborview / 504004 Eastern State',
        [wa_a0['S HBIPS-3 Overall Num'], f"{sum(float(f['HBIPS-3 Overall Num'] or 0) for f in wa_ipf_rows):.2f}", ipf['500064'][0]['HBIPS-3 Overall Num'], ipf['504004'][0]['HBIPS-3 Overall Num']],
        'hours', 'HBIPS-3 Overall Num as CMS published it; the state figure pools all 18 WA rows', ['ipfs', 'ipf'])
wa_stale = sorted(c for c in stale if c in wa)
b.total('T25', 'Active deemed WA psychiatric hospitals whose accreditation expiry field reads before 2026-10-01: ' + ', '.join(f"{c} {wa[c][0]['FAC_NAME']} (field reads {ymd(wa[c][0]['ACRDTN_EXPRTN_DT'])})" for c in wa_stale),
        len(wa_stale), 'hospitals (CCN)', 'ACRDTN_EXPRTN_DT before the file date; ACRDTN_TYPE_CD still names the accreditor, so it stays deemed', ['pos'])
b.total('T26', 'HCRIS FY2024 hospital cost reports (form 2552-10) for WA psychiatric hospital CCNs: reports / CCNs with a report; without one: ' + ', '.join(hc_without),
        [len(hc), len({v[0]['CCN'] for v in hc.values()})], 'reports / hospitals (CCN)', 'PRVDR_NUM in the RPT file equal to a WA psychiatric hospital CCN', ['hcris', 'pos'])
b.total('T27', 'Of those reports, ones with a value on Worksheet A column 7: line 15 Pharmacy / line 73 Drugs Charged to Patients',
        [sum(1 for v in hc.values() if v[0]['Wkst A line 15 Pharmacy, col 7 net expenses for allocation']), sum(1 for v in hc.values() if v[0]['Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'])],
        'reports', 'NMRC rows A000000, lines 01500 and 07300, column 00700; a hospital may carry drug costs on other lines', ['hcris', 'form2552', 'instr2552'])

# v3 totals (key v0.3)
ub = [_int(v[0]['PSYCH_UNIT_BED_CNT']) for v in unit.values()]
b.total('T28', 'WA active general and critical access hospitals with psychiatric unit beds (POS PSYCH_UNIT_BED_CNT above 0) / psychiatric unit beds listed / fewest / most',
        [len(unit), sum(ub), min(ub), max(ub)], 'hospitals (CCN); beds', 'POS hospital file, STATE_CD WA, PRVDR_CTGRY_CD 01, subtype not 04/24/25, PGM_TRMNTN_CD 00, PSYCH_UNIT_BED_CNT above 0', ['pos', 'layout'])
b.total('T29', 'WA places with Medicare-certified inpatient psychiatric beds: active psychiatric hospitals / general hospitals with psychiatric unit beds / together',
        [len(wa), len(unit), len(wa) + len(unit)], 'hospitals (CCN)', 'T02 beside T28; no CCN is in both', ['pos'])
b.total('T30', 'Of the 24 general hospitals with psychiatric unit beds: with a row in the CMS psychiatric quality file / without one: ' + ', '.join(unit_noipf),
        [len(unit_ipf), len(unit_noipf)], 'hospitals (CCN)', 'T28 CCN found as Facility ID in the IPF quality file; the files do not say why a CCN has no row', ['pos', 'ipf'])
b.total('T31', 'QCOR hospital CMS-2567 file, the 12 WA psychiatric hospital CCNs: rows / memo rows / citations / CCNs with a citation / condition-level citations / survey events',
        [len(q_psy), len(q_psy) - len(q_psy_cit), len(q_psy_cit), len({r['CCN'] for r in q_psy_cit}), sum(1 for r in q_psy_cit if r['Deficiency Tag Type'] == 'Condition'),
         len({(r['CCN'], r['Survey Event ID']) for r in q_psy})], 'rows; citations; hospitals (CCN); survey events',
        'CCN in T01; a citation is a row whose Deficiency Tag Type is not Memo', ['qcor', 'qcorwa'])
b.total('T32', 'QCOR, WA psychiatric hospital CCNs: restraint or seclusion citations (A0154 to A0214) / hospitals; pharmaceutical services (A0489 to A0509) / hospitals; drug administration (A0405, A0406) / hospitals',
        [v for pair in qpb['fam'].values() for v in pair], 'citations / hospitals (CCN)', 'tag ranges of the CMS hospital tag list as the QCOR file carries them', ['qcor', 'qcorwa'])
b.total('T33', 'QCOR survey dates at the WA psychiatric hospital CCNs: first / last', [min(r['Survey Date'] for r in q_psy), max(r['Survey Date'] for r in q_psy)],
        'survey dates', 'Survey Date over the T31 rows; the file starts in 2010', ['qcorwa'])
b.total('T34', 'QCOR at the 24 general hospitals with psychiatric unit beds, whole hospital (the file does not separate the unit): citations / hospitals with a citation / restraint or seclusion / pharmaceutical services / drug administration',
        [len(q_unit_cit), len({r['CCN'] for r in q_unit_cit})] + [pair[0] for pair in qub['fam'].values()], 'citations (whole hospital)',
        'CCN in T28; every citation filed under the hospital CCN, whatever ward it concerns', ['qcor', 'qcorwa'])
b.total('T35', 'SAMHSA FindTreatment.gov, Washington mental health search (state ID 15, sType mh): records returned / with state WA / WA records with a facility type / without one',
        [sm['recordCount'], len(sm_wa), sum(1 for x in sm_wa if svc(x, 'FT')), sum(1 for x in sm_wa if not svc(x, 'FT'))], 'records (self-reported to SAMHSA)',
        'one API call, pageSize 2000, totalPages 1; records outside WA are counted, not carried', ['samhsa', 'samhsaguide'])
FT_ORDER = ['Psychiatric hospital', 'Separate inpatient psychiatric unit of a general hospital', 'Residential treatment center (RTC) for adults', 'Residential treatment center (RTC) for children',
            'Veterans Affairs Medical Center or other VA healthcare facility', 'Community mental health center', 'Outpatient mental health facility',
            'Multi-setting mental health facility (e.g., non-hospital residential plus either outpatient and/or partial hospitalization/day treatment)',
            'Partial hospitalization/day treatment', 'Other residential treatment facility']
b.total('T36', 'SAMHSA WA records by facility type: psychiatric hospital / separate inpatient psychiatric unit of a general hospital / residential treatment center for adults / for children / VA facility / community mental health center / outpatient mental health facility / multi-setting / partial hospitalization or day treatment / other residential',
        [sm_ft[t] for t in FT_ORDER], 'records', 'Facility Type service list as SAMHSA returns it; a record can list two types', ['samhsa'])
SET_ORDER = ['Hospital inpatient/24-hour hospital inpatient', 'Residential/24-hour residential', 'Partial hospitalization/day treatment', 'Outpatient']
b.total('T37', 'SAMHSA WA records by service setting: hospital inpatient / residential / partial hospitalization or day treatment / outpatient (a record can list several)',
        [sm_set[t] for t in SET_ORDER], 'records', 'Service Setting service list as SAMHSA returns it', ['samhsa'])
dc = lambda t, st: doh_c[(t, st)]
b.total('T38', 'WA DOH open data (data.wa.gov qxh8-f4bd), facility credential rows, partial: all rows / behavioral health agency active / pending / closed; branch sites active; residential treatment facility licenses active; tribal attestations active (agency / residential treatment); acute hospital licenses active',
        [len(doh), dc('Behavioral Health Agency', 'Active'), dc('Behavioral Health Agency', 'Pending'), dc('Behavioral Health Agency', 'Closed'),
         dc('Behavioral Health Agency Branch Site', 'Active'), dc('Residential Treatment Facility License', 'Active'), dc('Behavioral Health Agency Tribal Attestation', 'Active'),
         dc('Residential Treatment Facility Tribal Attestation', 'Active'), dc('Hospital Acute Care License', 'Active')], 'credential rows',
        'CredentialType and Status as DOH publishes them; the file holds only credentials entered in DOH\'s newer system and carries no facility name', ['doh', 'dohmeta'])
b.total('T39', 'Acute hospital licenses active in the DOH open data / active WA short-term and critical access hospitals on the CMS POS file',
        [dc('Hospital Acute Care License', 'Active'), wa_stcah['01'] + wa_stcah['11']], 'credential rows / hospitals (CCN)',
        'POS hospital subtypes 01 (short term) and 11 (critical access), active', ['doh', 'pos'])
te, tr = tb_rec['eval'][0], tb_rec['rest'][0]
b.total('T40', 'DSHS Trueblood report (submitted November 30, 2026), average monthly court orders signed July 2022 to September 2026 as DSHS published them: jail-based competency evaluations Western State / Eastern State / both; restoration Western State / Eastern State / both',
        [te['Western State Hospital'], te['Eastern State Hospital'], te['Both hospitals'], tr['Western State Hospital'], tr['Eastern State Hospital'], tr['Both hospitals']],
        'court orders per month (DSHS published value)', 'values copied from the report, page 7, not recomputed', ['tb'])
jw, je = tb_rec[('jail', 'WESTERN STATE HOSPITAL')][0], tb_rec[('jail', 'EASTERN STATE HOSPITAL')][0]
b.total('T41', 'DSHS in-jail competency evaluation contempt fines, October 2026: person-days at $750 / dollars / person-days at $1,500 / dollars / total person-days / total dollars (Western State; Eastern State ' + str(je['Person-days total']) + ')',
        [jw[c] for c in J_COLS], 'person-days; dollars', 'Appendix J summary sheet; DSHS counts each person on each day past the deadline once', ['tbj'])
it = tb_rec[('inpt', 'STATE HOSPITAL TOTAL')][0]
b.total('T42', 'DSHS inpatient competency contempt fines, October 2026 (people waiting in jail for admission): total person-days / total dollars',
        [it['Person-days total'], it['Dollars total']], 'person-days; dollars', 'Appendix I summary sheet, state hospital total row', ['tbi'])
b.total('T43', "QCOR citation rows carried as records at the WA psychiatric hospital CCNs / of those in the three tag groups of T32, which carry the inspectors' text unless the name screen holds it",
        [len(q_rec), len(q_fam_rows)], 'citations', f'rows held by the name screen: {len(q_held)}', ['qcorwa'])
# v4 totals (key v0.4)
b.total('T44', 'Disability Rights Washington (the WA protection and advocacy system) reports page, read 2026-12-18: report pages / PDFs linked from them / reports whose PDFs name a WA roster hospital by its exact CMS POS name / roster hospitals so named',
        [len(drw_pages), len(drw_pdf_n), len(drw_named), len({c for v in drw_named.values() for c in v})], 'reports; PDFs; hospitals (CCN)',
        'roster = the 12 WA psychiatric hospital CCNs and the 24 general hospitals with psychiatric unit beds; PDF text by poppler pdftotext, whitespace collapsed, name matched in capitals between non-letters; hospitals named: '
        + ', '.join(sorted({c for v in drw_named.values() for c in v})), ['drwidx'])
b.total('T45', 'CMS drug flags in Part D Prescribers by Geography and Drug 2024, national rows: brand and generic pairs flagged antipsychotic / generics among them / pairs flagged opioid / generics among them / pairs flagged both',
        [len(ap_y), len({g for _, g in ap_y}), len(op_y), len({g for _, g in op_y}), len(ap_y & op_y)], 'brand and generic pairs; generics',
        'Antpsyct_Drug_Flag or Opioid_Drug_Flag = Y, read at the brand and generic pair because ' + ' and '.join(op_mixed) + ' carry Y on some pairs and N on others', ['geo'])
b.total('T46', 'Part D Prescribers by Provider and Drug 2024 (outpatient and discharge prescriptions under Medicare drug plans, not ward orders): rows national / rows with a WA prescriber / WA rows CMS flags antipsychotic / WA prescribers with one / WA rows CMS flags opioid / WA prescribers with one',
        [pd_all, pd_wa, pd_ap, len(pd_ap_p), pd_op, len(pd_op_p)], 'rows; prescribers (NPI)', 'Prscrbr_State_Abrvtn WA; flags as in T45; prescriber rows: T53 to T56', ['npibn', 'geo'])
b.total('T47', 'NPPES December 2026, individual providers with taxonomy 2084P0800X (psychiatry), 363LP0808X (psychiatric/mental health nurse practitioner) or 207QG0300X (geriatric medicine) in any taxonomy slot: national / with a WA practice location (primary or secondary) / WA with 2084P0800X / with 363LP0808X / with 207QG0300X',
        [len(npp), len(npp_wa)] + [sum(1 for n in npp_wa if t in npp[n]) for t in TAX3], 'individuals (NPI)', 'Entity Type Code 1; taxonomy slots 1 to 15; WA = a primary or secondary practice location in WA', ['nppes'])
b.total('T48', 'Address matches between those WA individuals and the 36 roster hospitals (address key in the prescriber section): roster hospitals with a match / matches / distinct individuals',
        [len({x['facility_ccn'] for x in addr_r}), len(addr_r), len({x['prescriber_npi'] for x in addr_r})], 'hospitals (CCN); matches; individuals (NPI)', 'shared_detail only; a shared address is not proof of employment', ['paddr', 'nppes', 'pos'])
b.total('T49', 'The same address key against the WA nursing homes in the CMS provider file (November 2026): homes / homes with a match / matches',
        [len(nh_wa), len({x['facility_ccn'] for x in addr_h}), len(addr_h)], 'homes (CCN); matches', 'Provider Address and City/Town; shared_detail only', ['paddr', 'nh'])
b.total('T50', 'Official-ID links (pharmacy lane, facility enrollment ASSOCIATE ID = reassignment Group PAC ID) that land on a roster hospital: links / hospitals / distinct prescribers / record type Reassignment / record type Physician Assistant',
        [len(off_r), len({x['facility_ccn'] for x in off_r}), len(tied_off), sum(1 for x in off_r if x['cms_record_type'] == 'Reassignment'), sum(1 for x in off_r if x['cms_record_type'] == 'Physician Assistant')],
        'links; hospitals (CCN); prescribers (NPI)', 'record type meanings from the CMS data dictionary; of the roster, only the psychiatric hospitals are linked (general hospitals are not)', ['plinks'])
b.total('T51', 'Prescribers tied to a roster hospital by official ID or by address: prescribers / tied both ways / their WA Part D rows CMS flags antipsychotic or opioid / prescribers with such a row / antipsychotic rows / opioid rows',
        [len(tied), len(tied_off & tied_addr), len(fl_t), len({x['Prscrbr_NPI'] for x in fl_t}), sum(1 for x in fl_t if 'antipsychotic' in x['cms_drug_flag']), sum(1 for x in fl_t if 'opioid' in x['cms_drug_flag'])],
        'prescribers (NPI); rows', f"rows copied as CMS publishes them; {sum(1 for x in fl_t if x['GE65_Tot_Clms'] == '')} of them have a blank age-65-and-over claim count (CMS suppression, never zero)", ['pflag', 'plinks', 'paddr'])
b.total('T52', 'CMS psychiatric quality records carrying the label facility_self_reported_unverified: facility rows / WA facility rows / state and national rows',
        [sum(1 for r in ipf_lab if r['stream'] == 'cms_ipf_quality_facility'), sum(1 for r in ipf_lab if r['stream'] == 'cms_ipf_quality_facility' and r['fields']['State'] == 'WA'),
         sum(1 for r in ipf_lab if r['stream'] == 'cms_ipf_quality_area')], 'rows', 'every record of both quality streams; the facility reports, CMS publishes (42 CFR 412.433(d), (g))', ['ipf', 'ipfs', 'ipfn'])
b.total('T53', 'WA prescribers with Medicare Part D claims in 2024, carried as records: prescribers / opioid claim count shown (11 or more) / opioid claim count blank (CMS suppression, 1 to 10) / antipsychotic claim count for patients 65 and over shown (11 or more) / that count blank (CMS suppression)',
        [len(pd_lane), sum(1 for x in pd_lane if num(x['Opioid_Tot_Clms']) > 0), sum(1 for x in pd_lane if x['Opioid_Tot_Clms'] == ''),
         sum(1 for x in pd_lane if num(x['Antpsyct_GE65_Tot_Clms']) > 0), sum(1 for x in pd_lane if x['Antpsyct_GE65_Tot_Clms'] == '')],
        'prescribers (NPI)', 'every row of the pharmacy lane file, fields as published; CMS shows 0 as 0 and leaves a value from 1 to 10 blank', ['pprescr'])
b.total('T54', 'Official-ID link records (reassignment Group PAC ID = facility enrollment ASSOCIATE ID): links / prescribers / facilities / CMS record type Reassignment / Physician Assistant',
        [len(offl), len({x['prescriber_npi'] for x in offl}), len({x['facility_ccn'] for x in offl}),
         sum(1 for x in offl if x['cms_record_type'] == 'Reassignment'), sum(1 for x in offl if x['cms_record_type'] == 'Physician Assistant')],
        'links; prescribers (NPI); facilities (CCN)', 'psychiatric hospitals and nursing homes; record type meanings from the CMS data dictionary', ['plinks'])
b.total('T55', 'Address link records (shared_detail): links / individuals / facilities / labeled shared_detail',
        [len(addr), len({x['prescriber_npi'] for x in addr}), len({x['facility_ccn'] for x in addr}), sum(1 for x in addr if x['link_basis'] == 'shared_detail')],
        'links; individuals (NPI); facilities (CCN)', 'roster hospitals and WA nursing homes; a shared address is not proof the person practices there', ['paddr'])
b.total('T56', 'Part D by-drug records CMS flags antipsychotic or opioid, for prescribers linked to a facility: rows / prescribers / antipsychotic / opioid / blank age-65-and-over claim count',
        [len(pflag), len({x['Prscrbr_NPI'] for x in pflag}), sum(1 for x in pflag if x['cms_drug_flag'] == 'antipsychotic'),
         sum(1 for x in pflag if x['cms_drug_flag'] == 'opioid'), sum(1 for x in pflag if x['GE65_Tot_Clms'] == '')],
        'rows; prescribers (NPI)', 'rows copied as CMS publishes them; a blank stays blank', ['pflag'])
b.total('T57', 'Individual owner records for the active WA psychiatric hospitals (CMS hospital owner file 2026-11-12, TYPE - OWNER = I): rows / people (owner PAC ID) / hospitals',
        [len(wa_ind_all), len({b.rec_by_id[r]['fields']['ASSOCIATE ID - OWNER'] for r in wa_ind_all}), len(wa_ind)],
        'rows; people (PAC ID); hospitals (CCN)', 'named as CMS lists them, with role and association date; no street address or ZIP', ['own', 'enr', 'pos'])
b.total('T58', 'Psychiatric hospital owner-file individuals, all states and statuses: people / with an NPI in the Medicare provider enrollment file / of them WA Part D prescribers (official-ID link) / link records',
        [len(own_pacs), len(pac_npis), len({b.rec_by_id[r]['entity_id'] for r in id_link_recs}), len(id_link_recs)],
        'people (PAC ID); prescribers (NPI); records', 'owner PAC ID = PECOS_ASCT_CNTL_ID; the NPI on that enrollment row is the person', ['own', 'ppef', 'pprescr'])
b.total('T59', "WA Part D prescribers whose first and last name equal an owner-file individual's: prescribers / ID-confirmed / ruled out by ID / no ID bridge (same-name leads) / lead records",
        [len(m_all), len(m_same), len(m_ruled), len(m_lead), len(lead_recs)],
        'prescribers (NPI); records', 'each prescriber counted once: ID-confirmed first, then same-name lead, then ruled out (every same-name owner PAC ID leads to other NPIs)', ['own', 'ppef', 'pprescr'])

# v7 (key v0.8): the ownership spine, counted here from the records; the files themselves come from slice_parts.py
OWNER_STREAMS = ('cms_hospital_owner_individual', 'cms_hospital_owner_org')
_own_recs = [r for r in b.records if r['stream'] in OWNER_STREAMS]
_nm_recs = [r for r in b.records if r['stream'] == 'prescriber_owner_name_match']
b.total('T60', 'Explorer files (ownership spine): spine rows / official-ID owner rows / name-only rows (admin) / owner associate IDs / hospitals (CCN) with owner rows / records_spine rows',
        [len(_own_recs) + len(_nm_recs), len(_own_recs), len(_nm_recs), len({r['fields']['ASSOCIATE ID - OWNER'] for r in _own_recs}),
         len({r['entity_id'] for r in _own_recs}), len(_own_recs) + len(_nm_recs)],
        'spine rows; owner IDs; hospitals (CCN)', 'one public row per owner record keyed by ASSOCIATE ID - OWNER; one admin row per same-name lead keyed by the prescriber NPI, never by an owner ID', ['own', 'pprescr'])
# v9 (key v0.10): the exclusions spine, counted against the WA Part D prescribers (T53)
_xd = sorted(f['EXCLDATE'] for f in _leie_rx)
b.total('T61', 'WA Part D prescribers (T53) checked against the current federal exclusion list (HHS OIG LEIE) by NPI: prescribers checked / on the list / earliest exclusion date / latest exclusion date',
        [len(pd_lane), len({f['NPI'] for f in _leie_rx}), _iso(_xd[0]), _iso(_xd[-1])], 'prescribers (NPI); exclusion dates as the list prints them',
        'exact NPI equality between a WA Part D prescriber and an LEIE row; never a name; current list only', ['pprescr', 'leie'])
b.total('T62', 'Exclusion type on those LEIE rows, as the list prints it, ' + ' / '.join(LEIE_TYPES),
        [sum(1 for f in _leie_rx if f['EXCLTYPE'] == c_) for c_ in LEIE_TYPES], 'LEIE rows (1 per prescriber)',
        'EXCLTYPE as printed on each T61 row', ['leie'])
# v11 (key v0.12): the prescriber spine, one row per official-ID link record at a roster hospital (the same records as T50)
_roster11 = set(wa) | set(unit)
_plink_recs = sorted((r for r in b.records if r['stream'] == 'prescriber_official_id_link' and r['fields']['facility_ccn'] in _roster11),
                     key=lambda r: (r['fields']['prescriber_npi'], r['fields']['facility_ccn']))
if len(_plink_recs) != len(off_r) or len({(r['fields']['prescriber_npi'], r['fields']['facility_ccn']) for r in _plink_recs}) != len(_plink_recs):
    raise core.BuildError('prescriber spine rows must be exactly the T50 links, one per (NPI, CCN)')
b.total('T63', 'Explorer files (prescriber spine): spine rows / official-ID rows / name-only rows / distinct prescribers (NPI) / hospitals (CCN) with rows / roster hospitals (T29)',
        [len(_plink_recs), len(_plink_recs), 0, len({r['fields']['prescriber_npi'] for r in _plink_recs}), len({r['fields']['facility_ccn'] for r in _plink_recs}), len(_roster11)],
        'spine rows; prescribers (NPI); hospitals (CCN)', 'one public row per T50 link record, keyed by the prescriber NPI, pointing at the hospital CCN; address links never', ['plinks'])
# v13 (key v0.15): the public money spine over the sealed cost report records (Prism explorer-public-money-spine 45e711f)
# v14 (key v0.16): plus the FY2024 cost reports of the general hospitals with psychiatric unit beds, whole hospital, as their own records
U15, U73, U40 = ('Wkst A line 15 Pharmacy, col 7 net expenses for allocation', 'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation',
                 'Wkst A line 40 Subprovider - IPF, col 7 net expenses for allocation')
_u_rpt, _u_val = {}, collections.defaultdict(dict)
with _zf.ZipFile(b.doc_paths['hcris']) as z:
    for row in csv.reader(_io.TextIOWrapper(z.open(names['rpt']), encoding='latin-1')):
        if row[2] in unit:
            _u_rpt[row[0]] = row
    for row in csv.reader(_io.TextIOWrapper(z.open(names['nmrc']), encoding='latin-1')):
        if row[0] in _u_rpt and row[1] == 'A000000' and row[2] in ('01500', '07300', '04000') and row[3] == '00700':
            _u_val[row[0]][row[2]] = row[4]
_unit_hc = {}
for rn, row in sorted(_u_rpt.items(), key=lambda x: (x[1][2], x[1][5])):
    f = {'CCN': row[2], 'Report record number': rn, 'Fiscal year begin': row[5], 'Fiscal year end': row[6], 'Report status code': row[4],
         U15: _u_val[rn].get('01500', ''), U73: _u_val[rn].get('07300', ''), U40: _u_val[rn].get('04000', '')}
    _unit_hc[rn] = (f, b.record('hcris_unit_hospital_cost_report_lines', 'HCRIS FY2024 (2552-10)', row[2], 'cms_ccn', unit[row[2]][0]['FAC_NAME'], f, 'hcris',
                                extra={'label': 'whole_hospital_not_psych_unit', 'code_quote_ids': [C['hc15'], C['hc73'], C['hc40'], C['hccol7']]}))
b.columns_kept['hcris_unit_hospital_cost_report_lines'] = ('report header fields and Worksheet A column 7 of lines 15, 73 and 40 only; the amounts cover the whole hospital, '
                                                           'not the psychiatric unit alone; blank means no amount on that line, not zero')
_money_ids = {rid for f, rid in hc.values() if f['CCN'] in _roster11} | {rid for f, rid in _unit_hc.values()}
if (len(_money_ids) != len(hc) + len(_unit_hc) or any(b.rec_by_id[r_]['entity_id'] != b.rec_by_id[r_]['fields']['CCN'] for r_ in _money_ids)
        or not {b.rec_by_id[r_]['entity_id'] for r_ in _money_ids} <= _roster11):
    raise core.BuildError('money spine rows must be exactly the T26 and T65 cost report records, keyed by their own roster CCN')
b.total('T64', 'Explorer files (public money spine): spine rows / hospitals (CCN) with rows / roster hospitals (T29)',
        [len(_money_ids), len({b.rec_by_id[r_]['entity_id'] for r_ in _money_ids}), len(_roster11)],
        'spine rows; hospitals (CCN)', 'one public row per FY2024 hospital cost report record (T26, T65) at a roster hospital, keyed by its CCN', ['hcris', 'pos'])
_uv = [v[0] for v in _unit_hc.values()]
b.total('T65', 'FY2024 hospital cost reports (form 2552-10) of WA general hospitals with psychiatric unit beds, whole hospital: reports / hospitals with a report / unit hospitals (T28) / reports with a value on Worksheet A column 7 line 15 / line 73 / line 40 Subprovider - IPF',
        [len(_uv), len({f['CCN'] for f in _uv}), len(unit), sum(1 for f in _uv if f[U15]), sum(1 for f in _uv if f[U73]), sum(1 for f in _uv if f[U40])],
        'reports', 'PRVDR_NUM in the RPT file equal to a T28 CCN; NMRC rows A000000, lines 01500, 07300 and 04000, column 00700; the amounts cover the whole hospital', ['hcris', 'pos', 'form2552'])
_no40 = {f['CCN'] for f in _uv if not f[U40]}

# v15 (key v0.17): the SAMHSA listings as their own population, the 'directory' spine (prism explorer-directory-listings 0.1)
_DIRS = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
_ORDW = ('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH '
         'FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH').split()
_ORD = {w: f'{i}{"TH" if 11 <= i % 100 <= 13 else {1: "ST", 2: "ND", 3: "RD"}.get(i % 10, "TH")}' for i, w in enumerate(_ORDW, 1)}
def _awords(s):
    return re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper()).split()
def _addr_key(line, city):
    # the address key K4['address_key'] describes, as the pharmacy lane computes it (build_prescriber_lane_v2.py)
    t_ = _awords(line)
    h_ = next((i for i, w in enumerate(t_) if w.isdigit()), None)
    if h_ is None:
        return None
    c_ = next((_ORD.get(w, w) for w in t_[h_ + 1:] if w not in _DIRS), None)
    if c_ is None:
        return None
    return '|'.join((t_[h_], c_, ' '.join('MOUNT' if w == 'MT' else w for w in _awords(city))))
_dir_rkey = {c: _addr_key((wa[c][0] if c in wa else unit[c][0])['ST_ADR'], (wa[c][0] if c in wa else unit[c][0])['CITY_NAME']) for c in sorted(set(wa) | set(unit))}
_dir_ids = sorted(rid for (f, rid) in sm_rec.values())
_dir_ents = {b.rec_by_id[rid]['entity_id'] for rid in _dir_ids}
_dir_pairs, _dir_nokey = {}, 0
for _irow, (f, rid) in sorted(sm_rec.items()):
    _k = _addr_key(f['street1'], f['city'])
    if _k is None:
        _dir_nokey += 1
        continue
    _hits = [c for c, kk in _dir_rkey.items() if kk == _k]
    if len(_hits) > 1:
        raise core.BuildError('a listing shares its address key with more than one roster hospital')
    if _hits:
        _dir_pairs[rid] = (_hits[0], f['name1'])
b.total('T66', 'SAMHSA FindTreatment WA listings, their own population (never added to the roster): listings, counted by record / distinct name+address entities (listed name, second name, street and city)',
        [len(_dir_ids), len(_dir_ents)], 'listings; entities',
        "every WA listing of the 2026-12-18 read (T35), counted by record; the entity count reads the listed name, second name, street and city; SAMHSA publishes no facility ID", ['samhsa'])
b.total('T67', 'Explorer files (directory spine): address matches between a listing and a roster hospital (street address key; shared detail, not identity; admin; counted in no other total): rows / listings / hospitals (CCN)',
        [len(_dir_pairs), len(_dir_pairs), len({c for c, _ in _dir_pairs.values()})], 'rows; listings; hospitals (CCN)',
        "the address key (Street line 1 and city) of a listing equals a roster hospital's POS ST_ADR and CITY_NAME key; a shared detail, never a join", ['samhsa', 'pos'])

# v17 (key v0.19): NPPES organization provider numbers holding a NUCC mental health code, their own population (the 'provider_number' spine)
if org_inactive:
    raise core.BuildError('a deactivated organization row carried details; key v0.19 expects none')
NUCC = {r['Code']: r for r in rows(b.doc_paths['nucc'])}
if any(c not in NUCC for c in ORG_IN + ORG_LEFT):
    raise core.BuildError('a code of key v0.19 is not in the NUCC code set')
nucc_name = lambda c: ' '.join(x for x in (NUCC[c]['Classification'].strip(), NUCC[c]['Specialization'].strip()) if x)   # as key v0.19 writes T71
nucc_read = lambda c: NUCC[c]['Classification'].strip() + (f" ({NUCC[c]['Specialization'].strip()})" if NUCC[c]['Specialization'].strip() else '')
ORG_STREAM, ORG_LABEL, ENR_UNIT = 'nppes_org_wa_mh', 'provider_entered_in_nppes', 'cms_unit_hospital_enrollment'
b.columns_kept[ORG_STREAM] = ORG_KEEP + ['(no street lines, mailing address, telephone or fax, authorized official, license number slots, EIN or parent TIN)']
b.columns_kept[ENR_UNIT] = ENR_KEEP + ['(the enrollment rows of general hospitals with psychiatric unit beds that a provider_number link row points to)']
org_rec = {}
for n_ in sorted(org_wa):
    f_, _prim = org_wa[n_]
    org_rec[n_] = b.record(ORG_STREAM, 'NPPES full replacement monthly file, December 2026 (members dated 2026-12-13)', n_, 'npi',
                           f_['Provider Organization Name (Legal Business Name)'], f_, 'nppes', extra={'label': ORG_LABEL})
_roster33 = set(wa) | set(unit)
_pn_pairs = {}   # record id of the enrollment row -> (NPI, CCN, organization name on that row)
for r in rows(b.doc_paths['enr']):
    if r['NPI'] in org_wa and r['CCN'] in _roster33:
        f_ = {k: r[k] for k in ENR_KEEP}
        if r['CCN'] in wa:
            held_ = [x for x in wa_enr.get(r['CCN'], []) if b.rec_by_id[x]['fields'] == f_]
            if len(held_) != 1:
                raise core.BuildError('a provider-number link at a psychiatric hospital has no single held enrollment record: ' + r['NPI'] + ' ' + r['CCN'])
            rid_ = held_[0]
        else:
            rid_ = b.record(ENR_UNIT, '2026-11-12', r['CCN'], 'cms_ccn', unit[r['CCN']][0]['FAC_NAME'], f_, 'enr')
        if rid_ in _pn_pairs:
            raise core.BuildError('one enrollment record would carry two provider-number links')
        _pn_pairs[rid_] = (r['NPI'], r['CCN'], r['ORGANIZATION NAME'])
_pn_ids = sorted('npi:' + n_ for n_ in org_wa)
_t68 = [len(org_wa), sum(1 for _, p_ in org_wa.values() if p_), sum(1 for _, p_ in org_wa.values() if not p_)]
b.total('T68', 'NPPES organization provider numbers (entity type 2, active, December 2026 file) whose primary business practice location is in Washington and that hold '
        f"a NUCC mental health code ({', '.join(ORG_IN)}) in any of the 15 taxonomy slots, their own population (never added to the roster): provider numbers / "
        'with a mental health code as the primary taxonomy / with one only in another slot',
        _t68, 'organization provider numbers (NPI)',
        'Entity Type Code 2; Provider Business Practice Location Address State Name WA; no deactivation date, or a reactivation on or after it; a code counts in '
        'any taxonomy slot; primary = such a code with Healthcare Provider Primary Taxonomy Switch Y; secondary practice locations are not used', ['nppes', 'nucc'])
b.total('T69', 'Explorer files (provider_number spine): official-ID links from a T68 provider number to a roster hospital through a CMS hospital enrollment row '
        '(2026-11-12) that carries both the NPI and the CCN: rows / provider numbers / hospitals (CCN)',
        [len(_pn_pairs), len({v[0] for v in _pn_pairs.values()}), len({v[1] for v in _pn_pairs.values()})], 'rows; provider numbers (NPI); hospitals (CCN)',
        'an enrollment row whose NPI is a T68 provider number and whose CCN is one of the 33 roster hospitals (T29); never by name or address', ['nppes', 'enr'])
b.total('T70', f"T68 provider numbers by NUCC mental health code, in the order {', '.join(ORG_IN)} (a provider number that holds several codes is counted under each)",
        [sum(1 for f_, _ in org_wa.values() if c in {f_[f'Healthcare Provider Taxonomy Code_{i}'] for i in range(1, 16)}) for c in ORG_IN],
        'organization provider numbers (NPI) per code', 'codes as NUCC names them in code set 26.1', ['nppes', 'nucc'])
b.total('T71', f"Washington organization provider numbers left out of T68 because they hold only codes outside it, by code, in the order {', '.join(ORG_LEFT)} "
        f"(NUCC: {'; '.join(nucc_name(c) for c in ORG_LEFT)}); counted under each such code they hold; in no other total",
        [org_left[c] for c in ORG_LEFT], 'organization provider numbers (NPI) per code',
        'residential treatment for developmental or physical disability and substance use rehabilitation are not mental health codes in NUCC\'s own names', ['nppes', 'nucc'])

# v18 (key v0.23): the DSHS residential settings with a behavior support contract or an enhanced services facility listing, their own
# population (the 'residential_support' spine). One record per license, fields as DSHS lists them, no contact person, telephone, fax or
# mailing address. No link rows: no DSHS list carries a CCN or NPI, and no listed address equals a roster hospital's address key.
import html as _html, hashlib as _hashlib
RS_DROP = ['FacilityPOC', 'POCId', 'TelephoneNmbr', 'FaxNmbr', 'ConfidentialFaxNmbr', 'MailAddress', 'MailCity', 'MailState', 'MailZipCode']
RS_STREAM = {'esf': 'dshs_esf_listed', 'afh': 'dshs_afh_ecs_contract', 'alf': 'dshs_alf_ecs_contract'}
RS_LABEL = {'label': 'listed_by_dshs'}
RS_REL = {'esf': 'DSHS Enhanced Services Facilities Locator as served 2026-12-20',
          'afh': 'DSHS adult family home lookup, search by county (every county), CSV output, read 2026-12-20',
          'alf': 'DSHS assisted living facility lookup, search by county (every county), CSV output, read 2026-12-20'}
def _rs_csv(k):
    with open(b.doc_paths[k], encoding='utf-8-sig', newline='') as fh:
        rd_ = csv.DictReader(fh)
        return rd_.fieldnames, list(rd_)
_afh_cols, _AFH = _rs_csv('dshs_afh')
_alf_cols, _ALF = _rs_csv('dshs_alf')
_labs = lambda r: [x.strip() for x in r['contract'].split(',')]
if len({r['LicenseNumber'] for r in _AFH}) != len(_AFH):
    raise core.BuildError('an AFH license is listed twice')
_alf_by = {}
for r in _ALF:
    if r['LicenseNumber'] in _alf_by and _alf_by[r['LicenseNumber']] != r:
        raise core.BuildError('two different ALF rows share a license')
    _alf_by.setdefault(r['LicenseNumber'], r)
_ALF_U = list(_alf_by.values())
_afh_ecs = [r for r in _AFH if 'Expanded Community Services' in _labs(r)]
_afh_sbs = [r for r in _afh_ecs if 'Specialized Behavior Support' in _labs(r)]
if any('Specialized Behavior Support' in _labs(r) and r not in _afh_ecs for r in _AFH):
    raise core.BuildError('an AFH holds the SBS label without the ECS label; key v0.23 expects none')
_alf_ecs = [r for r in _ALF_U if 'Assisted Living Services ECS' in _labs(r)]
_css = lambda r: any(x.startswith('Community Stability Supports') or x == 'EARC Community Stability Supports' for x in _labs(r))
_alf_css = [r for r in _alf_ecs if _css(r)]
if any(_css(r) and r not in _alf_ecs for r in _ALF_U):
    raise core.BuildError('an ALF holds a CSS label without the ECS label; key v0.23 expects none')
_afh_keep = [c for c in _afh_cols if c and c not in RS_DROP]
_alf_keep = [c for c in _alf_cols if c and c not in RS_DROP]
_esf_keep = ['LicenseNumber', 'FacilityName', 'LocationAddress', 'LocationCity', 'LocationState', 'LocationZipCode', 'LocationCounty', 'AcceptsMedicaid', 'Reports Location']
_et = open(b.doc_paths['dshs_esf'], encoding='utf-8', errors='strict').read()
_eb = _et[_et.index('<div id="content_search_results">'):]
_eb = _eb[:_eb.index('</table>')]
_ESF = []
for m in re.finditer(r'<tr>\s*<td valign="top"><strong>(.*?)</strong>(.*?)</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*</tr>', _eb, re.S):
    nm_, rest_, contact_, medicaid_ = m.groups()
    lic_ = re.search(r'ESFForms\.aspx\?ref=pub&amp;Lic=(\d+)', rest_)
    ls_ = [_html.unescape(x).strip() for x in re.split(r'<br\s*/?>', contact_)]
    cty_ = re.search(r'County:\s*<strong>(.*?)</strong>', contact_)
    csz_ = [x for x in ls_ if re.search(r', WA \d{5}', x)]
    if len(csz_) != 1:
        raise core.BuildError('an ESF row has no single city, state and ZIP line')
    i_ = ls_.index(csz_[0]); city_, rest2_ = csz_[0].rsplit(', ', 1); st_, zip_ = rest2_.split(' ')
    _ESF.append({'LicenseNumber': lic_.group(1) if lic_ else None, 'FacilityName': _html.unescape(nm_).strip(), 'LocationAddress': ls_[i_ - 1],
                 'LocationCity': city_, 'LocationState': st_, 'LocationZipCode': zip_,
                 'LocationCounty': _html.unescape(cty_.group(1)).strip() if cty_ else None,
                 'AcceptsMedicaid': _html.unescape(re.sub(r'<[^>]+>', '', medicaid_)).strip(),
                 'Reports Location': ('https://fortress.wa.gov/dshs/adsaapps/lookup/ESFForms.aspx?ref=pub&Lic=' + lic_.group(1)) if lic_ else None})
if set(re.findall(r'ESFForms\.aspx\?ref=pub&amp;Lic=(\d+)', _et)) != {e['LicenseNumber'] for e in _ESF if e['LicenseNumber']}:
    raise core.BuildError('ESF reports links and table rows disagree')
# an ESF that shows no license number: id from its name, street and city as listed, never a guessed number (key v0.23 population_id_basis)
_esf_id = lambda e: ('dshs:esf:' + e['LicenseNumber']) if e['LicenseNumber'] else \
    ('dshs:esf:unnumbered:' + _hashlib.sha256('|'.join((e['FacilityName'], e['LocationAddress'], e['LocationCity'])).encode('utf-8')).hexdigest()[:12])
b.columns_kept[RS_STREAM['esf']] = _esf_keep + ['(parsed from the locator table; LicenseNumber from the reports link; null when the locator shows none)']
b.columns_kept[RS_STREAM['afh']] = _afh_keep + ['(no contact person, telephone, fax or mailing address)']
b.columns_kept[RS_STREAM['alf']] = _alf_keep + ['(no contact person, telephone, fax or mailing address)']
_rs_rec = {}   # population id -> (type, record id)
for e in sorted(_ESF, key=_esf_id):
    _rs_rec[_esf_id(e)] = ('esf', b.record(RS_STREAM['esf'], RS_REL['esf'], _esf_id(e), 'dshs_setting', e['FacilityName'], {c: e[c] for c in _esf_keep}, 'dshs_esf', extra=dict(RS_LABEL)))
for k_, rows_, keep_ in (('afh', _afh_ecs, _afh_keep), ('alf', _alf_ecs, _alf_keep)):
    for r in sorted(rows_, key=lambda r: r['LicenseNumber']):
        pid_ = f"dshs:{k_}:{r['LicenseNumber']}"
        if pid_ in _rs_rec or pid_ in b.entities and b.entities[pid_]['id_system'] != 'dshs_setting':
            raise core.BuildError('population id seen twice: ' + pid_)
        _rs_rec[pid_] = (k_, b.record(RS_STREAM[k_], RS_REL[k_], pid_, 'dshs_setting', r['FacilityName'], {c: r[c] for c in keep_}, 'dshs_' + k_, extra=dict(RS_LABEL)))
_rs_ids = sorted(_rs_rec)
_rs_by = {k_: sum(1 for v in _rs_rec.values() if v[0] == k_) for k_ in ('esf', 'afh', 'alf')}
_rs_unn = [i_ for i_ in _rs_ids if i_.startswith('dshs:esf:unnumbered:')]
# address check against the roster with the bundle's own address key (K4 address_key); a match would be a shared detail only
_rs_akey = {}
for i_, (k_, rid_) in _rs_rec.items():
    f_ = b.rec_by_id[rid_]['fields']
    _rs_akey[i_] = _addr_key(f_['LocationAddress'], f_['LocationCity'])
_roster_akeys = set(_dir_rkey.values()) - {None}
_rs_addr = sorted(i_ for i_, a_ in _rs_akey.items() if a_ is not None and a_ in _roster_akeys)
_rs_nokey = sorted(i_ for i_, a_ in _rs_akey.items() if a_ is None)
_bed = lambda rows_: sum(int(r['LicensedBedCount']) for r in rows_)
b.total('T72', 'Settings that DSHS lists with a behavior support contract or as an enhanced services facility (DSHS lists read 2026-12-20), a separate population, never added '
        'to the roster or to any other population: settings / enhanced services facilities on the DSHS locator / adult family homes whose contract list holds '
        "'Expanded Community Services' / assisted living facilities whose contract list holds 'Assisted Living Services ECS' (one record per license)",
        [len(_rs_ids), _rs_by['esf'], _rs_by['afh'], _rs_by['alf']], 'settings (DSHS listing or license)',
        'every row of the enhanced services facility locator; every adult family home and assisted living facility whose contract list, split on commas, holds that label; '
        'a license listed on two identical rows is kept once', ['dshs_esf', 'dshs_afh', 'dshs_alf'])
b.total('T73', "Of T72: adult family homes whose contract list also holds 'Specialized Behavior Support' / assisted living facilities whose contract list also holds "
        "'Community Stability Supports' (each also counted in T72, never added to it)",
        [len(_afh_sbs), len(_alf_css)], 'settings (DSHS license)',
        "the label as DSHS lists it ('EARC Community Stability Supports' counts as Community Stability Supports); the ContractCode column does not tell the contracts apart, so the labels decide",
        ['dshs_afh', 'dshs_alf'])
b.total('T74', 'Licensed beds as DSHS lists them (LicensedBedCount): T72 adult family homes / of them the T73 adult family homes / T72 assisted living facilities; every '
        'licensed bed of the setting, not beds set aside for a contract; the enhanced services facility locator lists no bed count',
        [_bed(_afh_ecs), _bed(_afh_sbs), _bed(_alf_ecs)], 'licensed beds', 'sum of LicensedBedCount as listed', ['dshs_afh', 'dshs_alf'])
b.total('T75', 'Context, not a population: open adult family home licenses on the DSHS lookup / of them listing the mental health specialty (SpecialityCode SPMI) / '
        'assisted living facility licenses on the DSHS lookup (one license listed on two identical rows is counted once)',
        [len(_AFH), sum('SPMI' in r['SpecialityCode'] for r in _AFH), len(_ALF_U)], 'licenses (DSHS)',
        'every row of the two county searches, one per license; these settings are not part of T72 unless they hold the contract', ['dshs_afh', 'dshs_alf'])
b.total('T76', 'Enhanced services facilities on the DSHS locator: with a license number shown (its reports link) / with none shown (id made from the name, street and city as listed)',
        [_rs_by['esf'] - len(_rs_unn), len(_rs_unn)], 'settings (DSHS listing)',
        "the license number is read from the facility's reports link; a facility listed with no reports shows no number anywhere on the page", ['dshs_esf'])
b.total('T77', "Explorer files (residential_support spine): link rows / links to a roster hospital by an official ID / T72 settings whose listed street address equals a roster hospital's address key",
        [0, 0, len(_rs_addr)], 'rows; links; settings',
        'no DSHS list carries a CCN or NPI; the address key is the one used in the prescriber section (Street line 1 and city)', ['dshs_esf', 'dshs_afh', 'dshs_alf', 'pos'])

# ── findings ─────────────────────────────────────────────────────────────
F = {}
F['deemed'] = b.finding(
    'export.mh.deemed_psych_hospital_survey_not_disclosable', '1.0.0', 'found', ['legislative_gap'], ['law', 'record'],
    f"All {len(wa_deemed)} of the {len(wa)} active WA psychiatric hospitals are deemed through an accrediting organization ({', '.join(sorted({AO[v[0]['ACRDTN_TYPE_CD']] for v in wa_deemed.values()}))}), "
    f"and federal law bars CMS from disclosing an accrediting organization's survey except where it relates to a CMS enforcement action; nationally {len(deemed)} of {len(active)} active psychiatric hospitals are deemed.",
    [b.law_qid('42 U.S.C. 1395bb(b)'), b.law_qid('42 CFR 488.7(b)')], [v[1] for v in wa_deemed.values()], len(wa_deemed), 'hospitals (CCN)',
    ["what the accrediting organization's surveys of these hospitals found: by law those reports are not public unless tied to a CMS enforcement action",
     'which state surveys at each hospital were validation surveys: QCOR gives the citations and the survey type (T31), not the reason a survey was ordered',
     'the CMS contractor surveys of the special psychiatric medical record and staffing conditions (42 CFR 482.61, 482.62), which deeming does not cover'],
    extra={'guidance_quote_ids': [G['cmspage'], G['ai2005'], G['qso2519']], 'code_quote_ids': [C['acr'], C['acr2']], 'of': len(wa), 'national': {'count': len(deemed), 'of': len(active)}})
t2 = {c: v for c, v in wa_all.items() if v[0]['PGM_TRMNTN_CD'] == '05'}
def term_desc(c):
    f = pos[c][0]
    return f"{c} {f['FAC_NAME'].title()} ({CTRL[f['GNRL_CNTL_TYPE_CD']]}, terminated {f['TRMNTN_EXPRTN_DT'][:4]}-{f['TRMNTN_EXPRTN_DT'][4:6]}-{f['TRMNTN_EXPRTN_DT'][6:]}, {int(f['BED_CNT']):,} beds listed, {int(f['CRTFD_BED_CNT']):,} certified)"
F['term'] = b.finding(
    'export.mh.psych_hospital_terminated_health_safety', '1.0.0', 'found', ['documented_anomaly'], ['law', 'record'],
    f"{len(t2)} WA psychiatric hospital CCNs carry CMS termination code 05, involuntary termination for failure to meet health and safety requirements: "
    + '; '.join(term_desc(c) for c in sorted(t2)) + f". Neither has a row in the CMS psychiatric quality file. Nationally {term['05']} psychiatric hospital CCNs carry code 05.",
    [b.law_qid('42 CFR 489.53(a)'), b.law_qid('42 CFR 489.53(a)(3)')], [v[1] for v in t2.values()], len(t2), 'hospitals (CCN)',
    ['whether either hospital operates today, under what license, and under what state oversight (WA Department of Health records were not reachable)',
     'the survey findings that led to each termination: QCOR carries citations from 2010 on (see the QCOR column of the WA psychiatric hospital table); 504010 terminated before the file starts',
     'whether the patients of either hospital are now served under another CCN'],
    extra={'code_quote_ids': [C['term'], C['term05'], C['ctrl']], 'ipf_row_absent': sorted(c for c in t2 if c not in ipf)})
F['noipf'] = b.finding(
    'export.mh.active_psych_no_ipf_quality_row', '1.0.0', 'candidate', ['documented_anomaly'], ['record'],
    f"{len(act_no_ipf)} active psychiatric hospitals nationally ({sum(1 for c in act_no_ipf if c in wa)} in WA) have no row in the CMS psychiatric quality file, so no published restraint or seclusion hours exist for them.",
    [], [active[c][1] for c in act_no_ipf], len(act_no_ipf), 'hospitals (CCN)',
    ['why each hospital has no row (a new hospital, not reporting, or withheld by CMS); the files do not say',
     '42 CFR 412.433 sets the duty to register and report, and a 2.0 percentage-point update reduction for an IPF paid under the IPF PPS that fails to; it does not say why any one hospital has no row'],
    extra={'states': dict(sorted(cnt(active[c][0]['STATE_CD'] for c in act_no_ipf).items()))})

F['unit'] = b.finding(
    'export.mh.psych_unit_no_ipf_quality_row', '1.0.0', 'candidate', ['documented_anomaly'], ['record'],
    f"{len(unit_noipf)} of the {len(unit)} WA general and critical access hospitals with psychiatric unit beds on the CMS POS file have no row in the CMS psychiatric quality file, "
    f"so no published restraint or seclusion hours exist for those units: " + ', '.join(f"{c} {unit[c][0]['FAC_NAME']} ({_int(unit[c][0]['PSYCH_UNIT_BED_CNT'])} beds)" for c in unit_noipf) + '. The files do not say why.',
    [b.law_qid('42 CFR 412.433(a)')], [unit[c][1] for c in unit_noipf], len(unit_noipf), 'hospitals (CCN)',
    ['why each hospital has no row: the files do not say',
     '42 CFR 412.433(a) places psychiatric units in the reporting program; it does not say why any one hospital has no row',
     'whether each unit admits patients today (the POS bed count is what the hospital last reported to CMS)'],
    extra={'states': {'WA': len(unit_noipf)}, 'code_quote_ids': [C['psyunit']]})

# ── gaps ─────────────────────────────────────────────────────────────────
GP = {}
GP['doh'] = b.gap('source_not_reachable', 'WA state licensing and complaint records for psychiatric hospitals, evaluation and treatment facilities and youth residential settings',
                  'State licensing is the other half of oversight; doh.wa.gov refuses scripted reads at its own server, and the data.wa.gov credential file is partial (T38)',
                  [F['term'], 'whether 504003 and 504010 operate today and under what license'], 'WA Department of Health (Alexander in his browser, or a host added to the environment)')
GP['ao'] = b.gap('closed_by_law', 'Accrediting organization survey reports for the deemed hospitals',
                 'The surveys behind deemed status; 42 U.S.C. 1395bb(b) and 42 CFR 488.7(b) close them to the public except where tied to a CMS enforcement action',
                 [F['deemed']], 'a written request to CMS, only where an enforcement action exists')
GP['2567'] = b.gap('not_in_file', 'CMS-2567 plans of correction, revisit results and surveys before 2010: QCOR holds citations only',
                   'QCOR now supplies the citations and the inspectors\' text (T31 to T34); the plan each hospital filed, the revisit outcome and anything before 2010 are not in the file',
                   [F['deemed'], F['term']], 'a FOIA request to CMS (records request draft, item A, cut down to these)')
GP['death'] = b.gap('not_published', 'Reports of deaths associated with restraint or seclusion (42 CFR 482.13(g))',
                    'Hospitals must report these deaths to CMS; no public CMS file held for this bundle carries them',
                    ['deaths per hospital associated with restraint or seclusion'], 'CMS (FOIA), or CMS-2567s where a survey followed')
GP['prtfocc'] = b.gap('not_published', 'PRTF serious occurrence reports (42 CFR 483.374(b))',
                      'They go to the State Medicaid agency and the State-designated Protection and Advocacy system, not to a public file',
                      ['deaths, serious injuries and suicide attempts at PRTFs'], 'State Medicaid agency and the P&A system of each state')
GP['prtfwa'] = b.gap('scope_limit', 'WA youth residential mental health settings that are not federal PRTFs',
                     f"The federal iQIES file lists {sum(1 for v in prtf.values() if v[0]['state_cd'] == 'WA')} PRTF rows in WA, so WA youth settings sit under state law only and their records were not reachable",
                     ['the PRTF routing path for WA (domain brief MH-1 and MH-3)'], 'WA Department of Health / Health Care Authority')
GP['pa'] = b.gap('document_not_read', 'Directory of the Protection and Advocacy systems for each state',
                 'Needed to name the P&A recipient per state; www.acl.gov and ndrn.org refused the build machine and the acl.gov page read holds no list',
                 ['routing to the P&A system (42 U.S.C. 10805)'], 'Administration for Community Living / NDRN directory')
GP['stale'] = b.gap('upstream_field_stale', f'A current accreditation expiry date for {len(stale)} active deemed hospitals ({sum(1 for c in stale if c in wa)} in WA)',
                    'Their ACRDTN_EXPRTN_DT in the Q3 2026 file is before the file date; the type code still names the accreditor, so they stay counted as deemed',
                    [F['deemed']], 'CMS POS file maintenance / the accrediting organization', flag='upstream_field_stale:acrdtn_exprtn_dt')
GP['ipfqr'] = b.gap('reason_not_published', 'Why each active hospital without a quality row has none; the participation rule (42 CFR 412.433) is now read',
                    'The rule sets the duty to register and report and the payment reduction for not reporting; it does not say which hospitals were excluded, withdrew or were withheld', [F['noipf']], 'CMS (Hospital Quality Reporting participation lists are not public)')
GP['ident'] = b.gap('identifier_not_held', 'An official identifier linking FEC and Regulations.gov filers to CMS enrollments',
                    'Name matches are text only; without a shared identifier they are a shared detail, not identity, and never a finding',
                    ['any statement that a hospital owner made a donation or filed a comment'], 'none public; the filer would have to state its CMS enrollment')
# v12 (key v0.13): gap 'sma' closed by RCW 72.01.050(1) and RCW 72.23.020
# v2 gaps: pharmacy lane, mental-health side
GP['sdud'] = b.gap('definition_open', 'Medicaid State Drug Utilization Data for WA: reachable now; which drugs count as psychiatric needs a definition before any total is carried',
                   'Statewide counts of outpatient and discharge prescriptions paid by WA Medicaid, by drug; state totals only, never per facility. Proposed definition: the drug categories CMS uses in its Part D files',
                   ['state-level Medicaid psychotropic drug totals'], 'data.medicaid.gov datastore API (reachable), once the definition is decided')
GP['pqac'] = b.gap('source_not_reachable', 'WA Pharmacy Quality Assurance Commission inspection records for hospital pharmacies',
                   'Inpatient drugs are paid inside the daily rate, so pharmacy inspections are the record of drug handling on the ward; doh.wa.gov refused the build machine',
                   ['pharmacy inspection findings at the WA psychiatric hospitals'], 'WA Department of Health (site or records request under RCW 42.56)')
GP['pmp'] = b.gap('source_not_reachable', 'WA Prescription Monitoring Program aggregate dispensing reports',
                  'Aggregate controlled-substance dispensing by area; individual records are closed; doh.wa.gov refused the build machine',
                  ['controlled-substance dispensing totals'], 'WA Department of Health (published reports or a records request)')
GP['stateprn'] = b.gap('not_published', 'State psychiatric hospital pharmacy and as-needed medication administration totals (records request only)',
                       'Western and Eastern State are state-run; their as-needed and emergency medication counts are not in any federal file',
                       ['drug use on the ward at the two state psychiatric hospitals'], 'DSHS, by a records request under RCW 42.56 (draft only; nothing sent without Alexander)')
GP['48225'] = b.gap('not_coded', 'Which hospital citations under 42 CFR 482.25 (pharmaceutical services) and 482.13(e) concern drugs used as restraint',
                    'QCOR gives the tag ranges (T32, T34) and the inspectors\' text for the psychiatric hospitals; no field codes chemical restraint, so none is counted as such', ['a count of chemical-restraint citations'], 'the inspectors\' text, read case by case')
GP['partd'] = b.gap('scope_limit', 'Medicare Part D prescriber records cover Part D claims only: prescriptions paid by Medicaid, private plans or cash, and prescribers with no 2024 Part D claims, are not in them',
                    'The 33,339 WA prescribers in this bundle (T53) are those CMS lists with Part D claims in 2024; Part D shows outpatient and discharge prescriptions only, never ward orders',
                    ['prescriptions outside Medicare Part D', 'prescribers with no 2024 Part D claims'], 'Medicaid State Drug Utilization Data (state totals only); prescription monitoring program statistics under RCW 70.225.040(5)(a), never by prescriber')
GP['ownerjoin'] = b.gap('scope_limit', 'Whether any prescriber is also an individual in a CMS owner file: joined by official ID only (owner PAC ID to NPI through the Medicare provider enrollment file); owners who are not enrolled providers are not joined',
                        'The CMS owner file gives a PAC ID, not an NPI. Only owners who are enrolled Medicare providers appear in the enrollment file with an NPI; for the others a prescriber with the same name can be neither confirmed nor ruled out (T59)',
                        ['confirming or ruling out a same-name lead'], 'a CMS file that maps every PAC ID to an NPI (none is public)')
GP['unitowners'] = b.gap('scope_limit', 'Owner rows for the 24 general hospitals with psychiatric unit beds are not carried, so the ownership spine shows those 24 as not in this source',
                         'The CMS hospital owner file lists the owners of every enrolled hospital, but this slice carries owner rows for the active psychiatric hospitals only (T57); the 24 general hospitals with psychiatric unit beds (T28) enter the explorer with no owner rows',
                         ['owners shared between the 24 general hospitals with psychiatric unit beds and other slices'], 'the CMS hospital owner file already held (a later version, on Alexander\'s word)')
GP['unitwhole'] = b.gap('scope_limit', f"Amounts in the {len(_uv)} general hospitals' cost reports cover the whole hospital: the psychiatric unit's share is not split out on lines 15 and 73, and line 40 (Subprovider - IPF) holds a value in {len(_uv) - len(_no40)} of the {len(_uv)} reports",
                        'A general hospital files one cost report for the whole hospital. Line 40 is the cost center the form names Subprovider - IPF; a blank there means no amount on that line, not zero, and the file does not say why it is blank',
                        ["the psychiatric unit's own pharmacy and drug costs at a general hospital"], 'the other worksheets of the same cost reports (held in the HCRIS file, not read here)')
GP['ppefage'] = b.gap('source_age', 'The Medicare provider enrollment file used for the ID bridge (2026-09-29) is older than the owner file (2026-11-12)',
                      'A provider enrolled after the extract has no PAC-to-NPI row yet, so an ID link made since then is not seen',
                      ['ID links for providers enrolled after 2026-09-29'], 'the next quarterly Public Provider Enrollment extract')
# v3 gaps (key v0.3)
GP['dohnames'] = b.gap('identifier_not_held', 'DOH open-data facility rows carry no facility name or address, and only credentials entered in DOH\'s newer system since 2025',
                       'Each row names a placeholder or an applicant, never the facility; the names are never carried, so the rows cannot be tied to a CCN or a SAMHSA record',
                       ['a WA list of licensed behavioral health agencies, residential treatment facilities and evaluation and treatment facilities'], 'WA Department of Health facility search (his browser) or records Request 2')
GP['samhsaid'] = b.gap('identifier_not_held', 'SAMHSA records carry no CCN or state license number, so they are not joined to CMS or DOH rows',
                       'The directory is self-reported to SAMHSA; a name or address match would be a shared detail, not identity',
                       ['which SAMHSA record is which CMS hospital or DOH license'], 'none public; SAMHSA would have to publish an identifier')
GP['jails'] = b.gap('not_published', 'Jail-level mental health records: DSHS publishes Trueblood totals by state hospital and county, not by jail',
                    'The totals count court orders and person-days of waiting; the jails themselves, their medical care and the people inside are not in any file read here',
                    ['a list of WA jails and the mental health care inside them'], 'the WA sheriffs\' association jail data (waspc.org) and the BJS jail census (bjs.ojp.gov), not yet read')
GP['unitcit'] = b.gap('not_in_file', 'Citations about the psychiatric unit alone at general hospitals: QCOR files every citation under the whole hospital CCN',
                      'T34 counts the whole hospital; the file does not say which ward a citation concerns', ['citations at the psychiatric unit alone'], 'the inspectors\' text, read case by case')
GP['stateonly'] = b.gap('not_published', 'State-run places outside every CMS file: DSHS Behavioral Health and Treatment Centers, the Child Study and Treatment Center, Western State since 2018',
                        'The Trueblood report names the Steilacoom Unit; none of these has a current CMS certification, so no federal inspection file covers them',
                        ['inspection and incident records at the state-run places'], 'DSHS and DOH, by records request (Request 3 draft)')
GP['hca'] = b.gap('source_not_reachable', 'WA Health Care Authority records (state behavioral health authority under RCW 71.24.035(1)): hca.wa.gov refuses scripted reads at its own server',
                  'The authority funds and oversees community behavioral health, including evaluation and treatment beds', ['state behavioral health authority bed and contract lists'], 'hca.wa.gov in his browser, or a records request')
GP['samhsagov'] = b.gap('source_not_reachable', 'samhsa.gov national directory and survey files refuse scripted reads at their own server',
                        'The FindTreatment.gov API answers (T35); the survey files behind it sit on samhsa.gov', ['the national survey counts behind the directory'], 'samhsa.gov in his browser')
# v4 gaps (key v0.4)
GP['nocmsflag'] = b.gap('definition_open', 'Psychiatric drug classes beyond antipsychotics (benzodiazepines, antidepressants, mood stabilizers): no CMS flag in the Part D files',
                        'CMS flags antipsychotics and opioids only (T45); a class list of this lane\'s own would be a definition CMS did not publish, so none is applied',
                        ['counts for other psychiatric drug classes'], 'a published drug class list, decided before use')
GP['drwfac'] = b.gap('not_published', 'Disability Rights Washington publishes reports, not facility-by-facility investigation findings',
                     'Its authority to investigate comes from 42 U.S.C. 10805(a)(1); the reports (T44) name 7 roster hospitals by their CMS name, and the case files behind them are not public',
                     ['investigation findings for each facility'], 'Disability Rights Washington, by request')
GP['nppesself'] = b.gap('not_in_file', 'NPPES practice addresses are entered by the provider and not checked against where the person works',
                        'The address matches (T48, T49) are shared details only', ['where each prescriber practices'], 'none public')
GP['nppescode'] = b.gap('not_in_file', "Whether the state licensed each organization for the mental health care its NPPES code names: the NPPES file carries the codes the "
                        'organization entered, not a state license check',
                        'T68 counts organizations by the codes they entered in NPPES', ['whether an organization holding a mental health code is licensed by the state for that care'],
                        "the state's licensing lists (in Washington, the Department of Health's behavioral health agency licenses)")
GP['dshsuse'] = b.gap('not_in_file', 'How many residents each DSHS-contracted setting serves under these contracts, and which contracts are in use: the DSHS lists name the '
                      'contract types a setting holds, not residents or use',
                      'T72 counts settings by the contracts DSHS lists for them; a contract means a setting may serve people under it, not how many do',
                      ['how many people each setting serves under a behavior support contract', 'whether a listed contract is in use'],
                      'DSHS Aging and Long-Term Support Administration placement and payment records, by records request')
GP['wardrx'] = b.gap('not_published', 'Drugs given on the ward at a psychiatric hospital: no public file shows them',
                     'Medicare pays one daily rate that includes drugs (42 CFR 412.402 and 409.10(a)(5)); Part D (T46) covers outpatient and discharge prescriptions only',
                     ['which drugs are given on the ward, how often'], 'hospital records, by records request (Request 3 draft for the state hospitals)')
GP['perday'] = b.gap('scope_limit', 'Drug cost per patient-day: not computed (decided 2026-12-18)',
                     'A blank cost-report line is not zero, and hospitals can carry drugs on other lines; Alexander decided not to compute the ratio',
                     ['a drug cost per patient-day figure'], 'none; it would need each hospital\'s own cost allocation')
GP['pqacclosed'] = b.gap('not_published', 'Pharmacy commission inspections of the closed-door pharmacies that serve WA nursing homes',
                         'The WA Pharmacy Quality Assurance Commission inspects pharmacies; which closed-door pharmacy serves which of the 193 homes is not in any file read here',
                         ['inspection results for the pharmacies serving the homes'], 'WA Department of Health, by records request (Request 2 draft)')
GP['offgen'] = b.gap('scope_limit', 'Official-ID links for the 24 general hospitals with psychiatric unit beds are not built',
                     'At a general hospital every doctor who bills through the hospital system would link, whatever ward they work on, so the links would not point to the psychiatric unit',
                     ['which prescribers work on the psychiatric unit of a general hospital'], 'hospital records')
# v9 (key v0.10): the exclusions spine
GP['excltype'] = b.gap('document_not_read', 'What each LEIE exclusion type code means (' + ', '.join(LEIE_TYPES) + ')',
                       'The list prints a code for the Social Security Act section behind each exclusion; this slice does not quote that section, so it prints the code alone',
                       ['the meaning of each exclusion type'], '42 U.S.C. 1320a-7 (Social Security Act section 1128), not read here')
GP['rxafter'] = b.gap('not_in_file', "Whether any 2024 Part D prescription came after a prescriber's exclusion date",
                      'Part D 2024 is a yearly total for each prescriber; it carries no claim dates',
                      ['the date of each prescription'], 'Part D prescription drug event records, which are not public')
GP['pastexcl'] = b.gap('not_in_file', 'Exclusions that have ended',
                       'UPDATED.csv is the current list only; reinstated parties are not on it, so a prescriber who is not on it may have been excluded before',
                       ['past exclusions of WA prescribers'], "the OIG's monthly supplement files, not read here")

# ── reports ──────────────────────────────────────────────────────────────
DI = lambda k: f"[D:{S(b.doc_by_key[k])}]"
RI = lambda r: f"[R:{S(r)}]"
law_by = {x['cite']: x for x in b.law}
qtext = {q['quote_id']: q for q in b.quotes}


# ── v19 (key v0.24): the hospital-by-hospital cross-vector view, as in the WA elder-care packet ──
# One row per roster hospital (T29), 11 cells each; every cell lists the records it rests on. A cell that cites no record is a known
# zero (the file was read and holds nothing for the CCN) and says so; a cell whose source this bundle does not carry for the general
# hospitals (owner rows, official-ID prescriber links) is null with its gap, never 0. Then each pair of findings and the CCNs both share.
_cv_sha = lambda s: _hashlib.sha256(s.encode('utf-8')).hexdigest()
_roster19 = sorted(set(wa) | set(unit))
_by19 = {}
for r_ in b.records:
    _by19.setdefault((r_['stream'], r_['entity_id']), []).append(r_)
_one19 = lambda st_, c_: sorted(_by19.get((st_, c_), []), key=lambda x: x['record_id'])
CV_CELLS = [
    ('beds', 'psychiatric beds listed in CMS POS (BED_CNT at a psychiatric hospital, PSYCH_UNIT_BED_CNT at a general hospital)'),
    ('citations', 'QCOR citations (psychiatric hospital: citation rows; general hospital: whole-hospital count)'),
    ('citations', 'QCOR restraint or seclusion citations (tags A0154 to A0214)'),
    ('quality', 'rows in the CMS psychiatric quality file (IPFQR)'),
    ('ownership', 'organization owners in the CMS owner file (distinct owner PAC IDs)'),
    ('ownership', 'individual owners in the CMS owner file (distinct owner PAC IDs)'),
    ('prescribers', 'prescribers linked by official ID (distinct NPIs)'),
    ('exclusions', 'linked prescribers on the federal exclusion list (distinct NPIs)'),
    ('money', 'FY2024 Medicare cost reports held (HCRIS)'),
    ('oversight reports', 'Disability Rights Washington reports that name the hospital by its exact CMS name'),
    ('provider numbers', 'NPPES organization provider numbers (T68) tied to the hospital through a CMS enrollment row')]
CV_ZERO = {
    2: 'no citation row for this CCN in the WA QCOR extract',
    3: 'no restraint or seclusion citation (A0154 to A0214) for this CCN in the WA QCOR extract',
    4: 'no row for this CCN in the CMS psychiatric quality file',
    5: 'no organization owner row for this CCN in the CMS owner file',
    6: 'no individual owner row for this CCN in the CMS owner file',
    7: 'no official-ID link record lands on this CCN',
    8: 'no prescriber linked to this hospital is on the exclusion list (checked by NPI)',
    9: 'no FY2024 cost report for this CCN in the HCRIS file',
    10: 'no Disability Rights Washington report in the index names this hospital by its exact CMS name',
    11: 'no CMS enrollment row for this CCN carries an NPI that is in the NPPES mental health population (T68)'}
_NC_OWN = 'not carried: owner rows for the 24 general hospitals with psychiatric unit beds are not in this bundle'
_NC_LNK = 'not built: official-ID prescriber links for the 24 general hospitals with psychiatric unit beds'
CV_NC = {5: ('unitowners', _NC_OWN), 6: ('unitowners', _NC_OWN), 7: ('offgen', _NC_LNK), 8: ('offgen', _NC_LNK)}
CV_DOCS = {1: ['pos'], 2: ['qcorwa'], 3: ['qcorwa'], 4: ['ipf'], 5: ['own'], 6: ['own'], 7: ['plinks'], 8: ['leie', 'plinks'], 9: ['hcris'],
           10: ['drwidx'], 11: ['nppes', 'enr']}
CV_NAMES = ['psychiatric beds', 'QCOR citations', 'restraint or seclusion citations', 'rows in the CMS psychiatric quality file', 'organization owners',
            'individual owners', 'prescribers linked by official ID', 'linked prescribers on the exclusion list', 'FY2024 cost reports',
            'Disability Rights Washington reports naming it', 'NPPES organization provider numbers tied through an enrollment row']
CV_COLS = ['Beds', 'Citations', 'Restraint or seclusion', 'Quality rows', 'Owner organizations', 'Owner people', 'Linked prescribers',
           'Linked prescribers excluded', 'Cost reports', 'DRW reports', 'Provider numbers']
CV_WHOLE = (2, 3, 9)
CV_NOT_SHOWN = [
    ('cause: two facts sitting side by side do not show that one led to the other', [('D', 'pos')]),
    ('whole hospital: at a general hospital, citations and cost reports are filed for the whole hospital, not the psychiatric unit alone',
     [('G', 'unitcit'), ('G', 'unitwhole')]),
    ('self-reported: rows in the CMS psychiatric quality file are what each hospital reports to CMS, unverified', [('D', 'ipf')]),
    ("links: a prescriber linked by official ID reassigns Medicare billing to the organization that holds the hospital's enrollment; the link does not "
     'show where the prescriber practices or whom they see', [('D', 'plinks')]),
    ('not carried: owner rows and official-ID prescriber links are not carried for the 24 general hospitals, so those cells are blank, never zero',
     [('G', 'unitowners'), ('G', 'offgen')]),
    ('names: a Disability Rights Washington report is counted only where it names the hospital by its exact CMS name; a report that uses another name '
     'for it is not counted', [('D', 'drwidx')]),
    ('counts: every cell is a count or a value as published; nothing is added up across cells and no hospital is put ahead of another', [('D', 'pos')])]
_cv_tok = lambda k_, v_: f"[D:{S(b.doc_by_key[v_])}]" if k_ == 'D' else f"[G:{S(GP[v_])}]"
_leie19 = {}
for r_ in b.records:
    if r_['stream'] == 'oig_leie_exclusion_prescriber':
        _leie19.setdefault(r_['fields']['NPI'], []).append(r_['record_id'])
_lnk19 = {}
for r_ in b.records:
    if r_['stream'] == 'prescriber_official_id_link':
        _lnk19.setdefault(r_['fields']['facility_ccn'], []).append(r_)
_drw19 = {}
for r_ in b.records:
    if r_['stream'] == 'drw_report':
        for c_ in re.findall(r'\b\d{6}\b', r_['fields'].get('WA roster hospitals named by exact CMS POS name') or ''):
            _drw19.setdefault(c_, []).append(r_['record_id'])
_fdef19 = sorted(b.findings, key=lambda x: x['definition_id'])
_fccn19 = {f_['definition_id']: sorted({b.rec_by_id[x]['entity_id'] for x in f_['record_ids']}) for f_ in _fdef19}
_fid19 = {f_['definition_id']: f_['finding_id'] for f_ in _fdef19}


def _cv_cell(n_, value, rids):
    vec_, field_ = CV_CELLS[n_ - 1]
    rids = sorted(set(rids))
    if not rids and value != 0:
        raise core.BuildError(f'cross-vector cell {n_} has a value without records')
    return {'vector': vec_, 'field': field_, 'value': value, 'record_ids': rids, 'blank_reason': None if rids else CV_ZERO[n_]}


def _cv_nc(n_):
    vec_, field_ = CV_CELLS[n_ - 1]
    g_, why_ = CV_NC[n_]
    return {'vector': vec_, 'field': field_, 'value': None, 'record_ids': [], 'blank_reason': why_, 'gap_id': GP[g_]}


_cross = []
for c_ in _roster19:
    psy_ = c_ in wa
    pos_ = _one19('cms_pos_psych_hospital' if psy_ else 'cms_pos_psych_unit_hospital', c_)
    if len(pos_) != 1:
        raise core.BuildError('a roster hospital has no single POS record: ' + c_)
    pos_ = pos_[0]
    cells_ = [_cv_cell(1, int(pos_['fields']['BED_CNT' if psy_ else 'PSYCH_UNIT_BED_CNT']), [pos_['record_id']])]
    if psy_:
        q_ = _one19('qcor_psych_citation', c_)
        cells_.append(_cv_cell(2, len(q_), [r_['record_id'] for r_ in q_]))
        rs_ = [r_ for r_ in q_ if 154 <= qn(r_['fields']['Deficiency Tag']) <= 214]
        cells_.append(_cv_cell(3, len(rs_), [r_['record_id'] for r_ in rs_]))
    else:
        q_ = _one19('qcor_unit_hospital_counts', c_)
        if len(q_) != 1:
            raise core.BuildError('a unit hospital has no single QCOR counts record: ' + c_)
        cells_.append(_cv_cell(2, int(q_[0]['fields']['Citations, whole hospital']), [q_[0]['record_id']]))
        cells_.append(_cv_cell(3, int(q_[0]['fields']['Restraint or seclusion citations (A0154 to A0214)']), [q_[0]['record_id']]))
    ipf_ = _one19('cms_ipf_quality_facility', c_)
    cells_.append(_cv_cell(4, len(ipf_), [r_['record_id'] for r_ in ipf_]))
    if psy_:
        for n_, st_ in ((5, 'cms_hospital_owner_org'), (6, 'cms_hospital_owner_individual')):
            o_ = _one19(st_, c_)
            cells_.append(_cv_cell(n_, len({r_['fields']['ASSOCIATE ID - OWNER'] for r_ in o_}), [r_['record_id'] for r_ in o_]))
        lk_ = _lnk19.get(c_, [])
        np_ = {r_['fields']['prescriber_npi'] for r_ in lk_}
        cells_.append(_cv_cell(7, len(np_), [r_['record_id'] for r_ in lk_]))
        ex_ = sorted(np_ & set(_leie19))
        cells_.append(_cv_cell(8, len(ex_), [x_ for n2_ in ex_ for x_ in _leie19[n2_]]))
    else:
        if _one19('cms_hospital_owner_org', c_) or _one19('cms_hospital_owner_individual', c_) or c_ in _lnk19:
            raise core.BuildError('a general hospital carries owner rows or links that key v0.24 says are not carried: ' + c_)
        cells_ += [_cv_nc(n_) for n_ in (5, 6, 7, 8)]
    hc_ = _one19('hcris_hosp_pharmacy_lines' if psy_ else 'hcris_unit_hospital_cost_report_lines', c_)
    cells_.append(_cv_cell(9, len(hc_), [r_['record_id'] for r_ in hc_]))
    cells_.append(_cv_cell(10, len(_drw19.get(c_, [])), _drw19.get(c_, [])))
    en_ = [r_ for r_ in _one19('cms_hospital_enrollment' if psy_ else 'cms_unit_hospital_enrollment', c_) if r_['fields']['NPI'] in org_rec]
    tn_ = sorted({r_['fields']['NPI'] for r_ in en_})
    cells_.append(_cv_cell(11, len(tn_), [r_['record_id'] for r_ in en_] + [org_rec[x_] for x_ in tn_]))
    inf_ = [k_ for k_ in sorted(_fccn19) if c_ in _fccn19[k_]]
    _cross.append({'view': 'hospital', 'view_id': _cv_sha('hospital|' + c_), 'layer': 'L2', 'entity_id': c_,
                   'kind': 'psychiatric hospital' if psy_ else 'general hospital with psychiatric unit beds',
                   'name_as_listed': pos_['fields']['FAC_NAME'], 'in_findings': inf_, 'finding_ids': [_fid19[k_] for k_ in inf_], 'cells': cells_})
_defs19 = sorted(_fccn19)
for i_, a_ in enumerate(_defs19):
    for b_ in _defs19[i_ + 1:]:
        both_ = sorted(set(_fccn19[a_]) & set(_fccn19[b_]))
        _cross.append({'view': 'finding_overlap', 'view_id': _cv_sha('overlap|' + _fid19[a_] + '|' + _fid19[b_]), 'layer': 'L2',
                       'findings': [a_, b_], 'finding_ids': [_fid19[a_], _fid19[b_]], 'ccns': both_, 'hospitals_in_both': len(both_),
                       'rule': "distinct CCN in both findings' record sets"})
_cross.append({'view': 'not_shown', 'view_id': _cv_sha('view|not_shown'), 'layer': 'L4', 'not_shown': [t_ for t_, _ in CV_NOT_SHOWN],
               'vectors': sorted({v_ for v_, _ in CV_CELLS})})
_hosp19 = [x for x in _cross if x['view'] == 'hospital']
_P19 = [x for x in _hosp19 if x['kind'] == 'psychiatric hospital']
_G19 = [x for x in _hosp19 if x['kind'] != 'psychiatric hospital']
_GC19 = [n_ for n_ in range(1, 12) if n_ not in CV_NC]
_t78 = [sum(1 for x in _P19 if x['cells'][n_ - 1]['value']) for n_ in range(1, 12)]
_t79 = [sum(1 for x in _G19 if x['cells'][n_ - 1]['value']) for n_ in _GC19]
_ovl19 = [x for x in _cross if x['view'] == 'finding_overlap']
_t80 = [len(_hosp19), sum(len(x['cells']) for x in _hosp19), sum(1 for x in _hosp19 for c2_ in x['cells'] if c2_['value'] is None), len(_ovl19),
        sum(1 for x in _ovl19 if x['hospitals_in_both']), sum(1 for x in _hosp19 if len(x['in_findings']) > 1)]
_gnames19 = [CV_NAMES[n_ - 1] + (' (whole hospital)' if n_ in CV_WHOLE else '') for n_ in _GC19]
b.total('T78', ('Cross-vector view (data/cross_vector.json), hospital by hospital: of the 9 active psychiatric hospitals (T02), those with a value '
                f"above zero in each of the 11 cells, in cell order: {' / '.join(CV_NAMES)}"),
        _t78, 'psychiatric hospitals (CCN) per cell',
        'a cell counts when its value is above zero; the values and the records behind them are in data/cross_vector.json',
        ['pos', 'qcorwa', 'ipf', 'own', 'plinks', 'leie', 'hcris', 'drwidx', 'nppes', 'enr'])
b.total('T79', ('Cross-vector view: of the 24 general hospitals with psychiatric unit beds (T28), those with a value above zero in each of the 7 '
                f"cells carried for them, in cell order: {' / '.join(_gnames19)}; the other 4 cells (owners and linked prescribers) are not "
                'carried for them and stay blank, never zero'),
        _t79, 'general hospitals with psychiatric unit beds (CCN) per cell',
        'a cell counts when its value is above zero; at a general hospital the citation and cost-report cells cover the whole hospital',
        ['pos', 'qcorwa', 'ipf', 'hcris', 'drwidx', 'nppes', 'enr'])
b.total('T80', ('Cross-vector view: hospital rows / cells / cells blank because their source is not carried / pairs of findings / pairs that '
                "share a hospital / roster hospitals in more than one finding (distinct CCN in both findings' record sets)"),
        _t80, 'rows; cells; cells; pairs; pairs; hospitals (CCN)',
        "counted from data/cross_vector.json; a pair shares a hospital when a CCN is in both findings' record sets", ['pos'])


def r01():
    out = ['# 01. The record', '', '_Mental health facilities: WA with national counts beside it. CMS Provider of Services Q3 2026, CMS enrollment and owner files 2026-11-12, CMS psychiatric quality files 2026-10-19, CMS QCOR hospital CMS-2567 file, SAMHSA FindTreatment.gov, WA DOH open data, DSHS Trueblood report. Each count names its rule and its source; values stand side by side and carry no comparison._', '']
    for t in b.totals:
        out.append(f"- {t['id']}. {t['what']}: {fmtv(t['value'])} {t['count_unit']}. Rule: {t['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t['doc_ids']))
    out += ['', '## WA psychiatric hospitals, every CCN on the file (held rows visible)', '',
            '| CCN | Name as listed | City | Ownership type | Beds listed | Accrediting organization | Status | Psychiatric quality row | QCOR citations 2010 to 2026 | Records |', '|---|---|---|---|---|---|---|---|---|---|']
    for c in sorted(wa_all):
        f, rid = wa_all[c]
        st = 'active' if c in wa else f"terminated {f['TRMNTN_EXPRTN_DT'][:4]}-{f['TRMNTN_EXPRTN_DT'][4:6]}-{f['TRMNTN_EXPRTN_DT'][6:]}, code {f['PGM_TRMNTN_CD']} ({TERM[f['PGM_TRMNTN_CD']]})"
        q = ('yes ' + RI(ipf[c][1])) if c in ipf else 'no row'
        out.append(f"| {c} | {f['FAC_NAME']} | {f['CITY_NAME']} | {CTRL.get(f['GNRL_CNTL_TYPE_CD'], f['GNRL_CNTL_TYPE_CD'])} | {format(int(f['BED_CNT']), ',') if (f['BED_CNT'] or '').strip().isdigit() else 'blank on the record'} | {AO.get(f['ACRDTN_TYPE_CD'], f['ACRDTN_TYPE_CD'])} | {st} | {q} | {q_per_psy.get(c, 0):,} | {RI(rid)} |")
    # v20 (key v0.25): name each hospital whose POS record leaves BED_CNT empty, once, right after the table; never printed as 0. No WA row has one.
    _blank_beds = [c for c in sorted(wa_all) if not (wa_all[c][0]['BED_CNT'] or '').strip().isdigit()]
    if _blank_beds:
        out += ['', '- Beds listed reads "blank on the record" where the CMS POS record leaves the bed count empty: it is never printed as 0, and T03 adds nothing for it: '
                + '; '.join(c + ' ' + wa_all[c][0]['FAC_NAME'] for c in _blank_beds) + '. ' + ' '.join([DI('pos')] + [RI(wa_all[c][1]) for c in _blank_beds])]
    # v12 (key v0.13): who runs the two state hospitals, from law; the statutes name hospitals, not CCNs
    fw, rw = wa_all['504003']; fe, re_ = wa_all['504004']
    if not (fw['GNRL_CNTL_TYPE_CD'] == fe['GNRL_CNTL_TYPE_CD'] == '06' and fw['FAC_NAME'] == 'WESTERN STATE HOSPITAL' and fe['FAC_NAME'] == 'EASTERN STATE HOSPITAL'):
        raise core.BuildError('state hospital rows on the POS file are not as key v0.13 recounted them')
    out += ['', '- Who runs the two state hospitals, by law: RCW 72.01.050(1) gives the secretary of social and health services full power to manage and govern the western state hospital and the eastern state hospital, and RCW 72.23.020 establishes both as state hospitals. '
            + f"The file lists them as 504003 {fw['FAC_NAME']} ({fw['CITY_NAME']}, ownership type state) and 504004 {fe['FAC_NAME']} ({fe['CITY_NAME']}, ownership type state). "
            + 'The law names the hospitals and carries no CCN, so this tie is by name and place. '
            + f"[Q:{S(b.law_qid('RCW 72.01.050(1)'))}] [L:RCW 72.01.050(1)] [Q:{S(b.law_qid('RCW 72.23.020'))}] [L:RCW 72.23.020] {RI(rw)} {RI(re_)}"]
    out += ['', '## WA rows in the CMS psychiatric quality file (hours per 1,000 patient hours as CMS published them)', '',
            '- Every quality record in this bundle carries the label facility_self_reported_unverified: each facility submits its own data and CMS publishes it (T52). '
            + f"[Q:{S(b.law_qid('42 CFR 412.433(d)'))}] [Q:{S(b.law_qid('42 CFR 412.433(g)'))}]",
            '- Limit 1. Chemical restraint is not measured: the quality file counts hours of physical restraint and seclusion only, while the hospital rule also counts a drug used as a restriction as a restraint (42 CFR 482.13(e)(1)(i)(B)). '
            + f"[Q:{S(b.law_qid('42 CFR 482.13(e)(1)(i)(B)'))}] {DI('ipf')}",
            '- Limit 2. Polypharmacy is not measured: none of the measure families CMS lists for this file counts patients given more than one psychiatric drug at a time. '
            + f"[Q:{S(G['ipfmeta'])}] {DI('ipfmeta')}",
            '- Limit 3. Drugs given on the ward are inside the daily rate: Medicare pays one per diem for a day of inpatient psychiatric care (42 CFR 412.402), inpatient services include drugs (42 CFR 409.10(a)(5)), and no public file breaks those drugs out. '
            + f"[Q:{S(b.law_qid('42 CFR 412.402 (Federal per diem base rate)'))}] [Q:{S(b.law_qid('42 CFR 412.404(d)(1)'))}] [Q:{S(b.law_qid('42 CFR 409.10(a)(5)'))}] [G:{S(GP['wardrx'])}]",
            '- Limit 4. No report is not evidence that nothing happened: these rates come from each facility\'s own submissions under 42 CFR 412.433(d), and a blank or a missing row says nothing about what happened. '
            + f"[Q:{S(b.law_qid('42 CFR 412.433(d)'))}] {DI('cfr412.433')} [G:{S(GP['ipfqr'])}]", '']
    for i in sorted(ipf_wa):
        f, rid = ipf[i]
        kind = 'psychiatric hospital' if i in pos else 'general-hospital psychiatric unit'
        out.append(f"- {i} {f['Facility Name']} ({kind}): physical restraint {f['HBIPS-2 Overall Rate Per 1000'] or 'blank'}, seclusion {f['HBIPS-3 Overall Rate Per 1000'] or 'blank'}"
                   + (f" (footnotes {f['HBIPS-2 Overall Footnote'] or '-'} / {f['HBIPS-3 Overall Footnote'] or '-'})" if (f['HBIPS-2 Overall Footnote'] or f['HBIPS-3 Overall Footnote']) else '') + f". {RI(rid)}")
    out.append(f"- WA state row: physical restraint {wa_a['S HBIPS-2 Overall Rate Per 1000']} ({wa_a['S HBIPS-2 Overall Num']} hours over {int(wa_a['S HBIPS-2 Overall Den']):,} patient hours); seclusion {wa_a['S HBIPS-3 Overall Rate Per 1000']} ({wa_a['S HBIPS-3 Overall Num']} over {int(wa_a['S HBIPS-3 Overall Den']):,}). {RI(area['WA'][1])}")
    out.append(f"- National row: physical restraint {us_a['N HBIPS-2 Overall Rate Per 1000']} ({us_a['N HBIPS-2 Overall Num']} hours over {int(us_a['N HBIPS-2 Overall Den']):,} patient hours); seclusion {us_a['N HBIPS-3 Overall Rate Per 1000']} ({us_a['N HBIPS-3 Overall Num']} over {int(us_a['N HBIPS-3 Overall Den']):,}). {RI(area['US'][1])}")
    out += ['', '## Psychiatric Residential Treatment Facilities (under 21)', '',
            f"- WA has {sum(1 for v in prtf.values() if v[0]['state_cd'] == 'WA')} PRTF rows on the federal iQIES file; youth residential settings in WA are outside this federal list. {DI('iqies')} [G:{S(GP['prtfwa'])}]",
            f"- Provider type 4 means: \"{qtext[C['prtf']]['quote_text']}\". [Q:{S(C['prtf'])}]",
            '- Active PRTFs by state: ' + ', '.join(f'{s} {n}' for s, n in sorted(cnt(v[0]['state_cd'] for v in prtf_act.values()).items())) + f". {DI('iqies')}", '',
            '## WA ownership: organizations (individual owners are named in the owners section)', '']
    for c in sorted(wa):
        orgs = sorted({(b.rec_by_id[r]['fields']['ORGANIZATION NAME - OWNER'], b.rec_by_id[r]['fields']['ROLE TEXT - OWNER'], b.rec_by_id[r]['fields']['PERCENTAGE OWNERSHIP']) for r in wa_own.get(c, [])})
        if orgs:
            out.append(f"- {c} {wa[c][0]['FAC_NAME']}: " + '; '.join(f"{o} ({role}{', ' + pct + '%' if pct else ''})" for o, role, pct in orgs) + '. ' + ' '.join(RI(r) for r in wa_own[c][:3]) + (f' and {len(wa_own[c]) - 3} more rows' if len(wa_own[c]) > 3 else ''))
        else:
            out.append(f"- {c} {wa[c][0]['FAC_NAME']}: no organization owner rows in the CMS owner file. " + ' '.join(RI(r) for r in wa_enr.get(c, [])) + f" {DI('own')}")
    out += ['', '## WA owner organizations, in name order, with the national count of active psychiatric hospitals each is listed on (roles 34, 35, 43)', '']
    wa_org_names = sorted({b.rec_by_id[r]['fields']['ORGANIZATION NAME - OWNER'] for c in wa for r in wa_own.get(c, [])})
    for name in wa_org_names:
        out.append(f"- {name}: {len(org_ccns.get(name, []))} active psychiatric hospitals in {len(org_states.get(name, []))} states. {DI('own')}")
    out += ['', '## WA rows: the other measures CMS publishes in the same quality file (values as published; blank = no value or footnoted)', '',
            '| CCN | ' + ' | '.join(IPF_MEAS) + ' | Records |', '|---|' + '---|' * len(IPF_MEAS) + '---|']
    for i in sorted(ipf_wa):
        f, rid = ipf[i]
        out.append(f"| {i} | " + ' | '.join((f.get(m) or 'blank') for m in IPF_MEAS) + f" | {RI(rid)} |")
    out += ['', f"- Measure names as CMS describes them in the file: " + '; '.join(f"{m.split(' ')[0]}: \"{next(iter(ipf.values()))[0].get(k, '')}\"" for m, k in
            [('SMD', 'SMD Measure Description'), ('TR-1', 'TR-1 Measure Description'), ('FAPH', 'FAPH Measure Description'), ('MedCont', 'MedCont Measure Desc')] if next(iter(ipf.values()))[0].get(k)) + f". {DI('ipf')}",
            '', '## WA restraint and seclusion hours beside the state total (T23, T24)', '',
            f"- The CMS state figure pools all 18 WA rows: {wa_a0['S HBIPS-2 Overall Num']} hours of physical restraint, of which 500064 Harborview reported {ipf['500064'][0]['HBIPS-2 Overall Num']}; {wa_a0['S HBIPS-3 Overall Num']} hours of seclusion, of which Harborview reported {ipf['500064'][0]['HBIPS-3 Overall Num']} and 504004 Eastern State {ipf['504004'][0]['HBIPS-3 Overall Num']}. {RI(area['WA'][1])} {RI(ipf['500064'][1])} {RI(ipf['504004'][1])}",
            '', '## Hospital cost reports: pharmacy lines as filed (form 2552-10, Worksheet A column 7; mental-health side of the shared pharmacy lane)', '',
            f"- Line meanings from the CMS form and instructions: \"{qtext[C['hc15']]['quote_text']}\", \"{qtext[C['hc73']]['quote_text']}\", \"{qtext[C['hccol7']]['quote_text']}\" [Q:{S(C['hc15'])}] [Q:{S(C['hc73'])}] [Q:{S(C['hccol7'])}]",
            '- Amounts are what each hospital reported, unaudited unless the status says so. A blank line means no amount was entered on that line, not zero; a hospital can carry drug costs on other lines. No per-day or per-bed figure is computed.' + f" {DI('hcris')}", '',
            '| CCN | Name as listed | Fiscal year | Status | Line 15 Pharmacy | Line 73 Drugs Charged to Patients | Records |', '|---|---|---|---|---|---|---|']
    for rn, (f, rid) in sorted(hc.items(), key=lambda x: (x[1][0]['CCN'], x[1][0]['Fiscal year begin'][-4:] + x[1][0]['Fiscal year begin'][:5])):
        l15 = f['Wkst A line 15 Pharmacy, col 7 net expenses for allocation']; l73 = f['Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation']
        out.append(f"| {f['CCN']} | {wa_all[f['CCN']][0]['FAC_NAME']} | {f['Fiscal year begin']} to {f['Fiscal year end']} | {HC_STATUS.get(f['Report status code'], f['Report status code'])} | {('$' + format(int(float(l15)), ',')) if l15 else 'blank'} | {('$' + format(int(float(l73)), ',')) if l73 else 'blank'} | {RI(rid)} |")
    out.append(f"- WA psychiatric hospital CCNs with no FY2024 hospital cost report in the file: {', '.join(hc_without)}. {DI('hcris')}")
    out += ['', '## WA general and critical access hospitals with psychiatric unit beds (T28 to T30, T34)', '',
            f"- Bed field meaning from the CMS layout: \"{qtext[C['psyunit']]['quote_text']}\" [Q:{S(C['psyunit'])}]",
            '- QCOR citations here are counted over the whole hospital: the file does not say which ward a citation concerns.' + f" {DI('qcor')} [G:{S(GP['unitcit'])}]", '',
            '| CCN | Name as listed | City | Hospital type | Psychiatric unit beds | Psychiatric quality row | QCOR citations, whole hospital | Restraint or seclusion | Pharmaceutical services | Drug administration | Records |',
            '|---|---|---|---|---|---|---|---|---|---|---|']
    for c in sorted(unit):
        f, rid = unit[c]; g_, grid = uq[c]
        out.append(f"| {c} | {f['FAC_NAME']} | {f['CITY_NAME']} | {'critical access' if f['PRVDR_CTGRY_SBTYP_CD'] == '11' else 'short term'} | {_int(f['PSYCH_UNIT_BED_CNT'])} | "
                   f"{('yes ' + RI(ipf[c][1])) if c in ipf else 'no row'} | {g_['Citations, whole hospital']:,} | {g_['Restraint or seclusion citations (A0154 to A0214)']} | "
                   f"{g_['Pharmaceutical services citations (A0489 to A0509)']} | {g_['Drug administration citations (A0405, A0406)']} | {RI(rid)} {RI(grid)} |")
    out += ['', "## QCOR citations at the WA psychiatric hospitals in the three tag groups (T32, T43)", '',
            "- Each row below carries the inspectors' own text in its record (field: " + TXT + '), unless the name screen held it. Tag meanings are the file\'s own Deficiency Description.' + f" {DI('qcorwa')}", '']
    for r in sorted(q_fam_rows, key=lambda r: (r['CCN'], r['Survey Date'], r['Deficiency Tag'], r['_row'])):
        rid = q_rec[r['_row']]
        held = ' (text held by the name screen)' if r['_row'] in q_held else ''
        out.append(f"- {r['CCN']} {wa_all[r['CCN']][0]['FAC_NAME']}, {r['Survey Date']} ({r['Survey Type']}): {r['Deficiency Tag']} {r['Deficiency Description']}, {r['Deficiency Tag Type'].lower()} level{held}. {RI(rid)}")
    out += ['', '## SAMHSA FindTreatment.gov: WA mental health records with a hospital inpatient or residential setting (T35 to T37)', '',
            '- Self-reported by each facility to SAMHSA. No CCN or license number is given, so no record is joined to a CMS or DOH row.' + f" {DI('samhsa')} [G:{S(GP['samhsaid'])}]",
            f"- Washington is state ID 15 in the API guide: \"{qtext[G['samhsa15']]['quote_text']}\" [Q:{S(G['samhsa15'])}]", '',
            f'| Name as listed | City | Facility type | Service setting | License, certification or accreditation (as listed) | Records ({DI("samhsa")}) |', '|---|---|---|---|---|---|']
    for irow, (f, rid) in sorted(sm_rec.items(), key=lambda x: (x[1][0]['name1'], x[1][0]['name2'], x[1][0]['city'], x[0])):
        if any(t in f['Service Setting'] for t in ('Hospital inpatient', 'Residential')):
            nm_ = f['name1'] + (' / ' + f['name2'] if f['name2'] else '')
            out.append(f"| {nm_} | {f['city']} | {f['Facility Type'] or 'not listed'} | {f['Service Setting']} | {f['License/Certification/Accreditation'] or 'not listed'} | {RI(rid)} |")
    # v17 (key v0.19): the provider-number population, its link rows and its plain limits
    _t = {t_['id']: t_['value'] for t_ in b.totals}
    _fac = lambda c_: (wa.get(c_) or unit.get(c_))[0]['FAC_NAME']
    out += ['', '## Organization provider numbers (NPPES), their own population (T68 to T71)', '',
            f"- {_t['T68'][0]:,} organization provider numbers in the national provider registry (NPPES) have their primary practice location in Washington and hold a mental health code from the National Uniform Claim Committee's code set. They are their own population: they and the 33 hospitals, the prescribers and the SAMHSA listings are never added together. {DI('nppes')} {DI('nucc')}",
            f"- A code counts in any taxonomy slot: {_t['T68'][1]:,} hold one as their primary taxonomy and {_t['T68'][2]:,} hold one only in another slot. {DI('nppes')} {DI('nucc')}",
            f"- A provider number is tied to a hospital only by a CMS enrollment row that carries both the NPI and the CCN, never by name or address: {_t['T69'][1]} provider numbers reach {_t['T69'][2]} of the 33 hospitals this way, one row each. {DI('enr')} {DI('nppes')}",
            f"- The codes are entered by the organization itself when it registers in NPPES. A code is not a state license, and no file here says what care the state licensed each organization to give. {DI('nppes')} [G:{S(GP['nppescode'])}]",
            f"- NPPES's secondary practice locations are not used: an organization is placed only by its primary business practice location. {DI('nppes')}",
            f"- A provider number with no link row may still work with a hospital; a missing link row proves nothing either way. {DI('enr')} [G:{S(GP['nppescode'])}]", '',
            f'| NUCC code | Classification (NUCC) | Specialization (NUCC) | Provider numbers | Documents ({DI("nppes")} {DI("nucc")}) |', '|---|---|---|---|---|']
    for c_, v_ in zip(ORG_IN, _t['T70']):
        out.append(f"| {c_} | {NUCC[c_]['Classification'].strip()} | {NUCC[c_]['Specialization'].strip() or 'none'} | {v_:,} | {DI('nppes')} {DI('nucc')} |")
    out += ['', f"- Left out because they hold only codes that NUCC names for developmental or physical disability or for substance use, counted under each such code: " + '; '.join(f"{c_} {nucc_read(c_)}, {v_:,}" for c_, v_ in zip(ORG_LEFT, _t['T71'])) + f". {DI('nppes')} {DI('nucc')}", '',
            f'| NPI | Organization name (NPPES) | CCN | Hospital (CMS) | Enrollment ID | Records ({DI("nppes")} {DI("enr")}) |', '|---|---|---|---|---|---|']
    for rid_, (npi_, ccn_, onm_) in sorted(_pn_pairs.items(), key=lambda x: (x[1][0], x[1][1])):   # NPI, then CCN (key v0.19 spine_row order; X46)
        out.append(f"| {npi_} | {b.rec_by_id[org_rec[npi_]]['fields']['Provider Organization Name (Legal Business Name)']} | {ccn_} | {_fac(ccn_)} | {b.rec_by_id[rid_]['fields']['ENROLLMENT ID']} | {RI(org_rec[npi_])} {RI(rid_)} |")
    out += ['', '## WA DOH open data: facility credential rows (T38, T39; partial)', '',
            "- The file holds only credentials entered in DOH's newer system, and each row names a placeholder or an applicant, never the facility. Applicants' names are never carried; only counts are." + f" {DI('dohmeta')} [G:{S(GP['dohnames'])}]", '',
            f'| Credential type | Status | Credential rows | Records ({DI("doh")}) |', '|---|---|---|---|']
    for r in sorted((x for x in b.records if x['stream'] == 'wa_doh_credential_counts'), key=lambda x: (x['fields']['Credential type'], x['fields']['Status'])):
        out.append(f"| {r['fields']['Credential type']} | {r['fields']['Status']} | {r['fields']['Credential rows']} | {RI(r['record_id'])} |")
    out += ['', '## People held in jail awaiting competency services (DSHS Trueblood report; T40 to T42)', '',
            f"- Law, RCW 10.77.605(1)(b): \"{qtext[b.law_qid('RCW 10.77.605(1)(b)')]['quote_text']}\" [Q:{S(b.law_qid('RCW 10.77.605(1)(b)'))}] [L:RCW 10.77.605(1)(b)]",
            f"- Law, RCW 10.77.605(2)(b): \"{qtext[b.law_qid('RCW 10.77.605(2)(b)')]['quote_text']}\" [Q:{S(b.law_qid('RCW 10.77.605(2)(b)'))}] [L:RCW 10.77.605(2)(b)]",
            f"- The court order behind the jail fines, as DSHS quotes it on the sheet: \"{qtext[G['tbfinej']]['quote_text']}\" [Q:{S(G['tbfinej'])}]",
            f"- How DSHS counts: \"{qtext[G['tbpdj']]['quote_text']}\" [Q:{S(G['tbpdj'])}] [Q:{S(G['tbpdi'])}]",
            f"- Average monthly jail-based competency evaluation orders signed, July 2022 to September 2026: \"{qtext[G['tbeval']]['quote_text']}\" {RI(tb_rec['eval'][1])} [Q:{S(G['tbeval'])}]",
            f"- Average monthly restoration orders signed, same period: \"{qtext[G['tbrest']]['quote_text']}\" {RI(tb_rec['rest'][1])} [Q:{S(G['tbrest'])}]",
            '- October 2026 fines summary rows: ' + '; '.join(f"{k[0]} {k[1].title()}: {v[0]['Person-days total']} person-days, ${v[0]['Dollars total']:,}" for k, v in tb_rec.items() if isinstance(k, tuple)) + '. '
            + ' '.join(RI(v[1]) for k, v in tb_rec.items() if isinstance(k, tuple)),
            f"- State-run places outside every CMS file: \"{qtext[G['tbsteil']]['quote_text']}\" [Q:{S(G['tbsteil'])}] [G:{S(GP['stateonly'])}]",
            '- These are totals by state hospital. The case sheets and the good-cause appendix list court orders, defendants, attorneys and evaluators; none of that is carried.' + f" [G:{S(GP['jails'])}]"]
    out += ['', '## Disability Rights Washington reports (T44)', '',
            '- Disability Rights Washington is the state protection and advocacy system. Its reports page lists the report pages below; each record gives the page, its date, how many PDFs it links and which roster hospitals its PDFs name by their exact CMS name. No report text is carried, because the reports tell individual stories.'
            + f" {DI('drwidx')} [G:{S(GP['drwfac'])}]",
            '- One report title names a person subjected to the system. Its title, page and PDFs are held: the record counts its PDFs and says it is held. '
            + ' '.join(RI(rid) for f, rid in drw_rec if f['Report page'] == 'held'), '',
            f"| Date published | Title as listed | PDFs | Roster hospitals named | Record ({DI('drwidx')}) |", '|---|---|---|---|---|']
    for f, rid in sorted(drw_rec, key=lambda x: (x[0]['Date published (as listed)'], x[0]['Report page'])):
        out.append(f"| {f['Date published (as listed)'][:10]} | {f['Title as listed']} | {f['PDFs linked']} | {f['WA roster hospitals named by exact CMS POS name'] or 'none'} | {RI(rid)} |")
    out += ['', '## Prescribers and drugs (T45 to T56)', '',
            '- Every WA prescriber with Medicare Part D claims in 2024 is a record in this bundle (T53), named as CMS publishes the row and listed by NPI, with the official-ID links (T54), the address links labeled shared_detail (T55) and the CMS-flagged drug rows of the prescribers linked to a facility (T56). Patients never appear.'
            + f" {DI('pprescr')} {DI('plinks')} {DI('paddr')} {DI('pflag')} [G:{S(GP['partd'])}]",
            '- Official-ID link records carry the CMS record type as a label: Reassignment (official_id_reassignment) or Physician Assistant (official_id_physician_assistant_record). A link does not show where the prescriber practices or whom they treat.'
            + f" {DI('plinks')}",
            '- Owner files are joined to prescribers by official ID only (next section); owner-file individuals who are not enrolled Medicare providers are not joined, because no public file gives their NPI.' + f" [G:{S(GP['ownerjoin'])}]",
            '- Part D counts prescriptions filled under Medicare drug plans: outpatient and discharge prescriptions. It does not show drugs given on the ward, which are inpatient hospital services (Limit 3 above).' + f" [Q:{S(G['pdpde'])}] [G:{S(GP['wardrx'])}]",
            '- Drug flag definition: ' + K4['drug_flag_rule'] + f" {DI('geo')} [G:{S(GP['nocmsflag'])}]",
            '- Address key: ' + K4['address_key'] + f" {DI('nppes')} [G:{S(GP['nppesself'])}]",
            '- Official-ID links come from the CMS reassignment file: an individual NPI reassigns Medicare billing to the organization whose CMS PAC ID holds the facility enrollment. The links reach the WA psychiatric hospitals and nursing homes; the 24 general hospitals with psychiatric unit beds are not linked.'
            + f" {DI('plinks')} [G:{S(GP['offgen'])}]",
            '- A blank Part D count is CMS suppression of a value from 1 to 10, never zero, and a drug with fewer than 11 claims for a prescriber has no row at all, so a missing row does not mean the drug was never prescribed.' + f" [Q:{S(G['pdsup'])}] [Q:{S(G['pd11'])}]",
            '- No drug cost per patient-day is computed.' + f" [G:{S(GP['perday'])}]"]
    out += ['', '## Owners named in the CMS owner file (T57 to T59)', '',
            f"- The individuals CMS lists in its hospital owner file for the active WA psychiatric hospitals are records in this bundle (T57): {len(wa_ind_all)} rows, "
            f"{len({b.rec_by_id[r]['fields']['ASSOCIATE ID - OWNER'] for r in wa_ind_all})} people, {len(wa_ind)} hospitals, named as CMS lists them with role and association date; no street address or ZIP is carried. "
            'Roles as listed: ' + ', '.join(f'{k.lower()} {v}' for k, v in sorted(wa_roles.items(), key=lambda kv: (-kv[1], kv[0]))) + '. The readable view prints the names from the records.'
            + f" {DI('own')} {DI('enr')}",
            '- Per hospital: ' + '; '.join(f"{c} {wa[c][0]['FAC_NAME']} {len(wa_ind[c])} rows" for c in sorted(wa_ind)) + f". {DI('own')}",
            f"- A prescriber is the same person as an owner-file individual only by official ID: the owner's PAC ID is the PECOS associate control ID of the prescriber's NPI in the Medicare provider enrollment file. "
            f"{len({b.rec_by_id[r]['entity_id'] for r in id_link_recs})} WA prescribers meet that test (T58). " + ' '.join(RI(r) for r in id_link_recs) + f" {DI('ppef')} {DI('own')}",
            f"- A same name is not proof of the same person. {len(m_all)} WA prescribers share a first and last name with an owner-file individual: {len(m_same)} are the ID matches above, "
            f"{len(m_ruled)} are ruled out because the owner's PAC ID leads to another NPI, and {len(m_lead)} have no ID bridge; their {len(lead_recs)} pairs are kept as same-name leads labeled shared_detail_not_identity, and no finding uses them (T59)."
            + f" {DI('own')} {DI('ppef')} [G:{S(GP['ownerjoin'])}]",
            '- The enrollment file used for the ID bridge (extract 2026-09-29) is older than the owner file (2026-11-12).' + f" [G:{S(GP['ppefage'])}]"]
    _t61 = [t_ for t_ in b.totals if t_['id'] == 'T61'][0]['value']
    out += ['', '## Federal exclusion list, joined by NPI (T61, T62)', '',
            f"- The HHS Office of Inspector General list of current exclusions (LEIE) was checked against every WA prescriber with Medicare Part D claims in 2024 (T53), by NPI only, never by name. "
            f"{_t61[1]} of the {fmtv(_t61[0])} are on it, 1 row each (T61); the exclusion types, as the list prints them, are counted in T62. {DI('leie')} {DI('pprescr')}",
            '- Medicare Part D 2024 is a yearly total for each prescriber, so it cannot show whether any prescription came after an exclusion date. The table puts the exclusion date beside the prescribing year and nothing more.'
            + f" [G:{S(GP['rxafter'])}]",
            '- This is the current list (UPDATED.csv). People who were reinstated are not on it, so a prescriber who is not on it is not currently excluded, which is not the same as never excluded. None of these rows shows a reinstatement or waiver date.'
            + f" {DI('leie')} [G:{S(GP['pastexcl'])}]",
            "- Each LEIE row is carried with the name as the OIG list prints it (last name, first name, middle name, business name), the NPI, the general and specialty fields as the list gives them, the exclusion type and date, the reinstatement and waiver fields and the state on the row. UPIN, birth date and address are left out. The table prints two names for each row: the prescriber's name as CMS Part D lists it, and the name as the OIG list prints it (last name, then first and middle name, or the business name when the list prints one). The join is still the NPI alone, never the name."
            + f" {DI('leie')}",
            '- Each exclusion type is printed as the list prints it; what each code means is not quoted here.' + f" [G:{S(GP['excltype'])}]",
            '', f"| NPI | Prescriber, as CMS Part D lists it | Name, as the OIG list prints it | Part D year | LEIE exclusion type | LEIE exclusion date | Records ({DI('pprescr')} {DI('leie')}) |", '|---|---|---|---|---|---|---|']
    for rid_ in leie_rx_recs:
        f_ = b.rec_by_id[rid_]['fields']
        if '|' in leie_name(f_):
            raise core.BuildError('an OIG name holds a table bar')
        out.append(f"| {f_['NPI']} | {b.entities[f_['NPI']]['name_as_listed']} | {leie_name(f_)} | 2024 | {f_['EXCLTYPE']} | {_iso(f_['EXCLDATE'])} | {RI(_pd_rid[f_['NPI']])} {RI(rid_)} |")
    _t63 = [t_ for t_ in b.totals if t_['id'] == 'T63'][0]['value']
    out += ['', '## Prescriber spine, joined by official ID (T50, T63)', '',
            f"- Each official-ID link record that lands on a roster hospital (T50) is also a row of the prescriber spine in the explorer files: keyed by the prescriber's NPI, pointing at the hospital's CCN, public and labeled official_id. "
            f"{_t63[0]} rows, {_t63[3]} prescribers, {_t63[4]} of the {_t63[5]} roster hospitals (T63). {DI('plinks')}",
            "- A link row is a billing or employment tie to the organization that holds the hospital's Medicare enrollment (the same CMS PAC ID). It says nothing about the hospital as a place of practice or about any patient, and each row points to its link record, which carries the CMS record type and the link's own wording."
            + f" {DI('plinks')}",
            f"- A roster hospital with no link row reads 0 beside the {_t63[5]}; no link row proves nothing, because links for the general hospitals with psychiatric unit beds are not built and many doctors bill through their own groups."
            + f" [G:{S(GP['offgen'])}]",
            '- Address links (shared detail, T55) never become spine rows. The rows carry no counts from Part D, and the spine file lists them by NPI, then CCN.'
            + f" {DI('plinks')}"]
    _t64 = [t_ for t_ in b.totals if t_['id'] == 'T64'][0]['value']
    _t65 = [t_ for t_ in b.totals if t_['id'] == 'T65'][0]['value']
    _noipf = set(unit_noipf)
    out += ['', '## Public money spine, joined by CCN (T26, T64)', '',
            f"- Each FY2024 hospital cost report record in this bundle is also a row of the public money spine in the explorer files: keyed by the hospital's CCN, public and labeled official_id. "
            f"{_t64[0]} rows, {_t64[1]} of the {_t64[2]} roster hospitals (T64): {len(hc)} reports of the psychiatric hospitals (T26), one of which filed two for the year, each its own row, "
            f"and {_t65[0]} of the general hospitals with psychiatric unit beds (T65), which cover the whole hospital, not the psychiatric unit alone. {DI('hcris')}",
            '- A row points to the cost report record as reported to CMS on form 2552-10: the report header and the Worksheet A column 7 amounts on lines 15 and 73, with a blank line kept blank. It is a cost report, not a payment record, and it shows nothing about any patient.'
            + f" {DI('hcris')}",
            f"- Each general hospital record covers the whole hospital, not the psychiatric unit alone, and is labeled so. It also carries line 40, the cost center the form names \"{qtext[C['hc40']]['quote_text']}\" [Q:{S(C['hc40'])}]; "
            f"line 40 holds a value in {_t65[5]} of the {_t65[0]} reports, and a blank line means no amount on that line, not zero. {DI('hcris')} [G:{S(GP['unitwhole'])}]",
            f"- Beside the psychiatric quality file: {len(_no40 & _noipf)} of the {len(_noipf)} hospitals with psychiatric unit beds that have no row there (T30) show no amount on line 40, and {len(_no40 - _noipf)} with a row there shows none. Neither file says why. {DI('hcris')} {DI('ipf')}",
            "- A hospital's money that is not on these lines is not in this source, which is not the same as none. The spine file lists the rows by CCN, then record. No amount is summed, divided or compared across hospitals."
            + f" {DI('hcris')}"]
    _t66 = [t_ for t_ in b.totals if t_['id'] == 'T66'][0]['value']
    _t67 = [t_ for t_ in b.totals if t_['id'] == 'T67'][0]['value']
    _r29 = [t_ for t_ in b.totals if t_['id'] == 'T29'][0]['value'][2]
    out += ['', '## Treatment directory listings (SAMHSA), their own population (T66, T67)', '',
            f"- {_t66[0]} listings self-reported to SAMHSA's FindTreatment.gov directory (T66) are their own population in the explorer files, counted by listing, beside the {_r29} roster hospitals counted by CCN (T29); the two are never added together. {DI('samhsa')}",
            f"- SAMHSA publishes no facility ID, so no listing is joined to a hospital. A listing's population id is this bundle's own record id, written samhsa: and then the record id; the row a listing had in SAMHSA's answer is not an id. {DI('samhsa')} [G:{S(GP['samhsaid'])}]",
            f"- Counted by listing, never merged: {_t66[0]} listings and {_t66[1]} distinct name and address entities (listed name, second name, street and city). {DI('samhsa')}",
            f"- {_t67[1]} listings share the street address key used in the prescriber section with {_t67[2]} roster hospitals (T67). That is a shared detail, not identity: those rows are shown only in the admin edition and count toward no total. {_dir_nokey} listings have no street number to key on. {DI('samhsa')} {DI('pos')}"]
    # v18 (key v0.23): the DSHS residential settings, a separate population (T72 to T77)
    _t72, _t73, _t74, _t75, _t76, _t77 = ([t_ for t_ in b.totals if t_['id'] == i_][0]['value'] for i_ in ('T72', 'T73', 'T74', 'T75', 'T76', 'T77'))
    _lq = lambda c: f"\"{qtext[b.law_qid(c)]['quote_text']}\" [Q:{S(b.law_qid(c))}] [L:{c}]"
    _dd = f"{DI('dshs_esf')} {DI('dshs_afh')} {DI('dshs_alf')}"
    _blank = {}
    for k_ in ('esf', 'afh', 'alf'):
        _rs_k = [b.rec_by_id[rid_]['fields'] for (kk_, rid_) in _rs_rec.values() if kk_ == k_]
        _blank[k_] = [c_ for c_ in _rs_k[0] if all(not str(f_.get(c_) or '').strip() for f_ in _rs_k)]
    _bl = lambda k_, nm_: (f"in the {nm_} rows {', '.join(_blank[k_][:-1]) + ' and ' + _blank[k_][-1] if len(_blank[k_]) > 1 else _blank[k_][0]} "
                           f"{'are' if len(_blank[k_]) > 1 else 'is'} blank in every row") if _blank[k_] else f"no {nm_} field is blank in every row"
    out += ['', '## DSHS residential settings with behavior support contracts, a separate population (T72 to T77)', '',
            f"- {_t72[0]:,} residential settings that DSHS lists with a behavior support contract or as an enhanced services facility (T72) are a separate population in the explorer files, "
            f"one record per license, beside the {_r29} roster hospitals counted by CCN (T29); the two are never added together, and no setting is counted in any other population here. {_dd}",
            f"- By type (T72): {_t72[1]} enhanced services facilities on the DSHS locator, {_t72[2]:,} adult family homes whose DSHS contract list holds Expanded Community Services, "
            f"and {_t72[3]} assisted living facilities whose list holds Assisted Living Services ECS. Each record keeps the facility name as DSHS lists it. {_dd}",
            f"- What an expanded community services contract covers, in the waiver rule: {_lq('WAC 388-106-0336(1)')} {DI('dshs_afh')} {DI('dshs_alf')}",
            f"- {_t73[0]:,} of the adult family homes also hold a specialized behavior support contract (T73), which in the rule adds six to eight hours a day of individualized staff time: "
            f"{_lq('WAC 388-106-0336(2)')} {DI('dshs_afh')}",
            f"- {_t73[1]} of the {_t72[3]} assisted living facilities also hold a community stability supports contract (T73): {_lq('WAC 388-106-0336(3)')} {DI('dshs_alf')}",
            f"- What an enhanced services facility is, in state law and in the waiver rule: {_lq('RCW 70.97.010(5)')} {_lq('WAC 388-106-0336(4)')} {DI('dshs_esf')}",
            f"- DSHS states, on its specialty contracts page: \"{qtext[Q_ESF]['quote_text']}\" [Q:{S(Q_ESF)}] {DI('dshs_contracts')}",
            f"- The program, in state law: {_lq('RCW 70.97.010(6)')}",
            f"- Who may get waiver services: the rule requires all of its criteria, and one of them names a state mental hospital or a hospital's psychiatric unit that has found the person ready for discharge: "
            f"{_lq('WAC 388-106-0338(1)')}",
            f"- A contract means a setting may serve people under it, not how many do: the DSHS lists name the contract types a setting holds, not its residents or which contracts are in use. "
            f"{DI('dshs_afh')} {DI('dshs_alf')} [G:{S(GP['dshsuse'])}]",
            f"- The licensed beds DSHS lists (T74): {_t74[0]:,} at the adult family homes in T72, {_t74[1]:,} of them at the homes that also hold a specialized behavior support contract, "
            f"and {_t74[2]:,} at the assisted living facilities in T72. They are every licensed bed of the setting, not beds set aside for a contract; the enhanced services facility locator lists no bed count. {_dd}",
            f"- Context, not a population (T75): the DSHS lookup lists {_t75[0]:,} open adult family home licenses, {_t75[1]:,} of them with the mental health specialty, and {_t75[2]} assisted living facility licenses. "
            f"A setting there is in this population only if it holds the contract. {DI('dshs_afh')} {DI('dshs_alf')}",
            f"- {_t76[0]} of the {_t72[1]} enhanced services facilities show a DSHS license number, read from the facility's reports link; {_t76[1]} shows none, so its id here is made from its name, street and city "
            f"as listed, never a guessed number (T76). {DI('dshs_esf')}",
            f"- {_t77[0]} link rows (T77): no DSHS list carries a CCN or an NPI, so no setting is joined to a hospital. {_t77[2]} settings have a listed street address that equals a roster hospital's "
            f"address key, the one used in the prescriber section; {len(_rs_nokey)} have no street number to key on. {_dd} {DI('pos')}",
            f"- Fields are kept as DSHS lists them, without contact person, telephone, fax or mailing address. {_bl('afh', 'adult family home')[0].upper() + _bl('afh', 'adult family home')[1:]}; {_bl('alf', 'assisted living')}; "
            f"{_bl('esf', 'enhanced services facility')}. Blank is not zero. {_dd}",
            '', f"| Listed id | Name as DSHS lists it | City | County | Accepts Medicaid | Record {DI('dshs_esf')} |", '|---|---|---|---|---|---|']
    for i_ in _rs_ids:
        k_, rid_ = _rs_rec[i_]
        if k_ != 'esf':
            continue
        f_ = b.rec_by_id[rid_]['fields']
        out.append(f"| {i_} | {f_['FacilityName']} | {f_['LocationCity']} | {f_['LocationCounty'] or 'blank'} | {f_['AcceptsMedicaid'] or 'blank'} | {RI(rid_)} |")
    # v19 (key v0.24): the hospital-by-hospital cross-vector view
    _short = lambda k_: k_.split('.', 2)[-1] if k_.startswith('export.mh.') else k_
    _ftoks = ' '.join(f"[F:{S(_fid19[k_])}]" for k_ in _defs19)
    out += ['', '## Cross-vector view: hospital by hospital (T78 to T80)', '',
            '_Facts set beside each other, hospital by hospital. Nothing is added up across record types and no hospital is put ahead of another. '
            'Every cell in data/cross_vector.json lists the records it comes from, and every blank says why._', '',
            f"- data/cross_vector.json holds one row per roster hospital (T29): {_t80[0]} rows of {len(CV_CELLS)} cells, each cell with its value and the "
            f"records it rests on, or the reason it is blank (T80). Records are matched by official IDs only: CCN, NPI and CMS enrollment and owner IDs. {DI('pos')}"]
    for n_ in range(1, 12):
        field_ = CV_CELLS[n_ - 1][1]
        cites_ = ' '.join(DI(k_) for k_ in CV_DOCS[n_])
        if n_ in CV_NC:
            out.append(f"- {field_}: {_t78[n_ - 1]} of 9 psychiatric hospitals; general hospitals with psychiatric unit beds: not carried. "
                       f"{cites_} [G:{S(GP[CV_NC[n_][0]])}]")
        else:
            wh_ = ' (whole hospital, not the psychiatric unit alone)' if n_ in CV_WHOLE else ''
            out.append(f"- {field_}: {_t78[n_ - 1]} of 9 psychiatric hospitals; {_t79[_GC19.index(n_)]} of 24 general hospitals with psychiatric unit beds{wh_}. {cites_}")
    out.append(f"- No roster hospital is in more than one finding (T80); the table below names each hospital's finding. {_ftoks}")
    for t_, cs_ in CV_NOT_SHOWN:
        out.append(f'- Not shown by this view: {t_}. ' + ' '.join(_cv_tok(k_, v_) for k_, v_ in cs_))
    out += ['', '### Hospitals in both of two findings', '']
    for x in _ovl19:
        a_, b2_ = x['findings']
        out.append(f"- {_short(a_)} and {_short(b2_)}: {x['hospitals_in_both']} hospitals in both. [F:{S(x['finding_ids'][0])}] [F:{S(x['finding_ids'][1])}]")
    out += ['', '### Each hospital, cell by cell', '',
            '| CCN | Hospital as CMS lists it | Kind | ' + ' | '.join(CV_COLS) + ' | Findings | Record |',
            '|' + '---|' * (len(CV_COLS) + 5)]
    for x in _hosp19:
        vals_ = ['not carried' if c2_['value'] is None else f"{c2_['value']:,}" for c2_ in x['cells']]
        fs_ = '; '.join(_short(k_) for k_ in x['in_findings']) or 'none'
        out.append('| ' + ' | '.join([x['entity_id'], x['name_as_listed'], x['kind']] + vals_ + [fs_]) + f" | {RI(x['cells'][0]['record_ids'][0])} |")
    return out


def r02():
    out = ['# 02. Findings', '', '_Each finding carries a status (found or candidate) and, beside it, a kind. Nothing here is a legal conclusion._', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        tok = f"[F:{S(f['finding_id'])}]"
        out += [f"## {f['definition_id']} (v{f['definition_version']})", '',
                f"- Status: {f['status']}. Kind: {', '.join(f['kinds'])}. Domains: {', '.join(f['domains'])}. Count: {f['count']} {f['count_unit']}. {tok}",
                f"- {f['statement']} {tok}"]
        for q in f['law_quote_ids']:
            cite = [x['cite'] for x in b.law if x['quote_id'] == q][0]
            out.append(f"- Law, {cite}: \"{qtext[q]['quote_text']}\" [Q:{S(q)}] [L:{cite}]")
        for q in f.get('guidance_quote_ids', []):
            out.append(f"- CMS guidance ({qtext[q]['location']}): \"{qtext[q]['quote_text']}\" [Q:{S(q)}]")
        for q in f.get('code_quote_ids', []):
            out.append(f"- CMS code meaning ({qtext[q]['location']}): \"{qtext[q]['quote_text']}\" [Q:{S(q)}]")
        ents = sorted({b.rec_by_id[r]['entity_id'] for r in f['record_ids']})
        if len(ents) <= 12:
            for r in f['record_ids']:
                rr = b.rec_by_id[r]
                out.append(f"- Record: {rr['entity_id']} {rr['fields'].get('FAC_NAME', '')}, {rr['fields'].get('CITY_NAME', '')} {rr['fields'].get('STATE_CD', '')}. {RI(r)}")
        else:
            out.append(f"- Records: {len(ents)} CCNs, by state " + ', '.join(f'{k} {v}' for k, v in f.get('states', {}).items()) + f". {tok}")
        for ns in f['not_shown']:
            out.append(f"- Not shown: {ns}. {tok}")
        out.append(f"- How the label is given: kind = {f['label_rule']['kind']}; status = {f['label_rule']['status']}. {tok}")
        out.append('')
    return out


def r03():
    out = ['# 03. Gaps and conflicts', '', '## Gaps', '']
    for g in sorted(b.gaps, key=lambda x: x['gap_id']):
        bl = ', '.join(('finding ' + S(x)) if re.fullmatch('[0-9a-f]{64}', x) else x for x in g['blocks'])
        out.append(f"- {g['required_item']}. Why: {g['why_required']}. Blocks: {bl}. Where it usually comes from: {g['where_it_usually_comes_from']}."
                   + (f" Failure flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" [G:{S(g['gap_id'])}]")
    out += ['', '## Failure flags raised in this build', '']
    for fl in sorted(b.flags):
        gid = [g['gap_id'] for g in b.gaps if g['failure_flag'] == fl][0]
        out.append(f"- {fl} [G:{S(gid)}]")
    out += ['', '## Contradictions', '', '_No contradiction rows. A contradiction needs quotes from two different documents that conflict; none were recorded._', '',
            f"- The {len(term_ipf)} terminated psychiatric hospital CCNs that still have a quality row are not listed as contradictions: each terminated on or after "
            f"{min(pos[c][0]['TRMNTN_EXPRTN_DT'] for c in term_ipf)[:4]}-{min(pos[c][0]['TRMNTN_EXPRTN_DT'] for c in term_ipf)[4:6]}-{min(pos[c][0]['TRMNTN_EXPRTN_DT'] for c in term_ipf)[6:]}, inside or after the 2024 measure period. {DI('pos')} {DI('ipf')}"]
    return out


def r04():
    out = ['# 04. Findings packet', '', '## 1. Findings with law and record', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        lq = ' '.join(f"[Q:{S(q)}]" for q in f['law_quote_ids'])
        out.append(f"- ({f['status']}; {', '.join(f['kinds'])}) {f['statement']} {len(f['record_ids'])} records. [F:{S(f['finding_id'])}]" + (f' {lq}' if lq else ''))
    out += ['', '## 2. Organization-name matches (shared detail, not identity; never a finding)', '',
            f"- Names checked: {len(nm['fec_schedule_a'])} with FEC, {len(nm['regulations_gov'])} with Regulations.gov on the five psychiatric facility payment rule dockets. {DI('names')}"]
    for r in name_recs:
        rr = b.rec_by_id[r]; f = rr['fields']
        if f['source'] == 'FEC Schedule A':
            out.append(f"- FEC: \"{f['api_name_as_listed']}\" ({f['api_entity_type']}) to {f['recipient_committee_name']} ({f['recipient_committee_id']}), {f['date']}, ${f['amount_usd']:,.0f}; equals CMS owner name \"{f['cms_name_as_listed']}\" (associate ID {rr['entity_id']}). Label: {rr['label']}. {RI(r)}")
        else:
            out.append(f"- Regulations.gov: comment {f['comment_id']} on docket {f['docket']}, {f['date']}, filer \"{f['api_name_as_listed']}\"; equals CMS owner name \"{f['cms_name_as_listed']}\" (associate ID {rr['entity_id']}). Label: {rr['label']}. {RI(r)}")
    out.append(f"- Filer organizations found by the searches whose names equal no CMS owner or enrollment name, held and not joined: {len(nm['filer_names_found_not_equal_to_any_cms_name'])} comments ("
               + ', '.join(f'{k} {v}' for k, v in sorted(cnt(x['organization'] for x in nm['filer_names_found_not_equal_to_any_cms_name']).items())) + f"). {DI('names')} [G:{S(GP['ident'])}]")
    out += ['', '## 3. Law read for this domain', '']
    for x in sorted(b.law, key=lambda x: x['cite']):
        out.append(f"- {x['cite']}: \"{qtext[x['quote_id']]['quote_text']}\" ({x['read_on']}) [Q:{S(x['quote_id'])}] [L:{x['cite']}]")
    out += ['', '## 4. Gaps', '', f"- {len(b.gaps)} gaps and 0 contradictions are listed in report 03. [G:{S(sorted(b.gaps, key=lambda g: g['gap_id'])[0]['gap_id'])}]", '',
            '## 5. Document index', '']
    for d in sorted(b.documents, key=lambda x: x['doc_id']):
        out.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}; {d['source_url']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
    return out


def r00():
    """v16: the plain-language synopsis (key v0.18). Restates sealed totals, findings and gaps; adds no fact of its own."""
    TT = {t_['id']: t_ for t_ in b.totals}
    V = lambda i: TT[i]['value']
    def n(v):
        # thousands commas; published decimals kept as published ("9028.11" -> "9,028.11")
        if isinstance(v, str) and re.fullmatch(r'\d+(\.\d+)?', v):
            i_, _, d_ = v.partition('.')
            return f'{int(i_):,}' + ('.' + d_ if d_ else '')
        return f'{v:,}' if isinstance(v, (int, float)) else str(v)
    def D(*ids):
        seen = []
        for i in ids:
            for d_ in TT[i]['doc_ids']:
                if d_ not in seen: seen.append(d_)
        return ' '.join(f'[D:{S(d_)}]' for d_ in seen)
    G = lambda k: f'[G:{S(GP[k])}]'
    Fd = lambda k: f'[F:{S(F[k])}]'
    LQ = lambda c: f'[Q:{S(b.law_qid(c))}] [L:{c}]'
    t25 = re.search(r'field reads (\d{4}-\d\d-\d\d)', TT['T25']['what']).group(1)
    rd = sorted(d_['read_at_date'] for d_ in b.documents)
    pos_doc = TT['T01']['doc_ids'][0]
    o = ['# Washington mental health facilities: what public records show', '',
         '_A plain-language summary of this bundle. Every line ends with the code of the document, finding or gap it rests on; the readable editions print it without the codes._',
         '', '## Scope', '',
         f"- The {V('T29')[2]} Washington hospitals with Medicare-certified psychiatric beds: {V('T29')[0]} psychiatric hospitals with {n(V('T03'))} beds, and {V('T29')[1]} general and critical access hospitals with {n(V('T28')[1])} psychiatric unit beds. {D('T29', 'T03', 'T28')}",
         f"- Beside them, each counted on its own and never added together: {n(V('T53')[0])} Washington prescribers with Medicare Part D claims in 2024, {n(V('T66')[0])} listings that providers reported themselves to SAMHSA's national treatment directory, {n(V('T68')[0])} organization provider numbers that hold a mental health code in the national provider registry (NPPES), and {n(V('T72')[0])} residential settings the state lists with a behavior support contract or as an enhanced services facility. {D('T53', 'T66', 'T68', 'T72')}",
         f"- Past the hospitals: the state's court-ordered reports on people held in jail while they wait for competency services, and the published reports of Disability Rights Washington. {D('T40', 'T44')}",
         '', '## Sources', '',
         f"- {len(b.documents)} source documents from federal agencies (CMS, the HHS Inspector General, SAMHSA), Washington state offices (DSHS, the Department of Health) and the National Uniform Claim Committee's provider code set, read between {rd[0]} and {rd[-1]}, with {len(b.law)} law and rule texts quoted word for word. Each document is listed with its fingerprint in report 04. [D:{S(pos_doc)}] {LQ('42 CFR 412.433(d)')}",
         '', '## Method', '',
         f"- Records are set side by side only on official IDs: CMS's hospital number (CCN), the national provider number (NPI), and CMS's owner and enrollment IDs. {D('T50', 'T57')}",
         f"- Numbers are counts and values copied as each agency published them. This bundle adds no marks of its own and puts no hospital ahead of another. {D('T14')}",
         f"- Psychiatric quality figures are what each hospital reports to CMS, so every one carries the label self-reported, unverified. [Q:{S(b.law_qid('42 CFR 412.433(d)'))}] [Q:{S(b.law_qid('42 CFR 412.433(g)'))}] {D('T52')}",
         f"- Two records that share only a name or an address are never treated as the same person or place. They stay out of the public totals and appear, labeled, in the admin edition. {G('ownerjoin')} {G('nppesself')}",
         f"- A file that could not be reached is listed as missing, never counted as zero. Patients, families and people who raised concerns are never named. {G('hca')} {G('doh')}",
         '', '## At a glance: the core numbers', '',
         f"- {V('T29')[2]} hospitals hold Medicare-certified psychiatric beds: {V('T29')[0]} psychiatric hospitals with {n(V('T03'))} beds and {V('T29')[1]} general hospitals with {n(V('T28')[1])} psychiatric unit beds. {D('T29', 'T03', 'T28')}",
         f"- {n(V('T31')[2])} citations from federal inspections at {V('T31')[3]} of the {V('T01')} Washington psychiatric hospital numbers since 2010: {n(V('T32')[0])} about restraint or seclusion, {n(V('T32')[2])} about pharmacy services and {n(V('T32')[4])} about giving drugs. {D('T31', 'T32', 'T33')}",
         f"- {n(V('T34')[0])} citations at the {V('T28')[0]} general hospitals with psychiatric units, filed under the whole hospital: {n(V('T34')[2])} about restraint or seclusion, {n(V('T34')[3])} about pharmacy services and {n(V('T34')[4])} about giving drugs. {D('T34')}",
         f"- CMS's Washington figures count {n(V('T23')[0])} hours of physical restraint and {n(V('T24')[0])} hours of seclusion, as the hospitals reported them. Harborview Medical Center reported {n(V('T23')[2])} and {n(V('T24')[2])} of those hours. {D('T23', 'T24')}",
         f"- {V('T30')[1]} of the {V('T28')[0]} general hospitals with psychiatric units have no row in CMS's psychiatric quality file, so no restraint or seclusion hours are published for those units. {Fd('unit')} {D('T30')}",
         f"- {V('T61')[1]} of the {n(V('T53')[0])} Washington prescribers with 2024 Part D claims are on the current federal exclusion list, checked by provider number. {D('T61')}",
         f"- {V('T57')[1]} people and {V('T17')[2]} organizations are named in CMS's owner file for the {V('T02')} active psychiatric hospitals. {D('T57', 'T17')}",
         f"- ${n(V('T41')[5])} in court-ordered fines for October 2026 alone, for {V('T41')[4]} person-days of waiting in jail for a competency evaluation, as DSHS counts them. {D('T41')}",
         '', '## 1. Hospitals and their inspections', '',
         f"- CMS's file lists {V('T01')} Washington psychiatric hospital numbers, {V('T02')} active, with {n(V('T03'))} beds: {V('T04')[0]} private for-profit, {V('T04')[1]} private nonprofit and {V('T04')[2]} state-run. {D('T01', 'T02', 'T03', 'T04')}",
         f"- {V('T06')[0]} of the numbers are terminated: {V('T06')[1]} by CMS for failing health and safety requirements, Western State Hospital in 2018 and Puget Sound Behavioral Health in 2006, and {V('T06')[2]} by a voluntary merger or closure. {Fd('term')} {D('T06')}",
         f"- All {V('T05')[1]} active psychiatric hospitals are accredited by The Joint Commission, and federal law bars CMS from releasing those accreditation surveys. {Fd('deemed')}",
         f"- BHC Fairfax Hospital is still listed as accredited, but its accreditation expiry field reads {t25}. {D('T25')}",
         f"- The federal inspection citations at these hospitals run from {V('T33')[0]} to {V('T33')[1]}. Report 01 carries the inspectors' own words for the {n(V('T43')[1])} citations about restraint, seclusion, pharmacy and giving drugs. {D('T33', 'T43')}",
         f"- By law the state's social and health services department runs Western State and Eastern State hospitals (RCW 72.01.050(1)). {LQ('RCW 72.01.050(1)')}",
         '', '## 2. Restraint, seclusion and drugs', '',
         f"- CMS publishes Washington's rate of physical restraint as {n(V('T14')[0])} hours per 1,000 patient hours, against {n(V('T14')[2])} nationally, and of seclusion as {n(V('T14')[1])} against {n(V('T14')[3])}. {D('T14')}",
         f"- Drugs used as chemical restraint are not measured in CMS's quality file, though the hospital rule counts a drug used to restrict a patient as a restraint. {G('48225')}",
         f"- Drugs given on the ward are paid inside Medicare's daily rate, so no public file shows them. {G('wardrx')}",
         f"- Of the {V('T26')[0]} cost reports the psychiatric hospitals filed for fiscal year 2024, {V('T27')[0]} have a value on the pharmacy line and {V('T27')[1]} on the drugs-charged line. A blank line is not zero: a hospital may carry drug costs on other lines. {D('T26', 'T27')} {G('perday')}",
         f"- Nationally, {V('T12')[1]} active psychiatric hospitals have no row in the quality file; none of them is in Washington. {Fd('noipf')} {D('T12')}",
         '', '## 3. Owners', '',
         f"- CMS's owner file names {V('T17')[2]} organizations and {V('T57')[0]} individual owner records for {V('T57')[1]} people at the active psychiatric hospitals, each as CMS lists them. {D('T17', 'T57')}",
         f"- No owner of an active psychiatric hospital checks CMS's private-equity or REIT box; a blank box proves nothing either way. {D('T18')}",
         f"- {V('T58')[2]} owner-file individuals are confirmed by official ID as Washington Part D prescribers. {D('T58')}",
         f"- {V('T59')[3]} more prescribers have the same name as an owner-file individual, with no ID tying them together; those leads stay out of the public edition. {D('T59')} {G('ownerjoin')}",
         '', '## 4. Prescribers', '',
         f"- {n(V('T53')[0])} Washington prescribers with Medicare Part D claims in 2024 are carried, named as CMS publishes them. {D('T53')}",
         f"- {V('T63')[0]} official-ID links tie {V('T63')[3]} of them to {V('T63')[4]} of the {V('T29')[2]} hospitals through CMS enrollment records (billing reassignments and physician assistant ties). The links reach the psychiatric hospitals only; the general hospitals' links are not built. {D('T63', 'T50')} {G('offgen')}",
         f"- {V('T61')[1]} are on the current federal exclusion list, excluded between {V('T61')[2]} and {V('T61')[3]}. A yearly Part D total cannot show whether any prescription came after an exclusion date. {D('T61')} {G('rxafter')}",
         f"- {n(V('T56')[0])} drug rows that CMS flags as antipsychotic or opioid belong to prescribers linked to a facility, copied as CMS publishes them. {D('T56')}",
         '', '## 5. Beyond the hospitals', '',
         f"- {V('T66')[0]} listings in SAMHSA's treatment directory, reported by the providers themselves. SAMHSA publishes no facility ID, so no listing is joined to a hospital. {D('T66')} {G('samhsaid')}",
         f"- Washington's open data holds only part of the state's license list: {V('T39')[0]} acute hospital licenses where CMS lists {V('T39')[1]} hospitals. {D('T39')} {G('dohnames')}",
         f"- Courts signed an average of {n(V('T40')[2])} court orders a month for jail-based competency evaluations from July 2022 to September 2026. {D('T40')}",
         f"- DSHS's contempt fines for October 2026 came to ${n(V('T41')[5])}, for people waiting in jail for competency evaluations. {D('T41')}",
         f"- Disability Rights Washington, the state's protection and advocacy system, has {V('T44')[0]} report pages; {V('T44')[2]} of its reports name {V('T44')[3]} Washington hospitals with psychiatric beds, by the name CMS lists. {D('T44')} {G('drwfac')}",
         f"- CMS lists {V('T15')[3]} psychiatric residential treatment facilities in Washington; youth residential settings here sit under state law. {D('T15')} {G('prtfwa')}",
         f"- {n(V('T68')[0])} organization provider numbers in Washington hold a mental health code they entered in the national provider registry. {V('T69')[2]} of the {V('T29')[2]} hospitals are tied to one of them by a CMS enrollment row that carries both numbers. {D('T68', 'T69')} {G('nppescode')}",
         f"- {n(V('T72')[0])} residential settings that DSHS lists with a behavior support contract or as an enhanced services facility: {V('T72')[1]} enhanced services facilities, {n(V('T72')[2])} adult family homes and {V('T72')[3]} assisted living facilities. A contract means a setting may serve people under it, not how many do. {D('T72')} {G('dshsuse')}",
         f"- DSHS states: \"{qtext[Q_ESF]['quote_text']}\" [Q:{S(Q_ESF)}] {DI('dshs_contracts')}",
         '', '## 6. Hospital by hospital', '',
         f"- A hospital-by-hospital table sets {len(CV_CELLS)} kinds of public record side by side for each of the {V('T29')[2]} hospitals, from beds and inspection citations to owners, linked prescribers and cost reports, matched only by official IDs. {D('T78')}",
         f"- No Washington hospital is in more than one of the bundle's findings: each of the {V('T80')[3]} pairs of findings shares {V('T80')[4]} hospitals. " + ' '.join(f"[F:{S(_fid19[k_])}]" for k_ in _defs19),
         f"- For the {V('T29')[1]} general hospitals with psychiatric units, owner rows and prescriber links are not carried, so those cells are blank, never zero. {G('unitowners')} {G('offgen')}",
         '', '## What public files cannot show', '',
         f"- Which inspection citations involve a drug used as chemical restraint: the citation codes don't say. {G('48225')}",
         f"- Which drugs are given on the ward, and how often. {G('wardrx')}",
         f"- Deaths tied to restraint or seclusion, hospital by hospital: hospitals report them to CMS, and no public file carries them. {G('death')}",
         f"- The accreditation surveys behind each hospital's deemed status: federal law closes them to the public. {G('ao')}",
         f"- Plans of correction, revisit results and inspections before 2010. {G('2567')}",
         f"- Citations about a general hospital's psychiatric unit alone: they are filed under the whole hospital. {G('unitcit')}",
         f"- Whether any 2024 prescription came after a prescriber's exclusion date. {G('rxafter')}",
         f"- Prescriptions paid by Medicaid, private plans or cash. {G('partd')}",
         f"- State licensing and complaint records: the Department of Health's site refuses scripted reads. {G('doh')}",
         f"- Jail-by-jail mental health records: DSHS publishes totals by state hospital and county. {G('jails')}",
         f"- Which SAMHSA listing is which hospital or state license. {G('samhsaid')}",
         f"- Whether the state licensed each organization for the mental health care its provider code names. {G('nppescode')}",
         f"- How many people each residential setting serves under its contracts, and which contracts are in use: the DSHS lists name the contract types a setting holds. {G('dshsuse')}",
         f"- An empty field or a missing row never means nothing happened. {G('ipfqr')}"]
    return o


reports = {'report/00-synopsis.md': r00(), 'report/01-record.md': r01(), 'report/02-findings.md': r02(), 'report/03-gaps-and-conflicts.md': r03(), 'report/04-findings-packet.md': r04()}
from slice_parts import slice_parts
def _name_only(r):
    if r['stream'] != 'prescriber_owner_name_match':
        return []
    f = r['fields']
    return [('npi', f['Prscrbr_NPI'], r['entity_id'], (f['Prscrbr_First_Name'] + ' ' + f['Prscrbr_Last_Org_Name']).strip())]
_t29 = [t_ for t_ in b.totals if t_['id'] == 'T29'][0]['value'][2]
assert len(set(wa) | set(unit)) == _t29 and not (set(wa) & set(unit)), 'facility roster must equal T29'
_leie_ids = set(leie_rx_recs)
_excl_npis = {b.rec_by_id[r_]['fields']['NPI'] for r_ in leie_rx_recs}
def _excl_links(r):
    # one public row per LEIE record, keyed by the NPI; v20 (key v0.25): name_as_listed is the name the OIG list prints, from the record's own fields
    if r['record_id'] in _leie_ids:
        return [('npi', r['fields']['NPI'], r['entity_id'], leie_name(r['fields']), 'official_id', None)]
    # v10: the Part D record of each excluded prescriber, keyed by the same NPI, named as that record lists the prescriber
    if r['stream'] == 'partd_prescriber_2024' and r['entity_id'] in _excl_npis:
        return [('npi', r['fields']['Prscrbr_NPI'], r['entity_id'], pname(r['fields']['Prscrbr_First_Name'], r['fields']['Prscrbr_Last_Org_Name']), 'official_id', None)]
    return []
_plink_ids = {r['record_id'] for r in _plink_recs}
def _presc_links(r):
    # v11: one public row per official-ID link record at a roster hospital, keyed by the prescriber NPI, entity = the hospital CCN
    if r['record_id'] in _plink_ids:
        f = r['fields']
        return [('npi', f['prescriber_npi'], f['facility_ccn'], f['prescriber_name'], 'official_id', None)]
    return []
_money_list = sorted(_money_ids)
def _money_links(r):
    # v13: one public row per sealed cost report record at a roster hospital, keyed by its CCN, entity = the same CCN
    if r['record_id'] in _money_ids:
        return [('ccn', r['entity_id'], r['entity_id'], '', 'official_id', None)]
    return []
def _dir_links(r):
    # v15: one admin row per listing whose address key equals a roster hospital's; keyed by that CCN, named as SAMHSA lists the listing
    if r['record_id'] in _dir_pairs:
        c_, nm_ = _dir_pairs[r['record_id']]
        return [('ccn', c_, c_, nm_, 'shared_detail_not_identity', 'name_only')]
    return []
def _pn_links(r):
    # v17: one public row per enrollment record that carries both a T68 NPI and a roster CCN; keyed by the NPI, entity = the CCN, named as the enrollment row names the organization
    if r['record_id'] in _pn_pairs:
        npi_, ccn_, onm_ = _pn_pairs[r['record_id']]
        return [('npi', npi_, ccn_, onm_, 'official_id', None)]
    return []
_parts = slice_parts(b.name, _t29, 'hospitals (CCN) with Medicare-certified inpatient psychiatric beds (T29)', b.records, b.findings, b.quotes,
                     list(b.entities.values()), OWNER_STREAMS, name_only=_name_only,
                     extra_spines=[{'spine_id': 'exclusions', 'links': _excl_links}, {'spine_id': 'prescriber', 'links': _presc_links}, {'spine_id': 'money', 'links': _money_links}, {'spine_id': 'directory', 'links': _dir_links}, {'spine_id': 'provider_number', 'links': _pn_links}, {'spine_id': 'residential_support', 'links': lambda r: []}],
                     populations={'exclusions': {'population_total': len(pd_lane), 'population_unit': 'WA prescribers with Medicare Part D claims in 2024 (NPI) (T53)'},
                                  'prescriber': {'population_total': _t29, 'population_unit': 'hospitals (CCN) with Medicare-certified inpatient psychiatric beds (T29)'},
                                  'money': {'population_total': _t29, 'population_unit': 'hospitals (CCN) with Medicare-certified inpatient psychiatric beds (T29)'},
                                  'directory': {'population_total': len(_dir_ids), 'population_unit': 'listings (self-reported to SAMHSA)',
                                                'population_ids': sorted('samhsa:' + r_ for r_ in _dir_ids),
                                                'population_id_basis': "this bundle's record id; SAMHSA publishes no facility ID",
                                                'population_entities': len(_dir_ents),
                                                'population_entities_unit': 'distinct name+address entities (listed name, second name, street and city)'},
                                  'provider_number': {'population_total': len(_pn_ids), 'population_unit': 'organization provider numbers (NPPES) holding a NUCC mental health code in any taxonomy slot',
                                                      'population_ids': _pn_ids,
                                                      'population_id_basis': 'the NPI (NPPES organization provider number)',
                                                      'primary_figure': _t68[1],
                                                      'primary_figure_unit': 'of them with a mental health code as the primary taxonomy (a figure, not a population)'},
                                  'residential_support': {'population_total': len(_rs_ids),
                                                          'population_unit': 'settings that DSHS lists with a behavior support contract or as an enhanced services facility',
                                                          'population_ids': _rs_ids,
                                                          'population_id_basis': 'the DSHS license number as listed, dshs:<esf|afh|alf>:<license>; one enhanced services facility shows no license number, so its id is dshs:esf:unnumbered: and the first 12 hex of the sha256 of its name, street and city as listed',
                                                          'population_by_type': _rs_by}},
                     extra_index={'format_version': core.FORMAT_VERSION, 'supersedes': 'wa-mental-health-facilities-cms-2026q3-v19, seal f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88',
                                  'facility_entity_ids': sorted(set(wa) | set(unit)),
                                  'totals': b.totals, 'gaps': [{k_: g_[k_] for k_ in ('gap_id', 'gap_type', 'required_item', 'blocks')} for g_ in sorted(b.gaps, key=lambda x: x['gap_id'])]})
_parts['data/cross_vector.json'] = _cross
res = b.write(OUT, reports, {'cross_vector_note': 'data/cross_vector.json (v19, key v0.24): one row per roster hospital with 11 cells side by side, each citing its records; the hospitals each pair of findings shares; what the view cannot show. Psychiatric hospitals and general hospitals are counted apart (T78, T79).',
                             'supersedes': 'wa-mental-health-facilities-cms-2026q3-v19, seal f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88',
                             'slice_note': 'Explorer files from export-format/tools/slice_parts.py (shared with every slice): data/slim_index.json, data/spine.json, data/records_spine.json. Records are the v6 records unchanged plus the LEIE rows of the exclusions spine. The slim index declares facility_entity_ids, the hospitals facility_total counts, and the population of each spine (ownership: the hospitals; exclusions: the WA Part D prescribers). The exclusions spine holds the LEIE record and the Part D record of each excluded prescriber; records_spine carries the release of each record. The prescriber spine holds one row per official-ID link record at a roster hospital (T50, T63), keyed by NPI; its population is the roster. The money spine holds one row per FY2024 hospital cost report record (T26, T65, T64), keyed by CCN; the reports of the general hospitals cover the whole hospital, not the psychiatric unit alone; its population is the roster. The provider_number spine (v17) holds one row per CMS enrollment record that carries both an NPI of the T68 provider numbers and a roster CCN (T69), keyed by NPI; its population is the T68 provider numbers, never added to the roster. The residential_support spine (v18) is its own population, the settings that DSHS lists with a behavior support contract or as an enhanced services facility (T72), one record per license; it has no link rows (T77).', 'record_columns_note': 'No star rating, overall rating, readmission category or comparison column is carried: exports carry facts, not scores.',
                             'individuals_note': 'Individual owners of the active WA psychiatric hospitals are carried as CMS lists them, without street address or ZIP. Other owner-file individuals appear only when linked to a WA prescriber by official ID or kept as a labeled same-name lead. The owner-name screen runs outside the bundle.',
                             'prescribers_note': 'Every WA prescriber with Part D claims in 2024 is carried, named as CMS publishes the row; a prescriber is linked to an owner-file individual only by official ID. Prescribers on the current federal exclusion list are joined to it by NPI only; each LEIE row carries the name as the OIG list prints it (LASTNAME, FIRSTNAME, MIDNAME, BUSNAME), without UPIN, birth date or address.'}, extra_files=_parts)
print(json.dumps(res, indent=1))
