#!/usr/bin/env python3
"""Pharmacy lane, national releases v1: every state's prescriber, payment, owner-role, nursing-home and hospital
drug files, written in one pass over the national CMS files.

Alexander asked (2026-12-20 23:32 UTC) whether the pharmacy lane is statewide or nationwide; under his every-state
rule (WA is the proof set) each of the 53 state codes in CMS's nursing-home list gets its own release folder and
sealed bundle. Written after US_PHARMACY_STATE_BUNDLES_KEY_v0.1 was committed (atlas e0103a6).

How this differs from the key's recount, on purpose:
  - it keeps one row per prescriber, payment summary per NPI and every citation row, and counts from the files it
    wrote, read back from disk; the recount kept only per-state tallies;
  - Part D is read by column position, Open Payments per NPI (the recount summed per state as it read);
  - the owner roles come from the published national bridge file (owner PAC ID to NPI), not from the enrollment
    extract the recount reads.
The WA files must equal the WA releases already published: owner roles and hospital citations byte for byte, the
prescriber payments row for row (only the median column names change, from wa_ to state_), the specialty medians
row for row, and the nursing-home citations key for key.

What a release carries: official numbers side by side. No rank, score, ratio, difference or flag word. Prescribers
named only from Part D; patients never. CMS's statement text exactly as CMS publishes it, held where the lane's
name screen hits.

Usage: python3 -I build_us_pharmacy_releases_v1.py <key json> <pharmacy-lane dir> <fsod zip> <open payments zip>
                                                   <qcor xlsx> <out dir>
"""
import collections, csv, datetime, gzip, hashlib, io, json, os, re, sys, zipfile
from decimal import Decimal, ROUND_HALF_UP, getcontext

import openpyxl

getcontext().prec = 60
KEY, L, FSOD, OPZ, QCOR, OUT = sys.argv[1:7]
K = json.load(open(KEY, encoding='utf-8'))
E = K['expected']
ST = K['definitions']['jurisdictions']
RAW = os.path.join(L, 'raw-inputs', '2026-12')
HKEY = json.load(open(os.path.join(os.path.dirname(KEY), 'HOSPITAL_DRUG_CITATIONS_KEY_v0.1.json'), encoding='utf-8'))
csv.field_size_limit(1 << 30)
os.makedirs(OUT, exist_ok=True)
CENT, ZERO = Decimal('0.01'), Decimal(0)
MIN_N = 11
NH_TAGS = ['0605', '0755', '0756', '0757', '0758', '0759', '0760', '0761']
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')
HELD = 'held: possible personal name in the text (screen hit), not published'
PINS = {
    os.path.join(RAW, 'cms-part-d', 'mup_dpr_ry26_p04_v20_dy24_npi.csv.gz'): '57f3d5dcb4e5e3a335399d01e064f47f527127c9b56ca4985158413780ba04a8',
    os.path.join(RAW, 'cms-nursing-homes', 'NH_HealthCitations_Nov2026.csv'): '3453fd86feb6dd016a177f68978c72ec43566ec60df6ce70ca4c7ad024785b35',
    os.path.join(RAW, 'cms-nursing-homes', 'NH_ProviderInfo_Nov2026.csv'): '7f7cbd6fb5a100d56e51bfd771c6ad8282aaebfb4e750c2d415239a64c12a69d',
    FSOD: '4c9f0e6c4ebfd6602dd6d891a59efeab7724ce4be5128699074fdb7729001689',
    OPZ: '6d73c39493ef70ef5655921526cb9f9888101b7543c0d9d807202a9511a7dbd5',
    QCOR: HKEY['inputs']['qcor_xlsx'].split('sha256 ')[1].split()[0],
    os.path.join(L, 'wa-2026-12-v1', 'owner-id-bridge', 'owner-individual-pac-npi-bridge-national.csv'): 'f3e67f150bde9a55f20239f3f4857951c0ee41b92db9edbd511db9cbf4fbab69',
}
OWN_KEY = json.load(open(os.path.join(os.path.dirname(KEY), 'OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1.json'), encoding='utf-8'))
ORDER = OWN_KEY['definitions']['file_order']
OWNF = {k: v['file'] for k, v in OWN_KEY['inputs']['owner_files'].items()}
REL = {k: v['release'] for k, v in OWN_KEY['inputs']['owner_files'].items()}
ENRF = {'hospital': os.path.join(L, '..', 'atlas-mental-health', 'wa-2026-q3-v1', 'inputs', 'cms', 'hospital_enrollments_2026.11.12.csv'),
        'snf': os.path.join(RAW, 'cms-enrollment', 'SNF_Enrollments_2026.11.12.csv')}
for k in ('hha', 'hospice', 'fqhc', 'rhc'):
    ENRF[k] = os.path.join(RAW, 'cms-owners', OWN_KEY['inputs']['enrollment_files'][k]['file'])
UTF8 = {'hospital', 'snf'}
WA_REL = {'roles': os.path.join(L, 'wa-2026-12-v1', 'owner-id-bridge', 'wa-prescriber-owner-roles-official-id.csv'),
          'hosp': os.path.join(L, 'wa-2026-12-v1', 'hospitals', 'wa-hospital-drug-citations.csv'),
          'pay': os.path.join(L, 'wa-2026-12-v1', 'industry-payments', 'wa-prescriber-industry-payments-2024.csv'),
          'med': os.path.join(L, 'wa-2026-12-v3', 'prescribers', 'wa-specialty-medians-2024.csv'),
          'nh': os.path.join(L, 'wa-2026-12-v2', 'nursing-homes', 'wa-nursing-home-pharmacy-tags-citations-verbatim.jsonl')}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def log(*a):
    print(datetime.datetime.now(datetime.timezone.utc).strftime('%H:%M:%S'), *a, flush=True)


cents = lambda d: str(d.quantize(CENT, rounding=ROUND_HALF_UP))
usd = lambda s: Decimal(s) if s.strip() else ZERO


def write_csv(path, cols, rows):
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(cols)
        w.writerows(rows)


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as fh:
        rd = csv.reader(fh)
        return next(rd), [r for r in rd]


inputs_sha = {}
for p, want in PINS.items():
    inputs_sha[os.path.basename(p)] = sha(p)
    if inputs_sha[os.path.basename(p)] != want:
        raise SystemExit(f'fingerprint differs: {p}')
for k in ORDER:
    for p in (os.path.join(RAW, 'cms-owners', OWNF[k]), ENRF[k]):
        inputs_sha[os.path.basename(p)] = sha(p)
        if inputs_sha[os.path.basename(p)] != OWN_KEY['inputs']['input_sha256'][os.path.basename(p)]:
            raise SystemExit(f'fingerprint differs: {p}')
log('inputs match their pins')
sdir = lambda st: os.path.join(OUT, st.lower())
for st in ST:
    os.makedirs(sdir(st), exist_ok=True)
os.makedirs(os.path.join(OUT, 'national'), exist_ok=True)

# 1. Part D individuals, by column position ----------------------------------------------------------------------
PD_COLS = ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City']
NUM = ['Opioid_Prscrbr_Rate', 'Opioid_Tot_Clms', 'Opioid_Tot_Benes', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Tot_Benes']
who, state = {}, {}
with gzip.open(os.path.join(RAW, 'cms-part-d', 'mup_dpr_ry26_p04_v20_dy24_npi.csv.gz'), 'rt', encoding='utf-8-sig', newline='') as fh:
    rd = csv.reader(fh)
    h = {c: i for i, c in enumerate(next(rd))}
    iE, iS = h['Prscrbr_Ent_Cd'], h['Prscrbr_State_Abrvtn']
    ix = [h[c] for c in PD_COLS + NUM]
    for r in rd:
        if r[iE] == 'I':
            v = [r[i] for i in ix]
            who[v[0]] = v
            state[v[0]] = r[iS]
log('part d', len(who))
MEAS = [('opioid_prescribing_rate_cms', 'M1'), ('opioid_claims_per_opioid_patient', 'M2'), ('antipsychotic_ge65_claims_per_patient', 'M3')]
val = {m: {} for _, m in MEAS}
printed = {}
nidx = {c: len(PD_COLS) + i for i, c in enumerate(NUM)}
for npi, v in who.items():
    p = printed[npi] = {'M1': v[nidx['Opioid_Prscrbr_Rate']]}
    if p['M1'] != '':
        val['M1'][npi] = Decimal(p['M1'])
    for m, c, b in (('M2', 'Opioid_Tot_Clms', 'Opioid_Tot_Benes'), ('M3', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Tot_Benes')):
        p[m] = ''
        cl, be = v[nidx[c]], v[nidx[b]]
        if cl != '' and Decimal(cl) > 0 and be != '' and Decimal(be) > 0:
            val[m][npi] = Decimal(cl) / Decimal(be)
            p[m] = cents(val[m][npi])


def mid(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2


med = {}
for _, m in MEAS:
    groups = collections.defaultdict(list)
    for npi, x in val[m].items():
        groups[(state[npi], who[npi][4])].append(x)
    med[m] = {g: {'n': len(xs), 'median': cents(mid(xs)) if len(xs) >= MIN_N else ''} for g, xs in groups.items()}
RATE_COLS = []
for name, _ in MEAS:
    RATE_COLS += [name, f'state_specialty_median_{name}', f'state_specialty_prescribers_with_a_value_{name}']

# 2. Open Payments, per NPI -------------------------------------------------------------------------------------
STEM = 'PGYR2024_P06302026_06032026'
per = collections.defaultdict(lambda: {'g': 0, 'g_usd': ZERO, 'co': set(), 'drug': 0, 'r': 0, 'r_usd': ZERO, 'pi': 0, 'o': 0, 'o_inv': ZERO, 'o_val': ZERO})
with zipfile.ZipFile(OPZ) as z:
    with z.open(f'OP_DTL_GNRL_{STEM}.csv') as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding='utf-8', newline=''))
        h = {c: i for i, c in enumerate(next(rd))}
        iN, iU, iC = h['Covered_Recipient_NPI'], h['Total_Amount_of_Payment_USDollars'], h['Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID']
        iD = [h[f'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_{k}'] for k in range(1, 6)]
        width = len(h)
        for r in rd:
            if len(r) != width:
                raise SystemExit('general payments: a row does not have the header width')
            npi = r[iN].strip()
            if npi not in who:
                continue
            p = per[npi]
            p['g'] += 1
            p['g_usd'] += usd(r[iU])
            p['co'].add(r[iC])
            if any(r[j] in ('Drug', 'Biological') for j in iD):
                p['drug'] += 1
    log('general payments read')
    with z.open(f'OP_DTL_RSRCH_{STEM}.csv') as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding='utf-8', newline=''))
        h = {c: i for i, c in enumerate(next(rd))}
        iR, iU = h['Covered_Recipient_NPI'], h['Total_Amount_of_Payment_USDollars']
        iP = [h[f'Principal_Investigator_{k}_NPI'] for k in range(1, 6)]
        for r in rd:
            rec = r[iR].strip()
            if rec in who:
                per[rec]['r'] += 1
                per[rec]['r_usd'] += usd(r[iU])
            seen = set()
            for j in iP:
                pi = r[j].strip()
                if pi in who and pi not in seen:
                    seen.add(pi)
                    per[pi]['pi'] += 1
    with z.open(f'OP_DTL_OWNRSHP_{STEM}.csv') as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding='utf-8', newline=''))
        h = {c: i for i, c in enumerate(next(rd))}
        for r in rd:
            npi = r[h['Physician_NPI']].strip()
            if npi in who:
                per[npi]['o'] += 1
                per[npi]['o_inv'] += usd(r[h['Total_Amount_Invested_USDollars']])
                per[npi]['o_val'] += usd(r[h['Value_of_Interest']])
log('open payments read', len(per))
SUM_COLS = (PD_COLS + ['general_payment_records', 'general_payment_total_usd', 'general_paying_companies',
                       'general_records_naming_a_drug_or_biological', 'research_records_as_recipient',
                       'research_total_usd_as_recipient', 'research_records_named_as_investigator',
                       'ownership_records', 'ownership_total_invested_usd', 'ownership_value_of_interest_usd'] + RATE_COLS)


def pay_row(npi):
    p = per.get(npi)
    g = p['g'] if p else 0
    r_ = p['r'] if p else 0
    o = p['o'] if p else 0
    row = who[npi][:len(PD_COLS)] + [str(g), cents(p['g_usd']) if g else '', str(len(p['co'])) if g else '', str(p['drug']) if g else '',
                                     str(r_), cents(p['r_usd']) if r_ else '', str(p['pi'] if p else 0),
                                     str(o), cents(p['o_inv']) if o else '', cents(p['o_val']) if o else '']
    for name, m in MEAS:
        gm = med[m].get((state[npi], who[npi][4]), {'n': 0, 'median': ''})
        row += [printed[npi][m], gm['median'], str(gm['n'])]
    return row


by_state = collections.defaultdict(list)
for npi in sorted(who):
    by_state[state[npi]].append(npi)
gen_tot = {}
for st in sorted(by_state):
    rows = [pay_row(n) for n in by_state[st]]
    if st in ST:
        write_csv(os.path.join(sdir(st), f'{st.lower()}-prescriber-industry-payments-2024.csv'), SUM_COLS, rows)
        spec = []
        for name, m in MEAS:
            for (s, ty), gm in sorted(med[m].items()):
                if s == st:
                    spec.append([ty, name, gm['n'], gm['median']])
        spec.sort(key=lambda r: (r[1] != 'opioid_prescribing_rate_cms', r[1] != 'opioid_claims_per_opioid_patient', r[0]))
        write_csv(os.path.join(sdir(st), f'{st.lower()}-specialty-medians-2024.csv'), ['Prscrbr_Type', 'measure', 'prescribers_with_a_value', 'state_specialty_median'], spec)
    ns = by_state[st]
    cos = set()
    for n in ns:
        if n in per:
            cos |= per[n]['co']
    gen_tot[st] = [st, sum(per[n]['g'] for n in ns if n in per), sum(1 for n in ns if n in per and per[n]['g']),
                   cents(sum((per[n]['g_usd'] for n in ns if n in per), ZERO)), len(cos), sum(per[n]['drug'] for n in ns if n in per),
                   sum(per[n]['r'] for n in ns if n in per), sum(per[n]['pi'] for n in ns if n in per), sum(per[n]['o'] for n in ns if n in per)]
write_csv(os.path.join(OUT, 'national', 'us-prescriber-industry-payments-2024-codes-without-a-bundle.csv'), ['Prscrbr_State_Abrvtn'] + SUM_COLS,
          [[st] + pay_row(n) for st in sorted(by_state) if st not in ST for n in by_state[st]])
GT_COLS = ['state', 'general_payment_records', 'prescribers_with_a_general_record', 'general_total_usd', 'general_paying_companies',
           'general_records_naming_a_drug_or_biological', 'research_records_as_recipient', 'research_records_named_as_investigator', 'ownership_records']
write_csv(os.path.join(OUT, 'national', 'us-open-payments-totals-by-prescriber-state-2024.csv'), GT_COLS, [gen_tot[s] for s in sorted(gen_tot)])
log('prescriber files written')

# 3. owner roles, from the national bridge file -------------------------------------------------------------------
_, bridge = read_csv(os.path.join(L, 'wa-2026-12-v1', 'owner-id-bridge', 'owner-individual-pac-npi-bridge-national.csv'))
pac_npi = collections.defaultdict(set)
for r in bridge:
    pac_npi[r[0]].add(r[1])
ROLES_H = ['prescriber_npi', 'prescriber_name', 'prescriber_type', 'owner_pac_id', 'owner_name_as_published', 'names_agree',
           'owner_file', 'owner_file_release', 'enrollment_id', 'facility_ccn', 'facility_name_as_published', 'facility_city',
           'facility_enrollment_state', 'role_code', 'role_text', 'title_as_published', 'association_date', 'percentage_ownership', 'link', 'visibility']
norm = lambda f, l_: ' '.join((f + ' ' + l_).upper().split())
roles = []
for fi, k in enumerate(ORDER):
    enc = 'utf-8' if k in UTF8 else 'cp1252'
    with open(ENRF[k], encoding=enc, newline='') as fh:
        rd = csv.reader(fh)
        eh = {c: i for i, c in enumerate(next(rd))}
        enr = {r[eh['ENROLLMENT ID']]: (r[eh['CCN']], r[eh['CITY']], r[eh['ENROLLMENT STATE']]) for r in rd}
    with open(os.path.join(RAW, 'cms-owners', OWNF[k]), encoding=enc, newline='') as fh:
        rd = csv.reader(fh)
        oh = {c: i for i, c in enumerate(next(rd))}
        c = lambda r, n: r[oh[n]]
        for r in rd:
            if c(r, 'TYPE - OWNER') != 'I':
                continue
            p = c(r, 'ASSOCIATE ID - OWNER')
            for n in pac_npi.get(p, ()):
                if n not in who:
                    continue
                q = who[n]
                ccn, city, est = enr[c(r, 'ENROLLMENT ID')]
                first, midn, last = (c(r, x).strip() for x in ('FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER'))
                agree = norm(c(r, 'FIRST NAME - OWNER'), c(r, 'LAST NAME - OWNER')) == norm(q[2], q[1])
                roles.append(((n, fi, c(r, 'ENROLLMENT ID'), c(r, 'ROLE CODE - OWNER')), state[n], [
                    n, q[2] + ' ' + q[1], q[4], p, ' '.join(x for x in (first, midn, last) if x), 'yes' if agree else 'no', k, REL[k],
                    c(r, 'ENROLLMENT ID'), ccn, c(r, 'ORGANIZATION NAME'), city, est, c(r, 'ROLE CODE - OWNER'), c(r, 'ROLE TEXT - OWNER'),
                    c(r, 'TITLE - OWNER'), c(r, 'ASSOCIATION DATE - OWNER'), c(r, 'PERCENTAGE OWNERSHIP'), 'official_id_pac_npi', 'public']))
roles.sort(key=lambda t: t[0])
for st in ST:
    write_csv(os.path.join(sdir(st), f'{st.lower()}-prescriber-owner-roles-official-id.csv'), ROLES_H, [r for _, s, r in roles if s == st])
write_csv(os.path.join(OUT, 'national', 'us-prescriber-owner-roles-codes-without-a-bundle.csv'), ROLES_H, [r for _, s, r in roles if s not in ST])
log('owner roles', len(roles))

# 4. nursing-home drug citations with CMS's statement text -------------------------------------------------------
prov = {}
with open(os.path.join(RAW, 'cms-nursing-homes', 'NH_ProviderInfo_Nov2026.csv'), encoding='utf-8-sig', newline='') as fh:
    for r in csv.DictReader(fh):
        prov[r['CMS Certification Number (CCN)']] = (r['Provider Name'], r['City/Town'])
fs = {}
with zipfile.ZipFile(FSOD) as z:
    for name in sorted(n for n in z.namelist() if n.endswith('.xlsx')):
        wb = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True)
        ws = wb[wb.sheetnames[0]]
        rows = ws.iter_rows(values_only=True)
        head = list(next(rows))
        cI = {c: head.index(c) for c in ('facility_id', 'inspection_date', 'deficiency_tag', 'scope_severity', 'complaint', 'standard', 'infctrl', 'IDR', 'IIDR', 'eventid', 'inspection_text', 'state')}
        for r in rows:
            if str(r[cI['deficiency_tag']]) in NH_TAGS:
                mm, dd, yy = str(r[cI['inspection_date']]).split('/')
                fs[(str(r[cI['facility_id']]), f'{yy}-{mm}-{dd}', str(r[cI['deficiency_tag']]))] = {c: ('' if r[i] is None else str(r[i])) for c, i in cI.items()} | {'_file': name}
        wb.close()
log('fsod drug rows', len(fs))
NH_FIELDS = ['ccn', 'state', 'facility_name', 'facility_city', 'survey_date', 'tag', 'cms_tag', 'cms_scope_severity', 'deficiency_category',
             'deficiency_description', 'survey_type', 'standard_deficiency', 'complaint_deficiency', 'infection_control_deficiency',
             'citation_under_idr', 'citation_under_iidr', 'deficiency_corrected', 'correction_date', 'inspection_cycle',
             'fsod_eventid', 'fsod_workbook', 'cms_statement_text', 'cms_statement_status', 'cms_statement_has_truncated_mark']
nh_by = collections.defaultdict(list)
with open(os.path.join(RAW, 'cms-nursing-homes', 'NH_HealthCitations_Nov2026.csv'), encoding='utf-8', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['Deficiency Prefix'] != 'F' or r['Deficiency Tag Number'] not in NH_TAGS:
            continue
        ccn, d, t = r['CMS Certification Number (CCN)'], r['Survey Date'], r['Deficiency Tag Number']
        f = fs[(ccn, d, t)]
        text = f['inspection_text']
        held = bool(HON.search(text))
        nm, city = prov.get(ccn, (r['Provider Name'], r['City/Town']))
        nh_by[r['State']].append({
            'ccn': ccn, 'state': r['State'], 'facility_name': nm, 'facility_city': city, 'survey_date': d, 'tag': 'F' + t[1:] if t.startswith('0') else 'F' + t,
            'cms_tag': t, 'cms_scope_severity': r['Scope Severity Code'], 'deficiency_category': r['Deficiency Category'],
            'deficiency_description': r['Deficiency Description'], 'survey_type': r['Survey Type'], 'standard_deficiency': r['Standard Deficiency'],
            'complaint_deficiency': r['Complaint Deficiency'], 'infection_control_deficiency': r['Infection Control Inspection Deficiency'],
            'citation_under_idr': r['Citation under IDR'], 'citation_under_iidr': r['Citation under IIDR'], 'deficiency_corrected': r['Deficiency Corrected'],
            'correction_date': r['Correction Date'], 'inspection_cycle': r['Inspection Cycle'], 'fsod_eventid': f['eventid'], 'fsod_workbook': f['_file'],
            'cms_statement_text': '' if held else text, 'cms_statement_status': HELD if held else 'published',
            'cms_statement_has_truncated_mark': 'yes' if '[TRUNCATED]' in text else ''})
for st in ST:
    rows = sorted(nh_by[st], key=lambda x: (x['ccn'], x['survey_date'], x['cms_tag']))
    with open(os.path.join(sdir(st), f'{st.lower()}-nursing-home-drug-citations.jsonl'), 'w', encoding='utf-8') as fh:
        for x in rows:
            fh.write(json.dumps({k: x[k] for k in NH_FIELDS}, ensure_ascii=False, sort_keys=False) + '\n')
log('nursing homes written', sum(len(v) for v in nh_by.values()))

# 5. hospital drug citations (QCOR) ------------------------------------------------------------------------------
PROV = HKEY['definitions']['drug_provisions']
TAG2P = {t: p for p, v in PROV.items() for t in v['tags']}
PARTS = [f'Statement of Deficiency Text (Part {k})' for k in range(1, 5)]
HCOLS = ['ccn', 'facility_name', 'hospital_subtype', 'city', 'survey_event_id', 'survey_date', 'survey_type',
         'deficiency_tag', 'cms_deficiency_description', 'deficiency_tag_type', 'provision', 'statement_text', 'status']


def cell(v):
    if v is None:
        return ''
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    return str(v)


wb = openpyxl.load_workbook(QCOR, read_only=True)
ws = wb[wb.sheetnames[0]]
it = ws.iter_rows(values_only=True)
head = [cell(x) for x in next(it)]
I = {x: i for i, x in enumerate(head)}
hos = collections.defaultdict(list)
for row in it:
    r = [cell(v) for v in row] + [''] * max(0, len(head) - len(row))
    if r[I['Deficiency Tag']] not in TAG2P:
        continue
    t = ''.join(r[I[c]] for c in PARTS)
    held = bool(HON.search(t))
    hos[r[I['State/Territory']]].append([r[I['CCN']], r[I['Facility Name']], r[I['Hospital Subtype']], r[I['City']], r[I['Survey Event ID']],
                                         r[I['Survey Date']], r[I['Survey Type']], r[I['Deficiency Tag']], r[I['Deficiency Description']],
                                         r[I['Deficiency Tag Type']], TAG2P[r[I['Deficiency Tag']]], '' if held else t, HELD if held else 'published'])
wb.close()
for st in sorted(hos):
    hos[st].sort(key=lambda x: (x[0], x[5], x[4], x[7]))
for st in ST:
    write_csv(os.path.join(sdir(st), f'{st.lower()}-hospital-drug-citations.csv'), HCOLS, hos.get(st, []))
write_csv(os.path.join(OUT, 'national', 'us-hospital-drug-citations-codes-without-a-bundle.csv'), ['state'] + HCOLS,
          [[st] + r for st in sorted(hos) if st not in ST for r in hos[st]])
log('hospitals written', sum(len(v) for v in hos.values()))

# 6. read every file back and measure from it --------------------------------------------------------------------
GL, AF = set('GHIJKL'), set('ABCDEF')
measured, wa_proof = {}, {}
for st in ST:
    d = sdir(st)
    ph, pr = read_csv(os.path.join(d, f'{st.lower()}-prescriber-industry-payments-2024.csv'))
    pi_ = {c: i for i, c in enumerate(ph)}
    rh, rr = read_csv(os.path.join(d, f'{st.lower()}-prescriber-owner-roles-official-id.csv'))
    hh, hr = read_csv(os.path.join(d, f'{st.lower()}-hospital-drug-citations.csv'))
    with open(os.path.join(d, f'{st.lower()}-nursing-home-drug-citations.jsonl'), encoding='utf-8') as fh:
        nr = [json.loads(x) for x in fh]
    _, mr = read_csv(os.path.join(d, f'{st.lower()}-specialty-medians-2024.csv'))
    gl = [x for x in nr if x['cms_scope_severity'] in GL]
    f2 = [x for x in nr if x['cms_tag'] in ('0605', '0758') and x['cms_scope_severity'] in AF]
    nh_ccn, ho_ccn = {x['ccn'] for x in nr}, {x[0] for x in hr}
    ri = {c: i for i, c in enumerate(rh)}
    own_npi = {x[0] for x in rr}
    paid = {x[0] for x in pr if int(x[pi_['general_payment_records']]) > 0}
    f05_roles = [x for x in rr if x[ri['facility_ccn']] in (nh_ccn | ho_ccn)]
    f04 = own_npi & paid
    f05 = {x[0] for x in f05_roles}
    psy = [x for x in hr if x[2] == 'Psychiatric']
    measured[st] = {
        'partd': {'prescribers': len(pr), 'M1_shown': sum(1 for x in pr if x[pi_['opioid_prescribing_rate_cms']] != ''),
                  'M2_value': sum(1 for x in pr if x[pi_['opioid_claims_per_opioid_patient']] != ''),
                  'M3_value': sum(1 for x in pr if x[pi_['antipsychotic_ge65_claims_per_patient']] != ''),
                  'median_groups_printed': sum(1 for x in mr if x[3] != ''), 'median_groups_blank_under_11': sum(1 for x in mr if x[3] == '')},
        'open_payments_general': [sum(int(x[pi_['general_payment_records']]) for x in pr), len(paid),
                                  cents(sum((Decimal(x[pi_['general_payment_total_usd']]) for x in pr if x[pi_['general_payment_total_usd']]), ZERO))],
        'owner_roles': [len(rr), len(own_npi), len({x[ri['facility_ccn']] for x in rr})],
        'nursing_homes': {'citations': len(nr), 'homes': len(nh_ccn), 'g_to_l': [len(gl), len({x['ccn'] for x in gl})],
                          'f605_f758_a_to_f': [len(f2), len({x['ccn'] for x in f2})],
                          'fsod_text_present': sum(1 for x in nr if x['cms_statement_text'].strip()) + sum(1 for x in nr if x['cms_statement_status'] != 'published'),
                          'name_screen_held': sum(1 for x in nr if x['cms_statement_status'] != 'published'),
                          'fsod_truncated_mark': sum(1 for x in nr if x['cms_statement_has_truncated_mark'] == 'yes')},
        'hospitals': {'citations': len(hr), 'hospitals': len(ho_ccn), 'survey_events': len({(x[0], x[4]) for x in hr}),
                      'psychiatric': [len(psy), len({x[0] for x in psy})], 'name_screen_held': sum(1 for x in hr if x[12] != 'published')},
        'findings': {'F01_homes_citations': [len({x['ccn'] for x in gl}), len(gl)], 'F02_homes_citations': [len({x['ccn'] for x in f2}), len(f2)],
                     'F03_hospitals_citations': [len(ho_ccn), len(hr)], 'F04_prescribers': len(f04),
                     'F05_prescribers_roles_facilities': [len(f05), len(f05_roles), len({x[ri['facility_ccn']] for x in f05_roles})],
                     'both_F04_F05': len(f04 & f05)},
    }
# WA: equal to the published WA releases
d = sdir('WA')
wa_proof['owner_roles_byte_identical'] = sha(os.path.join(d, 'wa-prescriber-owner-roles-official-id.csv')) == sha(WA_REL['roles'])
wa_proof['hospital_citations_byte_identical'] = sha(os.path.join(d, 'wa-hospital-drug-citations.csv')) == sha(WA_REL['hosp'])
a_h, a = read_csv(os.path.join(d, 'wa-prescriber-industry-payments-2024.csv'))
b_h, b = read_csv(WA_REL['pay'])
wa_proof['payments_rows_identical'] = a == b
wa_proof['payments_header_differs_only_wa_to_state'] = [x.replace('state_specialty', 'wa_specialty') for x in a_h] == b_h
_, a = read_csv(os.path.join(d, 'wa-specialty-medians-2024.csv'))
_, b = read_csv(WA_REL['med'])
wa_proof['specialty_medians_rows_identical'] = sorted(a) == sorted(b)
with open(WA_REL['nh'], encoding='utf-8') as fh:
    v2keys = sorted((x['ccn'], x['survey_date'], x['cms_tag'], x['cms_scope_severity']) for x in map(json.loads, fh))
with open(os.path.join(d, 'wa-nursing-home-drug-citations.jsonl'), encoding='utf-8') as fh:
    mykeys = sorted((x['ccn'], x['survey_date'], x['cms_tag'], x['cms_scope_severity']) for x in map(json.loads, fh))
wa_proof['nursing_home_citations_same_keys_and_grades_as_v2'] = v2keys == mykeys

# 7. grade against the key ----------------------------------------------------------------------------------------
grade = {}
for st in ST:
    e, m = E['per_state'][st], measured[st]
    grade[st] = {
        'partd': all(m['partd'][k] == e['partd'][k] for k in m['partd']),
        'open_payments_general': m['open_payments_general'] == e['open_payments']['general'][:3],
        'owner_roles': m['owner_roles'] == e['owner_roles'],
        'nursing_homes': all(m['nursing_homes'][k] == e['nursing_homes'][k] for k in m['nursing_homes']),
        'hospitals': all(m['hospitals'][k] == e['hospitals'][k] for k in m['hospitals']),
        'findings': m['findings'] == e['findings'],
    }
FLAG = re.compile(r'outlier|abnormal|excessive|worst|\btop\b|bad.actor|suspicious|risk|rank|score|percentile|ratio', re.I)
heads = [SUM_COLS, ROLES_H, HCOLS, NH_FIELDS]
traps = {
    'no rank, score, ratio or flag word in any column name': not any(FLAG.search(c) for h in heads for c in h),
    'no patient, resident or beneficiary column': not any(re.search(r'patient|resident|bene', c, re.I) for h in heads for c in h if c not in RATE_COLS),
    'no median printed from fewer than 11 prescribers': all(gm['median'] == '' for m in med.values() for gm in m.values() if gm['n'] < MIN_N),
    'CMS statement text equal to the FSOD cell, held rows blank': all(
        (x['cms_statement_text'] == fs[(x['ccn'], x['survey_date'], x['cms_tag'])]['inspection_text']) if x['cms_statement_status'] == 'published' else x['cms_statement_text'] == ''
        for v in nh_by.values() for x in v),
    'every FSOD drug row used once': sum(len(v) for v in nh_by.values()) == len(fs) == E['fsod_join']['fsod_rows'],
    'codes without a bundle carried in national files': sorted(s for s in by_state if s not in ST) == sorted(E['extra_codes_prescribers']),
}
passed = sum(all(g.values()) for g in grade.values())
result = {'key': os.path.basename(KEY), 'key_version': K['key_version'], 'states_passed': passed, 'of': len(ST),
          'failed': {st: [k for k, v in g.items() if not v] for st, g in grade.items() if not all(g.values())},
          'wa_proof': wa_proof, 'traps_checked': traps, 'measured': measured, 'inputs_sha256': inputs_sha,
          'builder_sha256': sha(os.path.abspath(__file__))}
json.dump(result, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1, sort_keys=True)
files = sorted(os.path.relpath(os.path.join(dp, f), OUT) for dp, _, fs_ in os.walk(OUT) for f in fs_ if f not in ('SHA256SUMS', 'lane-result.json'))
with open(os.path.join(OUT, 'SHA256SUMS'), 'w') as fh:
    for f in files:
        fh.write(f'{sha(os.path.join(OUT, f))}  {f}\n')
log('states passed', passed, 'of', len(ST), 'wa proof', wa_proof, 'traps', all(traps.values()))
