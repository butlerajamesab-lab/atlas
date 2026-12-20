#!/usr/bin/env python3
"""Grade one US mental health federal slice (or the roll-up) against US_MENTAL_HEALTH_FEDERAL_SLICE_KEY.

Counts are recomputed from the bundle's records, spine and slim index, never taken from the
bundle's own totals; the bundle's totals N01 to N19 are then compared with the key as well.
Usage:
  python3 -I grade_mh_federal_key.py slice <key.json> <bundle_dir> <JURISDICTION> [<replay_bundle_dir>] [--json out.json]
  python3 -I grade_mh_federal_key.py rollup <key.json> <rollup_bundle_dir> <bundles_parent_dir> [<replay_bundle_dir>] [--json out.json]
"""
import collections, hashlib, json, os, re, sys

def sha_list(xs):
    return hashlib.sha256('\n'.join(sorted(xs)).encode()).hexdigest()
def load(b, rel):
    return json.load(open(os.path.join(b, rel), encoding='utf-8'))
def seal_of(b):
    return hashlib.sha256(open(os.path.join(b, 'SHA256SUMS'), 'rb').read()).hexdigest()
def files_match(b):
    """Every file SHA256SUMS lists still has the hash it lists. Without this the Seal item only showed that export_meta agrees with
    SHA256SUMS, so an edited report or record file still passed it (shared check 11 caught it; now this grader does too)."""
    bad = []
    for line in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines():
        h, rel = line.split('  ', 1)
        fp = os.path.join(b, rel)
        if not os.path.exists(fp) or hashlib.sha256(open(fp, 'rb').read()).hexdigest() != h:
            bad.append(rel)
    return bad
def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0

RANK = re.compile(r'\b(rank|ranked|ranking|worst|best|top 10|top ten|highest|lowest|leading)\b', re.I)
SCORE = re.compile(r'\b(score|scores|scored|rating|ratings|stars?|confidence)\b', re.I)
WHILE_EXCL = re.compile(r'while excluded|after being excluded|after the exclusion|despite the exclusion', re.I)
WA_ONLY = re.compile(r'disability rights washington|trueblood|washington state department of health|doh\.wa\.gov|findtreatment_exportsasjson_v2_wa|app\.leg\.wa\.gov|\brcw\b', re.I)
QFAM = [lambda t: 154 <= qn(t) <= 214, lambda t: 489 <= qn(t) <= 509, lambda t: t in ('A0405', 'A0406')]
def qn(t):
    t = t or ''
    return int(t[1:]) if t[:1] == 'A' and t[1:].isdigit() else -1
TXT = 'Statement of Deficiency Text (parts 1 to 4 joined)'

class G:
    def __init__(self):
        self.items = []
    def ok(self, iid, cond, detail=''):
        self.items.append({'id': iid, 'pass': bool(cond), 'detail': '' if cond else str(detail)[:600]})

def report_text(b):
    out = []
    rd = os.path.join(b, 'report')
    for n in sorted(os.listdir(rd)) if os.path.isdir(rd) else []:
        out.append(open(os.path.join(rd, n), encoding='utf-8').read())
    return '\n'.join(out)

def builder_hits(rx, txt, recs):
    """Words the builder wrote that match rx. Key X01 and X02 are about the builder's own words ("words ... added by the builder").
    Text copied verbatim from a source record, such as a hospital's name as CMS publishes it (NORTH STAR HOSPITAL), is not the
    builder's word. A match is set aside only when it lies inside such a copied value that is longer than the matched word,
    so a bare word in the builder's own text always counts."""
    vals = set()
    for r in recs:
        f = r.get('fields', {})
        cands = [v for v in f.values() if isinstance(v, str)]
        if 'Prscrbr_First_Name' in f:
            cands.append(f"{f.get('Prscrbr_First_Name', '')} {f.get('Prscrbr_Last_Org_Name', '')}")
        if 'LAST NAME - OWNER' in f:
            fi, mi, la = f.get('FIRST NAME - OWNER', ''), f.get('MIDDLE NAME - OWNER', ''), f.get('LAST NAME - OWNER', '')
            cands += [' '.join((fi + ' ' + la).split()), ' '.join((fi + ' ' + mi + ' ' + la).split())]
        for v in cands:
            v = v.strip()
            if v and rx.search(v):
                vals.add(v.lower())
    hits = []
    for line in txt.splitlines():
        ms = list(rx.finditer(line))
        if not ms:
            continue
        low, cover = line.lower(), []
        for v in vals:
            i = low.find(v)
            while i >= 0:
                cover.append((i, i + len(v))); i = low.find(v, i + 1)
        for m in ms:
            if not any(a <= m.start() and m.end() <= b and (b - a) > len(m.group(0)) for a, b in cover):
                hits.append(m.group(0))
    return hits

def grade_slice(K, b, st, replay=None):
    g = G(); E = K['per_jurisdiction'][st]; T = K['template']
    recs = load(b, 'data/records.json'); spine = load(b, 'data/spine.json'); rsp = load(b, 'data/records_spine.json')
    si = load(b, 'data/slim_index.json'); man = load(b, 'manifest.json'); docs = load(b, 'data/documents.json'); gaps = load(b, 'data/gaps.json')
    finds = load(b, 'data/findings.json')
    by = collections.defaultdict(list)
    for r in recs:
        by[r['stream']].append(r)
    # X15 records per stream
    cnt = {s: len(by.get(s, [])) for s in E['records_by_stream']}
    g.ok('X15a records per stream', cnt == E['records_by_stream'], {s: (cnt[s], E['records_by_stream'][s]) for s in cnt if cnt[s] != E['records_by_stream'][s]})
    g.ok('X15b record count', len(recs) == E['record_count'], (len(recs), E['record_count']))
    g.ok('X15c no other stream', set(by) <= set(E['records_by_stream']), sorted(set(by) - set(E['records_by_stream'])))
    g.ok('X15d record ids unique', len({r['record_id'] for r in recs}) == len(recs), 'repeated record_id')
    # POS psych / unit / roster
    ps = by['cms_pos_psych_hospital']; un = by['cms_pos_psych_unit_hospital']
    act = [r for r in ps if r['fields']['PGM_TRMNTN_CD'] == '00']
    g.ok('N01', [len(ps), len(act)] == E['N01_psych_hospital_ccns_all_statuses_active'], [len(ps), len(act)])
    g.ok('N01 jurisdiction', all(r['fields']['STATE_CD'] == st for r in ps + un), 'a POS record of another state')
    g.ok('N02', sum(int(r['fields']['BED_CNT']) if r['fields']['BED_CNT'].isdigit() else 0 for r in act) == E['N02_beds_at_active_psych_hospitals'], 'beds')
    ub = [int(r['fields']['PSYCH_UNIT_BED_CNT']) for r in un]
    g.ok('N03', [len(un), sum(ub), min(ub, default=0), max(ub, default=0)] == E['N03_unit_hospitals_beds_fewest_most'], [len(un), sum(ub)])
    roster = {r['entity_id'] for r in act} | {r['entity_id'] for r in un}
    g.ok('N04', [len(act), len(un), len(roster)] == E['N04_roster_psych_unit_together'], [len(act), len(un), len(roster)])
    g.ok('X08a roster sha', sha_list(roster) == E['roster_ccns_sha256'], sha_list(roster))
    g.ok('X08b slim facility_entity_ids', sha_list(si.get('facility_entity_ids') or []) == E['roster_ccns_sha256'] and si.get('facility_total') == E['N04_roster_psych_unit_together'][2],
         (si.get('facility_total'), len(si.get('facility_entity_ids') or [])))
    g.ok('X07 domain and jurisdiction', si.get('domain') == 'mental_health' and si.get('jurisdiction') == st, (si.get('domain'), si.get('jurisdiction')))
    if 'slim_entities' in E:   # key v0.2 and later: slim index lists only roster CCNs and spine-pointed entities
        en = {e['entity_id']: e.get('name_as_listed') for e in load(b, 'data/entities.json')}
        se = si.get('entities', []); sids = [e['entity_id'] for e in se]
        expect = set(si.get('facility_entity_ids') or []) | {r['entity_id'] for r in spine}
        g.ok('X19 slim entities', len(sids) == len(set(sids)) == E['slim_entities'] and sha_list(sids) == E['slim_entities_sha256'] and set(sids) == expect
             and all(e.get('name_as_listed') == en.get(e['entity_id']) for e in se), (len(sids), E['slim_entities']))
    # PRTF, IPF
    pr = by['cms_iqies_prtf']
    g.ok('N05', [len(pr), sum(1 for r in pr if r['fields']['pgm_trmntn_cd'].strip() == '00')] == E['N05_prtf_rows_active'] and all(r['fields']['state_cd'] == st for r in pr), len(pr))
    ipf = by['cms_ipf_quality_facility']; psall = {r['entity_id'] for r in ps}; unc = {r['entity_id'] for r in un}
    g.ok('N06', [len(ipf), sum(1 for r in ipf if r['entity_id'] in psall), sum(1 for r in ipf if r['entity_id'] in unc)] == E['N06_ipf_rows_psych_unit_other'] and all(r['fields']['State'] == st for r in ipf), len(ipf))
    ipf_ids = {r['entity_id'] for r in ipf}
    g.ok('N07', [sum(1 for c in unc if c in ipf_ids), sum(1 for c in unc if c not in ipf_ids)] == E['N07_unit_hospitals_with_ipf_row_without'], 'unit hospitals with/without IPF row (in-jurisdiction rows)')
    area = by['cms_ipf_quality_area']
    g.ok('IPF labels', all(r.get('label') == 'facility_self_reported_unverified' for r in ipf + area) and {r['entity_id'] for r in area} == ({st, 'US'} if E['ipf_state_row_present'] else {'US'}), 'IPF label or area rows')
    # QCOR
    q = by['qcor_psych_citation']
    exp8 = E['N08_qcor_psych_rows_memo_citations_ccns_condition_events']
    g.ok('N08 citations', [len(q), len({r['entity_id'] for r in q}), sum(1 for r in q if r['fields']['Deficiency Tag Type'] == 'Condition')] == [exp8[2], exp8[3], exp8[4]],
         [len(q), len({r['entity_id'] for r in q})])
    g.ok('N08 never memo', all(r['fields']['Deficiency Tag Type'] != 'Memo' for r in q) and all(r['entity_id'] in psall for r in q), 'memo row or CCN outside the psychiatric hospitals')
    fam = [x for fn in QFAM for x in (sum(1 for r in q if fn(r['fields']['Deficiency Tag'])), len({r['entity_id'] for r in q if fn(r['fields']['Deficiency Tag'])}))]
    g.ok('N09', fam == E['N09_qcor_psych_families_citations_hospitals'], fam)
    bad_txt = [r['record_id'] for r in q if TXT in r['fields'] and (not any(fn(r['fields']['Deficiency Tag']) for fn in QFAM) or str(r.get('label', '')).startswith('held'))]
    miss_txt = [r['record_id'] for r in q if any(fn(r['fields']['Deficiency Tag']) for fn in QFAM) and TXT not in r['fields'] and not str(r.get('label', '')).startswith('held')]
    g.ok('X11 text rule', not bad_txt and not miss_txt, {'text where not allowed': bad_txt[:3], 'text missing': miss_txt[:3]})
    uq = by['qcor_unit_hospital_counts']
    g.ok('N10', [len(uq), sum(int(r['fields']['Citations, whole hospital']) for r in uq)] == E['N10_qcor_unit_hospitals_citations_whole_hospital'] and {r['entity_id'] for r in uq} == unc,
         [len(uq), sum(int(r['fields']['Citations, whole hospital']) for r in uq)])
    # enrollments and owners
    en = by['cms_hospital_enrollment']; actc = {r['entity_id'] for r in act}
    g.ok('N11', len(en) == E['N11_enrollment_rows_active_psych'] and all(r['entity_id'] in actc for r in en), len(en))
    oo = by['cms_hospital_owner_org']; oi = by['cms_hospital_owner_individual']
    ctrl = [r for r in oo if r['fields']['ROLE CODE - OWNER'] in ('34', '35', '43')]
    n12 = [len({r['entity_id'] for r in ctrl}), len(act), len({r['fields']['ORGANIZATION NAME - OWNER'] for r in ctrl}), len(oi)]
    g.ok('N12', n12 == E['N12_owner_hospitals_orgs_individual_rows'], n12)
    n13 = [len(oi), len({r['fields']['ASSOCIATE ID - OWNER'] for r in oi}), len({r['entity_id'] for r in oi})]
    g.ok('N13', n13 == E['N13_owner_individual_rows_people_hospitals'], n13)
    g.ok('N14', len(oo) == E['N14_owner_org_rows'], len(oo))
    g.ok('X06a owner individuals', all(set(r['fields']) == set(T['streams']['cms_hospital_owner_individual']['fields']) and r.get('label') == 'cms_owner_file_as_published' for r in oi), 'field set or label')
    # Part D
    pd = by['partd_prescriber_2024']; PDK = T['streams']['partd_prescriber_2024']['fields']
    g.ok('X12 Part D fields and label', all(list(sorted(r['fields'])) == sorted(PDK) and r.get('label') == 'cms_part_d_as_published' for r in pd), 'field set or label')
    g.ok('X06b no street', all('Prscrbr_St1' not in r['fields'] and 'Prscrbr_St2' not in r['fields'] for r in pd), 'street field present')
    npis = {r['entity_id'] for r in pd}
    g.ok('X09 Part D NPI set', sha_list(npis) == E['partd_npis_sha256'] and len(npis) == len(pd), sha_list(npis))
    n16 = [len(pd), sum(1 for r in pd if r['fields']['Opioid_Tot_Clms'] and fnum(r['fields']['Opioid_Tot_Clms']) > 0), sum(1 for r in pd if r['fields']['Opioid_Tot_Clms'] == ''),
           sum(1 for r in pd if r['fields']['Antpsyct_GE65_Tot_Clms'] and fnum(r['fields']['Antpsyct_GE65_Tot_Clms']) > 0), sum(1 for r in pd if r['fields']['Antpsyct_GE65_Tot_Clms'] == '')]
    g.ok('N16', n16 == E['N16_partd_prescribers_opioid_shown_blank_antipsych65_shown_blank'], n16)
    # LEIE
    lx = by['oig_leie_exclusion_prescriber']; LK = T['streams']['oig_leie_exclusion_prescriber']
    g.ok('X04 LEIE fields', all(sorted(r['fields']) == sorted(LK['fields']) and not (set(r['fields']) & set(LK['never'])) and r.get('label') == 'oig_list_as_published' for r in lx), 'field set or label')
    lnp = {r['fields']['NPI'] for r in lx}
    xd = sorted(r['fields']['EXCLDATE'] for r in lx)
    iso = lambda d: f'{d[:4]}-{d[4:6]}-{d[6:]}' if len(d) == 8 else d
    n17 = [len(pd), len(lnp), iso(xd[0]) if xd else '', iso(xd[-1]) if xd else '']
    g.ok('N17', n17 == E['N17_leie_prescribers_checked_on_list_earliest_latest'] and lnp <= npis, n17)
    g.ok('N18', len(lx) == E['N18_leie_rows'] and dict(sorted(collections.Counter(r['fields']['EXCLTYPE'] for r in lx).items())) == E['leie_types'], len(lx))
    g.ok('X09 LEIE NPI set', sha_list(lnp) == E['leie_npis_sha256'], sha_list(lnp))
    g.ok('X18 reinstated or waived rows carried', sum(1 for r in lx if r['fields']['REINDATE'].strip('0') or r['fields']['WAIVERDATE'].strip('0')) == E['leie_reinstated_or_waived_rows'], 'count differs')
    # spines
    rows_by = collections.Counter(r['spine_id'] for r in spine)
    g.ok('X16a spine rows', dict(rows_by) == {k: v for k, v in E['spine_rows'].items() if v}, dict(rows_by))
    g.ok('X14 official and public', all(r['label'] == 'official_id' and r['visibility'] == 'public' for r in spine), 'a row not official_id or not public')
    own_ids = {r['fields']['ASSOCIATE ID - OWNER'] for r in oo + oi}
    os_ = [r for r in spine if r['spine_id'] == 'ownership']
    g.ok('N15', [len(os_), len({r['key_value'] for r in os_}), len({r['entity_id'] for r in os_})] == E['N15_ownership_spine_rows_owner_ids_hospitals']
         and all(r['key_system'] == 'cms_pecos_associate_id_owner' for r in os_) and {r['key_value'] for r in os_} == own_ids, len(os_))
    ex = [r for r in spine if r['spine_id'] == 'exclusions']
    g.ok('N19', len(ex) == E['N19_exclusions_spine_rows_official_id'] and all(r['key_system'] == 'npi' for r in ex) and {r['key_value'] for r in ex} == lnp, len(ex))
    sp = si.get('spines', {})
    pop = {k: [v.get('population_total'), v.get('population_unit', '')] for k, v in sp.items()}
    g.ok('X05 populations', all(pop.get(k, [None])[0] == E['population'][k][0] for k in ('ownership', 'exclusions') if E['spine_rows'][k])
         and all('prescriber' in str(pop[k][1]).lower() for k in ('exclusions',) if E['spine_rows'][k]), pop)
    g.ok('X16b records_spine rows', len(rsp) == E['records_spine_rows'] and {r['record_id'] for r in rsp} == {r['record_id'] for r in spine}, len(rsp))
    g.ok('X10 release on records_spine', all(r.get('release') for r in rsp), 'missing release')
    # totals N01..N19 in the manifest equal the key
    tv = {t['id']: t['value'] for t in man.get('totals', [])}
    need = {k.split('_')[0]: v for k, v in E.items() if re.match(r'N\d\d_', k)}
    diff = {k: (tv.get(k), v) for k, v in need.items() if tv.get(k) != v}
    g.ok('Totals N01-N19 as keyed', not diff, diff)
    # words
    txt = report_text(b) + '\n' + '\n'.join(str(f.get('statement', '')) for f in finds)
    h1, h2 = builder_hits(RANK, txt, recs), builder_hits(SCORE, txt, recs)
    g.ok('X01 no ranking words', not h1, h1[:3])
    g.ok('X02 no score words', not h2, h2[:3])
    g.ok('X03 no while-excluded wording', not WHILE_EXCL.search(txt), (WHILE_EXCL.search(txt) or [''])[0])
    g.ok('X13 no WA-only sources', not any(WA_ONLY.search(json.dumps(d)) for d in docs), [d.get('file_name') for d in docs if WA_ONLY.search(json.dumps(d))][:3])
    gt = [json.dumps({k: x.get(k) for k in ('required_item', 'blocks')}, ensure_ascii=False).lower() for x in gaps]
    miss = [x['id'] for x in K['gaps_must_name'] if not any(all(w.lower() in t for w in x['keywords']) for t in gt)]
    g.ok('Gaps named', not miss, miss)
    # seal and replay
    meta = load(b, 'export_meta.json')
    fb = files_match(b)
    g.ok('Seal', meta.get('seal') == seal_of(b) and not fb, (meta.get('seal'), seal_of(b), fb[:3]))
    if replay:
        g.ok('Replay identical', open(os.path.join(b, 'SHA256SUMS'), 'rb').read() == open(os.path.join(replay, 'SHA256SUMS'), 'rb').read(), 'SHA256SUMS differ')
    return g

def grade_rollup(K, b, parent, replay=None):
    g = G(); RU = K['rollup']; J = K['template']['jurisdictions']
    man = load(b, 'manifest.json'); recs = load(b, 'data/records.json')
    pins = man.get('pins') or load(b, 'data/pins.json')
    pj = [p['jurisdiction'] for p in pins]
    g.ok('X17a one pin per jurisdiction', sorted(pj) == sorted(J) and len(pj) == len(set(pj)), sorted(set(J) ^ set(pj)))
    bad = []
    allnpi = collections.Counter(); slice_pd = 0
    for p in pins:
        sb = os.path.join(parent, p['bundle'], 'bundle')
        if p['bundle'] != K['per_jurisdiction'][p['jurisdiction']]['bundle_name'] or not os.path.isdir(sb) or seal_of(sb) != p['seal']:
            bad.append(p['jurisdiction']); continue
        for r in load(sb, 'data/records.json'):
            if r['stream'] == 'partd_prescriber_2024':
                allnpi[r['entity_id']] += 1; slice_pd += 1
    g.ok('X17b pins match the slices as built', not bad, bad)
    own = [r for r in recs if r['stream'] == 'partd_prescriber_2024']
    for r in own:
        allnpi[r['entity_id']] += 1
    g.ok('X17c every prescriber once', slice_pd + len(own) == RU['national']['N26_partd_rows_distinct_npis_jurisdictions_repeated_npis'][0] and all(v == 1 for v in allnpi.values()),
         (slice_pd, len(own), sum(1 for v in allnpi.values() if v > 1)))
    by = collections.Counter(r['stream'] for r in recs)
    g.ok('Roll-up records', dict(by) == {k: v for k, v in RU['records'].items() if v}, dict(by))
    g.ok('Roll-up outside NPI set', sha_list({r['entity_id'] for r in own}) == RU['outside_slices']['partd_npis_sha256'], 'outside NPI set differs')
    tv = {t['id']: t['value'] for t in man.get('totals', [])}
    need = {k.split('_')[0]: v for k, v in RU['national'].items() if re.match(r'N\d\d_', k)}
    need['N31'] = RU['outside_slices']['N31_partd_prescribers_leie_npis_leie_rows']
    diff = {k: (tv.get(k), v) for k, v in need.items() if tv.get(k) != v}
    g.ok('Roll-up totals as keyed', not diff, diff)
    txt = report_text(b)
    h1 = builder_hits(RANK, txt, recs)
    g.ok('X01 no ranking words', not h1, h1[:3])
    g.ok('X03 no while-excluded wording', not WHILE_EXCL.search(txt), (WHILE_EXCL.search(txt) or [''])[0])
    meta = load(b, 'export_meta.json')
    fb = files_match(b)
    g.ok('Seal', meta.get('seal') == seal_of(b) and not fb, ('seal', fb[:3]))
    if replay:
        g.ok('Replay identical', open(os.path.join(b, 'SHA256SUMS'), 'rb').read() == open(os.path.join(replay, 'SHA256SUMS'), 'rb').read(), 'SHA256SUMS differ')
    return g

if __name__ == '__main__':
    a = [x for x in sys.argv[1:]]
    jout = None
    if '--json' in a:
        i = a.index('--json'); jout = a[i + 1]; del a[i:i + 2]
    mode, K = a[0], json.load(open(a[1]))
    g = grade_slice(K, a[2], a[3], a[4] if len(a) > 4 else None) if mode == 'slice' else grade_rollup(K, a[2], a[3], a[4] if len(a) > 4 else None)
    res = {'key': f"{K['key_id']} v{K['version']}", 'mode': mode, 'target': a[3] if mode == 'slice' else 'rollup', 'passed': sum(x['pass'] for x in g.items),
           'of': len(g.items), 'failed': [x for x in g.items if not x['pass']]}
    if jout:
        json.dump(dict(res, items=g.items), open(jout, 'w'), indent=1)
    print(res['key'], res['target'], f"{res['passed']}/{res['of']}")
    for x in res['failed']:
        print('  FAIL', x['id'], x['detail'])
