#!/usr/bin/env python3
"""Recount for US_PHARMACY_STATE_BUNDLES_KEY_v0.1: the expected values for one pharmacy bundle per state, counted
straight from the raw CMS files, before any national builder exists.

Alexander, 2026-12-20 23:32 UTC: "Is this statewide or is this nationwide?" Under his every-state rule (WA is the
proof set: whatever WA gets, every state gets), the lane builds one sealed bundle per state and territory in the
same shape as WA v2, plus a national roll-up. This script counts what each of those bundles must hold.

It reads only raw inputs (each checked against its pinned sha256) and two published lane files used as inputs in
their own right (the hospital key's drug-provision table and the Medicaid state totals release). It writes one
JSON file. It checks itself on WA: every WA count it makes must equal the WA v2 bundle's totals and findings.

Usage: python3 -I us_pharmacy_national_recount_v1.py <pharmacy-lane dir> <fsod zip> <hospital enrollments csv>
                                                    <qcor xlsx> <hospital key json> <open payments zip> <out json>
"""
import collections, csv, datetime, gzip, hashlib, io, json, os, re, sys, zipfile
from decimal import Decimal, ROUND_HALF_UP, getcontext

import openpyxl

getcontext().prec = 60
L, FSOD, HENR, QCOR, HKEY, OPZ, OUT = sys.argv[1:8]
RAW = os.path.join(L, 'raw-inputs', '2026-12')
csv.field_size_limit(1 << 30)
PINS = {
    os.path.join(RAW, 'cms-part-d', 'mup_dpr_ry26_p04_v20_dy24_npi.csv.gz'): '57f3d5dcb4e5e3a335399d01e064f47f527127c9b56ca4985158413780ba04a8',
    os.path.join(RAW, 'cms-nursing-homes', 'NH_HealthCitations_Nov2026.csv'): '3453fd86feb6dd016a177f68978c72ec43566ec60df6ce70ca4c7ad024785b35',
    os.path.join(RAW, 'cms-nursing-homes', 'NH_ProviderInfo_Nov2026.csv'): '7f7cbd6fb5a100d56e51bfd771c6ad8282aaebfb4e750c2d415239a64c12a69d',
    os.path.join(RAW, 'cms-owners', 'PPEF_Enrollment_Extract_2026.09.29.csv'): 'c80bda03a8328b838d001aa696d0a26d9113de305fad236fb9eaa182d756ee30',
    FSOD: '4c9f0e6c4ebfd6602dd6d891a59efeab7724ce4be5128699074fdb7729001689',
    HENR: 'd7ce302f73195b3ce6018291f3ee82af0ec026e51a3145bb9af41be8fbaa194e',
    QCOR: 'ecb3dbea',   # prefix check below (full value read from the hospital key)
    OPZ: '6d73c39493ef70ef5655921526cb9f9888101b7543c0d9d807202a9511a7dbd5',
    os.path.join(L, 'wa-2026-12-v1', 'medicaid-sdud', 'medicaid-sdud-2024-state-totals.csv'): 'cfced68fd2b3931a59b3896c6fc1a812d313b9bc8e62a7e0b7793eff72c76913',
}
OWNERS = [('hospital', 'Hospital_Owners_2026.11.12.csv', 'utf-8'), ('snf', 'SNF_All_Owners_2026.11.12.csv', 'utf-8'),
          ('hha', 'HHA_All_Owners_2026.09.29.csv', 'cp1252'), ('hospice', 'Hospice_All_Owners_2026.09.29.csv', 'cp1252'),
          ('fqhc', 'FQHC_All_Owners_2026.09.29.csv', 'cp1252'), ('rhc', 'RHC_All_Owners_2026.09.29.csv', 'cp1252')]
ENRS = {'hospital': (HENR, 'utf-8'), 'snf': (os.path.join(RAW, 'cms-enrollment', 'SNF_Enrollments_2026.11.12.csv'), 'utf-8'),
        'hha': (os.path.join(RAW, 'cms-owners', 'HHA_Enrollments_2026.09.29.csv'), 'cp1252'),
        'hospice': (os.path.join(RAW, 'cms-owners', 'Hospice_Enrollments_2026.09.29.csv'), 'cp1252'),
        'fqhc': (os.path.join(RAW, 'cms-owners', 'FQHC_Enrollments_2026.09.29.csv'), 'cp1252'),
        'rhc': (os.path.join(RAW, 'cms-owners', 'RHC_Enrollments_2026.09.29.csv'), 'cp1252')}
OWNER_PINS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'OWNER_PRESCRIBER_ID_BRIDGE_KEY_v0.1.json')))['inputs']['input_sha256']
NH_TAGS = ['0605', '0755', '0756', '0757', '0758', '0759', '0760', '0761']
GL, AF = set('GHIJKL'), set('ABCDEF')
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')   # the lane's name screen, unchanged


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


def log(*a):
    print(datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).strftime('%H:%M:%S'), *a, flush=True)


HK = json.load(open(HKEY, encoding='utf-8'))
qpin = HK['inputs']['qcor_xlsx'].split('sha256 ')[1].split()[0]
PINS[QCOR] = qpin
for p, want in PINS.items():
    got = sha(p)
    if got != want:
        raise SystemExit(f'fingerprint differs: {p}')
for k, f, _ in OWNERS:
    if sha(os.path.join(RAW, 'cms-owners', f)) != OWNER_PINS[f]:
        raise SystemExit(f'fingerprint differs: {f}')
for k, (p, _) in ENRS.items():
    if sha(p) != OWNER_PINS[os.path.basename(p)]:
        raise SystemExit(f'fingerprint differs: {p}')
log('inputs match their pins')

NHP = {}
with open(os.path.join(RAW, 'cms-nursing-homes', 'NH_ProviderInfo_Nov2026.csv'), encoding='utf-8-sig', newline='') as fh:
    for r in csv.DictReader(fh):
        NHP[r['CMS Certification Number (CCN)']] = r['State']
STATES = sorted(set(NHP.values()))
out = {'recount': os.path.basename(__file__), 'written_utc': datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds') + 'Z',
       'jurisdictions': STATES}

# 1. Part D prescribers, individuals, every state code -----------------------------------------------------------
CENT = Decimal('0.01')
cents = lambda d: str(d.quantize(CENT, rounding=ROUND_HALF_UP))


def median(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


pd_state, pd_type = {}, {}
cnt = collections.Counter()
m = {k: collections.defaultdict(dict) for k in ('M1', 'M2', 'M3')}
tal = collections.defaultdict(collections.Counter)
with gzip.open(os.path.join(RAW, 'cms-part-d', 'mup_dpr_ry26_p04_v20_dy24_npi.csv.gz'), 'rt', encoding='utf-8-sig', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['Prscrbr_Ent_Cd'] != 'I':
            continue
        st, npi = r['Prscrbr_State_Abrvtn'], r['Prscrbr_NPI']
        if npi in pd_state:
            raise SystemExit('NPI repeated in Part D')
        pd_state[npi], pd_type[npi] = st, r['Prscrbr_Type']
        cnt[st] += 1
        t = tal[st]
        if r['Opioid_Prscrbr_Rate'] != '':
            t['M1'] += 1
            m['M1'][st][npi] = Decimal(r['Opioid_Prscrbr_Rate'])
        for k, c, b in (('M2', 'Opioid_Tot_Clms', 'Opioid_Tot_Benes'), ('M3', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Tot_Benes')):
            if r[c] != '' and Decimal(r[c]) > 0:
                if r[b] == '':
                    t[k + '_blanked'] += 1
                elif Decimal(r[b]) > 0:
                    t[k] += 1
                    m[k][st][npi] = Decimal(r[c]) / Decimal(r[b])
log('part d read', sum(cnt.values()))
med = {}   # (state, type, measure) -> (n, median or '')
for k in m:
    for st, vals in m[k].items():
        g = collections.defaultdict(list)
        for npi, v in vals.items():
            g[pd_type[npi]].append(v)
        for ty, vs in g.items():
            med[(st, ty, k)] = (len(vs), cents(median(vs)) if len(vs) >= 11 else '')
out['partd'] = {st: {'prescribers': cnt[st], 'M1_shown': tal[st]['M1'], 'M2_value': tal[st]['M2'], 'M3_value': tal[st]['M3'],
                     'M2_patients_blanked': tal[st]['M2_blanked'], 'M3_patients_blanked': tal[st]['M3_blanked'],
                     'median_groups_printed': sum(1 for (s, _, _), (n, v) in med.items() if s == st and v != ''),
                     'median_groups_blank_under_11': sum(1 for (s, _, _), (n, v) in med.items() if s == st and v == '')}
                for st in sorted(cnt)}
MN = {'M1': 'opioid_prescribing_rate_cms', 'M2': 'opioid_claims_per_opioid_patient', 'M3': 'antipsychotic_ge65_claims_per_patient'}
wa_tab = sorted([ty, MN[k], str(n), v] for (s, ty, k), (n, v) in med.items() if s == 'WA')
v3 = os.path.join(L, 'wa-2026-12-v3', 'prescribers', 'wa-specialty-medians-2024.csv')
with open(v3, encoding='utf-8', newline='') as fh:
    rd = csv.reader(fh)
    next(rd)
    v3tab = sorted(list(r) for r in rd)
out['wa_medians_equal_prescriber_v3'] = wa_tab == v3tab
out['extra_codes'] = {st: cnt[st] for st in sorted(cnt) if st not in STATES}

# 2. owner roles by official ID ----------------------------------------------------------------------------------
enr = {}
for k, (p, enc) in ENRS.items():
    with open(p, encoding=enc, newline='') as fh:
        enr[k] = {r['ENROLLMENT ID']: r['CCN'] for r in csv.DictReader(fh)}
ind = {}
pacs = set()
for k, f, enc in OWNERS:
    with open(os.path.join(RAW, 'cms-owners', f), encoding=enc, newline='') as fh:
        ind[k] = [r for r in csv.DictReader(fh) if r['TYPE - OWNER'] == 'I']
    pacs |= {r['ASSOCIATE ID - OWNER'] for r in ind[k]}
pac_npi = collections.defaultdict(set)
with open(os.path.join(RAW, 'cms-owners', 'PPEF_Enrollment_Extract_2026.09.29.csv'), encoding='cp1252', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['PECOS_ASCT_CNTL_ID'] in pacs and r['NPI']:
            pac_npi[r['PECOS_ASCT_CNTL_ID']].add(r['NPI'])
roles = collections.defaultdict(list)   # npi -> [(owner file, enrollment id, ccn, role code)]
for k, f, _ in OWNERS:
    for r in ind[k]:
        for npi in pac_npi.get(r['ASSOCIATE ID - OWNER'], ()):
            if npi in pd_state:
                roles[npi].append((k, r['ENROLLMENT ID'], enr[k].get(r['ENROLLMENT ID'], ''), r['ROLE CODE - OWNER']))
out['owner_roles'] = {}
for st in sorted(cnt):
    ns = [n for n in roles if pd_state[n] == st]
    out['owner_roles'][st] = [sum(len(roles[n]) for n in ns), len(ns), len({x[2] for n in ns for x in roles[n]})]
log('owner roles', sum(len(v) for v in roles.values()))

# 3. Open Payments PY2024, joined by NPI to Part D prescribers ---------------------------------------------------
STEM = 'PGYR2024_P06302026_06032026'
g = collections.defaultdict(lambda: [0, Decimal(0), set(), set(), 0])   # state -> rows, usd, npis, companies, drug rows
per_npi_g = collections.Counter()
with zipfile.ZipFile(OPZ) as z:
    with z.open(f'OP_DTL_GNRL_{STEM}.csv') as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding='utf-8', newline=''))
        h = {c: i for i, c in enumerate(next(rd))}
        iN, iU, iC = h['Covered_Recipient_NPI'], h['Total_Amount_of_Payment_USDollars'], h['Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID']
        iD = [h[f'Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_{k}'] for k in range(1, 6)]
        for i, r in enumerate(rd):
            npi = r[iN].strip()
            st = pd_state.get(npi)
            if st is None:
                continue
            x = g[st]
            x[0] += 1
            x[1] += Decimal(r[iU]) if r[iU].strip() else 0
            x[2].add(npi)
            x[3].add(r[iC])
            if any(r[j] in ('Drug', 'Biological') for j in iD):
                x[4] += 1
            if npi in roles:
                per_npi_g[npi] += 1
            if i % 2000000 == 0:
                log('general rows', i)
    res = collections.defaultdict(lambda: [0, 0])   # state -> covered-recipient rows, investigator role rows
    with z.open(f'OP_DTL_RSRCH_{STEM}.csv') as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding='utf-8', newline=''))
        h = {c: i for i, c in enumerate(next(rd))}
        iR = h['Covered_Recipient_NPI']
        iP = [h[f'Principal_Investigator_{k}_NPI'] for k in range(1, 6)]
        for r in rd:
            rec = r[iR].strip()
            if rec in pd_state:
                res[pd_state[rec]][0] += 1
            seen = set()
            for j in iP:
                pi = r[j].strip()
                if pi in pd_state and pi not in seen:
                    seen.add(pi)
                    res[pd_state[pi]][1] += 1
    own = collections.Counter()
    with z.open(f'OP_DTL_OWNRSHP_{STEM}.csv') as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding='utf-8', newline=''))
        h = {c: i for i, c in enumerate(next(rd))}
        for r in rd:
            npi = r[h['Physician_NPI']].strip()
            if npi in pd_state:
                own[pd_state[npi]] += 1
out['open_payments'] = {st: {'general': [g[st][0], len(g[st][2]), str(g[st][1].quantize(CENT)), len(g[st][3]), g[st][4]],
                             'research_recipient_rows': res[st][0], 'research_investigator_rows': res[st][1], 'ownership_rows': own[st]}
                        for st in sorted(cnt)}
log('open payments done')

# 4. nursing-home drug citations, and CMS's own statement text (FSOD) ---------------------------------------------
cit = []
with open(os.path.join(RAW, 'cms-nursing-homes', 'NH_HealthCitations_Nov2026.csv'), encoding='utf-8', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['Deficiency Prefix'] == 'F' and r['Deficiency Tag Number'] in NH_TAGS:
            cit.append((r['State'], r['CMS Certification Number (CCN)'], r['Survey Date'], r['Deficiency Tag Number'], r['Scope Severity Code']))
fs = {}
with zipfile.ZipFile(FSOD) as z:
    for name in sorted(n for n in z.namelist() if n.endswith('.xlsx')):
        with z.open(name) as raw:
            wb = openpyxl.load_workbook(io.BytesIO(raw.read()), read_only=True)
        ws = wb[wb.sheetnames[0]]
        it = ws.iter_rows(values_only=True)
        hh = {c: i for i, c in enumerate(next(it))}
        for r in it:
            tag = str(r[hh['deficiency_tag']])
            if tag not in NH_TAGS:
                continue
            mo, dd, yy = str(r[hh['inspection_date']]).split('/')
            k = (str(r[hh['facility_id']]), f'{yy}-{mo}-{dd}', tag)
            if k in fs:
                raise SystemExit(f'FSOD key repeated: {k}')
            fs[k] = (str(r[hh['state']]), str(r[hh['scope_severity']]), str(r[hh['inspection_text']] or ''), str(r[hh['eventid']]))
        wb.close()
ck = {(c, d, t): (s, sev) for s, c, d, t, sev in cit}
out['fsod_join'] = {'citations_rows': len(cit), 'citation_keys': len(ck), 'fsod_rows': len(fs),
                    'both': len(set(ck) & set(fs)), 'citations_only': len(set(ck) - set(fs)), 'fsod_only': len(set(fs) - set(ck)),
                    'severity_agrees': sum(1 for k in set(ck) & set(fs) if ck[k][1] == fs[k][1]),
                    'state_agrees': sum(1 for k in set(ck) & set(fs) if ck[k][0] == fs[k][0])}
nh = {}
for st in STATES:
    rs = [x for x in cit if x[0] == st]
    gl = [x for x in rs if x[4] in GL]
    f2 = [x for x in rs if x[3] in ('0605', '0758') and x[4] in AF]
    txt = [fs.get((x[1], x[2], x[3]), ('', '', '', ''))[2] for x in rs]
    nh[st] = {'citations': len(rs), 'homes': len({x[1] for x in rs}),
              'by_tag': {t: sum(1 for x in rs if x[3] == t) for t in NH_TAGS},
              'g_to_l': [len(gl), len({x[1] for x in gl})],
              'g_to_l_f760': sum(1 for x in gl if x[3] == '0760'), 'g_to_l_f760_j': sum(1 for x in gl if x[3] == '0760' and x[4] == 'J'),
              'g_to_l_f758': sum(1 for x in gl if x[3] == '0758'),
              'f605_f758_a_to_f': [len(f2), len({x[1] for x in f2})], 'f605_f758_all': sum(1 for x in rs if x[3] in ('0605', '0758')),
              'fsod_text_present': sum(1 for t in txt if t.strip()), 'fsod_truncated_mark': sum(1 for t in txt if '[TRUNCATED]' in t),
              'name_screen_held': sum(1 for t in txt if HON.search(t)), 'fsod_text_chars': sum(len(t) for t in txt)}
out['nursing_homes'] = nh
log('nursing homes done')

# 5. hospital drug citations (QCOR), by State/Territory ----------------------------------------------------------
TAG2P = {t: p for p, v in HK['definitions']['drug_provisions'].items() for t in v['tags']}
PARTS = [f'Statement of Deficiency Text (Part {k})' for k in range(1, 5)]
wb = openpyxl.load_workbook(QCOR, read_only=True)
ws = wb[wb.sheetnames[0]]
it = ws.iter_rows(values_only=True)
hh = {c: i for i, c in enumerate(next(it))}
hrows = []
for r in it:
    r = list(r) + [None] * (len(hh) - len(r))
    if r[hh['Deficiency Tag']] in TAG2P:
        txt = ''.join(str(r[hh[p]]) if r[hh[p]] is not None else '' for p in PARTS)
        d = r[hh['Survey Date']]
        d = d.date().isoformat() if isinstance(d, datetime.datetime) else str(d)
        c = r[hh['CCN']]
        c = str(c).zfill(6) if isinstance(c, int) else str(c)
        hrows.append((r[hh['State/Territory']], c, str(r[hh['Survey Event ID']]), d, r[hh['Hospital Subtype']], bool(HON.search(txt))))
wb.close()
hosp = {}
for st in sorted({x[0] for x in hrows} | set(STATES)):
    rs = [x for x in hrows if x[0] == st]
    ps = [x for x in rs if x[4] == 'Psychiatric']
    hosp[st] = {'citations': len(rs), 'hospitals': len({x[1] for x in rs}), 'survey_events': len({(x[1], x[2]) for x in rs}),
                'psychiatric': [len(ps), len({x[1] for x in ps})], 'name_screen_held': sum(1 for x in rs if x[5]),
                'first_last': [min(x[3] for x in rs), max(x[3] for x in rs)] if rs else []}
out['hospitals'] = hosp
log('hospitals done')

# 6. Medicaid state totals (release file) ------------------------------------------------------------------------
sd = collections.defaultdict(lambda: [0, Decimal(0)])
with open(os.path.join(L, 'wa-2026-12-v1', 'medicaid-sdud', 'medicaid-sdud-2024-state-totals.csv'), encoding='utf-8', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['drug_group'] == 'all_drugs' and r['utilization_type'] in ('FFSU', 'MCOU') and r['quarter'] in ('1', '2', '3', '4'):
            sd[r['state']][0] += int(r['prescriptions'] or 0)
            sd[r['state']][1] += Decimal(r['total_amount_reimbursed'] or 0)
out['medicaid'] = {st: [sd[st][0], str(sd[st][1])] for st in sorted(sd)}

# 7. findings each state bundle must state -----------------------------------------------------------------------
fnd = {}
for st in STATES:
    nh_ccn = {x[1] for x in cit if x[0] == st}
    ho_ccn = {x[1] for x in hrows if x[0] == st}
    owners = [n for n in roles if pd_state[n] == st]
    f04 = sorted(n for n in owners if per_npi_g[n] > 0)
    f05 = sorted(n for n in owners if any(x[2] in (nh_ccn | ho_ccn) for x in roles[n]))
    f05_roles = [(n, x) for n in f05 for x in roles[n] if x[2] in (nh_ccn | ho_ccn)]
    fnd[st] = {'F01_homes_citations': nh[st]['g_to_l'][::-1], 'F02_homes_citations': nh[st]['f605_f758_a_to_f'][::-1],
               'F03_hospitals_citations': [hosp[st]['hospitals'], hosp[st]['citations']],
               'F04_prescribers': len(f04), 'F05_prescribers_roles_facilities': [len(f05), len(f05_roles), len({x[2] for _, x in f05_roles})],
               'both_F04_F05': len(set(f04) & set(f05))}
out['findings'] = fnd

# 8. WA check against the WA v2 bundle ---------------------------------------------------------------------------
man = json.load(open(os.path.join(L, '..', 'export-format', 'bundles', 'wa-pharmacy-lane-2026-12-v2', 'bundle', 'manifest.json')))
T = {t['id']: t['value'] for t in man['totals']}
w = 'WA'
mine = {'T01': cnt[w], 'T02': out['open_payments'][w]['general'][:4], 'T03': [tal[w]['M1'], tal[w]['M2'], tal[w]['M3']],
        'T04': out['owner_roles'][w], 'T05': [nh[w]['citations'], nh[w]['homes']], 'T06': nh[w]['g_to_l'],
        'T08': [hosp[w]['citations'], hosp[w]['hospitals'], hosp[w]['survey_events']], 'T09': hosp[w]['psychiatric'],
        'T10': out['medicaid'][w]}
out['wa_v2_check'] = {k: {'recount': v, 'wa_v2': T[k], 'equal': v == T[k]} for k, v in mine.items()}
out['wa_v2_check_all_equal'] = all(x['equal'] for x in out['wa_v2_check'].values())
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
log('written', OUT, 'WA equal to v2:', out['wa_v2_check_all_equal'], 'WA medians equal v3:', out['wa_medians_equal_prescriber_v3'])
