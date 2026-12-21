#!/usr/bin/env python3
"""Grade one US mental health federal slice (or the roll-up) against US_MENTAL_HEALTH_FEDERAL_SLICE_KEY.

Counts are recomputed from the bundle's records, spine and slim index, never taken from the
bundle's own totals; the bundle's totals N01 to N19 are then compared with the key as well.
Key v0.7/v0.8 add X43 to X55 (NPPES organization provider numbers as their own population, every slice and the roll-up);
under v0.8 and later X40 and X42 (pinned to v3 and v4) are not run (the key's not_run_from_v0.8). X40's report 01 pin-line comparison still runs for the roll-up, as X17d. Key v0.9 restates X31.
Key v0.11 adds X60 to X70 (the hospital-by-hospital view in every slice, its sums in the roll-up); under v0.11 and later X31, X49, X50, X53, X54,
X57 and X59 (pinned to v2, v5 and v6) are not run (the key's not_run_from_v0.11): each passed on v7, and X68 and X70 pin v8 to v7.
Key v0.12 adds X71 (slice) and X72 (roll-up): a bed count the CMS POS record leaves empty reads "blank on the record" in
report 01's hospital table, never 0, with one cited note line after the table; everything else is pinned to v8. Under v0.12
X68 and X70 (pinned to v7) are not run as well (the key's not_run_from_v0.12): each passed on v8.
Key v0.13 adds X73 (slice) and X74 (roll-up): each OIG exclusion record carries the four name fields the OIG file prints
(LASTNAME, FIRSTNAME, MIDNAME, BUSNAME), report 01's exclusion table prints the name in its own column, the exclusions spine
row carries it, the NPI stays the only join, and everything else is pinned to v9. Under v0.13 X71 and X72 (pinned to v8) are
not run as well (the key's not_run_from_v0.13): each passed on v9.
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
        if iid.split()[0] in NOT_RUN:   # key v0.11 and later: not_run_from_v0.11 (each passed on v7; X68 and X70 pin v8 to v7)
            return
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
    SA = U.get('set_aside_v0.9') or {}   # key v0.9: X31 sets aside what v0.7 adds (provider numbers, their link rows and the records they point to)
    sa_streams = set(SA.get('record_streams', []))
    sa_spines = set(['directory'] + SA.get('spines', []))
    sa_pointed = {r['record_id'] for r in spine if r['spine_id'] in set(SA.get('records_spine_of_records_pointed_by', []))}
    sa_tot = set(['N41', 'N42'] + SA.get('totals', []))
    oth = [r for r in recs if not r['stream'].startswith('samhsa_findtreatment') and r['stream'] not in sa_streams]
    dids = {r['record_id'] for r in recs if r['stream'].startswith('samhsa_findtreatment')} | sa_pointed
    sp_o = [r for r in spine if r['spine_id'] not in sa_spines]
    rs_o = [r for r in rsp if r['record_id'] not in dids]
    tot_o = [t_ for t_ in si.get('totals', []) if t_['id'] not in sa_tot]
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
    if 'X40' not in (K.get('not_run_from_v0.8') or {}):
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
    if F4 and 'X42' not in (K.get('not_run_from_v0.8') or {}):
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

# key v0.7 and later: NPPES organization provider numbers as their own population (X43 to X55)
def _sha(s_):
    return hashlib.sha256(s_.encode('utf-8')).hexdigest()
def _rows_sha(xs):
    return _sha(json.dumps(xs, sort_keys=True, ensure_ascii=False))
def _items_sha(xs):
    return _sha('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in xs)))
def _fmt(v):
    return f'{v:,}'
def _has_num(l_, v):
    return re.search(r'(?<![\d,.])' + re.escape(_fmt(v)) + r'(?![\d]|,\d)', l_) is not None
def _section(lines, heading):
    if heading not in lines:
        return None
    i = lines.index(heading) + 1; out = []
    while i < len(lines) and not lines[i].startswith('## '):
        out.append(lines[i]); i += 1
    return out
def _drop_section(lines, heading):
    if heading not in lines:
        return lines
    i = lines.index(heading); j = i + 1
    while j < len(lines) and not lines[j].startswith('## '):
        j += 1
    return lines[:i] + lines[j:]
def _synopsis_rest(txt, gap12s):
    """The key's synopsis_from_v5 rule: drop the Scope fact line holding 'never added together', the first Sources fact line, and every line
    citing one of the given gaps; join what remains."""
    keep, cur, first_src = [], None, True
    for l_ in txt.split('\n'):
        if l_.startswith('## '):
            cur = l_
        if cur == '## Scope' and l_.startswith('- ') and 'never added together' in l_:
            continue
        if cur == '## Sources' and l_.startswith('- ') and first_src:
            first_src = False; continue
        if l_.startswith('- ') and any(f'[G:{g12}' in l_ for g12 in gap12s):
            continue
        keep.append(l_)
    return _sha('\n'.join(keep))
_TQ = lambda txt, name: (re.search(name + r" '([^']+)'", txt) or [None, None])[1]
SLOTS = [f'Healthcare Provider Taxonomy Code_{i}' for i in range(1, 16)]
SWITCH = [f'Healthcare Provider Primary Taxonomy Switch_{i}' for i in range(1, 16)]
LBN = 'Provider Organization Name (Legal Business Name)'
PSTATE = 'Provider Business Practice Location Address State Name'
PCITY = 'Provider Business Practice Location Address City Name'

def grade_provider_numbers(g, K, E, b, st, by, recs, spine, rsp, si, roster, gaps, man, docs):
    T = K['template']; PN = E['provider_number']; ST = T['streams']['nppes_org_<st>_mh']; SPN = T['spines']['provider_number']
    n04, n46, n47, n48 = E['N04_roster_psych_unit_together'], E['N46_provider_numbers_primary_other_slot'], E['N47_link_rows_npis_ccns'], E['N48_by_code']
    dn, dc = K['sources']['nppes']['sha256'], K['sources']['nucc']['sha256']
    GP = T['gaps_v0.7']['nppescode']; g12 = GP['gap_id'][:12]
    codes = list(ST['codes_in'])
    pr = by.get(PN['stream'], [])
    npis = [r['fields'].get('NPI') for r in pr]
    ents = {e['entity_id']: e for e in load(b, 'data/entities.json')}
    has = lambda f: any(f.get(s_) in codes for s_ in SLOTS)
    prim = lambda f: any(f.get(SLOTS[i]) in codes and f.get(SWITCH[i]) == 'Y' for i in range(15))
    srt = sorted(pr, key=lambda r: r['fields']['NPI'])
    c43 = {'count': len(pr) == n46[0] and PN['npis'] == n46[0],
           'one per NPI': len(set(npis)) == len(npis) and all(r['entity_id'] == r['fields'].get('NPI') for r in pr),
           'npi entities': all(ents.get(n_, {}).get('id_system') == ST['id_system'] for n_ in npis),
           'label and doc': all(r.get('label') == ST['label'] and r.get('doc_id') == dn for r in pr),
           'field names': all(sorted(r['fields']) == sorted(ST['fields']) for r in pr),
           'state field': all(r['fields'].get(PSTATE) == st for r in pr),
           'a code in a slot': all(has(r['fields']) for r in pr),
           'npis sha': _sha('\n'.join(sorted(npis))) == PN['npis_sha256'],
           'fields sha': _sha('\n'.join(json.dumps(r['fields'], sort_keys=True, ensure_ascii=False) for r in srt)) == PN['records_fields_sha256'],
           'primary': sum(1 for r in pr if prim(r['fields'])) == n46[1] and n46[1] + n46[2] == n46[0]}
    if 'wa_v17_records_sha256' in PN:
        c43['WA v17 byte for byte'] = _rows_sha(sorted(pr, key=lambda r: r['record_id'])) == PN['wa_v17_records_sha256']
    g.ok('X43 provider-number records', all(c43.values()), {k_: v_ for k_, v_ in c43.items() if not v_})
    p = (si.get('spines') or {}).get('provider_number') or {}
    fe = si.get('facility_entity_ids') or []
    c44 = {'ids': p.get('population_ids') == sorted('npi:' + n_ for n_ in npis),
           'total': p.get('population_total') == n46[0],
           'unit': p.get('population_unit') == _TQ(SPN['population'], 'population_unit'),
           'basis': p.get('population_id_basis') == _TQ(SPN['population'], 'population_id_basis'),
           'primary figure': p.get('primary_figure') == n46[1] and p.get('primary_figure_unit') == _TQ(SPN['population'], 'primary_figure_unit'),
           'facility roster': sha_list(fe) == E['roster_ccns_sha256'] and si.get('facility_total') == n04[2] and not any(str(x).startswith('npi:') for x in fe),
           'rows': p.get('rows') == n47[0] and p.get('official_id_rows') == n47[0] and p.get('name_only_rows') == 0 and p.get('visibility') == {'admin': 0, 'public': n47[0]}}
    g.ok('X44 provider-number population', all(c44.values()), {k_: v_ for k_, v_ in c44.items() if not v_})
    prow = [r for r in spine if r['spine_id'] == 'provider_number']
    rid = {r['record_id']: r for r in recs}
    pset, rset = set(npis), set(roster)
    def ok_row(r):
        x = rid.get(r['record_id'])
        return (x is not None and x['stream'] in ('cms_hospital_enrollment', 'cms_unit_hospital_enrollment') and r.get('key_system') == 'npi' and r.get('key_value') in pset
                and r.get('entity_id') in rset and x['fields'].get('NPI') == r['key_value'] and x['fields'].get('CCN') == r['entity_id'] and r.get('doc_id') == x.get('doc_id')
                and r.get('name_as_listed') == x['fields'].get('ORGANIZATION NAME') and r.get('label') == 'official_id' and r.get('visibility') == 'public'
                and r.get('visibility_reason') is None)
    trip = sorted(f"{r['key_value']}|{r['entity_id']}|{rid[r['record_id']]['fields'].get('ENROLLMENT ID')}" for r in prow if r['record_id'] in rid)
    rsc = collections.Counter(r['record_id'] for r in rsp)
    c45 = {'rows': len(prow) == n47[0] == PN['rows'], 'pairs': trip == sorted(PN['pairs']), 'each row': all(ok_row(r) for r in prow),
           'order': [(r['key_value'], r['entity_id']) for r in prow] == sorted((r['key_value'], r['entity_id']) for r in prow),
           'npis and ccns': [len(prow), len({r['key_value'] for r in prow}), len({r['entity_id'] for r in prow})] == n47,
           'one records_spine row each': all(rsc[r['record_id']] == 1 for r in prow)}
    g.ok('X45 provider_number spine rows', all(c45.values()), {k_: v_ for k_, v_ in c45.items() if not v_})
    ue = by.get('cms_unit_hospital_enrollment', [])
    unc_s = {r['entity_id'] for r in by.get('cms_pos_psych_unit_hospital', [])}
    key3 = lambda r: (r['fields'].get('NPI', ''), r['fields'].get('CCN', ''), r['fields'].get('ENROLLMENT ID', ''))
    ue_s = sorted(ue, key=key3)
    pointed = collections.Counter(r['record_id'] for r in prow)
    c46 = {'count': len(ue) == PN['new_enrollment_records'],
           'entity = CCN = unit hospital': all(r['entity_id'] == r['fields'].get('CCN') and r['entity_id'] in unc_s for r in ue),
           'field names': all(sorted(r['fields']) == sorted(T['streams']['cms_unit_hospital_enrollment']['fields']) for r in ue),
           'ids': ['|'.join(key3(r)) for r in ue_s] == PN['new_enrollment_records_ids'],
           'fields sha': _sha('\n'.join(json.dumps(r['fields'], sort_keys=True, ensure_ascii=False) for r in ue_s)) == PN['new_enrollment_records_fields_sha256'],
           'each pointed to once': all(pointed[r['record_id']] == 1 for r in ue)}
    if 'wa_v17_unit_enrollment_records_sha256' in PN:
        c46['WA v17 byte for byte'] = _rows_sha(sorted(ue, key=lambda r: r['record_id'])) == PN['wa_v17_unit_enrollment_records_sha256']
    g.ok('X46 enrollment records', all(c46.values()), {k_: v_ for k_, v_ in c46.items() if not v_})
    tv = {t_['id']: t_['value'] for t_ in man.get('totals', [])}
    gmap = {x['gap_id']: x for x in gaps}
    c47 = {'totals': all(tv.get(k_.split('_')[0]) == E[k_] for k_ in E if k_[:3] in ('N46', 'N47', 'N48', 'N49')),
           'documents': {dn, dc} <= {d['doc_id'] for d in docs},
           'gap': GP['gap_id'] in gmap and gmap[GP['gap_id']].get('gap_type') == GP['gap_type'] and gmap[GP['gap_id']].get('required_item') == GP['required_item']}
    g.ok('X47 totals, documents and gap', all(c47.values()), {k_: v_ for k_, v_ in c47.items() if not v_})
    r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
    PS = T['provider_number_section']
    sec = _section(r01, PS['heading']) or []
    miss = [m for m in PS['must'] if not any(all(w in l_ for w in m) for l_ in sec)]
    nums = {'N46 first': any(_has_num(l_, n46[0]) for l_ in sec), 'N46 second and third': any(_has_num(l_, n46[1]) and _has_num(l_, n46[2]) for l_ in sec),
            'N47 of N04': any(f'{_fmt(n47[2])} of the {_fmt(n04[2])}' in l_ for l_ in sec)}
    trows = [l_ for l_ in sec if l_.startswith('| ')]
    code_rows = [l_ for l_ in trows if l_[2:].split(' | ')[0] in codes]
    dt = f'[D:{dn[:12]}]', f'[D:{dc[:12]}]'
    ok_code = len(code_rows) == len(codes) and all(
        code_rows[i].startswith(f"| {c_} | {ST['codes_in'][c_][0]} | {ST['codes_in'][c_][1] or 'none'} | ")
        and code_rows[i].split(' | ')[3] in (_fmt(n48[i]), str(n48[i])) and all(t_ in code_rows[i] for t_ in dt) for i, c_ in enumerate(codes))
    link_rows = [l_ for l_ in trows if re.match(r'^\| \d{10} \| ', l_)]
    nrec = {r['fields']['NPI']: r for r in pr}
    ok_link = len(link_rows) == len(prow) and all(
        link_rows[i].startswith(f"| {r['key_value']} | {nrec[r['key_value']]['fields'].get(LBN)} | {r['entity_id']} | ")
        and f" | {rid[r['record_id']]['fields'].get('ENROLLMENT ID')} | " in link_rows[i]
        and f"[R:{nrec[r['key_value']]['record_id'][:12]}]" in link_rows[i] and f"[R:{r['record_id'][:12]}]" in link_rows[i]
        for i, r in enumerate(prow) if r['key_value'] in nrec and r['record_id'] in rid)
    c48 = {'heading': PS['heading'] in r01, 'must': not miss, 'numbers': all(nums.values()), 'code table': ok_code, 'link table': ok_link,
           'gap cited': f'[G:{g12}' in '\n'.join(sec)}
    g.ok('X48 report 01 provider-number section', all(c48.values()), {'failed': [k_ for k_, v_ in c48.items() if not v_], 'missing': miss, 'numbers': nums})
    syn = open(os.path.join(b, 'report', '00-synopsis.md'), encoding='utf-8').read()
    S5 = E['synopsis_from_v5']
    cs = K['template']['synopsis']['headings_in_order_slice'][-1]
    cs_sec = _section(syn.split('\n'), cs) or []
    g10 = (E.get('residential_support_v0.10') or {}).get('gap_id')   # key v0.10 (set_aside_v0.10): the v0.10 gap and the lines citing it are set aside
    c49 = {'rest as v5': _synopsis_rest(syn, [g12] + ([g10[:12]] if g10 else [])) == S5['without_changed_lines_sha256'], 'nppescode under cannot show': any(f'[G:{g12}' in l_ for l_ in cs_sec)}
    g.ok('X49 synopsis lines for provider numbers, nothing else moved since v5', all(c49.values()), c49)
    U = E['unchanged_from_v5']
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    new_streams = {PN['stream'], 'cms_unit_hospital_enrollment'}
    new_ent = set(npis) - {str(x).split('|')[0] for x in PN.get('npis_already_entities_in_v5', [])}   # the key writes them as 'NPI|npi'
    allents = load(b, 'data/entities.json')
    rs_pn = {r['record_id'] for r in prow}
    si_spines = dict(si.get('spines') or {}); si_spines.pop('provider_number', None)
    gaps_si = sorted(({k_: x.get(k_) for k_ in ('gap_id', 'gap_type', 'required_item', 'blocks')} for x in gaps), key=lambda x: x['gap_id'])
    r03 = open(os.path.join(b, 'report', '03-gaps-and-conflicts.md'), encoding='utf-8').read().split('\n')
    r01k = _drop_section(r01, PS['heading'])
    r01k = [l_ for l_ in r01k if not re.match(r'^- N4[6-9]\. ', l_) and not (l_.startswith('- ') and (dt[0] in l_ or dt[1] in l_) and 'sha256' in l_)]
    c50 = {'data files': all(fsha(os.path.join(b, 'data', k_ + '.json')) == v_ for k_, v_ in U['data_file_sha256'].items()),
           'records': _items_sha([r for r in recs if r['stream'] not in new_streams]) == U['records_sha256'] and len(recs) - len(pr) - len(ue) == U['records_count'],
           'documents': _items_sha([d for d in docs if d['doc_id'] not in (dn, dc)]) == U['documents_sha256'] and len(docs) == U['documents_count'] + 2,
           'gaps': _items_sha([x for x in gaps if x['gap_id'] not in (GP['gap_id'], g10)]) == U['gaps_sha256'] and len(gaps) == U['gaps_count'] + 1 + (1 if g10 else 0),
           'entities': _items_sha([e for e in allents if e['entity_id'] not in new_ent]) == U['entities_sha256'] and len(allents) == E['entities_count_v6'],
           'spine rows': _rows_sha([r for r in spine if r['spine_id'] != 'provider_number']) == U['spine_rows_sha256'],
           'records_spine rows': _rows_sha([r for r in rsp if r['record_id'] not in rs_pn]) == U['records_spine_rows_sha256'],
           'slim index rest': _sha(json.dumps({k_: v_ for k_, v_ in si.items() if k_ not in ('spines', 'supersedes', 'totals', 'gaps', 'records_spine')}, sort_keys=True, ensure_ascii=False)) == U['slim_index_rest_sha256'],
           'slim index spines': _sha(json.dumps(si_spines, sort_keys=True, ensure_ascii=False)) == U['slim_index_spines_other_sha256'],
           'slim index totals': si.get('totals') == man.get('totals'),
           'slim index gaps': si.get('gaps') == gaps_si,
           'slim index records_spine': si.get('records_spine') == E['slim_records_spine_v6'],
           'totals': _sha(json.dumps([t_ for t_ in man['totals'] if t_['id'] not in ('N46', 'N47', 'N48', 'N49')], sort_keys=True, ensure_ascii=False)) == U['totals_sha256'],
           'reports 02 and 04': all(fsha(os.path.join(b, 'report', f_)) == U['report_sha256'][f_] for f_ in ('02-findings.md', '04-findings-packet.md')),
           'report 01 rest': _sha('\n'.join(r01k)) == U['report_sha256']['01-record.md'],
           'report 03 rest': _sha('\n'.join(l_ for l_ in r03 if not (l_.startswith('- ') and (f'[G:{g12}' in l_ or (g10 and f'[G:{g10[:12]}' in l_))))) == U['report_sha256']['03-gaps-and-conflicts.md']}
    g.ok('X50 unchanged from v5', all(c50.values()), {k_: v_ for k_, v_ in c50.items() if not v_})

def grade_rollup_provider_numbers(g, K, b, parent, pins, recs, man):
    RU = K['rollup']; PO = RU['provider_numbers_outside']; U = RU['unchanged_from_v5']; ST = K['template']['streams']['nppes_org_<st>_mh']
    nat = RU['national']; n50, n51, n52 = nat['N50_provider_numbers_national_in_slices_outside'], nat['N51_link_rows_npis_ccns_summed'], nat['N52_provider_numbers_outside_by_state_field']
    dn, dc = K['sources']['nppes']['sha256'], K['sources']['nucc']['sha256']
    GA, GB = K['template']['gaps_v0.7']['nppescode'], K['template']['gaps_v0.7']['nppes_not_placed']
    docs = load(b, 'data/documents.json'); gaps = load(b, 'data/gaps.json'); allents = load(b, 'data/entities.json')
    po = [r for r in recs if r['stream'] == PO['stream']]
    pnp = [r['fields'].get('NPI') for r in po]
    slice_npi = collections.Counter(); s51 = [0, 0, 0]
    for p in pins:
        sb = os.path.join(parent, p['bundle'], 'bundle')
        if not os.path.isdir(sb):
            continue
        E = K['per_jurisdiction'][p['jurisdiction']]
        for r in load(sb, 'data/records.json'):
            if r['stream'] == E['provider_number']['stream']:
                slice_npi[r['entity_id']] += 1
        sr = [r for r in load(sb, 'data/spine.json') if r['spine_id'] == 'provider_number']
        s51 = [s51[0] + len(sr), s51[1] + len({r['key_value'] for r in sr}), s51[2] + len({r['entity_id'] for r in sr})]
    tv = {t_['id']: t_['value'] for t_ in man.get('totals', [])}
    srt = sorted(po, key=lambda r: r['fields']['NPI'])
    ents = {e['entity_id']: e for e in allents}
    gids = {x['gap_id'] for x in gaps}
    c51 = {'totals': tv.get('N50') == n50 and tv.get('N51') == n51 and tv.get('N52') == n52,
           'records': len(po) == n50[2] == PO['rows'] and len(set(pnp)) == len(pnp) and all(r['entity_id'] == r['fields'].get('NPI') for r in po),
           'npis sha': _sha('\n'.join(sorted(pnp))) == PO['npis_sha256'],
           'fields sha': _sha('\n'.join(json.dumps(r['fields'], sort_keys=True, ensure_ascii=False) for r in srt)) == PO['records_fields_sha256'],
           'label, doc, field names': all(r.get('label') == PO['label'] and r.get('doc_id') == dn and sorted(r['fields']) == sorted(ST['fields']) for r in po),
           'npi entities': all(ents.get(n_, {}).get('id_system') == 'npi' for n_ in pnp),
           'state fields as written': dict(collections.Counter(r['fields'].get(PSTATE) for r in po)) == PO['by_state_field'] == n52,
           'none in a slice': not (set(pnp) & set(slice_npi)) and all(v == 1 for v in slice_npi.values()),
           'slices plus these = N50 first': sum(slice_npi.values()) == n50[1] and sum(slice_npi.values()) + len(po) == n50[0],
           'N51 from the slices': s51 == n51,
           'gaps carried': {GA['gap_id'], GB['gap_id']} <= gids}
    g.ok('X51 provider numbers placed in no slice', all(c51.values()), {k_: v_ for k_, v_ in c51.items() if not v_})
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    new_ent = set(pnp) - {str(x).split('|')[0] for x in PO.get('npis_already_entities_in_v5_rollup', [])}
    r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
    S = RU['report_01_section_v0.8']
    r01k = _drop_section(r01, S['heading'])
    dt = f'[D:{dn[:12]}]', f'[D:{dc[:12]}]'
    r01k = [l_ for l_ in r01k if not re.match(r'^- N5[0-2]\. ', l_) and not (l_.startswith('- ') and (dt[0] in l_ or dt[1] in l_) and 'sha256' in l_)]
    norm = PIN_LINE_.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', '\n'.join(r01k))
    r03 = open(os.path.join(b, 'report', '03-gaps-and-conflicts.md'), encoding='utf-8').read().split('\n')
    new_g = (f"[G:{GA['gap_id'][:12]}", f"[G:{GB['gap_id'][:12]}")
    g10 = (RU.get('residential_support_v0.10') or {}).get('gap_id')   # key v0.10 (set_aside_v0.10)
    new_g10 = new_g + ((f'[G:{g10[:12]}',) if g10 else ())
    r03k = [l_ for l_ in r03 if not (l_.startswith('- ') and any(t_ in l_ for t_ in new_g10))]
    first03 = [l_ for l_ in r03 if l_.startswith('- ')][:1]
    c53 = {'data files': all(fsha(os.path.join(b, 'data', k_ + '.json')) == v_ for k_, v_ in U['data_file_sha256'].items()),
           'records': _items_sha([r for r in recs if r['stream'] != PO['stream']]) == U['records_sha256'] and len(recs) - len(po) == U['records_count'],
           'documents': _items_sha([d for d in docs if d['doc_id'] not in (dn, dc)]) == U['documents_sha256'] and len(docs) == U['documents_count'] + 2 == RU['documents_count_v6'],
           'gaps': _items_sha([x for x in gaps if x['gap_id'] not in (GA['gap_id'], GB['gap_id'], g10)]) == U['gaps_sha256'] and len(gaps) == U['gaps_count'] + 2 + (1 if g10 else 0) == RU['gaps_count_v6'] + (1 if g10 else 0),
           'entities': _items_sha([e for e in allents if e['entity_id'] not in new_ent]) == U['entities_sha256'] and len(allents) == RU['entities_count_v6'],
           'totals': _sha(json.dumps([t_ for t_ in man['totals'] if t_['id'] not in ('N50', 'N51', 'N52')], sort_keys=True, ensure_ascii=False)) == U['totals_sha256'],
           'reports 02 and 04': all(fsha(os.path.join(b, 'report', f_)) == v_ for f_, v_ in U['report_sha256'].items()),
           'report 03 rest': _sha('\n'.join(r03k)) == U['report_03_sha256'],
           'report 03 first line': first03 == [U['report_03_first_line']],
           'report 01 rest (pins aside)': _sha(norm) == U['report_01_pin_normal_sha256']}
    g.ok('X53 roll-up unchanged from v5', all(c53.values()), {k_: v_ for k_, v_ in c53.items() if not v_})
    syn = open(os.path.join(b, 'report', '00-synopsis.md'), encoding='utf-8').read()
    S5 = RU['synopsis_from_v5']; SY = RU['synopsis']
    facts = [l_ for l_ in syn.split('\n') if l_.startswith('- ')]
    bn = [(l_[:50], n_) for l_ in facts for n_ in SY.get('ban_numbers_added_v0.8', []) if re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?![\d]|,\d)', TOK_.sub(' ', l_))]
    c54 = {'rest as v5': _synopsis_rest(syn, [GA['gap_id'][:12], GB['gap_id'][:12]] + ([g10[:12]] if g10 else [])) == S5['without_changed_lines_sha256'], 'no banned sum': not bn}
    g.ok('X54 roll-up synopsis, nothing else moved since v5', all(c54.values()), {'checks': c54, 'banned': bn[:3]})
    sec = _section(r01, S['heading']) or []
    miss = [m for m in S['must'] if not any(all(w in l_ for w in m) for l_ in sec)]
    trows = [l_ for l_ in sec if re.match(r'^\| \d{10} \| ', l_)]
    ok_t = len(trows) == len(srt) and all(
        trows[i].startswith(f"| {r['fields']['NPI']} | {r['fields'].get(LBN)} | {r['fields'].get(PSTATE)} | {r['fields'].get(PCITY)} |") and f"[R:{r['record_id'][:12]}]" in trows[i]
        for i, r in enumerate(srt))
    c55 = {'heading': S['heading'] in r01, 'must': not miss, 'N50 in one line': any(all(_has_num(l_, v) for v in n50) for l_ in sec), 'table': ok_t,
           'gaps cited': all(t_ in '\n'.join(sec) for t_ in new_g)}
    g.ok('X55 roll-up report 01 section', all(c55.values()), {'failed': [k_ for k_, v_ in c55.items() if not v_], 'missing': miss})

def _cites(lines, gid):
    return [l_ for l_ in lines if l_.startswith('- ') and f'[G:{gid[:12]}' in l_]
def _without(text, gid):
    return '\n'.join(l_ for l_ in text.split('\n') if not (l_.startswith('- ') and f'[G:{gid[:12]}' in l_))
def grade_v010(g, K, b, G10, U, slice_):
    """Key v0.10: X56 and X57 (a slice) or X58 and X59 (the roll-up): the residential-settings gap, and nothing else moved since v6."""
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    gaps = load(b, 'data/gaps.json'); man = load(b, 'manifest.json')
    rep = {f: open(os.path.join(b, 'report', f), encoding='utf-8').read() for f in ('00-synopsis.md', '01-record.md', '03-gaps-and-conflicts.md')}
    syn = rep['00-synopsis.md'].split('\n'); r03 = rep['03-gaps-and-conflicts.md'].split('\n')
    gid = G10['gap_id']
    mine = [x for x in gaps if x['gap_id'] == gid]
    cs = K['template']['synopsis']['headings_in_order_slice'][-1]
    c1 = {'gap as keyed': len(mine) == 1 and all(mine[0].get(k_) == v_ for k_, v_ in G10.items()),
          'report 03 line': len(_cites(r03, gid)) == 1,
          'cannot show line': len(_cites(_section(syn, cs) or [], gid)) == 1}
    if slice_:
        s5 = _cites(_section(syn, '## 5. Beyond the hospitals') or [], gid)
        c1['section 5 line'] = len(s5) == 1 and all(w in s5[0] for w in K['template']['synopsis']['synopsis_section_5_must_v0.10'])
    g.ok('X56 residential-settings gap (slice)' if slice_ else 'X58 residential-settings gap (roll-up)', all(c1.values()), {k_: v_ for k_, v_ in c1.items() if not v_})
    first03 = [l_ for l_ in r03 if l_.startswith('- ')][:1]
    c2 = {'sealed files': all(fsha(os.path.join(b, p_)) == h_ for p_, h_ in U['file_sha256'].items()),
          'gaps': _items_sha([x for x in gaps if x['gap_id'] != gid]) == U['gaps_sha256'] and len(gaps) == U['gaps_count'] + 1,
          'report 03 rest': _sha(_without(rep['03-gaps-and-conflicts.md'], gid)) == U['report_03_sha256'],
          'report 03 first line': first03 == [U['report_03_first_line']],
          'synopsis rest': _sha(_without(rep['00-synopsis.md'], gid)) == U['synopsis_sha256'],
          'totals': _sha(json.dumps(man.get('totals'), sort_keys=True, ensure_ascii=False)) == U['totals_sha256'],
          'supersedes': man.get('supersedes') == f"{U['bundle']} (seal {U['seal']})"}
    if slice_:
        si = load(b, 'data/slim_index.json')
        c2['slim index rest'] = _sha(json.dumps({k_: v_ for k_, v_ in si.items() if k_ not in ('gaps', 'supersedes')}, sort_keys=True, ensure_ascii=False)) == U['slim_index_rest_sha256']
        c2['slim index gaps'] = si.get('gaps') == sorted(({k_: x.get(k_) for k_ in ('gap_id', 'gap_type', 'required_item', 'blocks')} for x in gaps), key=lambda x: x['gap_id'])
    else:
        c2['report 01 rest (pins aside)'] = _sha(PIN_LINE_.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', rep['01-record.md'])) == U['report_01_pin_normal_sha256']
    g.ok('X57 slice unchanged from v6' if slice_ else 'X59 roll-up unchanged from v6', all(c2.values()), {k_: v_ for k_, v_ in c2.items() if not v_})

NOT_RUN = set()   # key v0.11 and later: checks of not_run_from_v0.11 are not recorded (each passed on v7; X68 and X70 pin v8 to v7)
_NREF = re.compile(r'\bN\d\d\b')
def _clean(l_):
    return _NREF.sub(' ', TOK_.sub(' ', l_))
def _with_cites(line, cites):
    return line + (' ' + ' '.join(f'[{c_}]' for c_ in cites) if cites else '')
def _sums_of(b):
    out = {}
    for l_ in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines():
        h_, p_ = l_.split(None, 1)
        out[p_.strip().lstrip('*')] = h_
    return out
def _bans(lines, rx, bans):
    bad = []
    for l_ in lines:
        c_ = _clean(l_)
        m_ = rx.search(c_)
        if m_:
            bad.append((l_[:60], m_.group(0)))
        bad += [(l_[:60], n_) for n_ in bans if re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?![\d]|,\d)', c_)]
    return bad
def _cv_counts(cv, psych_cells, unit_cells, ncells):
    hosp = [x for x in cv if x.get('view') == 'hospital']
    P = [x for x in hosp if x.get('kind') == 'psychiatric hospital']; U = [x for x in hosp if x.get('kind') != 'psychiatric hospital']
    pos = lambda cl: isinstance(cl.get('value'), int) and cl['value'] > 0
    n53 = [sum(1 for x in P if pos(x['cells'][c_ - 1])) for c_ in psych_cells]
    n54 = [sum(1 for x in U if pos(x['cells'][c_ - 1])) for c_ in unit_cells]
    bl_nc = sum(1 for x in hosp for cl in x['cells'] if cl.get('value') is None and not cl.get('record_ids'))
    bl_rec = sum(1 for x in hosp for cl in x['cells'] if cl.get('value') is None and cl.get('record_ids'))
    return n53, n54, [len(hosp), len(P), len(U), len(hosp) * ncells, bl_nc, bl_rec]
def _totals_tail(lines, ids):
    tot = [l_ for l_ in (_section(lines, '## Totals') or []) if l_.startswith('- ')]
    return len(tot) >= len(ids) and all(l_.startswith(f'- {i_}. ') for l_, i_ in zip(tot[-len(ids):], ids)) \
        and sum(1 for l_ in tot for i_ in ids if l_.startswith(f'- {i_}. ')) == len(ids)
def _last_before_index(lines, heading):
    if heading not in lines:
        return False
    i = lines.index(heading) + 1
    while i < len(lines) and not lines[i].startswith('## '):
        i += 1
    return i < len(lines) and lines[i] == '## Document index'
def _drop_block(lines, heading):
    """drop the lines from heading up to the line before the next '## ' heading"""
    return _drop_section(lines, heading)

def grade_v011_slice(g, K, b, st, recs, si, man, gaps):
    """Key v0.11: X60 to X68 for a slice (the hospital-by-hospital view; nothing else moved since v7)."""
    T = K['template']['cross_vector_v0.11']; E = K['per_jurisdiction'][st]; C = E['cross_vector_v0.11']; LG = E['prescriber_links_v0.11']
    U = E['unchanged_from_v7']; SY = E['synopsis']
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    sums = _sums_of(b)
    cvp = os.path.join(b, 'data', 'cross_vector.json')
    cv = json.load(open(cvp, encoding='utf-8')) if os.path.exists(cvp) else None
    rec = {r['record_id']: r for r in recs}
    roster = C['roster']
    hosp = [x for x in (cv or []) if x.get('view') == 'hospital']
    nsh = [x for x in (cv or []) if x.get('view') == 'not_shown']
    pos_name = {c_: rec.get(C['pos_record_ids'][c_], {}).get('fields', {}).get('FAC_NAME') for c_ in roster}
    c60 = {'file sealed': cv is not None and sums.get('data/cross_vector.json') == fsha(cvp),
           'rows in order': cv is not None and [x.get('view') for x in cv] == ['hospital'] * len(roster) + ['not_shown']
           and [x.get('view_id') for x in cv] == [_sha('hospital|' + c_) for c_ in roster] + [_sha('view|not_shown')],
           'roster': [x.get('entity_id') for x in hosp] == roster == sorted(si.get('facility_entity_ids') or []),
           'row keys and layers': cv is not None and all(sorted(x) == T['row_keys'].get(x.get('view'), []) and x.get('layer') == T['layers'].get(x.get('view')) for x in cv),
           'kind and name': bool(hosp) and all(x.get('kind') == C['kinds'][x['entity_id']] and x.get('name_as_listed') == C['names_as_listed'][x['entity_id']] == pos_name[x['entity_id']] for x in hosp)}
    g.ok('X60 cross-vector file', all(c60.values()), {k_: v_ for k_, v_ in c60.items() if not v_})
    NCR = T['not_carried_reasons']; GPS = C['gaps']
    def nc_for(n_, kind):
        if n_ in (7, 8):
            return NCR['prescriber_links'], GPS['links']
        if n_ == 10:
            return NCR['protection_and_advocacy'], GPS['pa']
        if n_ in (5, 6) and kind != 'psychiatric hospital':
            return NCR['owners_at_general_hospitals'], GPS['owners']
        return None
    bad61 = []; rid_lines = []
    for x in hosp:
        c_ = x['entity_id']; cs = x.get('cells') or []
        if len(cs) != len(T['cells']):
            bad61.append((c_, 'cell count')); continue
        for n_, (cl, kc) in enumerate(zip(cs, T['cells']), 1):
            v_ = cl.get('value'); rids = cl.get('record_ids') or []
            ok_ = (cl.get('vector') == kc['vector'] and cl.get('field') == kc['field'] and v_ == C['cell_values_by_ccn'][c_][n_ - 1]
                   and (v_ is None or (isinstance(v_, int) and not isinstance(v_, bool)))
                   and len(rids) == C['cell_record_counts_by_ccn'][c_][n_ - 1] and rids == sorted(set(rids)) and all(r_ in rec for r_ in rids))
            nc = nc_for(n_, x.get('kind'))
            if nc:
                ok_ = ok_ and v_ is None and not rids and sorted(cl) == T['cell_keys_not_carried'] and cl.get('blank_reason') == nc[0] and cl.get('gap_id') == nc[1]
            elif v_ is None:
                ok_ = ok_ and n_ == 1 and rids == [C['pos_record_ids'][c_]] and sorted(cl) == T['cell_keys'] and cl.get('blank_reason') == T['blank_on_record_reason']
            elif not rids:
                ok_ = ok_ and v_ == 0 and sorted(cl) == T['cell_keys'] and cl.get('blank_reason') == T['zero_reasons'].get(str(n_))
            else:
                ok_ = ok_ and sorted(cl) == T['cell_keys'] and cl.get('blank_reason') is None
            if not ok_:
                bad61.append((c_, n_))
            rid_lines.append(f"{c_}|{n_}|{','.join(rids)}")
    gids = {x_['gap_id'] for x_ in gaps}
    g.ok('X61 cells as keyed', bool(hosp) and not bad61 and _sha('\n'.join(sorted(rid_lines))) == C['cell_record_ids_sha256'] and all(v_ in gids for v_ in GPS.values()),
         {'cells': bad61[:5], 'ids sha': _sha('\n'.join(sorted(rid_lines)))[:12]})
    g.ok('X62 no findings shown, not-shown row', bool(hosp) and all(x.get('in_findings') == [] and x.get('finding_ids') == [] for x in hosp) and len(nsh) == 1
         and nsh[0].get('not_shown') == T['not_shown'] and nsh[0].get('vectors') == T['vectors'], 'in_findings, finding_ids or the not_shown row')
    want = {'N53': E['N53_cross_vector_psych_hospitals_cell_above_zero'], 'N54': E['N54_cross_vector_unit_hospitals_cell_above_zero'],
            'N55': E['N55_cross_vector_rows_psych_unit_cells_blank_not_carried_blank_on_record']}
    tv = {t_['id']: t_.get('value') for t_ in man.get('totals', [])}; sv = {t_['id']: t_.get('value') for t_ in si.get('totals') or []}
    rc = dict(zip(('N53', 'N54', 'N55'), _cv_counts(cv or [], T['psych_carried_cells'], T['unit_carried_cells'], len(T['cells']))))
    c63 = {'manifest': all(tv.get(k_) == v_ for k_, v_ in want.items()), 'slim index': all(sv.get(k_) == v_ for k_, v_ in want.items()),
           'recount': rc == want, 'last': [t_['id'] for t_ in man.get('totals', [])][-3:] == ['N53', 'N54', 'N55']}
    g.ok('X63 totals N53 to N55', all(c63.values()), {k_: v_ for k_, v_ in c63.items() if not v_} | {'recount': rc})
    r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
    sec = _section(r01, T['section_heading'])
    exp = ([T['section_intro_italic'], _with_cites(C['first_line'], C['first_line_cites'])]
           + [_with_cites(x['line'], x['cites']) for x in C['cell_lines']]
           + [_with_cites(T['findings_line'], C['findings_line_cites'])]
           + [_with_cites(x['line'], x['cites']) for x in C['not_shown_lines']]
           + [T['table_heading'], T['table_header'], '|' + '---|' * (T['table_header'].count('|') - 1)] + C['table_rows'])
    got = [l_ for l_ in (sec or []) if l_.strip()]
    c64 = {'heading': sec is not None, 'last before the index': _last_before_index(r01, T['section_heading']), 'lines as keyed': got == exp,
           'totals end with N53 to N55': _totals_tail(r01, ['N53', 'N54', 'N55'])}
    g.ok('X64 report 01 section', all(c64.values()), {k_: v_ for k_, v_ in c64.items() if not v_} | {'first difference': next(((i_, a_[:90], e_[:90]) for i_, (a_, e_) in enumerate(zip(got, exp)) if a_ != e_), (len(got), len(exp)))})
    syn = open(os.path.join(b, 'report', '00-synopsis.md'), encoding='utf-8').read().split('\n')
    hs = K['template']['synopsis']['headings_in_order_slice']
    s6 = [l_ for l_ in (_section(syn, hs[-2]) or []) if l_.strip()]
    cs = [l_ for l_ in (_section(syn, hs[-1]) or []) if l_.startswith('- ')]
    rx = re.compile(T['section_ban_regex'], re.I)
    b65 = _bans([l_ for l_ in (sec or []) if l_.startswith('- ')] + s6, rx, SY['ban_numbers'])
    c65 = {'section 6 as keyed': s6 == SY['section_6_lines'], 'cannot-show line last': bool(cs) and cs[-1] == SY['cannot_show_line_v0.11'], 'no ban words or numbers': not b65}
    g.ok('X65 synopsis section 6, no ranking, cause or summed populations', all(c65.values()), {k_: v_ for k_, v_ in c65.items() if not v_} | {'banned': b65[:3]})
    allowed_r = set(T['zero_reasons'].values()) | set(NCR.values()) | {T['blank_on_record_reason'], None}
    c66 = (cv is not None and all(sorted(x) == T['row_keys'].get(x.get('view'), []) for x in cv)
           and all(sorted(cl) in (T['cell_keys'], T['cell_keys_not_carried']) and cl.get('blank_reason') in allowed_r for x in hosp for cl in x.get('cells', []))
           and all(x.get('name_as_listed') == pos_name[x['entity_id']] for x in hosp))
    g.ok('X66 no person named in the view', c66, 'a key, reason or name beyond the keyed ones')
    r03 = open(os.path.join(b, 'report', '03-gaps-and-conflicts.md'), encoding='utf-8').read()
    mine = [x_ for x_ in gaps if x_['gap_id'] == LG['gap_id']]
    c67 = {'gap as keyed': len(mine) == 1 and all(mine[0].get(k_) == v_ for k_, v_ in LG.items()), 'report 03 line': len(_cites(r03.split('\n'), LG['gap_id'])) == 1,
           'section 6': any(f"[G:{LG['gap_id'][:12]}]" in l_ for l_ in s6), 'cannot show': bool(cs) and f"[G:{LG['gap_id'][:12]}]" in cs[-1]}
    g.ok('X67 prescriber-links gap', all(c67.values()), {k_: v_ for k_, v_ in c67.items() if not v_})
    move = {'manifest.json', 'data/gaps.json', 'data/slim_index.json', 'report/00-synopsis.md', 'report/01-record.md', 'report/03-gaps-and-conflicts.md'}
    r01k = [l_ for l_ in _drop_block(r01, T['section_heading']) if not re.match(r'^- N5[345]\. ', l_)]
    synk = [l_ for l_ in _drop_block(syn, hs[-2]) if l_ != SY['cannot_show_line_v0.11']]
    gaps_si = sorted(({k_: x_.get(k_) for k_ in ('gap_id', 'gap_type', 'required_item', 'blocks')} for x_ in gaps), key=lambda x_: x_['gap_id'])
    c68 = {'files listed': set(sums) == set(U['file_sha256']) | move | {'data/cross_vector.json'},
           'sealed files': all(fsha(os.path.join(b, p_)) == h_ for p_, h_ in U['file_sha256'].items()),
           'gaps': _items_sha([x_ for x_ in gaps if x_['gap_id'] != LG['gap_id']]) == U['gaps_sha256'] and len(gaps) == U['gaps_count'] + 1,
           'report 03 rest': _sha(_without(r03, LG['gap_id'])) == U['report_03_sha256'],
           'report 03 first line': [l_ for l_ in r03.split('\n') if l_.startswith('- ')][:1] == [U['report_03_first_line']],
           'report 01 rest': _sha('\n'.join(r01k)) == U['report_01_sha256'],
           'synopsis rest': _sha('\n'.join(synk)) == U['synopsis_sha256'],
           'totals rest': _sha(json.dumps([t_ for t_ in man.get('totals', []) if t_['id'] not in ('N53', 'N54', 'N55')], sort_keys=True, ensure_ascii=False)) == U['totals_sha256'],
           'slim index rest': _sha(json.dumps({k_: v_ for k_, v_ in si.items() if k_ not in ('gaps', 'supersedes', 'totals')}, sort_keys=True, ensure_ascii=False)) == U['slim_index_rest_sha256'],
           'slim index totals': si.get('totals') == man.get('totals'), 'slim index gaps': si.get('gaps') == gaps_si,
           'supersedes': man.get('supersedes') == f"{U['bundle']} (seal {U['seal']})"}
    g.ok('X68 slice unchanged from v7', all(c68.values()), {k_: v_ for k_, v_ in c68.items() if not v_})

def grade_v011_rollup(g, K, b, parent, pins, man):
    """Key v0.11: X69 and X70 for the roll-up (the sums of the slices' views; nothing else moved since v7)."""
    T = K['template']['cross_vector_v0.11']; RU = K['rollup']; C = RU['cross_vector_v0.11']; RG = RU['prescriber_links_v0.11']; U = RU['unchanged_from_v7']
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    gaps = load(b, 'data/gaps.json'); sums = _sums_of(b)
    nat = RU['national']
    want = {'N56': nat['N56_cross_vector_psych_hospitals_cell_above_zero_all_slices'], 'N57': nat['N57_cross_vector_unit_hospitals_cell_above_zero_all_slices'],
            'N58': nat['N58_cross_vector_rows_psych_unit_cells_blank_not_carried_blank_on_record_all_slices']}
    tot = [[0] * len(want['N56']), [0] * len(want['N57']), [0] * len(want['N58'])]; miss = []
    for p in pins:
        sb = os.path.join(parent, p['bundle'], 'bundle'); cvp = os.path.join(sb, 'data', 'cross_vector.json')
        if p['bundle'] != K['per_jurisdiction'].get(p['jurisdiction'], {}).get('bundle_name') or not os.path.exists(cvp) or seal_of(sb) != p['seal']:
            miss.append(p['jurisdiction']); continue
        for i_, v_ in enumerate(_cv_counts(json.load(open(cvp, encoding='utf-8')), T['psych_carried_cells'], T['unit_carried_cells'], len(T['cells']))):
            tot[i_] = [a_ + b_ for a_, b_ in zip(tot[i_], v_)]
    tv = {t_['id']: t_.get('value') for t_ in man.get('totals', [])}
    r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
    sec = _section(r01, T['rollup_section_heading'])
    exp = ([T['rollup_section_intro_italic'], _with_cites(C['first_line'], C['first_line_cites'])] + [_with_cites(x['line'], x['cites']) for x in C['cell_lines']]
           + [_with_cites(C['tables_line'], C['tables_line_cites'])] + [_with_cites(x['line'], x['cites']) for x in C['not_shown_lines']])
    got = [l_ for l_ in (sec or []) if l_.strip()]
    syn = open(os.path.join(b, 'report', '00-synopsis.md'), encoding='utf-8').read().split('\n')
    hr = K['template']['synopsis']['headings_in_order_rollup']
    s5 = [l_ for l_ in (_section(syn, hr[-2]) or []) if l_.strip()]
    cs = [l_ for l_ in (_section(syn, hr[-1]) or []) if l_.startswith('- ')]
    r03 = open(os.path.join(b, 'report', '03-gaps-and-conflicts.md'), encoding='utf-8').read()
    mine = [x_ for x_ in gaps if x_['gap_id'] == RG['gap_id']]
    b69 = _bans([l_ for l_ in (sec or []) if l_.startswith('- ')] + s5, re.compile(T['section_ban_regex'], re.I), RU['synopsis']['ban_numbers'])
    c69 = {'pins name the v8 slices': not miss and len(pins) == 52, 'sums from the slices': tot == [want['N56'], want['N57'], want['N58']],
           'manifest totals': all(tv.get(k_) == v_ for k_, v_ in want.items()) and [t_['id'] for t_ in man.get('totals', [])][-3:] == ['N56', 'N57', 'N58'],
           'section': sec is not None and _last_before_index(r01, T['rollup_section_heading']) and got == exp, 'totals end with N56 to N58': _totals_tail(r01, ['N56', 'N57', 'N58']),
           'section 5 as keyed': s5 == RU['synopsis']['section_5_lines'], 'cannot-show line last': bool(cs) and cs[-1] == RU['synopsis']['cannot_show_line_v0.11'],
           'gap as keyed': len(mine) == 1 and all(mine[0].get(k_) == v_ for k_, v_ in RG.items()), 'report 03 line': len(_cites(r03.split('\n'), RG['gap_id'])) == 1,
           'no ban words or numbers': not b69}
    g.ok('X69 roll-up sums, section and synopsis', all(c69.values()), {k_: v_ for k_, v_ in c69.items() if not v_} | {'missing slices': miss[:5], 'sums': tot, 'banned': b69[:3],
         'first difference': next(((i_, a_[:90], e_[:90]) for i_, (a_, e_) in enumerate(zip(got, exp)) if a_ != e_), (len(got), len(exp)))})
    move = {'manifest.json', 'data/gaps.json', 'data/slim_index.json', 'report/00-synopsis.md', 'report/01-record.md', 'report/03-gaps-and-conflicts.md'}
    r01k = [l_ for l_ in _drop_block(r01, T['rollup_section_heading']) if not re.match(r'^- N5[678]\. ', l_)]
    synk = [l_ for l_ in _drop_block(syn, hr[-2]) if l_ != RU['synopsis']['cannot_show_line_v0.11']]
    c70 = {'files listed': set(sums) - move == set(U['file_sha256']),
           'sealed files': all(fsha(os.path.join(b, p_)) == h_ for p_, h_ in U['file_sha256'].items()),
           'gaps': _items_sha([x_ for x_ in gaps if x_['gap_id'] != RG['gap_id']]) == U['gaps_sha256'] and len(gaps) == U['gaps_count'] + 1,
           'report 03 rest': _sha(_without(r03, RG['gap_id'])) == U['report_03_sha256'],
           'report 03 first line': [l_ for l_ in r03.split('\n') if l_.startswith('- ')][:1] == [U['report_03_first_line']],
           'synopsis rest': _sha('\n'.join(synk)) == U['synopsis_sha256'],
           'report 01 rest (pins aside)': _sha(PIN_LINE_.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', '\n'.join(r01k))) == U['report_01_pin_normal_sha256'],
           'totals rest': _sha(json.dumps([t_ for t_ in man.get('totals', []) if t_['id'] not in ('N56', 'N57', 'N58')], sort_keys=True, ensure_ascii=False)) == U['totals_sha256'],
           'supersedes': man.get('supersedes') == f"{U['bundle']} (seal {U['seal']})"}
    g.ok('X70 roll-up unchanged from v7', all(c70.values()), {k_: v_ for k_, v_ in c70.items() if not v_})

def grade_v012_slice(g, K, b, st, man):
    """Key v0.12: X71 for a slice (a blank bed count prints "blank on the record", never 0; nothing else moved since v8)."""
    T = K['template']['blank_beds_v0.12']; E = K['per_jurisdiction'][st]; BB = E['blank_beds_v0.12']; U = E['unchanged_from_v8']
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    sums = _sums_of(b)
    r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
    hdr = [i_ for i_, l_ in enumerate(r01) if l_ == T['table_header']]
    rows, first = [], (hdr[0] + 2 if len(hdr) == 1 else None)
    if first is not None:
        for l_ in r01[first:]:
            if not l_.startswith('| '):
                break
            rows.append(l_)
    last = (first + len(rows) - 1) if rows else None
    cell = lambda l_: l_.split(' | ')[5] if l_.count(' | ') >= 5 else None
    blank_rows = [l_.split(' | ')[0][2:] for l_ in rows if cell(l_) == T['cell_text']]
    full_note = (BB['note_line'] + ' ' + ' '.join(f'[{c_}]' for c_ in BB['note_cites'])) if BB['ccns'] else None
    back = list(r01)
    if rows and BB['ccns']:
        for i_ in range(first, last + 1):
            pr = back[i_].split(' | ')
            if pr[0][2:] in BB['ccns'] and pr[5] == T['cell_text']:
                pr[5] = '0'; back[i_] = ' | '.join(pr)
        if back[last + 1:last + 3] == ['', full_note]:
            del back[last + 1:last + 3]
    c71 = {'one table': len(hdr) == 1 and bool(rows),
           'rows as keyed': all(sum(1 for l_ in rows if l_.startswith(f'| {c_} | ')) == 1 and f"{BB['rows_v9'][c_]}" in rows for c_ in BB['ccns']),
           'blank cells are exactly the empty counts': blank_rows == BB['ccns'],
           'no empty count printed as 0': all(cell(l_) != '0' for l_ in rows if l_.split(' | ')[0][2:] in BB['ccns']),
           'note after the table': (r01[last + 1:last + 4] == ['', full_note, ''] if BB['ccns'] else (last is not None and r01[last + 1] == '')),
           'report 01 rest equals v8': _sha('\n'.join(back)) == U['report_01_sha256'],
           'files listed': set(sums) == set(U['file_sha256']) | {'manifest.json', 'report/01-record.md'},
           'sealed files': all(fsha(os.path.join(b, p_)) == h_ for p_, h_ in U['file_sha256'].items()),
           'manifest rest': _sha(json.dumps({k_: v_ for k_, v_ in man.items() if k_ not in U['manifest_moves']}, sort_keys=True, ensure_ascii=False)) == U['manifest_rest_sha256'],
           'manifest scope rest': _sha(json.dumps({k_: v_ for k_, v_ in (man.get('scope') or {}).items() if k_ != 'answer_key'}, sort_keys=True, ensure_ascii=False)) == U['manifest_scope_rest_sha256'],
           'supersedes': man.get('supersedes') == f"{U['bundle']} (seal {U['seal']})"}
    g.ok('X71 blank bed counts; slice unchanged from v8', all(c71.values()), {k_: v_ for k_, v_ in c71.items() if not v_} | {'blank rows': blank_rows[:5]})

def grade_v012_rollup(g, K, b, parent, pins, man):
    """Key v0.12: X72 for the roll-up (the 52 v9 slices pinned; nothing else moved since v8)."""
    U = K['rollup']['unchanged_from_v8']
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    sums = _sums_of(b)
    r01t = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
    want = sorted(K['per_jurisdiction'][s_]['bundle_name'] for s_ in K['per_jurisdiction'])
    seals_ok = all(os.path.exists(os.path.join(parent, p_['bundle'], 'bundle', 'SHA256SUMS')) and seal_of(os.path.join(parent, p_['bundle'], 'bundle')) == p_['seal'] for p_ in pins)
    pin_lines = {(m.group(0).split(': ', 1)[1].split(', seal ')[0], m.group(0).split(', seal ')[1].strip()) for m in PIN_LINE_.finditer(r01t)}
    c72 = {'pins name the 52 v9 slices': [p_['bundle'] for p_ in pins] == want and len(pins) == 52,
           'pin seals': seals_ok,
           'report 01 pin lines': pin_lines == {(p_['bundle'], p_['seal']) for p_ in pins},
           'report 01 rest (pins aside) equals v8': _sha(PIN_LINE_.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', r01t)) == U['report_01_pin_normal_sha256'],
           'files listed': set(sums) == set(U['file_sha256']) | {'manifest.json', 'report/01-record.md'},
           'sealed files': all(fsha(os.path.join(b, p_)) == h_ for p_, h_ in U['file_sha256'].items()),
           'manifest rest': _sha(json.dumps({k_: v_ for k_, v_ in man.items() if k_ not in U['manifest_moves']}, sort_keys=True, ensure_ascii=False)) == U['manifest_rest_sha256'],
           'manifest scope rest': _sha(json.dumps({k_: v_ for k_, v_ in (man.get('scope') or {}).items() if k_ != 'answer_key'}, sort_keys=True, ensure_ascii=False)) == U['manifest_scope_rest_sha256'],
           'supersedes': man.get('supersedes') == f"{U['bundle']} (seal {U['seal']})"}
    g.ok('X72 roll-up unchanged from v8, v9 slices pinned', all(c72.values()), {k_: v_ for k_, v_ in c72.items() if not v_})

def _name_as_listed(f):
    """key v0.13 name_as_listed_rule, built only from the record's own fields"""
    if (f.get('BUSNAME') or '').strip():
        return f['BUSNAME'].strip()
    rest = ' '.join(x_ for x_ in ((f.get('FIRSTNAME') or '').strip(), (f.get('MIDNAME') or '').strip()) if x_)
    return (f.get('LASTNAME') or '').strip() + (', ' + rest if rest else '')

def grade_v013_slice(g, K, b, st, recs, spine, rsp, man):
    """Key v0.13: X73 for a slice (each LEIE record carries the name the OIG file prints; nothing else moved since v9)."""
    T = K['template']['leie_names_v0.13']; E = K['per_jurisdiction'][st]; L = E['leie_names_v0.13']; U = E['unchanged_from_v9']
    STREAM = T['stream']; NAMES = T['fields_added']
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    sj = lambda x_: json.dumps(x_, sort_keys=True, ensure_ascii=False)
    sums = _sums_of(b)
    MOVED = ['data/records.json', 'data/records_spine.json', 'data/spine.json', 'report/01-record.md']
    lx = [r for r in recs if r['stream'] == STREAM]
    by_id = {r['record_id']: r for r in lx}
    rows = L['rows']
    r01t = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
    r01 = r01t.split('\n')
    R1 = L.get('report_01')
    sp_by = collections.defaultdict(list)
    for x_ in spine:
        sp_by[x_['record_id']].append(x_)
    excl = [x_ for x_ in spine if x_['spine_id'] == 'exclusions']
    rsp_ids = collections.Counter(r['record_id'] for r in rsp)
    if rows:
        hi = [i_ for i_, l_ in enumerate(r01) if l_ == R1['table_header']]
        got_rows = []
        if len(hi) == 1:
            for l_ in r01[hi[0] + 2:]:
                if not l_.startswith('| '):
                    break
                got_rows.append(l_)
        table_ok = (len(hi) == 1 and r01[hi[0] + 1] == R1['table_rule_line'] and got_rows == [x_['table_row'] for x_ in rows]
                    and r01[hi[0] - 2:hi[0]] == [R1['note_line_with_cite'], ''] and r01.count(R1['note_line_with_cite']) == 1
                    and all(l_.split(' | ')[2] == _name_as_listed(by_id[x_['record_id']]['fields']) for l_, x_ in zip(got_rows, rows) if x_['record_id'] in by_id))
    else:
        table_ok = R1 is None and 'as the OIG list prints it' not in r01t and T['note_line'] not in r01t
    c73 = {'records are the keyed rows': len(lx) == L['records'] == len(rows) and set(by_id) == {x_['record_id'] for x_ in rows},
           'name fields as the OIG file prints them': all(x_['record_id'] in by_id and all(by_id[x_['record_id']]['fields'].get(k_) == x_[k_] for k_ in NAMES + ['NPI', 'EXCLDATE', 'EXCLTYPE']) for x_ in rows),
           'every record has a name': all((r['fields'].get('LASTNAME') or '').strip() or (r['fields'].get('BUSNAME') or '').strip() for r in lx),
           'field set': all(sorted(r['fields']) == sorted(T['fields']) and not (set(r['fields']) & set(T['still_left_out'])) for r in lx),
           'record id rule': all(_sha(STREAM + '|' + sj(r['fields'])) == r['record_id'] for r in lx),
           'no v9 id left': not ({x_['v9_record_id'] for x_ in rows} & ({r['record_id'] for r in recs} | {x_['record_id'] for x_ in spine} | set(rsp_ids))),
           'records_spine carries each once': all(rsp_ids.get(x_['record_id']) == 1 for x_ in rows),
           'name_as_listed rule': all(x_['record_id'] in by_id and _name_as_listed(by_id[x_['record_id']]['fields']) == x_['name_as_listed'] for x_ in rows),
           'spine rows as keyed': all(sp_by.get(x_['record_id']) == [x_['spine_row']] for x_ in rows),
           'spine row id rule': all(_sha('spine|' + sj({k_: v_ for k_, v_ in y_.items() if k_ != 'spine_row_id'})) == y_['spine_row_id'] for x_ in rows for y_ in sp_by.get(x_['record_id'], [])),
           'spine join is the NPI': all(y_['key_system'] == 'npi' and y_['key_value'] == y_['entity_id'] == by_id[y_['record_id']]['fields']['NPI'] and y_['label'] == 'official_id' and y_['visibility'] == 'public'
                                        for y_ in excl if y_['record_id'] in by_id),
           'no name_only exclusions row': not any(y_.get('label') == 'name_only' or y_.get('visibility_reason') == 'name_only' for y_ in excl),
           'report 01 table and note': bool(table_ok),
           'report 01 equals the keyed text': _sha(r01t) == U['report_01_sha256'],
           'files listed': set(sums) == set(U['file_sha256']) | {'manifest.json'} | set(MOVED),
           'sealed files': all(fsha(os.path.join(b, p_)) == h_ for p_, h_ in U['file_sha256'].items()),
           'moved data files hold the keyed content': all(_sha(sj(load(b, p_))) == h_ for p_, h_ in U['content_sha256'].items()),
           'no record: the four files equal v9': bool(rows) or (sorted(U['same_as_v9']) == sorted(MOVED) and all(sums.get(p_) == U['v9_file_sha256_of_moved'][p_] for p_ in MOVED)),
           'manifest rest': _sha(sj({k_: v_ for k_, v_ in man.items() if k_ not in U['manifest_moves']})) == U['manifest_rest_sha256'],
           'manifest scope rest': _sha(sj({k_: v_ for k_, v_ in (man.get('scope') or {}).items() if k_ != 'answer_key'})) == U['manifest_scope_rest_sha256'],
           'manifest record columns rest': _sha(sj({k_: v_ for k_, v_ in (man.get('record_columns_kept') or {}).items() if k_ != STREAM})) == U['manifest_record_columns_rest_sha256'],
           'manifest LEIE columns': (man.get('record_columns_kept') or {}).get(STREAM) == T['record_columns_kept_slice'],
           'manifest prescribers note': man.get('prescribers_note') == T['prescribers_note'],
           'supersedes': man.get('supersedes') == f"{U['bundle']} (seal {U['seal']})"}
    g.ok('X73 OIG names carried; slice unchanged from v9', all(c73.values()), {k_: v_ for k_, v_ in c73.items() if not v_})

def grade_v013_rollup(g, K, b, parent, pins, man, recs):
    """Key v0.13: X74 for the roll-up (the 52 v10 slices pinned; nothing else moved since v9)."""
    T = K['template']['leie_names_v0.13']; U = K['rollup']['unchanged_from_v9']; STREAM = T['stream']
    fsha = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
    sj = lambda x_: json.dumps(x_, sort_keys=True, ensure_ascii=False)
    sums = _sums_of(b)
    r01t = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
    want = sorted(K['per_jurisdiction'][s_]['bundle_name'] for s_ in K['per_jurisdiction'])
    seals_ok = all(os.path.exists(os.path.join(parent, p_['bundle'], 'bundle', 'SHA256SUMS')) and seal_of(os.path.join(parent, p_['bundle'], 'bundle')) == p_['seal'] for p_ in pins)
    pin_lines = {(m.group(0).split(': ', 1)[1].split(', seal ')[0], m.group(0).split(', seal ')[1].strip()) for m in PIN_LINE_.finditer(r01t)}
    lx = [r for r in recs if r['stream'] == STREAM]
    c74 = {'pins name the 52 v10 slices': [p_['bundle'] for p_ in pins] == want and len(pins) == 52 and all(n_.endswith('-v10') for n_ in want),
           'pin seals': seals_ok,
           'report 01 pin lines': pin_lines == {(p_['bundle'], p_['seal']) for p_ in pins},
           'report 01 rest (pins aside) equals v9': _sha(PIN_LINE_.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', r01t)) == U['report_01_pin_normal_sha256'],
           'LEIE records as keyed': len(lx) == U['leie_records'] and all(not (set(r['fields']) & set(T['still_left_out'])) for r in lx),
           'files listed': set(sums) == set(U['file_sha256']) | {'manifest.json', 'report/01-record.md'},
           'sealed files': all(fsha(os.path.join(b, p_)) == h_ for p_, h_ in U['file_sha256'].items()),
           'manifest rest': _sha(sj({k_: v_ for k_, v_ in man.items() if k_ not in U['manifest_moves']})) == U['manifest_rest_sha256'],
           'manifest scope rest': _sha(sj({k_: v_ for k_, v_ in (man.get('scope') or {}).items() if k_ != 'answer_key'})) == U['manifest_scope_rest_sha256'],
           'manifest record columns rest': _sha(sj({k_: v_ for k_, v_ in (man.get('record_columns_kept') or {}).items() if k_ != STREAM})) == U['manifest_record_columns_rest_sha256'],
           'manifest LEIE columns': (man.get('record_columns_kept') or {}).get(STREAM) == T['record_columns_kept_rollup'],
           'supersedes': man.get('supersedes') == f"{U['bundle']} (seal {U['seal']})"}
    g.ok('X74 roll-up unchanged from v9, v10 slices pinned', all(c74.values()), {k_: v_ for k_, v_ in c74.items() if not v_})

def _not_run(K):
    """checks a key sets aside: not_run_from_v0.11 and, from keys v0.12 and v0.13, not_run_from_v0.12 and not_run_from_v0.13"""
    return {k_ for v_ in ('not_run_from_v0.11', 'not_run_from_v0.12', 'not_run_from_v0.13') for k_ in (K.get(v_) or {}) if k_.startswith('X')}

def grade_slice(K, b, st, replay=None):
    NOT_RUN.clear(); NOT_RUN.update(_not_run(K))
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
    # key v0.7 and later: NPPES organization provider numbers, X43 to X50
    if 'provider_number' in E:
        grade_provider_numbers(g, K, E, b, st, by, recs, spine, rsp, si, roster, gaps, man, docs)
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
    if 'residential_support_v0.10' in E:   # key v0.10: X56, X57
        grade_v010(g, K, b, E['residential_support_v0.10'], E['unchanged_from_v6'], True)
    if 'cross_vector_v0.11' in E:   # key v0.11: X60 to X68
        grade_v011_slice(g, K, b, st, recs, si, man, gaps)
    if 'blank_beds_v0.12' in E and 'X71' not in NOT_RUN:   # key v0.12: X71 (not run from key v0.13)
        grade_v012_slice(g, K, b, st, man)
    if 'leie_names_v0.13' in E:   # key v0.13: X73
        grade_v013_slice(g, K, b, st, recs, spine, rsp, man)
    # seal and replay
    meta = load(b, 'export_meta.json')
    fb = files_match(b)
    g.ok('Seal', meta.get('seal') == seal_of(b) and not fb, (meta.get('seal'), seal_of(b), fb[:3]))
    if replay:
        g.ok('Replay identical', open(os.path.join(b, 'SHA256SUMS'), 'rb').read() == open(os.path.join(replay, 'SHA256SUMS'), 'rb').read(), 'SHA256SUMS differ')
    return g

def grade_rollup(K, b, parent, replay=None):
    NOT_RUN.clear(); NOT_RUN.update(_not_run(K))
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
    if 'X40' in (K.get('not_run_from_v0.8') or {}):
        # Keys v0.8 and later retire X40, which held the report 01 pin-line comparison; X53 and X59 set the pin lines aside, so the
        # comparison runs here on its own: every pin line in report 01 names exactly the bundle and seal its manifest pin carries.
        r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
        want = {p['jurisdiction']: (p['bundle'], p['seal']) for p in pins}
        lines17 = [(m.group(1), m.group(2), m.group(3)) for m in re.finditer(r'^_([A-Z]{2}) [^:]+: ([a-z]{2}-mental-health-federal-cms-2026q3-v\d+), seal ([0-9a-f]{64}) ', r01, re.M)]
        got = collections.defaultdict(list)
        for j_, bn_, s_ in lines17:
            got[j_].append((bn_, s_))
        wrong = sorted(j_ for j_ in want if got.get(j_) != [want[j_]])
        extra = sorted(set(got) - set(want))
        c17d = {'one line per pin': len(lines17) == len(PIN_LINE_.findall(r01)) == len(want), 'bundle and seal as pinned': not wrong, 'no unpinned line': not extra}
        g.ok('X17d report 01 pin lines = manifest pins', bool(want) and all(c17d.values()), {'wrong': wrong[:5], 'extra': extra[:5], **{k_: v_ for k_, v_ in c17d.items() if not v_}})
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
    if 'provider_numbers_outside' in RU:   # key v0.7 and later: X51, X53 to X55
        grade_rollup_provider_numbers(g, K, b, parent, pins, recs, man)
    if 'residential_support_v0.10' in RU:   # key v0.10: X58, X59
        grade_v010(g, K, b, RU['residential_support_v0.10'], RU['unchanged_from_v6'], False)
    if 'cross_vector_v0.11' in RU:   # key v0.11: X69, X70
        grade_v011_rollup(g, K, b, parent, pins, man)
    if 'unchanged_from_v8' in RU and 'X72' not in NOT_RUN:   # key v0.12: X72 (not run from key v0.13)
        grade_v012_rollup(g, K, b, parent, pins, man)
    if 'unchanged_from_v9' in RU:   # key v0.13: X74
        grade_v013_rollup(g, K, b, parent, pins, man, recs)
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
