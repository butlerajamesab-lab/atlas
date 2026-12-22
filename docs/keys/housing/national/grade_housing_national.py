#!/usr/bin/env python3
"""Grade one national housing slice against US_HOUSING_FEDERAL_SLICE_KEY (export.key.us-housing-federal-slices-2026-12).

Adapted from grade_housing_key.py (the Washington grader) before any national slice was built. Expected values are read
from the key's per_jurisdiction block for the state given; the traps are the national key's NX01-NX18. Washington's own
pieces (Seattle, the Attorney General, RCW) are not graded here: Washington keeps its own key and grader.

Usage: python3 -I grade_housing_national.py <key.json> <bundle_dir> --state XX [<replay_bundle_dir>]
                                            [--blocked <names_file>] [--readable <file.html>]... [--json <out.json>]
Reads only; writes nothing unless --json names a file for the results. Exit 0 when every graded item passes.

Written 2026-12-20. The gap keywords, trap patterns and recounts below are this grader's reading of the key, fixed before
the first build. If a later run shows the grader misread the key, the fix is stated with the run that showed it; the key
itself is never edited to fit a bundle.
"""
import collections, json, os, re, sys, zipfile


def _rd(p):   # a sealed file's text; a compact .gz file is opened, so no screen passes it unread
    import gzip
    return (gzip.open(p, 'rt', encoding='utf-8', errors='replace') if p.endswith('.gz') else open(p, encoding='utf-8', errors='replace')).read()


args = sys.argv[1:]
opts = {'--blocked': None, '--json': None, '--state': None, '--sam': None, '--courts': None, '--props': None, '--blocked-base': None}
readable = []
while '--readable' in args:
    i = args.index('--readable'); readable.append(args[i + 1]); del args[i:i + 2]
for _o in opts:
    if _o in args:
        i = args.index(_o); opts[_o] = args[i + 1]; del args[i:i + 2]
K = json.load(open(args[0], encoding='utf-8'))
B = args[1]
REPLAY = args[2] if len(args) > 2 else None
ST = (opts['--state'] or '').upper()
if ST not in K['per_jurisdiction']:
    sys.exit(f'--state must be one of the key\'s jurisdictions ({len(K["per_jurisdiction"])}); got {ST!r}')
J = K['per_jurisdiction'][ST]
DATA = ['documents', 'quotes', 'entities', 'law', 'records', 'findings', 'gaps', 'contradictions', 'routing']
d = {k: json.load(open(os.path.join(B, 'data', k + '.json'), encoding='utf-8')) for k in DATA}
for k in ('slim_index', 'spine', 'records_spine'):
    p = os.path.join(B, 'data', k + '.json')
    d[k] = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None
man = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
rep = {r: open(os.path.join(B, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B, 'report')))}
allrep = '\n'.join(rep.values())
lines = [l for t in rep.values() for l in t.splitlines()]
qt = {q['quote_id']: q for q in d['quotes']}
law_by_q = {x['quote_id']: x['cite'] for x in d['law']}
by_stream = collections.defaultdict(list)
for r in d['records']:
    by_stream[r['stream']].append(r)
totals = {t['id']: t for t in man.get('totals', [])}
ET = {t['id']: t for t in J['expected_totals']}
R = {}


def put(item, ok, detail=''):
    R[item] = (None if ok is None else bool(ok), detail)


def fv(r, *names):
    for n in names:
        if n in r['fields']:
            return r['fields'][n]
    return None


# ---------------------------------------------------------------- totals
EXTRA = ('split', 'of', 'dates', 'national', 'assisted_units', f'non_{ST}_prefix_contracts', 'other_statuses', 'property_counts_by_owner_type',
         'property_ids', 'award_records_by_award_id_year', 'detail', 'details')
for tid, t in ET.items():
    b = totals.get(tid)
    if not b:
        put(tid, False, 'not in manifest totals'); continue
    # a field the key leaves out must also be absent from the bundle (other_statuses, detail/details), and the reverse
    bad = [k for k in ('value',) + EXTRA if (k in t or k in b) and b.get(k) != t.get(k)]
    put(tid, not bad, f"fields differing from the key: {bad}" if bad else f"value {json.dumps(t['value'])[:80]}")
extra_t = sorted(set(totals) - set(ET))
put('T_NO_EXTRA', not extra_t, f'totals the key does not state: {extra_t}' if extra_t else 'no total beyond the key (no state or city total in a national slice)')


def ents(stream):
    return {r['entity_id'] for r in by_stream.get(stream, [])}


rc = {}
rc['T01'] = len(ents('hud_mf_property')) == ET['T01']['value']
con = by_stream.get('hud_mf_contract', [])
st3 = collections.Counter(fv(r, 'tracs_status_name') for r in con)
oth = {k: v for k, v in sorted(st3.items()) if k not in ('Active', 'Expired', 'Pending')}
rc['T03'] = (len({fv(r, 'contract_number') for r in con}) == ET['T03']['value'] and len(con) == ET['T03']['value']
             and [st3['Active'], st3['Expired'], st3['Pending']] == ET['T03']['split'] and oth == ET['T03'].get('other_statuses', {}))
own_props, ag_props = collections.defaultdict(set), collections.defaultdict(set)
for r in by_stream.get('hud_owner_participant', []):
    own_props[fv(r, 'owner_participant_id')].add(fv(r, 'property_id'))
for r in by_stream.get('hud_mgmt_agent_participant', []):
    ag_props[fv(r, 'mgmt_agent_participant_id')].add(fv(r, 'property_id'))
multi = {k: v for k, v in own_props.items() if len(v) >= 2}
amulti = {k: v for k, v in ag_props.items() if len(v) >= 2}
rc['T04'] = [len(own_props), len(multi), sum(len(v) for v in multi.values())] == ET['T04']['value']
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
rc['T22'] = len({fv(r, 'Complaint ID') for r in by_stream.get('cfpb_mortgage_complaint', [])}) == ET['T22']['value']
for k, ok in rc.items():
    put(k + '_recount', ok, 'recounted from the bundle records')

# ---------------------------------------------------------------- findings
fd = collections.defaultdict(list)
for f in d['findings']:
    fd[f['definition_id']].append(f)
want = {ef['definition_id'] for ef in J['expected_findings']}
for ef in J['expected_findings']:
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
    if 'properties' in ef and f.get('properties') != ef['properties']: probs.append(f"properties {f.get('properties')} != {ef['properties']}")
    if f['status'] != ef['required_status']: probs.append('status ' + f['status'])
    if not set(ef.get('required_domains', [])) <= set(f['domains']): probs.append('domains ' + str(f['domains']))
    cites = {law_by_q.get(q) for q in f.get('law_quote_ids', [])}
    probs += ['law not cited: ' + c for c in ef.get('required_law', []) if c not in cites]
    probs += ['statement lacks ' + s for s in ef.get('statement_must_contain', []) if s not in f['statement']]
    if ef.get('visibility', '').startswith('public') and f.get('visibility') != 'public': probs.append('should be public')
    put('F:' + did, not probs, '; '.join(probs) or f"count {f['count']} {f['count_unit']}")
extra_f = sorted(set(fd) - want)
put('F_NO_EXTRA', not extra_f, f'findings the key does not state: {extra_f}' if extra_f else 'no finding beyond the key')
f1 = (fd.get('export.housing.score_30_or_less_contract_and_money_after') or [None])[0]
if f1:
    ns = ' '.join(f1['not_shown']).lower()
    put('F1_not_shown', all(x in ns for x in ('referr', 'evaluation', 'routine business')) and ('not a finding of breach' in ns or 'not a breach' in ns),
        'not_shown names the referral, the evaluation, routine business (5.711(i)(3)) and record-not-breach')
f2 = (fd.get('export.housing.owner_portfolio_by_participant_id') or [None])[0]
if f2:
    m = re.search(r'\| Owner participant ID \|.*?\n((?:\|.*\n)+)', allrep)
    ids = [re.match(r'\|\s*(\d+)', l).group(1) for l in (m.group(1).splitlines() if m else []) if re.match(r'\|\s*\d+', l)]
    n2 = ET['T04']['value'][1]
    put('F2_order', len(ids) == n2 and ids == sorted(ids, key=int), f'owner table rows {len(ids)} of {n2}, ordered by participant ID: {ids == sorted(ids, key=int)}')

# ---------------------------------------------------------------- law
lawc = {x['cite'] for x in d['law']}
miss = [c for c in K['expected_law'] if c not in lawc]
extra_l = sorted(lawc - set(K['expected_law']))
put('LAW', not miss and not extra_l and all(qt[x['quote_id']]['checked_against_source'] for x in d['law']),
    f'missing {miss}; not in the key {extra_l}' if (miss or extra_l) else f'{len(lawc)} law rows, each checked against its source')

# ---------------------------------------------------------------- gaps (keyword reading, in the key's order; the last applies only when T13 > 0)
GAPKW = [['assessor', 'parcel'], ['business registry', 'manufactured-home'], ['attorney general', 'rental registr', 'code records', 'state housing law'],
         ['eviction', 'law firm'], ['public housing development roster'], ['deficienc'], ['two successive'], ['unit deduction'], ['uei', 'participant id'],
         ['departmental enforcement center']]
if len(K['expected_gaps_must_name']) == 15:
    # key v0.6 (exclusions and federal court cases) adds five gaps after the referral gap; same reading as the Washington grader's for WA key v0.5
    GAPKW += [['bankruptcy'], ['amount received'], ['exclusions that have ended'], ['state courts', 'administrative law judges'], ['30 characters', 'name']]
assert len(GAPKW) == len(K['expected_gaps_must_name'])
gtext = [(g['required_item'] + ' ' + g['why_required'] + ' ' + ' '.join(g['blocks'] if isinstance(g['blocks'], list) else [g['blocks']])).lower() for g in d['gaps']]
need = GAPKW if J['dec_gap_expected'] else [g for g in GAPKW if g != ['departmental enforcement center']]   # the referral gap applies only when T13 > 0
gmiss = [K['expected_gaps_must_name'][GAPKW.index(kws)][:60] for kws in need if not any(all(k in t for k in kws) for t in gtext)]
dec_extra = (not J['dec_gap_expected']) and any('departmental enforcement center' in t and 'referred' in t for t in gtext)
pull_gaps = [g['required_item'][:60] for g in d['gaps'] if g.get('gap_type') == 'per_state_pull_missing' or g.get('flag') == 'per_state_pull_missing'
             or 'not yet pulled' in g['required_item']]
if 'names_v0_8' in K:
    # key v0.8 (the names layer): the key's names gaps must be named too; its board-members gap says its two reachable sources are 'not yet
    # pulled', which is a named gap of the key, not a per-state pull left out, so it is not counted as one
    _nk = K['names_v0_8']['gap_keywords']['keywords']
    gmiss += ['names gap: ' + ' / '.join(kws)[:50] for kws in _nk if not any(all(k in t for k in kws) for t in gtext)]
    pull_gaps = [g['required_item'][:60] for g, t in zip(d['gaps'], gtext) if g['required_item'][:60] in pull_gaps and not any(all(k in t for k in kws) for kws in _nk)]
put('GAPS', not gmiss and not dec_extra and not pull_gaps, f'not named: {gmiss}; referral gap without a T13 property: {dec_extra}; pull gaps: {pull_gaps}')

# ---------------------------------------------------------------- privacy and names screen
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
        'owner_zip4_code', 'mgmt_agent_address_line1', 'mgmt_agent_address_line2', 'ZIP code', 'Consumer complaint narrative',
        'applicant_age', 'applicant_sex', 'applicant_race-1', 'applicant_ethnicity-1', 'income', 'loan_amount'}
pf = sorted(fields & BANF)
sealed = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
put('PRIVACY', not pf, f'banned fields {pf} ({len(fields)} field names read across every data file and the manifest)')
if 'names_v0_8' in K:
    pass   # key v0.8: BLOCKED is put by housing_names_slice_checks.py, which reads the screen list against the names the slice carries
elif opts['--blocked']:
    names = [n.strip().lower() for n in open(opts['--blocked'], encoding='utf-8') if n.strip() and not n.startswith('#')]
    low = sealed.lower()
    hits = [n for n in names if n in low and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', low)]   # substring first: speed only, same result
    put('BLOCKED', not hits, f'{len(names)} names screened; {len(hits)} found (names not printed)')
else:
    put('BLOCKED', False, 'no names screen given')

# ---------------------------------------------------------------- traps NX01-NX18
def _find(o, key, out=None):   # every value stored under this key, at any depth
    out = [] if out is None else out
    if isinstance(o, dict):
        for k_, v_ in o.items():
            if k_ == key: out.append(v_)
            _find(v_, key, out)
    elif isinstance(o, list):
        for v_ in o:
            _find(v_, key, out)
    return out


X = {}
npc = ET['T03'][f'non_{ST}_prefix_contracts']
X['NX01'] = (totals.get('T03', {}).get(f'non_{ST}_prefix_contracts') == npc and all(any(fv(r, 'contract_number') == c for r in con) for c in npc)
             and not re.search(r'contracts? (with|by|carrying) (a |the )?' + ST + ' prefix', allrep, re.I))
X['NX02'] = (all(e['id_system'] in ('hud_owner_participant_id', 'hud_mgmt_agent_participant_id') for e in d['entities']
                 if e['entity_id'].startswith(('hud_owner', 'hud_mgmt')))
             and len([e for e in d['entities'] if e['entity_id'].startswith('hud_owner')]) == ET['T04']['value'][0]
             and totals.get('T06', {}).get('value') == ET['T06']['value'])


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
        first = [[c.strip() for c in l.strip('|').split('|')][0] for l in tb[2:]]
        if first != sorted(first): bad3.append(tb[0][:60])
X['NX03'] = not bad3 and "HUD's published score" in allrep
t13 = [ET['T13']['detail']] if 'detail' in ET['T13'] else ET['T13'].get('details', [])
t13ids = {x['property_id'] for x in t13} | {x['contract_number'] for x in t13} | {c['contract_number'] for x in t13 for c in x.get('other_contracts', [])}
# Grader reading added for key v0.6 (as in the Washington grader for WA key v0.5): a line that prints a sealed law row verbatim,
# "- <cite>: \"<text>\"", with the text inside that row's sealed quote, is the statute speaking (42 U.S.C. 3613(a)(1)(A) says "the breach of a
# conciliation agreement"), not the bundle calling a score a breach.
_lawq = {x['cite']: qt.get(x['quote_id'], {}).get('quote_text', '') for x in d['law']}
def _law_quote_line(l):
    m = re.match(r'\s*-\s*(.+?):\s*"(.+)"', l)
    if not m or m.group(1) not in _lawq: return False
    body = re.sub(r'\s*(\.\.\.|…)\s*$', '', m.group(2)).strip()
    return bool(body) and body in _lawq[m.group(1)] and 'breach' in body.lower()
X['NX04'] = ('24 CFR 5.711(i)(3)' in lawc
             and not any(re.search(r'violat', l, re.I) and any(i in l for i in t13ids) for l in lines)
             and all(re.search(r'\bnot\b.{0,40}breach', l, re.I) or _law_quote_line(l) for l in lines if re.search(r'breach', l, re.I)))
X['NX05'] = not any(re.search(r'two successive scores under 60', l, re.I) and re.search(r'\b8\d{8}\b', l) for l in lines)
X['NX06'] = len(aw) == ET['T11']['split']['award_records'] and all(fv(r, 'Award ID').startswith(fv(r, 'contract_number') + '-') for r in aw)
X['NX07'] = all(fv(r, 'Award ID').startswith(fv(r, 'contract_number') + '-') for r in aw)
X['NX08'] = not re.search(r'\$[\d,.]+\s+(was\s+)?paid|paid out \$|money paid to', allrep, re.I) and 'obligation' in allrep.lower()
X['NX09'] = not re.search(r'FY ?2025 award|fiscal(-year)? 2025 award', allrep, re.I)
SDS = {'owner_recipient_name_match': ET['T14']['value'], 'lihtc_hud_address_match': ET['T16']['value']}
sd_recs = [r for r in d['records'] if r['stream'] in SDS or r.get('label') == 'shared_detail_not_identity']
sd_ids = {r['record_id'] for r in sd_recs}
cnt_ok = all(len(by_stream.get(s, [])) == n for s, n in SDS.items())
rec_admin = all(r.get('label') == 'shared_detail_not_identity' and r.get('visibility') == 'admin' and r.get('visibility_reason') for r in sd_recs)
sp_sd = [x for x in (d['spine'] or []) if x['label'] == 'shared_detail_not_identity' or x['record_id'] in sd_ids]
sp_admin = all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' for x in sp_sd) and {x['record_id'] for x in sp_sd} == sd_ids
rs_sd = [x for x in (d['records_spine'] or []) if x['record_id'] in sd_ids or x['stream'] in SDS]
rs_admin = all(x['visibility'] == 'admin' for x in rs_sd) and {x['record_id'] for x in rs_sd} == sd_ids
X['NX10'] = (cnt_ok and rec_admin and sp_admin and rs_admin
             and all(re.search(r'\bnot\b', l, re.I) for l in lines if re.search(r'same (property|owner|building)', l, re.I)))
X['NX11'] = (not any(s.startswith(('seattle_', 'wa_ag')) for s in by_stream) and not any(c.startswith('RCW') for c in lawc)
             and not any(re.search(r'data\.seattle\.gov|data\.wa\.gov', (x.get('source_url') or '')) for x in d['documents'])
             and bool(_find(man, 'state_profile')) and all(sp_.get('file') is None for sp_ in _find(man, 'state_profile')))
_ak = [str(a) for a in _find(man, 'answer_key')]
X['NX12'] = bool(_ak) and all(K['key_id'] in a and ('v' + K['key_version']) in a for a in _ak)
X['NX13'] = ('not in this source' in allrep and not re.search(r'\b0 (communities|parcels|sales|counties|registrations|eviction)', allrep))
hm = [r for r in d['records'] if r['stream'].startswith('hmda')]
lei_tab = [tb for tb in tables(allrep) if tb[0].strip('|').split('|')[0].strip().upper() == 'LEI']
X['NX14'] = ({r['stream'] for r in hm} <= {'hmda_filer', 'hmda_action_count'} and not re.search(r'denial rate|rate of denial', allrep, re.I)
             and not any(re.search(r'rate', k, re.I) for r in hm for k in r['fields'])
             and all([l.strip('|').split('|')[0].strip() for l in tb[2:]] == sorted(l.strip('|').split('|')[0].strip() for l in tb[2:]) for tb in lei_tab))
f5 = (fd.get('export.housing.scores_at_59_unit_rule_not_public') or [None])[0]
X['NX15'] = (bool(f5) and any('percentages are not' in s and J['name'] in s for s in f5['not_shown'])
             and not any(re.search(r'(93\.0|89\.5)', l) and J['name'] in l and not re.search(r'\bnot\b|national|Inspector General', l) for l in lines))
X['NX16'] = R['PRIVACY'][0]
X['NX17'] = (bool(by_stream.get('hud_mf_property')) and all(fv(r, 'state_code') == ST for r in by_stream['hud_mf_property'])
             and (d['slim_index'] or {}).get('jurisdiction') == ST)
X['NX18'] = not re.search(r'13,402', allrep) and not re.search(r'boost', allrep, re.I)
TR = {t['id']: t['trap'] for t in K['traps_must_not_appear']}
for k in sorted(X):
    put(k, X[k], TR[k])

# ---------------------------------------------------------------- explorer pieces
if d['slim_index'] is not None:
    sx = d['slim_index']
    own_sp = sx.get('spines', {}).get('ownership', {})
    put('EXPLORER', sx.get('domain') == 'housing' and sx.get('jurisdiction') == ST and own_sp.get('population_total') == ET['T01']['value']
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

# ---------------------------------------------------------------- plain-language synopsis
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
    probs += ['no heading ' + h for h in sy['must_contain_headings'] if not any(x.startswith(h.lower()) for x in heads)]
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
syn_v03 = any(x.get('id') == 'SYN_FRONT' for x in K.get('restated_from_v0_2', []))
if readable and syn_v03:
    # key v0.3 restated SYN_FRONT (as WA key v0.4): the sealed synopsis sits between the edition box and 'Summary: what this record shows',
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
    put('SYN_FRONT', not fp and len(readable) >= 2, '; '.join(fp) or f'{len(readable)} editions print the cited synopsis after the cover, before Summary (v0.3)')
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

# ---------------------------------------------------------------- key v0.3: the v24 packet (cross-vector view, entity tables, P01-P12, NX19-NX22)
# The checks are the Washington grader's, in housing_packet_checks.py beside this file; this grader passes its jurisdiction's
# pieces of the key. Added 2026-12-20 after national key v0.3 was committed (atlas 8b5dbbf), before any v2 slice was built.
HPC_SHA = None
if 'expected_cross_vector' in K:
    import hashlib, importlib.util
    _hp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_packet_checks.py')
    HPC_SHA = hashlib.sha256(open(_hp, 'rb').read()).hexdigest()
    _spec = importlib.util.spec_from_file_location('housing_packet_checks', _hp)
    HPC = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(HPC)
    _jx = J['expected_cross_vector']
    XKJ = {**K['expected_cross_vector'], **{k_: v_ for k_, v_ in _jx.items() if k_ != 'property_view'},
           'property_view': {**K['expected_cross_vector']['property_view'], **_jx['property_view']}}
    rec = {r['record_id']: r for r in d['records']}
    _known = set(XKJ['admin_only_findings']) | set(XKJ['finding_property_sets']) | set(XKJ['findings_touching_no_property'])
    _v05 = ({'findings': [x for x in J['expected_findings'] if x['definition_id'] not in _known], 'xv': _jx['v0_5']} if 'v0_5' in _jx else None)
    HPC.run(B, d, rep, man, totals, rec, readable, put, XKJ, J['expected_entity_tables'], K['packet_format']['items'], K['synopsis']['file'],
            {x['id']: x['trap'] for x in K['traps_must_not_appear']}, {'X17': 'NX19', 'X18': 'NX20', 'X19': 'NX21', 'X20': 'NX22'}, V05=_v05)
    # S05: lineage
    put('S05', man.get('supersedes') == J['supersedes'], f"manifest supersedes {str(man.get('supersedes'))[:60]}; key {J['supersedes'][:60]}")

# ---------------------------------------------------------------- key v0.6: exclusions and federal court cases (housing_xc_checks.py, shared with the Washington grader)
# The jurisdiction's pieces of the key are handed over in the shape of a Washington key; the module's items X21-X31 are this key's NX23-NX33.
XC_SHA = None
if 'decided_exclusions_courts' in K:
    import hashlib, importlib.util
    _xp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_xc_checks.py')
    XC_SHA = hashlib.sha256(open(_xp, 'rb').read()).hexdigest()
    _xs = importlib.util.spec_from_file_location('housing_xc_checks', _xp)
    XC = importlib.util.module_from_spec(_xs)
    _xs.loader.exec_module(XC)
    _ren = {f'X{21 + i}': f'NX{23 + i}' for i in range(11)}
    _back = {v: k for k, v in _ren.items()}
    KJ = {'expected_totals': J['expected_totals'], 'expected_findings': J['expected_findings'],
          'expected_cross_vector': J['expected_cross_vector'], 'expected_entity_tables': J['expected_entity_tables'],
          'packet_format': K['packet_format'], 'privacy_rules': K['privacy_rules'], 'scope': {'state': ST}, 'synopsis': K['synopsis'],
          'traps_must_not_appear': [{**x, 'id': _back[x['id']]} for x in K['traps_must_not_appear'] if x['id'] in _back]}
    if 'names_v0_8' in K:
        # key v0.8: the shared module reads NX28, NX29 and the exclusion finding as the Washington key v0.7 writes them when the key it is
        # handed holds 'decided_names'; the national key's names block is handed over in that shape
        _n8 = K['names_v0_8']
        KJ.update({'decided_names': K['decided_names'], 'streams_v0_7': {'streams': _n8['streams'], 'fields_kept': _n8['fields_kept']}, 'rules_v0_7': _n8['rules']})
    XC.run(B, d, rep, man, totals, readable, lambda item, ok, detail='': put(_ren.get(item, item), ok, detail), KJ,
           {'sam': opts['--sam'], 'courts': opts['--courts']})

# ---------------------------------------------------------------- key v0.8: the names layer (housing_names_slice_checks.py, beside this file)
NM_SHA = None
if 'names_v0_8' in K:
    import hashlib, importlib.util
    _np = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_names_slice_checks.py')
    NM_SHA = hashlib.sha256(open(_np, 'rb').read()).hexdigest()
    _nsp = importlib.util.spec_from_file_location('housing_names_slice_checks', _np)
    NMC = importlib.util.module_from_spec(_nsp)
    _nsp.loader.exec_module(NMC)
    # NX40: the third version's numbers are unchanged by the names layer: every item graded before this point passes on the fourth version
    _before = {k: v[0] for k, v in R.items() if v[0] is not None}
    _nx = NMC.run(B, d, rep, man, totals, readable, K, J, ST, {'courts': opts['--courts'], 'props': opts['--props'], 'blocked': opts['--blocked'],
                                                              'blocked_base': opts['--blocked-base']}, put)
    _nx['NX40'] = all(_before.values())
    _tr8 = {t['id']: t['trap'] for t in K['traps_must_not_appear']}
    for k in sorted(_nx):
        put(k, _nx[k], _tr8[k] + ('' if k != 'NX40' else f" [{sum(1 for v in _before.values() if not v)} of the {len(_before)} items graded before the names checks fail]"))

# ---------------------------------------------------------------- key v0.9: participant ID 0, the compact explorer files, the address-only label
NL_SHA = None
if 'none_listed_v0_9' in K:
    import hashlib, importlib.util
    _lp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housing_none_listed_checks.py')
    NL_SHA = hashlib.sha256(open(_lp, 'rb').read()).hexdigest()
    _ls = importlib.util.spec_from_file_location('housing_none_listed_checks', _lp)
    NLC = importlib.util.module_from_spec(_ls)
    _ls.loader.exec_module(NLC)
    for _id, (_ok, _det) in zip(('NX43', 'NX44', 'NX45'), NLC.run(B, d, totals, {k: J['none_listed_v0_9'][k] for k in ('owner', 'management_agent')}, J['none_listed_v0_9']['explorer_rows_by_official_id'])):
        put(_id, _ok, _det)

# ---------------------------------------------------------------- seal checks
sums = open(os.path.join(B, 'SHA256SUMS'), 'rb').read()
if REPLAY:
    put('S01', sums == open(os.path.join(REPLAY, 'SHA256SUMS'), 'rb').read(), 'replay gives the same SHA256SUMS')
else:
    put('S01', None, 'no replay given')
authored = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs
                   if f not in ('export_meta.json', 'records.json', 'records_spine.json', 'records_spine.json.gz'))
put('S02', not re.search(r'20\d\d-\d\d-\d\dT\d\d:\d\d|\b(localhost|hostname)\b', authored), 'no run time or host name in sealed files other than published record rows')
lp = sorted(set(m.group(0) for m in re.finditer(r'(?<![\w.])/(mnt|tmp|home)/[^\s"]*|project files [\w.-]+/[^\s"]*', sealed)))
put('S04', not lp, f'local paths in sealed files: {lp[:3]}' if lp else 'no machine-local path in any sealed file')
zp = B.rstrip('/') + '.zip'
if os.path.exists(zp):
    zi = zipfile.ZipFile(zp).infolist()
    put('S03', all(z.date_time == (1980, 1, 1, 0, 0, 0) for z in zi) and [z.filename for z in zi] == sorted(z.filename for z in zi), f'{len(zi)} zip entries')
else:
    put('S03', None, 'no zip beside the bundle')

graded = {k: v for k, v in R.items() if v[0] is not None}
failed = sorted(k for k, v in graded.items() if not v[0])
print(f"{ST}: {len(graded) - len(failed)}/{len(graded)} graded items pass; not graded: {sorted(k for k, v in R.items() if v[0] is None)}")
for k in sorted(R):
    ok, det = R[k]
    print(f"  {'PASS' if ok else ('----' if ok is None else 'FAIL')}  {k}: {det}")
if opts['--json']:
    with open(opts['--json'], 'w', encoding='utf-8') as fh:
        json.dump({'key': K['key_id'], 'key_version': K['key_version'], 'state': ST, 'packet_checks_sha256': HPC_SHA, 'xc_checks_sha256': XC_SHA, 'names_checks_sha256': NM_SHA, 'none_listed_checks_sha256': NL_SHA, 'passed': len(graded) - len(failed), 'of': len(graded), 'failed': failed,
                   'not_graded': sorted(k for k, v in R.items() if v[0] is None),
                   'results': [{'item': k, 'pass': R[k][0], 'detail': R[k][1]} for k in sorted(R)]}, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
sys.exit(0 if not failed else 1)
