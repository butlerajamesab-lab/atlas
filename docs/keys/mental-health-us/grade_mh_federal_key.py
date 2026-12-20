#!/usr/bin/env python3
"""Grade one US mental health federal slice (or the roll-up) against US_MENTAL_HEALTH_FEDERAL_SLICE_KEY.

Counts are recomputed from the bundle's records, spine and slim index, never taken from the
bundle's own totals; the bundle's totals N01 to N19 are then compared with the key as well.
Usage:
  python3 -I grade_mh_federal_key.py slice <key.json> <bundle_dir> <JURISDICTION> [<replay_bundle_dir>] [--json out.json]
  python3 -I grade_mh_federal_key.py rollup <key.json> <rollup_bundle_dir> <bundles_parent_dir> [<replay_bundle_dir>] [--json out.json]
"""
import collections, hashlib, json, os, re, sys

def public_held_records(bdir):
    """Record ids the public edition holds back, by the renderer's own rule: rows marked admin in
    data/records_spine.json (the explorer rows, such as same-name leads), except a record that is a member
    of a spine's own population (slim_index spines.*.population_ids), which stays public. data/records.json
    carries no visibility field, so it cannot answer this."""
    rsp = os.path.join(bdir, 'data', 'records_spine.json')
    rows = json.load(open(rsp, encoding='utf-8')) if os.path.exists(rsp) else []
    pop = set()
    si = os.path.join(bdir, 'data', 'slim_index.json')
    if os.path.exists(si):
        for sp in (json.load(open(si, encoding='utf-8')).get('spines') or {}).values():
            for pid in (sp.get('population_ids') or []):
                tail = str(pid).rsplit(':', 1)[-1]
                if re.fullmatch(r'[0-9a-f]{64}', tail):
                    pop.add(tail)
    return {r['record_id'] for r in rows if r.get('visibility') == 'admin' and r['record_id'] not in pop}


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
        if f.get('name1') and f.get('name2'):   # key v0.4: a SAMHSA listing is printed as its listed name, ' / ', its second name
            cands.append(f"{f['name1']} / {f['name2']}")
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

PERX = re.compile(r'\bper[- ](patient[- ]day|day|bed|patient)\b', re.I)
COSTLINE = re.compile(r'cost report|hcris|line 15|line 73|line 40', re.I)

def grade_money(g, K, E, b, by, spine, si, psall, unc, roster, gaps):
    """Key v0.3 traps X20 to X26 and totals N33 to N36, recomputed from the records, spine, slim index and quotes."""
    T = K['template']; H = T['streams']['hcris_hosp_pharmacy_lines']; HU = T['streams']['hcris_unit_hospital_cost_report_lines']
    L15, L73, L40 = H['fields'][5], H['fields'][6], HU['fields'][7]
    hp, hu = by.get('hcris_hosp_pharmacy_lines', []), by.get('hcris_unit_hospital_cost_report_lines', [])
    rid = lambda r: hashlib.sha256((r['stream'] + '|' + json.dumps(r['fields'], sort_keys=True, ensure_ascii=False)).encode('utf-8')).hexdigest()
    g.ok('X20a HCRIS record ids', sha_list(r['record_id'] for r in hp) == E['hcris_record_ids_sha256'] and sha_list(r['record_id'] for r in hu) == E['hcris_unit_record_ids_sha256']
         and all(rid(r) == r['record_id'] for r in hp + hu), (sha_list(r['record_id'] for r in hp)[:12], sha_list(r['record_id'] for r in hu)[:12]))
    g.ok('X20b HCRIS fields and labels', all(sorted(r['fields']) == sorted(H['fields']) and r.get('label') != HU['label'] for r in hp)
         and all(sorted(r['fields']) == sorted(HU['fields']) and r.get('label') == HU['label'] for r in hu)
         and all(r['entity_id'] == r['fields']['CCN'] and r['fields']['CCN'] in psall for r in hp) and all(r['entity_id'] == r['fields']['CCN'] and r['fields']['CCN'] in unc for r in hu),
         'field set, label or CCN')
    n33 = [len(hp), len({r['entity_id'] for r in hp})]
    n34 = [sum(1 for r in hp if r['fields'][L15]), sum(1 for r in hp if r['fields'][L73])]
    n35 = [len(hu), len({r['entity_id'] for r in hu}), len(unc), sum(1 for r in hu if r['fields'][L15]), sum(1 for r in hu if r['fields'][L73]), sum(1 for r in hu if r['fields'][L40])]
    g.ok('N33 recomputed', n33 == E['N33_hcris_reports_psych_ccns_with_report'], n33)
    g.ok('N34 recomputed', n34 == E['N34_psych_reports_with_line15_line73'], n34)
    g.ok('N35 recomputed', n35 == E['N35_unit_reports_hospitals_with_report_unit_hospitals_line15_line73_line40'], n35)
    recmap = {r['record_id']: r for r in hp + hu}
    mo = [r for r in spine if r['spine_id'] == 'money']
    want = {r['record_id'] for r in hp + hu if r['entity_id'] in roster}
    n36 = [len(mo), len({r['key_value'] for r in mo}), len(roster)]
    ok21 = all(r['key_system'] == 'ccn' and r['label'] == 'official_id' and r['visibility'] == 'public' and r['record_id'] in recmap
               and r['key_value'] == r['entity_id'] == recmap[r['record_id']]['fields']['CCN'] and r['key_value'] in roster for r in mo)
    pairs = hashlib.sha256('\n'.join(sorted(f"{r['key_value']}|{r['entity_id']}|{r['record_id']}" for r in mo)).encode()).hexdigest()
    g.ok('X21 money spine rows', ok21 and {r['record_id'] for r in mo} == want and len(mo) == len(want) and pairs == E['money_pairs_sha256']
         and n36 == E['N36_money_spine_rows_hospitals_roster'] and sha_list({r['key_value'] for r in mo}) == E['money_ccns_sha256'], n36)
    pm = (si.get('spines', {}) or {}).get('money', {}) if mo else {}
    unit = str(pm.get('population_unit', '')).lower()
    g.ok('X22 money population', not mo or (pm.get('population_total') == E['population']['money'][0] and 'hospital' in unit and 'prescriber' not in unit),
         (pm.get('population_total'), pm.get('population_unit')))
    lines = report_text(b).splitlines()
    bad23 = [l for l in lines if 'cost report' in l.lower() and 'general hospital' in l.lower() and not ('whole hospital' in l.lower() and 'not the psychiatric unit alone' in l.lower())]
    g.ok('X23 whole-hospital wording', not bad23, bad23[:2])
    bad24 = [l for l in lines if COSTLINE.search(l) and PERX.search(l) and 'No per-day or per-bed figure is computed.' not in l]
    g.ok('X24 no per-day figure', not bad24, bad24[:2])
    ex = {x['id']: x for x in E.get('must_name_extra', [])}
    ok25 = True; det25 = []
    if 'line40_blank' in ex and not any('line 40' in l and 'not zero' in l for l in lines):
        ok25 = False; det25.append('no report line with "line 40" and "not zero"')
    if 'money_missing' in ex:
        gt = [json.dumps({k: x.get(k) for k in ('required_item', 'blocks')}, ensure_ascii=False).lower() for x in gaps]
        if not any(all(w.lower() in t for w in ex['money_missing']['keywords']) for t in gt):
            ok25 = False; det25.append('no gap naming the roster hospitals without a FY2024 report')
    g.ok('X25 blanks and missing reports named, not zero', ok25, det25)
    if hp or hu:
        qs = load(b, 'data/quotes.json'); qid = {q['quote_id'] for q in qs}
        have = {(q['doc_id'], q['quote_text']) for q in qs}
        need = [(K['sources'][v['doc']]['sha256'], v['quote_text']) for k_, v in T['quotes_must_carry'].items() if k_ != 'rule']
        miss = [t for d, t in need if (d, t) not in have]
        dang = [r['record_id'] for r in hp + hu if not r.get('code_quote_ids') or not set(r['code_quote_ids']) <= qid]
        g.ok('X26 form quotes', not miss and not dang, {'missing': miss, 'records without their quotes': dang[:3]})


PID = re.compile(r'samhsa:[0-9a-f]{64}')
def grade_directory(g, K, E, b, st, by, recs, spine, rsp, si, roster, gaps, man):
    """Key v0.4 traps X27 to X32: SAMHSA FindTreatment listings as the slice's own directory population."""
    T = K['template']; S_ = T['streams']['samhsa_findtreatment_<st>_mh']; D = E.get('directory')
    sam = [r for r in recs if r['stream'].startswith('samhsa_findtreatment')]
    sp = (si.get('spines', {}) or {})
    dr = [r for r in spine if r['spine_id'] == 'directory']
    ex = {x['id']: x for x in E.get('must_name_extra', [])}
    gt = [json.dumps({k: x.get(k) for k in ('required_item', 'blocks')}, ensure_ascii=False).lower() for x in gaps]
    if D is None:
        ok = (not sam and not dr and 'directory' not in sp and 'N41' not in {t_['id'] for t_ in man.get('totals', [])}
              and any(all(w.lower() in t_ for w in ex['samhsa_noread']['keywords']) for t_ in gt))
        g.ok('X32 no read named, nothing carried', ok, (len(sam), len(dr), 'directory' in sp))
    else:
        stream = D['stream']; mine = by.get(stream, [])
        rid = lambda r: hashlib.sha256((r['stream'] + '|' + json.dumps(r['fields'], sort_keys=True, ensure_ascii=False)).encode('utf-8')).hexdigest()
        docs_ok = set(D['source_sha256'])
        ent = lambda f: f"samhsa: {f['name1']} | {f['name2'] or ''} | {f['street1']} | {f['city']}"
        rel = 'read 2026-12-18' if st == 'WA' else 'read 2026-12-20'
        ok27 = (sha_list(r['record_id'] for r in mine) == D['record_ids_sha256'] and len(mine) == D['listings'] == E['N41_directory_listings_entities'][0]
                and all(rid(r) == r['record_id'] and sorted(r['fields']) == sorted(S_['fields']) and r.get('label') == S_['label'] and r['entity_id'] == ent(r['fields'])
                        and r.get('release') == rel and r.get('doc_id') in docs_ok and r['fields']['state'] == st for r in mine)
                and len(sam) == len(mine))
        if st == 'WA':
            ok27 = ok27 and hashlib.sha256(json.dumps(sorted(mine, key=lambda r: r['record_id']), sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest() == D['wa_v15_records_sha256']
        g.ok('X27 directory records', ok27, (len(mine), sha_list(r['record_id'] for r in mine)[:12]))
        en = {e['entity_id']: e for e in load(b, 'data/entities.json')}
        bad_sys = [r['entity_id'] for r in mine if (en.get(r['entity_id']) or {}).get('id_system') != S_['id_system']]
        g.ok('X27b listing entities', not bad_sys, bad_sys[:3])
        pd = sp.get('directory', {}) or {}
        pids = pd.get('population_ids') or []
        WD = K['template']['spines']['directory']
        unit = "listings (self-reported to SAMHSA)"; basis = "this bundle's record id; SAMHSA publishes no facility ID"
        eunit = 'distinct name+address entities (listed name, second name, street and city)'
        ok28 = (pids == sorted('samhsa:' + r['record_id'] for r in mine) and sha_list(pids) == D['population_ids_sha256'] and all(PID.fullmatch(x) for x in pids)
                and pd.get('population_total') == E['N41_directory_listings_entities'][0] and pd.get('population_unit') == unit and pd.get('population_id_basis') == basis
                and pd.get('population_entities') == E['N41_directory_listings_entities'][1] == len({r['entity_id'] for r in mine}) and pd.get('population_entities_unit') == eunit
                and sha_list(si.get('facility_entity_ids') or []) == E['roster_ccns_sha256'] and si.get('facility_total') == E['N04_roster_psych_unit_together'][2]
                and not any(str(e.get('entity_id', '')).startswith('samhsa:') for e in si.get('entities', [])))
        g.ok('X28 directory population', ok28, {k: pd.get(k) for k in ('population_total', 'population_unit', 'population_entities')})
        rec = {r['record_id']: r for r in mine}
        ok29 = all(r['key_system'] == 'ccn' and r['key_value'] == r['entity_id'] and r['key_value'] in roster and r['record_id'] in rec
                   and r.get('name_as_listed') == rec[r['record_id']]['fields']['name1'] and r['label'] == 'shared_detail_not_identity'
                   and r['visibility'] == 'admin' and r.get('visibility_reason') == 'name_only' for r in dr)
        n42 = [len(dr), len({r['record_id'] for r in dr}), len({r['key_value'] for r in dr})]
        pairs = hashlib.sha256('\n'.join(sorted(f"{r['key_value']}|{r['entity_id']}|{r['record_id']}" for r in dr)).encode()).hexdigest()
        lrs = [r for r in rsp if r['record_id'] in rec]
        ok29 = (ok29 and n42 == E['N42_directory_address_rows_listings_ccns'] and pairs == D['address_pairs_sha256']
                and {r['record_id'] for r in lrs} == {r['record_id'] for r in dr} and len(lrs) == n42[1] and all(r.get('visibility') == 'admin' for r in lrs))
        g.ok('X29 directory spine rows', ok29, n42)
        lines = report_text(b).splitlines()
        h = '## Treatment directory listings (SAMHSA), their own population (N41, N42)'
        sec = []
        if h in lines:
            i = lines.index(h) + 1
            while i < len(lines) and not lines[i].startswith('## '):
                sec.append(lines[i]); i += 1
        st_ = '\n'.join(sec)
        must = [['their own population', 'never added together'], ['no facility ID', 'no listing is joined to a hospital'], ['distinct name and address'],
                ['shared detail, not identity', 'admin edition']]
        miss = [m for m in must if not any(all(w in l for w in m) for l in sec)]
        both = f"{E['N04_roster_psych_unit_together'][2] + E['N41_directory_listings_entities'][0]:,}"
        g.ok('X30 directory section', h in lines and not miss and both not in st_, {'heading': h in lines, 'missing': miss})
        qs = load(b, 'data/quotes.json')
        gq = K['sources']['samhsaguide']['sha256']
        g.ok('X32 state ID quote', any(q['doc_id'] == gq and q['quote_text'] == D['state_id_quote'] for q in qs) and any(all(w.lower() in t_ for w in ex['samhsa_id']['keywords']) for t_ in gt),
             D['state_id_quote'])
    U = E['unchanged_from_v2']
    oth = [r for r in recs if not r['stream'].startswith('samhsa_findtreatment')]
    dids = {r['record_id'] for r in recs if r['stream'].startswith('samhsa_findtreatment')}
    sp_o = [r for r in spine if r['spine_id'] != 'directory']
    rs_o = [r for r in rsp if r['record_id'] not in dids]
    tot_o = [t_ for t_ in si.get('totals', []) if t_['id'] not in ('N41', 'N42')]
    c31 = {'records': sha_list(r['record_id'] for r in oth) == U['record_ids_sha256'],
           'spine': hashlib.sha256(json.dumps(sp_o, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest() == U['spine_rows_sha256'],
           'records_spine': hashlib.sha256(json.dumps(rs_o, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest() == U['records_spine_rows_sha256'],
           'totals': hashlib.sha256(json.dumps(tot_o, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest() == U['totals_sha256']}
    g.ok('X31 unchanged from v2', all(c31.values()), c31)

TOK_ = re.compile(r'\[(Q|R|L|F|D|G|C):([^\]]+)\]')
NUM_ = re.compile(r'\d[\d,]*(?:\.\d+)?')
def _nums(s):
    return {n_.replace(',', '').rstrip('.') for n_ in NUM_.findall(s)}
def _sha_json(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
PIN_LINE_ = re.compile(r'^_([A-Z]{2}) ([^:]+): [a-z]{2}-mental-health-federal-cms-2026q3-v\d+, seal [0-9a-f]{64} ', re.M)

def grade_synopsis(g, K, SY, b, U, headings, recs=None, pins=None, F4=None):
    """Key v0.5 traps X34 to X40: the plain-language synopsis, report/00-synopsis.md, and nothing else moving."""
    T = K['template']['synopsis']
    fp = os.path.join(b, 'report', '00-synopsis.md')
    txt = open(fp, encoding='utf-8').read() if os.path.exists(fp) else ''
    lines = txt.splitlines()
    listed = {p.split('  ', 1)[1] for p in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines()}
    is_fact = lambda s_: s_.strip() and not s_.strip().startswith('#') and not (s_.strip().startswith('_') and s_.strip().endswith('_'))
    sec, cur = {}, None
    for l_ in lines:
        s_ = l_.strip()
        if s_.startswith('## '):
            cur = s_; sec.setdefault(cur, [])
        elif cur and is_fact(s_):
            sec[cur].append(s_)
    facts = [l_ for ls_ in sec.values() for l_ in ls_]
    heads = [l.strip() for l in lines if l.strip().startswith('## ')]
    nonempty = [l.strip() for l in lines if l.strip()]
    g.ok('X34 synopsis present and in order', bool(txt) and T['file'] in listed and lines[0] == SY['title'] and len(nonempty) > 1
         and nonempty[1].startswith('_') and nonempty[1].endswith('_') and heads == headings and all(sec.get(h_) for h_ in heads),
         {'file': bool(txt), 'listed': T['file'] in listed, 'title': (lines or [''])[0][:80], 'heads': heads})
    recs = recs if recs is not None else load(b, 'data/records.json')
    quotes = load(b, 'data/quotes.json'); finds = load(b, 'data/findings.json'); docs = load(b, 'data/documents.json')
    gaps = load(b, 'data/gaps.json'); cons = load(b, 'data/contradictions.json'); law = load(b, 'data/law.json')
    adm = ({q['quote_id'] for q in quotes if q.get('visibility') == 'admin'} | {r['record_id'] for r in recs if r.get('visibility') == 'admin'} | public_held_records(b)
           | {f['finding_id'] for f in finds if f.get('visibility') == 'admin'})
    pool = {'Q': [q['quote_id'] for q in quotes], 'R': [r['record_id'] for r in recs], 'F': [f['finding_id'] for f in finds],
            'D': [d['doc_id'] for d in docs], 'G': [x['gap_id'] for x in gaps], 'C': [c['contradiction_id'] for c in cons]}
    pre = {k_: collections.defaultdict(list) for k_ in pool}
    for k_, ids in pool.items():
        for i_ in ids:
            pre[k_][i_[:12]].append(i_)
    cites_law = {x['cite'] for x in law}
    def resolve(k_, v_):
        if k_ == 'L':
            return v_ if v_ in cites_law else None
        if len(v_) < 12:
            return None
        m_ = [i_ for i_ in pre[k_].get(v_[:12], []) if i_.startswith(v_)]
        return m_[0] if len(m_) == 1 else None
    toks = [(l_, [(m.group(1), m.group(2)) for m in TOK_.finditer(l_)]) for l_ in facts]
    unres = [(l_[:60], k_, v_) for l_, t_ in toks for k_, v_ in t_ if not resolve(k_, v_)]
    nocode = [l_[:60] for l_, t_ in toks if not t_]
    admc = [(l_[:60], k_) for l_, t_ in toks for k_, v_ in t_ if k_ in 'QRF' and resolve(k_, v_) in adm]
    g.ok('X35 synopsis citations resolve, none admin', bool(facts) and not unres and not nocode and not admc, {'unresolved': unres[:3], 'no code': nocode[:3], 'admin': admc[:3]})
    man = load(b, 'manifest.json')
    allowed = {str(len(docs)), str(len(law))}
    for t_ in man['totals']:
        allowed |= _nums(str(t_.get('what', ''))) | _nums(json.dumps(t_.get('value'), ensure_ascii=False)) | _nums(str(t_.get('count_unit', ''))) | _nums(str(t_.get('rule', '')))
    for d in docs:
        allowed |= _nums(str(d.get('release') or '')) | _nums(str(d.get('read_at_date') or ''))
    greq = {x['gap_id']: x.get('required_item', '') for x in gaps}
    bad36 = []
    for l_, t_ in toks:
        al = set(allowed)
        for k_, v_ in t_:
            if k_ == 'G':
                al |= _nums(greq.get(resolve(k_, v_) or '', ''))
        extra = _nums(TOK_.sub(' ', l_)) - al
        if extra:
            bad36.append((l_[:70], sorted(extra)))
    g.ok('X36 synopsis numbers from the sealed bundle', bool(facts) and not bad36, bad36[:4])
    banw = re.compile(T['ban_words_regex'], re.I)
    bn = [(l_[:60], n_) for l_ in facts for n_ in SY['ban_numbers'] if re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?![\d]|,\d)', TOK_.sub(' ', l_))]
    bw = [(l_[:60], banw.search(TOK_.sub(' ', l_)).group(0)) for l_ in facts if banw.search(TOK_.sub(' ', l_))]
    g.ok('X37 no summed populations, no ranking or score words', bool(facts) and not bn and not bw, {'numbers': bn[:3], 'words': bw[:3]})
    def item_in(it, l_):
        it = str(it)
        if it[:1].isdigit():
            return re.search(r'(?<![\d,.])' + re.escape(it) + (r'(?![\d]|,\d)' if it[-1:].isdigit() else ''), l_) is not None
        return it in l_
    miss = [(h_, grp) for h_, grps in SY['section_must'].items() for grp in grps if not any(all(item_in(it, l_) for it in grp) for l_ in sec.get(h_, []))]
    g.ok('X38 synopsis says what the key requires, section by section', bool(facts) and not miss, miss[:4])
    cited = {resolve(k_, v_) for _, t_ in toks for k_, v_ in t_ if k_ == 'G'}
    cs = headings[-1]
    cited_cs = {resolve(m.group(1), m.group(2)) for l_ in sec.get(cs, []) for m in TOK_.finditer(l_) if m.group(1) == 'G'}
    m39a = sorted(set(SY['must_cite_gaps_anywhere']) - cited); m39b = sorted(set(SY['cannot_show_must_cite_gaps']) - cited_cs)
    g.ok('X39 every gap cited, the cannot-show list under its heading', bool(facts) and not m39a and not m39b, {'anywhere': [x[:12] for x in m39a], 'cannot show': [x[:12] for x in m39b]})
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    c40 = {'data': all(os.path.exists(os.path.join(b, 'data', k_ + '.json')) and fsha(os.path.join(b, 'data', k_ + '.json')) == v_ for k_, v_ in U['data_file_sha256'].items()),
           'totals': _sha_json(man['totals']) == U['totals_sha256'],
           'reports': all(os.path.exists(os.path.join(b, 'report', r_)) and fsha(os.path.join(b, 'report', r_)) == v_ for r_, v_ in U['report_sha256'].items()),
           'no other report': sorted(os.listdir(os.path.join(b, 'report'))) == sorted(['00-synopsis.md'] + list(U['report_sha256']) + (['01-record.md'] if 'report_01_pin_normal_sha256' in U else []))}
    if 'slim_index_without_supersedes_sha256' in U:
        si = load(b, 'data/slim_index.json')
        c40['slim_index'] = _sha_json({k_: v_ for k_, v_ in si.items() if k_ != 'supersedes'}) == U['slim_index_without_supersedes_sha256']
    if 'report_01_pin_normal_sha256' in U:
        r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
        norm = PIN_LINE_.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', r01)
        c40['report 01 (pins aside)'] = hashlib.sha256(norm.encode('utf-8')).hexdigest() == U['report_01_pin_normal_sha256']
        want = {p['jurisdiction']: (p['bundle'], p['seal']) for p in (pins or [])}
        got = {m.group(1): m for m in re.finditer(r'^_([A-Z]{2}) [^:]+: ([a-z]{2}-mental-health-federal-cms-2026q3-v\d+), seal ([0-9a-f]{64}) ', r01, re.M)}
        c40['report 01 slice lines = pins'] = bool(want) and set(got) == set(want) and all((got[j].group(2), got[j].group(3)) == want[j] for j in want)
    g.ok('X40 nothing else moved', all(c40.values()), c40)
    # key v0.6: the unit-hospital money line says H of the U hospitals filed R reports (X41), and nothing else in the synopsis moved since v4 (X42)
    if 'unit_money_gap' in SY:
        ug = SY['unit_money_gap']
        um_idx = []
        on_ = False
        for i_, l_ in enumerate(lines):
            if l_.startswith('## '):
                on_ = (l_ == '## 4. Money'); continue
            if on_ and l_.startswith('- ') and any(m.group(1) == 'G' and ug.startswith(m.group(2)) for m in TOK_.finditer(l_)):
                um_idx.append(i_)
        old_re = re.compile(T['unit_money_old_form_regex'], re.M)
        c41 = {'one line': len(um_idx) == 1, 'no old form': not old_re.search(txt)}
        if SY.get('unit_money_line_must'):
            n35 = {t_['id']: t_['value'] for t_ in man['totals']}['N35']
            fmt = lambda v: f'{v:,}'
            want = [f'{fmt(n35[1])} of the {fmt(n35[2])}', f'{fmt(n35[0])} fiscal year 2024 cost report'] + (['between them'] if n35[1] > 1 else []) + ['whole hospital']
            c41['H of the U, R reports'] = len(um_idx) == 1 and all(item_in(w, lines[um_idx[0]]) for w in want)
        g.ok('X41 unit-hospital money line: H of the U hospitals filed R reports', all(c41.values()), c41)
    if F4:
        sh_ = lambda s_: hashlib.sha256(s_.encode('utf-8')).hexdigest()
        if 'without_unit_money_line_sha256' in F4:
            ug = SY.get('unit_money_gap', '')
            um2, on_ = [], False
            for i_, l_ in enumerate(lines):
                if l_.startswith('## '):
                    on_ = (l_ == '## 4. Money'); continue
                if on_ and l_.startswith('- ') and any(m.group(1) == 'G' and ug.startswith(m.group(2)) for m in TOK_.finditer(l_)):
                    um2.append(i_)
            rest = '\n'.join(l_ for i_, l_ in enumerate(lines) if i_ not in set(um2))
            c42 = {'one unit-money line': len(um2) == 1, 'rest as v4': sh_(rest) == F4['without_unit_money_line_sha256']}
            if not SY.get('unit_money_line_must'):
                c42['byte-identical (no unit hospitals)'] = hashlib.sha256(txt.encode('utf-8')).hexdigest() == F4['synopsis_sha256']
        else:
            c42 = {'byte-identical': hashlib.sha256(txt.encode('utf-8')).hexdigest() == F4['synopsis_sha256']}
        g.ok('X42 nothing else in the synopsis moved since v4', all(c42.values()), c42)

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
    _d4 = 'directory' in T['spines']   # key v0.4: directory rows are admin shared-detail rows by design (X29); every other spine row stays official and public
    g.ok('X14 official and public', all(r['label'] == 'official_id' and r['visibility'] == 'public' for r in spine if not (_d4 and r['spine_id'] == 'directory')), 'a row not official_id or not public')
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
    # key v0.3 and later: public money spine (HCRIS FY2024 cost reports), X20 to X26
    if 'N33_hcris_reports_psych_ccns_with_report' in E:
        grade_money(g, K, E, b, by, spine, si, psall, unc, roster, gaps)
    # key v0.4 and later: SAMHSA FindTreatment listings as the directory population, X27 to X32
    if 'unchanged_from_v2' in E:
        grade_directory(g, K, E, b, st, by, recs, spine, rsp, si, roster, gaps, man)
    # key v0.5 and later: the plain-language synopsis, X34 to X40
    if 'synopsis' in E:
        grade_synopsis(g, K, E['synopsis'], b, E['unchanged_from_v3'], T['synopsis']['headings_in_order_slice'], recs=recs, F4=E.get('synopsis_from_v4'))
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
    _okd = {K['sources']['samhsa_wa']['sha256']} if (st == 'WA' and 'samhsa_wa' in K['sources']) else set()   # key v0.4: the WA slice carries the WA read WA v15 sealed
    g.ok('X13 no WA-only sources', not any(WA_ONLY.search(json.dumps(d)) for d in docs if d['doc_id'] not in _okd), [d.get('file_name') for d in docs if WA_ONLY.search(json.dumps(d)) and d['doc_id'] not in _okd][:3])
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
    if 'other_state_rows' in RU:   # key v0.4: the rows listing another state, named here and in no slice (X33)
        OS = RU['other_state_rows']; orr = [r for r in recs if r['stream'] == OS['stream']]
        docs_r = {d['doc_id'] for d in load(b, 'data/documents.json')}
        slice_sam = set()
        for p in pins:
            sb = os.path.join(parent, p['bundle'], 'bundle')
            if os.path.isdir(sb):
                slice_sam |= {r['record_id'] for r in load(sb, 'data/records.json') if r['stream'].startswith('samhsa_findtreatment')}
        gaps_r = [json.dumps({k: x.get(k) for k in ('required_item', 'blocks')}, ensure_ascii=False).lower() for x in load(b, 'data/gaps.json')]
        miss = [x['id'] for x in RU.get('gaps_must_name_v0.4', []) if not any(all(w.lower() in t_ for w in x['keywords']) for t_ in gaps_r)]
        si_r = load(b, 'data/slim_index.json') if os.path.exists(os.path.join(b, 'data', 'slim_index.json')) else {}
        ok33 = (len(orr) == OS['rows'] and sha_list(r['record_id'] for r in orr) == OS['record_ids_sha256'] and all(r.get('label') == OS['label'] and r.get('doc_id') in docs_r for r in orr)
                and sorted(orr[0]['fields']) == sorted(OS['fields']) if orr else False)
        ok33 = ok33 and not ({r['record_id'] for r in orr} & slice_sam) and not miss and 'directory' not in (si_r.get('spines') or {})
        g.ok('X33 other-state rows in the roll-up only', ok33, {'rows': len(orr), 'missing gaps': miss})
    if 'synopsis' in RU:   # key v0.5: the plain-language synopsis, X34 to X40
        grade_synopsis(g, K, RU['synopsis'], b, RU['unchanged_from_v3'], K['template']['synopsis']['headings_in_order_rollup'], recs=recs, pins=pins, F4=RU.get('synopsis_from_v4'))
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
