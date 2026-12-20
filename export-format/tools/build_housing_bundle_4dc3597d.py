#!/usr/bin/env python3
"""Housing bundle, Washington, first version: land and owners as the spine, HUD and tax credits as Overlay 1,
Seattle rental and code records, Attorney General complaints, and the mortgage sub-lane.

Domain plug-in on bundle_core.py and slice_parts.py (the same code as the elder-care and mental-health slices).
Written on 2026-12-20 after the answer key WA_HOUSING_BUNDLE_KEY_v0.1.json was merged (atlas 948fe7f) and after
its grader (grade_housing_key.py, atlas a7a36fc) was pushed. Every count below is made here from the raw files;
the key's recount script is not imported or copied.

Scope (Alexander, 2026-12-20 00:15 UTC): housing is one extraction system, not a HUD audit. The spine is land and
owners; in this first version the only owner key reached is HUD's owner participant ID, so the ownership spine is
HUD's. County parcels, sales, the business registry and the manufactured-home community list are named gaps.
HUD's inspection score is carried only as HUD's published score (field HUD_PUBLISHED_POINTS: bundle field names
never hold score-like words) and is never used to order, rank or color anything.

People: owners and management agents are carried as HUD lists them (organizations and individuals acting as
owners), recipients as USAspending lists them, businesses as the AG lists them, companies as CFPB lists them,
lenders by LEI. Tenants, residents, complainants and applicants are never carried; they appear only as counts.
Left out on purpose: owner and agent phone, fax, email and street address; Seattle property contact names and code
complaint descriptions (free text that can name people); the AG category for complaints against tenants; AG
business street lines, ZIP and geocode; CFPB ZIP codes.

Usage: python3 -I build_housing_bundle.py <inputs_dir> <manifest_inputs.json> <out_dir>
"""
import collections, csv, datetime, html, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bundle_core import Bundle, BuildError, S, fmtv, markup_text, norm
from slice_parts import slice_parts
from python_calamine import CalamineWorkbook

csv.field_size_limit(1 << 30)
IN, MANI, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
P = lambda *a: os.path.join(IN, *a)
M = json.load(open(MANI, encoding='utf-8'))['files']
NAMEONLY = 'shared_detail_not_identity'

b = Bundle('Housing, Washington: HUD overlay, Seattle records, Attorney General complaints and the mortgage sub-lane (first version)',
           os.path.abspath(__file__), 'export.bundle_builder.wa_housing', '0.1.0',
           {'state': 'WA', 'domain': 'housing',
            'decided': "Alexander, 2026-12-20 00:15 UTC: housing is one extraction system on Luminari's export and investigative side; "
                       "the spine is land and owners; HUD Section 8, public housing and tax credits are Overlay 1",
            'held': ['HUD multifamily properties with Section 8 or PRAC contracts, their contracts, owners and management agents',
                     "HUD multifamily and public housing inspections (HUD's published score, one inspection per property or development)",
                     'HUD LIHTC tax-credit projects', 'USAspending award records joined by HUD contract number',
                     'Seattle rental registrations and the landlord/tenant code records', 'WA Attorney General complaints in three landlord and lending categories',
                     'CFPB mortgage complaints about Washington', 'HMDA Washington lender lists and action counts (2024, 2025)'],
            'answer_key': 'export.key.wa-housing-2026-12 v0.1 (atlas docs/keys/housing, merged 948fe7f before this builder was written)'})

# ── documents ────────────────────────────────────────────────────────────
PARTY = {'huduser': 'U.S. Department of Housing and Urban Development (HUD User)', 'hud': 'U.S. Department of Housing and Urban Development',
         'usa': 'U.S. Department of the Treasury, USAspending.gov API', 'cfpb': 'Consumer Financial Protection Bureau',
         'ffiec': 'FFIEC / CFPB HMDA Data Browser API', 'sea': 'City of Seattle open data (data.seattle.gov)',
         'ag': 'Washington State Office of the Attorney General, via data.wa.gov', 'ecfr': 'Office of the Federal Register (eCFR versioner API)',
         'oig': 'HUD Office of Inspector General', 'leg': 'Washington State Legislature (app.leg.wa.gov)', 'lane': 'Housing lane (this project)'}
DOCS = [  # key, file, doc_type, party
    ('mfprops', 'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
    ('mfcons', 'MF-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
    ('mfzip', 'mfassistsec8cont1.zip', 'hud_release_zip', 'hud'),
    ('mfinsp', 'multifamily_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
    ('phinsp', 'public_housing_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
    ('mfdict', 'DataDictionary-Multifamily-Assisted-Property-Physical-2026.doc', 'hud_data_dictionary', 'huduser'),
    ('phdict', 'DataDictionary-Pub-Hsg-Property-2026.doc', 'hud_data_dictionary', 'huduser'),
    ('lihtc', 'LIHTCPUB.xlsx', 'hud_release_file', 'huduser'),
    ('lihtczip', 'lihtcpub.zip', 'hud_release_zip', 'huduser'),
    ('lihtcdict', 'LIHTC Data Dictionary 2024.pdf', 'hud_data_dictionary', 'huduser'),
    ('usa', 'usa_wa_contract_awards.jsonl', 'api_read', 'usa'),
    ('usapull', 'usa_contracts_pull.py', 'lane_pull_script', 'lane'),
    ('usahist', 'usa_WA19Q001002_all_years.json', 'api_read', 'usa'),
    ('rrio', 'seattle_rrio.csv', 'socrata_export', 'sea'),
    ('code', 'seattle_code.csv', 'socrata_export', 'sea'),
    ('ag', 'wa_ag_all.csv', 'socrata_export', 'ag'),
    ('cfpb', 'cfpb_wa_mortgage.csv', 'api_read', 'cfpb'),
    ('hmdaf25', 'hmda_filers_wa_2025.json', 'api_read', 'ffiec'),
    ('hmdaf24', 'hmda_filers_wa_2024.json', 'api_read', 'ffiec'),
    ('hmdaa25', 'hmda_agg_wa_2025.json', 'api_read', 'ffiec'),
    ('hmdaa24', 'hmda_agg_wa_2024.json', 'api_read', 'ffiec'),
    ('cfr5711', 'law/ecfr_24cfr5.711_2026-12-01.xml', 'ecfr_section_xml', 'ecfr'),
    ('oig', 'law/hudoig_2026-oe-0802.pdf', 'oig_memorandum_pdf', 'oig'),
    ('rcw36', 'law/rcw_36.22.179_dispositions.html', 'state_statute_html', 'leg'),
    ('rcw59.30', 'law/rcw_59.30_chapter.html', 'state_statute_html', 'leg')]
for c in ('59.18.060', '59.18.070', '59.18.115', '59.18.367', '59.18.640', '59.20.060', '59.30.050', '84.14.020', '84.14.100'):
    DOCS.append(('rcw' + c, f'law/rcw_{c}.html', 'state_statute_html', 'leg'))
if sorted(f for _, f, _, _ in DOCS) != sorted(M):
    raise BuildError('documents differ from the inputs manifest: ' + str(sorted(set(M) ^ {f for _, f, _, _ in DOCS})))
for key, f, dt, party in DOCS:
    m = M[f]
    b.doc(key, P(f), dt, PARTY[party], m['source'], m['what'], m['retrieved'], expect_sha=m['sha256'])
b.doc('manifest', MANI, 'lane_input_manifest', PARTY['lane'], 'project files housing-lane/wa-2026-12-v1/manifest-inputs.json',
      'list of the 34 pinned inputs with source, retrieval date, size and sha256', '2026-12-20')
DI = lambda k: f'[D:{S(b.doc_by_key[k])}]'
RI = lambda r: f'[R:{S(r)}]'


# ── reading helpers ───────────────────────────────────────────────────────
def cell(v):
    """A spreadsheet value as text, as published: whole floats lose '.0', dates are ISO, blanks are ''."""
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, datetime.datetime):
        return v.strftime('%Y-%m-%d') if (v.hour, v.minute, v.second) == (0, 0, 0) else v.isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    return str(v).strip()


def xlsx(path):
    rows = CalamineWorkbook.from_path(path).get_sheet_by_index(0).to_python()
    head = [str(h).strip() for h in rows[0]]
    return [{h: cell(x) for h, x in zip(head, r)} for r in rows[1:]]


def rows_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def keep(row, cols):
    return {c: row.get(c, '') for c in cols}


def name_key(s):
    """Exact-name rule (stated in the bundle): upper case; initials like A.B. joined; periods and commas to spaces; spaces collapsed."""
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


def addr_key(street, city):
    """Exact-address rule (stated in the bundle): upper case; every character other than A-Z, 0-9 and space becomes a space;
    spaces collapsed; street line 1 and city both required. No suffix is rewritten (ST and STREET stay different)."""
    s = ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', (street or '').upper()).split())
    c = ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', (city or '').upper()).split())
    return (s, c) if s and c else None


NAME_RULE = name_key.__doc__.split(': ', 1)[1].strip()
ADDR_RULE = ' '.join(addr_key.__doc__.split(': ', 1)[1].split())

# ── HUD multifamily properties, owners, agents, contracts ──────────────────
PROP_COLS = ['hub_name_text', 'servicing_site_name_text', 'property_id', 'property_name_text', 'address_line1_text', 'address_line2_text',
             'city_name_text', 'state_code', 'zip_code', 'county_code', 'county_name_text', 'msa_code', 'msa_name_text', 'congressional_district_code',
             'placed_base_city_name_text', 'property_total_unit_count', 'property_category_name', 'primary_financing_type', 'associated_financing_Number',
             'is_insured_ind', 'is_202_811_ind', 'is_hud_held_ind', 'is_hud_owned_ind', 'is_hospital_ind', 'is_nursing_home_ind', 'is_board_and_care_ind',
             'is_assisted_living_ind', 'is_refinanced_ind', 'is_221d3_ind', 'is_221d4_ind', 'is_236_ind', 'is_non_insured_ind', 'is_bmir_ind', 'is_mip_ind',
             'is_co_insured_ind', 'is_opportunity_zone_ind', 'ownership_effective_date', 'owner_participant_id', 'owner_company_type',
             'mgmt_agent_participant_id', 'mgmt_agent_company_type']
OWN_COLS = ['owner_participant_id', 'property_id', 'owner_company_type', 'owner_organization_name', 'owner_individual_full_name',
            'owner_individual_title_text', 'owner_city_name', 'owner_state_code', 'ownership_effective_date']
AGT_COLS = ['mgmt_agent_participant_id', 'property_id', 'mgmt_agent_company_type', 'mgmt_agent_org_name', 'mgmt_agent_full_name',
            'mgmt_agent_indv_title_text', 'mgmt_agent_city_name', 'mgmt_agent_state_code']
REL_MF = 'HUD Multifamily Assistance and Section 8 Contracts database (mfassistsec8cont1.zip as downloaded 2026-12-20)'
all_props = xlsx(P('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx'))
national_props = len({p['property_id'] for p in all_props})
wa_props = sorted((p for p in all_props if p['state_code'] == 'WA'), key=lambda p: int(p['property_id']))
if len({p['property_id'] for p in wa_props}) != len(wa_props):
    raise BuildError('a WA property_id appears on more than one row of the property file')
PE = lambda pid: 'hud_property:' + pid
prop_rec, owner_rec, agent_rec = {}, {}, {}
for p in wa_props:
    pid = p['property_id']
    prop_rec[pid] = b.record('hud_mf_property', REL_MF, PE(pid), 'hud_property_id', p['property_name_text'], keep(p, PROP_COLS), 'mfprops')
    if p['owner_participant_id']:
        nm = p['owner_organization_name'] or p['owner_individual_full_name']
        owner_rec[pid] = b.record('hud_owner_participant', REL_MF, 'hud_owner:' + p['owner_participant_id'], 'hud_owner_participant_id', nm,
                                  keep(p, OWN_COLS), 'mfprops')
    if p['mgmt_agent_participant_id']:
        nm = p['mgmt_agent_org_name'] or p['mgmt_agent_full_name']
        agent_rec[pid] = b.record('hud_mgmt_agent_participant', REL_MF, 'hud_mgmt_agent:' + p['mgmt_agent_participant_id'], 'hud_mgmt_agent_participant_id', nm,
                                  keep(p, AGT_COLS), 'mfprops')
b.columns_kept['hud_mf_property'] = 'columns kept: ' + ', '.join(PROP_COLS) + '. Left out: property_phone_number, zip4_code, is_risk_sharing_ind (field names never hold score-like words), and every owner and agent name, address, phone, fax and email column (owners and agents are their own streams, without contact details).'
b.columns_kept['hud_owner_participant'] = 'columns kept: ' + ', '.join(OWN_COLS) + '. Left out: owner first, middle and last name (the full name is kept), street address, ZIP, phone, fax, email.'
b.columns_kept['hud_mgmt_agent_participant'] = 'columns kept: ' + ', '.join(AGT_COLS) + '. Left out: agent first, middle and last name (the full name is kept), street address, ZIP, phone, fax, email.'

all_cons = xlsx(P('MF-Assistance-Sec8-Contracts1.xlsx'))
CON_COLS = list(all_cons[0].keys())
wa_cons = sorted((c for c in all_cons if c['property_id'] in prop_rec), key=lambda c: (int(c['property_id']), c['contract_number']))
con_rec, con_prop = {}, {}
for c in wa_cons:
    if c['contract_number'] in con_rec:
        raise BuildError('contract listed twice: ' + c['contract_number'])
    con_rec[c['contract_number']] = b.record('hud_mf_contract', REL_MF, PE(c['property_id']), 'hud_property_id', '', keep(c, CON_COLS), 'mfcons')
    con_prop[c['contract_number']] = c['property_id']
b.columns_kept['hud_mf_contract'] = 'every column of the contracts file, for the contracts at WA properties (joined by property_id, never by the contract number prefix)'

# ── HUD inspections (HUD's published score, renamed) ─────────────────────
REL_MFI = 'HUD multifamily physical inspection scores, file dated 04/08/2026'
REL_PHI = 'HUD public housing physical inspection scores, file dated 04/08/2026'
mf_rows = sorted((r for r in xlsx(P('multifamily_physical_inspection_scores_04082026.xlsx')) if r['STATE_NAME'] == 'WA'), key=lambda r: (int(r['PROPERTY_ID']), r['INSPECTION_ID']))
ph_rows = sorted((r for r in xlsx(P('public_housing_physical_inspection_scores_04082026.xlsx')) if r['STATE_NAME'] == 'WA'), key=lambda r: (r['DEVELOPMENT_ID'], r['INSPECTION_ID']))


def insp_fields(r):
    f = {('HUD_PUBLISHED_POINTS' if k == 'INSPECTION_SCORE' else k): v for k, v in r.items()}
    return f


mf_insp = {}
for r in mf_rows:
    mf_insp.setdefault(r['PROPERTY_ID'], []).append((r, b.record('hud_mf_inspection', REL_MFI, PE(r['PROPERTY_ID']), 'hud_property_id', r['PROPERTY_NAME'], insp_fields(r), 'mfinsp')))
ph_insp = {}
for r in ph_rows:
    ph_insp.setdefault(r['DEVELOPMENT_ID'], []).append((r, b.record('hud_ph_inspection', REL_PHI, 'hud_development:' + r['DEVELOPMENT_ID'], 'hud_development_id', r['DEVELOPMENT_NAME'], insp_fields(r), 'phinsp')))
for s in ('hud_mf_inspection', 'hud_ph_inspection'):
    b.columns_kept[s] = "every column of HUD's file for WA rows; INSPECTION_SCORE is carried as HUD_PUBLISHED_POINTS, the same value renamed because bundle field names never hold score-like words. It is HUD's published score: never used to order, rank or color."
pts = lambda r: float(r['INSPECTION_SCORE'])

# ── LIHTC ────────────────────────────────────────────────────────────────
REL_LI = 'HUD LIHTC database (LIHTCPUB.xlsx inside lihtcpub.zip, downloaded 2026-12-20)'
li_rows = sorted((r for r in xlsx(P('LIHTCPUB.xlsx')) if r['proj_st'] == 'WA'), key=lambda r: r['hud_id'])
li_rec = {}
for r in li_rows:
    li_rec.setdefault(r['hud_id'], []).append(b.record('lihtc_project', REL_LI, 'lihtc_project:' + r['hud_id'], 'lihtc_hud_id', r['project'], r, 'lihtc'))
b.columns_kept['lihtc_project'] = 'every column of the LIHTC database for WA projects (the database has no owner fields)'

# ── USAspending: award records joined by HUD contract number only ─────────
REL_USA = 'USAspending spending_by_award, keyword = each WA contract number, award records active 2024-10-01 to 2025-09-30 (read 2026-12-20)'
raw_aw = [json.loads(l) for l in open(P('usa_wa_contract_awards.jsonl'), encoding='utf-8')]
aw_by_id, aw_fuzzy = {}, 0
for a in raw_aw:
    if 'error' in a:
        raise BuildError('lookup error row in the award file')
    if not a['Award ID'].startswith(a['contract'] + '-') or a['contract'] not in con_rec:
        aw_fuzzy += 1
        continue
    f = {'contract_number': a['contract'], 'property_id': con_prop[a['contract']], 'Award ID': a['Award ID'], 'Recipient Name': a.get('Recipient Name') or '',
         'Recipient UEI': a.get('Recipient UEI') or '', 'Award Amount': a.get('Award Amount'), 'Total Outlays': a.get('Total Outlays'),
         'Place of Performance State Code': a.get('Place of Performance State Code') or '', 'Awarding Agency': a.get('Awarding Agency') or '',
         'generated_internal_id': a.get('generated_internal_id') or ''}
    if a['Award ID'] in aw_by_id and b.rec_by_id[aw_by_id[a['Award ID']]]['fields'] != f:
        raise BuildError('one Award ID with two different rows: ' + a['Award ID'])
    aw_by_id[a['Award ID']] = b.record('usaspending_award', REL_USA, 'usaspending_award:' + a['Award ID'], 'usaspending_award_id', f['Recipient Name'], f, 'usa')
b.columns_kept['usaspending_award'] = ('Award ID, Recipient Name, Recipient UEI, Award Amount (the obligation on that award ID, not money paid out), Total Outlays, '
                                       'Place of Performance State Code (carried, never used to place an award), Awarding Agency, generated_internal_id; '
                                       'contract_number and property_id are the HUD keys the Award ID begins with. Left out: the search group code.')
hist = json.load(open(P('usa_WA19Q001002_all_years.json'), encoding='utf-8'))
REL_UH = 'USAspending awards and transactions for contract WA19Q001002, all years (read 2026-12-20)'
tx_rec = []
# Three transactions on WA19Q001002-13I are alike in every field the API returns (2013-08-21, $48,824 each) and sum to that award's
# amount ($146,472), so they are three transactions, not a repeated row: each keeps its position in the file (row_in_file).
for n_, t in sorted(enumerate(hist['transactions'], 1), key=lambda x: (x[1]['action_date'], x[1]['award_id'], x[0])):
    cn = t['award_id'].split('-')[0]
    if cn not in con_rec or not t['award_id'].startswith(cn + '-'):
        raise BuildError('transaction award ID does not begin with a WA contract number')
    f = {'contract_number': cn, 'property_id': con_prop[cn], 'award_id': t['award_id'], 'action_date': t['action_date'],
         'federal_action_obligation': t['federal_action_obligation'], 'action_type_description': t.get('action_type_description', ''), 'row_in_file': n_}
    tx_rec.append(b.record('usaspending_transaction', REL_UH, PE(con_prop[cn]), 'hud_property_id', '', f, 'usahist'))
b.columns_kept['usaspending_transaction'] = 'award_id, action_date, federal_action_obligation, action_type_description, with the HUD contract number and property ID the award ID begins with, and row_in_file (the transaction\'s place in the API response, because the API returns no transaction ID and three transactions on one award are alike in every other field)'

# ── Seattle ──────────────────────────────────────────────────────────────
REL_RR = 'Seattle Rental Property Registration (j2xh-c7vt), all rows read 2026-12-20'
REL_CD = 'Seattle Code Complaints and Violations (ez4a-iug7), all rows read 2026-12-20'
RR_COLS = ['permitnum', 'permittypemapped', 'permittypedesc', 'rentalhousingunits', 'propertyname', 'registereddate', 'expiresdate', 'statuscurrent',
           'originaladdress1', 'originalcity', 'originalstate', 'originalzip', 'link']
rr_rows = sorted(rows_csv(P('seattle_rrio.csv')), key=lambda r: r['permitnum'])
for r in rr_rows:
    b.record('seattle_rental_registration', REL_RR, 'seattle_registration:' + r['permitnum'], 'seattle_permitnum', r['propertyname'], keep(r, RR_COLS), 'rrio')
b.columns_kept['seattle_rental_registration'] = 'columns kept: ' + ', '.join(RR_COLS) + '. Left out: propertycontactname (a person), latitude, longitude, location1.'
CD_COLS = ['recordnum', 'recordtype', 'recordtypemapped', 'recordtypedesc', 'opendate', 'lastinspdate', 'lastinspresult', 'statuscurrent',
           'originaladdress1', 'originalcity', 'originalstate', 'originalzip', 'link']
code_total, lt_rec, code_ids = 0, {}, set()
lt_rows = []
with open(P('seattle_code.csv'), newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        code_total += 1
        code_ids.add(r['recordnum'])
        if 'landlord/tenant' in r['recordtypedesc'].lower():
            lt_rows.append(keep(r, CD_COLS))
lt_rows.sort(key=lambda r: r['recordnum'])
for r in lt_rows:
    lt_rec[r['recordnum']] = b.record('seattle_code_landlord_tenant', REL_CD, 'seattle_code_record:' + r['recordnum'], 'seattle_recordnum', '', r, 'code')
b.columns_kept['seattle_code_landlord_tenant'] = ('rows whose recordtypedesc includes LandLord/Tenant; columns kept: ' + ', '.join(CD_COLS)
                                                  + '. Left out: description (free text that can name people), latitude, longitude, location1.')

# ── WA Attorney General complaints ───────────────────────────────────────
REL_AG = 'WA Attorney General Consumer Complaints (gpri-47xz), all rows read 2026-12-20'
AG_CATS = ['Residential Landlord', 'MHU Use Only - MH landlord', 'Mortgage Lending']
AG_COLS = ['id', 'openeddate', 'openedyear', 'status', 'estimatedsavings', 'actualsavings', 'businesscategory', 'naics', 'business', 'businesscity',
           'businessstate', 'business_id']
ag_total, ag_ids_all, ag_rows = 0, set(), []
with open(P('wa_ag_all.csv'), newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        ag_total += 1
        ag_ids_all.add(r['id'])
        if r['businesscategory'].strip() in AG_CATS:
            ag_rows.append(keep(r, AG_COLS))
ag_rows.sort(key=lambda r: int(r['id']))
ag_rec = collections.defaultdict(list)
for r in ag_rows:
    ag_rec[r['businesscategory'].strip()].append(b.record('wa_ag_complaint', REL_AG, 'wa_ag_complaint:' + r['id'], 'wa_ag_complaint_id', r['business'], r, 'ag'))
b.columns_kept['wa_ag_complaint'] = ('rows in the categories ' + '; '.join(AG_CATS) + '. Columns kept: ' + ', '.join(AG_COLS)
                                     + ". Left out: business street lines, ZIP and geocode, and every row of the category for complaints against tenants (those name tenants).")

# ── mortgage sub-lane ────────────────────────────────────────────────────
REL_CF = 'CFPB Consumer Complaint Database, Washington, product Mortgage (read 2026-12-20; no narratives)'
cf_rows = sorted(rows_csv(P('cfpb_wa_mortgage.csv')), key=lambda r: int(r['Complaint ID']))
CF_COLS = [c for c in cf_rows[0].keys() if c != 'ZIP code']
cf_rec = []
for r in cf_rows:
    cf_rec.append(b.record('cfpb_mortgage_complaint', REL_CF, 'cfpb_complaint:' + r['Complaint ID'], 'cfpb_complaint_id', r['Company'], keep(r, CF_COLS), 'cfpb'))
b.columns_kept['cfpb_mortgage_complaint'] = 'columns kept: ' + ', '.join(CF_COLS) + '. Left out: ZIP code. The file holds no narratives and none were fetched.'
hm = {}
for yr in ('2025', '2024'):
    fl = json.load(open(P(f'hmda_filers_wa_{yr}.json'), encoding='utf-8'))['institutions']
    ag_ = json.load(open(P(f'hmda_agg_wa_{yr}.json'), encoding='utf-8'))['aggregations']
    rel = f'HMDA Data Browser, Washington, {yr} (read 2026-12-20)'
    for x in sorted(fl, key=lambda x: x['lei']):
        b.record('hmda_filer', rel, 'hmda_lender_lei:' + x['lei'], 'lei', x['name'], {'lei': x['lei'], 'name': x['name'], 'count': x['count'], 'period': x['period']},
                 'hmdaf' + yr[2:])
    act = {}
    for a in sorted(ag_, key=lambda a: int(a['actions_taken'])):
        act[a['actions_taken']] = (a['count'], b.record('hmda_action_count', rel, 'hmda_wa_year:' + yr, 'hmda_state_year', f'HMDA Washington {yr}, all lenders',
                                                        {'year': yr, 'actions_taken': a['actions_taken'], 'count': a['count'], 'sum': a['sum']}, 'hmdaa' + yr[2:]))
    hm[yr] = {'lenders': len({x['lei'] for x in fl}), 'filer_sum': sum(x['count'] for x in fl), 'by_action': {k: v[0] for k, v in act.items()},
              'recs': {k: v[1] for k, v in act.items()}}
    if sum(hm[yr]['by_action'].values()) != hm[yr]['filer_sum']:
        raise BuildError(f'HMDA {yr}: action counts do not sum to the filer list')
b.columns_kept['hmda_filer'] = 'lei, name, count (loan application records the lender filed for Washington), period. Lists only; no applicant rows.'
b.columns_kept['hmda_action_count'] = 'year, actions_taken, count, sum (loan amounts) for all Washington records. No rates are computed.'

# ── shared-detail records (exact text; never identity) ────────────────────
own_org = collections.defaultdict(set)
for p in wa_props:
    if p['owner_organization_name']:
        own_org[name_key(p['owner_organization_name'])].add((p['owner_participant_id'], p['property_id']))
rec_names = collections.defaultdict(set)
for aid, rid in aw_by_id.items():
    f = b.rec_by_id[rid]['fields']
    if f['Recipient Name']:
        rec_names[name_key(f['Recipient Name'])].add(aid)
nm_rec = {}
for n in sorted(set(own_org) & set(rec_names)):
    aws = sorted(rec_names[n])
    f = {'name_text': n, 'rule': NAME_RULE, 'hud_owner_participant_ids': sorted({o for o, _ in own_org[n]}), 'hud_property_ids': sorted({p for _, p in own_org[n]}, key=int),
         'usaspending_award_ids': aws, 'recipient_ueis': sorted({b.rec_by_id[aw_by_id[a]]['fields']['Recipient UEI'] for a in aws} - {''})}
    nm_rec[n] = b.record('owner_recipient_name_match', 'made in this bundle from the HUD property file and the USAspending award records', 'shared_name:' + n,
                         'exact_name_text', n, f, 'mfprops', extra={'label': NAMEONLY, 'second_doc_id': b.doc_by_key['usa']})
hud_addr = collections.defaultdict(set)
for p in wa_props:
    k = addr_key(p['address_line1_text'], p['city_name_text'])
    if k:
        hud_addr[k].add(p['property_id'])
li_addr = collections.defaultdict(set)
for r in li_rows:
    k = addr_key(r['proj_add'], r['proj_cty'])
    if k:
        li_addr[k].add(r['hud_id'])
la_rec = {}
for k in sorted(set(hud_addr) & set(li_addr)):
    f = {'address_text': k[0], 'city_text': k[1], 'rule': ADDR_RULE, 'hud_property_ids': sorted(hud_addr[k], key=int), 'lihtc_hud_ids': sorted(li_addr[k])}
    la_rec[k] = b.record('lihtc_hud_address_match', 'made in this bundle from the HUD property file and the LIHTC database', 'shared_address:' + '|'.join(k),
                         'exact_address_text', ', '.join(k), f, 'mfprops', extra={'label': NAMEONLY, 'second_doc_id': b.doc_by_key['lihtc']})
lt_addr = collections.defaultdict(set)
for r in lt_rows:
    k = addr_key(r['originaladdress1'], r['originalcity'])
    if k:
        lt_addr[k].add(r['recordnum'])
sea_hud = sorted(k for k in hud_addr if k[1] == 'SEATTLE')
sl_rec = {}
for k in sorted(set(sea_hud) & set(lt_addr)):
    f = {'address_text': k[0], 'city_text': k[1], 'rule': ADDR_RULE, 'hud_property_ids': sorted(hud_addr[k], key=int), 'seattle_code_recordnums': sorted(lt_addr[k])}
    sl_rec[k] = b.record('seattle_lt_hud_address_match', 'made in this bundle from the HUD property file and the Seattle code records', 'shared_address:' + '|'.join(k),
                         'exact_address_text', ', '.join(k), f, 'mfprops', extra={'label': NAMEONLY, 'second_doc_id': b.doc_by_key['code']})
for s in ('owner_recipient_name_match', 'lihtc_hud_address_match', 'seattle_lt_hud_address_match'):
    b.columns_kept[s] = 'made in this bundle; label shared_detail_not_identity: an exact shared name or address is shared detail, never proof of the same owner or property'

# ── law and quotes ───────────────────────────────────────────────────────
def rcw_text(key):
    return markup_text(b.doc_paths[key])


cfr_t = markup_text(b.doc_paths['cfr5711'])
oig_t = norm(subprocess.run(['pdftotext', b.doc_paths['oig'], '-'], capture_output=True, check=True).stdout.decode('utf-8'))
R_ = 'the quoted words appear, whitespace collapsed, in the text of the cited file'
ECFR_ON, RCW_ON = 'eCFR point in time 2026-12-01, read 2026-12-20', 'RCW as served by app.leg.wa.gov, read 2026-12-19 and 2026-12-20'
LQ = {}
LQ['24 CFR 5.711(c)(1)'] = b.law_row('24 CFR 5.711(c)(1)', 'cfr5711', '§ 5.711(c)(1)', 'All Life-Threatening items must be corrected within 24 hours of receipt of notice of these items, unless HUD approves a variation.', cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(c)(2)'] = b.law_row('24 CFR 5.711(c)(2)', 'cfr5711', '§ 5.711(c)(2)', 'For properties that scored below 60, the owner or PHA must conduct a survey of the entire project, including all units, inside areas, and outside areas, for any deficiency, and must electronically submit a copy of the results of the survey to HUD.', cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(h)'] = b.law_row('24 CFR 5.711(h)', 'cfr5711', '§ 5.711(h)(2)(i)', 'Once a final score has been issued the owner or PHA must make the physical inspection report and all related documents available to residents during regular business hours upon reasonable request for review and copying.', cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(i)'] = b.law_row('24 CFR 5.711(i)', 'cfr5711', '§ 5.711(i)', "The file of a property that receives a score of 30 points or less, or two successive scores under 60, on its inspection will be subject to additional administrative review. Properties that receive two successive scores under 60 may be referred to HUD's Departmental Enforcement Center (DEC) for evaluation. Properties that receive a score of 30 points or less shall be automatically referred to the DEC for evaluation.", cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(i)(3)'] = b.law_row('24 CFR 5.711(i)(3)', 'cfr5711', '§ 5.711(i)(3)', "During the period of DEC evaluation, HUD's program offices continue to be responsible for routine business, oversight, and monitoring.", cfr_t, ECFR_ON, R_)
for cite, key, text in [
        ('RCW 59.18.060', 'rcw59.18.060', 'The landlord will at all times during the tenancy keep the premises fit for human habitation'),
        ('RCW 59.18.070', 'rcw59.18.070', 'If at any time during the tenancy the landlord fails to carry out the duties required by RCW 59.18.060 or by the rental agreement, the tenant may, in addition to pursuit of remedies otherwise provided him or her by law, deliver written notice'),
        ('RCW 59.18.115', 'rcw59.18.115', 'If a landlord fails to fulfill any substantial obligation imposed by RCW 59.18.060 that substantially endangers or impairs the health or safety of a tenant'),
        ('RCW 59.18.367', 'rcw59.18.367', 'A court may order an unlawful detainer action to be of limited dissemination for one or more persons if:'),
        ('RCW 59.18.640', 'rcw59.18.640', 'Subject to the availability of amounts appropriated for this specific purpose, the court must appoint an attorney for an indigent tenant in an unlawful detainer proceeding under this chapter and chapters 59.12 and 59.20 RCW.'),
        ('RCW 59.20.060', 'rcw59.20.060', 'Any mobile home space tenancy regardless of the term, shall be based upon a written rental agreement, signed by the parties'),
        ('RCW 59.30.030', 'rcw59.30', 'The attorney general shall administer a manufactured/mobile home dispute resolution program.'),
        ('RCW 59.30.050', 'rcw59.30.050', 'The department must register all manufactured/mobile home communities, which registration must be renewed annually.'),
        ('RCW 59.30.060', 'rcw59.30', 'The department must have the capability to compile, update, and maintain the most accurate database possible of all the manufactured/mobile home communities in the state'),
        ('RCW 84.14.020', 'rcw84.14.020', 'The value of new housing construction, conversion, and rehabilitation improvements qualifying under this chapter is exempt from ad valorem property taxation'),
        ('RCW 84.14.100', 'rcw84.14.100', 'must file with a designated authorized representative of the city or county an annual report indicating the following:')]:
    LQ[cite] = b.law_row(cite, key, cite, text, rcw_text(key), RCW_ON, R_)
LQ['HUD OIG 2026-OE-0802'] = b.law_row('HUD OIG 2026-OE-0802', 'oig', 'page 9 (public housing) and page 12 (Multifamily Housing)',
                                       'If a property’s calculated score is 60 or higher but its unit deductions exceed 30 points, HUD automatically lowers the final NSPIRE inspection score to 59.',
                                       oig_t, 'memorandum dated July 24, 2026, read 2026-12-20', R_)
GQ = {'oig_ph': b.quote('oig', 'page 9 (public housing)', 'Of the 128 properties scoring 59, 119 (93.0 percent) received a final NSPIRE score of 59 due to unit-condition threshold deductions.', 'oig_text', oig_t, R_),
      'oig_mf': b.quote('oig', 'page 12 (Multifamily Housing)', 'Of the 228 properties scoring 59, 204 properties (89.5 percent) received a final NSPIRE score of 59 due to unit-condition threshold deductions.', 'oig_text', oig_t, R_),
      'oig_scope': b.quote('oig', 'page 1', 'Our evaluation scope was from March 1, 2025, to February 28, 2026.', 'oig_text', oig_t, R_),
      'rcw36': b.quote('rcw36', 'RCW 36.22.179 disposition', '36.22.179', 'statute_disposition', rcw_text('rcw36'), R_)}
rcw36_t = rcw_text('rcw36')
_i = rcw36_t.find('36.22.179 ', rcw36_t.find('Sections'))
_rep = re.search(r'Repealed by 2023 c 277 § 13', rcw36_t[_i:_i + 400]) if _i >= 0 else None
if not _rep:
    raise BuildError('RCW 36.22.179 disposition text not found as expected')
GQ['rcw36'] = b.quote('rcw36', 'disposition row for 36.22.179', rcw36_t[_i:_i + _rep.end()], 'statute_disposition', rcw36_t, R_)

# ── totals ───────────────────────────────────────────────────────────────
def total(tid, what, value, unit, rule, docs, **extra):
    b.total(tid, what, value, unit, rule, docs)
    b.totals[-1].update(extra)


wa_pids = set(prop_rec)
units = sum(int(p['property_total_unit_count'] or 0) for p in wa_props)
total('T01', "WA properties on HUD's multifamily Section 8 property file", len(wa_pids), 'properties (HUD property_id)',
      'distinct property_id where state_code is WA; national = distinct property_id on the whole file', ['mfprops'], national=national_props)
total('T02', 'Units at those properties as HUD lists them (property_total_unit_count)', units, 'units', 'sum of property_total_unit_count over the WA rows', ['mfprops'])
stat = collections.Counter(c['tracs_status_name'] for c in wa_cons)
total('T03', 'Contracts at WA properties, by status Active / Expired / Pending', len(con_rec), 'contracts (contract_number)',
      'contracts whose property_id is a WA property (never by the contract number prefix); assisted units = sum of assisted_units_count', ['mfcons', 'mfprops'],
      split=[stat['Active'], stat['Expired'], stat['Pending']], assisted_units=sum(int(c['assisted_units_count'] or 0) for c in wa_cons),
      non_WA_prefix_contracts=sorted(c for c in con_rec if not c.startswith('WA')))
own_props = collections.defaultdict(set)
for pid, rid in owner_rec.items():
    own_props[b.rec_by_id[rid]['fields']['owner_participant_id']].add(pid)
multi_own = {k: v for k, v in own_props.items() if len(v) >= 2}
ctype = collections.Counter(p['owner_company_type'] or '(blank)' for p in wa_props)
total('T04', 'Owners of the 431 WA properties by HUD owner participant ID; owners with 2 or more WA properties; properties those owners hold',
      [len(own_props), len(multi_own), sum(len(v) for v in multi_own.values())], ['owners (owner_participant_id)', 'owners', 'properties'],
      'distinct owner_participant_id; properties per ID counted by property_id', ['mfprops'], property_counts_by_owner_type=dict(sorted(ctype.items())))
agt_props = collections.defaultdict(set)
for pid, rid in agent_rec.items():
    agt_props[b.rec_by_id[rid]['fields']['mgmt_agent_participant_id']].add(pid)
multi_agt = {k: v for k, v in agt_props.items() if len(v) >= 2}
total('T05', 'Management agents by HUD participant ID; agents running 2 or more WA properties; properties those agents run',
      [len(agt_props), len(multi_agt), sum(len(v) for v in multi_agt.values())], ['management agents (mgmt_agent_participant_id)', 'management agents', 'properties'],
      'distinct mgmt_agent_participant_id; properties per ID counted by property_id', ['mfprops'])
names_ids = collections.defaultdict(set)
for pid, rid in owner_rec.items():
    f = b.rec_by_id[rid]['fields']
    names_ids[name_key(f['owner_organization_name'] or f['owner_individual_full_name'])].add(f['owner_participant_id'])
total('T06', 'Owner names listed under more than one participant ID among WA properties', len([n for n, s in names_ids.items() if n and len(s) > 1]), 'names',
      'owner name (organization, else individual full name) by the exact-name rule, counted when it carries 2 or more participant IDs; 0 here is a counted result', ['mfprops'])
mf_all = [r for v in mf_insp.values() for r, _ in v]
proto = collections.Counter(r['INSPECTION_PROTOCOL'] for r in mf_all)
total('T07', "WA multifamily inspections on HUD's published score file; distinct properties; NSPIRE / UPCS; on the Section 8 file / not on it; Section 8 properties with no inspection row",
      len({r['INSPECTION_ID'] for r in mf_all}), 'inspections (INSPECTION_ID)', 'rows where STATE_NAME is WA; the file holds one inspection per property (the latest)', ['mfinsp', 'mfprops'],
      split={'distinct_properties': len(mf_insp), 'NSPIRE': proto['NSPIRE'], 'UPCS': proto['UPCS'], 'on_sec8_file': len(set(mf_insp) & wa_pids),
             'not_on_sec8_file': len(set(mf_insp) - wa_pids), 'sec8_without_inspection_row': len(wa_pids - set(mf_insp))},
      dates=[min(r['INSPECTION_DATE'] for r in mf_all), max(r['INSPECTION_DATE'] for r in mf_all)])
low30 = sorted({r['PROPERTY_ID'] for r in mf_all if pts(r) <= 30}, key=int)
total('T08', "WA multifamily properties whose published score is 30 or less (HUD's automatic referral line, 24 CFR 5.711(i))", len(low30), 'properties (HUD property_id)',
      "HUD's published score 30 or less", ['mfinsp'], property_ids=low30)
u60 = {r['PROPERTY_ID'] for r in mf_all if pts(r) < 60}
at59 = sorted({r['PROPERTY_ID'] for r in mf_all if pts(r) == 59}, key=int)
total('T09', 'WA multifamily properties whose published score is under 60; of them on the Section 8 file; of them exactly 59', [len(u60), len(u60 & wa_pids), len(at59)],
      'properties (HUD property_id)', "HUD's published score under 60; exactly 59", ['mfinsp', 'mfprops'])
ph_all = [r for v in ph_insp.values() for r, _ in v]
pproto = collections.Counter(r['INSPECTION_PROTOCOL'] for r in ph_all)
ph59 = sorted({r['DEVELOPMENT_ID'] for r in ph_all if pts(r) == 59})
total('T10', 'WA public housing inspections; developments; PHAs; NSPIRE / UPCS; under 60; exactly 59; 30 or less', len({r['INSPECTION_ID'] for r in ph_all}),
      'inspections (INSPECTION_ID)', 'rows where STATE_NAME is WA', ['phinsp'],
      split={'developments': len(ph_insp), 'phas': len({r['PHA_CODE'] for r in ph_all}), 'NSPIRE': pproto['NSPIRE'], 'UPCS': pproto['UPCS'],
             'under_60': len([r for r in ph_all if pts(r) < 60]), 'exactly_59': len([r for r in ph_all if pts(r) == 59]), 'at_or_below_30': len([r for r in ph_all if pts(r) <= 30])},
      dates=[min(r['INSPECTION_DATE'] for r in ph_all), max(r['INSPECTION_DATE'] for r in ph_all)])
awf = [b.rec_by_id[r]['fields'] for r in aw_by_id.values()]
total('T11', 'WA contracts with at least one USAspending award record active in the FY2025 search window (2024-10-01 to 2025-09-30) whose Award ID begins with the contract number; award records; award amount sum; recipient UEIs; award records without a UEI',
      len({f['contract_number'] for f in awf}), 'contracts (contract_number)',
      "an award counts only when its Award ID begins with a WA contract number followed by '-'; Award Amount is the obligation on that award ID as USAspending lists it, not money paid out",
      ['usa', 'usapull', 'mfcons'], of=len(con_rec),
      split={'award_records': len(awf), 'award_amount_sum': round(sum(float(f['Award Amount'] or 0) for f in awf), 2),
             'recipient_ueis': len({f['Recipient UEI'] for f in awf} - {''}), 'awards_without_uei': len([f for f in awf if not f['Recipient UEI']])},
      award_records_by_award_id_year=dict(sorted(collections.Counter(f['Award ID'].split('-')[1][:2] for f in awf).items())))
pop = collections.Counter(f['Place of Performance State Code'] for f in awf)
total('T12', 'USAspending place-of-performance codes on the award records for WA properties', dict(sorted(pop.items(), key=lambda x: (-x[1], x[0]))), 'awards (Award ID)',
      'counted as carried; the join is by contract number, never by this field', ['usa'])
# T13: the property scored 30 or less
if low30 != ['800213376'] or len(mf_insp['800213376']) != 1:
    raise BuildError('the 30-or-less property is not the single one this version was written for')
P30 = low30[0]
i30, i30rec = mf_insp[P30][0]
c30 = [c for c in wa_cons if c['property_id'] == P30]
after = [r for r in tx_rec if b.rec_by_id[r]['fields']['property_id'] == P30 and b.rec_by_id[r]['fields']['action_date'] > i30['INSPECTION_DATE']]
total('T13', 'The WA property scored 30 or less: score, inspection, contract term, and federal obligations dated after the inspection', 1, 'properties (HUD property_id)',
      'the property in T08 that is on the Section 8 file, its contract rows, and the USAspending transactions on award IDs beginning with its contract number dated after the inspection',
      ['mfinsp', 'mfcons', 'usahist'],
      detail={'property_id': P30, 'hud_published_points': int(pts(i30)) if pts(i30).is_integer() else pts(i30), 'inspection_id': i30['INSPECTION_ID'],
              'inspection_date': i30['INSPECTION_DATE'], 'protocol': i30['INSPECTION_PROTOCOL'], 'contract_number': c30[0]['contract_number'],
              'program': c30[0]['program_type_name'], 'assisted_units': int(c30[0]['assisted_units_count']), 'contract_status': c30[0]['tracs_status_name'],
              'current_term': [c30[0]['tracs_effective_date'], c30[0]['tracs_current_expiration_date']],
              'obligations_dated_after_inspection': [{'award_id': b.rec_by_id[r]['fields']['award_id'], 'action_date': b.rec_by_id[r]['fields']['action_date'],
                                                     'obligation': b.rec_by_id[r]['fields']['federal_action_obligation']} for r in after]})
total('T14', 'Exact organization names shared by HUD owner names and USAspending recipient names (shared detail, not identity)', len(nm_rec), 'names',
      'owner_organization_name and Recipient Name equal by the exact-name rule; labeled shared_detail_not_identity', ['mfprops', 'usa'], label=NAMEONLY)
total('T15', 'WA tax-credit projects; units; low-income units', len(li_rec), 'projects (LIHTC hud_id)', 'distinct hud_id where proj_st is WA; units summed where the cell is a number',
      ['lihtc'], split={'units': sum(int(float(r['n_units'])) for r in li_rows if re.fullmatch(r'-?\d+(\.\d+)?', r['n_units'])),
                        'low_income_units': sum(int(float(r['li_units'])) for r in li_rows if re.fullmatch(r'-?\d+(\.\d+)?', r['li_units']))})
total('T16', 'Exact address text shared by a WA tax-credit project and a WA HUD Section 8 property (shared detail, not identity)', len(la_rec), 'addresses',
      'address_line1_text + city_name_text and proj_add + proj_cty equal by the exact-address rule; labeled shared_detail_not_identity', ['mfprops', 'lihtc'], label=NAMEONLY)
rst = collections.Counter(r['statuscurrent'] for r in rr_rows)
if set(rst) != {'Active Registration'}:
    raise BuildError('a Seattle registration status other than Active Registration appeared; T17 wording would be wrong')
total('T17', 'Seattle rental registrations; all are listed as Active Registration; registered units', len({r['permitnum'] for r in rr_rows}), 'registrations (permitnum)',
      'distinct permitnum; units = sum of rentalhousingunits where given', ['rrio'],
      split={'units': sum(int(float(r['rentalhousingunits'])) for r in rr_rows if r['rentalhousingunits'].strip())})
ltk = collections.defaultdict(set)
for r in lt_rows:
    ltk[r['recordtypemapped']].add(r['recordnum'])
# One recordnum sits on two rows that differ only in address (a Case opened 2019-06-13): records are counted by recordnum, rows beside them
total('T18', 'Seattle code records whose type includes LandLord/Tenant: requests / cases; of all code records', len(lt_rec), 'code records (recordnum)',
      'recordtypedesc contains LandLord/Tenant (case ignored); distinct recordnum, split by recordtypemapped; rows = rows in the file (one recordnum is on two rows that differ in address); '
      'of = distinct recordnum among all code rows; dates = earliest and latest opendate', ['code'],
      split=[len(ltk['Request']), len(ltk['Case'])], rows=len(lt_rows), of=len(code_ids), of_rows=code_total,
      dates=[min(r['opendate'][:10] for r in lt_rows if r['opendate']), max(r['opendate'][:10] for r in lt_rows if r['opendate'])])
total('T19', 'HUD Section 8 properties in Seattle whose exact address text matches at least one LandLord/Tenant code record (shared detail, not identity)', len(sl_rec), 'addresses',
      'HUD addresses whose city is SEATTLE, matched to originaladdress1 + originalcity by the exact-address rule; labeled shared_detail_not_identity', ['mfprops', 'code'],
      of=len(sea_hud), label=NAMEONLY)
agi = {c: {b.rec_by_id[r]['fields']['id'] for r in ag_rec[c]} for c in AG_CATS}
agb = {c: {b.rec_by_id[r]['fields']['business_id'] for r in ag_rec[c]} - {''} for c in AG_CATS}
agd = [b.rec_by_id[r]['fields']['openeddate'][:10] for c in AG_CATS for r in ag_rec[c]]
total('T20', 'WA Attorney General complaints in the full file: Residential Landlord / manufactured-home landlord / Mortgage Lending; distinct AG business IDs for each',
      [len(agi[c]) for c in AG_CATS], 'complaints (AG id)', 'distinct id per businesscategory; each complaint once', ['ag'],
      business_ids=[len(agb[c]) for c in AG_CATS], of=len(ag_ids_all), dates=[min(agd), max(agd)])
total('T21', 'Same three AG categories opened 2026-06-01 to 2026-12-18 (the window Atlas holds)',
      [len({b.rec_by_id[r]['fields']['id'] for r in ag_rec[c] if '2026-06-01' <= b.rec_by_id[r]['fields']['openeddate'][:10] <= '2026-12-18'}) for c in AG_CATS],
      'complaints (AG id)', 'openeddate from 2026-06-01 to 2026-12-18; counted from the raw file, never from Atlas rows', ['ag'])
total('T22', 'CFPB mortgage complaints about Washington; companies; timely response No', len({r['Complaint ID'] for r in cf_rows}), 'complaints (Complaint ID)',
      'distinct Complaint ID; companies = distinct Company; dates = earliest and latest Date received', ['cfpb'],
      split={'companies': len({r['Company'] for r in cf_rows}), 'timely_no': len([r for r in cf_rows if r['Timely response?'] == 'No'])},
      dates=[min(r['Date received'][:10] for r in cf_rows), max(r['Date received'][:10] for r in cf_rows)])
h = hm['2025']
total('T23', 'HMDA Washington 2025: loan application records; lenders; originated (action 1); denied (action 3)', sum(h['by_action'].values()), 'loan application records',
      'sum of the action counts, checked against the sum of the filer list; lenders = distinct LEI', ['hmdaa25', 'hmdaf25'],
      split={'lenders': h['lenders'], 'originated': h['by_action']['1'], 'denied': h['by_action']['3']})

# ── findings ─────────────────────────────────────────────────────────────
pname30 = wa_props[[p['property_id'] for p in wa_props].index(P30)]['property_name_text']
tx_after = b.rec_by_id[after[0]]['fields'] if after else None
F = {}
F['f1'] = b.finding(
    'export.housing.score_30_or_less_contract_and_money_after', '1', 'found', ['documented_anomaly'], ['law', 'record'],
    f"HUD's published score for property {P30} ({pname30}) is {cell(float(i30['INSPECTION_SCORE']))}, from {i30['INSPECTION_PROTOCOL']} inspection {i30['INSPECTION_ID']} on "
    f"{i30['INSPECTION_DATE']}. HUD's rule sends a property scoring 30 points or less automatically to its Departmental Enforcement Center for evaluation (24 CFR 5.711(i)). "
    f"The property's contract {c30[0]['contract_number']} ({c30[0]['program_type_name']}, {c30[0]['assisted_units_count']} assisted units) is listed {c30[0]['tracs_status_name']} "
    f"with a current term from {c30[0]['tracs_effective_date']} to {c30[0]['tracs_current_expiration_date']}, and USAspending lists a federal obligation of "
    f"${tx_after['federal_action_obligation']:,.0f} on award {tx_after['award_id']} with action date {tx_after['action_date']}.",
    [LQ['24 CFR 5.711(i)'], LQ['24 CFR 5.711(i)(3)']], [i30rec, con_rec[c30[0]['contract_number']]] + after, 1, 'properties (HUD property_id)',
    ['Whether HUD referred the property to the Departmental Enforcement Center, and what the evaluation concluded, is not in any public file',
     "24 CFR 5.711(i)(3) keeps HUD's program offices on routine business, oversight and monitoring during the evaluation, so the later obligation and the contract term are record, not a finding of breach",
     'The deficiencies behind the score are not published (a records request is drafted, not sent)'])
F['f2'] = b.finding(
    'export.housing.owner_portfolio_by_participant_id', '1', 'found', ['documented_anomaly'], ['record'],
    f"{len(multi_own)} owners, each one HUD owner participant ID, hold 2 or more of the {len(wa_pids)} WA properties on HUD's Section 8 property file: "
    f"{sum(len(v) for v in multi_own.values())} properties in all. Rows are ordered by participant ID.",
    [], [owner_rec[p] for k in multi_own for p in multi_own[k]], len(multi_own), 'owners (owner_participant_id)',
    ['Owners outside HUD programs: county parcel and deed records were not reached, so market-rate holdings of the same owners are not shown',
     'Common control: two participant IDs with related names are never merged; a participant ID is HUD\'s key, not a corporate family'],
    extra={'properties': sum(len(v) for v in multi_own.values())})
F['f3'] = b.finding(
    'export.housing.management_agent_reach_by_participant_id', '1', 'found', ['documented_anomaly'], ['record'],
    f"{len(multi_agt)} management agents, each one HUD participant ID, run 2 or more WA properties on HUD's Section 8 property file: "
    f"{sum(len(v) for v in multi_agt.values())} properties in all.",
    [], [agent_rec[p] for k in multi_agt for p in multi_agt[k]], len(multi_agt), 'management agents (mgmt_agent_participant_id)',
    ['Who employs the agent or holds it: HUD lists the agent, not its owners', 'Properties the agent runs outside HUD programs are not in this file'],
    extra={'properties': sum(len(v) for v in multi_agt.values())})
off = sorted((aid for aid, rid in aw_by_id.items() if b.rec_by_id[rid]['fields']['Place of Performance State Code'] != 'WA'))
F['f4'] = b.finding(
    'export.housing.federal_location_field_misplaces_wa_awards', '1', 'found', ['documented_anomaly'], ['record'],
    f"{len(off)} of the {len(aw_by_id)} USAspending award records for Washington properties carry another state's place-of-performance code ("
    + ', '.join(f'{k} {v}' for k, v in sorted(pop.items(), key=lambda x: (-x[1], x[0])) if k != 'WA') +
    "). Each award is tied to its Washington property by the HUD contract number its Award ID begins with, so this field can't be used to place federal housing money.",
    [], [aw_by_id[a] for a in off], len(off), 'awards (Award ID)',
    ['Why USAspending lists another state: the field is as the awarding system reported it, and no reason is published',
     'Awards for Washington properties found only by place of performance, without the contract number, are not looked for'])
r59 = [rid for p in at59 for _, rid in mf_insp[p]] + [rid for d_ in ph59 for _, rid in ph_insp[d_]]
F['f5'] = b.finding(
    'export.housing.scores_at_59_unit_rule_not_public', '1', 'candidate', ['documented_anomaly'], ['law', 'record'],
    f"{len(at59)} WA multifamily properties and {len(ph59)} WA public housing development carry HUD's published score of exactly 59. HUD's Inspector General found that "
    "HUD lowers a score to 59 when unit deductions exceed 30 points, and that most scores of exactly 59 in its national review were set that way (93.0 percent in public housing, "
    "89.5 percent in Multifamily Housing). Which Washington scores were lowered can't be shown: unit deductions are not published.",
    [LQ['HUD OIG 2026-OE-0802']], r59, len(at59) + len(ph59), 'properties and developments (HUD property_id, DEVELOPMENT_ID)',
    ['Unit deductions behind each score are not published, so no Washington 59 is said to have been lowered',
     "The Inspector General's review covered NSPIRE inspections from March 1, 2025 to February 28, 2026 nationally; its percentages are not Washington figures"],
    extra={'split': [len(at59), len(ph59)], 'guidance_quote_ids': [GQ['oig_ph'], GQ['oig_mf'], GQ['oig_scope']]})
mh = 'MHU Use Only - MH landlord'
F['f6'] = b.finding(
    'export.housing.mh_landlord_complaints_without_community_registry', '1', 'candidate', ['documented_anomaly'], ['law', 'record'],
    f"The Attorney General's complaint file holds {len(agi[mh]):,} complaints against manufactured-home community landlords, naming {len(agb[mh]):,} AG business IDs. "
    "The Attorney General runs the dispute program (RCW 59.30.030) and the Department of Revenue registers every community (RCW 59.30.050), but no public list of "
    "registered communities was found, so no complaint can be tied to a registered community by an official ID.",
    [LQ['RCW 59.30.030'], LQ['RCW 59.30.050'], LQ['RCW 59.30.060']], ag_rec[mh], len(agi[mh]), 'complaints (AG id)',
    ['RCW 59.30.060 has the Department of Revenue keep a database of every community and make it available to the Attorney General and the Department of Commerce; it does not say the list is public, and none was found',
     "Whether a complaint's business is a community owner, a manager or another party: the AG business ID is the AG's own key, not a community ID"],
    extra={'business_ids': len(agb[mh])})
F['f7'] = b.finding(
    'export.housing.seattle_landlord_tenant_records_at_hud_addresses', '1', 'candidate', ['documented_anomaly'], ['record'],
    f"{len(sl_rec)} of the {len(sea_hud)} Seattle addresses of HUD Section 8 properties have the same address text as at least one Seattle code record of a LandLord/Tenant type. "
    "This is shared address text, not identity: Seattle publishes no parcel or property ID with these records.",
    [], list(sl_rec.values()), len(sl_rec), 'addresses',
    ['Whether a code record concerns the HUD property itself or another building at the same address text',
     'What each record found: complaint descriptions are left out because they can name people'],
    extra={'of': len(sea_hud), 'label': NAMEONLY})
mort_vals = {'cfpb_complaints': len(cf_rows), 'ag_mortgage_lending_complaints': len(agi['Mortgage Lending']),
             'hmda_2025_records': sum(hm['2025']['by_action'].values()), 'hmda_2025_denied': hm['2025']['by_action']['3']}
F['f8'] = b.finding(
    'export.housing.mortgage_complaints_and_lending_counts', '1', 'found', ['documented_anomaly'], ['record'],
    f"Mortgage sub-lane, counts only: {mort_vals['cfpb_complaints']:,} CFPB mortgage complaints about Washington and {mort_vals['ag_mortgage_lending_complaints']:,} "
    f"Attorney General Mortgage Lending complaints; HMDA lists {mort_vals['hmda_2025_records']:,} Washington loan application records for 2025, of which "
    f"{mort_vals['hmda_2025_denied']:,} were denied (action 3). No rate is computed and no lender is ordered by count.",
    [], cf_rec + ag_rec['Mortgage Lending'], len(cf_rows) + len(agi['Mortgage Lending']), 'complaints (CFPB Complaint ID or AG id)',
    ['DFI enforcement actions: the DFI site refuses scripted reads', 'Foreclosure filings by servicer: county and court records were not reached',
     'CFPB company names and HMDA lender names are never joined except as shared detail'],
    extra={'values': mort_vals})

# ── gaps ─────────────────────────────────────────────────────────────────
G = {}
def gap(k, gtype, item, why, blocks, where, flag=None):
    G[k] = b.gap(gtype, item, why, blocks, where, flag)

gap('parcels', 'source_not_reached', 'County assessor parcels and sales for every county (King County\'s files are on a site not allowed by choice; Pierce and Snohomish are browser-only; Spokane and Clark bulk files not found)',
    'the spine is land and owners: owner portfolios outside HUD programs need county + parcel number + address', ['area A: market-rate owners and sales', F['f2']],
    'county assessor and treasurer download pages, or a hand download', 'source_not_reached:county_assessor_parcels')
gap('reet', 'source_not_published', 'No statewide real estate excise tax sale file (deeded sales affidavits go to county treasurers)', 'sales tie a parcel to its buyer and seller on a date',
    ['area A: sales'], 'county treasurers; the Department of Revenue publishes no statewide sale file')
gap('sos', 'source_discontinued', 'Secretary of State bulk corporation extract discontinued (Advanced Search export only, in a browser)',
    'owner entities resolve to registered agents and governors by UBI', ['area A: owner entities', F['f2']], 'Secretary of State Advanced Search, by hand')
gap('mhreg', 'source_not_published', 'Manufactured-home community registry (Department of Revenue, RCW 59.30.050): no public list found',
    'ties AG complaints to a registered community by an official ID', [F['f6']], 'a public records request to the Department of Revenue for the RCW 59.30.060 database (lot addresses excluded by law)')
gap('dfi', 'source_refuses_scripted_read', 'DFI enforcement actions (site refuses scripted reads)', 'the mortgage sub-lane needs state enforcement beside complaints',
    [F['f8']], 'dfi.wa.gov enforcement pages, by hand', 'source_refuses_scripted_read')
gap('cities', 'source_refuses_scripted_read', 'Bellingham and Spokane rental registries (sites refuse scripted reads); Tacoma, Burien, Tukwila, Auburn, Kenmore not held',
    'code and registry records outside Seattle; their counts are not in this source, never 0', ['area C: city registries and code records'],
    'city open-data portals or records requests', 'source_refuses_scripted_read')
gap('htf', 'source_not_published_as_data', 'Housing Trust Fund awards (press-release lists only) and MFTE project lists (annual PDF reports only)',
    'state subsidies and tax breaks (RCW 84.14.020, 84.14.100) beside owners and code records', ['area C: subsidies and tax breaks'],
    'Department of Commerce award lists; city MFTE annual reports')
gap('phroster', 'source_not_reached', 'HUD public housing development roster (map server not allowed by choice); only inspected developments are held',
    'public housing developments without an inspection row are not counted', ['area: Overlay 1 public housing'], 'HUD open data map server, or a hand download')
gap('evict', 'records_request_not_sent', 'Eviction filings by plaintiff and plaintiff law firm (records request drafted, not sent); limited-dissemination cases under RCW 59.18.367 stay out',
    'area D: who files evictions, through which law firm', ['area D: evictions'], 'Administrative Office of the Courts data dissemination request (drafted, needs Alexander\'s word)')
gap('rtc', 'privacy_limit', 'Right-to-counsel appointments (RCW 59.18.640): only aggregate counts can be public', 'how many tenants had a lawyer appointed, by county',
    ['area D: evictions'], 'Office of Civil Legal Aid aggregate reports')
gap('defic', 'records_request_not_sent', 'HUD inspection deficiency details behind each score (records request drafted, not sent)',
    'what the inspectors found behind each published score', [F['f1'], F['f5']], 'HUD FOIA request (drafted, needs Alexander\'s word)')
gap('dec', 'not_published', 'Whether HUD referred the 30-or-less property to the Departmental Enforcement Center, and the result',
    '24 CFR 5.711(i) makes the referral automatic; the file does not show it', [F['f1']], 'HUD FOIA request (drafted)')
gap('twosucc', 'source_limit', 'Two successive scores under 60 can\'t be tested: the published file holds one inspection per property',
    '24 CFR 5.711(i) names two successive scores under 60 as a review trigger', [F['f1']], 'HUD inspection history (not published as a file)')
gap('unitded', 'not_published', 'Unit deductions behind scores of exactly 59 are not published', 'which Washington 59s were lowered by the unit-deduction rule',
    [F['f5']], 'HUD inspection reports (records request drafted)')
gap('uei', 'no_official_id', 'No official ID ties USAspending recipients (UEI) to HUD owners (participant ID); name ties are shared detail only',
    'joining federal money to owners by an official ID', ['T14', F['f2']], 'SAM.gov entity records by UEI, beside HUD participant records')

# ── reports ──────────────────────────────────────────────────────────────
qtext = {q['quote_id']: q for q in b.quotes}
law_of_q = {x['quote_id']: x['cite'] for x in b.law}
pname = {p['property_id']: p['property_name_text'] for p in wa_props}
pcity = {p['property_id']: p['city_name_text'] for p in wa_props}
tot = {t['id']: t for t in b.totals}


def tline(t):
    extra = []
    for k in ('split', 'rows', 'of', 'of_rows', 'national', 'assisted_units', 'business_ids', 'dates', 'property_ids'):
        if k in t:
            v = t[k]
            extra.append(f"{k.replace('_', ' ')}: " + (', '.join(f"{kk.replace('_', ' ')} {fmtv(vv)}" for kk, vv in v.items()) if isinstance(v, dict) else fmtv(v)))
    val = ', '.join(f'{k} {fmtv(v)}' for k, v in t['value'].items()) if isinstance(t['value'], dict) else fmtv(t['value'])
    unit = ' / '.join(t['count_unit']) if isinstance(t['count_unit'], list) else t['count_unit']
    return f"- {t['id']}. {t['what']}: {val} ({unit})" + ('; ' + '; '.join(extra) if extra else '') + f". Rule: {t['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t['doc_ids'])


def r01():
    out = ['# 01. The record', '',
           "_Housing in Washington, first version. HUD's Multifamily Section 8 property and contract files and its inspection score files (dated 04/08/2026), the LIHTC database, "
           "USAspending award records joined by contract number, Seattle rental registrations and code records, the Attorney General's complaint file, CFPB mortgage complaints "
           "and HMDA counts, all read 2026-12-20. Each count names its rule and its source; values stand side by side and carry no comparison._", '',
           '## Totals', '']
    out += [tline(t) for t in b.totals]
    out += ['', '## Where each area of the housing system stands in this version', '',
            f"- Spine, land and owners: HUD owner participant IDs only. County parcels, sales and the business registry are not in this source. [G:{S(G['parcels'])}] [G:{S(G['sos'])}]",
            f"- Overlay 1, HUD and tax credits: held (T01 to T16). {DI('mfprops')} {DI('lihtc')}",
            f"- Area A, market-rate owners and sales: not in this source. [G:{S(G['parcels'])}] [G:{S(G['reet'])}]",
            f"- Area B, manufactured-home communities: Attorney General complaints held (T20); the community registry is not in this source. [G:{S(G['mhreg'])}]",
            f"- Area C, city registries, code records, subsidies and tax breaks: Seattle held (T17 to T19); other cities, Housing Trust Fund awards and MFTE lists are not in this source. [G:{S(G['cities'])}] [G:{S(G['htf'])}]",
            f"- Area D, evictions and the mortgage sub-lane: mortgage counts held (T20 to T23); eviction filings are not in this source. [G:{S(G['evict'])}] [G:{S(G['dfi'])}]", '',
            "## HUD's published score: how it is shown", '',
            f"- HUD's published score is carried as HUD lists it, with its protocol and date, in field HUD_PUBLISHED_POINTS. It is never used to order, rank or color rows; tables are in ID order. {DI('mfinsp')} {DI('phinsp')}",
            f"- HUD's rule for the score: \"{qtext[LQ['24 CFR 5.711(i)']]['quote_text']}\" [Q:{S(LQ['24 CFR 5.711(i)'])}] [L:24 CFR 5.711(i)]",
            f"- The published file holds one inspection per property, so two successive scores can't be compared. [G:{S(G['twosucc'])}]", '',
            "## WA multifamily properties with HUD's published score under 60, in property ID order", '',
            f"| Property ID | Name as listed | City | HUD's published score | Protocol | Inspection date | On the Section 8 file | Record ({DI('mfinsp')}) |", '|---|---|---|---|---|---|---|---|']
    for pid in sorted(u60, key=int):
        for r, rid in mf_insp[pid]:
            out.append(f"| {pid} | {r['PROPERTY_NAME']} | {r['CITY']} | {r['INSPECTION_SCORE']} | {r['INSPECTION_PROTOCOL']} | {r['INSPECTION_DATE']} | {'yes' if pid in wa_pids else 'no'} | {RI(rid)} |")
    out += ['', "## WA public housing developments with HUD's published score under 60, in development ID order", '',
            f"| Development ID | Name as listed | PHA | HUD's published score | Protocol | Inspection date | Record ({DI('phinsp')}) |", '|---|---|---|---|---|---|---|']
    for d_ in sorted(ph_insp):
        for r, rid in ph_insp[d_]:
            if pts(r) < 60:
                out.append(f"| {d_} | {r['DEVELOPMENT_NAME']} | {r['PHA_NAME']} ({r['PHA_CODE']}) | {r['INSPECTION_SCORE']} | {r['INSPECTION_PROTOCOL']} | {r['INSPECTION_DATE']} | {RI(rid)} |")
    out += ['', '## The property scored 30 or less: its records side by side', '',
            f"- Inspection: {i30['INSPECTION_ID']}, {i30['INSPECTION_PROTOCOL']}, {i30['INSPECTION_DATE']}, HUD's published score {i30['INSPECTION_SCORE']}. {RI(i30rec)}"]
    for c in c30:
        out.append(f"- Contract {c['contract_number']}: {c['program_type_name']}, {c['assisted_units_count']} assisted units, status {c['tracs_status_name']}, current term {c['tracs_effective_date']} to "
                   f"{c['tracs_current_expiration_date']}, first effective term ending {c['tracs_overall_expiration_date']}. {RI(con_rec[c['contract_number']])}")
    for r in tx_rec:
        f = b.rec_by_id[r]['fields']
        out.append(f"- USAspending transaction on award {f['award_id']}: {f['action_type_description']}, action date {f['action_date']}, obligation ${f['federal_action_obligation']:,.0f}"
                   f" ({'after' if f['action_date'] > i30['INSPECTION_DATE'] else 'before'} the inspection). {RI(r)}")
    out.append(f"- During the evaluation HUD's program offices stay on routine business: \"{qtext[LQ['24 CFR 5.711(i)(3)']]['quote_text']}\" [Q:{S(LQ['24 CFR 5.711(i)(3)'])}] [L:24 CFR 5.711(i)(3)]")
    out += ['', '## Owners holding 2 or more WA properties, in participant ID order (HUD owner participant ID; never merged by name)', '',
            f'| Owner participant ID | Owner as HUD lists it | Owner type | WA properties | Records ({DI("mfprops")}) |', '|---|---|---|---|---|']
    for k in sorted(multi_own, key=int):
        f0 = b.rec_by_id[owner_rec[sorted(multi_own[k], key=int)[0]]]['fields']
        nm = f0['owner_organization_name'] or (f0['owner_individual_full_name'] + (f" ({f0['owner_individual_title_text']})" if f0['owner_individual_title_text'] else ''))
        props = sorted(multi_own[k], key=int)
        out.append(f"| {k} | {nm} | {f0['owner_company_type'] or 'blank'} | " + '; '.join(f"{p} {pname[p]} ({pcity[p]})" for p in props) + ' | ' + ' '.join(RI(owner_rec[p]) for p in props) + ' |')
    out += ['', '## Management agents running 2 or more WA properties, in participant ID order', '',
            f'| Agent participant ID | Agent as HUD lists it | WA properties | Records ({DI("mfprops")}) |', '|---|---|---|---|']
    for k in sorted(multi_agt, key=int):
        props = sorted(multi_agt[k], key=int)
        f0 = b.rec_by_id[agent_rec[props[0]]]['fields']
        out.append(f"| {k} | {f0['mgmt_agent_org_name'] or f0['mgmt_agent_full_name']} | {len(props)} | " + ' '.join(RI(agent_rec[p]) for p in props) + ' |')
    out += ['', "## USAspending award records whose place-of-performance code is not WA, in Award ID order", '',
            f'| Award ID | Contract | Property ID | Place of performance as listed | Award Amount (obligation) | Record ({DI("usa")}) |', '|---|---|---|---|---|---|']
    for a in off:
        f = b.rec_by_id[aw_by_id[a]]['fields']
        out.append(f"| {a} | {f['contract_number']} | {f['property_id']} | {f['Place of Performance State Code']} | ${float(f['Award Amount'] or 0):,.0f} | {RI(aw_by_id[a])} |")
    out += ['', '## HMDA Washington 2025 by action taken (all lenders)', '',
            f'| Action taken | Loan application records | Record ({DI("hmdaa25")}) |', '|---|---|---|']
    for k in sorted(hm['2025']['recs'], key=int):
        out.append(f"| {k} | {hm['2025']['by_action'][k]:,} | {RI(hm['2025']['recs'][k])} |")
    out += ['', f"- Lenders are listed by LEI in the records (stream hmda_filer); none is ordered by count and no rate is computed. {DI('hmdaf25')} {DI('hmdaf24')}", '',
            '## Not in this source', '',
            f"- County parcels, deeds and sales for all 39 counties: not in this source. [G:{S(G['parcels'])}]",
            f"- Rental registries and code records outside Seattle (Tacoma, Spokane, Bellingham, Burien, Tukwila, Auburn, Kenmore): not in this source. [G:{S(G['cities'])}]",
            f"- Manufactured-home communities as registered with the Department of Revenue: not in this source; the number of communities is unknown here, not 0. [G:{S(G['mhreg'])}]",
            f"- Eviction filings: not in this source. [G:{S(G['evict'])}]"]
    return out


def r02():
    out = ['# 02. Findings', '', '_Each finding carries a status (found or candidate) and a kind. Nothing here is a legal conclusion._', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        tok = f"[F:{S(f['finding_id'])}]"
        out += [f"## {f['definition_id']} (v{f['definition_version']})", '',
                f"- Status: {f['status']}. Kind: {', '.join(f['kinds'])}. Domains: {', '.join(f['domains'])}. Count: {f['count']:,} {f['count_unit']}."
                + (f" Label: {f['label']}." if f.get('label') else '') + f" {tok}",
                f"- {f['statement']} {tok}"]
        for q in f['law_quote_ids']:
            out.append(f"- {law_of_q[q]}: \"{qtext[q]['quote_text']}\" [Q:{S(q)}] [L:{law_of_q[q]}]")
        for q in f.get('guidance_quote_ids', []):
            out.append(f"- HUD Inspector General ({qtext[q]['location']}): \"{qtext[q]['quote_text']}\" [Q:{S(q)}]")
        if len(f['record_ids']) <= 12:
            for r in f['record_ids']:
                rr = b.rec_by_id[r]
                out.append(f"- Record: {rr['stream']}, {rr['entity_id']}. {RI(r)}")
        else:
            out.append(f"- Records: {len(f['record_ids']):,} records in streams " + ', '.join(sorted({b.rec_by_id[r]['stream'] for r in f['record_ids']})) + f". {tok}")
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
        gid = sorted(g['gap_id'] for g in b.gaps if g['failure_flag'] == fl)[0]
        out.append(f"- {fl} [G:{S(gid)}]")
    out += ['', '## Corrections to figures that circulated before this bundle', '',
            f"- RCW 36.22.179 (a recording surcharge) is not current law: the Legislature's disposition list shows it repealed. \"{qtext[GQ['rcw36']]['quote_text']}\" [Q:{S(GQ['rcw36'])}]",
            f"- Scores of exactly 59 were lowered to 59 by HUD's unit-deduction rule, not raised: \"{qtext[LQ['HUD OIG 2026-OE-0802']]['quote_text']}\" [Q:{S(LQ['HUD OIG 2026-OE-0802'])}] [L:HUD OIG 2026-OE-0802]",
            f"- The manufactured-home community registration is the Department of Revenue's, not another agency's: \"{qtext[LQ['RCW 59.30.050']]['quote_text']}\" [Q:{S(LQ['RCW 59.30.050'])}] [L:RCW 59.30.050]",
            '', '## Contradictions', '', '_No contradiction rows. A contradiction needs quotes from two different documents that conflict; none were recorded._']
    return out


def r04():
    out = ['# 04. Findings packet', '', '## 1. Findings with law and record', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        lq = ' '.join(f"[Q:{S(q)}]" for q in f['law_quote_ids'])
        out.append(f"- ({f['status']}; {', '.join(f['kinds'])}) {f['statement']} {len(f['record_ids']):,} records. [F:{S(f['finding_id'])}]" + (f' {lq}' if lq else ''))
    out += ['', '## 2. Shared detail (exact text, not identity; admin edition only, never a finding by itself)', '',
            f"- {len(nm_rec)} exact organization names are shared by a HUD owner and a USAspending recipient (T14). Rule: {NAME_RULE} {DI('mfprops')} {DI('usa')}",
            f"- {len(la_rec)} exact addresses are shared by a WA tax-credit project and a WA HUD Section 8 property (T16). Rule: {ADDR_RULE} {DI('mfprops')} {DI('lihtc')}",
            f"- {len(sl_rec)} of {len(sea_hud)} Seattle HUD addresses share address text with a LandLord/Tenant code record (T19). {DI('mfprops')} {DI('code')}"]
    for n in sorted(nm_rec):
        f = b.rec_by_id[nm_rec[n]]['fields']
        out.append(f"- Name \"{n}\": HUD owner participant IDs {', '.join(f['hud_owner_participant_ids'])}; awards {', '.join(f['usaspending_award_ids'])}. Label: {NAMEONLY}. {RI(nm_rec[n])}")
    for k in sorted(la_rec):
        f = b.rec_by_id[la_rec[k]]['fields']
        out.append(f"- Address \"{k[0]}, {k[1]}\": HUD properties {', '.join(f['hud_property_ids'])}; tax-credit projects {', '.join(f['lihtc_hud_ids'])}. Label: {NAMEONLY}. {RI(la_rec[k])}")
    for k in sorted(sl_rec):
        f = b.rec_by_id[sl_rec[k]]['fields']
        out.append(f"- Address \"{k[0]}, SEATTLE\": HUD properties {', '.join(f['hud_property_ids'])}; {len(f['seattle_code_recordnums'])} LandLord/Tenant code records. Label: {NAMEONLY}. {RI(sl_rec[k])}")
    out += ['', '## 3. Law read for this domain', '']
    for x in sorted(b.law, key=lambda x: x['cite']):
        out.append(f"- {x['cite']}: \"{qtext[x['quote_id']]['quote_text']}\" ({x['read_on']}) [Q:{S(x['quote_id'])}] [L:{x['cite']}]")
    out += ['', '## 4. Gaps', '', f"- {len(b.gaps)} gaps and 0 contradictions are listed in report 03. [G:{S(sorted(b.gaps, key=lambda g: g['gap_id'])[0]['gap_id'])}]", '',
            '## 5. Document index', '']
    for d_ in sorted(b.documents, key=lambda x: x['doc_id']):
        out.append(f"- {d_['file_name']} ({d_['doc_type']}; {d_['release']}; {d_['source_url']}), sha256 {d_['doc_id']}. [D:{S(d_['doc_id'])}]")
    return out


reports = {'report/01-record.md': r01(), 'report/02-findings.md': r02(), 'report/03-gaps-and-conflicts.md': r03(), 'report/04-findings-packet.md': r04()}

# ── explorer pieces (shared module) ──────────────────────────────────────
OWNER_REC_IDS = set(owner_rec.values())
AGENT_REC_IDS = set(agent_rec.values())


def owner_links(r):
    if r['record_id'] in OWNER_REC_IDS:
        f = r['fields']
        return [('hud_owner_participant_id', f['owner_participant_id'], PE(f['property_id']), f['owner_organization_name'] or f['owner_individual_full_name'])]
    return []


def name_only(r):
    if r['stream'] == 'owner_recipient_name_match':
        f = r['fields']
        return [('exact_name_text', f['name_text'], PE(p), f['name_text']) for p in f['hud_property_ids']]
    return []


def agent_links(r):
    if r['record_id'] in AGENT_REC_IDS:
        f = r['fields']
        return [('hud_mgmt_agent_participant_id', f['mgmt_agent_participant_id'], PE(f['property_id']), f['mgmt_agent_org_name'] or f['mgmt_agent_full_name'], 'official_id', None)]
    return []


def address_links(r):
    if r['stream'] in ('lihtc_hud_address_match', 'seattle_lt_hud_address_match'):
        f = r['fields']
        return [('exact_address_text', f['address_text'] + ', ' + f['city_text'], PE(p), f['address_text'] + ', ' + f['city_text'], NAMEONLY, 'name_only') for p in f['hud_property_ids']]
    return []


roster = sorted(PE(p) for p in wa_pids)
pops = {'management_agent': {'population_total': len(roster), 'population_unit': 'properties (HUD property_id) on the Section 8 property file (T01)'},
        'shared_address': {'population_total': len(roster), 'population_unit': 'properties (HUD property_id) on the Section 8 property file (T01)'}}
slim_ents = [e for e in b.entities.values() if not e['entity_id'].startswith(('wa_ag_complaint:', 'cfpb_complaint:', 'seattle_registration:', 'seattle_code_record:'))]
parts = slice_parts(b.name, len(roster), 'properties (HUD property_id) on the Section 8 property file (T01)', b.records, b.findings, b.quotes, slim_ents, [],
                    name_only=name_only, owner_links=owner_links, populations=pops, domain='housing', jurisdiction='WA',
                    extra_spines=[{'spine_id': 'management_agent', 'links': agent_links}, {'spine_id': 'shared_address', 'links': address_links}],
                    extra_index={'facility_entity_ids': roster, 'totals': [{'id': t['id'], 'value': t['value']} for t in b.totals],
                                 'entities_note': 'Complaint, registration and code-record entities (one per row) are left out of this list to keep it small; their records are in data/records.json.'})
# A finding labeled shared_detail_not_identity rests on address text alone: admin, reason name_only (Alexander's rule of 2026-12-19 09:21 UTC)
for f in b.findings:
    if f.get('label') == NAMEONLY:
        f.update({'visibility': 'admin', 'visibility_reason': 'name_only'})
for x in parts['data/slim_index.json']['findings']:
    src = [f for f in b.findings if f['finding_id'] == x['finding_id']][0]
    x.update({'visibility': src['visibility'], 'visibility_reason': src['visibility_reason']})
_c = lambda rows: {'public': sum(1 for r in rows if r['visibility'] == 'public'), 'admin': sum(1 for r in rows if r['visibility'] == 'admin')}
parts['data/slim_index.json']['visibility']['findings'] = _c(b.findings)
# shared-detail records are admin wherever they are listed (their spine rows are admin through name_only)
for r in b.records:
    if r.get('label') == NAMEONLY:
        r['visibility'], r['visibility_reason'] = 'admin', 'name_only'

res = b.write(OUT, reports, {'record_streams': dict(sorted(collections.Counter(r['stream'] for r in b.records).items())),
                             'fuzzy_award_rows_dropped': aw_fuzzy,
                             'exact_name_rule': NAME_RULE, 'exact_address_rule': ADDR_RULE,
                             'slice_note': 'Explorer files from export-format/tools/slice_parts.py (shared with every slice): data/slim_index.json (domain housing, jurisdiction WA, '
                                           'facility_entity_ids = the 431 HUD properties), data/spine.json (ownership by HUD owner participant ID; management_agent by HUD agent '
                                           'participant ID; shared_address and exact-name rows admin, labeled shared_detail_not_identity), data/records_spine.json.'},
              extra_files={k: v for k, v in parts.items()})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (housing lane)'
open(meta_p, 'w').write(json.dumps(meta, sort_keys=True, ensure_ascii=False, indent=1) + '\n')
print(json.dumps(res, indent=1))
