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
VERSION = '0.3.0'  # 0.3.0: public money spine (HCRIS FY2024 cost reports) in every slice, key v0.3. 0.2.0 kept beside this file. Before: 0.2.0: N19 counts LEIE rows + NPIs (the key's rule; 0.1.x counted 2 x NPIs); slim index lists only roster CCNs and spine-pointed entities. 0.1.0 and 0.1.1 kept beside this file.
KEY_NOTE = 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.3 (atlas 27188f0; v0.2 at ff4730a; v0.1 at 0f49d16), each written and pushed before the builder version that follows it'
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
LEIE_KEEP = ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
OWNER_STREAMS = ('cms_hospital_owner_individual', 'cms_hospital_owner_org')
PD_RELEASE = 'Part D Prescribers by Provider, data year 2024 (release 2026)'
LEIE_RELEASE = 'LEIE UPDATED.csv (file modified 2026-12-10)'
HC_RELEASE = 'HCRIS FY2024 (2552-10)'
L15 = 'Wkst A line 15 Pharmacy, col 7 net expenses for allocation'
L73 = 'Wkst A line 73 Drugs Charged to Patients, col 7 net expenses for allocation'
L40 = 'Wkst A line 40 Subprovider - IPF, col 7 net expenses for allocation'
HC_HEAD = ['CCN', 'Report record number', 'Fiscal year begin', 'Fiscal year end', 'Report status code']
UNIT_LABEL = 'whole_hospital_not_psych_unit'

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
    G['samhsa'] = b.gap('source_not_read', f'SAMHSA FindTreatment.gov directory records for {nm} (self-reported by facilities) are not in this version',
                        'the directory lists outpatient and residential places the CMS files do not carry', ['self-reported places beside the CMS lists'], 'findtreatment.gov')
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
    G['findings'] = b.gap('scope_limit', 'Finding definitions of the WA line (hospitals terminated for health and safety, hospitals without a psychiatric quality row, deemed hospitals whose surveys are not disclosable) are not run in this version of the federal slices',
                          'each definition will be keyed before it runs here', ['findings for this jurisdiction'], 'the next version of this template, key first')
    return G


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
                     ('oig_leie_exclusion_prescriber', LEIE_KEEP + ['(names, UPIN, birth date and address left out)'])):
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
    # sanity against the key's recount (the build stops rather than seal a slice the key disagrees with)
    tv = {t_['id']: t_['value'] for t_ in b.totals}
    want = {k.split('_')[0]: v for k, v in key_rec.items() if re.match(r'N\d\d_', k)}
    diff = {k: (tv.get(k), v) for k, v in want.items() if tv.get(k) != v}
    if diff:
        raise core.BuildError(f'{st}: totals differ from the key recount: {diff}')

    GP = gaps(b, st, types, missing)

    # ── reports ──
    tvals = {t_['id']: t_ for t_ in b.totals}
    def tline(t_):
        return f"- {t_['id']}. {t_['what']}: {fmtv(t_['value'])} {t_['count_unit']}. Rule: {t_['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t_['doc_ids'])
    owner_rows_at = collections.Counter(EID2CCN[r['ENROLLMENT ID']] for r in own)
    q_at = collections.Counter(r['CCN'] for r in q_cit)
    r01 = ['# 01. The record', '', f'_Mental health facilities, {nm} ({st}), federal files only: CMS Provider of Services Q3 2026 (hospital and iQIES files), CMS psychiatric quality files 2026-10-19, '
           'CMS QCOR hospital CMS-2567 file 2010 to 2026, CMS hospital enrollment and owner files 2026-11-12, CMS Part D Prescribers by Provider (data year 2024), HHS OIG exclusion list, '
           'CMS HCRIS hospital cost reports for fiscal year 2024 (form 2552-10). '
           'Each count names its rule. Nothing here is graded, and nothing is put in order by its count._', '', '## Totals', '']
    r01 += [tline(t_) for t_ in b.totals]
    r01 += ['', '## Psychiatric hospitals (every status on the POS file)', '',
            f"- Hospital subtype and status codes are the POS layout's own: {QI(C['sub'])} {QI(C['sub2'])} {QI(C['term'])} {QI(C['term05'])}", '',
            '| CCN | Name as listed | City | Subtype | Status | Beds listed | Psychiatric quality row | QCOR citations 2010 to 2026 | Owner rows | Records |', '|---|---|---|---|---|---|---|---|---|---|']
    for c in ps_all:
        f = POS[c]
        recs_ = [R_pos[c]] + ([R_ipf[c]] if c in R_ipf else [])
        r01.append(f"| {c} | {f['FAC_NAME']} | {f['CITY_NAME']} | {f['PRVDR_CTGRY_SBTYP_CD']} {PSY[f['PRVDR_CTGRY_SBTYP_CD']]} | {f['PGM_TRMNTN_CD']} {TERM.get(f['PGM_TRMNTN_CD'], 'code as printed')}"
                   f"{' (' + iso(f['TRMNTN_EXPRTN_DT']) + ')' if f['PGM_TRMNTN_CD'] != '00' and f['TRMNTN_EXPRTN_DT'] else ''} | {num(f['BED_CNT'])} | {'row' if c in R_ipf else 'no row'} | {q_at.get(c, 0)} | "
                   f"{owner_rows_at.get(c, 0) if c in act else 'not carried (not active)'} | {' '.join(RI(x) for x in recs_)} |")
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
        r01 += ['', f"| NPI | Prescriber, as CMS Part D lists it | Part D year | LEIE exclusion type | LEIE exclusion date | Reinstatement or waiver date printed | Records ({DI('partd')} {DI('leie')}) |",
                '|---|---|---|---|---|---|---|']
        for f, rid in zip(lx, R_lx):
            pf = b.rec_by_id[R_pd[f['NPI']]]['fields']
            rw = ', '.join(x for x in ((iso(f['REINDATE']) if f['REINDATE'].strip('0') else ''), (iso(f['WAIVERDATE']) + ' waiver' if f['WAIVERDATE'].strip('0') else '')) if x) or 'none'
            r01.append(f"| {f['NPI']} | {pname(pf['Prscrbr_First_Name'], pf['Prscrbr_Last_Org_Name'])} | 2024 | {f['EXCLTYPE']} | {iso(f['EXCLDATE'])} | {rw} | {RI(R_pd[f['NPI']])} {RI(rid)} |")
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
    r01 += ['', '## Document index', '']
    for d in sorted(b.documents, key=lambda x: x['doc_id']):
        r01.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}; {d['source_url']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
    r02 = ['# 02. Findings', '', f"- No finding definition is run in this version of the federal slice. {GI(GP['findings'])}"]
    r03 = ['# 03. Gaps and conflicts', '', '- 0 contradictions are listed in this slice. ' + GI(sorted(b.gaps, key=lambda g: g['gap_id'])[0]['gap_id']), '']
    for g in sorted(b.gaps, key=lambda g: g['gap_id']):
        r03.append(f"- {g['gap_type']}: {g['required_item']}. Blocks: {'; '.join(g['blocks'])}. Usually from: {g['where_it_usually_comes_from']}. {GI(g['gap_id'])}")
    r04 = ['# 04. Findings packet', '', f"- No findings in this version, so the packet is empty. {GI(GP['findings'])}"]
    reports = {'report/01-record.md': r01, 'report/02-findings.md': r02, 'report/03-gaps-and-conflicts.md': r03, 'report/04-findings-packet.md': r04}

    # ── explorer parts ──
    lx_ids = set(R_lx); excl_npis = {f['NPI'] for f in lx}
    def excl_links(r):
        if r['record_id'] in lx_ids:
            return [('npi', r['fields']['NPI'], r['entity_id'], '', 'official_id', None)]
        if r['stream'] == 'partd_prescriber_2024' and r['entity_id'] in excl_npis:
            return [('npi', r['fields']['Prscrbr_NPI'], r['entity_id'], pname(r['fields']['Prscrbr_First_Name'], r['fields']['Prscrbr_Last_Org_Name']), 'official_id', None)]
        return []
    def money_links(r):
        if r['record_id'] in money_ids:
            return [('ccn', r['fields']['CCN'], r['entity_id'], '', 'official_id', None)]
        return []
    unit_txt = f'hospitals (CCN) with Medicare-certified inpatient psychiatric beds in {nm} (N04)'
    # slim index: only the roster CCNs and the entities a spine row points to (key v0.2 X19); entities.json keeps every entity
    slim_ids = set(roster) | {r['entity_id'] for r in b.records if r['stream'] in OWNER_STREAMS or r['record_id'] in lx_ids
                              or (r['stream'] == 'partd_prescriber_2024' and r['entity_id'] in excl_npis)}
    parts = slice_parts(b.name, len(roster), unit_txt, b.records, b.findings, b.quotes, [e for e in b.entities.values() if e['entity_id'] in slim_ids], OWNER_STREAMS,
                        extra_spines=[{'spine_id': 'exclusions', 'links': excl_links}, {'spine_id': 'money', 'links': money_links}],
                        populations={'exclusions': {'population_total': len(pdf_), 'population_unit': f'{nm} prescribers with Medicare Part D claims in 2024 (NPI) (N16)'},
                                     'money': {'population_total': len(roster), 'population_unit': unit_txt}},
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
    out = os.path.join(OUTP, key_rec['bundle_name'], 'bundle')
    prev = key_rec['bundle_name'].replace('-v2', '-v1')
    prev_sums = os.path.join(INP['v1_parent'], prev, 'bundle', 'SHA256SUMS')
    import hashlib
    sup = f"{prev} (seal {hashlib.sha256(open(prev_sums, 'rb').read()).hexdigest()})" if os.path.exists(prev_sums) else prev
    res = b.write(out, reports, {'answer_key': KEY_NOTE, 'jurisdiction': st, 'supersedes': sup,
                                 'slice_note': f"One slice of the US mental health federal slices (one per jurisdiction, same template); the national roll-up {KEY['rollup']['bundle_name']} pins every slice seal. "
                                               'Explorer files from export-format/tools/slice_parts.py: data/slim_index.json (domain mental_health, jurisdiction), data/spine.json (ownership by owner associate ID; exclusions by NPI; '
                                               'money by CCN: FY2024 hospital cost reports, those of general hospitals labeled whole_hospital_not_psych_unit), data/records_spine.json.',
                                 'individuals_note': 'Individual owners of the active psychiatric hospitals are carried as CMS lists them, without street address or ZIP.',
                                 'prescribers_note': 'Every prescriber with Part D claims in 2024 whose Part D state is this jurisdiction is carried, named as CMS publishes the row; prescribers on the current federal exclusion list are joined to it by NPI only; the LEIE rows carry no name.'},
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
    _rw = {k.split('_')[0]: v for k, v in RU['national'].items() if re.match(r'N\d\d_', k)}
    _rd = {t_['id']: (t_['value'], _rw.get(t_['id'])) for t_ in b.totals if t_['id'] in ('N37', 'N38', 'N39', 'N40') and t_['value'] != _rw.get(t_['id'])}
    if _rd:
        raise core.BuildError(f'roll-up money totals differ from the key: {_rd}')
    GP = {}
    GP['outside'] = b.gap('scope_limit', 'Prescribers whose Part D state is a territory without a slice, a military address (AA, AE, AP) or not given (XX, ZZ) are carried in this roll-up, not in a state slice',
                          'they have no psychiatric hospital roster to sit beside', ['state-level views of these prescribers'], 'CMS Part D Prescribers by Provider')
    GP['state'] = b.gap('source_not_federal', 'Psychiatric places licensed only by a state, protection and advocacy reports and court-ordered competency waits are not in the federal files; each slice names them for its jurisdiction',
                        'they are state sources', ['a full national count of psychiatric places'], 'each state')
    GP['partd'] = b.gap('scope_limit', 'Medicare Part D prescriber records cover Part D claims only', 'the CMS file is built from Part D prescription drug events', ['all prescribing'], 'not public by prescriber')
    tline = lambda t_: f"- {t_['id']}. {t_['what']}: {fmtv(t_['value']) if not isinstance(t_['value'], dict) else ', '.join(f'{k} {v}' for k, v in t_['value'].items()) or 'none'} {t_['count_unit']}. Rule: {t_['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t_['doc_ids'])
    r01 = ['# 01. The record', '', '_United States roll-up of the mental health federal slices: national totals, one pinned seal per jurisdiction, and the prescribers whose Part D state has no slice. '
           'No facility rows are carried here, so nothing is counted twice beside the slices. Nothing here is graded, and nothing is put in order by its count._', '', '## Totals', '']
    r01 += [tline(t_) for t_ in b.totals]
    r01 += ['', '## Pinned slices (one per jurisdiction, in alphabetical order of the code)', '']
    for p in pins:
        r01.append(f"_{p['jurisdiction']} {NAMES[p['jurisdiction']]}: {p['bundle']}, seal {p['seal']} (sha256 of that slice's SHA256SUMS; recompute it from the slice)._")
    r01 += ['', '## Prescribers carried here', '', f"- {len(R_pd)} prescribers whose Part D state has no slice are carried as records, named as CMS publishes the row. {DI('partd')} {GI(GP['outside'])}",
            f"- National row of the CMS psychiatric quality file as published: physical restraint {IPFN.get('N HBIPS-2 Overall Rate Per 1000', '') or 'blank'} and seclusion {IPFN.get('N HBIPS-3 Overall Rate Per 1000', '') or 'blank'} hours per 1,000 patient hours. {RI(R_us)}",
            '', '## Document index', '']
    for d in sorted(b.documents, key=lambda x: x['doc_id']):
        r01.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}; {d['source_url']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
    r02 = ['# 02. Findings', '', f"- No finding definition is run in the roll-up. {GI(GP['state'])}"]
    r03 = ['# 03. Gaps and conflicts', '', '- 0 contradictions. ' + GI(sorted(b.gaps, key=lambda g: g['gap_id'])[0]['gap_id']), '']
    for g in sorted(b.gaps, key=lambda g: g['gap_id']):
        r03.append(f"- {g['gap_type']}: {g['required_item']}. Blocks: {'; '.join(g['blocks'])}. Usually from: {g['where_it_usually_comes_from']}. {GI(g['gap_id'])}")
    r04 = ['# 04. Findings packet', '', f"- No findings in the roll-up. {GI(GP['state'])}"]
    out = os.path.join(OUTP, RU['bundle_name'], 'bundle')
    return b.write(out, {'report/01-record.md': r01, 'report/02-findings.md': r02, 'report/03-gaps-and-conflicts.md': r03, 'report/04-findings-packet.md': r04},
                   {'answer_key': KEY_NOTE, 'pins': pins, 'supersedes': RU['bundle_name'].replace('-v2', '-v1'),
                    'rollup_note': 'Pins one sealed slice per jurisdiction (seal = sha256 of the slice SHA256SUMS), listed under pins in this manifest. Carries national totals and the prescribers whose Part D state is not a slice jurisdiction; no facility rows.'})


if __name__ == '__main__':
    KEY = json.load(open(INP['key']))
    if KEY['version'] != '0.3':
        raise core.BuildError('builder 0.3.0 runs against key v0.3 only')
    if KEY['template']['jurisdictions'] != JURIS:
        raise core.BuildError('jurisdictions differ from the key')
    PDB = read_partd(INP['partd'], JURIS)
    if ROLLUP:
        QC_ALL = read_qcor(INP['qcorx'], set(POS) | set(UNIT))
        print(json.dumps(build_rollup(sys.argv[sys.argv.index('--rollup') + 1], PDB, KEY), indent=1))
    else:
        sel = JURIS if len(sys.argv) < 5 or sys.argv[4] == 'ALL' else sys.argv[4].split(',')
        QC = read_qcor(INP['qcorx'], set(POS) | set(UNIT))
        for st in sel:
            res = build_state(st, QC, PDB, dict(KEY['per_jurisdiction'][st]))
            print(st, json.dumps({k: res[k] for k in ('seal', 'records', 'quotes', 'gaps', 'flags')}), flush=True)
