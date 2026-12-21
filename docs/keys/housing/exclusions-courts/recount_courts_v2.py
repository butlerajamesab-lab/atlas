"""Independent recount for the housing federal-court layer, every jurisdiction (v2).
Reads only raw files: fjc_idb_civil_nos443.tsv (the nature-of-suit 443 lines of the FJC Integrated Database civil file
cv88on_0.zip, cut unchanged by filter_idb_nos_v2.py), SAM_Exclusions_Public_Extract_V2_26354.CSV, HUD
MF-Properties-with-Assistance-Sec8-Contracts1.xlsx.
Usage: python3 -I recount_courts_v2.py <nos443_tsv> <sam_csv> <mf_props_xlsx> <out_json>
Rules (written into the answer key):
  organization rule: a party name is kept only if, after the exact-name normalising and with 'ET AL' removed, it is a
    government form (US, U S, U S A, USA, or contains UNITED STATES), contains REAL ESTATE, has a token in ORG_WORDS, or
    its last token has 5+ letters and is the start of a longer ORG_WORDS word (the court file cuts names at 30 characters).
  court name key: the exact-name rule (name_key), then everything from a token ET AL or ETAL to the end removed.
  a court party is never kept unless the organization rule accepts it; names it refuses are counted, never kept.
v1 compared names by a punctuation-free token key; v2 uses the lane's exact-name rule on both sides."""
import csv, json, re, sys, collections, hashlib
from python_calamine import CalamineWorkbook
tsv, sam_csv, props_x, out = sys.argv[1:5]
DIST = {'00':'ME','01':'MA','02':'NH','03':'RI','04':'PR','05':'CT','06':'NY','07':'NY','08':'NY','09':'NY','10':'VT','11':'DE','12':'NJ',
 '13':'PA','14':'PA','15':'PA','16':'MD','17':'NC','18':'NC','19':'NC','20':'SC','22':'VA','23':'VA','24':'WV','25':'WV','26':'AL','27':'AL',
 '28':'AL','29':'FL','3A':'FL','3C':'FL','3E':'GA','3G':'GA','3J':'GA','3L':'LA','3N':'LA','36':'LA','37':'MS','38':'MS','39':'TX','40':'TX',
 '41':'TX','42':'TX','43':'KY','44':'KY','45':'MI','46':'MI','47':'OH','48':'OH','49':'TN','50':'TN','51':'TN','52':'IL','53':'IL','54':'IL',
 '55':'IN','56':'IN','57':'WI','58':'WI','60':'AR','61':'AR','62':'IA','63':'IA','64':'MN','65':'MO','66':'MO','67':'NE','68':'ND','69':'SD',
 '7-':'AK','70':'AZ','71':'CA','72':'CA','73':'CA','74':'CA','75':'HI','76':'ID','77':'MT','78':'NV','79':'OR','80':'WA','81':'WA','82':'CO',
 '83':'KS','84':'NM','85':'OK','86':'OK','87':'OK','88':'UT','89':'WY','90':'DC','91':'VI','93':'GU','94':'MP'}
ORG_WORDS = set('''LLC INC INCORPORATED CORP CORPORATION COMPANY COMPANIES LP LLP LLLP LTD LIMITED PLLC ASSN ASSOC ASSOCIATES ASSOCIATION
AUTH AUTHORITY TRUST PARTNERS PARTNERSHIP APARTMENTS APARTMENT APTS PROPERTIES PROPERTY MANAGEMENT MGMT MGT HOUSING REALTY REALTORS
HOMES CONDOMINIUM CONDOMINIUMS CONDO CONDOS HOA HOMEOWNERS HOMEOWNER COUNCIL CENTER CENTERS SERVICES SERVICE SERV GROUP HOLDINGS
INVESTMENTS INVESTMENT INVESTORS ENTERPRISES ENTERPRISE DEVELOPMENT DEVELOPERS BUILDERS CONSTRUCTION COMMUNITIES COMMUNITY RESIDENTIAL
BANCORP MORTGAGE FINANCIAL INSURANCE MUTUAL UNIVERSITY COLLEGE SCHOOL SCHOOLS DISTRICT HOSPITAL MOTEL HOTEL RESORT CASINO CLUB
RESTAURANT STORES FOUNDATION SOCIETY AGENCY DEPARTMENT DEPT COMMISSION BOARD OFFICE CITY COUNTY STATE TOWN TOWNSHIP BOROUGH
COMMONWEALTH GOVERNMENT USA HUD TOWERS GARDENS'''.split())
LONG_WORDS = sorted(w for w in ORG_WORDS if len(w) >= 6)
GOV_EXACT = {'US', 'U S', 'U S A', 'USA'}
def name_key(s):
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())
def court_key(s):
    return re.sub(r'(^| )(ET AL|ETAL)( .*)?$', '', name_key(s)).strip()
def org_tokens(s):
    return re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split()
def is_org(s):
    t = org_tokens(s)
    if not t: return False
    j = ' '.join(t)
    if j in GOV_EXACT or 'UNITED STATES' in j or 'REAL ESTATE' in j: return True
    if any(w in ORG_WORDS for w in t): return True
    last = t[-1]
    return len(last) >= 5 and any(w.startswith(last) and w != last for w in LONG_WORDS)
fp = lambda xs: hashlib.sha256('|'.join(xs).encode()).hexdigest()[:16]
lines = open(tsv, encoding='utf-8', newline='').read().split('\n')
h = lines[0].rstrip('\r').split('\t'); W = len(h)
rows = []
for ln in lines[1:]:
    if not ln: continue
    raw = ln.rstrip('\r'); p = raw.split('\t')
    if len(p) != W: p = next(csv.reader([raw], delimiter='\t', quotechar='"'))
    r = dict(zip(h, p)); r['_row_id'] = hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]; rows.append(r)
assert all(r['NOS'] == '443' for r in rows)
sam = list(csv.DictReader(open(sam_csv, newline='', encoding='utf-8', errors='replace')))
sam_org = {name_key(r['Name']) for r in sam if r['Classification'] in ('Firm', 'Special Entity Designation') and r['Name'].strip()}
xrows = CalamineWorkbook.from_path(props_x).get_sheet_by_index(0).to_python()
mh = [str(x).strip() for x in xrows[0]]
ident = lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else ('' if v is None else str(v).strip())
props = [dict(zip(mh, r)) for r in xrows[1:]]
GROUP = {**{c: 'transferred_or_remanded' for c in ('0', '1', '10', '11')}, **{c: 'dismissal' for c in ('2', '3', '12', '13', '14')},
         **{c: 'judgment' for c in ('4', '5', '6', '7', '8', '9', '15', '16', '17', '18', '19', '20')}}
JFOR = {'1': 'plaintiff', '2': 'defendant', '3': 'both', '4': 'unknown'}
def summarize(rs, st):
    term = [r for r in rs if r['STATUSCD'] != 'S']
    jud = [r for r in term if GROUP.get(r['DISP']) == 'judgment']
    gov = [r for r in rs if r['JURIS'] == '1']; govt = [r for r in gov if r['STATUSCD'] != 'S']
    org_def = {}
    for r in rs:
        if is_org(r['DEF']): org_def.setdefault(court_key(r['DEF']), []).append(r['_row_id'])
    res = {'records': len(rs), 'distinct_dockets': len({(r['DISTRICT'], r['OFFICE'], r['DOCKET']) for r in rs}),
           'terminated': len(term), 'pending': len(rs) - len(term),
           'pending_termdate_placeholder_1900': sum(1 for r in rs if r['STATUSCD'] == 'S' and r['TERMDATE'].endswith('1900')),
           'filed_on_or_after_2016_10_01': sum(1 for r in rs if r['FILEDATE'][6:] + r['FILEDATE'][:2] + r['FILEDATE'][3:5] >= '20161001'),
           'fha_section_cited': sum(1 for r in rs if r['SECTION'].strip().isdigit() and 3601 <= int(r['SECTION']) <= 3631),
           'gov_plaintiff': len(gov), 'gov_defendant': sum(1 for r in rs if r['JURIS'] == '2'),
           'filed_years': [min(r['FILEDATE'][6:] for r in rs), max(r['FILEDATE'][6:] for r in rs)] if rs else [],
           'terminated_by_group': dict(sorted(collections.Counter(GROUP.get(r['DISP'], 'missing') for r in term).items())),
           'terminated_by_disp': dict(sorted(collections.Counter(r['DISP'] for r in term).items())),
           'judgment_for': dict(sorted(collections.Counter(JFOR.get(r['JUDGMENT'], 'missing') for r in jud).items())),
           'gov_plaintiff_terminated': len(govt), 'gov_plaintiff_pending': len(gov) - len(govt),
           'gov_plaintiff_by_disp': dict(sorted(collections.Counter(r['DISP'] for r in govt).items())),
           'gov_plaintiff_judgment_for': dict(sorted(collections.Counter(JFOR.get(r['JUDGMENT'], 'missing') for r in govt if GROUP.get(r['DISP']) == 'judgment').items())),
           'defendant_names_org': sum(1 for r in rs if is_org(r['DEF'])), 'defendant_names_not_org': sum(1 for r in rs if not is_org(r['DEF'])),
           'plaintiff_names_org': sum(1 for r in rs if is_org(r['PLT'])), 'plaintiff_names_not_org': sum(1 for r in rs if not is_org(r['PLT'])),
           'records_with_docket_carried': sum(1 for r in rs if is_org(r['PLT']) or r['JURIS'] == '1'),
           'distinct_org_defendant_keys': len(org_def), 'org_defendants_fingerprint': fp(sorted(org_def)),
           'row_ids_fingerprint': fp(sorted(r['_row_id'] for r in rs))}
    if st is None: return res
    sp = [p for p in props if str(p.get('state_code') or '').strip() == st]
    own = collections.defaultdict(set); agt = collections.defaultdict(set)
    for p in sp:
        if p.get('owner_organization_name'): own[name_key(p['owner_organization_name'])].add(ident(p['property_id']))
        if p.get('mgmt_agent_org_name'): agt[name_key(p['mgmt_agent_org_name'])].add(ident(p['property_id']))
    hit_names = sorted((set(own) | set(agt)) & set(org_def))
    hit_props = sorted(set().union(*[own.get(k, set()) | agt.get(k, set()) for k in hit_names]) if hit_names else set(), key=int)
    sam_names = sorted(k for k in org_def if k in sam_org)
    ex_names = sorted((set(own) | set(agt)) & sam_org)
    ex_props = sorted(set().union(*[own.get(k, set()) | agt.get(k, set()) for k in ex_names]) if ex_names else set(), key=int)
    res.update({'court_name_hits': {'names': len(hit_names), 'as_owner_name': len(set(own) & set(org_def)), 'as_agent_name': len(set(agt) & set(org_def)),
                                    'properties': len(hit_props), 'court_records': len({x for k in hit_names for x in org_def[k]}),
                                    'names_fingerprint': fp(hit_names), 'property_ids_fingerprint': fp(hit_props)},
                'court_defendant_equal_excluded_org': {'names': len(sam_names), 'court_records': len({x for k in sam_names for x in org_def[k]}), 'names_fingerprint': fp(sam_names)},
                'hud_name_equal_excluded_org': {'names': len(ex_names), 'properties': len(ex_props), 'names_fingerprint': fp(ex_names), 'property_ids_fingerprint': fp(ex_props)},
                'properties': len(sp)})
    return res
by = collections.defaultdict(list)
for r in rows: by[DIST[r['DISTRICT']]].append(r)
res = {'files': {'nos443_rows': len(rows), 'rows_needing_quote_aware_split': sum(1 for ln in lines[1:] if ln and len(ln.rstrip('\r').split('\t')) != W),
                 'sam_org_name_keys': len(sam_org), 'mf_properties': len(props), 'districts': len({r['DISTRICT'] for r in rows}), 'jurisdictions': len(by)},
       'national': summarize(rows, None), 'states': {st: summarize(rs, st) for st, rs in sorted(by.items())}}
json.dump(res, open(out, 'w'), indent=1, sort_keys=True)
print(json.dumps(res['files'])); print('NATIONAL', json.dumps(res['national'])); print('WA', json.dumps(res['states']['WA']))
tot = collections.Counter()
for v in res['states'].values():
    tot['records'] += v['records']; tot['court_name_hit_names'] += v['court_name_hits']['names']; tot['court_name_hit_props'] += v['court_name_hits']['properties']
    tot['def_eq_sam'] += v['court_defendant_equal_excluded_org']['names']; tot['hud_eq_sam_names'] += v['hud_name_equal_excluded_org']['names']; tot['hud_eq_sam_props'] += v['hud_name_equal_excluded_org']['properties']
print('SUM', dict(tot))
