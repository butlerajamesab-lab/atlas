#!/usr/bin/env python3
"""Grade a housing bundle against its answer key (first written for export.key.wa-housing-2026-12).

Expected values are read from the key given; the traps (X..) are the Washington key's and must be read from each
state's own key when a second state is graded.

Usage: python3 -I grade_housing_key.py <key.json> <bundle_dir> [<replay_bundle_dir>]
                                       [--blocked <names_file>] [--readable <file.html>]... [--json <out.json>]
Reads only; writes nothing unless --json names a file for the results. Exit 0 when every graded item passes.

Written 2026-12-20, after key v0.1 merged (atlas 948fe7f) and before any housing builder existed.
The gap keywords, trap patterns and the record recounts below are this grader's reading of the key,
fixed before the first build. If a later run shows the grader misread the key, the fix is stated in
the bundle's README with the run that showed it; the key itself is never edited to fit a bundle.
"""
import collections, json, os, re, sys, zipfile

args = sys.argv[1:]
opts = {'--blocked': None, '--json': None}
readable = []
while '--readable' in args:
    i = args.index('--readable'); readable.append(args[i + 1]); del args[i:i + 2]
for _o in ('--blocked', '--json'):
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
    if _f.endswith('.json'):
        _keys(json.load(open(os.path.join(B, 'data', _f), encoding='utf-8')), fields)
_keys(man, fields)
BANF = {'owner_main_phone_number_text', 'owner_main_fax_number_text', 'owner_contact_email_text', 'mgmt_agent_main_phone_number',
        'mgmt_agent_main_fax_number', 'mgmt_contact_email_text', 'owner_address_line1', 'owner_address_line2', 'owner_zip_code',
        'owner_zip4_code', 'mgmt_agent_address_line1', 'mgmt_agent_address_line2', 'propertycontactname', 'businessstreetline1',
        'businessstreetline2', 'businesszip', 'geocode', 'ZIP code', 'description'}
pf = sorted(fields & BANF)
mht = [r for r in d['records'] + (d['records_spine'] or []) if 'MH Tenant' in json.dumps(r['fields'])]
sealed = ''.join(open(os.path.join(rt, f), encoding='utf-8', errors='replace').read() for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
put('PRIVACY', not pf and not mht and 'MHU Use Only - MH Tenant' not in sealed,
    f'banned fields {pf} ({len(fields)} field names read across every data file and the manifest); MH tenant rows {len(mht)}')
if opts['--blocked']:
    names = [n.strip().lower() for n in open(opts['--blocked'], encoding='utf-8') if n.strip() and not n.startswith('#')]
    low = sealed.lower()
    hits = [n for n in names if re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', low)]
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
X['X04'] = ('24 CFR 5.711(i)(3)' in lawc and not any(re.search(r'violat', l, re.I) and re.search(r'WA19Q001002|800213376|2026-08-04|2026-09-17', l) for l in lines)
            and all(re.search(r'\bnot\b.{0,40}breach', l, re.I) for l in lines if re.search(r'breach', l, re.I)))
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
sp_sd = [x for x in (d['spine'] or []) if x['label'] == 'shared_detail_not_identity' or x['record_id'] in sd_ids]
sp_admin = (bool(sp_sd) and all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' for x in sp_sd)
            and {x['record_id'] for x in sp_sd} == sd_ids)
rs_sd = [x for x in (d['records_spine'] or []) if x['record_id'] in sd_ids or x['stream'] in SDS]
rs_admin = bool(rs_sd) and all(x['visibility'] == 'admin' for x in rs_sd) and {x['record_id'] for x in rs_sd} == sd_ids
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
            elif t[i_syn:i_sum].count("<span class='cite'>") < len(re.findall(r'\[(?:Q|R|L|F|D|G|C):[0-9a-f]{12}\]', stx or '')) // 2:
                fp.append(os.path.basename(h) + ' citation codes missing from the printed synopsis')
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
# Written 2026-12-20 after key v0.4 was committed (atlas 6396342) and before the v3 bundle was graded. This is the grader's
# reading of the key: the HTML hooks it reads (data-total, data-glance, data-definition, data-finding, data-rows, data-key,
# data-count, data-pair, data-pid, data-gap) are printed by render_housing_readable.py from the sealed files only.
if 'expected_cross_vector' in K:
    import html as _html
    XK = K['expected_cross_vector']
    cvp = os.path.join(B, XK['file'])
    CVR = json.load(open(cvp, encoding='utf-8')) if os.path.exists(cvp) else []
    FD = {f['definition_id']: f for f in d['findings']}
    DEF_OF = {f['finding_id']: f['definition_id'] for f in d['findings']}
    ADM_DEF = {f['definition_id'] for f in d['findings'] if f.get('visibility') == 'admin'}
    put('XV_VIEWS', bool(CVR) and set(XK['views_required']) <= {x['view'] for x in CVR}, f"views {sorted({x['view'] for x in CVR})}")
    prows = [x for x in CVR if x['view'] == 'property']
    pv = XK['property_view']
    order_ok = [x['property_id'] for x in prows] == sorted((x['property_id'] for x in prows), key=int)
    put('XV_PROPS', len(prows) == pv['rows'] and order_ok, f"{len(prows)} property rows (key {pv['rows']}), property_id order {order_ok}")
    VEC = {'contracts', 'inspection', 'ownership', 'management', 'shared detail (address, not identity)'} | ({'money'} if 'T11' in totals else set())
    cbad = []
    for x in prows:
        if not VEC <= {c['vector'] for c in x['cells']}:
            cbad.append(x['property_id'] + ' vectors'); continue
        for c in x['cells']:
            if c['record_ids']:
                if c['value'] is None or any(r not in rec for r in c['record_ids']): cbad.append(f"{x['property_id']} {c['field'][:20]} value/source")
            elif not c.get('blank_reason') or c['value'] is not None:
                cbad.append(f"{x['property_id']} {c['field'][:20]} blank without reason")
            if c['vector'].startswith('shared detail') != (c['visibility'] == 'admin'):
                cbad.append(f"{x['property_id']} {c['field'][:20]} visibility")
    put('XV_CELLS', not cbad, '; '.join(cbad[:4]) or 'every cell has its source rows or a blank reason; shared-detail cells are admin only')
    psets = {x['finding']: x for x in CVR if x['view'] == 'finding_property_set'}
    sbad = [k for k, v in XK['finding_property_sets'].items() if psets.get(k, {}).get('properties') != v or len(set(psets.get(k, {}).get('property_ids', []))) != v]
    sbad += [k for k in psets if k not in XK['finding_property_sets']]
    put('XV_SETS', not sbad, f'differ: {sbad}' if sbad else f"{len(psets)} finding property sets equal the key")
    ovs = {frozenset(x['findings']): x for x in CVR if x['view'] == 'finding_overlap'}
    obad = [sorted(o['findings']) for o in XK['overlap'] if ovs.get(frozenset(o['findings']), {}).get('properties_in_both') != o['properties_in_both']]
    obad += [sorted(k) for k, x in ovs.items() if (x['visibility'] == 'admin') != bool(set(k) & set(XK['admin_only_findings']))]
    put('XV_OVERLAP', not obad and len(ovs) == len(XK['overlap']), f'differ: {obad[:3]}' if obad else f"{len(ovs)} pairs equal the key, zeros included; pairs with an admin finding are admin")
    ns_rows = [x for x in CVR if x['view'] == 'not_shown']
    ns_ = ns_rows[0] if ns_rows else {}
    put('XV_NOTSHOWN', set(XK['not_shown_must_name']) <= set(ns_.get('not_shown', [])) and ns_.get('findings_touching_no_property') == XK['findings_touching_no_property'],
        f"{len(ns_.get('not_shown', []))} not-shown items; outside the grid {ns_.get('findings_touching_no_property')}")
    inbad = []
    for x in prows:
        want = {k for k, v in psets.items() if x['property_id'] in v['property_ids']}
        if set(x['in_findings']) != want or [DEF_OF.get(f) for f in x['finding_ids']] != x['in_findings']: inbad.append(x['property_id'])
    put('XV_INFINDINGS', not inbad, f'{len(inbad)} rows differ: {inbad[:5]}' if inbad else "every property row names exactly the findings whose property sets hold it")
    byp = {x['property_id']: x for x in prows}

    def _cell(x, vec, start):
        return next((c for c in x['cells'] if c['vector'] == vec and c['field'].startswith(start)), None)
    spbad = []
    for nm, sp in pv['spot_rows'].items():
        x = byp.get(sp['property_id'])
        if not x: spbad.append(nm + ' missing'); continue
        g = {'name_as_listed': x['name_as_listed'], 'in_findings': x['in_findings'],
             'contracts': _cell(x, 'contracts', 'Section 8')['value'], 'assisted_units': _cell(x, 'contracts', 'assisted')['value']}
        sc = _cell(x, 'inspection', "HUD's published score")['value'] or ''
        m_ = re.match(r'(\d+) \((\w+), (\d{4}-\d\d-\d\d)\)', sc)
        g['hud_published_points'] = [int(m_.group(1))] if m_ else []
        g['inspection_dates'] = [m_.group(3)] if m_ else []
        g['owner_participant_id'] = (_cell(x, 'ownership', 'owner')['value'] or '').split(' ', 1)[0]
        g['agent_participant_id'] = (_cell(x, 'management', 'management')['value'] or '').split(' ', 1)[0]
        if 'T11' in totals:
            g['award_ids'] = _cell(x, 'money', 'USAspending')['value'] or []
            g['award_amount_sum'] = _cell(x, 'money', 'award amounts')['value']
        lt = _cell(x, 'shared detail (address, not identity)', 'tax-credit')
        sl = _cell(x, 'shared detail (address, not identity)', 'Seattle')
        g['tax_credit_ids_same_address'] = (lt['value'] or []) if lt else []
        g['seattle_lt_recordnums_same_address'] = (sl['value'] or 0) if sl else 0
        for k, v in sp.items():
            if k != 'property_id' and k in g and g[k] != v and not (isinstance(v, float) and g[k] is not None and abs(g[k] - v) < 0.005):
                spbad.append(f'{nm}.{k}: {g[k]!r} vs key {v!r}')
    put('XV_SPOT', not spbad, '; '.join(spbad[:4]) or f"{len(pv['spot_rows'])} spot rows equal the key cell by cell")
    t24 = totals.get('T24', {}).get('value', {})

    # ---- readable editions
    if readable:
        def sect(t, start, end):
            i = t.find(start)
            j = t.find(end, i + 1) if end else len(t)
            return t[i:j if j > i else len(t)] if i >= 0 else ''

        def txt(h):
            return re.sub(r'\s+', ' ', _html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()
        ED = {}
        for h in readable:
            t = open(h, encoding='utf-8').read()
            ED['public' if '<b>Public edition.</b>' in t else 'admin'] = (h, t)
        adm_r12 = {r['record_id'][:12] for r in d['records'] if r.get('visibility') == 'admin'}
        adm_f12 = {f['finding_id'][:12] for f in d['findings'] if f.get('visibility') == 'admin'}
        P = collections.defaultdict(list)
        ENTB = []
        X17b, X18b, X19b, X20b = [], [], [], []
        syn_md = rep.get(K['synopsis']['file'].split('/', 1)[1], '')
        for ed, (h, t) in ED.items():
            pub = ed == 'public'
            nm = os.path.basename(h)
            tt = re.sub(r'\s+', ' ', t)
            cover = tt[:tt.find("class='edition'")]
            for lab in ('Scope', 'Data as of', 'Edition', 'Seal', 'Status'):
                if f'<th>{lab}</th>' not in cover: P['P01'].append(f'{nm} cover lacks {lab}')
            for hh in ('What this is', 'In short'):
                if f'<h2>{hh}</h2>' not in cover: P['P01'].append(f'{nm} cover lacks {hh}')
            # P02: every bullet line of the sealed synopsis is printed
            synh = sect(t, "<h2 class='syn'>", 'Summary: what this record shows')
            syt = txt(synh)
            miss = 0
            for l in syn_md.splitlines():
                if l.startswith('- '):
                    body = re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[0-9a-f]{12}\]', '', l[2:]).replace('**', '').replace('`', '').strip()
                    if pub and re.search(r'\[(R|F):([0-9a-f]{12})\]', l) and any(c[1] in (adm_r12 if c[0] == 'R' else adm_f12) for c in re.findall(r'\[(R|F):([0-9a-f]{12})\]', l)):
                        continue
                    if re.sub(r'\s+', ' ', body)[:120] not in syt: miss += 1
            if miss: P['P02'].append(f'{nm} {miss} synopsis lines not printed')
            if not (0 <= tt.find("class='edition'") < tt.find("<h2 class='syn'>") < tt.find('Summary: what this record shows')): P['P02'].append(f'{nm} order')
            # P03
            hr = txt(sect(t, 'How to read this</h2>', '<h2>The record in numbers'))
            for w in ('Present in the bundle', 'Candidate', 'kind', 'grey codes', "HUD's published score", "HUD's, never ours", 'No score, rating, rank or confidence number'):
                if w not in hr: P['P03'].append(f'{nm} How to read lacks "{w}"')
            # P04
            trs = re.findall(r"<tr data-total='(T\d+)'>(.*?)</tr>", t, re.S)
            if [x[0] for x in trs] != [x['id'] for x in man['totals']]: P['P04'].append(f'{nm} totals rows {len(trs)} not in manifest order')
            if any('D:' not in x[1] or x[1].count('<td') < 4 for x in trs): P['P04'].append(f'{nm} a totals row lacks unit or D: code')
            # P05
            shown = [f for f in d['findings'] if not (pub and f.get('visibility') == 'admin')]
            gl = re.findall(r"<tr data-glance='([^']+)'>(.*?)</tr>", t, re.S)
            # corrected on the first grading run (v3): the key sets no order for this table, so rows are compared as a set, one each
            if sorted(x[0] for x in gl) != sorted(f['definition_id'] for f in shown):
                P['P05'].append(f'{nm} glance rows {[x[0][-20:] for x in gl]} differ from printed findings')
            for (dfn, row) in gl:
                f = FD[dfn]
                cells = [txt(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
                if len(cells) < 5 or cells[1].replace(',', '') != str(f['count']) or cells[2] != f['count_unit']: P['P05'].append(f'{nm} glance {dfn[-20:]} count/unit')
            # corrected on the first grading run (v3): the label rules are a table (one row per finding), not a list
            lr = sect(t, 'How each label is given', '<div class=')
            lrows = re.findall(r'<tr><td>(.*?)</tr>', lr, re.S)
            if len(lrows) != len(shown) or any(rw.count('<b>') < 2 for rw in lrows): P['P05'].append(f'{nm} label rules {len(lrows)} rows for {len(shown)} findings')
            if pub and ADM_DEF and not re.search(r'held back|leaves out|left out', txt(sect(t, 'The findings at a glance', '<div class=')), re.I):
                P['P05'].append(f'{nm} does not say what it holds back')
            # P06 + entity tables
            for f in d['findings']:
                dfn = f['definition_id']
                pg = sect(t, f"<div class='finding' data-definition='{dfn}'>", "<div class='finding")
                if pub and f.get('visibility') == 'admin':
                    if pg: X20b.append(f'{nm} prints admin finding page {dfn}')
                    continue
                if not pg: P['P06'].append(f'{nm} no page for {dfn}'); continue
                if f'F:{f["finding_id"][:12]}' not in pg: P['P06'].append(f'{nm} {dfn[-24:]} no F: code')
                if f['law_quote_ids']:
                    if 'What the law says' not in pg or any(f'Q:{q[:12]}' not in pg for q in f['law_quote_ids']): P['P06'].append(f'{nm} {dfn[-24:]} law passages')
                elif 'states no rule and quotes none' not in pg:
                    P['P06'].append(f'{nm} {dfn[-24:]} no no-rule sentence')
                pgt = txt(pg)
                if "What these files can't show" not in pgt or any(txt(_html.escape(x))[:80] not in pgt for x in f['not_shown']): P['P06'].append(f'{nm} {dfn[-24:]} not_shown items')
                et = K['expected_entity_tables']['tables'].get(dfn)
                if et:
                    m_ = re.search(rf"<table class='ents' data-finding='{re.escape(dfn)}' data-rows='(\d+)'>(.*?)</table>", pg, re.S)
                    if not m_: ENTB.append(f'{nm} {dfn[-24:]} no entity table'); continue
                    tb = m_.group(2)
                    if int(m_.group(1)) != et['rows'] or tb.count('<tr') - 1 != et['rows']: ENTB.append(f'{nm} {dfn[-24:]} rows {m_.group(1)}/{tb.count("<tr") - 1} vs {et["rows"]}')
                    for idk in ('ids', 'property_ids', 'development_ids'):
                        if any(i not in tb for i in et.get(idk, [])): ENTB.append(f'{nm} {dfn[-24:]} {idk}')
                    if 'properties_listed' in et and len(set(re.findall(r'\b8\d{8}\b', tb))) != et['properties_listed']:
                        ENTB.append(f"{nm} {dfn[-24:]} properties listed {len(set(re.findall(r'\b8\d{8}\b', tb)))} vs {et['properties_listed']}")
                    # corrected on the first grading run (v3): Award IDs begin with their contract number, and a WA property can hold a
                    # contract with another state's prefix (OR16S981003, key T03 non_WA_prefix_contracts), so any two-letter prefix is read
                    _aw = set(re.findall(r'\b[A-Z]{2}\w+-\d\d[A-Z]\b', tb))
                    if 'awards_listed' in et and len(_aw) != et['awards_listed']:
                        ENTB.append(f"{nm} {dfn[-24:]} awards listed {len(_aw)} vs {et['awards_listed']}")
                    if 'properties' in et and len(set(re.findall(r'\b8\d{8}\b', tb))) != et['properties']:
                        ENTB.append(f"{nm} {dfn[-24:]} properties {len(set(re.findall(r'\b8\d{8}\b', tb)))} vs {et['properties']}")
                    # P08: owners and agents named as HUD lists them, beside their participant IDs
                    if dfn in ('export.housing.owner_portfolio_by_participant_id', 'export.housing.management_agent_reach_by_participant_id'):
                        ents_ = {e_['entity_id']: e_ for e_ in d['entities']}
                        for r in (rec[i] for i in f['record_ids']):
                            e_ = ents_.get(r['entity_id'], {})
                            pid, nmh = r['entity_id'].split(':', 1)[1], e_.get('name', '')
                            row = next((rw for rw in re.findall(r'<tr>(.*?)</tr>', tb, re.S) if re.search(rf'<td>{re.escape(pid)}</td>', rw)), '')
                            if not row or (nmh and txt(_html.escape(nmh)) not in txt(row)): P['P08'].append(f'{nm} {pid} not named as HUD lists it')
            # P07 vectors
            vs = sect(t, "<div class='finding vectors'>", "<div class='finding'>")
            vst = txt(vs)
            if any(txt(_html.escape(x)) not in vst for x in XK['not_shown_must_name']): P['P07'].append(f'{nm} not_shown items')
            cov = dict(re.findall(r"data-key='([^']+)' data-count='(\d+)'", vs))
            if {k: int(v) for k, v in cov.items()} != {k: v for k, v in t24.items() if k != 'properties'}: P['P07'].append(f'{nm} coverage {cov} vs T24')
            # corrected by a tamper test (v3): the grid is printed as a full square, so each pair appears twice; every copy must agree,
            # and a pair printed with two different numbers is read as missing
            _pp = collections.defaultdict(set)
            for k_, v_ in re.findall(r"data-pair='([0-9a-f]{12}\|[0-9a-f]{12})'>(\d+)<", vs):
                _pp[k_].add(v_)
            pairs = {k_: (next(iter(v_)) if len(v_) == 1 else '-1') for k_, v_ in _pp.items()}
            id12 = {f['definition_id']: f['finding_id'][:12] for f in d['findings']}
            for o in XK['overlap']:
                a_, b_ = sorted(id12[x] for x in o['findings'])
                k_ = f'{a_}|{b_}'
                adm_pair = bool(set(o['findings']) & ADM_DEF)
                if pub and adm_pair:
                    if k_ in pairs: X20b.append(f'{nm} prints admin pair box')
                elif int(pairs.get(k_, -1)) != o['properties_in_both']:
                    P['P07'].append(f'{nm} grid box {o["findings"]} {pairs.get(k_)} vs {o["properties_in_both"]}')
            for dfn, v in XK['finding_property_sets'].items():
                if pub and dfn in ADM_DEF: continue
                if int(pairs.get(f'{id12[dfn]}|{id12[dfn]}', -1)) != v: P['P07'].append(f'{nm} diagonal {dfn[-24:]}')
            pids = re.findall(r"<tr data-pid='(\d+)'>", vs)
            if len(pids) != pv['rows'] or pids != sorted(pids, key=int): X19b.append(f'{nm} property table {len(pids)} rows, order {pids == sorted(pids, key=int)}')
            ptab = vs[vs.find("<table class='props'>"):]
            phead = re.findall(r'<th>(.*?)</th>', ptab[:ptab.find('</tr>')])
            if not any("HUD&#x27;s published score" in x or "HUD's published score" in x for x in phead): X19b.append(f'{nm} inspection column not named as HUD\'s published score')
            if pub and any('same address' in x for x in phead): X20b.append(f'{nm} prints address columns')
            if not pub and sum('same address' in x for x in phead) != 2: P['P07'].append(f'{nm} admin address columns {phead}')
            if pub and ADM_DEF and 'left out of this public edition' not in vst: P['P07'].append(f'{nm} does not say what the view leaves out')
            # X17, X18: the section's own prose (text outside the tables, whose cells carry names as the sources list them)
            prose = txt(re.sub(r'<table.*?</table>', ' ', vs, flags=re.S))
            w17 = sorted({w.lower() for w in re.findall(r'\b(coefficient|correlation|composite|index|rating|rank\w*)\b', prose, re.I)})
            if w17 or any(re.search(r'number of findings|findings \(count\)|count of findings', x, re.I) for x in phead): X17b.append(f'{nm} {w17}')
            w18 = sorted({w.lower() for w in re.findall(r'\b(higher|lower|worse|better|associated|linked|caused|because|due to|drives|explains)\b', prose, re.I)})
            if w18: X18b.append(f'{nm} {w18}')
            # P09 gaps
            gp = sect(t, 'What is missing, and what it holds back', '<h2>Sources')
            for g in d['gaps']:
                li = re.search(rf"<li data-gap='{g['gap_id'][:12]}'>(.*?)</li>", gp, re.S)
                if not li or txt(_html.escape(g['required_item']))[:60] not in txt(li.group(1)) or 'Holds back' not in li.group(1): P['P09'].append(f"{nm} gap {g['gap_id'][:12]}")
            # P10 sources
            sp_ = sect(t, '<h2>Sources</h2>', 'How to check this yourself')
            if any(x['doc_id'] not in sp_ for x in d['documents']) or sp_.count('<tr') - 1 != len(d['documents']): P['P10'].append(f'{nm} sources {sp_.count("<tr") - 1} rows for {len(d["documents"])} documents')
            # P11
            hc = txt(sect(t, 'How to check this yourself', None))
            if f"{len(d['documents'])} source files" not in hc or 'same seal' not in hc or 'twelve end checks' not in hc: P['P11'].append(f'{nm} how-to-check text')
            # X20 public: no admin R:/F: code anywhere
            if pub:
                codes = re.findall(r'\b(R|F):([0-9a-f]{12})\b', txt(t))
                bad = [c for c in codes if c[1] in (adm_r12 if c[0] == 'R' else adm_f12)]
                if bad: X20b.append(f'{nm} {len(bad)} admin codes')
        # P12
        if set(ED) != {'public', 'admin'}:
            P['P12'].append(f'editions given: {sorted(ED)}')
        else:
            pt, at = ED['public'][1], ED['admin'][1]
            nar = len({r['record_id'] for r in d['records'] if r.get('visibility') == 'admin'})
            if not re.search(rf'Left out: {len(ADM_DEF)} finding\w* and the {nar:,} records', txt(pt)): P['P12'].append('public edition does not name what it holds back with counts')
            if any(f"data-definition='{x}'" not in at for x in ADM_DEF) or 'shared detail, not identity' not in txt(at): P['P12'].append('admin edition does not print the admin items labeled')
        for it in K['packet_format']['items']:
            pid_ = it['id']
            put(pid_, not P[pid_] and len(ED) >= 2, '; '.join(P[pid_][:3]) or it['item'] + f' ({len(ED)} editions)')
        put('ENT', not ENTB and len(ED) >= 2, '; '.join(ENTB[:4]) or f"{len(K['expected_entity_tables']['tables'])} entity tables equal the key in both editions (the admin-only one in admin only)")
        for k_, b_ in (('X17', X17b), ('X18', X18b), ('X19', X19b), ('X20', X20b)):
            put(k_, not b_, '; '.join(b_[:3]) or next(x['trap'] for x in K['traps_must_not_appear'] if x['id'] == k_))
    else:
        for it in K['packet_format']['items']:
            put(it['id'], None, 'no readable editions given')
        for k_ in ('ENT', 'X17', 'X18', 'X19', 'X20'):
            put(k_, None, 'no readable editions given')

# ---------------------------------------------------------------- seal checks
sums = open(os.path.join(B, 'SHA256SUMS'), 'rb').read()
if REPLAY:
    put('S01', sums == open(os.path.join(REPLAY, 'SHA256SUMS'), 'rb').read(), 'replay gives the same SHA256SUMS')
else:
    put('S01', None, 'no replay given')
# corrected before the first build: published source rows carry their own timestamps (Socrata, CFPB), which are not run times, so record files are left out here
authored = ''.join(open(os.path.join(rt, f), encoding='utf-8', errors='replace').read() for rt, _, fs in os.walk(B) for f in fs
                   if f not in ('export_meta.json', 'records.json', 'records_spine.json'))
put('S02', not re.search(r'20\d\d-\d\d-\d\dT\d\d:\d\d|\b(localhost|hostname)\b', authored), 'no run time or host name in sealed files other than published record rows')
if any(x['id'] == 'S04' for x in K['seal_checks']):
    allsealed = ''.join(open(os.path.join(rt, f), encoding='utf-8', errors='replace').read() for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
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
        json.dump({'key': K['key_id'], 'key_version': K['key_version'], 'passed': len(graded) - len(failed), 'of': len(graded), 'failed': failed,
                   'not_graded': sorted(k for k, v in R.items() if v[0] is None),
                   'results': [{'item': k, 'pass': R[k][0], 'detail': R[k][1]} for k in sorted(R)]}, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
sys.exit(0 if not failed else 1)
