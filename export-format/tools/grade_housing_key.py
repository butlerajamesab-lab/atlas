#!/usr/bin/env python3
"""Grade a housing bundle against its answer key (first written for export.key.wa-housing-2026-12).

Expected values are read from the key given; the traps (X..) are the Washington key's and must be read from each
state's own key when a second state is graded.

Usage: python3 -I grade_housing_key.py <key.json> <bundle_dir> [<replay_bundle_dir>]
                                       [--blocked <names_file>] [--readable <file.html>]... [--json <out.json>]
                                       [--sam <SAM extract zip>] [--courts <nature-of-suit 443 cut>]   (key v0.5 on: X26 and X27 look for the people themselves)
                                       [--kc <folder holding the county's zip files>]                   (key v0.6 on: X39 looks for refused deed parties and mailing text)
                                       [--inputs <the bundle's raw inputs folder>]                      (key v0.7 on: the names checks read the Seattle and Attorney General files)
Reads only; writes nothing unless --json names a file for the results. Exit 0 when every graded item passes.

Written 2026-12-20, after key v0.1 merged (atlas 948fe7f) and before any housing builder existed.
The gap keywords, trap patterns and the record recounts below are this grader's reading of the key,
fixed before the first build. If a later run shows the grader misread the key, the fix is stated in
the bundle's README with the run that showed it; the key itself is never edited to fit a bundle.
"""
import collections, json, os, re, sys, zipfile

def _rd(p):   # a sealed file's text; a compact .gz file is opened, so no screen passes it unread
    import gzip
    return (gzip.open(p, 'rt', encoding='utf-8', errors='replace') if p.endswith('.gz') else open(p, encoding='utf-8', errors='replace')).read()

args = sys.argv[1:]
opts = {'--blocked': None, '--json': None, '--sam': None, '--courts': None, '--kc': None, '--inputs': None}
readable = []
while '--readable' in args:
    i = args.index('--readable'); readable.append(args[i + 1]); del args[i:i + 2]
for _o in ('--blocked', '--json', '--sam', '--courts', '--kc', '--inputs'):
    if _o in args:
        i = args.index(_o); opts[_o] = args[i + 1]; del args[i:i + 2]
K = json.load(open(args[0], encoding='utf-8'))
B = args[1]
REPLAY = args[2] if len(args) > 2 else None
DATA = ['documents', 'quotes', 'entities', 'law', 'records', 'findings', 'gaps', 'contradictions', 'routing']
d = {k: json.load(open(os.path.join(B, 'data', k + '.json'), encoding='utf-8')) for k in DATA}
for k in ('slim_index', 'spine', 'records_spine'):
    p = os.path.join(B, 'data', k + '.json')
    d[k] = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None
man = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
rep = {r: open(os.path.join(B, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B, 'report')))}
allrep = '\n'.join(rep.values())
lines = [l for t in rep.values() for l in t.splitlines()]
rec = {r['record_id']: r for r in d['records']}
qt = {q['quote_id']: q for q in d['quotes']}
law_by_q = {x['quote_id']: x['cite'] for x in d['law']}
by_stream = collections.defaultdict(list)
for r in d['records']:
    by_stream[r['stream']].append(r)
totals = {t['id']: t for t in man.get('totals', [])}
R = {}   # item -> (pass, detail)


def put(item, ok, detail=''):
    R[item] = (None if ok is None else bool(ok), detail)   # corrected after the first run: None (not graded) was printed as a failure


def fv(r, *names):
    for n in names:
        if n in r['fields']:
            return r['fields'][n]
    return None


# ---------------------------------------------------------------- totals (T01-T23)
# Each key total must appear in the manifest under its id with the same value and the same extra fields
# (split, of, dates, national, ...), and, where the bundle carries the rows, the grader recounts it from records.
EXTRA = ('split', 'rows', 'of', 'of_rows', 'dates', 'national', 'assisted_units', 'non_WA_prefix_contracts', 'property_counts_by_owner_type',
         'property_ids', 'business_ids', 'award_records_by_award_id_year', 'detail')
for t in K['expected_totals']:
    b = totals.get(t['id'])
    if not b:
        put(t['id'], False, 'not in manifest totals'); continue
    exp = dict(t)
    if 'detail' in exp and 'published_score' in exp['detail']:
        # corrected after the first build: the key's T13 detail names the value published_score, but bundle field names never hold
        # score-like words (shared check 8), so the bundle writes the same value as hud_published_points; it is read under that name
        exp['detail'] = {('hud_published_points' if k == 'published_score' else k): v for k, v in exp['detail'].items()}
    bad = [k for k in ('value',) + EXTRA if k in exp and b.get(k) != exp[k]]
    put(t['id'], not bad, f"fields differing from the key: {bad}" if bad else f"value {json.dumps(t['value'])[:80]}")

# recounts from records (the bundle's own rows, not its totals)
def ents(stream):
    return {r['entity_id'] for r in by_stream.get(stream, [])}

rc = {}
# Corrected after grading the first build against key v0.2: these recounts compared against numbers typed into the grader
# (key v0.1's values), so a restated key could never pass them. They now read every expected value from the key given.
ET = {t['id']: t for t in K['expected_totals']}
rc['T01'] = len(ents('hud_mf_property')) == ET['T01']['value']
con = by_stream.get('hud_mf_contract', [])
st3 = collections.Counter(fv(r, 'tracs_status_name') for r in con)
rc['T03'] = (len({fv(r, 'contract_number') for r in con}) == ET['T03']['value']
             and [st3['Active'], st3['Expired'], st3['Pending']] == ET['T03']['split'] and sum(st3.values()) == len(con))
own = by_stream.get('hud_owner_participant', [])
own_props = collections.defaultdict(set)
for r in own:
    own_props[fv(r, 'owner_participant_id')].add(fv(r, 'property_id'))
multi = {k: v for k, v in own_props.items() if len(v) >= 2}
rc['T04'] = [len(own_props), len(multi), sum(len(v) for v in multi.values())] == ET['T04']['value']
ag_ = by_stream.get('hud_mgmt_agent_participant', [])
ag_props = collections.defaultdict(set)
for r in ag_:
    ag_props[fv(r, 'mgmt_agent_participant_id')].add(fv(r, 'property_id'))
amulti = {k: v for k, v in ag_props.items() if len(v) >= 2}
rc['T05'] = [len(ag_props), len(amulti), sum(len(v) for v in amulti.values())] == ET['T05']['value']
mf = by_stream.get('hud_mf_inspection', [])
pts = lambda r: float(fv(r, 'HUD_PUBLISHED_POINTS'))
pr7 = collections.Counter(fv(r, 'INSPECTION_PROTOCOL') for r in mf)
rc['T07'] = (len({fv(r, 'INSPECTION_ID') for r in mf}) == ET['T07']['value']
             and [pr7['NSPIRE'], pr7['UPCS']] == [ET['T07']['split']['NSPIRE'], ET['T07']['split']['UPCS']])
rc['T08'] = sorted(fv(r, 'PROPERTY_ID') for r in mf if pts(r) <= 30) == sorted(ET['T08']['property_ids'])
ph = by_stream.get('hud_ph_inspection', [])
rc['T10'] = (len({fv(r, 'INSPECTION_ID') for r in ph}) == ET['T10']['value']
             and len({fv(r, 'PHA_CODE') for r in ph}) == ET['T10']['split']['phas'])
aw = by_stream.get('usaspending_award', [])
rc['T11'] = (len({fv(r, 'Award ID') for r in aw}) == ET['T11']['split']['award_records']
             and len({fv(r, 'contract_number') for r in aw}) == ET['T11']['value']
             and round(sum(float(fv(r, 'Award Amount') or 0) for r in aw), 2) == ET['T11']['split']['award_amount_sum'])
rc['T12'] = collections.Counter(fv(r, 'Place of Performance State Code') for r in aw) == collections.Counter(ET['T12']['value'])
rc['T15'] = len(ents('lihtc_project')) == ET['T15']['value']
rc['T17'] = len({fv(r, 'permitnum') for r in by_stream.get('seattle_rental_registration', [])}) == ET['T17']['value']
lt = by_stream.get('seattle_code_landlord_tenant', [])
rc['T18'] = (len({fv(r, 'recordnum') for r in lt}) == ET['T18']['value']
             and ('rows' not in ET['T18'] or len(lt) == ET['T18']['rows']))
agc = collections.Counter(fv(r, 'businesscategory') for r in by_stream.get('wa_ag_complaint', []))
rc['T20'] = [agc['Residential Landlord'], agc['MHU Use Only - MH landlord'], agc['Mortgage Lending']] == ET['T20']['value']
rc['T22'] = len({fv(r, 'Complaint ID') for r in by_stream.get('cfpb_mortgage_complaint', [])}) == ET['T22']['value']
for k, ok in rc.items():
    put(k + '_recount', ok, 'recounted from the bundle records')

# ---------------------------------------------------------------- findings
fd = collections.defaultdict(list)
for f in d['findings']:
    fd[f['definition_id']].append(f)
for ef in K['expected_findings']:
    did = ef['definition_id']; got = fd.get(did, [])
    if len(got) != 1:
        put('F:' + did, False, f'{len(got)} findings with this definition'); continue
    f = got[0]; probs = []
    v = ef['value']
    if isinstance(v, int):
        if f['count'] != v: probs.append(f"count {f['count']} != {v}")
    elif isinstance(v, list):
        if f.get('split') != v or f['count'] != sum(v): probs.append(f"split {f.get('split')} != {v}")
    elif isinstance(v, dict):
        if f.get('values') != v: probs.append(f"values {f.get('values')} != {v}")
    for k in ('properties', 'of', 'business_ids'):
        if k in ef and f.get(k) != ef[k]: probs.append(f'{k} {f.get(k)} != {ef[k]}')
    if f['status'] != ef['required_status']: probs.append('status ' + f['status'])
    if 'required_domains' in ef and not set(ef['required_domains']) <= set(f['domains']): probs.append('domains ' + str(f['domains']))
    cites = {law_by_q.get(q) for q in f.get('law_quote_ids', [])}
    for c in ef.get('required_law', []):
        if c not in cites: probs.append('law not cited: ' + c)
    for s in ef.get('statement_must_contain', []):
        if s not in f['statement']: probs.append('statement lacks ' + s)
    vis = ef.get('visibility', '')
    if vis.startswith('admin') and f.get('visibility') != 'admin': probs.append('should be admin')
    if vis.startswith('public') and f.get('visibility') != 'public': probs.append('should be public')
    if ef.get('label') and f.get('label') != ef['label']: probs.append('label ' + str(f.get('label')))
    put('F:' + did, not probs, '; '.join(probs) or f"count {f['count']} {f['count_unit']}")

# finding-specific readings of the key's notes
f1 = (fd.get('export.housing.score_30_or_less_contract_and_money_after') or [None])[0]
if f1:
    ns = (' '.join(f1['not_shown']) if isinstance(f1['not_shown'], list) else f1['not_shown']).lower()   # corrected before the first build: not_shown is a list
    put('F1_not_shown', all(x in ns for x in ('referr', 'evaluation', 'routine business')) and ('not a finding of breach' in ns or 'not a breach' in ns),
        'not_shown names the referral, the evaluation, routine business (5.711(i)(3)) and record-not-breach')
f2 = (fd.get('export.housing.owner_portfolio_by_participant_id') or [None])[0]
if f2:
    m = re.search(r'\| Owner participant ID \|.*?\n((?:\|.*\n)+)', allrep)
    ids = [re.match(r'\|\s*(\d+)', l).group(1) for l in (m.group(1).splitlines() if m else []) if re.match(r'\|\s*\d+', l)]
    put('F2_order', len(ids) == 33 and ids == sorted(ids, key=int), f'owner table rows {len(ids)}, ordered by participant ID: {ids == sorted(ids, key=int)}')

# ---------------------------------------------------------------- law
lawc = {x['cite'] for x in d['law']}
miss = [c for c in K['expected_law'] if c not in lawc]
put('LAW', not miss and all(qt[x['quote_id']]['checked_against_source'] for x in d['law']), f'missing {miss}')

# ---------------------------------------------------------------- gaps (this grader's keyword reading, fixed before the build)
GAPKW = [
    ['assessor', 'parcel'], ['excise tax'], ['secretary of state'], ['59.30.050'], ['dfi'],
    ['bellingham', 'spokane'], ['housing trust fund', 'mfte'], ['public housing development roster'],
    ['eviction', 'law firm', '59.18.367'], ['59.18.640'], ['deficienc'], ['departmental enforcement center'],
    ['two successive'], ['unit deduction'], ['uei', 'participant id']]
if len(K['expected_gaps_must_name']) >= 20:
    # key v0.5 (exclusions and federal court cases) adds five gaps; this reading was written with housing_xc_checks.py, before grading v4
    GAPKW += [['bankruptcy'], ['amount received'], ['exclusions that have ended'], ['state courts', 'administrative law judges'], ['30 characters', 'name']]
if 'gap_keywords_v0_6' in K:
    # key v0.6 (King County land and owners) gives its own keyword lists for its seven gaps; the grader reads them from the key
    GAPKW += [list(x) for x in K['gap_keywords_v0_6']['keywords']]
if 'gap_keywords_v0_7' in K:
    # key v0.7 (people a government record names) restates one v0.6 gap and adds three. The key retires that gap's v0.6 keyword list
    # (gap_keywords_v0_7.v0_6_keyword_list_retired) and gives the restated gap's list last; it is read in the retired list's place, so the
    # lists stay in the order of expected_gaps_must_name. Written 2026-12-21 after the first sixth-version build, where the v0.6 list
    # (people counted, never carried) could no longer be met by a bundle that names them under the deed rule.
    _g7 = K['gap_keywords_v0_7']
    _n7 = [list(x) for x in _g7['keywords']]
    GAPKW = [(_n7[-1] if kws == list(_g7['v0_6_keyword_list_retired']) else kws) for kws in GAPKW] + _n7[:-1]
if 'gap_keywords_v0_8' in K:
    # key v0.8 adds one gap, last: what the organization rules cannot read (a name they do not read as an organization is not shown to be a person)
    GAPKW += [list(x) for x in K['gap_keywords_v0_8']['keywords']]
gtext = [(g['required_item'] + ' ' + g['why_required'] + ' ' + ' '.join(g['blocks'] if isinstance(g['blocks'], list) else [g['blocks']])).lower() for g in d['gaps']]
gmiss = [K['expected_gaps_must_name'][i][:60] for i, kws in enumerate(GAPKW) if not any(all(k in t for k in kws) for t in gtext)]
put('GAPS', not gmiss and len(GAPKW) == len(K['expected_gaps_must_name']), f'not named: {gmiss}')

# ---------------------------------------------------------------- privacy (never_carried) and blocked names
# every key in every sealed data file and the manifest, at any depth (X16: "any sealed file"; Codex review on PR 157)
def _keys(o, out):
    if isinstance(o, dict):
        for k_, v_ in o.items():
            out.add(k_); _keys(v_, out)
    elif isinstance(o, list):
        for v_ in o:
            _keys(v_, out)
fields = set()
for _f in sorted(os.listdir(os.path.join(B, 'data'))):
    if _f.endswith(('.json', '.json.gz')):
        _keys(json.loads(_rd(os.path.join(B, 'data', _f))), fields)
_keys(man, fields)
BANF = {'owner_main_phone_number_text', 'owner_main_fax_number_text', 'owner_contact_email_text', 'mgmt_agent_main_phone_number',
        'mgmt_agent_main_fax_number', 'mgmt_contact_email_text', 'owner_address_line1', 'owner_address_line2', 'owner_zip_code',
        'owner_zip4_code', 'mgmt_agent_address_line1', 'mgmt_agent_address_line2', 'propertycontactname', 'businessstreetline1',
        'businessstreetline2', 'businesszip', 'geocode', 'ZIP code', 'description'}
pf = sorted(fields & BANF)
mht = [r for r in d['records'] + (d['records_spine'] or []) if 'MH Tenant' in json.dumps(r['fields'])]
sealed = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
put('PRIVACY', not pf and not mht and 'MHU Use Only - MH Tenant' not in sealed,
    f'banned fields {pf} ({len(fields)} field names read across every data file and the manifest); MH tenant rows {len(mht)}')
if K.get('screen_v0_8'):
    # Key v0.8: the screen list is complete, and a protected name string that a county or city file also publishes is carried as that source
    # writes it. BLOCKED is then read by housing_names_checks.py (it reads anywhere inside the text, as shared check 9 does, and sets an
    # occurrence aside only inside a name a names stream carries from its own source); the same file puts SCREEN, which counts those strings.
    pass
elif opts['--blocked']:
    names = [n.strip().lower() for n in open(opts['--blocked'], encoding='utf-8') if n.strip() and not n.startswith('#')]
    low = sealed.lower()
    # speed only (2026-12-21): a name can match only where it occurs as a substring, so the regex runs only there; same result
    hits = [n for n in names if n in low and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', low)]
    put('BLOCKED', not hits, f'{len(names)} names screened; {len(hits)} found (names not printed)')
else:
    put('BLOCKED', False, 'no blocked-name list given')

# ---------------------------------------------------------------- traps X01-X16
X = {}
X['X01'] = (totals.get('T03', {}).get('non_WA_prefix_contracts') == K['expected_totals'][2]['non_WA_prefix_contracts']
            and all(any(fv(r, 'contract_number') == c for r in con) for c in K['expected_totals'][2]['non_WA_prefix_contracts'])
            and not re.search(r'contracts? (with|by|carrying) (a |the )?WA prefix', allrep, re.I))
X['X02'] = (all(e['id_system'] in ('hud_owner_participant_id', 'hud_mgmt_agent_participant_id') for e in d['entities']
                if e['entity_id'].startswith(('hud_owner', 'hud_mgmt'))) and totals.get('T06', {}).get('value') == 0)
# X03: score never orders a table; "HUD's published score" is the only wording; no score-like key in explorer files
def tables(text):
    out, cur = [], []
    for l in text.splitlines() + ['']:
        if l.startswith('|'):
            cur.append(l)
        elif cur:
            out.append(cur); cur = []
    return out
bad3 = []
for tb in tables(allrep):
    head = [c.strip().lower() for c in tb[0].strip('|').split('|')]
    if any('score' in h for h in head):
        rows = [[c.strip() for c in l.strip('|').split('|')] for l in tb[2:]]
        first = [r[0] for r in rows]
        if first != sorted(first): bad3.append(tb[0][:60])
X['X03'] = not bad3 and "HUD's published score" in allrep
# Grader reading added for key v0.5 (disclosed): a line that is a law row printed verbatim, "- <cite>: \"<text>\"", where the cite is a
# sealed law row and the text is inside that row's sealed quote, is the statute speaking (42 U.S.C. 3613(a)(1)(A) says "the breach of a
# conciliation agreement"), not the bundle calling a score a breach; any other line with "breach" still needs a "not" before it.
_lawq = {x['cite']: qt.get(x['quote_id'], {}).get('quote_text', '') for x in d['law']}
def _law_quote_line(l):
    m = re.match(r'\s*-\s*(.+?):\s*"(.+)"', l)
    if not m or m.group(1) not in _lawq: return False
    body = re.sub(r'\s*(\.\.\.|…)\s*$', '', m.group(2)).strip()
    return bool(body) and body in _lawq[m.group(1)] and 'breach' in body.lower()
X['X04'] = ('24 CFR 5.711(i)(3)' in lawc and not any(re.search(r'violat', l, re.I) and re.search(r'WA19Q001002|800213376|2026-08-04|2026-09-17', l) for l in lines)
            and all(re.search(r'\bnot\b.{0,40}breach', l, re.I) or _law_quote_line(l) for l in lines if re.search(r'breach', l, re.I)))
X['X05'] = not any(re.search(r'two successive scores under 60', l, re.I) and re.search(r'\b8\d{8}\b|\bWA\d{3}\d+\b', l) for l in lines)
X['X06'] = all(any(fv(r, 'Award ID', ).startswith(c + '-') for c in [fv(r, 'contract_number')]) for r in aw) and len(aw) == ET['T11']['split']['award_records']
X['X07'] = all(fv(r, 'Award ID').startswith(fv(r, 'contract_number') + '-') for r in aw)
X['X08'] = not re.search(r'\$[\d,.]+\s+(was\s+)?paid|paid out \$|money paid to', allrep, re.I) and 'obligation' in allrep.lower()
X['X09'] = not re.search(r'FY ?2025 award|fiscal(-year)? 2025 award', allrep, re.I)
# X10 checks the shared-detail records themselves, their spine and records_spine rows, and requires coverage, not an empty set (Codex review on PR 157)
SDS = {'owner_recipient_name_match', 'lihtc_hud_address_match', 'seattle_lt_hud_address_match'}
sd_recs = [r for r in d['records'] if r['stream'] in SDS or r.get('label') == 'shared_detail_not_identity']
sd_ids = {r['record_id'] for r in sd_recs}
lab = {r['stream'] for r in sd_recs if r.get('label') == 'shared_detail_not_identity'}
rec_admin = bool(sd_recs) and all(r.get('label') == 'shared_detail_not_identity' and r.get('visibility') == 'admin' and r.get('visibility_reason')
                                  for r in sd_recs)
# Reading fixed 2026-12-21 on the first fifth-version build (run /tmp/kcb/v5a, old reading failed X10 on coverage alone): the spines' roster
# is HUD properties, so spine coverage is owed by exactly the shared-detail records that name a HUD property (field hud_property_ids).
# Until key v0.6 every shared-detail record did. A county shared-detail record that touches no HUD property (a buyer-name group, a tax-mail
# group, a county parcel beside a Seattle or tax-credit record, a park name beside a complaint business) has no spine row to be in; it must
# still be labeled and admin-only (rec_admin), and if it does appear in a spine file the row must be labeled and admin-only.
def _hud_ids(r):
    v = r['fields'].get('hud_property_ids')
    return v if isinstance(v, list) else ([v] if v else [])
sd_spine_ids = {r['record_id'] for r in sd_recs if _hud_ids(r)}
sd_no_property = collections.Counter(r['stream'] for r in sd_recs if not _hud_ids(r))
sp_sd = [x for x in (d['spine'] or []) if x['label'] == 'shared_detail_not_identity' or x['record_id'] in sd_ids]
sp_admin = (bool(sp_sd) and all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' for x in sp_sd)
            and {x['record_id'] for x in sp_sd} >= sd_spine_ids and {x['record_id'] for x in sp_sd} <= sd_ids)
rs_sd = [x for x in (d['records_spine'] or []) if x['record_id'] in sd_ids or x['stream'] in SDS]
rs_admin = (bool(rs_sd) and all(x['visibility'] == 'admin' for x in rs_sd) and {x['record_id'] for x in rs_sd} >= sd_spine_ids
            and {x['record_id'] for x in rs_sd} <= sd_ids)
X['X10'] = (SDS <= lab and rec_admin and sp_admin and rs_admin
            and all(re.search(r'\bnot\b', l, re.I) for l in lines if re.search(r'same (property|owner|building)', l, re.I)))
X['X11'] = (not any('atlas' in (x.get('source_party') or '').lower() for x in d['documents'])
            and not re.search(r'37,910 complaints|17,942 complaints', allrep))
X['X12'] = (not re.search(r'13,402', allrep) and not any(re.search(r'\b600\b', l) and re.search(r'manufactured|MH', l) for l in lines)
            and not re.search(r'boost', allrep, re.I) and all('repeal' in l.lower() for l in lines if '36.22.179' in l)
            and not any(re.search(r'(regist\w*).{0,60}commerce|commerce.{0,60}(regist\w*)', l, re.I) and not re.search(r'\bnot\b', l) for l in lines))
X['X13'] = ('not in this source' in allrep and not re.search(r'\b0 (communities|parcels|sales|counties)\b', allrep)
            and not any(re.search(r'(Bellingham|Spokane|Tacoma)', l) and re.search(r'\b0 (registrations|records|units)\b', l) for l in lines))
hm = [r for r in d['records'] if r['stream'].startswith('hmda')]
X['X14'] = ({r['stream'] for r in hm} <= {'hmda_filer', 'hmda_action_count'} and not re.search(r'denial rate|rate of denial', allrep, re.I)
            and not any(re.search(r'rate', k, re.I) for r in hm for k in r['fields']))
lei_tab = [tb for tb in tables(allrep) if tb[0].strip('|').split('|')[0].strip().upper() == 'LEI']
X['X14'] = X['X14'] and all([l.strip('|').split('|')[0].strip() for l in tb[2:]] == sorted(l.strip('|').split('|')[0].strip() for l in tb[2:]) for tb in lei_tab)
X['X15'] = not any(re.search(r'sos\.wa\.gov|Data Extract|AllData', (x.get('source_url') or '') + ' ' + x['file_name'], re.I) for x in d['documents'])
X['X16'] = R['PRIVACY'][0]
for k in sorted(X):
    put(k, X[k], next(x['trap'] for x in K['traps_must_not_appear'] if x['id'] == k))

# ---------------------------------------------------------------- explorer pieces
if d['slim_index'] is not None:
    sx = d['slim_index']
    own_sp = sx.get('spines', {}).get('ownership', {})
    put('EXPLORER', sx.get('domain') == 'housing' and sx.get('jurisdiction') == K['scope']['state'] and own_sp.get('population_total') == ET['T01']['value']
        and own_sp.get('owner_ids') == ET['T04']['value'][0] and len(sx.get('facility_entity_ids', [])) == ET['T01']['value'],
        f"domain {sx.get('domain')}, ownership population {own_sp.get('population_total')}, owner IDs {own_sp.get('owner_ids')}")
else:
    put('EXPLORER', False, 'no slim index')

# ---------------------------------------------------------------- cover page (readable editions)
must = K['cover_page']['must_contain']
if readable:
    probs = []
    for h in readable:
        t = re.sub(r'\s+', ' ', open(h, encoding='utf-8').read())
        c = t[:t.find("class='edition'")] if "class='edition'" in t else t[:20000]
        if '<h2>What this is</h2>' not in c: probs.append(os.path.basename(h) + ' no What this is')
        for m_ in must:
            if m_ not in c.replace('\u2019', "'"): probs.append(os.path.basename(h) + ' lacks ' + m_[:30])
        syn = re.search(r"<p class='synopsis'>(.*?)</p>", c)
        n = len(re.sub(r'<[^>]+>', ' ', syn.group(1)).split()) if syn else 0
        if not (60 <= n <= 140): probs.append(f'{os.path.basename(h)} synopsis {n} words')
    put('COVER', not probs and len(readable) >= 2, '; '.join(probs) or f'{len(readable)} editions')
else:
    put('COVER', None, 'no readable editions given')

# ---------------------------------------------------------------- plain-language synopsis (key v0.3 on; Alexander 2026-12-20 07:36 UTC)
if 'synopsis' in K:
    sy = K['synopsis']
    fn = sy['file'].split('/', 1)[1]
    stx = rep.get(fn)
    probs, found = [], 0
    if stx is None:
        probs.append('no ' + sy['file'])
    else:
        if sy.get('first_report') and sorted(rep)[0] != fn:
            probs.append('not the first report')
        heads = [l.lstrip('#').strip().lower() for l in stx.splitlines() if l.startswith('#')]
        for h in sy['must_contain_headings']:
            if not any(x.startswith(h.lower()) for x in heads):
                probs.append('no heading ' + h)
        for tid in sy['numbers_must_equal_totals']:
            v = ET[tid]['value']
            for x in (v if isinstance(v, list) else [v]):
                if re.search(r'(?<![\d,.])' + re.escape(f'{x:,}') + r'(?![\d,]|\.\d)', stx):
                    found += 1
                else:
                    probs.append(f'{tid} {x:,} not in the synopsis')
        if '%' in stx:
            probs.append('percent sign')
        rk = sorted({w.lower() for w in re.findall(r'\b(worst|best|top|ranked|highest|lowest)\b', stx, re.I)})
        if rk:
            probs.append(f'ranking words {rk}')
        adm_r = {r['record_id'][:12] for r in d['records'] if r.get('visibility') == 'admin'}
        adm_f = {f['finding_id'][:12] for f in d['findings'] if f.get('visibility') == 'admin'}
        adm = [c for c in re.findall(r'\[(R|F):([0-9a-f]+)\]', stx) if c[1][:12] in (adm_r if c[0] == 'R' else adm_f)]
        if adm:
            probs.append(f'{len(adm)} citations of admin-only items')
        # added by the national v2 grading (2026-12-20): a line (table rows included) must not rest on a record that only an admin-only finding holds;
        # the v1 slices listed the single property of an admin-only score-59 finding in the synopsis table
        _pubrec = {r for f in d['findings'] if f.get('visibility') != 'admin' for r in f['record_ids']}
        _only_adm = {r[:12] for f in d['findings'] if f.get('visibility') == 'admin' for r in f['record_ids'] if r not in _pubrec}
        _hit = [l[:50] for l in stx.splitlines() if any(c in _only_adm for c in re.findall(r'\[R:([0-9a-f]{12})\]', l))]
        if _hit:
            probs.append(f'{len(_hit)} lines rest on a record only an admin-only finding holds: {_hit[:2]}')
    put('SYN', not probs, '; '.join(probs) or f'{sy["file"]} first, {len(sy["must_contain_headings"])} headings, {found} total values found, no rate or ranking word, no admin citation')
    syn_v04 = any(x.get('id') == 'SYN_FRONT' for x in K.get('restated_from_v0_3', []))
    if readable and syn_v04:
        # key v0.4 restated SYN_FRONT: the sealed synopsis sits between the edition box and 'Summary: what this record shows',
        # printed with its citation codes as small grey codes (elder-care v24 layout)
        fp = []
        for h in readable:
            t = open(h, encoding='utf-8').read()
            i_ed, i_syn, i_sum = t.find("class='edition'"), t.find("<h2 class='syn'>"), t.find('Summary: what this record shows')
            if not (0 <= i_ed < i_syn < i_sum):
                fp.append(os.path.basename(h) + " synopsis not between the edition box and 'Summary'")
            else:
                # corrected by the national v2 grading (2026-12-20): every code of every printed line must be printed, tables included; the first
                # reading asked for half, which let a dropped table pass. A public edition leaves out lines citing admin-only items, as the renderer does.
                _pub = '<b>Public edition.</b>' in t
                _adm = {('R', r['record_id'][:12]) for r in d['records'] if r.get('visibility') == 'admin'} | {('F', f['finding_id'][:12]) for f in d['findings'] if f.get('visibility') == 'admin'}
                _want = sum(len(re.findall(r'\[(?:Q|R|L|F|D|G|C):[0-9a-f]{12}\]', l)) for l in (stx or '').splitlines()
                            if not (_pub and any((k_, v_[:12]) in _adm for k_, v_ in re.findall(r'\[(R|F):([0-9a-f]+)\]', l))))
                _got = t[i_syn:i_sum].count("<span class='cite'>")
                if _got != _want:
                    fp.append(os.path.basename(h) + f' {_got} codes printed in the synopsis, {_want} in its printed lines')
        put('SYN_FRONT', not fp and len(readable) >= 2, '; '.join(fp) or f'{len(readable)} editions print the cited synopsis after the cover, before Summary (v0.4)')
    elif readable:
        fp = []
        for h in readable:
            t = open(h, encoding='utf-8').read()
            i_ed, i_syn = t.find("class='edition'"), t.find('At a glance')
            _m01 = re.search(r'<h1>01\. ', t)
            i_01 = _m01.start() if _m01 else -1
            if not (0 <= i_ed < i_syn < i_01):
                fp.append(os.path.basename(h) + ' synopsis not between the cover and report 01')
            elif re.search(r'\[(Q|R|L|F|D|G|C):[0-9a-f]', re.sub(r'<[^>]+>', '', t[i_syn:i_01])):
                fp.append(os.path.basename(h) + ' citation codes in the synopsis')
        put('SYN_FRONT', not fp and len(readable) >= 2, '; '.join(fp) or f'{len(readable)} editions open with the synopsis after the cover')
    else:
        put('SYN_FRONT', None, 'no readable editions given')

# ---------------------------------------------------------------- key v0.4: cross-vector view, entity tables, packet format, traps X17-X20
# Written 2026-12-20 after key v0.4 was committed (atlas 6396342). The checks live in housing_packet_checks.py beside this file
# (moved there unchanged from this grader's sha deb990ce), so the national grader reads the packet the same way.
HPC_SHA = None
if 'expected_cross_vector' in K:
    import hashlib, importlib.util
    _hp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_packet_checks.py')
    HPC_SHA = hashlib.sha256(open(_hp, 'rb').read()).hexdigest()
    _spec = importlib.util.spec_from_file_location('housing_packet_checks', _hp)
    HPC = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(HPC)
    _xv = K['expected_cross_vector']
    _known = set(_xv['admin_only_findings']) | set(_xv['finding_property_sets']) | set(_xv['findings_touching_no_property'])
    # key v0.6's nine county findings are told apart by the key's own table list (expected_entity_tables.tables_v0_6)
    _k06 = set((K['expected_entity_tables'].get('tables_v0_6') or {})) if 'v0_6' in _xv else set()
    _v05 = ({'findings': [x for x in K['expected_findings'] if x['definition_id'] not in _known and x['definition_id'] not in _k06], 'xv': _xv['v0_5']}
            if 'v0_5' in _xv else None)
    _v06 = ({'findings': [x for x in K['expected_findings'] if x['definition_id'] in _k06], 'xv': _xv['v0_6']} if 'v0_6' in _xv else None)
    # key v0.7's two name-group findings are told apart by the key's own page titles (packet_format.v0_7.finding_titles); they touch no HUD
    # property, so they are taken out of the v0.5 list (which is "every finding the earlier lists do not name") and read on their own
    _k07 = set((K['packet_format'].get('v0_7') or {}).get('finding_titles', {})) if 'v0_7' in _xv else set()
    if _v05 and _k07:
        _v05['findings'] = [x for x in _v05['findings'] if x['definition_id'] not in _k07]
    _v07 = ({'findings': [x for x in K['expected_findings'] if x['definition_id'] in _k07], 'xv': _xv['v0_7']} if 'v0_7' in _xv else None)
    HPC.run(B, d, rep, man, totals, rec, readable, put, K['expected_cross_vector'], K['expected_entity_tables']['tables'], K['packet_format']['items'],
            K['synopsis']['file'], {x['id']: x['trap'] for x in K['traps_must_not_appear']}, {'X17': 'X17', 'X18': 'X18', 'X19': 'X19', 'X20': 'X20'},
            V05=_v05, V06=_v06, V07=_v07)

# ---------------------------------------------------------------- key v0.5: exclusions and federal court cases (housing_xc_checks.py, shared with the national grader)
XC_SHA = None
if 'decided_exclusions_courts' in K:
    import hashlib, importlib.util
    _xp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_xc_checks.py')
    XC_SHA = hashlib.sha256(open(_xp, 'rb').read()).hexdigest()
    _xs = importlib.util.spec_from_file_location('housing_xc_checks', _xp)
    XC = importlib.util.module_from_spec(_xs)
    _xs.loader.exec_module(XC)
    XC.run(B, d, rep, man, totals, readable, put, K, {'sam': opts['--sam'], 'courts': opts['--courts']})

# ---------------------------------------------------------------- key v0.6: King County land and owners (housing_kc_checks.py)
KC_SHA = None
if 'decided_king_county' in K:
    import hashlib, importlib.util
    _kp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_kc_checks.py')
    KC_SHA = hashlib.sha256(open(_kp, 'rb').read()).hexdigest()
    _ks = importlib.util.spec_from_file_location('housing_kc_checks', _kp)
    KC = importlib.util.module_from_spec(_ks)
    _ks.loader.exec_module(KC)
    KC.run(B, d, rep, man, totals, readable, put, K, {'kc': opts['--kc']})

# ---------------------------------------------------------------- key v0.7: people a government record names (housing_names_checks.py)
NM_SHA = None
if 'decided_names' in K:
    import hashlib, importlib.util
    _np = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_names_checks.py')
    NM_SHA = hashlib.sha256(open(_np, 'rb').read()).hexdigest()
    _nsp = importlib.util.spec_from_file_location('housing_names_checks', _np)
    NM = importlib.util.module_from_spec(_nsp)
    _nsp.loader.exec_module(NM)
    NM.run(B, d, rep, man, totals, readable, put, K, {'kc': opts['--kc'], 'sam': opts['--sam'], 'courts': opts['--courts'], 'inputs': opts['--inputs'],
                                                      'blocked': opts['--blocked']})
    # X55 (put here, not in the names checks: it reads the fifth version's key and this file's own tables).
    # The trap makes three statements. Two are read from the bundle:
    #  (1) every total T01 to T42 and every finding of the fifth version's key (v0.6, read from beside the key given) is in this bundle with the
    #      value, split, detail and fingerprints that key gives, apart from the two places key v0.7 itself restates (amended_before_any_build:
    #      T31's count of complex names withheld, and the three individual-count fields of the exclusion finding);
    #  (2) T36's parties_not_kept and T37's buyer_no_party_kept equal the fifth version's values, so they kept their organization-rule meaning.
    # The third (a build without the rule document gives the fifth version byte for byte) cannot be read from one bundle: prove_builder_080.py
    # proves it, and this item says so in its detail.
    _k6p = os.path.join(os.path.dirname(os.path.abspath(args[0])), 'WA_HOUSING_BUNDLE_KEY_v0.6.json')
    if not os.path.exists(_k6p):
        put('X55', None, "the fifth version's key (v0.6) is not beside the key given")
    else:
        K6 = json.load(open(_k6p, encoding='utf-8'))
        _p55 = []
        # key v0.9 restates T05, T24 and the management agent finding (participant ID 0 was counted in the fifth version too): those are read from the key given
        _moved = {c['where'].split(' ')[0] for x in K.get('restated_from_v0_8', []) for c in x.get('values', [])}
        for _t in K6['expected_totals']:
            _b = totals.get(_t['id'])
            if not _b:
                _p55.append(_t['id'] + ' not in the manifest'); continue
            for _k in [k for k in _t if k == 'value' or k in EXTRA or k.endswith('_sha256_16')]:
                _e = ET[_t['id']][_k] if _k == 'value' and _t['id'] in _moved else _t[_k]
                if _k.endswith('_sha256_16'):
                    # Reading fixed after the first grade: the manifest carries no fingerprint (the first reading looked for one there and
                    # failed on every one). A fingerprint is kept when the key given states the fifth version's value for it, and
                    # KC_FINGERPRINTS and XC_TOTALS, which recompute each from the sealed records against the key given, pass (below).
                    if ET.get(_t['id'], {}).get(_k) != _e: _p55.append(f"{_t['id']}.{_k} differs between the two keys")
                    continue
                if _t['id'] == 'T31' and _k == 'split':
                    _e = dict(_e, complex_name_withheld_under_5_units=0)
                if _k == 'detail' and isinstance(_e, dict) and 'published_score' in _e:
                    _e = {('hud_published_points' if k == 'published_score' else k): v for k, v in _e.items()}
                if _b.get(_k) != _e:
                    _p55.append(f"{_t['id']}.{_k}")
        _f9 = 'export.housing.hud_excluded_firms_on_exclusion_list'
        for _ef in K6['expected_findings']:
            if _ef['definition_id'] in _moved:
                _ef = {**_ef, **{k: v for k, v in next(x for x in K['expected_findings'] if x['definition_id'] == _ef['definition_id']).items() if k in ('value', 'properties')}}
            _did = _ef['definition_id']; _got = fd.get(_did, [])
            if len(_got) != 1:
                _p55.append(f'{len(_got)} findings for {_did}'); continue
            _f = _got[0]; _v = _ef['value']
            if isinstance(_v, int) and _f['count'] != _v: _p55.append(_did + '.count')
            if isinstance(_v, list) and (_f.get('split') != _v or _f['count'] != sum(_v)): _p55.append(_did + '.split')
            if isinstance(_v, dict) and _f.get('values') != _v: _p55.append(_did + '.values')
            for _k in ('properties', 'of', 'business_ids'):
                if _k in _ef and _f.get(_k) != _ef[_k]: _p55.append(f'{_did}.{_k}')
            if _f['status'] != _ef['required_status']: _p55.append(_did + '.status')
            if (_ef.get('visibility', '').startswith('admin')) != (_f.get('visibility') == 'admin'): _p55.append(_did + '.visibility')
            if _did != _f9 and R.get('F:' + _did, (False,))[0] is not True: _p55.append(_did + ' fails its own item')
        _t36 = totals.get('T36', {}).get('detail', {}); _k36 = {t['id']: t for t in K6['expected_totals']}['T36']['detail']
        _t37 = totals.get('T37', {}).get('split', {}); _k37 = {t['id']: t for t in K6['expected_totals']}['T37']['split']
        if [_t36.get(s, {}).get('parties_not_kept') for s in ('buyer', 'seller')] != [_k36[s]['parties_not_kept'] for s in ('buyer', 'seller')]:
            _p55.append('T36 parties_not_kept')
        if _t37.get('buyer_no_party_kept') != _k37['buyer_no_party_kept']: _p55.append('T37 buyer_no_party_kept')
        _n6 = [t['id'] for t in K6['expected_totals']]
        _own = [i for i in _n6 if R.get(i, (False,))[0] is not True]
        if _own: _p55.append(f'totals failing their own items: {_own[:6]}')
        _p55 += [f'{_i} does not pass' for _i in ('KC_FINGERPRINTS', 'XC_TOTALS') if R.get(_i, (False,))[0] is not True]
        put('X55', not _p55,
            (f"differs from the fifth version's key in: {_p55[:8]}" if _p55 else
             f"{len(_n6)} totals and {len(K6['expected_findings'])} findings equal the fifth version's key apart from the two places key v0.7 restates; "
             f"T36 parties_not_kept {_k36['buyer']['parties_not_kept']} / {_k36['seller']['parties_not_kept']} and T37 buyer_no_party_kept "
             f"{_k37['buyer_no_party_kept']} unchanged. Not read here: that a build without the rule document gives the fifth version byte for byte "
             f"(prove_builder_080.py proves that)"))

# ---------------------------------------------------------------- key v0.9: participant ID 0, the compact explorer files, the address-only label
NL_SHA = None
if 'none_listed_v0_9' in K:
    import hashlib, importlib.util
    _lp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_none_listed_checks.py')
    NL_SHA = hashlib.sha256(open(_lp, 'rb').read()).hexdigest()
    _ls = importlib.util.spec_from_file_location('housing_none_listed_checks', _lp)
    NLC = importlib.util.module_from_spec(_ls)
    _ls.loader.exec_module(NLC)
    for _id, (_ok, _det) in zip(('X57', 'X58', 'X59'), NLC.run(B, d, totals, K['none_listed_v0_9']['properties_hud_lists_none_for'], K['none_listed_v0_9']['explorer_rows_by_official_id'])):
        put(_id, _ok, _det)

# ---------------------------------------------------------------- seal checks
sums = open(os.path.join(B, 'SHA256SUMS'), 'rb').read()
if REPLAY:
    put('S01', sums == open(os.path.join(REPLAY, 'SHA256SUMS'), 'rb').read(), 'replay gives the same SHA256SUMS')
else:
    put('S01', None, 'no replay given')
# corrected before the first build: published source rows carry their own timestamps (Socrata, CFPB), which are not run times, so record files are left out here
authored = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs
                   if f not in ('export_meta.json', 'records.json', 'records_spine.json', 'records_spine.json.gz'))
put('S02', not re.search(r'20\d\d-\d\d-\d\dT\d\d:\d\d|\b(localhost|hostname)\b', authored), 'no run time or host name in sealed files other than published record rows')
if any(x['id'] == 'S04' for x in K['seal_checks']):
    allsealed = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
    lp = sorted(set(m.group(0) for m in re.finditer(r'(?<![\w.])/(mnt|tmp|home)/[^\s"]*|project files [\w.-]+/[^\s"]*', allsealed)))
    put('S04', not lp, f'local paths in sealed files: {lp[:3]}' if lp else 'no machine-local path in any sealed file (run S01 with a replay built in another folder)')
zp = B.rstrip('/') + '.zip'
if os.path.exists(zp):
    zi = zipfile.ZipFile(zp).infolist()
    put('S03', all(z.date_time == (1980, 1, 1, 0, 0, 0) for z in zi) and [z.filename for z in zi] == sorted(z.filename for z in zi), f'{len(zi)} zip entries')
else:
    put('S03', None, 'no zip beside the bundle')

graded = {k: v for k, v in R.items() if v[0] is not None}
failed = sorted(k for k, v in graded.items() if not v[0])
print(f"{len(graded) - len(failed)}/{len(graded)} graded items pass; not graded: {sorted(k for k, v in R.items() if v[0] is None)}")
for k in sorted(R):
    ok, det = R[k]
    print(f"  {'PASS' if ok else ('----' if ok is None else 'FAIL')}  {k}: {det}")
if opts['--json']:
    with open(opts['--json'], 'w', encoding='utf-8') as fh:
        json.dump({'key': K['key_id'], 'key_version': K['key_version'], 'packet_checks_sha256': HPC_SHA, 'xc_checks_sha256': XC_SHA, 'kc_checks_sha256': KC_SHA, 'names_checks_sha256': NM_SHA, 'none_listed_checks_sha256': NL_SHA, 'passed': len(graded) - len(failed), 'of': len(graded), 'failed': failed,
                   'not_graded': sorted(k for k, v in R.items() if v[0] is None),
                   'results': [{'item': k, 'pass': R[k][0], 'detail': R[k][1]} for k in sorted(R)]}, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
sys.exit(0 if not failed else 1)
