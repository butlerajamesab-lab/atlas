#!/usr/bin/env python3
"""Mental health facilities, one slice per jurisdiction, from federal files only (CMS Q3 2026 files).

Template builder on bundle_core.py and slice_parts.py. Written after the answer key
US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.1 was committed and pushed (atlas 0f49d16), on Alexander's card
choice 'All three in parallel' (2026-12-19 23:14 UTC, relayed by the coordinator): take the mental health
bundle nationwide, federal files first. Each slice carries the WA line's federal streams, read the same way,
for one jurisdiction: psychiatric hospitals (every status) and general hospitals with psychiatric unit beds
(POS), psychiatric residential treatment facilities (iQIES POS), CMS psychiatric quality rows (labeled
facility_self_reported_unverified), QCOR CMS-2567 citations (inspector text only for restraint or seclusion,
pharmaceutical services and drug administration, behind the same name screen), hospital enrollments and
owners (organizations and individuals, named as CMS lists them, no street address or ZIP), every prescriber
with Medicare Part D claims in 2024 (the 16 columns the pharmacy lane published for WA, read from the CMS file
as published), and the current federal exclusion list rows joined to those prescribers by NPI only.

Version 0.3.0 (written after key v0.3, atlas 27188f0, on Alexander's standing rule of 2026-12-20 03:23 UTC: what WA
carries, every state carries, with WA as the proof set) adds the public money spine the way WA bundle v14 carries it:
every FY2024 hospital cost report (CMS HCRIS, form 2552-10) of the jurisdiction's psychiatric hospital CCNs of any status
(Worksheet A column 7 of lines 15 and 73; a blank stays blank) and of its general hospitals with psychiatric unit beds
(the same lines plus line 40, Subprovider - IPF, labeled whole_hospital_not_psych_unit because the amounts cover the
whole hospital), with one public official_id money spine row per record at a roster hospital, keyed by the CCN.
No per-day or per-bed figure is computed (Alexander decided on 2026-12-18).

Version 0.4.0 (written after key v0.4, atlas 1a92f46, on Alexander's direction of 2026-12-20 03:17 UTC to widen the roster
one layer at a time, SAMHSA first, and his standing rule of 03:23 UTC) adds the SAMHSA FindTreatment.gov listings the way
WA bundle v15 carries them (WA key v0.17; prism key explorer-directory-listings 0.1): one record per listing of the
jurisdiction's own read whose own state is the jurisdiction (WA: the 2026-12-18 file WA v3 to v15 sealed; every other
state and DC: the 2026-12-20 read, one search per state ID of SAMHSA's API guide), labeled self_reported_to_samhsa_not_joined.
The listings are their own population in the explorer files (the 'directory' spine), counted by listing beside the CCN
roster and never added to it; SAMHSA publishes no facility ID, so no listing is joined to a hospital. The only directory
rows are admin address matches (street address key; shared detail, not identity). Puerto Rico has no state ID in the
guide's table, so it has no read and names that as a gap. Rows whose own state differs from the state searched are
carried in the roll-up only. Everything v2 sealed stays exactly as it was.

Version 0.5.0 (written after key v0.5, atlas def3f20, on Alexander's words of 2026-12-20 07:36 UTC, "Every lane, vertical lane
should have a human readable easily readable synopsis attached to the front of the packet bundle", and his standing rule of 03:23 UTC;
WA bundle v16 carried it first) adds report/00-synopsis.md to every slice and the roll-up: a short plain-language summary inside the
seal, every line cited so shared check 7 verifies it, every number taken from the bundle's own sealed totals, populations never added
together, and the gaps restated under "What public files cannot show". The readable editions print it right after the cover.
Everything v3 sealed stays exactly as it was.

Version 0.6.0 (written after keys v0.7 and v0.8, atlas 4dadbf9 and af2817c, and run against v0.9, 08d7413, which restates X31 only, on Alexander's direction of 2026-12-20 03:17 UTC to widen the
roster one layer at a time and his standing rule of 03:23 UTC; WA bundle v17 carried it first, WA keys v0.19 to v0.22) adds the NPPES
organization provider numbers: every active organization provider number (Entity Type Code 2) whose practice location state field is exactly
the jurisdiction's code and that holds one of eight NUCC mental health codes in any taxonomy slot, carried as records (labeled
provider_entered_in_nppes) and as their own population in a new explorer spine, 'provider_number', beside the CCN roster and never added to it.
A provider number is tied to a roster hospital only by a CMS hospital enrollment row that carries both the NPI and the CCN (the enrollment rows
of general hospitals with psychiatric unit beds that a link points to are carried as records of cms_unit_hospital_enrollment). Each code's
meaning is NUCC's own (code set 26.1). Provider numbers whose state field is not one of the 52 codes are carried in the roll-up only, as written.
The NPPES file is read once per run through a line filter on the codes; a filtered line that is not one whole record stops the build.
Everything v5 sealed stays exactly as it was.

The national roll-up (--rollup) pins every slice seal and carries the prescribers whose Part D state is not a
slice jurisdiction, so every prescriber sits in exactly one bundle. State-only sources are named as gaps.

Usage:
  python3 -I build_mh_federal_slice.py <inputs.json> <private_dir> <out_parent> [ST,ST,...|ALL]
  python3 -I build_mh_federal_slice.py <inputs.json> <private_dir> <out_parent> --rollup <slices_parent>
"""
import collections, csv, functools, io, json, os, re, subprocess, sys, zipfile
from xml.etree.ElementTree import iterparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bundle_core as core
core.sha_f = functools.lru_cache(maxsize=None)(core.sha_f)   # each input is hashed once per run; same function, same result
from bundle_core import Bundle, S, fmtv, norm
from slice_parts import slice_parts

csv.field_size_limit(10 ** 9)
VERSION = '0.10.0'  # 0.10.0: each OIG exclusion (LEIE) record carries the four name fields the OIG file prints (LASTNAME, FIRSTNAME, MIDNAME, BUSNAME); report 01's exclusion table prints the name in its own column, the exclusions spine row carries it, the NPI stays the only join, UPIN, birth date and address stay out, key v0.13; 0.9.0 kept beside this file as build_mh_federal_slice_0.9.0.py. Before: 0.9.0: a blank bed count prints "blank on the record" in report 01's psychiatric hospital table, never 0, key v0.12; 0.8.0 kept beside this file as build_mh_federal_slice_0.8.0.py. 0.8.0: the hospital-by-hospital view (data/cross_vector.json, 11 cells per roster hospital, every blank saying why) in every slice and its sums in the roll-up, key v0.11; 0.7.0 kept beside this file. Before: 0.7.0: one gap per slice and one in the roll-up naming the residential care settings a state contracts with for behavior support (WA bundle v18's layer; no federal file lists them), key v0.10; 0.6.0 kept beside this file. Before: 0.6.0: NPPES organization provider numbers as each slice's own population (spine 'provider_number'), keys v0.7 to v0.9; 0.5.2 kept beside this file. Before: 0.5.2: the unit-hospital money line says H of the U hospitals filed R reports (key v0.6; 0.5.1 used the roster N35[2] for H); 0.5.1 kept beside this file. Before: 0.5.1: the roll-up synopsis says "13,447 listings" as key v0.5 requires (0.5.0 wrote "SAMHSA directory listings" and failed X38); 0.5.0 kept beside this file. Before: 0.5.0: a plain-language synopsis (report/00-synopsis.md) at the front of every slice and the roll-up, key v0.5. 0.4.0 kept beside this file. Before: 0.4.0: SAMHSA FindTreatment listings as each slice's own directory population, key v0.4. 0.3.0 kept beside this file. Before: 0.3.0: public money spine (HCRIS FY2024 cost reports) in every slice, key v0.3. 0.2.0 kept beside this file. Before: 0.2.0: N19 counts LEIE rows + NPIs (the key's rule; 0.1.x counted 2 x NPIs); slim index lists only roster CCNs and spine-pointed entities. 0.1.0 and 0.1.1 kept beside this file.
KEY_NOTE = 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.13 (atlas f164a0b; v0.12 at e279b87; v0.11 at 8e7ab42; v0.10 at 66dae34; v0.9 at 08d7413; v0.8 at af2817c; v0.7 at 4dadbf9; v0.6 at d21237b; v0.5 at def3f20; v0.4 at 1a92f46; v0.3 at 27188f0; v0.2 at ff4730a; v0.1 at 0f49d16), each written and pushed before the builder version that follows it'
INP = json.load(open(sys.argv[1])); PRIV = sys.argv[2]; OUTP = sys.argv[3]
ROLLUP = '--rollup' in sys.argv
CMS = 'Centers for Medicare & Medicaid Services'
PSY = {'04': 'Psychiatric', '24': "Medicaid Only Children's Psychiatric", '25': 'Medicaid Only Psychiatric Hospitals'}
TERM = {'00': 'active', '01': 'voluntary: merger, closure', '02': 'voluntary: dissatisfaction with reimbursement',
        '03': 'voluntary: risk of involuntary termination', '04': 'voluntary: other reason', '05': 'involuntary: failure to meet health/safety requirements',
        '06': 'involuntary: failure to meet agreement', '07': 'other: provider status change'}
NAMES = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
         'DC': 'District of Columbia', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'IA': 'Iowa', 'ID': 'Idaho',
         'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts', 'MD': 'Maryland',
         'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana', 'NC': 'North Carolina',
         'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NV': 'Nevada', 'NY': 'New York',
         'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island', 'SC': 'South Carolina',
         'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia', 'VT': 'Vermont', 'WA': 'Washington',
         'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}
iso = lambda d: f'{d[:4]}-{d[4:6]}-{d[6:]}' if len(d) == 8 and d.isdigit() else d
num = lambda x: int(x) if (x or '').strip().isdigit() else 0
fnum = lambda x: float(x) if (x or '').strip() else 0.0
pname = lambda f, l: ' '.join(x for x in ((f or '').strip(), (l or '').strip()) if x)
PRULE = 'found in poppler pdftotext -layout text of the cited page, whitespace collapsed'
V4LABEL = {'label': 'facility_self_reported_unverified'}


def rows(path, enc):
    with open(path, encoding=enc, newline='') as fh:
        yield from csv.DictReader(fh)


@functools.lru_cache(maxsize=None)
@functools.lru_cache(maxsize=None)
def pdf_pages(path):
    out = subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    return tuple(norm(p) for p in out.split('\f'))


# ── national reads, once per run ─────────────────────────────────────────
POS_KEEP = ['PRVDR_NUM', 'FAC_NAME', 'ST_ADR', 'CITY_NAME', 'STATE_CD', 'ZIP_CD', 'PRVDR_CTGRY_CD', 'PRVDR_CTGRY_SBTYP_CD', 'PGM_TRMNTN_CD',
            'TRMNTN_EXPRTN_DT', 'CRTFCTN_DT', 'CRTFCTN_ACTN_TYPE_CD', 'ORGNL_PRTCPTN_DT', 'GNRL_CNTL_TYPE_CD', 'ACRDTN_TYPE_CD',
            'ACRDTN_EFCTV_DT', 'ACRDTN_EXPRTN_DT', 'BED_CNT', 'CRTFD_BED_CNT', 'CHOW_CNT', 'CHOW_DT']
UNIT_KEEP = ['PRVDR_NUM', 'FAC_NAME', 'ST_ADR', 'CITY_NAME', 'STATE_CD', 'ZIP_CD', 'PRVDR_CTGRY_CD', 'PRVDR_CTGRY_SBTYP_CD', 'PGM_TRMNTN_CD',
             'GNRL_CNTL_TYPE_CD', 'BED_CNT', 'PSYCH_UNIT_BED_CNT', 'PSYCH_UNIT_SW', 'PSYCH_UNIT_TRMNTN_CD']
PRTF_KEEP = ['prvdr_num', 'fac_name', 'st_adr', 'city_name', 'state_cd', 'zip_cd', 'prvdr_type_id', 'prvdr_sbtyp_id', 'pgm_trmntn_cd',
             'trmntn_exprtn_dt', 'crtfctn_dt', 'orgnl_prtcptn_dt', 'acrdtn_type_cd', 'control_type', 'bed_cnt', 'crtfd_bed_cnt', 'processing_date']
ENR_KEEP = ['ENROLLMENT ID', 'ENROLLMENT STATE', 'PROVIDER TYPE TEXT', 'NPI', 'CCN', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'DOING BUSINESS AS NAME',
            'INCORPORATION DATE', 'INCORPORATION STATE', 'ORGANIZATION TYPE STRUCTURE', 'PROPRIETARY NONPROFIT', 'CITY', 'STATE', 'ZIP CODE', 'SUBGROUP - PSYCHIATRIC']
OWN_KEEP = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
            'ASSOCIATION DATE - OWNER', 'ORGANIZATION NAME - OWNER', 'DOING BUSINESS AS NAME - OWNER', 'CITY - OWNER', 'STATE - OWNER',
            'PERCENTAGE OWNERSHIP', 'CREATED FOR ACQUISITION - OWNER', 'CORPORATION - OWNER', 'LLC - OWNER', 'HOLDING COMPANY - OWNER',
            'INVESTMENT FIRM - OWNER', 'FOR PROFIT - OWNER', 'NON PROFIT - OWNER', 'PRIVATE EQUITY COMPANY - OWNER', 'REIT - OWNER',
            'CHAIN HOME OFFICE - OWNER', 'OWNED BY ANOTHER ORG OR IND - OWNER']
OWN_KEEP_I = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
              'ASSOCIATION DATE - OWNER', 'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER', 'TITLE - OWNER', 'CITY - OWNER', 'STATE - OWNER',
              'PERCENTAGE OWNERSHIP']
Q_KEEP = ['CCN', 'Facility Name', 'Survey Date', 'Survey Type', 'Survey Event ID', 'Deficiency Tag', 'Deficiency Description', 'Deficiency Tag Type']
QROW = 'row number in the QCOR sheet'
TXT = 'Statement of Deficiency Text (parts 1 to 4 joined)'
UQ_KEEP = ['CCN', 'Citations, whole hospital', 'Restraint or seclusion citations (A0154 to A0214)', 'Pharmaceutical services citations (A0489 to A0509)',
           'Drug administration citations (A0405, A0406)', 'Survey events', 'First survey date', 'Last survey date']
PD_KEEP = ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City', 'Prscrbr_Zip5', 'Tot_Clms', 'Tot_Benes',
           'Opioid_Tot_Clms', 'Opioid_Tot_Benes', 'Opioid_LA_Tot_Clms', 'Antpsyct_GE65_Sprsn_Flag', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Bene_Suprsn_Flag',
           'Antpsyct_GE65_Tot_Benes']
LEIE_NAMES = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME']   # 0.10.0 (key v0.13): the name fields as the OIG file prints them
LEIE_KEEP = LEIE_NAMES + ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
def leie_name(f):
    """key v0.13 name_as_listed_rule: the business name when the OIG list prints one; else LASTNAME, then FIRSTNAME and MIDNAME, a blank part dropped"""
    if f['BUSNAME'].strip():
        return f['BUSNAME'].strip()
    rest = ' '.join(x for x in (f['FIRSTNAME'].strip(), f['MIDNAME'].strip()) if x)
    return f['LASTNAME'].strip() + (', ' + rest if rest else '')
OWNER_STREAMS = ('cms_hospital_owner_individual', 'cms_hospital_owner_org')
PD_RELEASE = 'Part D Prescribers by Provider, data year 2024 (release 2026)'
LEIE_RELEASE = 'LEIE UPDATED.csv (file modified 2026-12-10)'
HC_RELEASE = 'HCRIS FY2024 (2552-10)'
L15 = 'Wkst A line 15 Pharmacy, col 7 net expenses for allocation'
L73 = 'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'
L40 = 'Wkst A line 40 Subprovider - IPF, col 7 net expenses for allocation'
HC_HEAD = ['CCN', 'Report record number', 'Fiscal year begin', 'Fiscal year end', 'Report status code']
UNIT_LABEL = 'whole_hospital_not_psych_unit'
# key v0.7: NPPES organization provider numbers (the WA v17 rule, every jurisdiction)
ORG_IN = ['261QM0801X', '261QM0850X', '261QM0855X', '273R00000X', '283Q00000X', '320800000X', '322D00000X', '323P00000X']
ORG_LEFT = ['320600000X', '320700000X', '320900000X', '324500000X', '3245S0500X']
ORG_KEEP = (['NPI', 'Entity Type Code', 'Provider Organization Name (Legal Business Name)', 'Provider Other Organization Name',
             'Provider Other Organization Name Type Code', 'Provider Business Practice Location Address City Name',
             'Provider Business Practice Location Address State Name', 'Provider Business Practice Location Address Postal Code',
             'Provider Enumeration Date', 'Last Update Date', 'NPI Deactivation Date', 'NPI Reactivation Date']
            + [f'Healthcare Provider Taxonomy Code_{i}' for i in range(1, 16)] + [f'Healthcare Provider Primary Taxonomy Switch_{i}' for i in range(1, 16)]
            + ['Is Organization Subpart', 'Parent Organization LBN', 'Certification Date'])
ORG_LEFT_NOTE = '(no street lines, mailing address, telephone or fax, authorized official, license number slots, EIN or parent TIN)'
NPPES_RELEASE = 'NPPES full replacement monthly file, December 2026 (members dated 2026-12-13)'
ORG_LABEL, ENR_UNIT, ORG_OUT_STREAM = 'provider_entered_in_nppes', 'cms_unit_hospital_enrollment', 'nppes_org_not_in_a_slice'

POS, UNIT = {}, {}
for r in rows(INP['pos'], 'latin-1'):           # the POS file is not UTF-8 (read as the WA line reads it)
    if r['PRVDR_CTGRY_CD'] != '01':
        continue
    if r['PRVDR_CTGRY_SBTYP_CD'] in PSY:
        if r['PRVDR_NUM'] in POS:
            raise core.BuildError('psychiatric CCN repeated on the POS file: ' + r['PRVDR_NUM'])
        POS[r['PRVDR_NUM']] = {k: r[k] for k in POS_KEEP}
    elif r['PGM_TRMNTN_CD'] == '00' and num(r['PSYCH_UNIT_BED_CNT']) > 0:
        UNIT[r['PRVDR_NUM']] = {k: r[k] for k in UNIT_KEEP}
ACTIVE = {c for c, f in POS.items() if f['PGM_TRMNTN_CD'] == '00'}
JURIS = sorted({POS[c]['STATE_CD'] for c in ACTIVE} | {f['STATE_CD'] for f in UNIT.values()})
PRTF = [{k: r[k] for k in PRTF_KEEP} for r in rows(INP['iqies'], 'utf-8') if r['prvdr_type_id'] == '4']
IPF = []
for r in rows(INP['ipf'], 'utf-8-sig'):
    keep = ['Facility ID', 'Facility Name', 'City/Town', 'State', 'ZIP Code', 'County/Parish'] + \
           [k for k in r if (k.startswith(('HBIPS-2 Overall', 'HBIPS-3 Overall', 'SMD ', 'SUB-2', 'SUB-3', 'TOB-3', 'TR-1 ', 'FAPH', 'MedCont', 'IMM-2'))
                             or k in ('Start Date', 'End Date', 'Flu Season Start Date', 'Flu Season End Date')) and not k.startswith('READM')]
    IPF.append({k: r[k] for k in keep})
IPF_KEEP = keep
IPFS = {r['State']: {k: r[k] for k in r if k == 'State' or 'HBIPS-2' in k or 'HBIPS-3' in k} for r in rows(INP['ipfs'], 'utf-8-sig')}
IPFN = [{k: r[k] for k in r if 'HBIPS-2' in k or 'HBIPS-3' in k} for r in rows(INP['ipfn'], 'utf-8-sig')][0]
ENR = [r for r in rows(INP['enr'], 'utf-8-sig') if r['CCN'] in POS]
EID2CCN = {r['ENROLLMENT ID']: r['CCN'] for r in ENR}
ENR_U = [r for r in rows(INP['enr'], 'utf-8-sig') if r['CCN'] in UNIT]   # key v0.7: enrollment rows of the unit hospitals, carried only where a provider-number link points to one
OWN = [r for r in rows(INP['own'], 'utf-8-sig') if r['ENROLLMENT ID'] in EID2CCN and EID2CCN[r['ENROLLMENT ID']] in ACTIVE]
LEIE = collections.defaultdict(list)
for r in rows(INP['leie'], 'utf-8'):
    if r['NPI'].strip('0'):
        LEIE[r['NPI']].append({k: r[k] for k in LEIE_KEEP})
# HCRIS FY2024 (form 2552-10): reports of psychiatric hospital CCNs (any status) and of active unit hospitals, read as the WA line reads them
HC_PS, HC_UN, HC_VAL = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(dict)
with zipfile.ZipFile(INP['hcris']) as _z:
    _nm = {n.split('_')[-1].split('.')[0]: n for n in _z.namelist()}
    for row in csv.reader(io.TextIOWrapper(_z.open(_nm['rpt']), encoding='latin-1')):
        if row[2] in POS:
            HC_PS[row[2]].append((row[0], row))
        elif row[2] in UNIT:
            HC_UN[row[2]].append((row[0], row))
    _want = {rn for v in list(HC_PS.values()) + list(HC_UN.values()) for rn, _ in v}
    for row in csv.reader(io.TextIOWrapper(_z.open(_nm['nmrc']), encoding='latin-1')):
        if row[0] in _want and row[1] == 'A000000' and row[3] == '00700' and row[2] in ('01500', '07300', '04000'):
            HC_VAL[row[0]][row[2]] = row[4]
for _v in list(HC_PS.values()) + list(HC_UN.values()):
    _v.sort(key=lambda x: x[0])
BLOCKED = [n.strip().lower() for n in open(os.path.join(PRIV, 'blocked_names.txt'), encoding='utf-8') if n.strip() and not n.startswith('#')]
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')
qn = lambda t: int(t[1:]) if (t or '')[:1] == 'A' and t[1:].isdigit() else -1
QFAM = {'restraint or seclusion (A0154 to A0214)': lambda t: 154 <= qn(t) <= 214,
        'pharmaceutical services (A0489 to A0509)': lambda t: 489 <= qn(t) <= 509,
        'drug administration (A0405, A0406)': lambda t: t in ('A0405', 'A0406')}
fam_of = lambda t: next((k for k, fn in QFAM.items() if fn(t)), '')

# SAMHSA FindTreatment.gov listings (key v0.4): each jurisdiction's own read. WA: the 2026-12-18 file WA bundles v3 to v15
# sealed (its records equal WA v15's byte for byte); every other state and DC: the 2026-12-20 read, one search per state ID
# of SAMHSA's API guide; Puerto Rico has no state ID in the guide's table and has no read.
SAMHSA = 'Substance Abuse and Mental Health Services Administration (FindTreatment.gov)'
SAM_MAN = json.load(open(os.path.join(INP['samhsa_read'], 'MANIFEST.json')))
SAM_FILES = collections.defaultdict(list)
for _m in SAM_MAN['files']:
    SAM_FILES[_m['state']].append(_m)
SAM_SVC = {'FT': 'Facility Type', 'SET': 'Service Setting', 'TC': 'Type of Care', 'FOP': 'Facility Operation', 'LCA': 'License/Certification/Accreditation'}
S_KEEP = ['locator row (as returned)', 'name1', 'name2', 'street1', 'city', 'state', 'zip'] + list(SAM_SVC.values())
S_LEFT = '(phone, intake, website, coordinates and the other service lists are left out)'
SAM_LABEL = 'self_reported_to_samhsa_not_joined'
RU_STREAM = 'samhsa_findtreatment_listing_another_state'
WA_SAM_URL = 'https://findtreatment.gov/locator/exportsAsJson/v2?sAddr="47.6062,-122.3321"&limitType=0&limitValue=15&sType=mh&pageSize=2000&page=1&sort=0'
_DIRS = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
_ORDW = ('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH '
         'FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH').split()
_ORD = {w: f'{i}{"TH" if 11 <= i % 100 <= 13 else {1: "ST", 2: "ND", 3: "RD"}.get(i % 10, "TH")}' for i, w in enumerate(_ORDW, 1)}

ORG, ORG_LEFT_N, ORG_OUT, ORG_SKIPPED = {}, {}, {}, {}
NUCC = {r['Code']: r for r in rows(INP['nucc'], 'utf-8-sig')}
if any(c not in NUCC for c in ORG_IN + ORG_LEFT):
    raise core.BuildError('a code of key v0.7 is not in the NUCC code set')
nucc_read = lambda c: NUCC[c]['Classification'].strip() + (f" ({NUCC[c]['Specialization'].strip()})" if NUCC[c]['Specialization'].strip() else '')


def read_nppes(juris):
    """One pass over the NPPES main file (key v0.7). A line filter keeps the lines holding the first seven characters of a
    key code, so a record holding such a code in any slot is kept; csv then reads the kept lines. A kept line that is not one
    whole record (an embedded line break, a stray quote) would give a row of the wrong width, and the build stops on it rather
    than drop a record. Fills ORG {jurisdiction: {npi: (fields, primary)}}, ORG_LEFT_N {jurisdiction: Counter of left-out codes
    over providers holding only such codes}, ORG_OUT {npi: (fields, primary)} for a state field that is not a jurisdiction code."""
    z = zipfile.ZipFile(INP['nppes'])
    main = [n for n in z.namelist() if re.fullmatch(r'npidata_pfile_\d+-\d+\.csv', n)]
    if len(main) != 1:
        raise core.BuildError('the NPPES zip holds no single npidata_pfile member')
    main = main[0]
    with z.open(main) as fh:
        header = next(csv.reader(io.TextIOWrapper(fh, encoding='utf-8', newline='')))
    ix = {k: i for i, k in enumerate(header)}
    tc = [ix[f'Healthcare Provider Taxonomy Code_{i}'] for i in range(1, 16)]
    tsw = [ix[f'Healthcare Provider Primary Taxonomy Switch_{i}'] for i in range(1, 16)]
    want, keep_in, keep_left = '|'.join(sorted({c[:7] for c in ORG_IN + ORG_LEFT})), set(ORG_IN), set(ORG_LEFT)
    p1 = subprocess.Popen(['unzip', '-p', INP['nppes'], main], stdout=subprocess.PIPE)
    p2 = subprocess.Popen(['grep', '-E', want], stdin=p1.stdout, stdout=subprocess.PIPE)
    p1.stdout.close()
    js = set(juris); org = collections.defaultdict(dict); left = collections.defaultdict(collections.Counter); out = {}
    inactive = 0; seen = 0
    for r in csv.reader(io.TextIOWrapper(p2.stdout, encoding='utf-8', newline='')):
        if len(r) != len(header):
            raise core.BuildError(f'NPPES: a filtered line is not one whole record ({len(r)} fields, {len(header)} expected)')
        seen += 1
        if r[ix['Entity Type Code']] != '2':
            continue
        held = {r[c] for c in tc if r[c]}
        if not held & (keep_in | keep_left):
            continue
        d_ = (r[ix['NPI Deactivation Date']][6:10] + r[ix['NPI Deactivation Date']][0:2] + r[ix['NPI Deactivation Date']][3:5]) if len(r[ix['NPI Deactivation Date']]) == 10 else ''
        a_ = (r[ix['NPI Reactivation Date']][6:10] + r[ix['NPI Reactivation Date']][0:2] + r[ix['NPI Reactivation Date']][3:5]) if len(r[ix['NPI Reactivation Date']]) == 10 else ''
        if d_ and not (a_ and a_ >= d_):
            inactive += 1
            continue
        st_ = r[ix['Provider Business Practice Location Address State Name']]
        if held & keep_in:
            npi = r[ix['NPI']]
            if npi in out or any(npi in v for v in org.values()):
                raise core.BuildError('NPI repeated in the NPPES file: ' + npi)
            rec = ({k: r[ix[k]] for k in ORG_KEEP}, any(r[c] in keep_in and r[w] == 'Y' for c, w in zip(tc, tsw)))
            if st_ in js:
                org[st_][npi] = rec
            else:
                out[npi] = rec
        elif st_ in js:
            left[st_].update(held & keep_left)
    if p2.wait() != 0 or p1.wait() != 0:
        raise core.BuildError('NPPES: the unzip or line filter step failed')
    ORG.update({st_: dict(org.get(st_, {})) for st_ in juris}); ORG_LEFT_N.update({st_: left.get(st_, collections.Counter()) for st_ in juris}); ORG_OUT.update(out)
    ORG_SKIPPED.update({'filtered_lines': seen, 'inactive_in_scope_or_left_out': inactive})


def _awords(s):
    return re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper()).split()


def addr_key(line, city):
    # the pharmacy lane's street address key (build_prescriber_lane_v2.py), as WA bundle v15 computes it:
    # house number | first street word that is not a direction, ordinal words as numbers | city words, MT read as MOUNT
    t_ = _awords(line)
    h_ = next((i for i, w in enumerate(t_) if w.isdigit()), None)
    if h_ is None:
        return None
    c_ = next((_ORD.get(w, w) for w in t_[h_ + 1:] if w not in _DIRS), None)
    if c_ is None:
        return None
    return '|'.join((t_[h_], c_, ' '.join('MOUNT' if w == 'MT' else w for w in _awords(city))))


ROSTER_KEY = {c: addr_key(f['ST_ADR'], f['CITY_NAME']) for c, f in [(c, POS[c]) for c in sorted(ACTIVE)] + sorted(UNIT.items())}


def sam_fields(x, searched=None):
    f = {'state searched': searched} if searched else {}
    f.update({'locator row (as returned)': x['_irow'], 'name1': x['name1'], 'name2': x['name2'] or '', 'street1': x['street1'], 'city': x['city'], 'state': x['state'], 'zip': x['zip']})
    for code, label in SAM_SVC.items():
        f[label] = '; '.join(t.strip() for s_ in x['services'] if s_['f2'] == code for t in s_['f3'].split(';') if t.strip())
    return f


def sam_entity(x):
    return f"samhsa: {x['name1']} | {x['name2'] or ''} | {x['street1']} | {x['city']}"   # as WA v15 sealed it (a missing street prints as None)


def sam_sources(st):
    """One entry per read file of the jurisdiction: (doc key, path, url, document release, read date, record release, state ID, sha256); [] when not read."""
    if st == 'WA':
        return [('samhsa', INP['samhsa_wa'], WA_SAM_URL, 'API read 2026-12-18 (Washington, state ID 15; mental health facilities)', '2026-12-18', 'read 2026-12-18', 15, INP['samhsa_wa_sha256'])]
    ms = SAM_FILES.get(st, [])
    return [('samhsa' if len(ms) == 1 else f'samhsa{i + 1}', os.path.join(INP['samhsa_read'], m['file']), m['url'],
             f"API read 2026-12-20 ({NAMES[st]}, state ID {m['state_id']}; mental health facilities)", '2026-12-20', 'read 2026-12-20', m['state_id'], m['sha256'])
            for i, m in enumerate(ms)]


@functools.lru_cache(maxsize=None)
def sam_state(st):
    """The jurisdiction's read: sources, its own listings [(source, row)], rows listing another state [(source, row)], and the
    address pairs {listing index: [roster CCNs whose POS street address key equals the listing's]}, with the count of listings without a key."""
    srcs = sam_sources(st)
    own, other = [], []
    for s_ in srcs:
        for x in json.load(open(s_[1], encoding='utf-8'))['rows']:
            (own if x['state'] == st else other).append((s_, x))
    rk = collections.defaultdict(list)
    for c, k in ROSTER_KEY.items():
        if k and (POS[c]['STATE_CD'] if c in POS else UNIT[c]['STATE_CD']) == st:
            rk[k].append(c)
    pairs, nokey = {}, 0
    for i, (s_, x) in enumerate(own):
        k = addr_key(x['street1'], x['city'])
        if k is None:
            nokey += 1
        elif rk.get(k):
            pairs[i] = sorted(rk[k])
    return srcs, own, other, pairs, nokey


def read_qcor(path, ccns):
    """Stream the QCOR sheet once; keep rows at the given CCNs. Row number counts data rows from 1 (header not counted)."""
    NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    z = zipfile.ZipFile(path)
    ss = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for ev, el in iterparse(z.open('xl/sharedStrings.xml')):
            if el.tag == NS + 'si':
                ss.append(''.join(t.text or '' for t in el.iter(NS + 't'))); el.clear()
    def col(ref):
        n = 0
        for ch in re.match(r'[A-Z]+', ref).group(0):
            n = n * 26 + ord(ch) - 64
        return n - 1
    header, out, seen = None, collections.defaultdict(list), 0
    for ev, el in iterparse(z.open('xl/worksheets/sheet1.xml')):
        if el.tag != NS + 'row':
            continue
        vals = {}
        for c in el.findall(NS + 'c'):
            t = c.get('t'); v = None
            if t == 'inlineStr':
                v = ''.join(x.text or '' for x in c.iter(NS + 't'))
            else:
                ve = c.find(NS + 'v')
                if ve is not None:
                    v = ss[int(ve.text)] if t == 's' else ve.text
            vals[col(c.get('r'))] = v
        el.clear()
        row = [vals.get(i) for i in range(max(vals) + 1)] if vals else []
        if header is None:
            header = row; ci = header.index('CCN'); continue
        seen += 1
        c = str(row[ci] or '') if ci < len(row) else ''
        if c in ccns:
            d = dict(zip(header, row + [None] * (len(header) - len(row))))
            d = {k: ('' if v is None else str(v)) for k, v in d.items()}
            d['_row'] = seen
            out[c].append(d)
    return out


def read_partd(path, juris):
    by = collections.defaultdict(list)
    with open(path, encoding='utf-8', newline='') as fh:
        rr = csv.reader(fh); h = next(rr); ix = [h.index(k) for k in PD_KEEP]; si = h.index('Prscrbr_State_Abrvtn')
        for r in rr:
            by[r[si]].append(tuple(r[i] for i in ix))
    return by


def docs(b, forms=True):
    D = b.doc
    D('pos', INP['pos'], 'cms_release_file', CMS,
      'https://data.cms.gov/sites/default/files/2026-10/e5a8afbb-a1f4-4d3b-bdb9-3968e194da0e/Hospital_and_other.DATA.Q3_2026.csv', 'POS Q3 2026 (file modified 2026-10-14)', '2026-12-18')
    D('iqies', INP['iqies'], 'cms_release_file', CMS,
      'https://data.cms.gov/sites/default/files/2026-10/d7e32873-6bf0-4719-9048-376972900d5c/POS_iQIES.DATA.Q3_2026.csv', 'POS iQIES Q3 2026 (processing date 10/01/2026)', '2026-12-18')
    D('layout', INP['layout'], 'cms_record_layout_pdf', CMS,
      'https://data.cms.gov/sites/default/files/2023-07/0ca58d5d-7914-4532-b22d-41741d3e6151/P.QWB.POSQ.OTHER.LAYOUT.MAR23.pdf', 'POS record layout dated 04/02/2023', '2026-12-18')
    D('enr', INP['enr'], 'cms_release_file', CMS,
      'https://data.cms.gov/sites/default/files/2026-11/68a679e0-ec3c-4c6f-98cf-566084547755/Hospital_Enrollments_2026.11.12.csv', 'Hospital enrollments 2026-11-12', '2026-12-18')
    D('own', INP['own'], 'cms_release_file', CMS,
      'https://data.cms.gov/sites/default/files/2026-11/937b8468-6c43-423e-bdd0-853e3e969020/Hospital_Owners_2026.11.12.csv', 'Hospital all owners 2026-11-12', '2026-12-18')
    D('ipf', INP['ipf'], 'cms_release_file', CMS,
      'https://data.cms.gov/provider-data/sites/default/files/resources/e56cdbea2d002358610ebdb957cb35de_1792599830/IPFQR_QualityMeasures_Facility.csv', 'Provider Data Catalog q9vs-r7wp, modified 2026-10-19', '2026-12-18')
    D('ipfs', INP['ipfs'], 'cms_release_file', CMS,
      'https://data.cms.gov/provider-data/sites/default/files/resources/aaf5b6168e889e217580d86b5c443c6d_1792599842/IPFQR_QualityMeasures_State.csv', 'Provider Data Catalog dc76-gh7x, modified 2026-10-19', '2026-12-18')
    D('ipfn', INP['ipfn'], 'cms_release_file', CMS,
      'https://data.cms.gov/provider-data/sites/default/files/resources/463e16600bec8c0aeb75ebfaef253ab7_1792599837/IPFQR_QualityMeasures_National.csv', 'Provider Data Catalog s5xg-sys6, modified 2026-10-19', '2026-12-18')
    D('qcor', INP['qcorx'], 'cms_release_file', CMS, 'https://qcor.cms.gov/downloadHospital2567',
      'QCOR hospital CMS-2567 file, 2010 to 2026 YTD (served 2026-12-18; Content-Length 249,545,899)', '2026-12-18')
    D('partd', INP['partd'], 'cms_release_file', CMS,
      'https://data.cms.gov/sites/default/files/2026-08/373e45e5-33ec-452c-9302-a4bdbc203459/mup_dpr_ry26_p04_v20_dy24_npi.csv', PD_RELEASE, '2026-12-18')
    D('partdmeth', INP['partdmeth'], 'cms_methodology_pdf', CMS, 'https://data.cms.gov/resources/medicare-part-d-prescribers-methodology',
      'Medicare Part D Prescribers datasets, methodological overview, April 2026', '2026-12-18')
    D('leie', INP['leie'], 'oig_release_file', 'HHS Office of Inspector General', 'https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv', LEIE_RELEASE, '2026-12-18')
    D('hcris', INP['hcris'], 'cms_release_file', CMS, 'https://downloads.cms.gov/FILES/HCRIS/HOSP10FY2024.ZIP',
      'HCRIS hospital cost reports, form 2552-10, fiscal year 2024 file (members dated 2026-10-02)', '2026-12-18')
    if forms:
        D('form2552', INP['form2552'], 'cms_manual_pdf', CMS, 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240f.pdf)',
          'Provider Reimbursement Manual Part 2, chapter 40, Rev. 25: form CMS-2552-10 (02-2026)', '2026-12-18')
        D('instr2552', INP['instr2552'], 'cms_manual_pdf', CMS, 'https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/p152_40.zip (member R25P240i.pdf)',
          'Provider Reimbursement Manual Part 2, chapter 40, Rev. 25: instructions', '2026-12-18')
    D('nppes', INP['nppes'], 'cms_release_file', CMS, 'https://download.cms.gov/nppes/NPPES_Data_Dissemination_December_2026_V2.zip', NPPES_RELEASE, '2026-12-18')
    D('nucc', INP['nucc'], 'code_set_csv', 'National Uniform Claim Committee', 'https://www.nucc.org/images/stories/CSV/nucc_taxonomy_261.csv',
      'Health Care Provider Taxonomy code set, version 26.1', '2026-12-20', expect_sha='0615cce1dac2fae75e8a0497657fd3ad81f9505c829fb6129a6551583f4fe0fb')


def quotes(b, forms=True):
    lay = pdf_pages(b.doc_paths['layout'])
    C = {}
    C['sub'] = b.quote('layout', 'PDF page 1 (hospital category 01, PRVDR_CTGRY_SBTYP_CD)', "04=Psychiatric 05=Rehabilitation", 'code_meaning', lay[0], PRULE)
    C['sub2'] = b.quote('layout', 'PDF page 1 (hospital category 01, PRVDR_CTGRY_SBTYP_CD)', "24=Medicaid Only Children's Psychiatric 25=Medicaid Only Psychiatric Hospitals", 'code_meaning', lay[0], PRULE)
    C['term'] = b.quote('layout', 'PDF page 28 (hospital category 01, PGM_TRMNTN_CD)', '00=ACTIVE PROVIDER 01=VOLUNTARY-MERGER, CLOSURE', 'code_meaning', lay[27], PRULE)
    C['term05'] = b.quote('layout', 'PDF page 28 (hospital category 01, PGM_TRMNTN_CD)', '05=INVOLUNTARY-FAILURE TO MEET HEALTH/SAFETY REQ 06=INVOLUNTARY-FAILURE TO MEET AGREEMENT', 'code_meaning', lay[27], PRULE)
    C['psyunit'] = b.quote('layout', 'PDF page 41 (hospital category 01, PSYCH_UNIT_BED_CNT)',
                           'Description: Number of beds in a Prospective Payment System (PPS) -exempt psychiatric unit of a hospital. SAS Name: PSYCH_UNIT_BED_CNT', 'code_meaning', lay[40], PRULE)
    mth = pdf_pages(b.doc_paths['partdmeth'])
    def mquote(text):
        pg = [i for i, t_ in enumerate(mth) if norm(text) in t_]
        if len(pg) != 1:
            raise core.BuildError('methodology quote not on exactly one page: ' + text[:60])
        return b.quote('partdmeth', f'Part D Prescribers methodological overview, PDF page {pg[0] + 1}', text, 'cms_guidance', mth[pg[0]], PRULE)
    C['pdpde'] = mquote('with information on prescription drug events (PDEs) incurred by Medicare beneficiaries with a Part D prescription drug plan.')
    C['pdsup'] = mquote('are suppressed if the value is between 1 and 10')
    if forms:   # the same four quotes WA bundle v14 carries (key v0.3 template.quotes_must_carry)
        frm = ' '.join(pdf_pages(b.doc_paths['form2552'])); ins = ' '.join(pdf_pages(b.doc_paths['instr2552']))
        C['hc15'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 15', '15 01500 Pharmacy', 'code_meaning', frm, PRULE)
        C['hc73'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 73', '73 07300 Drugs Charged to Patients', 'code_meaning', frm, PRULE)
        C['hccol7'] = b.quote('instr2552', 'section 4013, Worksheet A, column 7', 'Column 7--Adjust the amounts in column 5 by the amounts in column 6 (increase or decrease), and extend the net balances to column 7.', 'code_meaning', ins, PRULE)
        C['hc40'] = b.quote('form2552', 'Worksheet A (form CMS-2552-10, section 4090), line 40', '40 04000 Subprovider - IPF', 'code_meaning', frm, PRULE)
    return C


def gaps(b, st, types, missing=()):
    nm = NAMES[st]; G = {}
    G['state_licensing'] = b.gap('source_not_federal', f'Psychiatric places in {nm} licensed only by the state (evaluation and treatment centers, crisis stabilization units, residential treatment and other state-licensed settings) are not in the federal files',
                                 'the federal files list only Medicare-certified hospitals and federally listed residential treatment facilities', ['a full count of psychiatric places in ' + nm],
                                 f'{nm} health or behavioral health licensing agency')
    G['pa_reports'] = b.gap('source_not_read', f"Reports of {nm}'s protection and advocacy system on psychiatric facilities (the federally funded agency under 42 U.S.C. 10805) are not read for this slice",
                            'their investigation reports name conditions that the CMS files do not carry', ['investigation findings beside the CMS citations'],
                            f'the {nm} protection and advocacy agency')
    G['court_competency'] = b.gap('source_not_federal', f'Waits for court-ordered competency evaluation and restoration services for people held in jail in {nm}: no federal file carries them',
                                  'people held in jail awaiting competency services sit outside every hospital list', ['jail waits beside the hospital beds'],
                                  f'{nm} court and state hospital system reports (in Washington, the reports under the Trueblood court order)')
    if sam_sources(st):
        G['samhsaid'] = b.gap('identifier_not_held', f'SAMHSA FindTreatment listings for {nm} are self-reported by each facility and carry no facility ID (no CCN or state license number), so no listing is joined to a hospital',
                              'the directory is self-reported to SAMHSA; a shared name or street address is a shared detail, not identity', ['any join of a listing to a CMS hospital row'],
                              'a facility ID published with the directory (SAMHSA publishes none)')
    else:
        G['samhsanoread'] = b.gap('source_not_read', f"SAMHSA FindTreatment listings for {nm}: the FindTreatment API guide's state table gives no state ID for {nm}, so the directory was not read for this slice; the count of its listings is unknown, not zero",
                                  'the reads of this template search by the state ID of that table', [f'self-reported places in {nm} beside the CMS lists'], 'findtreatment.gov (a search by place, not by state ID)')
    G['unit_owners'] = b.gap('scope_limit', 'Owner rows for the general hospitals with psychiatric unit beds: the CMS owner file lists them, but they are not carried in this version',
                             'the owner rows of a general hospital describe the whole hospital, not its psychiatric unit', ['owners beside the unit hospitals'], 'CMS hospital owners file')
    G['bridge'] = b.gap('scope_limit', 'Links between owner-file individuals and prescribers by official ID (owner PAC ID to NPI through the Medicare provider enrollment file): the pharmacy lane owns that bridge, and it is not in this slice',
                        'a shared name is not a shared person; only an official ID links the two', ['owner-to-prescriber links'], 'pharmacy lane owner-id-bridge release')
    G['unitmoney'] = b.gap('scope_limit', f"Amounts in the {nm} general hospitals' cost reports cover the whole hospital, not the psychiatric unit alone: the unit's share is not split out on lines 15 and 73",
                           'form CMS-2552-10 reports lines 15 and 73 for the whole hospital; only line 40 (Subprovider - IPF) is the psychiatric unit\'s own cost center, and not every hospital fills it',
                           ['drug spending of a psychiatric unit alone'], 'not published by unit')
    if missing:
        G['moneymiss'] = b.gap('not_in_file', f"Roster hospitals in {nm} with no FY2024 hospital cost report in the CMS file: {', '.join(missing)}; their amounts are unknown, not zero",
                               'the HCRIS FY2024 file holds no report under these CCNs', ['money spine rows for these hospitals'], 'a later HCRIS release or the hospital')
    G['partd'] = b.gap('scope_limit', 'Medicare Part D prescriber records cover Part D claims only: prescriptions paid by Medicaid, private plans or cash, and prescribers with no 2024 Part D claims, are not in them',
                       'the CMS file is built from Part D prescription drug events', ['all prescribing by these prescribers'], 'Medicaid and commercial claims are not public by prescriber')
    G['unitwhole'] = b.gap('scope_limit', 'QCOR citations at general hospitals with psychiatric unit beds are counted over the whole hospital: the file does not say which ward a citation concerns',
                           'the QCOR file carries one CCN per hospital', ['unit-level citation counts'], 'the CMS-2567 documents themselves')
    G['ipf'] = b.gap('scope_limit', 'CMS psychiatric quality figures are reported by each facility and published by CMS (label facility_self_reported_unverified); nothing in the files verifies them, chemical restraint and the number of psychiatric drugs per patient are not measured, and ward drugs are paid inside the daily rate',
                     'the quality program counts physical restraint and seclusion hours only', ['a check of the reported hours; any count of chemical restraint'], 'CMS IPF quality reporting program')
    G['excltype'] = b.gap('document_not_read', 'What each LEIE exclusion type code means (' + (', '.join(types) or 'none on these rows') + '): the exclusion type code is printed as the list gives it; this slice does not quote the law that defines it',
                          'a code meaning must come from the law text', ['plain words for each exclusion type'], 'Social Security Act section 1128 and 1156')
    G['rxafter'] = b.gap('scope_limit', "Whether any 2024 Part D claim of a listed prescriber is dated later than the prescriber's exclusion date: the Part D file gives one yearly total per prescriber, so no claim can be set against an exclusion date",
                         'the CMS file carries no claim dates', ['any statement about prescribing and exclusion dates'], 'claim-level Part D data (not public)')
    G['pastexcl'] = b.gap('scope_limit', 'Past exclusions that were later reinstated are not shown: this slice reads the current list only',
                          'the LEIE current file drops people once reinstated', ['earlier exclusions of these prescribers'], 'HHS OIG reinstatement lists')
    G['nppescode'] = b.gap('not_in_file', "Whether the state licensed each organization for the mental health care its NPPES code names: the NPPES file carries the codes the "
                           'organization entered, not a state license check',
                           'N46 counts organizations by the codes they entered in NPPES', ['whether an organization holding a mental health code is licensed by the state for that care'],
                           f"{nm}'s licensing lists (in Washington, the Department of Health's behavioral health agency licenses)")
    G['findings'] = b.gap('scope_limit', 'Finding definitions of the WA line (hospitals terminated for health and safety, hospitals without a psychiatric quality row, deemed hospitals whose surveys are not disclosable) are not run in this version of the federal slices',
                          'each definition will be keyed before it runs here', ['findings for this jurisdiction'], 'the next version of this template, key first')
    # 0.7.0 (key v0.10): the residential care settings a state contracts with for behavior support (WA bundle v18's layer) are a state source
    if st == 'WA':
        G['residential_support'] = b.gap('source_not_federal', 'Residential care settings in Washington that DSHS lists with a behavior support contract or as an enhanced services '
                                         'facility are not in the federal files and are not carried in this slice; the Washington mental health bundle carries them',
                                         'no federal file lists the residential care settings a state contracts with for behavior support',
                                         ['those settings beside the hospitals in this slice'],
                                         'DSHS adult family home, assisted living and enhanced services facility lookups (carried in the Washington mental health bundle)')
    else:
        G['residential_support'] = b.gap('source_not_federal', f'Residential care settings in {nm} that the state contracts with for behavior support, or lists as enhanced services '
                                         'settings, are not in the federal files and are not read for this slice',
                                         'no federal file lists the residential care settings a state contracts with for behavior support; in Washington, DSHS lists adult family homes '
                                         'and assisted living facilities with an expanded community services contract, and enhanced services facilities',
                                         [f'a count of residential care settings under behavior support contracts in {nm}'],
                                         f'{nm} Medicaid long-term care or behavioral health agency')
    # 0.8.0 (key v0.11): the view's two prescriber cells need official-ID links this template does not build
    links_item = (f"Official-ID links between prescribers and the hospitals in {nm} (a CMS reassignment row tying a prescriber's NPI to the organization that "
                  "holds a hospital's enrollment) are not built in this version of the federal slices, so the two prescriber cells of the hospital-by-hospital "
                  'view are blank, never zero')
    if st == 'WA':
        links_item += "; the Washington mental health bundle builds them for Washington's psychiatric hospitals"
    G['links'] = b.gap('scope_limit', links_item, CV_LINKS_WHY, ['prescribers linked to each hospital by official ID', 'linked prescribers on the federal exclusion list, hospital by hospital'], CV_LINKS_WHERE)
    return G


# ── key v0.5: the plain-language synopsis (report/00-synopsis.md) ──
pl = lambda k, one, many: one if k == 1 else many
nf = lambda v: f'{v:,}' if isinstance(v, int) else str(v)
SYN_BAN = re.compile(r'\b(score[sd]?|scoring|rank(s|ed|ing|ings)?|rating[s]?|rated|stars?|worst|best|top|highest|lowest|leading|grade[sd]?|risk[sy]?|dangerous|confidence)\b', re.I)
SYN_INTRO = ('_A plain-language summary of this sealed record. Every line carries its codes, and the readable editions print it without them. '
             'Nothing here is graded, and nothing is put in order by its count._')


def _td(tvals, *ids):
    """Citation codes of the documents behind the named totals, in first-seen order."""
    out = []
    for i in ids:
        for d in tvals[i]['doc_ids']:
            if d not in out:
                out.append(d)
    return ' '.join(f'[D:{S(d)}]' for d in out)


def _syn_check(lines, ban_numbers, where):
    for l_ in lines:
        t_ = re.sub(r'\[(?:Q|R|L|F|D|G|C):[^\]]+\]', ' ', l_)
        if l_.startswith('- ') and SYN_BAN.search(t_):
            raise core.BuildError(f'{where}: synopsis word not allowed: {SYN_BAN.search(t_).group(0)} in {l_[:80]}')
        for n_ in ban_numbers:
            if re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?![\d]|,\d)', t_):
                raise core.BuildError(f'{where}: synopsis shows a sum of populations that are never added together ({n_})')
    return lines


def synopsis_slice(b, st, key_rec, GP, tvals, read):
    nm = NAMES[st]
    V = lambda i: tvals[i]['value']
    TD = lambda *ids: _td(tvals, *ids)
    GI = lambda k: f"[G:{S(GP[k])}]"
    DI = lambda k: f"[D:{S(b.doc_by_key[k])}]"
    N01, N02, N03, N04, N05, N07, N08, N09, N10 = (V(k) for k in ('N01', 'N02', 'N03', 'N04', 'N05', 'N07', 'N08', 'N09', 'N10'))
    N12, N13, N15, N16, N17, N33, N34, N35, N36 = (V(k) for k in ('N12', 'N13', 'N15', 'N16', 'N17', 'N33', 'N34', 'N35', 'N36'))
    N41 = V('N41') if read else None
    N42 = V('N42') if read else None
    N46, N47 = V('N46'), V('N47')   # key v0.7
    hosp = lambda k: pl(k, 'hospital', 'hospitals')
    nd = len(b.documents)
    L = [f'# {nm} mental health facilities: what public records show', '', SYN_INTRO, '', '## Scope', '',
         f"- This record covers the {N04[2]} {nm} {hosp(N04[2])} with Medicare-certified psychiatric beds: {N04[0]} psychiatric {hosp(N04[0])} and "
         f"{N04[1]} general or critical access {hosp(N04[1])} with a psychiatric unit. {TD('N04')}",
         f"- Beside them it carries {nf(N16[0])} {nm} {pl(N16[0], 'prescriber', 'prescribers')} with Medicare Part D claims in 2024, "
         + (f"{nf(N41[0])} self-reported {pl(N41[0], 'listing', 'listings')} from SAMHSA's treatment directory "
            if read else "no SAMHSA treatment directory listings (the directory was not read here, so their count is unknown, not zero) ")
         + f"and {nf(N46[0])} organization provider {pl(N46[0], 'number', 'numbers')} that {pl(N46[0], 'holds', 'hold')} a mental health code in the national provider registry (NPPES). "
         + f"Hospitals, prescribers, listings and provider numbers are separate populations, never added together. {TD('N16')} "
         + (TD('N41') if read else f"[G:{S(GP['samhsanoread'])}]") + f" {TD('N46')}",
         '', '## Sources', '',
         f"- {nd} source {pl(nd, 'document', 'documents')}, each held with its fingerprint: CMS's provider of services files, its psychiatric quality files, the QCOR inspection "
         "file, hospital enrollment and owner files, Medicare Part D prescriber records for 2024, the federal exclusion list (HHS OIG), the fiscal year 2024 hospital "
         "cost reports and the national provider registry (NPPES) with the provider code set it uses (NUCC)" + (", with SAMHSA's FindTreatment directory" if read else '')
         + f". {DI('pos')} {DI('qcor')} {DI('partd')} {DI('leie')} {DI('hcris')} {DI('nppes')} {DI('nucc')}",
         '', '## Method', '',
         f"- Records are joined only by official IDs: the CMS hospital number (CCN), the prescriber number (NPI) and the owner ID CMS assigns. {DI('pos')} {DI('partd')} {DI('own')}",
         f"- Quality figures" + (" and directory listings are" if read else " are") + f" self-reported by each facility, and nothing in these files verifies them. {GI('ipf')}"
         + (f" {GI('samhsaid')}" if read else ''),
         f"- A match that rests on only a name or an address is a shared detail, not identity: it is kept to the admin edition and counted nowhere. {GI('bridge')}",
         f"- Anything a file does not hold stays missing: it is named as a gap and never counted as zero. {GI('partd')}",
         f"- Patients, families and the people who reported concerns are never named; owners and prescribers are named as CMS publishes them. {DI('own')} {DI('partd')}",
         '', '## At a glance: the core numbers', '',
         f"- {N04[2]} {hosp(N04[2])} with psychiatric beds: {N04[0]} psychiatric {hosp(N04[0])} with {nf(N02)} {pl(N02, 'bed', 'beds')}, and {N04[1]} general "
         f"{hosp(N04[1])} with {nf(N03[1])} psychiatric unit {pl(N03[1], 'bed', 'beds')}. {TD('N04', 'N02', 'N03')}",
         f"- {nf(N08[2])} {pl(N08[2], 'citation', 'citations')} in federal inspection reports at {N08[3]} of the {N01[0]} psychiatric hospital "
         f"{pl(N01[0], 'number', 'numbers')} of every status: {nf(N09[0])} for restraint or seclusion, {nf(N09[2])} for pharmaceutical services and {nf(N09[4])} "
         f"for drug administration. {TD('N08', 'N09')}",
         f"- {N17[1]} of the {nf(N16[0])} prescribers {pl(N17[1], 'is', 'are')} on the current federal exclusion list, matched by NPI only. {TD('N17')}",
         f"- Owner files name {N13[1]} {pl(N13[1], 'person', 'people')} and {N12[2]} {pl(N12[2], 'organization', 'organizations')} among the owners of the active "
         f"psychiatric hospitals. {TD('N13', 'N12')}",
         f"- {N36[1]} of the {N36[2]} {hosp(N36[2])} {pl(N36[1], 'has', 'have')} a fiscal year 2024 cost report in the money spine. {TD('N36')}"]
    if N03[0]:
        L += [f"- {nf(N10[1])} {pl(N10[1], 'citation', 'citations')} at the {N10[0]} general {hosp(N10[0])} with psychiatric units, counted over the whole hospital, "
              f"not the unit alone. {TD('N10')} {GI('unitwhole')}",
              f"- {N07[1]} of the {N03[0]} general {hosp(N03[0])} with psychiatric units {pl(N07[1], 'has', 'have')} no row in CMS's psychiatric quality file; "
              f"the files do not say why. {TD('N07')}"]
    L += ['', '## 1. Hospitals and their inspections', '',
          f"- CMS's provider file lists {N01[0]} {nm} psychiatric hospital {pl(N01[0], 'number', 'numbers')} of every status, {N01[1]} active. {TD('N01')}",
          f"- The federal list of psychiatric residential treatment facilities holds {N05[0]} {pl(N05[0], 'row', 'rows')} for {nm}, {N05[1]} active. {TD('N05')}",
          f"- {nf(N08[4])} of the citations were condition-level, meaning a whole Medicare condition of participation was cited, across {nf(N08[5])} survey "
          f"{pl(N08[5], 'event', 'events')} (inspection visits). {TD('N08')}",
          '', '## 2. Owners', '',
          f"- For the active psychiatric hospitals, CMS's owner file lists {N12[2]} {pl(N12[2], 'organization', 'organizations')} in a controlling role and "
          f"{N13[0]} individual owner {pl(N13[0], 'record', 'records')} for {N13[1]} {pl(N13[1], 'person', 'people')}, named as CMS lists them, without street address. "
          f"{TD('N12', 'N13')}",
          f"- The ownership spine holds {nf(N15[0])} {pl(N15[0], 'row', 'rows')} for {nf(N15[1])} {pl(N15[1], 'owner ID', 'owner IDs')}, joined by owner ID only. "
          f"{TD('N15')} {GI('unit_owners')}",
          '', '## 3. Prescribers', '',
          f"- {nf(N16[0])} {nm} {pl(N16[0], 'prescriber', 'prescribers')} had Medicare Part D claims in 2024, each carried as CMS publishes the row. Where CMS shows a "
          f"count of 1 to 10 as blank, it stays blank: the opioid claim count is shown for {nf(N16[1])} and blank for {nf(N16[2])}. {TD('N16')}"]
    if N17[1]:
        dates = f"an exclusion date of {N17[2]}" if N17[2] == N17[3] else f"exclusion dates from {N17[2]} to {N17[3]}"
        L.append(f"- {N17[1]} of them {pl(N17[1], 'is', 'are')} on the current federal exclusion list (HHS OIG), matched by NPI only, with {dates}. A yearly Part D "
                 f"total cannot show whether any claim came after an exclusion date. {TD('N17')} {GI('rxafter')}")
    else:
        L.append(f"- None is on the current federal exclusion list (HHS OIG), matched by NPI only. {TD('N17')}")
    L += [f"- Prescriptions paid by Medicaid, private plans or cash are not in these records. {GI('partd')}",
          '', '## 4. Money', '']
    if N33[0]:
        L.append(f"- {nf(N33[0])} fiscal year 2024 cost {pl(N33[0], 'report was', 'reports were')} filed under {nm}'s psychiatric hospital numbers: "
                 f"{nf(N34[0])} {pl(N34[0], 'shows', 'show')} a pharmacy amount and {nf(N34[1])} a drugs-charged-to-patients amount; a blank line is unknown, "
                 f"not zero. {TD('N33', 'N34')}")
    else:
        L.append(f"- {nm}'s psychiatric hospital numbers have no fiscal year 2024 cost report in the CMS file. {TD('N33')}")
    if N03[0]:
        # 0.5.2 (key v0.6): H of the U hospitals filed R reports; 0.5.1 put the roster N35[2] where the hospitals with a report N35[1] belong
        L.append(f"- {nf(N35[1])} of the {nf(N35[2])} general {hosp(N35[2])} with psychiatric units filed {nf(N35[0])} fiscal year 2024 cost "
                 f"{pl(N35[0], 'report', 'reports')}{' between them' if N35[1] > 1 else ''}; their amounts cover the "
                 f"whole hospital, not the psychiatric unit alone. {TD('N35')} {GI('unitmoney')}")
    else:
        L.append(f"- No general hospital with psychiatric unit beds is on the roster, so no whole-hospital report is carried. {TD('N35')} {GI('unitmoney')}")
    L += ['', '## 5. Beyond the hospitals', '']
    if read:
        L.append(f"- SAMHSA's treatment directory lists {nf(N41[0])} {pl(N41[0], 'listing', 'listings')} for {nm}, self-reported by each facility with no facility ID, "
                 f"so none is joined to a hospital; they are their own population. {TD('N41')} {GI('samhsaid')}")
        L.append(f"- {N42[1]} {pl(N42[1], 'listing shares', 'listings share')} a street address with a roster hospital; that is a shared detail, not identity, kept "
                 f"to the admin edition. {TD('N42')}")
    else:
        L.append(f"- SAMHSA's treatment directory was not read for {nm}: its API guide gives no state ID for {nm}, so the count of listings is unknown, not zero. "
                 f"{GI('samhsanoread')}")
    L.append(f"- {nf(N46[0])} organization provider {pl(N46[0], 'number', 'numbers')} in {nm} {pl(N46[0], 'holds', 'hold')} a mental health code "
             f"{pl(N46[0], 'it', 'they')} entered in the national provider registry. {N47[2]} of the {N04[2]} {hosp(N04[2])} {pl(N47[2], 'is', 'are')} tied to one of them "
             f"by a CMS enrollment row that carries both numbers. {TD('N46', 'N47')} {GI('nppescode')}")
    L += [f"- Places in {nm} licensed only by the state, such as evaluation and treatment centers and crisis stabilization units, are not in the federal files. "
          f"{GI('state_licensing')}",
          f"- Waits for court-ordered competency services for people held in jail are not in any federal file. {GI('court_competency')}",
          f"- Reports of {nm}'s protection and advocacy system are not read for this slice. {GI('pa_reports')}",
          (f"- Residential care settings that DSHS lists with a behavior support contract or as an enhanced services facility are not in the federal files; the Washington "
           f"mental health bundle carries them. {GI('residential_support')}") if st == 'WA' else
          f"- Residential care settings that {nm} contracts with for behavior support are not in the federal files and are not read for this slice. {GI('residential_support')}",
          '', '## What public files cannot show', '',
          f"- Whether the self-reported quality figures are right: nothing in these files verifies them, and chemical restraint and the number of psychiatric drugs "
          f"per patient are not measured. {GI('ipf')}",
          f"- Which ward a general hospital's citation concerns: the inspection file counts the whole hospital. {GI('unitwhole')}",
          f"- Owners of the general hospitals with psychiatric units: CMS lists them, but this version does not carry them. {GI('unit_owners')}",
          f"- Links between owners and prescribers by official ID: the pharmacy lane holds that bridge. {GI('bridge')}",
          f"- Prescriptions paid by Medicaid, private plans or cash, and prescribers with no 2024 Part D claims. {GI('partd')}",
          f"- Whether any 2024 Part D claim came after a prescriber's exclusion date: the file gives one yearly total per prescriber. {GI('rxafter')}",
          f"- Past exclusions that were later reinstated: only the current list is read. {GI('pastexcl')}",
          f"- What each exclusion type code means in law: the code is printed as the list gives it. {GI('excltype')}",
          f"- Whether the state licensed each organization for the mental health care its provider code names: the code is what the organization entered. {GI('nppescode')}",
          f"- The Washington line's finding definitions are not run in these federal slices yet. {GI('findings')}",
          f"- State licensing lists, court competency waits and protection and advocacy reports: state sources, named for {nm} above. "
          f"{GI('state_licensing')} {GI('court_competency')} {GI('pa_reports')}",
          (f"- Residential care settings under Washington's behavior support contracts: a state source, carried in the Washington mental health bundle, not in this slice. "
           f"{GI('residential_support')}") if st == 'WA' else
          f"- Residential care settings under {nm}'s behavior support contracts: a state source, not read for this slice. {GI('residential_support')}"]
    L.append(f"- Whether a directory listing and a hospital are the same place: SAMHSA publishes no facility ID. {GI('samhsaid')}" if read
             else f"- {nm}'s treatment directory listings: not read, because SAMHSA's guide gives no state ID for it. {GI('samhsanoread')}")
    if 'moneymiss' in GP:
        L.append(f"- Cost report amounts of the roster hospitals with no fiscal year 2024 report: unknown, not zero. {GI('moneymiss')}")
    # 0.8.0 (key v0.11): section 6 and the cannot-show line for the prescriber links
    n04_, n55_ = tvals['N04']['value'], tvals['N55']['value']
    DP = f"[D:{S(b.doc_by_key['pos'])}]"
    s6 = [f'- A hospital-by-hospital table sets 11 kinds of public record side by side for each of the {n04_[2]:,} hospitals on the roster, from beds and '
          f'inspection citations to owners, cost reports and provider numbers, matched only by official IDs. {DP}',
          '- Where this slice does not carry a source, the cell is blank and says why, never zero: ' + ('owners at the general hospitals with psychiatric units, ' if n04_[1] else '')
          + "prescriber links and the state's protection and advocacy reports. " + (GI('unit_owners') + ' ' if n04_[1] else '') + GI('links') + ' ' + GI('pa_reports')]
    if n55_[5]:
        k5 = n55_[5]
        s6.append(f"- {k5} psychiatric {pl(k5, 'hospital', 'hospitals')} on the roster {pl(k5, 'has', 'have')} no bed count on {pl(k5, 'its', 'their')} CMS "
                  f"record; {pl(k5, 'that cell is', 'those cells are')} blank, never zero. {DP}")
    i_ = L.index('## What public files cannot show')
    L[i_:i_] = ['## 6. Hospital by hospital', ''] + s6 + ['']
    L.append(f"- Prescribers linked to each hospital by official ID: these federal slices do not build the links yet. {GI('links')}")
    return _syn_check(L, key_rec['synopsis']['ban_numbers'], st)


def synopsis_rollup(b, KEY, GP, tvr):
    V = lambda i: tvr[i]['value']
    TD = lambda *ids: _td(tvr, *ids)
    GI = lambda k: f"[G:{S(GP[k])}]"
    DI = lambda k: f"[D:{S(b.doc_by_key[k])}]"
    N20, N21, N22, N23, N25, N26, N29, N30, N31 = (V(k) for k in ('N20', 'N21', 'N22', 'N23', 'N25', 'N26', 'N29', 'N30', 'N31'))
    N37, N38, N39, N43, N44, N45 = (V(k) for k in ('N37', 'N38', 'N39', 'N43', 'N44', 'N45'))
    N50, N51 = V('N50'), V('N51')   # key v0.7
    nd = len(b.documents)
    L = ['# United States mental health facilities: what public records show', '', SYN_INTRO, '', '## Scope', '',
         f"- This roll-up covers {nf(N22[0])} hospitals with Medicare-certified psychiatric beds in {N22[1]} jurisdictions (every state, the District of Columbia "
         f"and Puerto Rico), one sealed slice each. {TD('N22')}",
         f"- Beside them the slices carry {nf(N30)} prescribers with Medicare Part D claims in 2024, {nf(N43[0])} self-reported SAMHSA directory listings and {nf(N50[1])} "
         f"organization provider numbers that hold a mental health code in the national provider registry (NPPES). Hospitals, prescribers, listings and provider numbers are "
         f"separate populations, never added together. {TD('N30', 'N43')} {TD('N50')}",
         '', '## Sources', '',
         f"- {nd} source documents, each held with its fingerprint, among them the national provider registry (NPPES) and the provider code set it uses (NUCC), and the "
         f"{N22[1]} slices this roll-up pins by their seals; each slice lists its own sources. {DI('pos')} {DI('partd')} {DI('nppes')} {DI('nucc')}",
         '', '## Method', '',
         f"- Records are joined only by official IDs: the CMS hospital number (CCN) and the prescriber number (NPI). {DI('pos')} {DI('partd')}",
         f"- Quality figures and directory listings are self-reported by each facility, and nothing in these files verifies them. {TD('N24', 'N43')}",
         f"- A match that rests on only a name or an address is a shared detail, not identity: it is kept to the admin edition and counted nowhere. {TD('N44')}",
         f"- Anything a file does not hold stays missing: it is named as a gap and never counted as zero. {GI('samhsa_pr')}",
         f"- Patients, families and the people who reported concerns are never named; prescribers are named as CMS publishes them. {DI('partd')}",
         '', '## At a glance: the core numbers', '',
         f"- {nf(N22[0])} hospitals with psychiatric beds: {nf(N20[1])} psychiatric hospitals and {nf(N21[0])} general hospitals with {nf(N21[1])} psychiatric "
         f"unit beds. {TD('N22', 'N20', 'N21')}",
         f"- {N29[1]} of the {nf(N26[1])} prescribers with Part D claims in 2024 are on the current federal exclusion list, matched by NPI only. {TD('N29', 'N26')}",
         f"- {nf(N39[1])} of the {nf(N39[2])} hospitals have a fiscal year 2024 cost report in the money spine. {TD('N39')}",
         f"- {nf(N43[0])} listings in SAMHSA's treatment directory were read in {N43[2]} jurisdictions, each kept as its own population in its slice. {TD('N43')}",
         '', '## 1. Hospitals and their inspections', '',
         f"- CMS's provider file lists {nf(N20[0])} psychiatric hospital numbers of every status, {nf(N20[1])} active, in {N20[2]} jurisdictions. {TD('N20')}",
         f"- The federal list of psychiatric residential treatment facilities holds {nf(N23[0])} rows, {nf(N23[1])} active in {N23[2]} states. {TD('N23')}",
         f"- The inspection file holds {nf(N25)} rows at these hospitals; each slice counts its own citations. {TD('N25')}",
         '', '## 2. Prescribers', '',
         f"- CMS's Part D file for 2024 lists {nf(N26[0])} prescribers: {nf(N30)} sit in the slices, and the {nf(N31[0])} whose Part D state has no slice (a territory, "
         f"a military address or none given) are carried here, so each sits in exactly one bundle. {TD('N26', 'N30', 'N31')} {GI('outside')}",
         f"- {nf(N29[1])} of them are on the current federal exclusion list, matched by NPI only. {TD('N29')}",
         '', '## 3. Money', '',
         f"- {nf(N37[0])} fiscal year 2024 cost reports were filed under psychiatric hospital numbers, and {nf(N38[0])} by the general hospitals with psychiatric "
         f"units, whose amounts cover the whole hospital, not the unit alone. {TD('N37', 'N38')}",
         '', '## 4. Beyond the hospitals', '',
         f"- The {nf(N43[0])} directory listings are self-reported to SAMHSA with no facility ID, so none is joined to a hospital. {TD('N43')}",
         f"- {nf(N44[0])} address matches between a listing and a hospital are a shared detail, not identity: admin only, counted nowhere else. {TD('N44')}",
         f"- {N45[0]} directory rows list another state than the state searched; they are carried here only. {TD('N45')} {GI('samhsa_other')}",
         f"- Puerto Rico was not read: SAMHSA's guide gives it no state ID, so its listings are unknown, not zero. {GI('samhsa_pr')}",
         f"- {nf(N50[0])} organization provider numbers hold a mental health code they entered in the national provider registry: {nf(N50[1])} sit in the slices, and the {N50[2]} "
         f"whose practice location state field is not one of the 52 jurisdiction codes are carried here, so each sits in exactly one bundle. {TD('N50')} {GI('nppes_not_placed')} {GI('nppescode')}",
         f"- Across the slices, {nf(N51[2])} hospitals are tied to a provider number by a CMS enrollment row that carries both numbers ({nf(N51[0])} rows). {TD('N51')} {GI('nppescode')}",
         '', '## What public files cannot show', '',
         f"- Places licensed only by a state, protection and advocacy reports and court-ordered competency waits: state sources, named in each slice. {GI('state')}",
         f"- Prescriptions paid by Medicaid, private plans or cash. {GI('partd')}",
         f"- State-level views of the prescribers whose Part D state has no slice. {GI('outside')}",
         f"- Puerto Rico's directory listings: unknown, not zero. {GI('samhsa_pr')}",
         f"- The {N45[0]} rows that list another state, in that state's slice: they sit here only. {GI('samhsa_other')}",
         f"- Whether a state licensed each organization for the mental health care its provider code names: the code is what the organization entered. {GI('nppescode')}",
         f"- Residential care settings under state behavior support contracts: state sources, named in each slice. {GI('residential_support')}"]
    # 0.8.0 (key v0.11): section 5 and the cannot-show line for the prescriber links
    n58_ = V('N58'); DP = DI('pos')
    s5 = [f'- Each of the 52 slices sets the same 11 kinds of public record side by side, hospital by hospital, for its roster: {n58_[0]:,} hospitals in all, '
          f'{n58_[1]:,} psychiatric hospitals and {n58_[2]:,} general hospitals with psychiatric unit beds, matched only by official IDs. {DP}',
          '- Where a slice does not carry a source, the cell is blank and says why, never zero: owners at the general hospitals with psychiatric units, prescriber '
          f"links and each state's protection and advocacy reports. {GI('links')} {GI('state')}",
          f'- {n58_[5]} psychiatric hospitals have no bed count on their CMS record; those cells are blank, never zero. {DP}']
    i_ = L.index('## What public files cannot show')
    L[i_:i_] = ['## 5. Hospital by hospital', ''] + s5 + ['']
    L.append(f"- Prescribers linked to each hospital by official ID: the federal slices do not build the links yet. {GI('links')}")
    return _syn_check(L, KEY['rollup']['synopsis']['ban_numbers'], 'roll-up')


# ── 0.8.0 (key v0.11): the hospital-by-hospital view (data/cross_vector.json), as WA bundle v19 seals it for Washington ──
# Alexander 2026-12-20 18:31 UTC about the WA elder-care packet: "All lanes should be like this"; his standing rule of 2026-12-20 03:23 UTC:
# what WA carries, every state carries. 11 cells per roster hospital, every cell citing its records; a cell whose source the slice does
# not carry is blank (value None) with its reason and gap, never 0; a bed count the POS record leaves empty is blank on the record.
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
    ('oversight reports', "reports of the state's protection and advocacy system that name the hospital by its exact CMS name"),
    ('provider numbers', "NPPES organization provider numbers in the slice's mental health population, tied to the hospital through a CMS enrollment row"),
]
CV_ZERO = {2: 'no citation row for this CCN in the QCOR extract',
           3: 'no restraint or seclusion citation (A0154 to A0214) for this CCN in the QCOR extract',
           4: 'no row for this CCN in the CMS psychiatric quality file',
           5: 'no organization owner row for this CCN in the CMS owner file',
           6: 'no individual owner row for this CCN in the CMS owner file',
           9: 'no FY2024 cost report for this CCN in the HCRIS file',
           11: "no CMS enrollment row for this CCN carries an NPI that is in the slice's NPPES mental health population"}
CV_NC = {'owners': 'not carried: owner rows for the general hospitals with psychiatric unit beds are not in this slice',
         'links': 'not built: official-ID links between prescribers and these hospitals are not built in this slice',
         'pa': "not read: the reports of the state's protection and advocacy system are not read for this slice"}
CV_BLANK = 'blank on the record: the CMS POS record of this hospital leaves its bed count empty'
CV_P, CV_U, CV_WHOLE = [1, 2, 3, 4, 5, 6, 9, 11], [1, 2, 3, 4, 9, 11], (2, 3, 9)
CV_DOCKEYS = {1: ['pos'], 2: ['qcor'], 3: ['qcor'], 4: ['ipf'], 5: ['own'], 6: ['own'], 9: ['hcris'], 11: ['nppes', 'enr']}
CV_GAPKEY = {'owners': 'unit_owners', 'links': 'links', 'pa': 'pa_reports', 'findings': 'findings', 'qcor_whole_hospital': 'unitwhole',
             'cost_report_whole_hospital': 'unitmoney'}
CV_NOT_SHOWN = [
    ('cause: two facts sitting side by side do not show that one led to the other', ['D:pos']),
    ('whole hospital: at a general hospital, citations and cost reports are filed for the whole hospital, not the psychiatric unit alone',
     ['G:qcor_whole_hospital', 'G:cost_report_whole_hospital']),
    ('self-reported: rows in the CMS psychiatric quality file are what each hospital reports to CMS, unverified', ['D:ipf']),
    ('not built: official-ID links between prescribers and these hospitals are not built in the federal slices, so the two prescriber cells are blank, never zero',
     ['G:links']),
    ("not carried: owner rows are not carried for the general hospitals with psychiatric unit beds, and the reports of the state's protection and advocacy "
     'system are not read, so those cells are blank, never zero', ['G:owners', 'G:pa']),
    ('findings: the finding definitions of the WA line are not run in the federal slices, so no hospital is shown in a finding', ['G:findings']),
    ('counts: every cell is a count or a value as published; nothing is added up across cells and no hospital is put ahead of another', ['D:pos']),
]
CV_VECTORS = sorted({v for v, _ in CV_CELLS})
CV_SEC = '## Cross-vector view: hospital by hospital (N53 to N55)'
CV_INTRO = ('_Facts set beside each other, hospital by hospital. Nothing is added up across record types and no hospital is put ahead of another. '
            'Every cell in data/cross_vector.json lists the records it comes from, and every blank says why._')
CV_FIND = '- The finding definitions of the WA line are not run in this slice, so no hospital is shown in a finding.'
CV_TH = '### Each hospital, cell by cell'
CV_COLS = ['Beds', 'Citations', 'Restraint or seclusion', 'Quality rows', 'Owner organizations', 'Owner people', 'Linked prescribers',
           'Linked prescribers excluded', 'Cost reports', 'Protection and advocacy reports', 'Provider numbers']
CV_THDR = '| CCN | Hospital as CMS lists it | Kind | ' + ' | '.join(CV_COLS) + ' | Findings | Record |'
CV_RSEC = '## Hospital by hospital, across the slices (N56 to N58)'
CV_RINTRO = ('_The sums over the 52 slices of the hospital-by-hospital view each slice seals. Nothing is added up across record types and no hospital '
             'or state is put ahead of another._')
CV_RTABLES = '- Each slice prints its own table, hospital by hospital; the pinned slices above name each slice and its seal.'
CV_SEC_BAN = re.compile(r'\b(rank(s|ed|ing)?|top|worst|best|most|least|higher|lower|caused|due to|as a result|more than any|fewer than any|score[sd]?)\b', re.I)
CV_LINKS_WHY = ('the hospital-by-hospital view has a cell for prescribers tied to each hospital by official ID, and one for those of them on the federal '
                'exclusion list; the federal slices carry the Part D prescribers and the hospitals, but not the CMS reassignment rows that tie the two')
CV_LINKS_WHERE = 'CMS Revalidation Clinic Group Practice Reassignment file (national, data.cms.gov)'
_cv_sha = lambda s: __import__('hashlib').sha256(s.encode('utf-8')).hexdigest()
_cv_qn = lambda t: int(t[1:]) if t[:1] == 'A' and t[1:].isdigit() else -1


def cv_rows(b, st, roster, GP):
    """One row per roster hospital (CCN order), from this slice's own records; returns rows, N53, N54, N55."""
    by = collections.defaultdict(list)
    for r in b.records:
        by[(r['stream'], r['entity_id'])].append(r)
    one = lambda stream, c: by.get((stream, c), [])
    org_npi = {r['entity_id']: r['record_id'] for r in b.records if r['stream'] == f'nppes_org_{st.lower()}_mh'}
    psych = {r['entity_id']: r for r in b.records if r['stream'] == 'cms_pos_psych_hospital' and r['entity_id'] in roster}
    unit = {r['entity_id']: r for r in b.records if r['stream'] == 'cms_pos_psych_unit_hospital' and r['entity_id'] in roster}
    if set(psych) & set(unit) or set(psych) | set(unit) != set(roster):
        raise core.BuildError(f'{st}: the view roster is not the POS psychiatric and unit hospitals')

    def cell(n, value, rids):
        v_, f_ = CV_CELLS[n - 1]
        rids = sorted(set(rids))
        if not rids and value != 0:
            raise core.BuildError(f'{st}: a carried cell with no record must be 0 (cell {n})')
        return {'vector': v_, 'field': f_, 'value': value, 'record_ids': rids, 'blank_reason': None if rids else CV_ZERO[n]}

    def blank(n, why):
        v_, f_ = CV_CELLS[n - 1]
        return {'vector': v_, 'field': f_, 'value': None, 'record_ids': [], 'blank_reason': CV_NC[why], 'gap_id': GP[CV_GAPKEY[why]]}

    rows = []
    for c in sorted(roster):
        is_p = c in psych
        pos = psych[c] if is_p else unit[c]
        bv = str(pos['fields']['BED_CNT' if is_p else 'PSYCH_UNIT_BED_CNT']).strip()
        if bv == '':
            cells = [{'vector': CV_CELLS[0][0], 'field': CV_CELLS[0][1], 'value': None, 'record_ids': [pos['record_id']], 'blank_reason': CV_BLANK}]
        else:
            cells = [cell(1, int(bv), [pos['record_id']])]
        if is_p:
            q = one('qcor_psych_citation', c)
            rs = [r for r in q if 154 <= _cv_qn(r['fields']['Deficiency Tag']) <= 214]
            cells += [cell(2, len(q), [r['record_id'] for r in q]), cell(3, len(rs), [r['record_id'] for r in rs])]
        else:
            q = one('qcor_unit_hospital_counts', c)
            if len(q) != 1:
                raise core.BuildError(f'{st} {c}: one QCOR count row expected')
            cells += [cell(2, int(q[0]['fields']['Citations, whole hospital']), [q[0]['record_id']]),
                      cell(3, int(q[0]['fields']['Restraint or seclusion citations (A0154 to A0214)']), [q[0]['record_id']])]
        ipf_ = one('cms_ipf_quality_facility', c)
        cells.append(cell(4, len(ipf_), [r['record_id'] for r in ipf_]))
        if is_p:
            oo, oi = one('cms_hospital_owner_org', c), one('cms_hospital_owner_individual', c)
            cells.append(cell(5, len({r['fields']['ASSOCIATE ID - OWNER'] for r in oo}), [r['record_id'] for r in oo]))
            cells.append(cell(6, len({r['fields']['ASSOCIATE ID - OWNER'] for r in oi}), [r['record_id'] for r in oi]))
        else:
            if one('cms_hospital_owner_org', c) or one('cms_hospital_owner_individual', c):
                raise core.BuildError(f'{st} {c}: owner rows at a unit hospital')
            cells += [blank(5, 'owners'), blank(6, 'owners')]
        cells += [blank(7, 'links'), blank(8, 'links')]
        hc = one('hcris_hosp_pharmacy_lines' if is_p else 'hcris_unit_hospital_cost_report_lines', c)
        cells.append(cell(9, len(hc), [r['record_id'] for r in hc]))
        cells.append(blank(10, 'pa'))
        enr_ = [r for r in one('cms_hospital_enrollment' if is_p else 'cms_unit_hospital_enrollment', c) if r['fields']['NPI'] in org_npi]
        tn = sorted({r['fields']['NPI'] for r in enr_})
        cells.append(cell(11, len(tn), [r['record_id'] for r in enr_] + [org_npi[n_] for n_ in tn]))
        rows.append({'view': 'hospital', 'view_id': _cv_sha('hospital|' + c), 'layer': 'L2', 'entity_id': c,
                     'kind': 'psychiatric hospital' if is_p else 'general hospital with psychiatric unit beds',
                     'name_as_listed': pos['fields']['FAC_NAME'], 'in_findings': [], 'finding_ids': [], 'cells': cells, '_pos': pos['record_id']})
    P = [x for x in rows if x['kind'] == 'psychiatric hospital']
    U = [x for x in rows if x['kind'] != 'psychiatric hospital']
    above = lambda cl: isinstance(cl['value'], int) and cl['value'] > 0
    n53 = [sum(1 for x in P if above(x['cells'][n - 1])) for n in CV_P]
    n54 = [sum(1 for x in U if above(x['cells'][n - 1])) for n in CV_U]
    n55 = [len(rows), len(P), len(U), len(rows) * len(CV_CELLS),
           sum(1 for x in rows for cl in x['cells'] if cl['value'] is None and not cl['record_ids']),
           sum(1 for x in rows for cl in x['cells'] if cl['value'] is None and cl['record_ids'])]
    if n55[4] != len(P) * 3 + len(U) * 5:
        raise core.BuildError(f'{st}: blank cells are not 3 per psychiatric hospital and 5 per unit hospital')
    return rows, n53, n54, n55


def cv_file(rows):
    """data/cross_vector.json: the hospital rows, then the not_shown row."""
    return [{k: v for k, v in x.items() if not k.startswith('_')} for x in rows] + [
        {'view': 'not_shown', 'view_id': _cv_sha('view|not_shown'), 'layer': 'L4', 'not_shown': [t for t, _ in CV_NOT_SHOWN], 'vectors': CV_VECTORS}]


def _cv_plural(n, one_, many):
    return one_ if n == 1 else many


def _cv_part_p(a, P):
    return f'{a:,} of {P:,} psychiatric {_cv_plural(P, "hospital", "hospitals")}' if P else 'no psychiatric hospital on the roster'


def _cv_part_u(v, U, whole):
    if not U:
        return 'no general hospital with psychiatric unit beds on the roster'
    return f'{v:,} of {U:,} general {_cv_plural(U, "hospital", "hospitals")} with psychiatric unit beds' + (' (whole hospital, not the psychiatric unit alone)' if whole else '')


def cv_cell_lines(b, P, U, n53, n54, n55, G, scope='this slice'):
    """The report 01 cell lines with their codes; G maps owners / links / pa to gap ids (owners None in the roll-up)."""
    pv, uv = dict(zip(CV_P, n53)), dict(zip(CV_U, n54))
    dk = lambda n: [f'[D:{d}]' for d in sorted({S(b.doc_by_key[k]) for k in CV_DOCKEYS[n]})]
    out = []
    for n, (_, field) in enumerate(CV_CELLS, 1):
        if n in (7, 8):
            text, cites = f'not built in {scope}, for any hospital.', [f"[G:{S(G['links'])}]"]
        elif n == 10:
            text, cites = f'not read for {scope}, for any hospital.', ([f"[G:{S(G['pa'])}]"] if G.get('pa') else [])
        elif n in (5, 6):
            text = _cv_part_p(pv[n], P) + ('; general hospitals with psychiatric unit beds: not carried' if U else '') + '.'
            cites = dk(n) + ([f"[G:{S(G['owners'])}]"] if (U and G.get('owners')) else [])
        else:
            text = _cv_part_p(pv[n], P) + '; ' + _cv_part_u(uv[n], U, n in CV_WHOLE)
            if n == 1 and n55[5]:
                text += f'; blank on the record at {n55[5]:,} psychiatric {_cv_plural(n55[5], "hospital", "hospitals")}'
            text += '.'
            cites = dk(n)
        out.append(f'- {field}: {text}' + (' ' + ' '.join(cites) if cites else ''))
    return out


def cv_table_rows(rows):
    out = []
    for x in rows:
        cells = []
        for n, cl in enumerate(x['cells'], 1):
            v = cl['value']
            if v is not None:
                cells.append(f'{v:,}')
            elif n == 1 and cl['record_ids']:
                cells.append('blank on the record')
            elif n in (7, 8):
                cells.append('not built')
            elif n == 10:
                cells.append('not read')
            else:
                cells.append('not carried')
        out.append(f"| {x['entity_id']} | {x['name_as_listed']} | {x['kind']} | " + ' | '.join(cells) + f" | not run | [R:{S(x['_pos'])}] |")
    return out


def cv_section_slice(b, rows, n53, n54, n55, GP):
    P, U = n55[1], n55[2]
    G = {k: GP[v] for k, v in CV_GAPKEY.items()}
    tok = {'D:pos': f"[D:{S(b.doc_by_key['pos'])}]", 'D:ipf': f"[D:{S(b.doc_by_key['ipf'])}]"}
    tok.update({'G:' + k: f'[G:{S(v)}]' for k, v in G.items()})
    L = ['', CV_SEC, '', CV_INTRO, '',
         f"- data/cross_vector.json holds one row per roster hospital (N04): {n55[0]:,} rows of 11 cells, each cell with its value and the records it rests "
         f"on, or the reason it is blank (N55). Records are matched by official IDs only: CCN, NPI and CMS enrollment and owner IDs. {tok['D:pos']}"]
    L += cv_cell_lines(b, P, U, n53, n54, n55, G)
    L.append(f"{CV_FIND} {tok['G:findings']}")
    L += [f'- Not shown by this view: {t}. ' + ' '.join(tok[c] for c in cs) for t, cs in CV_NOT_SHOWN]
    L += ['', CV_TH, '', CV_THDR, '|' + '---|' * 16] + cv_table_rows(rows)
    bad = [l_ for l_ in L if l_.startswith('- ') and CV_SEC_BAN.search(re.sub(r'\[(?:Q|R|L|F|D|G|C):[^\]]+\]|\bN\d\d\b', ' ', l_))]
    if bad:
        raise core.BuildError(f'view section: a word that ranks or states a cause: {bad[0][:80]}')
    return L


def cv_section_rollup(b, n56, n57, n58, GP):
    D_ = lambda k: f"[D:{S(b.doc_by_key[k])}]"
    G = {'links': GP['links'], 'pa': GP['state'], 'owners': None}   # the roll-up holds no owners gap: its owner lines cite the owner file only
    cites = {0: [D_('pos')], 1: [D_('qcor'), D_('hcris')], 2: [D_('ipf')], 3: [f"[G:{S(GP['links'])}]"], 4: [D_('own'), f"[G:{S(GP['state'])}]"],
             5: [D_('pos')], 6: [D_('pos')]}
    L = ['', CV_RSEC, '', CV_RINTRO, '',
         f"- Each slice's data/cross_vector.json holds one row per roster hospital, 11 cells each; across the 52 slices: {n58[0]:,} rows, {n58[1]:,} psychiatric "
         f'hospitals and {n58[2]:,} general hospitals with psychiatric unit beds, {n58[3]:,} cells, {n58[4]:,} blank because their source is not carried, built or '
         f"read, and {n58[5]:,} blank on the record (N58). {D_('pos')}"]
    L += cv_cell_lines(b, n58[1], n58[2], n56, n57, n58, G, scope='the federal slices')
    L.append(f"{CV_RTABLES} {D_('pos')}")
    L += [f'- Not shown by this view: {t}. ' + ' '.join(cites[i]) for i, (t, _) in enumerate(CV_NOT_SHOWN)]
    bad = [l_ for l_ in L if l_.startswith('- ') and CV_SEC_BAN.search(re.sub(r'\[(?:Q|R|L|F|D|G|C):[^\]]+\]|\bN\d\d\b', ' ', l_))]
    if bad:
        raise core.BuildError(f'roll-up view section: a word that ranks or states a cause: {bad[0][:80]}')
    return L



def build_state(st, QC, PDB, key_rec):
    nm = NAMES[st]
    name = f'Mental health facilities, {nm} ({st}), federal files, CMS Q3 2026'
    b = Bundle(name, os.path.abspath(__file__), 'export.bundle_builder.mental_health_federal_slice', VERSION,
               {'jurisdiction': st, 'jurisdiction_name': nm, 'domain': 'mental_health', 'files': 'federal files only',
                'facility_kinds': ['psychiatric hospital (POS subtypes 04, 24, 25), every status', 'general and critical access hospitals with psychiatric unit beds (POS PSYCH_UNIT_BED_CNT above 0), active',
                                   'psychiatric residential treatment facility (iQIES provider type 4)'],
                'answer_key': KEY_NOTE})
    docs(b); C = quotes(b)
    DI = lambda k: f"[D:{S(b.doc_by_key[k])}]"; RI = lambda r: f"[R:{S(r)}]"; GI = lambda g: f"[G:{S(g)}]"; QI = lambda q: f"[Q:{S(q)}]"
    for s_, cols in (('cms_pos_psych_hospital', POS_KEEP), ('cms_pos_psych_unit_hospital', UNIT_KEEP), ('cms_iqies_prtf', PRTF_KEEP),
                     ('cms_ipf_quality_facility', IPF_KEEP), ('cms_hospital_enrollment', ENR_KEEP), ('cms_hospital_owner_org', OWN_KEEP),
                     ('cms_hospital_owner_individual', OWN_KEEP_I + ['(no ADDRESS LINE 1 - OWNER, ADDRESS LINE 2 - OWNER or ZIP CODE - OWNER)']),
                     ('qcor_psych_citation', Q_KEEP + [QROW, TXT + ' (only for the three tag groups; withheld when the name screen holds the row)']),
                     ('qcor_unit_hospital_counts', UQ_KEEP + ['(counts over the whole hospital: the QCOR file does not separate the psychiatric unit)']),
                     ('partd_prescriber_2024', PD_KEEP + ['(read from the CMS file as published; the same 16 columns the pharmacy lane published for WA; no street lines)']),
                     ('oig_leie_exclusion_prescriber', LEIE_KEEP + ['(UPIN, birth date and address left out)'])):
        b.columns_kept[s_] = cols
    b.columns_kept['cms_ipf_quality_area'] = 'State plus every HBIPS-2 and HBIPS-3 column'

    ps_all = sorted(c for c, f in POS.items() if f['STATE_CD'] == st)
    ps_act = [c for c in ps_all if c in ACTIVE]
    un = sorted(c for c, f in UNIT.items() if f['STATE_CD'] == st)
    if set(ps_act) & set(un):
        raise core.BuildError('a CCN is both a psychiatric hospital and a unit hospital')
    roster = sorted(set(ps_act) | set(un))
    R_pos = {c: b.record('cms_pos_psych_hospital', 'POS Q3 2026', c, 'cms_ccn', POS[c]['FAC_NAME'], POS[c], 'pos') for c in ps_all}
    R_unit = {c: b.record('cms_pos_psych_unit_hospital', 'POS Q3 2026', c, 'cms_ccn', UNIT[c]['FAC_NAME'], UNIT[c], 'pos', extra={'code_quote_ids': [C['psyunit']]}) for c in un}
    prtf = [f for f in PRTF if f['state_cd'] == st]
    for f in prtf:
        b.record('cms_iqies_prtf', 'POS iQIES Q3 2026', f['prvdr_num'], 'cms_ccn', f['fac_name'], f, 'iqies')
    ipf = [f for f in IPF if f['State'] == st]
    R_ipf = {f['Facility ID']: b.record('cms_ipf_quality_facility', 'IPFQR 2026-10-19', f['Facility ID'], 'cms_ccn', f['Facility Name'], f, 'ipf', extra=V4LABEL) for f in ipf}
    if len(R_ipf) != len(ipf):
        raise core.BuildError('IPF Facility ID repeated')
    R_area = {}
    if st in IPFS:
        R_area[st] = b.record('cms_ipf_quality_area', 'IPFQR 2026-10-19', st, 'usps_state', nm, IPFS[st], 'ipfs', extra=V4LABEL)
    R_area['US'] = b.record('cms_ipf_quality_area', 'IPFQR 2026-10-19', 'US', 'nation', 'United States', IPFN, 'ipfn', extra=V4LABEL)

    # QCOR
    q_ps = [r for c in ps_all for r in QC.get(c, [])]
    q_cit = sorted((r for r in q_ps if r['Deficiency Tag Type'] != 'Memo'), key=lambda r: r['_row'])
    held = 0; R_q = []
    for r in q_cit:
        f = {k: r[k] for k in Q_KEEP}; f[QROW] = r['_row']
        extra = {'tag_group': fam_of(r['Deficiency Tag']) or 'other'}
        if fam_of(r['Deficiency Tag']):
            txt = ''.join(r.get(f'Statement of Deficiency Text (Part {i})', '') or '' for i in (1, 2, 3, 4)).strip()
            if HON.search(txt) or any(n in txt.lower() for n in BLOCKED):
                extra['label'] = 'held: name screen (inspector text withheld)'; held += 1
            else:
                f[TXT] = txt
        R_q.append((r, b.record('qcor_psych_citation', 'QCOR 2010 to 2026 YTD', r['CCN'], 'cms_ccn', POS[r['CCN']]['FAC_NAME'], f, 'qcor', extra=extra)))
    R_uq = {}
    for c in un:
        rs = QC.get(c, []); cs = [r for r in rs if r['Deficiency Tag Type'] != 'Memo']
        vals = [c, len(cs)] + [sum(1 for r in cs if fn(r['Deficiency Tag'])) for fn in QFAM.values()] + \
               [len({r['Survey Event ID'] for r in rs}), min((r['Survey Date'] for r in rs), default=''), max((r['Survey Date'] for r in rs), default='')]
        R_uq[c] = b.record('qcor_unit_hospital_counts', 'QCOR 2010 to 2026 YTD', c, 'cms_ccn', UNIT[c]['FAC_NAME'], dict(zip(UQ_KEEP, vals)), 'qcor')

    # enrollments and owners (active psychiatric hospitals)
    act = set(ps_act)
    R_enr = collections.defaultdict(list)
    for r in sorted((r for r in ENR if r['CCN'] in act), key=lambda r: (r['CCN'], r['ENROLLMENT ID'])):
        R_enr[r['CCN']].append(b.record('cms_hospital_enrollment', '2026-11-12', r['CCN'], 'cms_ccn', POS[r['CCN']]['FAC_NAME'], {k: r[k] for k in ENR_KEEP}, 'enr'))
    own = [r for r in OWN if EID2CCN[r['ENROLLMENT ID']] in act]
    oo = sorted((r for r in own if r['TYPE - OWNER'] == 'O'), key=lambda r: (EID2CCN[r['ENROLLMENT ID']], r['ORGANIZATION NAME - OWNER'], r['ASSOCIATE ID - OWNER'], r['ROLE CODE - OWNER']))
    oi = sorted((r for r in own if r['TYPE - OWNER'] == 'I'), key=lambda r: (EID2CCN[r['ENROLLMENT ID']], r['LAST NAME - OWNER'], r['FIRST NAME - OWNER'], r['ASSOCIATE ID - OWNER'], r['ROLE CODE - OWNER']))
    R_oo = collections.defaultdict(list); R_oi = collections.defaultdict(list)
    for r in oo:
        c = EID2CCN[r['ENROLLMENT ID']]
        R_oo[c].append((r, b.record('cms_hospital_owner_org', '2026-11-12', c, 'cms_ccn', POS[c]['FAC_NAME'], {k: r[k] for k in OWN_KEEP}, 'own')))
    for r in oi:
        c = EID2CCN[r['ENROLLMENT ID']]
        R_oi[c].append((r, b.record('cms_hospital_owner_individual', '2026-11-12', c, 'cms_ccn', POS[c]['FAC_NAME'], {k: r[k] for k in OWN_KEEP_I}, 'own',
                                    extra={'label': 'cms_owner_file_as_published'})))
    ctrl = [r for r in oo if r['ROLE CODE - OWNER'] in ('34', '35', '43')]

    # Part D prescribers and the exclusion list by NPI
    pdr = sorted(PDB.get(st, []), key=lambda t: t[0])
    if len({t[0] for t in pdr}) != len(pdr):
        raise core.BuildError('NPI repeated in the Part D rows of ' + st)
    R_pd = {}
    for t in pdr:
        f = dict(zip(PD_KEEP, t))
        R_pd[f['Prscrbr_NPI']] = b.record('partd_prescriber_2024', PD_RELEASE, f['Prscrbr_NPI'], 'npi', pname(f['Prscrbr_First_Name'], f['Prscrbr_Last_Org_Name']), f, 'partd',
                                          extra={'label': 'cms_part_d_as_published'})
    lx = sorted((f for n in sorted(R_pd) for f in LEIE.get(n, [])), key=lambda f: (f['NPI'], f['EXCLDATE'], f['EXCLTYPE']))
    R_lx = [b.record('oig_leie_exclusion_prescriber', LEIE_RELEASE, f['NPI'], 'npi', '', f, 'leie', extra={'label': 'oig_list_as_published'}) for f in lx]
    types = sorted({f['EXCLTYPE'] for f in lx})
    reinw = [f for f in lx if f['REINDATE'].strip('0') or f['WAIVERDATE'].strip('0')]

    # HCRIS FY2024 cost reports (key v0.3): psychiatric hospital CCNs of any status, and the unit hospitals (whole hospital)
    def hcf(c, rn, row, unit_):
        f = {'CCN': c, 'Report record number': rn, 'Fiscal year begin': row[5], 'Fiscal year end': row[6], 'Report status code': row[4],
             L15: HC_VAL[rn].get('01500', ''), L73: HC_VAL[rn].get('07300', '')}
        if unit_:
            f[L40] = HC_VAL[rn].get('04000', '')
        return f
    R_hc = [(f, b.record('hcris_hosp_pharmacy_lines', HC_RELEASE, c, 'cms_ccn', POS[c]['FAC_NAME'], f, 'hcris', extra={'code_quote_ids': [C['hc15'], C['hc73'], C['hccol7']]}))
            for c in ps_all for rn, row in HC_PS.get(c, []) for f in (hcf(c, rn, row, False),)]
    R_uh = [(f, b.record('hcris_unit_hospital_cost_report_lines', HC_RELEASE, c, 'cms_ccn', UNIT[c]['FAC_NAME'], f, 'hcris',
                         extra={'label': UNIT_LABEL, 'code_quote_ids': [C['hc15'], C['hc73'], C['hc40'], C['hccol7']]}))
            for c in un for rn, row in HC_UN.get(c, []) for f in (hcf(c, rn, row, True),)]
    rset = set(roster)
    money_ids = {rid for f, rid in R_hc if f['CCN'] in rset} | {rid for f, rid in R_uh}
    money_ccns = {f['CCN'] for f, rid in R_hc if f['CCN'] in rset} | {f['CCN'] for f, rid in R_uh}
    missing = [c for c in roster if c not in money_ccns]
    b.columns_kept['hcris_hosp_pharmacy_lines'] = 'report header fields and Worksheet A column 7 of lines 15 and 73 only; blank means no amount on that line, not zero'
    b.columns_kept['hcris_unit_hospital_cost_report_lines'] = ('report header fields and Worksheet A column 7 of lines 15, 73 and 40 (Subprovider - IPF); the amounts cover the whole hospital, '
                                                               'not the psychiatric unit alone; blank means no amount on that line, not zero')

    # SAMHSA FindTreatment listings (key v0.4): the jurisdiction's own listings, their own population; never joined to a hospital
    srcs, s_own, s_other, s_pairs, s_nokey = sam_state(st)
    stream = f'samhsa_findtreatment_{st.lower()}_mh'
    R_sm = []
    if srcs:
        for s_ in srcs:
            b.doc(s_[0], s_[1], 'api_read', SAMHSA, s_[2], s_[3], s_[4], expect_sha=s_[7])
        b.doc('samhsaguide', INP['samhsaguide'], 'agency_api_guide_pdf', SAMHSA, 'https://findtreatment.gov/assets/FindTreatment-Developer-Guide.pdf',
              'FindTreatment.gov API developer guide, August 17, 2026', '2026-12-18', expect_sha=INP['samhsaguide_sha256'])
        C['samhsaid'] = b.quote('samhsaguide', 'page 9, Table 3, state ID table', f'{nm} {srcs[0][6]}', 'code_meaning', pdf_pages(b.doc_paths['samhsaguide'])[8], PRULE)
        b.columns_kept[stream] = S_KEEP + [S_LEFT]
        for s_, x in s_own:
            f = sam_fields(x)
            R_sm.append((f, b.record(stream, s_[5], sam_entity(x), 'samhsa_name_and_address_as_listed', x['name1'], f, s_[0], extra={'label': SAM_LABEL})))
        if len({rid for _, rid in R_sm}) != len(R_sm):
            raise core.BuildError(f'{st}: a SAMHSA listing repeated exactly')
    dir_pairs = sorted((c, R_sm[i][1], R_sm[i][0]['name1']) for i, cs in s_pairs.items() for c in cs)
    dir_rid = collections.defaultdict(list)
    for c, rid, nm1 in dir_pairs:
        dir_rid[rid].append((c, nm1))

    # key v0.7: NPPES organization provider numbers, their own population ('provider_number' spine). Created after every other
    # record, so a population NPI that is already an entity here (a Part D row filed under an organization NPI) keeps that entity.
    org_st = ORG[st]
    org_stream = f'nppes_org_{st.lower()}_mh'
    b.columns_kept[org_stream] = ORG_KEEP + [ORG_LEFT_NOTE]
    R_org = {}
    for n_ in sorted(org_st):
        f_ = org_st[n_][0]
        R_org[n_] = b.record(org_stream, NPPES_RELEASE, n_, 'npi', f_['Provider Organization Name (Legal Business Name)'], f_, 'nppes', extra={'label': ORG_LABEL})
    pn_pairs = {}   # record id of the enrollment row -> (NPI, CCN, organization name on that row)
    pn_rows = sorted((r for r in ENR + ENR_U if r['NPI'] in org_st and r['CCN'] in rset), key=lambda r: (r['NPI'], r['CCN'], r['ENROLLMENT ID']))
    if len({(r['NPI'], r['CCN']) for r in pn_rows}) != len(pn_rows):
        raise core.BuildError(f'{st}: a provider-number and hospital pair has more than one enrollment row; key v0.7 expects one')
    if pn_rows:
        b.columns_kept[ENR_UNIT] = ENR_KEEP + ['(the enrollment rows of general hospitals with psychiatric unit beds that a provider_number link row points to)']
    for r in pn_rows:
        f_ = {k: r[k] for k in ENR_KEEP}
        if r['CCN'] in act:
            held_ = [x for x in R_enr.get(r['CCN'], []) if b.rec_by_id[x]['fields'] == f_]
            if len(held_) != 1:
                raise core.BuildError(f"{st}: a provider-number link at a psychiatric hospital has no single held enrollment record: {r['NPI']} {r['CCN']}")
            rid_ = held_[0]
        else:
            rid_ = b.record(ENR_UNIT, '2026-11-12', r['CCN'], 'cms_ccn', UNIT[r['CCN']]['FAC_NAME'], f_, 'enr')
        if rid_ in pn_pairs:
            raise core.BuildError(f'{st}: one enrollment record would carry two provider-number links')
        pn_pairs[rid_] = (r['NPI'], r['CCN'], r['ORGANIZATION NAME'])

    # totals N01 to N19 (ids and order as in the key)
    pdf_ = [dict(zip(PD_KEEP, t)) for t in pdr]
    ub = [num(UNIT[c]['PSYCH_UNIT_BED_CNT']) for c in un]
    ipf_ids = {f['Facility ID'] for f in IPF}
    xd = sorted(f['EXCLDATE'] for f in lx)
    T = b.total
    T('N01', f'{nm} psychiatric hospital CCNs on the POS hospital file: all statuses / active (termination code 00)', [len(ps_all), len(ps_act)], 'hospitals (CCN)',
      f'POS hospital file, PRVDR_CTGRY_CD 01 and PRVDR_CTGRY_SBTYP_CD in 04, 24, 25; STATE_CD {st}; active = PGM_TRMNTN_CD 00', ['pos'])
    T('N02', f'Beds listed (BED_CNT) at the active {nm} psychiatric hospitals', sum(num(POS[c]['BED_CNT']) for c in ps_act), 'beds', 'sum of BED_CNT over the active hospitals of N01', ['pos'])
    T('N03', f'{nm} active general and critical access hospitals with psychiatric unit beds / psychiatric unit beds listed / fewest / most',
      [len(un), sum(ub), min(ub, default=0), max(ub, default=0)], 'hospitals (CCN); beds',
      f'POS hospital file, STATE_CD {st}, PRVDR_CTGRY_CD 01, subtype not 04/24/25, PGM_TRMNTN_CD 00, PSYCH_UNIT_BED_CNT above 0', ['pos'])
    T('N04', f'{nm} places with Medicare-certified inpatient psychiatric beds: active psychiatric hospitals / general hospitals with psychiatric unit beds / together',
      [len(ps_act), len(un), len(roster)], 'hospitals (CCN)', 'the active hospitals of N01 plus the hospitals of N03; this is the facility roster of the slice', ['pos'])
    T('N05', f'Psychiatric residential treatment facilities in {nm} on the iQIES POS file: rows / active', [len(prtf), sum(1 for f in prtf if f['pgm_trmntn_cd'].strip() == '00')],
      'facilities (CCN)', f'prvdr_type_id 4, state_cd {st}; active = pgm_trmntn_cd 00', ['iqies'])
    T('N06', f'CMS psychiatric quality file rows for {nm}: facility rows / rows that are psychiatric hospitals / rows that are general-hospital psychiatric units',
      [len(ipf), sum(1 for f in ipf if f['Facility ID'] in POS), sum(1 for f in ipf if f['Facility ID'] in set(un))], 'facility rows (CCN)',
      f'State {st} in the facility file; Facility ID joined to N01 (any status) and N03', ['ipf', 'pos'])
    T('N07', 'Of the general hospitals with psychiatric unit beds: with a row in the CMS psychiatric quality file / without one', [sum(1 for c in un if c in ipf_ids), sum(1 for c in un if c not in ipf_ids)],
      'hospitals (CCN)', 'N03 CCN found as Facility ID; the files do not say why a CCN has no row', ['ipf', 'pos'])
    T('N08', f'QCOR hospital CMS-2567 file, the {nm} psychiatric hospital CCNs of every status: rows / memo rows / citations / CCNs with a citation / condition-level citations / survey events',
      [len(q_ps), len(q_ps) - len(q_cit), len(q_cit), len({r['CCN'] for r in q_cit}), sum(1 for r in q_cit if r['Deficiency Tag Type'] == 'Condition'), len({r['Survey Event ID'] for r in q_ps})],
      'rows; citations; hospitals (CCN); survey events', 'CCN in N01; a citation is a row whose Deficiency Tag Type is not Memo', ['qcor'])
    T('N09', f'QCOR, {nm} psychiatric hospital CCNs: restraint or seclusion citations (A0154 to A0214) / hospitals; pharmaceutical services (A0489 to A0509) / hospitals; drug administration (A0405, A0406) / hospitals',
      [x for fn in QFAM.values() for x in (sum(1 for r in q_cit if fn(r['Deficiency Tag'])), len({r['CCN'] for r in q_cit if fn(r['Deficiency Tag'])}))],
      'citations / hospitals (CCN)', 'tag ranges of the CMS hospital tag list as the QCOR file carries them; inspector text carried for these citations unless the name screen holds it '
      f'(held: {held})', ['qcor'])
    T('N10', 'QCOR at the general hospitals with psychiatric unit beds, whole hospital: hospitals / citations', [len(un), sum(R_uq_f['Citations, whole hospital'] for R_uq_f in (b.rec_by_id[x]['fields'] for x in R_uq.values()))],
      'hospitals (CCN); citations (whole hospital)', 'CCN in N03; the file does not separate the psychiatric unit', ['qcor'])
    T('N11', f'CMS enrollment rows of the active {nm} psychiatric hospitals', sum(len(v) for v in R_enr.values()), 'enrollment rows', 'CCN in the active hospitals of N01', ['enr'])
    T('N12', f'{nm} active psychiatric hospitals with organization owner rows in a controlling role / of active / distinct organizations / individual owner rows',
      [len({EID2CCN[r['ENROLLMENT ID']] for r in ctrl}), len(ps_act), len({r['ORGANIZATION NAME - OWNER'] for r in ctrl}), len(oi)], 'hospitals (CCN); organizations; owner rows',
      'roles 34, 35, 43 for organizations; individual rows counted', ['own', 'enr'])
    T('N13', f'Individual owner records for the active {nm} psychiatric hospitals (TYPE - OWNER = I): rows / people (owner PAC ID) / hospitals',
      [len(oi), len({r['ASSOCIATE ID - OWNER'] for r in oi}), len({EID2CCN[r['ENROLLMENT ID']] for r in oi})], 'owner rows; people; hospitals (CCN)',
      'named as CMS lists them, without street address or ZIP', ['own', 'enr'])
    T('N14', f'Organization owner records for the active {nm} psychiatric hospitals (TYPE - OWNER = O), every role', len(oo), 'owner rows', 'every TYPE - OWNER = O row', ['own', 'enr'])
    T('N15', 'Ownership spine: rows / owner associate IDs / hospitals (CCN) with owner rows', [len(oo) + len(oi), len({r['ASSOCIATE ID - OWNER'] for r in own}), len({EID2CCN[r['ENROLLMENT ID']] for r in own})],
      'spine rows; owner IDs; hospitals (CCN)', 'one public row per owner record keyed by ASSOCIATE ID - OWNER (official ID)', ['own', 'enr'])
    T('N16', f'{nm} prescribers with Medicare Part D claims in 2024, carried as records: prescribers / opioid claim count shown / opioid claim count blank (CMS suppression, 1 to 10) / antipsychotic claim count for patients 65 and over shown / that count blank',
      [len(pdf_), sum(1 for f in pdf_ if f['Opioid_Tot_Clms'] and fnum(f['Opioid_Tot_Clms']) > 0), sum(1 for f in pdf_ if f['Opioid_Tot_Clms'] == ''),
       sum(1 for f in pdf_ if f['Antpsyct_GE65_Tot_Clms'] and fnum(f['Antpsyct_GE65_Tot_Clms']) > 0), sum(1 for f in pdf_ if f['Antpsyct_GE65_Tot_Clms'] == '')],
      'prescribers (NPI)', f'every row of the CMS Part D Prescribers by Provider file with Prscrbr_State_Abrvtn {st}; CMS shows 0 as 0 and leaves a value from 1 to 10 blank', ['partd', 'partdmeth'])
    T('N17', f'{nm} Part D prescribers (N16) checked against the current federal exclusion list (HHS OIG LEIE) by NPI: prescribers checked / on the list / earliest exclusion date / latest exclusion date',
      [len(pdf_), len({f['NPI'] for f in lx}), iso(xd[0]) if xd else '', iso(xd[-1]) if xd else ''], 'prescribers (NPI); exclusion dates as the list prints them',
      'exact NPI equality between a Part D prescriber and an LEIE row; never a name; current list only', ['partd', 'leie'])
    T('N18', 'LEIE rows carried for those prescribers (every row, any type; reinstatement and waiver fields as printed)', len(lx), 'LEIE rows',
      'rows of N17; types as printed: ' + (', '.join(f'{t_} {sum(1 for f in lx if f["EXCLTYPE"] == t_)}' for t_ in types) or 'none') + f'; rows printing a reinstatement or waiver date: {len(reinw)}', ['leie'])
    T('N19', 'Exclusions spine rows (official ID, public): one per LEIE record and one per Part D record of the same NPIs', len(lx) + len({f['NPI'] for f in lx}), 'spine rows',
      'keyed by the NPI', ['leie', 'partd'])
    hp = [f for f, _ in R_hc]; hu = [f for f, _ in R_uh]
    T('N33', f'FY2024 hospital cost reports (CMS HCRIS, form 2552-10) for the {nm} psychiatric hospital CCNs of every status: reports / CCNs with a report', [len(hp), len({f['CCN'] for f in hp})],
      'reports / hospitals (CCN)', 'PRVDR_NUM in the RPT file equal to a CCN of N01', ['hcris', 'pos'])
    T('N34', 'Of those reports, ones with a value on Worksheet A column 7: line 15 Pharmacy / line 73 Drugs Charged to Patients', [sum(1 for f in hp if f[L15]), sum(1 for f in hp if f[L73])],
      'reports', 'NMRC rows A000000, lines 01500 and 07300, column 00700; a blank stays blank; a hospital may carry drug costs on other lines', ['hcris', 'form2552', 'instr2552'])
    T('N35', f'FY2024 hospital cost reports of the {nm} general hospitals with psychiatric unit beds, which cover the whole hospital, not the psychiatric unit alone: reports / hospitals with a report / '
      'unit hospitals (N03) / reports with a value on Worksheet A column 7 line 15 / line 73 / line 40 Subprovider - IPF',
      [len(hu), len({f['CCN'] for f in hu}), len(un), sum(1 for f in hu if f[L15]), sum(1 for f in hu if f[L73]), sum(1 for f in hu if f[L40])], 'reports; hospitals (CCN)',
      'PRVDR_NUM equal to a CCN of N03; NMRC rows A000000, lines 01500, 07300 and 04000, column 00700; a blank stays blank', ['hcris', 'pos', 'form2552'])
    T('N36', 'Money spine (public, official ID): rows / hospitals (CCN) with rows / roster hospitals (N04)', [len(money_ids), len(money_ccns), len(roster)],
      'spine rows; hospitals (CCN)', 'one public row per FY2024 cost report record (N33, N35) at a roster hospital, keyed by its CCN', ['hcris', 'pos'])
    if srcs:
        T('N41', f'SAMHSA FindTreatment {nm} listings, their own population (never added to the roster): listings, counted by record / distinct name+address entities (listed name, second name, street and city)',
          [len(R_sm), len({b.rec_by_id[rid]['entity_id'] for _, rid in R_sm})], 'listings; entities',
          f"every row of the {srcs[0][5]} whose own state field is {st}, counted by record (rows listing another state are counted, not kept: {len(s_other)}); the entity count reads the listed name, "
          'second name, street and city; SAMHSA publishes no facility ID', [s_[0] for s_ in srcs] + ['samhsaguide'])
        T('N42', 'Explorer files (directory spine): address matches between a listing and a roster hospital (street address key; shared detail, not identity; admin; counted in no other total): rows / listings / hospitals (CCN)',
          [len(dir_pairs), len(dir_rid), len({c for c, _, _ in dir_pairs})], 'rows; listings; hospitals (CCN)',
          "the address key (street line 1 and city) of a listing equals a roster hospital's POS ST_ADR and CITY_NAME key; a shared detail, never a join", [s_[0] for s_ in srcs] + ['pos'])
    n46 = [len(org_st), sum(1 for _, p_ in org_st.values() if p_), sum(1 for _, p_ in org_st.values() if not p_)]
    T('N46', f'NPPES organization provider numbers (entity type 2, active, December 2026 file) whose practice location state field is {st} and that hold '
      f"a NUCC mental health code ({', '.join(ORG_IN)}) in any of the 15 taxonomy slots, their own population (never added to the roster): provider numbers / "
      'with a mental health code as the primary taxonomy / with one only in another slot',
      n46, 'organization provider numbers (NPI)',
      f'Entity Type Code 2; Provider Business Practice Location Address State Name exactly {st}; no deactivation date, or a reactivation on or after it; a code counts in '
      'any taxonomy slot; primary = such a code with Healthcare Provider Primary Taxonomy Switch Y; secondary practice locations are not used', ['nppes', 'nucc'])
    T('N47', 'Explorer files (provider_number spine): official-ID links from an N46 provider number to a roster hospital through a CMS hospital enrollment row '
      '(2026-11-12) that carries both the NPI and the CCN: rows / provider numbers / hospitals (CCN)',
      [len(pn_pairs), len({v[0] for v in pn_pairs.values()}), len({v[1] for v in pn_pairs.values()})], 'rows; provider numbers (NPI); hospitals (CCN)',
      f'an enrollment row whose NPI is an N46 provider number and whose CCN is one of the {len(roster)} roster hospitals (N04); never by name or address', ['nppes', 'enr'])
    T('N48', f"N46 provider numbers by NUCC mental health code, in the order {', '.join(ORG_IN)} (a provider number that holds several codes is counted under each)",
      [sum(1 for f_, _ in org_st.values() if c in {f_[f'Healthcare Provider Taxonomy Code_{i}'] for i in range(1, 16)}) for c in ORG_IN],
      'organization provider numbers (NPI) per code', 'codes as NUCC names them in code set 26.1', ['nppes', 'nucc'])
    T('N49', f"{nm} organization provider numbers left out of N46 because they hold only codes outside it, by code, in the order {', '.join(ORG_LEFT)} "
      f"(NUCC: {'; '.join(' '.join(x for x in (NUCC[c]['Classification'].strip(), NUCC[c]['Specialization'].strip()) if x) for c in ORG_LEFT)}); counted under each such code they hold; in no other total",
      [ORG_LEFT_N[st].get(c, 0) for c in ORG_LEFT], 'organization provider numbers (NPI) per code',
      "residential treatment for developmental or physical disability and substance use rehabilitation are not mental health codes in NUCC's own names", ['nppes', 'nucc'])
    GP = gaps(b, st, types, missing)
    # 0.8.0 (key v0.11): the hospital-by-hospital view over the roster; N53 to N55 are the last totals
    CV, n53, n54, n55 = cv_rows(b, st, set(roster), GP)
    T('N53', f"Hospital-by-hospital view (data/cross_vector.json): of the {n55[1]} active psychiatric hospitals on the roster (N04), those with a value above "
      'zero in each of the 8 cells carried for them, in cell order: beds / QCOR citations / restraint or seclusion citations / rows in the CMS psychiatric '
      'quality file / organization owners / individual owners / FY2024 cost reports / NPPES organization provider numbers tied through an enrollment row; '
      'the two prescriber-link cells and the protection and advocacy cell are not carried and stay blank, never zero',
      n53, 'psychiatric hospitals (CCN) per cell', 'a cell counts when its value is above zero; the values and the records behind them are in data/cross_vector.json',
      ['pos', 'qcor', 'ipf', 'own', 'hcris', 'nppes', 'enr'])
    T('N54', f"Hospital-by-hospital view: of the {n55[2]} general hospitals with psychiatric unit beds on the roster (N04), those with a value above zero in "
      'each of the 6 cells carried for them, in cell order: beds / QCOR citations / restraint or seclusion citations / rows in the CMS psychiatric quality '
      'file / FY2024 cost reports / NPPES organization provider numbers tied through an enrollment row; at a general hospital the citations and cost reports '
      'cover the whole hospital, not the psychiatric unit alone; owners, prescriber links and protection and advocacy reports are not carried for them and '
      'stay blank, never zero',
      n54, 'general hospitals with psychiatric unit beds (CCN) per cell',
      'a cell counts when its value is above zero', ['pos', 'qcor', 'ipf', 'hcris', 'nppes', 'enr'])
    T('N55', 'Hospital-by-hospital view: hospital rows / psychiatric hospitals / general hospitals with psychiatric unit beds / cells / cells blank because '
      'their source is not carried, built or read / cells blank on the record (a bed count the CMS POS record leaves empty)',
      n55, 'rows; hospitals (CCN); hospitals (CCN); cells; cells; cells', 'counted from data/cross_vector.json; a blank cell is never counted as zero', ['pos'])
    # sanity against the key's recount (the build stops rather than seal a slice the key disagrees with)
    tv = {t_['id']: t_['value'] for t_ in b.totals}
    want = {k.split('_')[0]: v for k, v in key_rec.items() if re.match(r'N\d\d_', k)}
    diff = {k: (tv.get(k), v) for k, v in want.items() if tv.get(k) != v}
    if diff:
        raise core.BuildError(f'{st}: totals differ from the key recount: {diff}')


    # ── reports ──
    tvals = {t_['id']: t_ for t_ in b.totals}
    def tline(t_):
        return f"- {t_['id']}. {t_['what']}: {fmtv(t_['value'])} {t_['count_unit']}. Rule: {t_['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t_['doc_ids'])
    owner_rows_at = collections.Counter(EID2CCN[r['ENROLLMENT ID']] for r in own)
    q_at = collections.Counter(r['CCN'] for r in q_cit)
    r01 = ['# 01. The record', '', f'_Mental health facilities, {nm} ({st}), federal files only: CMS Provider of Services Q3 2026 (hospital and iQIES files), CMS psychiatric quality files 2026-10-19, '
           'CMS QCOR hospital CMS-2567 file 2010 to 2026, CMS hospital enrollment and owner files 2026-11-12, CMS Part D Prescribers by Provider (data year 2024), HHS OIG exclusion list, '
           'CMS HCRIS hospital cost reports for fiscal year 2024 (form 2552-10)' + (f', SAMHSA FindTreatment.gov directory listings (self-reported by each facility; {srcs[0][5]}). ' if srcs else '. ') +
           'Each count names its rule. Nothing here is graded, and nothing is put in order by its count._', '', '## Totals', '']
    r01 += [tline(t_) for t_ in b.totals]
    r01 += ['', '## Psychiatric hospitals (every status on the POS file)', '',
            f"- Hospital subtype and status codes are the POS layout's own: {QI(C['sub'])} {QI(C['sub2'])} {QI(C['term'])} {QI(C['term05'])}", '',
            '| CCN | Name as listed | City | Subtype | Status | Beds listed | Psychiatric quality row | QCOR citations 2010 to 2026 | Owner rows | Records |', '|---|---|---|---|---|---|---|---|---|---|']
    for c in ps_all:
        f = POS[c]
        recs_ = [R_pos[c]] + ([R_ipf[c]] if c in R_ipf else [])
        r01.append(f"| {c} | {f['FAC_NAME']} | {f['CITY_NAME']} | {f['PRVDR_CTGRY_SBTYP_CD']} {PSY[f['PRVDR_CTGRY_SBTYP_CD']]} | {f['PGM_TRMNTN_CD']} {TERM.get(f['PGM_TRMNTN_CD'], 'code as printed')}"
                   f"{' (' + iso(f['TRMNTN_EXPRTN_DT']) + ')' if f['PGM_TRMNTN_CD'] != '00' and f['TRMNTN_EXPRTN_DT'] else ''} | {num(f['BED_CNT']) if (f['BED_CNT'] or '').strip().isdigit() else 'blank on the record'} | {'row' if c in R_ipf else 'no row'} | {q_at.get(c, 0)} | "
                   f"{owner_rows_at.get(c, 0) if c in act else 'not carried (not active)'} | {' '.join(RI(x) for x in recs_)} |")
    # 0.9.0 (key v0.12): name each hospital whose POS record leaves BED_CNT empty, once, right after the table; no total changes
    blank_beds = [c for c in ps_all if not (POS[c]['BED_CNT'] or '').strip().isdigit()]
    BB = key_rec['blank_beds_v0.12']
    if blank_beds != BB['ccns']:
        raise core.BuildError(f'{st}: hospitals with an empty bed count differ from the key: {blank_beds}')
    if blank_beds:
        nl = ('- Beds listed reads "blank on the record" where the CMS POS record leaves the bed count empty: it is never printed as 0, '
              f"and N02 adds nothing for it: {'; '.join(c + ' ' + POS[c]['FAC_NAME'] for c in blank_beds)}.")
        cites = [DI('pos')] + [RI(R_pos[c]) for c in blank_beds]
        if nl != BB['note_line'] or [x[1:-1] for x in cites] != BB['note_cites']:
            raise core.BuildError(f'{st}: the empty bed count note differs from the key')
        r01 += ['', nl + ' ' + ' '.join(cites)]
    r01 += ['', '## General hospitals with psychiatric unit beds (active)', '',
            f"- The psychiatric unit bed field is the POS layout's own: {QI(C['psyunit'])}",
            f"- QCOR citations here are counted over the whole hospital: the file does not say which ward a citation concerns. {DI('qcor')} {GI(GP['unitwhole'])}", '']
    if un:
        r01 += ['| CCN | Name as listed | City | Psychiatric unit beds | Psychiatric quality row | QCOR citations, whole hospital | Restraint or seclusion | Pharmaceutical services | Drug administration | Records |',
                '|---|---|---|---|---|---|---|---|---|---|']
        for c in un:
            f = UNIT[c]; qf = b.rec_by_id[R_uq[c]]['fields']
            recs_ = [R_unit[c], R_uq[c]] + ([R_ipf[c]] if c in R_ipf else [])
            r01.append(f"| {c} | {f['FAC_NAME']} | {f['CITY_NAME']} | {num(f['PSYCH_UNIT_BED_CNT'])} | {'row' if c in R_ipf else 'no row'} | {qf['Citations, whole hospital']} | "
                       f"{qf['Restraint or seclusion citations (A0154 to A0214)']} | {qf['Pharmaceutical services citations (A0489 to A0509)']} | {qf['Drug administration citations (A0405, A0406)']} | {' '.join(RI(x) for x in recs_)} |")
    else:
        r01.append(f'- None in {nm} on the POS file. {DI("pos")}')
    r01 += ['', '## Psychiatric quality (reported by each facility, published by CMS)', '',
            f"- Every quality record carries the label facility_self_reported_unverified: the facility reports, CMS publishes, nothing in the files verifies the figures. {DI('ipf')} {GI(GP['ipf'])}",
            f"- The quality program counts hours of physical restraint (HBIPS-2) and seclusion (HBIPS-3) only; chemical restraint and the number of psychiatric drugs per patient are not measured. {GI(GP['ipf'])}",
            f"- Drugs given on the ward are paid inside the daily rate, so no hospital-level drug list exists in these files. {GI(GP['ipf'])}",
            f"- A hospital with no quality row has no published hours; no row is not evidence that nothing happened. {DI('ipf')} {GI(GP['ipf'])}"]
    def hb(rr, k):
        return rr.get(k, '') or 'blank'
    if st in R_area:
        a = IPFS[st]
        r01.append(f"- {nm} state row as CMS published it: physical restraint {hb(a, 'S HBIPS-2 Overall Rate Per 1000')} and seclusion {hb(a, 'S HBIPS-3 Overall Rate Per 1000')} hours per 1,000 patient hours. {RI(R_area[st])}")
    r01.append(f"- National row as CMS published it: physical restraint {hb(IPFN, 'N HBIPS-2 Overall Rate Per 1000')} and seclusion {hb(IPFN, 'N HBIPS-3 Overall Rate Per 1000')} hours per 1,000 patient hours. {RI(R_area['US'])}")
    r01 += ['', '## QCOR citations at the psychiatric hospitals in the three tag groups (N09)', '',
            f"- Each row below carries the inspectors' own text in its record (field: {TXT}), unless the name screen held it. Tag meanings are the file's own Deficiency Description. {DI('qcor')}", '']
    fam_rows = [(r, rid) for r, rid in R_q if fam_of(r['Deficiency Tag'])]
    for r, rid in sorted(fam_rows, key=lambda x: (x[0]['CCN'], x[0]['Survey Date'], x[0]['Deficiency Tag'], x[0]['_row'])):
        lab = ' Inspector text held by the name screen.' if str(b.rec_by_id[rid].get('label', '')).startswith('held') else ''
        r01.append(f"- {r['CCN']} {POS[r['CCN']]['FAC_NAME']}, {r['Survey Date']} ({r['Survey Type']}): {r['Deficiency Tag']} {r['Deficiency Description']}, {r['Deficiency Tag Type'].lower()} level.{lab} {RI(rid)}")
    if not fam_rows:
        r01.append(f'- No citation in the three tag groups at the {nm} psychiatric hospital CCNs. {DI("qcor")}')
    r01 += ['', '## Owners of the active psychiatric hospitals, as CMS lists them', '',
            f"- Organizations and individuals are named as the CMS owner file lists them, with role and association date; individuals without street address or ZIP. Links to other files are made by official ID only. {DI('own')} {GI(GP['bridge'])}", '']
    for c in ps_act:
        if not (R_oo.get(c) or R_oi.get(c)):
            r01.append(f"- {c} {POS[c]['FAC_NAME']}: no owner rows in the CMS owner file. {DI('own')} {RI(R_pos[c])}"); continue
        for r, rid in R_oo.get(c, []):
            r01.append(f"- {c} {POS[c]['FAC_NAME']}: {r['ORGANIZATION NAME - OWNER']} (organization; {r['ROLE TEXT - OWNER']}; since {r['ASSOCIATION DATE - OWNER'] or 'date not given'}"
                       f"{'; ' + r['PERCENTAGE OWNERSHIP'] + ' percent' if r['PERCENTAGE OWNERSHIP'] else ''}; owner ID {r['ASSOCIATE ID - OWNER']}). {RI(rid)}")
        for r, rid in R_oi.get(c, []):
            nm_i = ' '.join(x for x in (r['FIRST NAME - OWNER'], r['MIDDLE NAME - OWNER'], r['LAST NAME - OWNER']) if x.strip())
            r01.append(f"- {c} {POS[c]['FAC_NAME']}: {nm_i}{', ' + r['TITLE - OWNER'] if r['TITLE - OWNER'] else ''} (individual; {r['ROLE TEXT - OWNER']}; since {r['ASSOCIATION DATE - OWNER'] or 'date not given'}"
                       f"{'; ' + r['PERCENTAGE OWNERSHIP'] + ' percent' if r['PERCENTAGE OWNERSHIP'] else ''}; owner ID {r['ASSOCIATE ID - OWNER']}). {RI(rid)}")
    r01 += ['', f'## Prescribers with Medicare Part D claims in 2024 ({nm})', '',
            f"- Every {nm} prescriber in the CMS Part D Prescribers by Provider file (data year 2024) is carried as a record, named as CMS publishes the row: {len(pdf_):,} prescribers (N16). {DI('partd')} {QI(C['pdpde'])}",
            f"- CMS leaves a count from 1 to 10 blank and shows 0 as 0, so a blank is not zero. {QI(C['pdsup'])}",
            f"- These records cover Part D claims only. {GI(GP['partd'])}"]
    r01 += ['', '## Federal exclusion list, joined by NPI (N17, N18)', '',
            f"- The HHS Office of Inspector General list of current exclusions (LEIE) was checked against every {nm} prescriber with Medicare Part D claims in 2024 (N16), by NPI only, never by name. "
            f"{len({f['NPI'] for f in lx})} of the {len(pdf_):,} are on it ({len(lx)} rows). {DI('leie')} {DI('partd')}",
            f"- The list is the current list only, and the Part D file gives one yearly total per prescriber, so nothing here says when any prescription was written. {GI(GP['rxafter'])} {GI(GP['pastexcl'])}",
            f"- Exclusion type codes are printed as the list gives them. {GI(GP['excltype'])}"]
    if reinw:
        r01.append(f"- {len(reinw)} of these rows prints a reinstatement or waiver date; each is carried as printed and the date is shown in the table. {DI('leie')}")
    if lx:
        # 0.10.0 (key v0.13): one note line, then the table with the OIG name in its own column
        r01 += [f"- Each row's name is printed as the OIG list gives it: last name, then first and middle name, or the business name when the list prints one. The join is still the NPI alone, never the name. {DI('leie')}",
                '', f"| NPI | Prescriber, as CMS Part D lists it | Name, as the OIG list prints it | Part D year | LEIE exclusion type | LEIE exclusion date | Reinstatement or waiver date printed | Records ({DI('partd')} {DI('leie')}) |",
                '|---|---|---|---|---|---|---|---|']
        for f, rid in zip(lx, R_lx):
            pf = b.rec_by_id[R_pd[f['NPI']]]['fields']
            rw = ', '.join(x for x in ((iso(f['REINDATE']) if f['REINDATE'].strip('0') else ''), (iso(f['WAIVERDATE']) + ' waiver' if f['WAIVERDATE'].strip('0') else '')) if x) or 'none'
            if '|' in leie_name(f):
                raise core.BuildError('an OIG name holds a table bar')
            r01.append(f"| {f['NPI']} | {pname(pf['Prscrbr_First_Name'], pf['Prscrbr_Last_Org_Name'])} | {leie_name(f)} | 2024 | {f['EXCLTYPE']} | {iso(f['EXCLDATE'])} | {rw} | {RI(R_pd[f['NPI']])} {RI(rid)} |")
    qtext = {q['quote_id']: q['quote_text'] for q in b.quotes}
    n35 = tv['N35']; n36 = tv['N36']
    rows_ps = sum(1 for f, rid in R_hc if rid in money_ids)
    r01 += ['', f'## Hospital cost reports, fiscal year 2024 (public money spine)', '',
            f"- {n36[0]} public money spine rows join {n36[1]} of the {n36[2]} roster hospitals (N04) to their FY2024 hospital cost reports (CMS HCRIS, form 2552-10) by CCN: {rows_ps} for psychiatric hospitals "
            f"and {len(R_uh)} for general hospitals with psychiatric unit beds, whose cost reports cover the whole hospital, not the psychiatric unit alone. {DI('hcris')}",
            f"- Line meanings from the CMS form and instructions: \"{qtext[C['hc15']]}\", \"{qtext[C['hc73']]}\", \"{qtext[C['hccol7']]}\" {QI(C['hc15'])} {QI(C['hc73'])} {QI(C['hccol7'])}",
            '- Amounts are what each hospital reported, unaudited unless the status says so. A blank line means no amount was entered on that line, not zero; a hospital can carry drug costs on other lines. '
            f"No per-day or per-bed figure is computed. {DI('hcris')}"]
    if R_uh:
        no40 = {f['CCN'] for f, _ in R_uh if not f[L40]}; noipf = {c for c in un if c not in ipf_ids}; withipf = set(un) - noipf
        r01 += [f"- Each general hospital record covers the whole hospital, not the psychiatric unit alone, and is labeled {UNIT_LABEL}. It also carries line 40, the cost center the form names "
                f"\"{qtext[C['hc40']]}\" {QI(C['hc40'])}; line 40 holds a value in {n35[5]} of the {n35[0]} reports, and a blank line means no amount on that line, not zero. {DI('hcris')} {GI(GP['unitmoney'])}",
                f"- Beside the psychiatric quality file: of the {len(noipf)} general hospitals with psychiatric unit beds that have no row there (N07), {len(no40 & noipf)} show no amount on line 40; "
                f"of the {len(withipf)} that have a row there, {len(no40 & withipf)} show none. Neither file says why. {DI('hcris')} {DI('ipf')}"]
    else:
        r01.append(f"- No general hospital with psychiatric unit beds in {nm} on the POS file, so no whole-hospital cost report is carried. {DI('pos')} {GI(GP['unitmoney'])}")
    if missing:
        r01.append(f"- Roster hospitals with no FY2024 hospital cost report in the CMS file: {', '.join(missing)}. Their amounts are unknown, not zero. {DI('hcris')} {GI(GP['moneymiss'])}")
    off = [(f, rid) for f, rid in R_hc if rid not in money_ids]
    if off:
        r01.append(f"- {len(off)} report(s) at psychiatric hospital CCNs that are not active are carried as records but get no spine row (the roster holds active hospitals only). {DI('hcris')}")
    hv = lambda v: v if v else 'blank'
    r01 += ['', '| CCN | Name as listed | Kind | Report record number | Fiscal year | Status code | Line 15 | Line 73 | Line 40 | Spine row | Record |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for f, rid in sorted(R_hc + R_uh, key=lambda x: (x[0]['CCN'], x[0]['Report record number'])):
        u_ = L40 in f
        r01.append(f"| {f['CCN']} | {(UNIT if u_ else POS)[f['CCN']]['FAC_NAME']} | {'general hospital (amounts for the whole hospital)' if u_ else 'psychiatric hospital'} | {f['Report record number']} | "
                   f"{f['Fiscal year begin']} to {f['Fiscal year end']} | {f['Report status code']} | {hv(f[L15])} | {hv(f[L73])} | {hv(f[L40]) if u_ else 'not read'} | {'yes' if rid in money_ids else 'no (not active)'} | {RI(rid)} |")
    if srcs:
        n41, n42 = tv['N41'], tv['N42']
        SD = ' '.join(DI(s_[0]) for s_ in srcs)
        multi = sum(1 for v in dir_rid.values() if len(v) > 1)
        both = f"{len(roster) + n41[0]:,}"
        # key v0.4 X30 reads this section as text and forbids the sum of listings and hospitals in it; a citation token's short id
        # can contain those digits by chance, so each line cites the first of its sources whose token does not
        cands = [t_ for t_ in (SD, DI('samhsaguide'), GI(GP['samhsaid'])) if both not in t_]
        if not cands:
            raise core.BuildError(f'{st}: every directory citation token contains {both}')
        cite = lambda *ts: ' '.join(t_ for t_ in ts if both not in t_) or cands[0]
        sec = ['## Treatment directory listings (SAMHSA), their own population (N41, N42)', '',
               f"- {n41[0]:,} listings self-reported to SAMHSA's FindTreatment.gov directory (N41) are their own population in the explorer files, counted by listing, beside the {len(roster)} roster hospitals counted by CCN (N04); the two are never added together. {cite(SD)}",
               f"- SAMHSA publishes no facility ID, so no listing is joined to a hospital. A listing's population id is this bundle's own record id, written samhsa: and then the record id; the row a listing had in SAMHSA's answer is not an id. {cite(SD, GI(GP['samhsaid']))}",
               f"- Counted by listing, never merged: {n41[0]:,} listings and {n41[1]:,} distinct name and address entities (listed name, second name, street and city). {cite(SD)}",
               f"- {n42[1]} listings share a street address key (house number, first street word, city) with {n42[2]} roster hospitals (N42), in {n42[0]} rows"
               + (f"; {multi} of those listings share it with more than one hospital, one row for each" if multi else '') +
               f". That is a shared detail, not identity: those rows are shown only in the admin edition and count toward no other total. {s_nokey} listings have no house number and street word to key on. {cite(SD, DI('pos'))}"]
        if any(both in l_ for l_ in sec):
            raise core.BuildError(f'{st}: the directory section shows the sum of listings and hospitals ({both})')
        r01 += [''] + sec
        r01 += ['', '## Treatment directory listings (SAMHSA), as listed', '',
                f"- Each listing is carried as SAMHSA returned it, labeled {SAM_LABEL}: self-reported by the facility, with no CCN or license number. {SD} {GI(GP['samhsaid'])}",
                f"- {nm} is state ID {srcs[0][6]} in the API guide: \"{qtext[C['samhsaid']]}\" {QI(C['samhsaid'])}", '',
                f'| Name as listed | City | Facility type | Service setting | License, certification or accreditation (as listed) | Records ({SD}) |', '|---|---|---|---|---|---|']
        for f, rid in sorted(R_sm, key=lambda x: (x[0]['name1'], x[0]['name2'], x[0]['city'], x[0]['locator row (as returned)'])):
            nm_ = f['name1'] + (' / ' + f['name2'] if f['name2'] else '')
            r01.append(f"| {nm_} | {f['city']} | {f['Facility Type'] or 'not listed'} | {f['Service Setting'] or 'not listed'} | {f['License/Certification/Accreditation'] or 'not listed'} | {RI(rid)} |")
    else:
        r01 += ['', '## Treatment directory listings (SAMHSA)', '',
                f"- No FindTreatment read for {nm}: SAMHSA's API guide gives no state ID for it, so its listings are unknown, not zero. {GI(GP['samhsanoread'])}"]
    # key v0.7: the provider-number population, its link rows and its plain limits (the WA v17 section, every jurisdiction)
    n47 = tv['N47']
    hs_ = lambda k: pl(k, 'hospital', 'hospitals')
    fac_ = lambda c_: (POS[c_] if c_ in POS else UNIT[c_])['FAC_NAME']
    others_ = 'the prescribers and the SAMHSA listings' if srcs else 'the prescribers'
    r01 += ['', '## Organization provider numbers (NPPES), their own population (N46 to N49)', '',
            f"- {n46[0]:,} organization provider {pl(n46[0], 'number', 'numbers')} in the national provider registry (NPPES) {pl(n46[0], 'has its', 'have their')} practice location in {nm} "
            f"and {pl(n46[0], 'holds', 'hold')} a mental health code from the National Uniform Claim Committee's code set. They are their own population: they and the {len(roster)} {hs_(len(roster))}, "
            f"{others_} are never added together. {DI('nppes')} {DI('nucc')}",
            f"- A code counts in any taxonomy slot: {n46[1]:,} hold one as their primary taxonomy and {n46[2]:,} hold one only in another slot. {DI('nppes')} {DI('nucc')}",
            f"- A provider number is tied to a hospital only by a CMS enrollment row that carries both the NPI and the CCN, never by name or address: {n47[1]:,} provider "
            f"{pl(n47[1], 'number reaches', 'numbers reach')} {n47[2]} of the {len(roster)} {hs_(len(roster))} this way, in {n47[0]} {pl(n47[0], 'row', 'rows')}, one for each pair. {DI('enr')} {DI('nppes')}",
            f"- The codes are entered by the organization itself when it registers in NPPES. A code is not a state license, and no file here says what care the state licensed each "
            f"organization to give. {DI('nppes')} {GI(GP['nppescode'])}",
            f"- NPPES's secondary practice locations are not used: an organization is placed only by the state field of its primary business practice location, read exactly as written. {DI('nppes')}",
            f"- A provider number with no link row may still work with a hospital; a missing link row proves nothing either way. {DI('enr')} {GI(GP['nppescode'])}", '',
            f'| NUCC code | Classification (NUCC) | Specialization (NUCC) | Provider numbers | Documents ({DI("nppes")} {DI("nucc")}) |', '|---|---|---|---|---|']
    for c_, v_ in zip(ORG_IN, tv['N48']):
        r01.append(f"| {c_} | {NUCC[c_]['Classification'].strip()} | {NUCC[c_]['Specialization'].strip() or 'none'} | {v_:,} | {DI('nppes')} {DI('nucc')} |")
    r01 += ['', "- Left out because they hold only codes that NUCC names for developmental or physical disability or for substance use, counted under each such code: "
            + '; '.join(f"{c_} {nucc_read(c_)}, {v_:,}" for c_, v_ in zip(ORG_LEFT, tv['N49'])) + f". {DI('nppes')} {DI('nucc')}", '']
    if pn_pairs:
        r01 += [f'| NPI | Organization name (NPPES) | CCN | Hospital (CMS) | Enrollment ID | Records ({DI("nppes")} {DI("enr")}) |', '|---|---|---|---|---|---|']
        for rid_, (npi_, ccn_, onm_) in sorted(pn_pairs.items(), key=lambda x: (x[1][0], x[1][1])):   # NPI, then CCN (the spine row order)
            r01.append(f"| {npi_} | {b.rec_by_id[R_org[npi_]]['fields']['Provider Organization Name (Legal Business Name)']} | {ccn_} | {fac_(ccn_)} | "
                       f"{b.rec_by_id[rid_]['fields']['ENROLLMENT ID']} | {RI(R_org[npi_])} {RI(rid_)} |")
    else:
        r01.append(f"- No CMS hospital enrollment row in these files carries both an N46 NPI and a roster CCN in {nm}, so the provider_number spine has no rows here. {DI('enr')} {DI('nppes')}")
    r01 += cv_section_slice(b, CV, n53, n54, n55, GP)   # 0.8.0 (key v0.11)
    r01 += ['', '## Document index', '']
    for d in sorted(b.documents, key=lambda x: x['doc_id']):
        r01.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}; {d['source_url']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
    r02 = ['# 02. Findings', '', f"- No finding definition is run in this version of the federal slice. {GI(GP['findings'])}"]
    # key v0.7: the first line keeps citing the smallest gap v5 carried (report 03 without the new gap line equals v5's)
    # key v0.10: and not the residential_support gap either (report 03's first line is v6's)
    r03 = ['# 03. Gaps and conflicts', '', '- 0 contradictions are listed in this slice. ' + GI(min(g['gap_id'] for g in b.gaps if g['gap_id'] not in (GP['nppescode'], GP['residential_support'], GP['links']))), '']
    if GP['residential_support'] != key_rec['residential_support_v0.10']['gap_id']:
        raise core.BuildError(f'{st}: the residential_support gap is not the one key v0.10 pins')
    if GP['links'] != key_rec['prescriber_links_v0.11']['gap_id']:
        raise core.BuildError(f'{st}: the prescriber-links gap is not the one key v0.11 pins')
    for g in sorted(b.gaps, key=lambda g: g['gap_id']):
        r03.append(f"- {g['gap_type']}: {g['required_item']}. Blocks: {'; '.join(g['blocks'])}. Usually from: {g['where_it_usually_comes_from']}. {GI(g['gap_id'])}")
    r04 = ['# 04. Findings packet', '', f"- No findings in this version, so the packet is empty. {GI(GP['findings'])}"]
    r00 = synopsis_slice(b, st, key_rec, GP, tvals, bool(srcs))
    reports = {'report/00-synopsis.md': r00, 'report/01-record.md': r01, 'report/02-findings.md': r02, 'report/03-gaps-and-conflicts.md': r03, 'report/04-findings-packet.md': r04}

    # ── explorer parts ──
    lx_ids = set(R_lx); excl_npis = {f['NPI'] for f in lx}
    def excl_links(r):
        if r['record_id'] in lx_ids:
            return [('npi', r['fields']['NPI'], r['entity_id'], leie_name(r['fields']), 'official_id', None)]   # 0.10.0 (key v0.13): the name as the OIG list prints it
        if r['stream'] == 'partd_prescriber_2024' and r['entity_id'] in excl_npis:
            return [('npi', r['fields']['Prscrbr_NPI'], r['entity_id'], pname(r['fields']['Prscrbr_First_Name'], r['fields']['Prscrbr_Last_Org_Name']), 'official_id', None)]
        return []
    def money_links(r):
        if r['record_id'] in money_ids:
            return [('ccn', r['fields']['CCN'], r['entity_id'], '', 'official_id', None)]
        return []
    def dir_links(r):
        # key v0.4: one admin row per (listing, roster CCN) pair whose street address keys are equal; keyed by that CCN, named as SAMHSA lists the listing
        return [('ccn', c, c, nm1, 'shared_detail_not_identity', 'name_only') for c, nm1 in dir_rid.get(r['record_id'], [])]
    unit_txt = f'hospitals (CCN) with Medicare-certified inpatient psychiatric beds in {nm} (N04)'
    xsp = [{'spine_id': 'exclusions', 'links': excl_links}, {'spine_id': 'money', 'links': money_links}]
    pops = {'exclusions': {'population_total': len(pdf_), 'population_unit': f'{nm} prescribers with Medicare Part D claims in 2024 (NPI) (N16)'},
            'money': {'population_total': len(roster), 'population_unit': unit_txt}}
    if srcs:
        xsp.append({'spine_id': 'directory', 'links': dir_links})
        pops['directory'] = {'population_total': len(R_sm), 'population_unit': 'listings (self-reported to SAMHSA)',
                             'population_ids': sorted('samhsa:' + rid for _, rid in R_sm),
                             'population_id_basis': "this bundle's record id; SAMHSA publishes no facility ID",
                             'population_entities': tv['N41'][1],
                             'population_entities_unit': 'distinct name+address entities (listed name, second name, street and city)'}
    # key v0.7: one public official_id row per enrollment record that carries both an N46 NPI and a roster CCN; keyed by the NPI, entity = the CCN,
    # named as the enrollment row names the organization; the provider numbers are their own population, never added to the roster
    def pn_links(r):
        if r['record_id'] in pn_pairs:
            npi_, ccn_, onm_ = pn_pairs[r['record_id']]
            return [('npi', npi_, ccn_, onm_, 'official_id', None)]
        return []
    xsp.append({'spine_id': 'provider_number', 'links': pn_links})
    pops['provider_number'] = {'population_total': n46[0], 'population_unit': 'organization provider numbers (NPPES) holding a NUCC mental health code in any taxonomy slot',
                               'population_ids': sorted('npi:' + n_ for n_ in org_st),
                               'population_id_basis': 'the NPI (NPPES organization provider number)',
                               'primary_figure': n46[1],
                               'primary_figure_unit': 'of them with a mental health code as the primary taxonomy (a figure, not a population)'}
    # slim index: only the roster CCNs and the entities a spine row points to (key v0.2 X19); entities.json keeps every entity
    slim_ids = set(roster) | {r['entity_id'] for r in b.records if r['stream'] in OWNER_STREAMS or r['record_id'] in lx_ids
                              or (r['stream'] == 'partd_prescriber_2024' and r['entity_id'] in excl_npis)}
    parts = slice_parts(b.name, len(roster), unit_txt, b.records, b.findings, b.quotes, [e for e in b.entities.values() if e['entity_id'] in slim_ids], OWNER_STREAMS,
                        extra_spines=xsp, populations=pops,
                        domain='mental_health', jurisdiction=st,
                        extra_index={'format_version': core.FORMAT_VERSION, 'facility_entity_ids': roster, 'totals': b.totals,
                                     'gaps': [{k_: g_[k_] for k_ in ('gap_id', 'gap_type', 'required_item', 'blocks')} for g_ in sorted(b.gaps, key=lambda x: x['gap_id'])]})
    sp_rows = parts['data/spine.json']
    if {e['entity_id'] for e in parts['data/slim_index.json']['entities']} != set(roster) | {x['entity_id'] for x in sp_rows}:
        raise core.BuildError('slim index entities are not the roster plus the spine-pointed entities')
    if sum(1 for x in sp_rows if x['spine_id'] == 'exclusions') != tv['N19']:
        raise core.BuildError('exclusions spine rows differ from N19')
    if sum(1 for x in sp_rows if x['spine_id'] == 'money') != tv['N36'][0]:
        raise core.BuildError('money spine rows differ from N36')
    if sum(1 for x in sp_rows if x['spine_id'] == 'directory') != (tv['N42'][0] if srcs else 0):
        raise core.BuildError('directory spine rows differ from N42')
    if sum(1 for x in sp_rows if x['spine_id'] == 'provider_number') != tv['N47'][0]:
        raise core.BuildError('provider_number spine rows differ from N47')
    parts['data/cross_vector.json'] = cv_file(CV)   # 0.8.0 (key v0.11)
    out = os.path.join(OUTP, key_rec['bundle_name'], 'bundle')
    # 0.10.0 (key v0.13): a -v10 slice supersedes the -v9 slice the key pins in unchanged_from_v9
    PV = key_rec['unchanged_from_v9']
    prev = PV['bundle']
    import hashlib
    prev_seal = hashlib.sha256(open(os.path.join(INP['prev_parent'], prev, 'bundle', 'SHA256SUMS'), 'rb').read()).hexdigest()
    if prev_seal != PV['seal']:
        raise core.BuildError(f'{st}: the previous slice found is not the one the key pins')
    sup = f"{prev} (seal {prev_seal})"
    res = b.write(out, reports, {'answer_key': KEY_NOTE, 'jurisdiction': st, 'supersedes': sup,
                                 'cross_vector_note': 'data/cross_vector.json (v8, key v0.11): one row per roster hospital with 11 cells side by side, each citing its records or saying why it is blank (never zero), then what the view cannot show; the federal slices state no findings. N53 to N55 count it.',
                                 'slice_note': f"One slice of the US mental health federal slices (one per jurisdiction, same template); the national roll-up {KEY['rollup']['bundle_name']} pins every slice seal. "
                                               'Explorer files from export-format/tools/slice_parts.py: data/slim_index.json (domain mental_health, jurisdiction), data/spine.json (ownership by owner associate ID; exclusions by NPI; '
                                               'money by CCN: FY2024 hospital cost reports, those of general hospitals labeled whole_hospital_not_psych_unit; directory by CCN: admin address matches between a SAMHSA listing '
                                               'and a roster hospital, shared detail, not identity, with the listings as their own population; provider_number by NPI: an NPPES organization provider number tied to a roster '
                                               'hospital by a CMS enrollment row that carries both numbers, with the provider numbers as their own population), data/records_spine.json.',
                                 'individuals_note': 'Individual owners of the active psychiatric hospitals are carried as CMS lists them, without street address or ZIP.',
                                 'prescribers_note': 'Every prescriber with Part D claims in 2024 whose Part D state is this jurisdiction is carried, named as CMS publishes the row; prescribers on the current federal exclusion list are joined to it by NPI only; each LEIE row carries the name as the OIG list prints it (LASTNAME, FIRSTNAME, MIDNAME, BUSNAME), without UPIN, birth date or address.'},
                  extra_files=parts)
    return res


def build_rollup(slices_parent, PDB, KEY):
    J = KEY['template']['jurisdictions']; RU = KEY['rollup']
    b = Bundle('Mental health facilities, United States roll-up of the federal slices, CMS Q3 2026', os.path.abspath(__file__),
               'export.bundle_builder.mental_health_federal_rollup', VERSION,
               {'domain': 'mental_health', 'files': 'federal files only', 'pins': 'one sealed slice per jurisdiction', 'answer_key': KEY_NOTE})
    docs(b, forms=False); C = quotes(b, forms=False)
    DI = lambda k: f"[D:{S(b.doc_by_key[k])}]"; RI = lambda r: f"[R:{S(r)}]"; GI = lambda g: f"[G:{S(g)}]"; QI = lambda q: f"[Q:{S(q)}]"
    b.columns_kept['partd_prescriber_2024'] = PD_KEEP + ['(prescribers whose Part D state is not a slice jurisdiction)']
    b.columns_kept['oig_leie_exclusion_prescriber'] = LEIE_KEEP
    b.columns_kept['cms_ipf_quality_area'] = 'every HBIPS-2 and HBIPS-3 column of the national row'
    import hashlib
    pins = []
    for st in J:
        bn = KEY['per_jurisdiction'][st]['bundle_name']
        sums = open(os.path.join(slices_parent, bn, 'bundle', 'SHA256SUMS'), 'rb').read()
        pins.append({'jurisdiction': st, 'bundle': bn, 'seal': hashlib.sha256(sums).hexdigest()})
    outside = sorted(k for k in PDB if k not in J)
    R_pd = {}
    for k in outside:
        for t in sorted(PDB[k], key=lambda t: t[0]):
            f = dict(zip(PD_KEEP, t))
            R_pd[f['Prscrbr_NPI']] = b.record('partd_prescriber_2024', PD_RELEASE, f['Prscrbr_NPI'], 'npi', pname(f['Prscrbr_First_Name'], f['Prscrbr_Last_Org_Name']), f, 'partd',
                                              extra={'label': 'cms_part_d_as_published', 'part_d_state': k})
    lx = sorted((f for n in sorted(R_pd) for f in LEIE.get(n, [])), key=lambda f: (f['NPI'], f['EXCLDATE']))
    R_lx = [b.record('oig_leie_exclusion_prescriber', LEIE_RELEASE, f['NPI'], 'npi', '', f, 'leie', extra={'label': 'oig_list_as_published'}) for f in lx]
    R_us = b.record('cms_ipf_quality_area', 'IPFQR 2026-10-19', 'US', 'nation', 'United States', IPFN, 'ipfn', extra=V4LABEL)
    roster = set(ACTIVE) | set(UNIT)
    all_pd = sum(len(v) for v in PDB.values()); all_npi = {t[0] for v in PDB.values() for t in v}
    T = b.total
    T('N20', 'Psychiatric hospital CCNs on the POS hospital file, nationally: all statuses / active / jurisdictions with an active one', [len(POS), len(ACTIVE), len({POS[c]['STATE_CD'] for c in ACTIVE})], 'hospitals (CCN); jurisdictions',
      'POS hospital file, PRVDR_CTGRY_CD 01 and PRVDR_CTGRY_SBTYP_CD in 04, 24, 25', ['pos'])
    T('N21', 'Active general and critical access hospitals with psychiatric unit beds, nationally: hospitals / beds / jurisdictions', [len(UNIT), sum(num(f['PSYCH_UNIT_BED_CNT']) for f in UNIT.values()), len({f['STATE_CD'] for f in UNIT.values()})],
      'hospitals (CCN); beds; jurisdictions', 'subtype not 04/24/25, PGM_TRMNTN_CD 00, PSYCH_UNIT_BED_CNT above 0', ['pos'])
    T('N22', 'Places with Medicare-certified inpatient psychiatric beds nationally: hospitals / jurisdictions (one slice each)', [len(roster), len(J)], 'hospitals (CCN); jurisdictions', 'N20 active plus N21', ['pos'])
    T('N23', 'Psychiatric residential treatment facilities on the iQIES POS file: rows / active / states with an active one', [len(PRTF), sum(1 for f in PRTF if f['pgm_trmntn_cd'].strip() == '00'),
      len({f['state_cd'] for f in PRTF if f['pgm_trmntn_cd'].strip() == '00'})], 'facilities (CCN); states', 'prvdr_type_id 4', ['iqies'])
    T('N24', 'CMS psychiatric quality file facility rows, nationally', len(IPF), 'facility rows', 'every row of the facility file', ['ipf'])
    T('N25', 'QCOR rows at a psychiatric hospital CCN (any status) or a unit hospital CCN, nationally', sum(len(v) for v in QC_ALL.values()), 'rows', 'CCN in N20 (any status) or N21', ['qcor'])
    T('N26', 'CMS Part D Prescribers by Provider, data year 2024: rows / distinct NPIs / Part D states / NPIs repeated', [all_pd, len(all_npi), len(PDB), all_pd - len(all_npi)], 'rows; prescribers (NPI); states',
      'every row of the file', ['partd'])
    T('N27', 'Part D prescribers whose Part D state is not a slice jurisdiction, by state as printed', {k: len(PDB[k]) for k in outside}, 'prescribers (NPI)', 'Prscrbr_State_Abrvtn outside N22; carried as records here', ['partd'])
    T('N28', 'Psychiatric hospital CCNs of any status in a jurisdiction without a slice', dict(sorted(collections.Counter(f['STATE_CD'] for f in POS.values() if f['STATE_CD'] not in J).items())), 'hospitals (CCN)',
      'STATE_CD outside N22', ['pos'])
    T('N29', 'LEIE rows that carry an NPI / Part D NPIs on the list', [sum(len(v) for v in LEIE.values()), len({n for n in all_npi if n in LEIE})], 'LEIE rows; prescribers (NPI)', 'exact NPI equality', ['leie', 'partd'])
    T('N30', 'Part D prescribers carried in the slices', sum(len(PDB.get(st, [])) for st in J), 'prescribers (NPI)', 'sum over the pinned slices', ['partd'])
    T('N31', 'Prescribers carried here (Part D state not a slice jurisdiction) / of them on the LEIE / LEIE rows carried here', [len(R_pd), len({f['NPI'] for f in lx}), len(lx)], 'prescribers (NPI); LEIE rows',
      'exact NPI equality', ['partd', 'leie'])
    T('N32', 'Part D NPIs on the LEIE, slices plus this roll-up', len({n for n in all_npi if n in LEIE}), 'prescribers (NPI)', 'each NPI counted once', ['leie', 'partd'])
    hps = [(c, rn) for c, v in HC_PS.items() for rn, _ in v]; hus = [(c, rn) for c, v in HC_UN.items() for rn, _ in v]
    sp = [x for x in hps if x[0] in ACTIVE] + hus
    T('N37', 'FY2024 hospital cost reports (CMS HCRIS, form 2552-10) at psychiatric hospital CCNs of any status, nationally: reports / CCNs', [len(hps), len({c for c, _ in hps})],
      'reports / hospitals (CCN)', 'PRVDR_NUM in the RPT file equal to a CCN of N20 (any status)', ['hcris', 'pos'])
    T('N38', 'FY2024 cost reports of the active general hospitals with psychiatric unit beds, nationally, which cover the whole hospital, not the psychiatric unit alone: reports / hospitals with a report / unit hospitals (N21)',
      [len(hus), len({c for c, _ in hus}), len(UNIT)], 'reports; hospitals (CCN)', 'PRVDR_NUM equal to a CCN of N21', ['hcris', 'pos'])
    T('N39', 'Money spine across the slices: rows / hospitals (CCN) with rows / roster hospitals (N22)', [len(sp), len({c for c, _ in sp}), len(roster)], 'spine rows; hospitals (CCN)',
      'one row per report at an active psychiatric hospital or a unit hospital; carried in the slices, not here', ['hcris', 'pos'])
    T('N40', 'FY2024 cost reports at psychiatric hospital CCNs in a jurisdiction without a slice', sum(1 for c, _ in hps if POS[c]['STATE_CD'] not in J), 'reports',
      'STATE_CD outside N22; such reports would be carried here', ['hcris', 'pos'])
    # key v0.4: SAMHSA FindTreatment listings, summed over the slices, and the rows listing another state (carried here only)
    sam_read = [st for st in J if sam_sources(st)]
    own_keys = collections.defaultdict(set)
    n43 = [0, 0, len(sam_read)]; n44 = [0, 0, set(), 0]; R_os = []
    for st in sam_read:
        srcs, s_own, s_other, s_pairs, _nk = sam_state(st)
        for s_ in srcs:   # every read file is a document here: N43 and N44 are counted over all of them
            b.doc(f'{s_[0]}_{st}', s_[1], 'api_read', SAMHSA, s_[2], s_[3], s_[4], expect_sha=s_[7])
        n43[0] += len(s_own); n43[1] += len({sam_entity(x) for _, x in s_own})
        n44[0] += sum(len(v) for v in s_pairs.values()); n44[1] += len(s_pairs); n44[2] |= {c for v in s_pairs.values() for c in v}; n44[3] += sum(1 for v in s_pairs.values() if len(v) > 1)
        for s_, x in s_own:
            own_keys[st].add((x['name1'], x['name2'] or '', x['street1'], x['city'], x['zip']))
    b.columns_kept[RU_STREAM] = ['state searched'] + S_KEEP + [S_LEFT]
    for st in sam_read:
        srcs, s_own, s_other, s_pairs, _nk = sam_state(st)
        for s_, x in sorted(s_other, key=lambda t: t[1]['_irow']):
            dk = f'{s_[0]}_{st}'
            also = (x['name1'], x['name2'] or '', x['street1'], x['city'], x['zip']) in own_keys.get(x['state'], set())
            R_os.append((st, x, also, b.record(RU_STREAM, s_[5], sam_entity(x), 'samhsa_name_and_address_as_listed', x['name1'], sam_fields(x, st), dk,
                                                extra={'label': 'listed_state_differs_from_state_searched'})))
    n44[2] = len(n44[2])
    # key v0.7: provider numbers whose practice location state field is not one of the 52 codes, as written; in no slice and in no population
    b.columns_kept[ORG_OUT_STREAM] = ORG_KEEP + [ORG_LEFT_NOTE]
    R_po = {n_: b.record(ORG_OUT_STREAM, NPPES_RELEASE, n_, 'npi', ORG_OUT[n_][0]['Provider Organization Name (Legal Business Name)'], ORG_OUT[n_][0], 'nppes',
                         extra={'label': ORG_LABEL}) for n_ in sorted(ORG_OUT)}
    n51 = [0, 0, 0]
    for st in J:
        ros_ = {c for c in ACTIVE if POS[c]['STATE_CD'] == st} | {c for c, f in UNIT.items() if f['STATE_CD'] == st}
        prs_ = [(r['NPI'], r['CCN']) for r in ENR + ENR_U if r['NPI'] in ORG[st] and r['CCN'] in ros_]
        n51[0] += len(prs_); n51[1] += len({n_ for n_, _ in prs_}); n51[2] += len({c for _, c in prs_})
    rdocs = sorted({k_ for k_ in b.doc_by_key if k_.startswith('samhsa')})
    T('N43', 'SAMHSA FindTreatment listings carried in the slices, each its own population there: listings / distinct name+address entities, summed over the slices / jurisdictions read',
      n43, 'listings; entities; jurisdictions', "every row of a jurisdiction's own read whose own state field is that jurisdiction; Puerto Rico has no state ID in SAMHSA's guide and is not read; never added to the roster",
      rdocs + ['pos'])
    T('N44', 'Directory spine across the slices (admin address matches, shared detail, not identity): rows / listings / hospitals (CCN) / listings matching more than one hospital', n44,
      'rows; listings; hospitals (CCN)', "a listing's street address key equals a roster hospital's POS ST_ADR and CITY_NAME key; carried in the slices, not here", rdocs + ['pos'])
    T('N45', "FindTreatment rows listing another state than the state searched: carried here / also returned by the listed state's own search", [len(R_os), sum(1 for _, _, a, _ in R_os if a)],
      'rows', "own state field differs from the state searched; also returned = the same name, second name, street, city and ZIP among the listed state's own rows", rdocs)
    n_in = sum(len(ORG[st]) for st in J)
    T('N50', 'NPPES organization provider numbers (entity type 2, active, December 2026 file) holding a NUCC mental health code in any taxonomy slot, nationally: '
      'provider numbers / carried in the slices (state field exactly a jurisdiction code) / carried here (state field not one of the 52 codes)',
      [n_in + len(ORG_OUT), n_in, len(ORG_OUT)], 'organization provider numbers (NPI)',
      'the slice rule of N46 over every state field; each provider number sits in exactly one bundle', ['nppes', 'nucc'])
    T('N51', 'Provider_number spine rows across the slices (official ID, an enrollment row carrying both the NPI and a roster CCN): rows / provider numbers / hospitals (CCN), summed over the slices',
      n51, 'rows; provider numbers (NPI); hospitals (CCN)', 'carried in the slices, not here', ['nppes', 'enr'])
    T('N52', 'Provider numbers carried here, by practice location state field as written', dict(sorted(collections.Counter(f_['Provider Business Practice Location Address State Name'] for f_, _ in ORG_OUT.values()).items())),
      'organization provider numbers (NPI)', 'Provider Business Practice Location Address State Name not one of the 52 jurisdiction codes; read as written', ['nppes'])
    # 0.8.0 (key v0.11): N56 to N58, the sums of N53 to N55 recounted from each pinned slice's data/cross_vector.json
    n56, n57, n58 = [0] * len(CV_P), [0] * len(CV_U), [0] * 6
    for p in pins:
        sb = os.path.join(slices_parent, p['bundle'], 'bundle')
        hosp = [x for x in json.load(open(os.path.join(sb, 'data', 'cross_vector.json'), encoding='utf-8')) if x['view'] == 'hospital']
        Pp = [x for x in hosp if x['kind'] == 'psychiatric hospital']; Uu = [x for x in hosp if x['kind'] != 'psychiatric hospital']
        ab = lambda cl: isinstance(cl['value'], int) and cl['value'] > 0
        a53 = [sum(1 for x in Pp if ab(x['cells'][n - 1])) for n in CV_P]; a54 = [sum(1 for x in Uu if ab(x['cells'][n - 1])) for n in CV_U]
        a55 = [len(hosp), len(Pp), len(Uu), sum(len(x['cells']) for x in hosp), sum(1 for x in hosp for cl in x['cells'] if cl['value'] is None and not cl['record_ids']),
               sum(1 for x in hosp for cl in x['cells'] if cl['value'] is None and cl['record_ids'])]
        mt = {t_['id']: t_['value'] for t_ in json.load(open(os.path.join(sb, 'manifest.json'), encoding='utf-8'))['totals']}
        if [mt.get('N53'), mt.get('N54'), mt.get('N55')] != [a53, a54, a55]:
            raise core.BuildError(f"roll-up: slice {p['jurisdiction']}: its view does not recount to its N53 to N55")
        n56 = [x + y for x, y in zip(n56, a53)]; n57 = [x + y for x, y in zip(n57, a54)]; n58 = [x + y for x, y in zip(n58, a55)]
    T('N56', 'Hospital-by-hospital view, summed over the 52 pinned slices: psychiatric hospitals with a value above zero in each of the 8 cells carried for them (N53)',
      n56, 'psychiatric hospitals (CCN) per cell', "element-wise sum of N53 over the slices, recounted from each slice's data/cross_vector.json", ['pos'])
    T('N57', 'Hospital-by-hospital view, summed over the 52 pinned slices: general hospitals with psychiatric unit beds with a value above zero in each of the 6 cells carried for them (N54)',
      n57, 'general hospitals with psychiatric unit beds (CCN) per cell', "element-wise sum of N54 over the slices, recounted from each slice's data/cross_vector.json", ['pos'])
    T('N58', 'Hospital-by-hospital view, summed over the 52 pinned slices: hospital rows / psychiatric hospitals / general hospitals with psychiatric unit beds / cells / '
      'cells blank because their source is not carried, built or read / cells blank on the record (N55)',
      n58, 'rows; hospitals (CCN); hospitals (CCN); cells; cells; cells', "element-wise sum of N55 over the slices, recounted from each slice's data/cross_vector.json", ['pos'])
    _rw = {k.split('_')[0]: v for k, v in RU['national'].items() if re.match(r'N\d\d_', k)}
    _rd = {t_['id']: (t_['value'], _rw.get(t_['id'])) for t_ in b.totals if t_['id'] in ('N37', 'N38', 'N39', 'N40', 'N43', 'N44', 'N45', 'N50', 'N51', 'N52', 'N56', 'N57', 'N58') and t_['value'] != _rw.get(t_['id'])}
    if _rd:
        raise core.BuildError(f'roll-up money and directory totals differ from the key: {_rd}')
    GP = {}
    GP['outside'] = b.gap('scope_limit', 'Prescribers whose Part D state is a territory without a slice, a military address (AA, AE, AP) or not given (XX, ZZ) are carried in this roll-up, not in a state slice',
                          'they have no psychiatric hospital roster to sit beside', ['state-level views of these prescribers'], 'CMS Part D Prescribers by Provider')
    GP['state'] = b.gap('source_not_federal', 'Psychiatric places licensed only by a state, protection and advocacy reports and court-ordered competency waits are not in the federal files; each slice names them for its jurisdiction',
                        'they are state sources', ['a full national count of psychiatric places'], 'each state')
    GP['partd'] = b.gap('scope_limit', 'Medicare Part D prescriber records cover Part D claims only', 'the CMS file is built from Part D prescription drug events', ['all prescribing'], 'not public by prescriber')
    GP['samhsa_pr'] = b.gap('source_not_read', "SAMHSA FindTreatment listings for Puerto Rico: the FindTreatment API guide's state table gives no state ID for Puerto Rico, so no read was made and its listings are unknown, not zero",
                            'the reads of this template search by the state ID of that table', ['self-reported places in Puerto Rico'], 'findtreatment.gov (a search by place, not by state ID)')
    GP['samhsa_other'] = b.gap('scope_limit', f'{len(R_os)} FindTreatment rows list another state than the state searched: they are carried in this roll-up only, in no slice and in no population',
                               "each slice keeps the listings whose own state is the slice's jurisdiction", ["these rows in their listed state's slice"], "the listed state's own search")
    GP['nppescode'] = b.gap('not_in_file', "Whether the state licensed each organization for the mental health care its NPPES code names: the NPPES file carries the codes the "
                            'organization entered, not a state license check',
                            'N50 counts organizations by the codes they entered in NPPES', ['whether an organization holding a mental health code is licensed by the state for that care'],
                            "each state's licensing lists")
    GP['nppes_not_placed'] = b.gap('scope_limit', 'Organization provider numbers holding a NUCC mental health code whose NPPES practice location state is not one of the 52 jurisdiction codes '
                                   '(a territory outside them, a spelled-out name or a foreign region): carried in the roll-up only, as written, in no slice',
                                   'the slices place a provider number only by a state field equal to their jurisdiction code', ['these provider numbers in a state slice'],
                                   'the NPPES record itself (the organization enters its address)')
    GP['residential_support'] = b.gap('source_not_federal', "Residential care settings that a state contracts with for behavior support are not in the federal files; each slice names "
                                      "them for its jurisdiction, and the Washington mental health bundle carries Washington's",
                                      'no federal file lists the residential care settings a state contracts with for behavior support',
                                      ['a national count of residential care settings under state behavior support contracts'],
                                      "each state's Medicaid long-term care or behavioral health agency")
    if GP['residential_support'] != RU['residential_support_v0.10']['gap_id']:
        raise core.BuildError('roll-up: the residential_support gap is not the one key v0.10 pins')
    GP['links'] = b.gap('scope_limit', "Official-ID links between prescribers and the hospitals are not built in the federal slices; each slice names this for its "
                        "jurisdiction, and the Washington mental health bundle builds them for Washington's psychiatric hospitals",
                        CV_LINKS_WHY, ['a national count of prescribers tied to these hospitals by official ID'], CV_LINKS_WHERE)
    if GP['links'] != RU['prescriber_links_v0.11']['gap_id']:
        raise core.BuildError('roll-up: the prescriber-links gap is not the one key v0.11 pins')
    tline = lambda t_: f"- {t_['id']}. {t_['what']}: {fmtv(t_['value']) if not isinstance(t_['value'], dict) else ', '.join(f'{k} {v}' for k, v in t_['value'].items()) or 'none'} {t_['count_unit']}. Rule: {t_['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t_['doc_ids'])
    r01 = ['# 01. The record', '', '_United States roll-up of the mental health federal slices: national totals, one pinned seal per jurisdiction, and the prescribers whose Part D state has no slice. '
           'No facility rows are carried here, so nothing is counted twice beside the slices. Nothing here is graded, and nothing is put in order by its count._', '', '## Totals', '']
    r01 += [tline(t_) for t_ in b.totals]
    r01 += ['', '## Pinned slices (one per jurisdiction, in alphabetical order of the code)', '']
    for p in pins:
        r01.append(f"_{p['jurisdiction']} {NAMES[p['jurisdiction']]}: {p['bundle']}, seal {p['seal']} (sha256 of that slice's SHA256SUMS; recompute it from the slice)._")
    r01 += ['', '## Prescribers carried here', '', f"- {len(R_pd)} prescribers whose Part D state has no slice are carried as records, named as CMS publishes the row. {DI('partd')} {GI(GP['outside'])}",
            f"- National row of the CMS psychiatric quality file as published: physical restraint {IPFN.get('N HBIPS-2 Overall Rate Per 1000', '') or 'blank'} and seclusion {IPFN.get('N HBIPS-3 Overall Rate Per 1000', '') or 'blank'} hours per 1,000 patient hours. {RI(R_us)}",
            '', '## FindTreatment rows that list another state (N45)', '',
            f"- {len(R_os)} rows of the state reads name another state than the state searched. They are carried here only, labeled listed_state_differs_from_state_searched: in no slice and in no population. {GI(GP['samhsa_other'])}",
            f"- Puerto Rico has no state ID in SAMHSA's API guide, so it was not read; its listings are unknown, not zero. {GI(GP['samhsa_pr'])}", '',
            f"| State searched | Listed state | Name as listed | City | Also returned by the listed state's own search | Record and read file ({GI(GP['samhsa_other'])}) |", '|---|---|---|---|---|---|']
    for st, x, also, rid in sorted(R_os, key=lambda t: (t[0], t[1]['_irow'])):
        r01.append(f"| {st} | {x['state']} | {x['name1'] + (' / ' + x['name2'] if x['name2'] else '')} | {x['city']} | {'yes' if also else 'no'} | {RI(rid)} {DI(f'samhsa_{st}')} |")
    n50 = [t_['value'] for t_ in b.totals if t_['id'] == 'N50'][0]
    r01 += ['', '## Organization provider numbers placed in no slice (N50 to N52)', '',
            f"- {n50[0]:,} active organization provider numbers in the national provider registry (NPPES) hold a mental health code from the National Uniform Claim Committee's code set: "
            f"{n50[1]:,} sit in the slices and {n50[2]} are carried here, so each sits in exactly one bundle. {DI('nppes')} {DI('nucc')}",
            f"- The {n50[2]} carried here have a practice location state field that is not one of the 52 jurisdiction codes (a territory outside them, a spelled-out name or a foreign "
            f"region). The field is read as written: a spelled-out PUERTO RICO is not placed in Puerto Rico's slice. {DI('nppes')} {GI(GP['nppes_not_placed'])}",
            f"- The codes are entered by the organization itself when it registers in NPPES. A code is not a state license. {DI('nppes')} {GI(GP['nppescode'])}",
            f"- Across the slices, {n51[0]} link rows tie {n51[1]} provider numbers to {n51[2]} hospitals through a CMS enrollment row that carries both numbers; they sit in the slices, "
            f"not here. {DI('enr')} {DI('nppes')}", '',
            f'| NPI | Organization name (NPPES) | Practice location state field, as written | City | Record and document ({DI("nppes")}) |', '|---|---|---|---|---|']
    for n_ in sorted(R_po):
        f_ = ORG_OUT[n_][0]
        r01.append(f"| {n_} | {f_['Provider Organization Name (Legal Business Name)']} | {f_['Provider Business Practice Location Address State Name']} | "
                   f"{f_['Provider Business Practice Location Address City Name']} | {RI(R_po[n_])} {DI('nppes')} |")
    r01 += cv_section_rollup(b, n56, n57, n58, GP)   # 0.8.0 (key v0.11)
    r01 += ['', '## Document index', '']
    for d in sorted(b.documents, key=lambda x: x['doc_id']):
        r01.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}; {d['source_url']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
    r02 = ['# 02. Findings', '', f"- No finding definition is run in the roll-up. {GI(GP['state'])}"]
    # key v0.8: the first line keeps citing the state-sources gap, the smallest gap v5 carried
    first_ = min(g['gap_id'] for g in b.gaps if g['gap_id'] not in (GP['nppescode'], GP['nppes_not_placed'], GP['residential_support'], GP['links']))
    if first_ != GP['state']:
        raise core.BuildError('roll-up report 03: the smallest v5 gap is not the state-sources gap')
    r03 = ['# 03. Gaps and conflicts', '', '- 0 contradictions. ' + GI(GP['state']), '']
    for g in sorted(b.gaps, key=lambda g: g['gap_id']):
        r03.append(f"- {g['gap_type']}: {g['required_item']}. Blocks: {'; '.join(g['blocks'])}. Usually from: {g['where_it_usually_comes_from']}. {GI(g['gap_id'])}")
    r04 = ['# 04. Findings packet', '', f"- No findings in the roll-up. {GI(GP['state'])}"]
    out = os.path.join(OUTP, RU['bundle_name'], 'bundle')
    PV = RU['unchanged_from_v9']   # 0.10.0 (key v0.13): -v10 supersedes the pinned -v9 roll-up
    prev = PV['bundle']
    prev_seal = hashlib.sha256(open(os.path.join(INP['prev_parent'], prev, 'bundle', 'SHA256SUMS'), 'rb').read()).hexdigest()
    if prev_seal != PV['seal']:
        raise core.BuildError('the previous roll-up found is not the one the key pins')
    r00 = synopsis_rollup(b, KEY, GP, tvr={t_['id']: t_ for t_ in b.totals})
    return b.write(out, {'report/00-synopsis.md': r00, 'report/01-record.md': r01, 'report/02-findings.md': r02, 'report/03-gaps-and-conflicts.md': r03, 'report/04-findings-packet.md': r04},
                   {'answer_key': KEY_NOTE, 'pins': pins, 'supersedes': f'{prev} (seal {prev_seal})',
                    'cross_vector_note': "N56 to N58 (v8, key v0.11) sum the hospital-by-hospital views the 52 pinned slices seal; each slice holds its own data/cross_vector.json.",
                    'rollup_note': 'Pins one sealed slice per jurisdiction (seal = sha256 of the slice SHA256SUMS), listed under pins in this manifest. Carries national totals, the prescribers whose Part D state is not a slice jurisdiction and the NPPES organization provider numbers whose practice location state field is not a jurisdiction code; no facility rows.'})


if __name__ == '__main__':
    KEY = json.load(open(INP['key']))
    if KEY['version'] != '0.13':
        raise core.BuildError('builder 0.10.0 runs against key v0.13 only')
    if KEY['template']['jurisdictions'] != JURIS:
        raise core.BuildError('jurisdictions differ from the key')
    PDB = read_partd(INP['partd'], JURIS)
    read_nppes(JURIS)
    print('NPPES read: ' + json.dumps(ORG_SKIPPED), file=sys.stderr, flush=True)
    if ROLLUP:
        QC_ALL = read_qcor(INP['qcorx'], set(POS) | set(UNIT))
        print(json.dumps(build_rollup(sys.argv[sys.argv.index('--rollup') + 1], PDB, KEY), indent=1))
    else:
        sel = JURIS if len(sys.argv) < 5 or sys.argv[4] == 'ALL' else sys.argv[4].split(',')
        QC = read_qcor(INP['qcorx'], set(POS) | set(UNIT))
        for st in sel:
            res = build_state(st, QC, PDB, dict(KEY['per_jurisdiction'][st]))
            print(st, json.dumps({k: res[k] for k in ('seal', 'records', 'quotes', 'gaps', 'flags')}), flush=True)
