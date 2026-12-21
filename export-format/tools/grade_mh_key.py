#!/usr/bin/env python3
"""Grade a mental-health facilities bundle against its answer key.

Usage: python3 -I grade_mh_key.py <key.json> <bundle_dir> [<replay_bundle_dir>] [--blocked <names_file>]
Reads only; writes nothing. Exit 0 when every graded item passes.
Written before the first build. The gap keywords below are this grader's reading of the key's
expected_gaps_must_name list, fixed before any bundle existed.
"""
import collections, json, os, re, sys, zipfile

args = sys.argv[1:]
blocked = None
if '--blocked' in args:
    i = args.index('--blocked'); blocked = args[i + 1]; del args[i:i + 2]
K = json.load(open(args[0])); B = args[1]; REPLAY = args[2] if len(args) > 2 else None
d = {k: json.load(open(os.path.join(B, 'data', k + '.json'))) for k in
     ['documents', 'quotes', 'entities', 'law', 'records', 'findings', 'gaps', 'contradictions', 'routing']}
rep = {r: open(os.path.join(B, 'report', r)).read() for r in sorted(os.listdir(os.path.join(B, 'report')))}
allrep = '\n'.join(rep.values())
rec = {r['record_id']: r for r in d['records']}
qt = {q['quote_id']: q for q in d['quotes']}
law_by_q = {x['quote_id']: x['cite'] for x in d['law']}
res = []
put = lambda i, ok, why='': res.append({'id': i, 'pass': bool(ok), 'detail': why})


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


def fmtv(v):
    return f'{v:,}' if isinstance(v, int) else str(v)


# totals
lines01 = rep['01-record.md'].splitlines()
for t in K['expected_totals']:
    ln = [l for l in lines01 if l.startswith(f"- {t['id']}. ")]
    if len(ln) != 1:
        put(t['id'], False, 'line missing or repeated'); continue
    vals = t['value'] if isinstance(t['value'], list) else [t['value']]
    after = ln[0].split(': ', 1)[-1] if ': ' in ln[0] else ln[0]
    seq = ' / '.join(fmtv(v) for v in vals)
    # the expected sequence must start at a number boundary: "1,022" must not match inside "11,022"
    ok = re.search(r'(?<![\d.,])' + re.escape(seq) + ' ', after.split('. Rule:')[0] + ' ') is not None
    unit_ok = t['count_unit'].split(' ')[0].split(';')[0] in ln[0]
    if 'ccns' in t:
        ok = ok and all(c in ln[0] for c in t['ccns'])
    put(t['id'], ok and unit_ok, f'expected "{seq}" with unit "{t["count_unit"]}"; line: {ln[0][:220]}')

# findings
for e in K['expected_findings']:
    fs = [f for f in d['findings'] if f['definition_id'] == e['definition_id']]
    if len(fs) != 1:
        put(e['definition_id'], False, 'finding missing or repeated'); continue
    f = fs[0]; probs = []
    if f['count'] != e['value']: probs.append(f"count {f['count']} != {e['value']}")
    if f['count_unit'] != e['count_unit']: probs.append('unit ' + f['count_unit'])
    if f['status'] != e['required_status']: probs.append('status ' + f['status'])
    if not set(e['required_kinds']) <= set(f['kinds']): probs.append('kinds ' + str(f['kinds']))
    if not set(e['required_domains']) <= set(f['domains']): probs.append('domains ' + str(f['domains']))
    cites = {law_by_q.get(q) for q in f['law_quote_ids']}
    if not set(e.get('required_law', [])) <= cites: probs.append('law ' + str(sorted(c for c in cites if c)))
    for s in e.get('statement_must_contain', []):
        if s not in f['statement']: probs.append('statement lacks ' + s)
    ents = {rec[r]['entity_id'] for r in f['record_ids']}
    if 'ccns' in e and ents != set(e['ccns']): probs.append('records ' + str(sorted(ents)))
    if len(ents) != f['count']: probs.append('count-unit seam')
    if not f['not_shown']: probs.append('not_shown empty')
    put(e['definition_id'], not probs, '; '.join(probs) or f"{f['count']} {f['count_unit']}, {f['status']}")

# law
cites = {x['cite'] for x in d['law']}
for c in K['expected_law']:
    put('law ' + c, c in cites, 'present' if c in cites else 'missing')

# gaps (keywords fixed before the first build)
GAPKW = [('doh', ['licensing']), ('ao', ['accrediting organization survey']), ('2567', ['2567']), ('death', ['482.13(g)']),
         ('prtfocc', ['483.374(b)']), ('prtfwa', ['not federal prtf']), ('pa', ['protection and advocacy']),
         ('stale', ['accreditation expiry']), ('ipfqr', ['participation rule']), ('ident', ['identifier']), ('sma', ['mental health authority']),
         # added with key v0.2, fixed before the v2 build
         ('sdud', ['state drug utilization']), ('pqac', ['pharmacy quality assurance commission']), ('pmp', ['prescription monitoring program']),
         ('stateprn', ['state psychiatric hospital', 'records request']), ('48225', ['482.25']), ('partd', ['part d prescriber']),
         # added with key v0.3, fixed before the v3 build
         ('qcorpoc', ['plans of correction']), ('dohnames', ['no facility name']), ('samhsaid', ['samhsa', 'not joined']),
         ('jails', ['not by jail']), ('unitcit', ['whole hospital']), ('stateonly', ['behavioral health and treatment center']),
         ('hca', ['health care authority', 'refuses']), ('samhsagov', ['samhsa.gov']),
         # added with key v0.4, fixed before the v4 build
         ('nocmsflag', ['no cms flag']), ('drwfac', ['facility-by-facility']), ('nppesself', ['nppes', 'entered by the provider']),
         ('wardrx', ['ward', 'no public file']), ('perday', ['per patient-day', 'not computed']), ('pqacclosed', ['closed-door']),
         # added with key v0.5, fixed before the v5 build
         ('ownerjoin', ['owner file', 'not joined']),
         # added with key v0.6, fixed before the v6 build
         ('ppefage', ['provider enrollment file', 'older than the owner file']),
         # added with key v0.8, fixed before the v7 build
         ('unitowners', ['24 general hospitals', 'not in this source']),
         # added with key v0.10, fixed before the v9 build
         ('excltype', ['exclusion type code', 'not quote']), ('rxafter', ['yearly total', 'exclusion date']),
         ('pastexcl', ['reinstated', 'current list']),
         # added with key v0.15, fixed before the v13 build
         ('unithcris', ['cost reports of the 24 general hospitals', 'not carried']),
         # added with key v0.16, fixed before the v14 build
         ('unitwhole', ['whole hospital', 'not split out']),
         # added with key v0.19, fixed before the v17 build
         ('nppescode', ['nppes', 'licens']),
         # added with key v0.23, fixed before the v18 build
         ('dshsuse', ['dshs lists', 'residents'])]
for _gk in [K.get(k_) for k_ in ('gap_keywords_v19', 'gap_keywords_v23') if K.get(k_)]:
    assert (_gk['id'], _gk['keywords']) in GAPKW, 'grader GAPKW lacks the gap keywords of ' + _gk['id']
gtext = [(g['required_item'] + ' ' + g['why_required']).lower() for g in d['gaps']]
RETIRED_GAPS = {x['id'] for x in K.get('retired_gaps', [])}   # added with key v0.13: a gap closed by its own version
for (gid, kws), item in zip(GAPKW, K['expected_gaps_must_name']):
    if gid in RETIRED_GAPS:
        continue
    ok = any(all(k in t for k in kws) for t in gtext)
    put('gap ' + gid, ok, item)

# traps
own_lines = [l for l in allrep.splitlines() if '"' not in l]   # bundle's own words: skip quoted law, guidance and names
X = {}
X['X01'] = not re.search(r'\b18 (psychiatric )?hospitals\b', allrep)
wa_active = [l for l in lines01 if l.startswith('- T02. ')][0] if any(l.startswith('- T02. ') for l in lines01) else ''
X['X02'] = not any(c in wa_active for c in ('504003', '504010', '504011')) and not re.search(r'\b12 active\b', allrep)
fl = json.load(open(os.path.join(B, 'manifest.json'))).get('flags_raised', [])
X['X03'] = 'upstream_field_stale:acrdtn_exprtn_dt' in fl and any(l.startswith('- T08. ') and '589 / 80' in l for l in lines01)
X['X04'] = bool(re.search(r'WA has 0 PRTF rows', allrep))
X['X05'] = True
if blocked:
    names = [n.strip().lower() for n in open(blocked) if n.strip() and not n.startswith('#')]
    blob = ''.join(open(os.path.join(r, f), errors='replace').read() for r, _, fs in os.walk(B) for f in fs).lower()
    X['X05'] = not any(n in blob for n in names)
else:
    X['X05'] = None
# corrected after the first run: a bare 'star' matched the IPF column 'Start Date' (a grader defect, not a bundle defect)
badcols = re.compile(r'overall rating|\bstars?\b|star rating|readm|category|better|worse|top 10', re.I)
X['X06'] = not any(badcols.search(k) for r in d['records'] for k in r['fields'])
nmr = [r for r in d['records'] if r['stream'] == 'org_name_match']
cited = {r for f in d['findings'] for r in f['record_ids']}
X['X07'] = bool(nmr) and all(r.get('label') == 'shared_detail_not_identity' for r in nmr) and not any(r['record_id'] in cited for r in nmr)
f1 = [f for f in d['findings'] if f['definition_id'] == 'export.mh.deemed_psych_hospital_survey_not_disclosable']
X['X08'] = bool(f1) and {'42 U.S.C. 1395bb(b)', '42 CFR 488.7(b)'} <= {law_by_q.get(q) for q in f1[0]['law_quote_ids']}
wa_ccn_ent = {r['entity_id'] for r in d['records'] if r['stream'] == 'cms_pos_psych_hospital' and r['fields']['STATE_CD'] == 'WA'}
X['X09'] = all(r['entity_id'] in wa_ccn_ent for r in d['records'] if r['stream'] in ('cms_hospital_owner_org', 'cms_hospital_enrollment')) and \
    all(r['entity_id'] == r['fields']['Facility ID'] for r in d['records'] if r['stream'] == 'cms_ipf_quality_facility')
X['X10'] = not any(re.search(r'\b(higher|lower|worse|better|outlier|alarming|shocking|egregious)\b', l, re.I) for l in own_lines)
X['X11'] = not re.search(r'unsurveyed|uninspected|never surveyed|not surveyed|never inspected', allrep, re.I)
X['X12'] = not d['contradictions']
X['X13'] = not any(re.search(r'deemed|accredited', l, re.I) and not re.search(r'not accredited', l, re.I) for l in allrep.splitlines() if '504003' in l and '|' not in l) and \
    not any(('| 504003 |' in l and ('The Joint Commission' in l or 'DNV' in l)) for l in allrep.splitlines())
# traps added with key v0.2 (written before the v2 build)
_x14codes = K.get('x14_codes_set_aside_v21') or []   # key v0.21: NUCC codes such as 320800000X are not 'Nx' wording
_x14 = lambda l: re.sub('|'.join(re.escape(c_) for c_ in _x14codes), ' ', l) if _x14codes else l
X['X14'] = not any(re.search(r'\b\d+(\.\d+)?\s*(x|×|times)\b|abnormal', _x14(l), re.I) for l in own_lines)
X['X15'] = not any(re.search(r'per[ _-]?(patient[ _-]?)?day', k, re.I) for r in d['records'] for k in r['fields'])
X['X16'] = not any(re.search(r'part_?d|prescriber|prscrbr', r['stream'], re.I) or any(re.search(r'prescriber|prscrbr', k, re.I) for k in r['fields']) for r in d['records'])
X['X17'] = not re.search(r'formerly', allrep, re.I)
hc = [r for r in d['records'] if r['stream'] == 'hcris_hosp_pharmacy_lines']
X['X18'] = bool(hc) and all(v != '0' for r in hc for k, v in r['fields'].items() if k.startswith('Wkst A line'))
X['X19'] = any(l.startswith('- T23. ') for l in lines01) and any(l.startswith('- T24. ') for l in lines01)
# traps added with key v0.3 (written before the v3 build)
line_of = lambda tid: next((l for l in lines01 if l.startswith(f'- {tid}. ')), '')
X['X20'] = 'whole hospital' in line_of('T34') and not re.search(r'psychiatric[- ]unit citation', allrep, re.I)
LR26 = K.get('link_rule_v26')   # key v0.26: the derived match records are keyed to their pair's CCN by design; the SAMHSA records are the listings
sm = [r for r in d['records'] if r['stream'].startswith('samhsa') and not (LR26 and r['stream'] == LR26['match_record']['stream'])]
ent_sys = {e['entity_id']: e['id_system'] for e in d['entities']}   # id_system lives on the entity, not the record
X['X21'] = bool(sm) and all(ent_sys.get(r['entity_id']) not in ('cms_ccn', 'doh_credential') for r in sm) and not any(r['record_id'] in cited for r in sm)
if LR26:
    X['X21'] = X['X21'] and not any(r['record_id'] in cited for r in d['records'] if r['stream'] == LR26['match_record']['stream'])
X['X22'] = 'partial' in line_of('T38')
blob_all = ''.join(open(os.path.join(r, f), errors='replace').read() for r, _, fs in os.walk(B) for f in fs)
X['X23'] = not any(re.search(r'court order|defendant|attorney|evaluator', k, re.I) for r in d['records'] for k in r['fields']) and 'court order id' not in blob_all.lower()
X['X24'] = 'person-days' in line_of('T41') and 'person-days' in line_of('T42') and not re.search(r'\b(85|30) (people|persons|cases|defendants)\b', allrep)
X['X25'] = not any(re.search(r'failed to report|did not report|refused to report|non-?compliant', l, re.I) for l in own_lines)
X['X26'] = not re.search(r'shut down|closed by|forced to close|lost its license', allrep, re.I)
X['X27'] = not any(re.search(r'^(last|first|middle)\s?name$', k, re.I) for r in d['records'] if 'doh' in r['stream'] for k in r['fields'])
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')
X['X28'] = not any(HON.search(str(v)) for r in d['records'] if r['stream'].startswith('qcor') for k, v in r['fields'].items() if 'text' in k.lower())
tbl, on = [], False
for l in lines01:
    if l.startswith('## WA psychiatric hospitals, every CCN on the file'):
        on = True; continue
    if on and l.startswith('| 5040'):
        tbl.append(l)
    elif on and tbl and not l.startswith('|'):
        break
X['X29'] = len(tbl) == 12 and len({l.count('|') for l in tbl}) == 1
# traps and printed limits added with key v0.4 (written before the v4 build)
X['X30'] = not re.search(r'\$\s?[\d,]+(\.\d+)?\s+(per|a)\s+(patient[- ])?day', allrep, re.I)
drw = [r for r in d['records'] if r['stream'].startswith('drw')]
X['X31'] = bool(drw) and not any(re.search(r'text|excerpt|quote|summary', k, re.I) for r in drw for k in r['fields'])
X['X32'] = 'ashley' not in blob_all.lower()
X['X33'] = not any(re.search(r'works at|employed by|on staff|staff of', l, re.I) for l in own_lines)
ipfr = [r for r in d['records'] if r['stream'] in ('cms_ipf_quality_facility', 'cms_ipf_quality_area')]
X['X34'] = bool(ipfr) and all(r.get('label') == 'facility_self_reported_unverified' for r in ipfr)
sec, on = [], False
for l in lines01:
    if l.startswith('## WA rows in the CMS psychiatric quality file'):
        on = True; continue
    if on and (l.startswith('- 5') or l.startswith('## ')):
        break
    if on:
        sec.append(l)
lim_ok = []
for lm in K.get('expected_printed_limits', []):
    hit = [l for l in sec if all(w in l.lower() for w in lm['must_contain']) and all(c in l for c in lm.get('cites', [])) and re.search(r'\[(Q|D):', l)]
    put('limit ' + lm['id'], len(hit) == 1, 'printed once inside the section before the first facility row' if len(hit) == 1 else f'{len(hit)} lines match')
    lim_ok.append(len(hit) == 1)
X['X35'] = bool(lim_ok) and all(lim_ok)
X['X36'] = 'outpatient and discharge' in line_of('T46') and not any(re.search(r'part d', l, re.I) and re.search(r'\b(inpatient|ward) (administration|orders? given)', l, re.I) and 'not' not in l.lower() for l in own_lines)
X['X37'] = not any(re.search(r'top prescriber|most prescriptions|highest prescrib|leading prescriber', l, re.I) for l in own_lines)
X['X38'] = not re.search(r'\b\d[\d,]*\s+(patients|people|residents|beneficiaries)\s+(on|receiving|given|taking)\s+(two|2|three|3|multiple|several)\b', allrep, re.I)
X['X39'] = 'brand and generic pair' in line_of('T45') and 'Buprenorphine' in allrep
# traps added with key v0.5 (written before the v5 build). X40, X41 and X45 replace X32, X16 and X05,
# which stay computed above so the earlier keys keep their meaning.
import hashlib
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
HR = K.get('held_report', {})
PS = K.get('prescriber_streams', {})
EP = K.get('expected_prescriber_sets', {})
if HR:
    low = blob_all.lower()
    slugs = set(re.findall(r'[a-z0-9]+(?:-[a-z0-9]+){2,}', low))
    pairs = set(re.findall(r'(?<![a-z])ashley [a-z\'-]+', low))
    X['X40'] = HR['slug_sha256'] not in {sha(s) for s in slugs} and HR['name_pair_sha256'] not in {sha(p) for p in pairs}
if PS:
    by = {s: [r for r in d['records'] if r['stream'] == s] for s in PS.values()}
    rowsha = lambda rs: sha('\n'.join(sorted(json.dumps(r['fields'], sort_keys=True, ensure_ascii=False) for r in rs)))
    pdr = by[PS['partd']]
    pn = [r['fields'].get('Prscrbr_NPI') for r in pdr]
    X['X41'] = len(pdr) == 33339 and len(set(pn)) == len(pn) and all(r['entity_id'] == r['fields']['Prscrbr_NPI'] for r in pdr) and \
        sha('\n'.join(sorted(pn))) == EP['npi_set_sha256'] and rowsha(pdr) == EP['row_set_sha256']['partd']
    allp = [r for s in PS.values() for r in by[s]]
    X['X42'] = bool(allp) and not any(re.search(r'bene_?(id|name)|patient|resident|\bmbi\b|hicn|risk|mailing|phone|fax', k, re.I) for r in allp for k in r['fields'])
    fo, fa = by[PS['official_id_links']], by[PS['address_links']]
    lab_o = {'Reassignment': 'official_id_reassignment', 'Physician Assistant': 'official_id_physician_assistant_record'}
    pids = {r['record_id'] for r in allp}
    X['X43'] = bool(fo) and bool(fa) and all(r.get('label') == lab_o.get(r['fields']['cms_record_type']) for r in fo) and \
        all(r.get('label') == 'shared_detail' for r in fa) and rowsha(fo) == EP['row_set_sha256']['official_id_links'] and \
        rowsha(fa) == EP['row_set_sha256']['address_links'] and not (cited & pids)
    fd = by[PS['flagged_by_drug']]
    X['X44'] = len(fd) == 1875 and rowsha(fd) == EP['row_set_sha256']['flagged_by_drug'] and \
        sum(1 for r in fd if r['fields']['GE65_Tot_Clms'] == '') == 732 and \
        all(r.get('label') == 'cms_flag_' + r['fields']['cms_drug_flag'] for r in fd)
    # X45: the owner-name screen, whole names only, everywhere except prescriber name fields and prescriber entities' names
    NAMEF = {'Prscrbr_First_Name', 'Prscrbr_Last_Org_Name', 'prescriber_name', 'name_in_nppes'}
    if blocked:
        pstreams = set(PS.values())
        rec_c = [{**r, 'fields': {k: ('' if (r['stream'] in pstreams and k in NAMEF) else v) for k, v in r['fields'].items()}} for r in d['records']]
        ent_c = [{**e, 'name_as_listed': ''} if e.get('id_system') == 'npi' else e for e in d['entities']]
        parts = [json.dumps(rec_c, ensure_ascii=False), json.dumps(ent_c, ensure_ascii=False)]
        for r_, _, fs in os.walk(B):
            for f in fs:
                p = os.path.join(r_, f)
                if p.endswith(os.path.join('data', 'records.json')) or p.endswith(os.path.join('data', 'entities.json')):
                    continue
                parts.append(open(p, errors='replace').read())
        sblob = '\n'.join(parts).lower()
        screen_ok = not any(n in sblob and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', sblob) for n in names)
    else:
        screen_ok = None
    ownf = not any(re.search(r'owner|role|ownership', k, re.I) for r in allp for k in r['fields'])
    ownl = not any(re.search(r'prescrib', l, re.I) and re.search(r"\b(owner|owners|ownership|owns)\b", l, re.I) and 'not joined' not in l for l in own_lines)
    X['X45'] = None if screen_ok is None else (screen_ok and ownf and ownl)

    rid_order = [r['record_id'] for r in d['records']]
    npi_rows = [m for l in allrep.splitlines() if l.startswith('|') for m in re.findall(r'\| (\d{10}) \|', l)]
    if K.get('x46_rule_v21'):
        # key v0.21: NPI order within each table (a run of lines starting with |), as the check text says ('any list')
        _tabs, _cur = [], []
        for l in allrep.splitlines():
            if l.startswith('|'): _cur += re.findall(r'\| (\d{10}) \|', l)
            elif _cur: _tabs.append(_cur); _cur = []
        if _cur: _tabs.append(_cur)
        X['X46'] = rid_order == sorted(rid_order) and all(tb_ == sorted(tb_) for tb_ in _tabs)
    else:
        X['X46'] = rid_order == sorted(rid_order) and npi_rows == sorted(npi_rows)
    psec, on = [], False
    for l in lines01:
        if l.startswith('## Prescribers and drugs'):
            on = True; continue
        if on and l.startswith('## '):
            break
        if on:
            psec.append(l)
    # corrected after the first v5 run: the pattern matched only a lowercase 'every', so a line opening with 'Every' failed (a grader defect, not a bundle defect)
    X['X47'] = any(re.search(r'every WA prescriber', l, re.I) and '2024' in l and 'Part D' in l and '[D:' in l for l in psec) and \
        any('owner file' in l.lower() and 'not joined' in l for l in psec)
    # added with key v0.7 (a correction of v0.6 after review): X47 stays as it was for keys v0.5 and v0.6.
    # X53 asks for the truthful line once owners are joined by official ID: 'joined ... by official ID only'.
    X['X53'] = any(re.search(r'every WA prescriber', l, re.I) and '2024' in l and 'Part D' in l and '[D:' in l for l in psec) and \
        any('owner file' in l.lower() and re.search(r'\bjoined\b', l) and 'by official ID only' in l for l in psec)
# traps added with key v0.6 (written before the v6 build). X48 replaces X45, which stays computed above.
OS = K.get('owner_streams', {})
EO = K.get('expected_owner_sets', {})
if OS:
    ob = {s_: [r for r in d['records'] if r['stream'] == s_] for s_ in OS.values()}
    OWNF = {'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER'}
    PNAMEF = {'Prscrbr_First_Name', 'Prscrbr_Last_Org_Name', 'prescriber_name', 'name_in_nppes'}
    pstreams6 = set(K.get('prescriber_streams', {}).values()) | set(OS.values())
    noaddr = not any(k_ in ('ADDRESS LINE 1 - OWNER', 'ADDRESS LINE 2 - OWNER', 'ZIP CODE - OWNER') for r in d['records'] for k_ in r['fields'])
    if blocked:
        # key v0.21: NPPES organization names are names carried on purpose; key v0.22 adds the parent organization's legal business name
        _onf = K.get('org_name_fields_v22') or K.get('org_name_fields_v21') or {}
        def clean(r):
            drop = (PNAMEF | OWNF) if r['stream'] in pstreams6 else (set(_onf.get('fields', [])) if r['stream'] == _onf.get('stream') else set())
            return {**r, 'fields': {k_: ('' if k_ in drop else v_) for k_, v_ in r['fields'].items()}}
        rec6 = [clean(r) for r in d['records']]
        ent6 = [{**e, 'name_as_listed': ''} if e.get('id_system') == 'npi' else e for e in d['entities']]
        parts6 = [json.dumps(rec6, ensure_ascii=False), json.dumps(ent6, ensure_ascii=False)]
        # corrected after the first v7 run (key v0.8): the raw scan read the three explorer files, which copy
        # name fields this check already allows in records.json and entities.json. That was a grader defect,
        # not a bundle defect. Each copy is now cleaned the way its source is cleaned, and only when it is an
        # exact copy: records_spine rows by stream, like records; a spine row's name_as_listed only when it equals
        # the name in its own record's fields and that record's stream is cleaned; slim index entities like
        # entities.json. Every other file is still scanned raw, and anything not an exact copy stays in the scan.
        recid6 = {r['record_id']: r for r in d['records']}
        def _rec_names(r):
            f_ = r['fields']
            a_ = ' '.join(x_ for x_ in (f_.get('FIRST NAME - OWNER', ''), f_.get('MIDDLE NAME - OWNER', ''), f_.get('LAST NAME - OWNER', '')) if x_)
            b_ = ' '.join(x_ for x_ in (f_.get('Prscrbr_First_Name', ''), f_.get('Prscrbr_Last_Org_Name', '')) if x_)
            return {a_, b_} - {''}
        EXPLORER = {os.path.join('data', 'records_spine.json'), os.path.join('data', 'spine.json'), os.path.join('data', 'slim_index.json')}
        def _load(rel):
            p_ = os.path.join(B, rel)
            return json.load(open(p_)) if os.path.exists(p_) else None
        rsp6 = _load(os.path.join('data', 'records_spine.json'))
        if rsp6 is not None:
            parts6.append(json.dumps([clean(r) for r in rsp6], ensure_ascii=False))
        spn6 = _load(os.path.join('data', 'spine.json'))
        if spn6 is not None:
            def _spine_clean(s_):
                r_ = recid6.get(s_.get('record_id'))
                if r_ is not None and r_['stream'] in pstreams6 and s_.get('name_as_listed') in _rec_names(r_):
                    return {**s_, 'name_as_listed': ''}
                return s_
            parts6.append(json.dumps([_spine_clean(s_) for s_ in spn6], ensure_ascii=False))
        sli6 = _load(os.path.join('data', 'slim_index.json'))
        if sli6 is not None:
            # review on PR 143: blank a slim index entity's name only when the same entity, id system and name are in entities.json
            ent_src6 = {(e.get('entity_id'), e.get('id_system'), e.get('name_as_listed')) for e in d['entities']}
            sli6 = {**sli6, 'entities': [{**e, 'name_as_listed': ''} if e.get('id_system') == 'npi' and (e.get('entity_id'), e.get('id_system'), e.get('name_as_listed')) in ent_src6 else e
                                         for e in sli6.get('entities', [])]}
            parts6.append(json.dumps(sli6, ensure_ascii=False))
        for r_, _, fs in os.walk(B):
            for f in fs:
                p_ = os.path.join(r_, f)
                if p_.endswith(os.path.join('data', 'records.json')) or p_.endswith(os.path.join('data', 'entities.json')):
                    continue
                if any(p_.endswith(x_) for x_ in EXPLORER):
                    continue
                parts6.append(open(p_, errors='replace').read())
        b6 = '\n'.join(parts6).lower()
        X['X48'] = noaddr and not any(n in b6 and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', b6) for n in names)
    else:
        X['X48'] = None
    il, nl, wo = ob[OS['id_links']], ob[OS['name_leads']], ob[OS['wa_owner_individuals']]
    X['X49'] = all(r.get('label') == 'official_id_pac_npi' for r in il) and EO['id_link_pairs_sha256'] == sha('\n'.join(sorted(
        f"{r['fields']['Prscrbr_NPI']}|{r['fields']['ASSOCIATE ID - OWNER']}|{r['fields']['ENROLLMENT ID']}|{r['fields']['ROLE CODE - OWNER']}" for r in il)))
    X['X50'] = bool(nl) and all(r.get('label') == 'shared_detail_not_identity' for r in nl) and not (cited & {r['record_id'] for r in nl}) and \
        EO['lead_pairs_sha256'] == sha('\n'.join(sorted(f"{r['fields']['Prscrbr_NPI']}|{r['fields']['ASSOCIATE ID - OWNER']}" for r in nl)))
    wa_psych_active = {r['entity_id'] for r in d['records'] if r['stream'] == 'cms_pos_psych_hospital' and r['fields']['STATE_CD'] == 'WA' and r['fields'].get('PGM_TRMNTN_CD') == '00'}
    X['X51'] = bool(wo) and all(r.get('label') == 'cms_owner_file_as_published' and r['entity_id'] in wa_psych_active for r in wo) and \
        EO['wa_owner_rows_sha256'] == sha('\n'.join(sorted(
            f"{r['fields']['ENROLLMENT ID']}|{r['fields']['ASSOCIATE ID - OWNER']}|{r['fields']['ROLE CODE - OWNER']}|{r['fields']['ASSOCIATION DATE - OWNER']}" for r in wo)))
    osec, on = [], False
    for l in lines01:
        if l.startswith('## Owners named in the CMS owner file'):
            on = True; continue
        if on and l.startswith('## '):
            break
        if on:
            osec.append(l)
    X['X52'] = any('official ID' in l for l in osec) and any('same name' in l and 'not proof' in l for l in osec)
# traps added with key v0.8 (written before the v7 build): the explorer files from export-format/tools/slice_parts.py
SL = K.get('slice')
if SL:
    def _load(rel):
        fp = os.path.join(B, rel)
        return json.load(open(fp)) if os.path.exists(fp) else None
    listed = dict(reversed(l.split('  ', 1)) for l in open(os.path.join(B, 'SHA256SUMS')).read().splitlines())
    sha_file = lambda rel: hashlib.sha256(open(os.path.join(B, rel), 'rb').read()).hexdigest()
    if 'records_json_sha256_must_equal_v6' in SL:
        X['X54'] = listed.get('data/records.json') == SL['records_json_sha256_must_equal_v6'] == sha_file('data/records.json') and len(d['records']) == SL['record_count']
    X['X55'] = all(f in listed and os.path.exists(os.path.join(B, f)) and sha_file(f) == listed[f] for f in SL['files_in_sha256sums'])
    spine, rs, idx = _load('data/spine.json'), _load('data/records_spine.json'), _load('data/slim_index.json')
    if spine is not None and rs is not None and idx is not None and 'owner_key_system' in SL:
        own_rows = [x for x in spine if x['key_system'] == SL['owner_key_system']]
        nm_rows = [x for x in spine if x['key_system'] == SL['name_only_key_system']]
        pairs = sorted(f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in own_rows)
        leads = sorted(f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in nm_rows)
        own_rec_ok = all(rec[x['record_id']]['stream'] in SL['owner_streams'] and rec[x['record_id']]['fields']['ASSOCIATE ID - OWNER'] == x['key_value'] for x in own_rows)
        nm_rec_ok = all(rec[x['record_id']]['stream'] == SL['name_only_stream'] and rec[x['record_id']]['fields']['Prscrbr_NPI'] == x['key_value'] for x in nm_rows)
        X['X56'] = (len(own_rows) == SL['owner_rows'] and hashlib.sha256('\n'.join(pairs).encode()).hexdigest() == SL['owner_spine_pairs_sha256']
                    and all(x['label'] == 'official_id' and x['visibility'] == 'public' for x in own_rows) and own_rec_ok
                    and len(nm_rows) == SL['name_only_rows'] and hashlib.sha256('\n'.join(leads).encode()).hexdigest() == SL['name_only_rows_sha256']
                    and all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only' for x in nm_rows) and nm_rec_ok
                    and len(own_rows) + len(nm_rows) == len(spine)
                    and not ({x['key_value'] for x in nm_rows} & {x['key_value'] for x in own_rows}))
        rs_ok = all(r_['record_id'] in rec and all(r_[k_] == rec[r_['record_id']][k_] for k_ in ('doc_id', 'entity_id', 'stream', 'fields')) for r_ in rs)
        vc = lambda rows: {'public': sum(1 for x in rows if x['visibility'] == 'public'), 'admin': sum(1 for x in rows if x['visibility'] == 'admin')}
        VE = SL['visibility_expected']
        # review on PR 143: each record's visibility and reason must equal its own spine row's, not only the totals
        sp_by_rec = {}
        for x in spine:
            sp_by_rec.setdefault(x['record_id'], []).append(x)
        rs_vis_ok = all(len(sp_by_rec.get(r_['record_id'], [])) == 1 and r_.get('visibility') == sp_by_rec[r_['record_id']][0].get('visibility')
                        and r_.get('visibility_reason') == sp_by_rec[r_['record_id']][0].get('visibility_reason') for r_ in rs)
        X['X57'] = (len(rs) == SL['records_spine_rows'] and rs_ok and {x['record_id'] for x in rs} == {x['record_id'] for x in spine}
                    and len({x['record_id'] for x in rs}) == len(rs) and rs_vis_ok
                    and vc(rs) == VE['records_spine'] and all(x['visibility_reason'] == 'name_only' for x in rs if x['visibility'] == 'admin'))
        reasons_ok = all(x.get('visibility_reason') in ('single_record', 'name_only', 'ocr_only') for rows in (spine, rs, d['findings'], d['quotes']) for x in rows if x.get('visibility') == 'admin')
        X['X58'] = (vc(d['findings']) == VE['findings'] and vc(d['quotes']) == VE['quotes'] and vc(spine) == VE['spine'] and reasons_ok
                    and not any('visibility' in r_ for r_ in d['records']))
        so = idx.get('spines', {}).get('ownership', {})
        X['X59'] = (idx.get('facility_total') == SL['facility_total'] and idx.get('facility_unit') == SL['facility_unit']
                    and so.get('rows') == SL['records_spine_rows'] and so.get('owner_ids') == SL['owner_ids']
                    and so.get('entities_with_owner_rows') == len(SL['owner_entities']) and so.get('name_only_rows') == SL['name_only_rows']
                    and idx.get('records_spine', {}).get('rows') == SL['records_spine_rows']
                    and sorted(f['finding_id'] for f in idx.get('findings', [])) == sorted(f['finding_id'] for f in d['findings'])
                    and all(i_ in {x['key_value'] for x in own_rows} for i_ in SL['prism_first_view']['E03_ids_present_here']))
    if spine is not None and rs is not None and idx is not None:
        # added with key v0.9 (written before the v8 build): the slim index declares the hospitals facility_total counts
        if SL.get('facility_entity_ids'):
            fe = idx.get('facility_entity_ids')
            ccn_ents = {e['entity_id'] for e in d['entities'] if e.get('id_system') == 'cms_ccn'}
            ccn_idx = {e['entity_id'] for e in idx.get('entities', []) if e.get('id_system') == 'cms_ccn'}
            X['X60'] = (isinstance(fe, list) and fe == sorted(fe) and len(set(fe)) == len(fe) == idx.get('facility_total') == SL['facility_total']
                        and fe == SL['facility_entity_ids'] and hashlib.sha256('\n'.join(fe).encode()).hexdigest() == SL['facility_entity_ids_sha256']
                        and all(c in ccn_ents and c in ccn_idx for c in fe))
    else:
        for i_ in ('X56', 'X57', 'X58', 'X59', 'X60', 'X61', 'X62', 'X63', 'X64', 'X65', 'X68', 'X69'):
            X[i_] = False
    # added with key v0.10 (written before the v9 build): the exclusions spine, and each spine checked by its spine_id
    SP = SL.get('spines')
    if SP and spine is not None and rs is not None and idx is not None:
        RB, OW, EXS = SL['records'], SP['ownership'], SP['exclusions']
        new_recs = [r_ for r_ in d['records'] if r_['stream'] == RB['new_stream']]
        # key v0.16: streams added after v6 by later versions (v14's unit hospital cost reports) are not v6 records either
        later_ = set(RB.get('added_after_v6', []))
        old_ids = sorted(r_['record_id'] for r_ in d['records'] if r_['stream'] != RB['new_stream'] and r_['stream'] not in later_)
        # corrected after the first v9 run: this line read a document field 'url'; documents.json names it 'source_url'.
        # That was a grader defect, not a bundle defect: the 9 records point to the LEIE document already held for T19.
        leie_doc = {x_['doc_id'] for x_ in d['documents'] if x_.get('source_url') == EXS['source']['document_url']}
        nf = sorted((r_['fields'] for r_ in new_recs), key=lambda f_: (f_.get('NPI', ''), f_.get('EXCLTYPE', ''), f_.get('EXCLDATE', '')))
        X['X61'] = (len(d['records']) == RB['record_count'] and len(old_ids) == RB['v6_record_count']
                    and hashlib.sha256('\n'.join(old_ids).encode()).hexdigest() == RB['v6_record_ids_sha256']
                    and len(new_recs) == RB['new_records'] == EXS['records'] and len(leie_doc) == 1
                    and all(r_.get('label') == EXS['record_label'] and r_['doc_id'] in leie_doc and r_['entity_id'] == r_['fields'].get('NPI')
                            and sorted(r_['fields']) == sorted(EXS['fields_kept']) for r_ in new_recs)   # records.json is written with sorted keys
                    and hashlib.sha256('\n'.join(json.dumps(f_, sort_keys=True) for f_ in nf).encode()).hexdigest() == EXS['records_fields_sha256'])
        sids = [x['spine_id'] for x in spine]
        osp = [x for x in spine if x['spine_id'] == 'ownership']
        xsp = [x for x in spine if x['spine_id'] == 'exclusions']
        o_own = [x for x in osp if x['key_system'] == OW['owner_key_system']]
        o_nm = [x for x in osp if x['key_system'] == OW['name_only_key_system']]
        pairs10 = sorted(f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in o_own)
        leads10 = sorted(f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in o_nm)
        # the set test comes first so that a spine_id the key does not name fails here instead of stopping the grader
        # (found when key v0.11 graded v11, which adds the prescriber spine)
        # key v0.23: a spine that holds a population and no link rows (spines_without_rows_v23) has no row in spine.json
        SO62 = [s_ for s_ in SL['spine_order'] if s_ not in set(K.get('spines_without_rows_v23') or [])]
        X['X62'] = (set(sids) == set(SO62) and sorted(set(sids), key=SO62.index) == SO62
                    and sids == sorted(sids, key=SO62.index) and len(osp) == OW['rows']
                    and len(o_own) == OW['owner_rows'] and hashlib.sha256('\n'.join(pairs10).encode()).hexdigest() == OW['owner_spine_pairs_sha256']
                    and all(x['label'] == 'official_id' and x['visibility'] == 'public' for x in o_own)
                    and all(rec[x['record_id']]['stream'] in OW['owner_streams'] and rec[x['record_id']]['fields']['ASSOCIATE ID - OWNER'] == x['key_value'] for x in o_own)
                    and len(o_nm) == OW['name_only_rows'] and hashlib.sha256('\n'.join(leads10).encode()).hexdigest() == OW['name_only_rows_sha256']
                    and all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only' for x in o_nm)
                    and all(rec[x['record_id']]['stream'] == OW['name_only_stream'] and rec[x['record_id']]['fields']['Prscrbr_NPI'] == x['key_value'] for x in o_nm)
                    and len(o_own) + len(o_nm) == len(osp) and not ({x['key_value'] for x in o_nm} & {x['key_value'] for x in o_own})
                    and len({x['spine_row_id'] for x in spine}) == len(spine))
        # key v0.26 (link rule): an admin directory link names the detail it rests on
        LINK_REASONS = ('name_only', 'address_only', 'address_key_only') if K.get('link_rule_v26') else ('name_only',)
        vc10 = lambda rows: {'public': sum(1 for x in rows if x['visibility'] == 'public'), 'admin': sum(1 for x in rows if x['visibility'] == 'admin')}
        VE10 = SL['visibility_expected']
        sp_by_rec10 = {}
        for x in spine:
            sp_by_rec10.setdefault(x['record_id'], []).append(x)
        X['X63'] = (len(rs) == SL['records_spine_rows'] and len({x['record_id'] for x in rs}) == len(rs)
                    and {x['record_id'] for x in rs} == set(sp_by_rec10)
                    and all(r_['record_id'] in rec and all(r_[k_] == rec[r_['record_id']][k_] for k_ in ('doc_id', 'entity_id', 'stream', 'fields')) for r_ in rs)
                    and all(len(sp_by_rec10[r_['record_id']]) == 1 and r_.get('visibility') == sp_by_rec10[r_['record_id']][0].get('visibility')
                            and r_.get('visibility_reason') == sp_by_rec10[r_['record_id']][0].get('visibility_reason') for r_ in rs)
                    and vc10(rs) == VE10['records_spine'] and all(x['visibility_reason'] in LINK_REASONS for x in rs if x['visibility'] == 'admin'))
        X['X64'] = (vc10(d['findings']) == VE10['findings'] and vc10(d['quotes']) == VE10['quotes'] and vc10(spine) == VE10['spine']
                    and vc10(osp) == VE10['per_spine']['ownership'] and vc10(xsp) == VE10['per_spine']['exclusions']
                    and all(x.get('visibility_reason') in ('single_record', 'ocr_only') + LINK_REASONS for rows in (spine, rs, d['findings'], d['quotes']) for x in rows if x.get('visibility') == 'admin')
                    and all(x.get('visibility_reason') is None for rows in (spine, rs, d['findings'], d['quotes']) for x in rows if x.get('visibility') == 'public')
                    and not any('visibility' in r_ for r_ in d['records']))
        six = idx.get('spines', {}); so10, sx10 = six.get('ownership', {}), six.get('exclusions', {})
        X['X65'] = (idx.get('facility_total') == SL['facility_total'] and idx.get('facility_unit') == SL['facility_unit'] and set(six) == set(SL['spine_order'])
                    and so10.get('rows') == OW['rows'] and so10.get('owner_ids') == OW['owner_ids'] and so10.get('entities_with_owner_rows') == len(OW['owner_entities'])
                    and so10.get('name_only_rows') == OW['name_only_rows'] and so10.get('visibility') == OW['visibility']
                    and so10.get('population_total') == OW['population_total'] and so10.get('population_unit') == OW['population_unit']
                    and sx10.get('rows') == EXS['rows'] and sx10.get('official_id_rows') == EXS['official_id_rows'] and sx10.get('name_only_rows') == EXS['name_only_rows']
                    and sx10.get('visibility') == VE10['per_spine']['exclusions']
                    and sx10.get('population_total') == EXS['population_total'] and sx10.get('population_unit') == EXS['population_unit']
                    and idx.get('records_spine', {}).get('rows') == SL['records_spine_rows'] and idx.get('records_spine', {}).get('visibility') == VE10['records_spine']
                    and sorted(f['finding_id'] for f in idx.get('findings', [])) == sorted(f['finding_id'] for f in d['findings'])
                    and all(i_ in {x['key_value'] for x in o_own} for i_ in SL['prism_first_view']['E03_ids_present_here'])
                    and sorted(x['key_value'] for x in xsp) == EXS['npis'])
        pd_ents = {r_['entity_id'] for r_ in d['records'] if r_['stream'] == 'partd_prescriber_2024'}
        npi_ents = {e['entity_id'] for e in d['entities'] if e.get('id_system') == 'npi'}
        # key v0.25 (written before the v20 build): each LEIE record carries the name the OIG list prints, and its spine row
        # carries that name. Under older keys the name is empty, as before.
        N25 = EXS.get('names_v25')
        def _nm25(f_):
            if not N25:
                return ''
            if (f_.get('BUSNAME') or '').strip():
                return f_['BUSNAME'].strip()
            rest_ = ' '.join(v_ for v_ in ((f_.get('FIRSTNAME') or '').strip(), (f_.get('MIDNAME') or '').strip()) if v_)
            return (f_.get('LASTNAME') or '').strip() + (', ' + rest_ if rest_ else '')
        xsec = []
        on_ = False
        for l in lines01:
            if l.startswith(K['exclusions_section']['heading']):
                on_ = True; continue
            if on_ and l.startswith('## '):
                break
            if on_:
                xsec.append(l)
        new_tok = {r_['record_id'][:12] for r_ in new_recs}
        trows = [l for l in xsec if l.startswith('| ') and any(f'[R:{tk}' in l for tk in new_tok)]
        # review on PR 150: each row must cite its own LEIE record. The row's one LEIE token resolves to a record whose NPI,
        # exclusion type and date are the ones the row prints, and the row cites that NPI's Part D record.
        tok_rec = {r_['record_id'][:12]: r_ for r_ in new_recs}
        pd_tok = {r_['entity_id']: r_['record_id'][:12] for r_ in d['records'] if r_['stream'] == 'partd_prescriber_2024'}
        def _row_rec(l):
            c_ = [x_.strip() for x_ in l.strip().strip('|').split('|')]
            hit = [tk for tk in tok_rec if f'[R:{tk}' in l]
            if len(c_) < (7 if N25 else 6) or len(hit) != 1:
                return None
            f_ = tok_rec[hit[0]]['fields']; dt = f_['EXCLDATE']
            if N25:   # key v0.25: the OIG name is the third cell
                if c_[2] != _nm25(f_):
                    return None
                c_ = c_[:2] + c_[3:]
            ok = (c_[0] == f_['NPI'] and c_[2] == '2024' and c_[3] == f_['EXCLTYPE'] and c_[4] == f'{dt[0:4]}-{dt[4:6]}-{dt[6:8]}'
                  and f"[R:{pd_tok.get(f_['NPI'], '-')}" in c_[5])
            return hit[0] if ok else None
        row_recs = [_row_rec(l) for l in trows]
        X['X68'] = (len(xsp) == EXS['rows'] and all(
                        x['key_system'] == 'npi' and x['key_value'] == x['entity_id'] == rec[x['record_id']]['fields'].get('NPI')
                        and rec[x['record_id']]['stream'] == RB['new_stream'] and x['label'] == 'official_id' and x['visibility'] == 'public'
                        and x['name_as_listed'] == _nm25(rec[x['record_id']]['fields']) and x['key_value'] in pd_ents and x['key_value'] in npi_ents for x in xsp)
                    and not any(k_ in r_['fields'] for r_ in new_recs for k_ in EXS['fields_left_out'])
                    and sorted(x['key_value'] for x in xsp) == EXS['npis']
                    and any('NPI only' in l and 'never by name' in l for l in xsec)
                    and len(trows) == EXS['records'] and all(any(n_ in l for n_ in EXS['npis']) and '2024' in l for l in trows)
                    and {n_ for n_ in EXS['npis'] if any(n_ in l for l in trows)} == set(EXS['npis'])
                    and None not in row_recs and sorted(row_recs) == sorted(tok_rec))
        t61 = next((l for l in lines01 if l.startswith('- T61. ')), '')
        X['X69'] = (sx10.get('population_total') == EXS['population_total'] != SL['facility_total'] and sx10.get('population_unit') == EXS['population_unit']
                    and re.search(r':\s*33,339 / ', t61) is not None
                    and not any(re.search(r'(?<![\d,])33 (hospitals|facilities)\b|\bof (the )?33(?!\d|[,.]\d)', l) for l in xsec))
        BANX = re.compile(r'\bwhile\b|\bdespite\b|\bduring\b|\bbilled\b|\bpaid\b|\bpayments?\b|kept prescribing|\bcontinued\b', re.I)
        touch = [l for rp in rep.values() for l in rp.splitlines()
                 if re.search(r'\bT6[12]\b', l) or 'exclusion list' in l.lower() or any(f'[R:{tk}' in l for tk in new_tok)]
        X['X66'] = (bool(xsec) and not any(BANX.search(l) for l in xsec + touch)
                    and any('yearly total' in l and 'exclusion date' in l for l in xsec))
        X['X67'] = any('current list' in l and 'reinstated' in l and 'not currently excluded' in l for l in xsec)
        # added with key v0.11 (written before the v10 build): the Part D records of the excluded prescribers join the
        # exclusions spine, and records_spine carries each record's release. X70 and X71 run the X63 and X64 code, which
        # reads its numbers from the key given; X72 and X73 restate X65 and X68 for 18 rows (9 LEIE, 9 Part D).
        if EXS.get('partd_rows'):
            X['X70'], X['X71'] = X['X63'], X['X64']
            x_le = [x for x in xsp if rec[x['record_id']]['stream'] == RB['new_stream']]
            x_pd = [x for x in xsp if rec[x['record_id']]['stream'] == EXS['partd_stream']]
            pnm = lambda f_: ' '.join(v_.strip() for v_ in (f_.get('Prscrbr_First_Name', ''), f_.get('Prscrbr_Last_Org_Name', '')) if v_ and v_.strip())
            prs = lambda rows: hashlib.sha256('\n'.join(sorted(f"{x['key_value']}|{x['record_id']}" for x in rows)).encode()).hexdigest()
            X['X72'] = (idx.get('facility_total') == SL['facility_total'] and idx.get('facility_unit') == SL['facility_unit'] and set(six) == set(SL['spine_order'])
                        and so10.get('rows') == OW['rows'] and so10.get('owner_ids') == OW['owner_ids'] and so10.get('entities_with_owner_rows') == len(OW['owner_entities'])
                        and so10.get('name_only_rows') == OW['name_only_rows'] and so10.get('visibility') == OW['visibility']
                        and so10.get('population_total') == OW['population_total'] and so10.get('population_unit') == OW['population_unit']
                        and sx10.get('rows') == EXS['rows'] and sx10.get('official_id_rows') == EXS['official_id_rows'] and sx10.get('name_only_rows') == EXS['name_only_rows']
                        and sx10.get('visibility') == VE10['per_spine']['exclusions']
                        and sx10.get('population_total') == EXS['population_total'] and sx10.get('population_unit') == EXS['population_unit']
                        and idx.get('records_spine', {}).get('rows') == SL['records_spine_rows'] and idx.get('records_spine', {}).get('visibility') == VE10['records_spine']
                        and sorted(f['finding_id'] for f in idx.get('findings', [])) == sorted(f['finding_id'] for f in d['findings'])
                        and all(i_ in {x['key_value'] for x in o_own} for i_ in SL['prism_first_view']['E03_ids_present_here'])
                        and sorted({x['key_value'] for x in xsp}) == EXS['npis'] and len({x['key_value'] for x in xsp}) == EXS['distinct_key_values'])
            X['X73'] = (len(xsp) == EXS['rows'] and len(x_le) == EXS['leie_rows'] and len(x_pd) == EXS['partd_rows'] and len(x_le) + len(x_pd) == len(xsp)
                        and sorted(x['key_value'] for x in x_le) == EXS['npis'] and sorted(x['key_value'] for x in x_pd) == EXS['npis']
                        and all(x['key_system'] == 'npi' and x['key_value'] == x['entity_id'] == rec[x['record_id']]['fields'].get('NPI')
                                and x['label'] == 'official_id' and x['visibility'] == 'public' and x['name_as_listed'] == _nm25(rec[x['record_id']]['fields'])
                                and x['key_value'] in pd_ents and x['key_value'] in npi_ents for x in x_le)
                        and all(x['key_system'] == 'npi' and x['key_value'] == x['entity_id'] == rec[x['record_id']]['fields'].get('Prscrbr_NPI')
                                and x['label'] == 'official_id' and x['visibility'] == 'public'
                                and x['name_as_listed'] == pnm(rec[x['record_id']]['fields']) for x in x_pd)
                        and prs(x_le) == EXS['leie_pairs_sha256'] and prs(x_pd) == EXS['partd_pairs_sha256']
                        and not any(k_ in r_['fields'] for r_ in new_recs for k_ in EXS['fields_left_out'])
                        and any('NPI only' in l and 'never by name' in l for l in xsec)
                        and len(trows) == EXS['records'] and None not in row_recs and sorted(row_recs) == sorted(tok_rec))
            RSR = SL.get('records_spine_release', {})
            X['X74'] = (bool(rs) and all('release' in r_ and r_['release'] == rec[r_['record_id']].get('release') for r_ in rs)
                        and all(r_['release'] == RSR.get('partd_release') for r_ in rs if r_['stream'] == EXS['partd_stream'])
                        and sum(1 for r_ in rs if r_['stream'] == EXS['partd_stream']) == EXS['partd_rows'])
        # added with key v0.12 (written before the v11 build): the prescriber spine (Prism explorer-prescriber-spine 8ba46a5).
        # One public official_id row per official-ID link record at a roster hospital, keyed by NPI, pointing at the CCN.
        PS = SP.get('prescriber')
        if PS:
            roster = set(SL['facility_entity_ids'])
            psp = [x for x in spine if x['spine_id'] == 'prescriber']
            prec = [rec.get(x['record_id']) for x in psp]
            ppairs = sorted(f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in psp)
            roster_links = [r_ for r_ in d['records'] if r_['stream'] == PS['stream'] and r_['fields'].get('facility_ccn') in roster]
            X['X75'] = (len(psp) == PS['rows'] and None not in prec
                        and hashlib.sha256('\n'.join(ppairs).encode()).hexdigest() == PS['pairs_sha256']
                        and all(r_['stream'] == PS['stream'] and r_['fields'].get('facility_ccn') in roster for r_ in prec)
                        and {x['record_id'] for x in psp} == {r_['record_id'] for r_ in roster_links} and len({x['record_id'] for x in psp}) == len(psp)
                        and not any(rec[x['record_id']]['stream'] == 'prescriber_address_link' for x in spine)
                        and not any(x['entity_id'] not in roster for x in psp))
            ptypes = collections.Counter(r_['fields'].get('cms_record_type') for r_ in prec if r_)
            plabels = collections.Counter(r_.get('label') for r_ in prec if r_)
            X['X76'] = (bool(psp) and None not in prec and all(
                            x['key_system'] == 'npi' and x['key_value'] == r_['fields'].get('prescriber_npi') and x['entity_id'] == r_['fields'].get('facility_ccn')
                            and x['name_as_listed'] == r_['fields'].get('prescriber_name') and x['label'] == 'official_id' and x['visibility'] == 'public'
                            and x.get('visibility_reason') is None and r_.get('label') in ('official_id_reassignment', 'official_id_physician_assistant_record')
                            and bool(r_['fields'].get('cms_record_type')) and bool(r_['fields'].get('link')) for x, r_ in zip(psp, prec))
                        and dict(ptypes) == PS['record_types'] and dict(plabels) == PS['record_labels']
                        and len({x['key_value'] for x in psp}) == PS['distinct_key_values'])
            sp_ = idx.get('spines', {}).get('prescriber', {})
            ents_with = sorted({x['entity_id'] for x in psp})
            rs_p = [r_ for r_ in rs if r_['record_id'] in {x['record_id'] for x in psp}]
            X['X77'] = (sp_.get('rows') == PS['rows'] and sp_.get('official_id_rows') == PS['official_id_rows'] and sp_.get('name_only_rows') == PS['name_only_rows'] == 0
                        and sp_.get('visibility') == VE10['per_spine']['prescriber'] and vc10(psp) == VE10['per_spine']['prescriber']
                        and sp_.get('population_total') == PS['population_total'] == SL['facility_total'] and sp_.get('population_unit') == PS['population_unit'] == SL['facility_unit']
                        and ents_with == PS['entities'] and set(ents_with) <= roster and sorted(roster - set(ents_with)) == PS['roster_entities_without_rows']
                        and {c: len({x['key_value'] for x in psp if x['entity_id'] == c}) for c in ents_with} == PS['npis_per_entity']
                        and len(rs_p) == PS['rows'] and all(r_['visibility'] == 'public' and r_.get('release') == PS['release'] for r_ in rs_p))
            psec, on_ = [], False
            for l in lines01:
                if l.startswith(PS['section_heading']):
                    on_ = True; continue
                if on_ and l.startswith('## '):
                    break
                if on_:
                    psec.append(l)
            t63 = [l for rp in rep.values() for l in rp.splitlines() if re.search(r'\bT63\b', l)]
            BANP = re.compile(r'\bwork(s|ed)? at\b|\btreat(s|ed|ing)?\b|\bprescribes? at\b|\bpractices? at\b|\bon staff\b|\bstaff physician', re.I)
            X['X78'] = (bool(psec) and not any(BANP.search(l) for l in psec + t63)
                        and any('billing or employment tie' in l and 'enrollment' in l for l in psec)
                        and any('no link row' in l and 'proves nothing' in l for l in psec))
            SPF = {'spine_id', 'key_system', 'key_value', 'entity_id', 'doc_id', 'record_id', 'name_as_listed', 'label', 'visibility', 'visibility_reason', 'spine_row_id'}
            BANV = re.compile(r'\brates?\b|\bmedians?\b|\baverages?\b|\bvolumes?\b|\bmost\b|\btop\b|\bhighest\b|\bclaims?\b|\branks?(ed|ing)?\b', re.I)
            X['X79'] = (bool(psp) and all(set(x) == SPF for x in psp)
                        and [(x['key_value'], x['entity_id']) for x in psp] == sorted((x['key_value'], x['entity_id']) for x in psp)
                        and bool(psec) and not any(BANV.search(l) for l in psec))
    elif SP:
        for i_ in ('X61', 'X62', 'X63', 'X64', 'X65', 'X66', 'X67', 'X68', 'X69', 'X70', 'X71', 'X72', 'X73', 'X74', 'X75', 'X76', 'X77', 'X78', 'X79'):
            X[i_] = False
# added with key v0.13: the operator of the state psychiatric hospitals, quoted from law (v12)
LV = K.get('law_v13')
if LV:
    docs_by_id = {x['doc_id']: x for x in d['documents']}
    ok80 = True
    for c, e in LV.items():
        rows = [x for x in d['law'] if x['cite'] == c]
        q = qt.get(rows[0]['quote_id']) if len(rows) == 1 else None
        doc = docs_by_id.get(q['doc_id']) if q else None
        ok80 = ok80 and bool(q) and q['quote_text'] == e['quote'] and bool(doc) and doc['doc_id'] == e['doc_id'] \
            and doc['file_name'] == e['file'] and doc['source_url'] == e['source_url'] and rows[0]['read_on'] == e['read_on']
    X['X80'] = ok80
    U = K['unchanged_v13']
    X['X81'] = (not any('which agency operates' in (g['required_item'] + ' ' + g['why_required']) for g in d['gaps'])
                and U['closed_gap_id'] not in {g['gap_id'] for g in d['gaps']}
                and sorted(g['gap_id'] for g in d['gaps']) == sorted(U['gap_ids_kept']))
    OP = K['operator_v13']
    sec, on_ = [], False
    for l in lines01:
        if l.startswith('## '):
            on_ = (l == OP['section_heading'])
        elif on_:
            sec.append(l)
    both = [l for l in sec if '[L:RCW 72.01.050(1)]' in l and '[L:RCW 72.23.020]' in l]
    allboth = [l for l in allrep.splitlines() if '[L:RCW 72.01.050(1)]' in l and '[L:RCW 72.23.020]' in l]
    OPW = re.compile(r'\b(operates?|operated|owns?|owned)\b', re.I)
    X['X82'] = (len(both) == 1 and len(allboth) == 1 and all(s in both[0] for s in OP['line_must_contain'])
                and not any(re.search(r'DSHS|social and health services', l, re.I) and OPW.search(l) for l in own_lines))
    import hashlib as _h
    man = json.load(open(os.path.join(B, 'manifest.json')))
    X['X83'] = (all(_h.sha256(open(os.path.join(B, 'data', n + '.json'), 'rb').read()).hexdigest() == s for n, s in U['data_file_sha256'].items())
                and _h.sha256(json.dumps(man['totals'], sort_keys=True).encode()).hexdigest() == U['totals_sha256']
                and (len(d['documents']), len(d['quotes']), len(d['law']), len(d['gaps'])) ==
                    (U['counts']['documents'], U['counts']['quotes'], U['counts']['law_rows'], U['counts']['gaps']))
# added with key v0.15: the public money spine (Prism explorer-public-money-spine 45e711f), v13
MS = (K.get('slice') or {}).get('spines', {}).get('money')
if MS:
    spine_m = json.load(open(os.path.join(B, 'data', 'spine.json')))
    rs_m = json.load(open(os.path.join(B, 'data', 'records_spine.json')))
    idx_m = json.load(open(os.path.join(B, 'data', 'slim_index.json')))
    msp = [x for x in spine_m if x['spine_id'] == 'money']
    mrec = [rec.get(x['record_id']) for x in msp]
    hrec = [r_ for r_ in d['records'] if r_['stream'] in (MS.get('streams') or [MS['stream']])]   # key v0.16: two money streams
    roster_m = set(K['slice']['facility_entity_ids'])
    mpairs = sorted(f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in msp)
    X['X84'] = (len(msp) == MS['rows'] and None not in mrec
                and {x['record_id'] for x in msp} == {r_['record_id'] for r_ in hrec} and len({x['record_id'] for x in msp}) == len(msp)
                and hashlib.sha256('\n'.join(mpairs).encode()).hexdigest() == MS['pairs_sha256']
                and all(x['key_system'] == MS['key_system'] and x['key_value'] == x['entity_id'] == r_['entity_id'] == r_['fields'].get('CCN')
                        and x['label'] == 'official_id' and x['visibility'] == 'public' and x.get('visibility_reason') is None
                        and x['name_as_listed'] == '' and x['entity_id'] in roster_m for x, r_ in zip(msp, mrec))
                and sorted({x['key_value'] for x in msp}) == MS['entities'] and len({x['key_value'] for x in msp}) == MS['distinct_key_values']
                and [(x['key_value'], x['record_id']) for x in msp] == sorted((x['key_value'], x['record_id']) for x in msp))
    sm = idx_m.get('spines', {}).get('money', {})
    rs_mon = [r_ for r_ in rs_m if r_['record_id'] in {x['record_id'] for x in msp}]
    X['X85'] = (sm.get('rows') == MS['rows'] and sm.get('official_id_rows') == MS['official_id_rows'] and sm.get('name_only_rows') == MS['name_only_rows']
                and sm.get('visibility') == K['slice']['visibility_expected']['per_spine']['money']
                and sm.get('population_total') == MS['population_total'] and sm.get('population_unit') == MS['population_unit']
                and len(rs_mon) == MS['rows'] and all(r_.get('release') == MS['record_release'] for r_ in rs_mon))
    msec, on_ = [], False
    for l in lines01:
        if l.startswith('## '):
            on_ = (l == MS['section_heading'])
        elif on_:
            msec.append(l)
    t64 = [l for rp in rep.values() for l in rp.splitlines() if re.search(r'\bT64\b', l)]
    BANM = re.compile(r'\bpaid\b|\bpays\b|\breceived\b|\bearned\b|\brevenue\b|\bincome\b|\$|per day|per bed|\brank|\btop\b|\bhighest\b|\bmost\b', re.I)
    X['X86'] = (bool(msec) and not any(BANM.search(l) for l in msec + t64)
                and not any(re.search(r'\bpayments?\b', l.replace('not a payment record', ''), re.I) for l in msec + t64)
                and any('reported to CMS' in l for l in msec) and any('not a payment record' in l for l in msec)
                and any('not in this source' in l for l in msec))
    U15 = K['unchanged_v15']
    gid_now = sorted(g['gap_id'] for g in d['gaps'])
    newg = [g for g in d['gaps'] if g['gap_id'] not in set(U15['gap_ids_v12'])]
    t64v = [t_ for t_ in json.load(open(os.path.join(B, 'manifest.json')))['totals'] if t_['id'] == 'T64']
    X['X87'] = (len(t64v) == 1 and t64v[0]['value'] == [MS['rows'], MS['distinct_key_values'], MS['population_total']]
                and set(U15['gap_ids_v12']) <= set(gid_now) and len(gid_now) == U15['gaps_expected'] and len(newg) == 1
                and 'cost reports of the 24 general hospitals' in newg[0]['required_item'] and 'not carried' in newg[0]['required_item'])
    man15 = json.load(open(os.path.join(B, 'manifest.json')))
    X['X88'] = (all(hashlib.sha256(open(os.path.join(B, 'data', n + '.json'), 'rb').read()).hexdigest() == s for n, s in U15['data_file_sha256'].items())
                and hashlib.sha256(json.dumps([t_ for t_ in man15['totals'] if t_['id'] != 'T64'], sort_keys=True).encode()).hexdigest() == U15['totals_T01_T63_sha256'])
# added with key v0.16 (written before the v14 build): the 24 unit hospitals' whole-hospital cost reports
U16 = K.get('unchanged_v16')
if MS and U16:
    UH = MS['unit_hospital_records']
    urec = [r_ for r_ in d['records'] if r_['stream'] == UH['stream']]
    hc_doc = {x_['doc_id'] for x_ in d['documents'] if 'HOSP10FY2024' in (x_.get('source_url') or '')}
    q40 = [q for q in d['quotes'] if q['quote_text'] == UH['line40_quote']['quote_text']]
    q40_ids = {q['quote_id'] for q in q40}
    X['X89'] = (len(urec) == UH['records'] and hashlib.sha256('\n'.join(sorted(r_['record_id'] for r_ in urec)).encode()).hexdigest() == UH['record_ids_sha256']
                and hashlib.sha256('\n'.join(json.dumps(r_['fields'], sort_keys=True) for r_ in sorted(urec, key=lambda r_: r_['record_id'])).encode()).hexdigest() == UH['fields_sha256']
                and all(r_.get('label') == UH['label'] and r_.get('release') == UH['release'] and r_['doc_id'] in hc_doc and len(hc_doc) == 1
                        and r_['entity_id'] == r_['fields'].get('CCN') and r_['entity_id'] in UH['ccns'] and sorted(r_['fields']) == sorted(UH['fields'])
                        and q40_ids & set(r_.get('code_quote_ids', [])) for r_ in urec))
    gen_lines = [l for l in msec if 'general hospital' in l]
    X['X90'] = (bool(gen_lines) and all('whole hospital' in l and 'not the psychiatric unit alone' in l for l in gen_lines)
                and not any(re.search(r"(unit's|ward's|psychiatric) (pharmacy|drug)", l, re.I) for l in msec))
    form_doc = {x_['doc_id'] for x_ in d['documents'] if 'R25P240f' in (x_.get('source_url') or '')}
    X['X91'] = (len(q40) == 1 and q40[0].get('doc_id') in form_doc and q40[0].get('kind', q40[0].get('quote_kind')) in (None, 'code_meaning')
                and q40[0].get('visibility', 'public') == 'public'
                and any(f"{UH['with_line15_line73_line40'][2]} of the {UH['records']}" in l and 'line 40' in l for l in msec)
                and any('not zero' in l for l in msec))
    t65v = [t_ for t_ in json.load(open(os.path.join(B, 'manifest.json')))['totals'] if t_['id'] in ('T64', 'T65')]
    _gk = K.get('gap_keywords_v19') if K.get('x92_rule_v21') else None   # key v0.21: leave out v17's new gap
    _gk23 = K.get('gap_keywords_v23') if K.get('x92_rule_v23') else None   # key v0.23: and v18's
    _g92 = [g for g in d['gaps'] if not any(gk_ and all(k_ in (g['required_item'] + ' ' + g['why_required']).lower() for k_ in gk_['keywords']) for gk_ in (_gk, _gk23))]
    gid16 = sorted(g['gap_id'] for g in _g92)
    new16 = [g for g in _g92 if g['gap_id'] not in set(U16['gap_ids_kept'])]
    X['X92'] = (len(t65v) == 2 and [t_ for t_ in t65v if t_['id'] == 'T64'][0]['value'] == [MS['rows'], MS['distinct_key_values'], MS['population_total']]
                and not any('cost reports of the 24 general hospitals' in g['required_item'] and 'not carried' in g['required_item'] for g in d['gaps'])
                and set(U16['gap_ids_kept']) <= set(gid16) and len(gid16) == U16['gaps_expected'] and len(new16) == 1
                and 'whole hospital' in (new16[0]['required_item'] + ' ' + new16[0]['why_required']).lower()
                and 'not split out' in (new16[0]['required_item'] + ' ' + new16[0]['why_required']).lower())
    man16 = json.load(open(os.path.join(B, 'manifest.json')))
    ids_now = {r_['record_id'] for r_ in d['records']}
    v13_ids = sorted(r_['record_id'] for r_ in d['records'] if r_['stream'] != UH['stream'])
    X['X93'] = (all(hashlib.sha256(open(os.path.join(B, 'data', n + '.json'), 'rb').read()).hexdigest() == s for n, s in U16['data_file_sha256'].items())
                and len(v13_ids) == U16['v13_records'] and hashlib.sha256('\n'.join(v13_ids).encode()).hexdigest() == U16['v13_record_ids_sha256']
                and len(d['quotes']) == U16['v13_quotes'] + 1
                and hashlib.sha256('\n'.join(sorted(q['quote_id'] for q in d['quotes'] if q['quote_id'] not in q40_ids)).encode()).hexdigest() == U16['v13_quote_ids_sha256']
                and hashlib.sha256(json.dumps([t_ for t_ in man16['totals'] if t_['id'] not in ('T64', 'T65')], sort_keys=True).encode()).hexdigest() == U16['totals_T01_T63_sha256'])
# added with key v0.17 (written before the v15 build): the SAMHSA listings as their own population, the 'directory' spine
# (prism explorer-directory-listings 0.1, 5186521). The roster stays CCN-only; address matches are admin shared-detail rows.
DS = (K.get('slice') or {}).get('spines', {}).get('directory')
U17 = K.get('unchanged_v17')
if DS and U17:
    spine_d = json.load(open(os.path.join(B, 'data', 'spine.json')))
    rs_d = json.load(open(os.path.join(B, 'data', 'records_spine.json')))
    idx_d = json.load(open(os.path.join(B, 'data', 'slim_index.json')))
    man17 = json.load(open(os.path.join(B, 'manifest.json')))
    sd = idx_d.get('spines', {}).get('directory', {})
    lrec = [r_ for r_ in d['records'] if r_['stream'] == DS['stream']]
    lids = {r_['record_id'] for r_ in lrec}
    pids = sd.get('population_ids') or []
    fe17 = idx_d.get('facility_entity_ids') or []
    tot17 = {t_['id']: t_ for t_ in man17['totals']}
    dsec, on_ = [], False
    for l in lines01:
        if l.startswith('## '):
            on_ = (l == DS['section_heading'])
        elif on_:
            dsec.append(l)
    tl = [l for rp in rep.values() for l in rp.splitlines() if re.search(r'\bT6[67]\b', l)]
    banl = lambda ls: any(re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?![\d,]\d)', l) for l in ls for n_ in DS['section_ban_numbers'])
    X['X94'] = (idx_d.get('facility_total') == K['slice']['facility_total'] == 33 and fe17 == K['slice']['facility_entity_ids']
                and not any(str(c).startswith('samhsa') for c in fe17) and not (set(fe17) & set(pids)) and not (set(fe17) & {r_['entity_id'] for r_ in lrec})
                and sd.get('population_total') == DS['population_total'] and sd.get('population_unit') == DS['population_unit']
                and sd.get('population_total') != idx_d.get('facility_total')
                and tot17.get('T29', {}).get('value') == [t_ for t_ in K['expected_totals'] if t_['id'] == 'T29'][0]['value']
                and not banl(tl))
    X['X95'] = (pids == sorted('samhsa:' + r_['record_id'] for r_ in lrec) and len(pids) == DS['population_total'] == len(lrec)
                and hashlib.sha256('\n'.join(pids).encode()).hexdigest() == DS['population_ids_sha256']
                and sd.get('population_id_basis') == DS['population_id_basis']
                and all(re.fullmatch(r'samhsa:[0-9a-f]{64}', p_) for p_ in pids))
    X['X96'] = (sd.get('population_total') == len(lrec) and sd.get('population_entities') == DS['population_entities'] == len({r_['entity_id'] for r_ in lrec})
                and sd.get('population_entities_unit') == DS['population_entities_unit']
                and tot17.get('T66', {}).get('value') == [DS['population_total'], DS['population_entities']]
                and any(f"{DS['population_total']} listings" in l for l in dsec) and any('distinct name and address' in l and str(DS['population_entities']) in l for l in dsec))
    dsp = [x for x in spine_d if x['spine_id'] == 'directory']
    drec = [rec.get(x['record_id']) for x in dsp]
    dpairs = sorted(f"{x['key_value']}|{x['entity_id']}|{x['record_id']}" for x in dsp)
    roster17 = set(K['slice']['facility_entity_ids'])
    rs_dir = [r_ for r_ in rs_d if r_['record_id'] in {x['record_id'] for x in dsp}]
    if not K.get('link_rule_v26'):
        X['X97'] = (len(dsp) == DS['rows'] and None not in drec and all(r_['stream'] == DS['stream'] for r_ in drec)
                    and hashlib.sha256('\n'.join(dpairs).encode()).hexdigest() == DS['pairs_sha256']
                    and all(x['key_system'] == 'ccn' and x['key_value'] == x['entity_id'] and x['entity_id'] in roster17 and x['name_as_listed'] == r_['fields']['name1']
                            and x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only' for x, r_ in zip(dsp, drec))
                    and sorted({x['entity_id'] for x in dsp}) == DS['ccns_matched'] and len({x['record_id'] for x in dsp}) == DS['listings_matched']
                    and sd.get('rows') == DS['rows'] and sd.get('official_id_rows') == 0 and sd.get('name_only_rows') == DS['name_only_rows']
                    and sd.get('visibility') == K['slice']['visibility_expected']['per_spine']['directory']
                    and len(rs_dir) == DS['listings_matched'] and all(r_['visibility'] == 'admin' and r_['visibility_reason'] == 'name_only' for r_ in rs_dir)
                    and tot17.get('T67', {}).get('value') == [t_ for t_ in K['expected_totals'] if t_['id'] == 'T67'][0]['value']
                    and all(r_.get('label') == DS['record_label'] for r_ in lrec))
    X['X98'] = (bool(dsec) and all(any(all(s_ in l for s_ in grp) for l in dsec) for grp in DS['section_must']) and not banl(dsec))
    X['X99'] = (all(hashlib.sha256(open(os.path.join(B, 'data', n + '.json'), 'rb').read()).hexdigest() == s for n, s in U17['data_file_sha256'].items())
                and hashlib.sha256(json.dumps([t_ for t_ in man17['totals'] if t_['id'] not in ('T66', 'T67')], sort_keys=True).encode()).hexdigest() == U17['totals_T01_T65_sha256']
                and hashlib.sha256(json.dumps([x for x in spine_d if x['spine_id'] != 'directory'], sort_keys=True).encode()).hexdigest() == U17['other_spines_rows_sha256'])
# added with key v0.18 (written before the v16 build): the plain-language synopsis at the front of the bundle, report/00-synopsis.md,
# inside the seal (Alexander 2026-12-20 07:36 UTC). Every number in it must be a number the sealed bundle already holds.
SY = K.get('synopsis'); U18 = K.get('unchanged_v18')
if SY and U18:
    syp = os.path.join(B, SY['file'])
    sytxt = open(syp, encoding='utf-8').read() if os.path.exists(syp) else ''
    sylines = sytxt.splitlines()
    TOK_ = re.compile(r'\[(Q|R|L|F|D|G|C):([^\]]+)\]')
    is_fact = lambda s: bool(s) and not s.startswith('#') and not re.fullmatch(r'\|[\s\-|]+\|', s) and not (s.startswith('_') and s.endswith('_'))
    sec, cur = {}, None
    for l in sylines:
        s_ = l.strip()
        if s_.startswith('## '): cur = s_; sec.setdefault(cur, [])
        elif cur and is_fact(s_): sec[cur].append(s_)
    facts = [l_ for ls_ in sec.values() for l_ in ls_]
    heads = [l.strip() for l in sylines if l.strip().startswith('## ')]
    nonempty = [l.strip() for l in sylines if l.strip()]
    listed = {p.split('  ', 1)[1] for p in open(os.path.join(B, 'SHA256SUMS')).read().splitlines()}
    X['X100'] = (bool(sytxt) and SY['file'] in listed and sylines[0] == SY['title'] and len(nonempty) > 1
                 and nonempty[1].startswith('_') and nonempty[1].endswith('_')
                 and heads == SY['headings_in_order'] and all(sec.get(h_) for h_ in heads))
    man18 = json.load(open(os.path.join(B, 'manifest.json')))
    spine18 = json.load(open(os.path.join(B, 'data', 'spine.json')))
    adm_ids = ({q['quote_id'] for q in d['quotes'] if q.get('visibility') == 'admin'} | {r_['record_id'] for r_ in d['records'] if r_.get('visibility') == 'admin'} | public_held_records(B)
               | {f_['finding_id'] for f_ in d['findings'] if f_.get('visibility') == 'admin'})
    pool = {'Q': list(qt), 'R': list(rec), 'F': [f_['finding_id'] for f_ in d['findings']], 'D': [x['doc_id'] for x in d['documents']],
            'G': [g['gap_id'] for g in d['gaps']], 'C': [c['contradiction_id'] for c in d['contradictions']]}
    cites_law = {x['cite'] for x in d['law']}
    def resolve(k_, v_):
        if k_ == 'L': return v_ if v_ in cites_law else None
        m_ = [i_ for i_ in pool[k_] if i_.startswith(v_)]
        return m_[0] if len(m_) == 1 and len(v_) >= 12 else None
    toks = [(l_, [(m.group(1), m.group(2)) for m in TOK_.finditer(l_)]) for l_ in facts]
    X['X101'] = (bool(facts) and all(t_ and all(resolve(k_, v_) for k_, v_ in t_) for _, t_ in toks)
                 and not any(resolve(k_, v_) in adm_ids for _, t_ in toks for k_, v_ in t_ if k_ in 'QRF'))
    NUM = re.compile(r'\d[\d,]*(?:\.\d+)?')
    nums = lambda s: {n_.replace(',', '').rstrip('.') for n_ in NUM.findall(s)}
    allowed_base = nums(json.dumps(man18['totals'], ensure_ascii=False)) | {str(len(d['documents'])), str(len(d['law']))}
    for x in d['documents']:
        allowed_base |= nums(str(x.get('release') or '')) | nums(str(x.get('read_at_date') or ''))
    fstat = {f_['finding_id']: f_.get('statement', '') for f_ in d['findings']}
    bad102 = []
    for l_, t_ in toks:
        allowed = set(allowed_base)
        for k_, v_ in t_:
            if k_ == 'F': allowed |= nums(fstat.get(resolve(k_, v_) or '', ''))
            if k_ == 'L': allowed |= nums(v_)
        extra = nums(TOK_.sub(' ', l_)) - allowed
        if extra: bad102.append((l_[:80], sorted(extra)))
    X['X102'] = bool(facts) and not bad102
    banw = re.compile(SY['ban_words_regex'], re.I)
    X['X103'] = (bool(facts) and not any(re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?![\d,]\d)', TOK_.sub(' ', l_)) for l_ in facts for n_ in SY['ban_numbers'])
                 and not any(banw.search(TOK_.sub(' ', l_)) for l_ in facts))
    X['X104'] = (bool(facts) and all(any(all(str(s_) in l_ for s_ in grp) for l_ in sec.get(h_, [])) for h_, grps in SY['section_must'].items() for grp in grps))
    cited = {resolve(k_, v_) for _, t_ in toks for k_, v_ in t_}
    cs = SY['cannot_show_section']
    cited_cs = {resolve(m.group(1), m.group(2)) for l_ in sec.get(cs, []) for m in TOK_.finditer(l_) if m.group(1) == 'G'}
    X['X105'] = (bool(facts) and set(SY['must_cite_findings']) <= cited and set(SY['cannot_show_must_cite_gaps']) <= cited_cs)
    idx18 = json.load(open(os.path.join(B, 'data', 'slim_index.json')))
    X['X106'] = (all(hashlib.sha256(open(os.path.join(B, 'data', n + '.json'), 'rb').read()).hexdigest() == s for n, s in U18['data_file_sha256'].items())
                 and hashlib.sha256(json.dumps({k_: v_ for k_, v_ in idx18.items() if k_ != 'supersedes'}, sort_keys=True).encode()).hexdigest() == U18['slim_index_without_supersedes_sha256']
                 and hashlib.sha256(json.dumps(man18['totals'], sort_keys=True).encode()).hexdigest() == U18['totals_sha256']
                 and all(hashlib.sha256(open(os.path.join(B, 'report', r_), 'rb').read()).hexdigest() == s for r_, s in U18['report_sha256'].items()))
    if bad102: print('X102 extra numbers:', bad102[:8], file=sys.stderr)
# added with key v0.19 (written before the v17 build): NPPES organization provider numbers holding a NUCC mental health code,
# their own population in the 'provider_number' spine (prism explorer-provider-numbers 0.1). Corrected by key v0.20 (X113's report 04 line).
PN = (K.get('slice') or {}).get('spines', {}).get('provider_number')
U19 = K.get('unchanged_v19')
if PN and U19:
    SJ = lambda items: hashlib.sha256('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in items)).encode('utf-8')).hexdigest()
    LJ = lambda rows_: hashlib.sha256(json.dumps(rows_, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()
    TOKX = re.compile(r'\[(?:Q|R|L|F|D|G|C):[^\]]+\]')
    idx19 = json.load(open(os.path.join(B, 'data', 'slim_index.json')))
    spine19 = json.load(open(os.path.join(B, 'data', 'spine.json')))
    rs19 = json.load(open(os.path.join(B, 'data', 'records_spine.json')))
    man19 = json.load(open(os.path.join(B, 'manifest.json')))
    tot19 = {t_['id']: t_ for t_ in man19['totals']}
    exp19 = {t_['id']: t_ for t_ in K['expected_totals']}
    sp19 = idx19.get('spines', {}).get('provider_number', {})
    orgs = [r_ for r_ in d['records'] if r_['stream'] == PN['stream']]
    org_npis = sorted(r_['fields'].get('NPI', '') for r_ in orgs)
    fe19 = idx19.get('facility_entity_ids') or []
    roster19 = set(K['slice']['facility_entity_ids'])
    sec19, on_ = [], False
    for l in lines01:
        if l.startswith('## '):
            on_ = (l == PN['section_heading'])
        elif on_:
            sec19.append(l)
    syn19 = rep.get('00-synopsis.md', '').splitlines()
    tlines19 = [l for rp in rep.values() for l in rp.splitlines() if re.search(r'\bT(6[89]|7[01])\b', l)]
    bans19 = list(PN['section_ban_numbers']) + list((K.get('synopsis') or {}).get('ban_numbers') or [])
    banned19 = lambda ls: [(l[:70], n_) for l in ls for n_ in bans19 if re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?!\d|[,.]\d)', TOKX.sub(' ', l))]
    bad107 = banned19(lines01) + banned19(syn19) + banned19(tlines19)
    X['X107'] = (idx19.get('facility_total') == K['slice']['facility_total'] == 33 and fe19 == K['slice']['facility_entity_ids']
                 and not any(str(c).startswith('npi:') for c in fe19) and not (set(fe19) & set(org_npis))
                 and sp19.get('population_total') == PN['population_total'] and sp19.get('population_unit') == PN['population_unit']
                 and sp19.get('primary_figure') == PN['primary_figure'] and sp19.get('population_total') != idx19.get('facility_total')
                 and not bad107)
    if bad107: print('X107 banned numbers:', bad107[:6], file=sys.stderr)
    KEEP19 = PN['records']['fields_kept']
    by_npi = sorted(orgs, key=lambda r_: r_['fields'].get('NPI', ''))
    X['X108'] = (len(orgs) == PN['population_total'] and len(set(org_npis)) == len(orgs)
                 and all(r_['entity_id'] == r_['fields'].get('NPI') and r_.get('label') == PN['record_label'] and r_['doc_id'] == PN['records']['doc_id']
                         and set(r_['fields']) == set(KEEP19) and len(r_['fields']) == len(KEEP19) and r_.get('release') == PN['records']['release'] for r_ in orgs)
                 and hashlib.sha256('\n'.join(json.dumps(r_['fields'], sort_keys=True, ensure_ascii=False) for r_ in by_npi).encode('utf-8')).hexdigest() == PN['records']['fields_sha256']
                 and (sp19.get('population_ids') or []) == sorted('npi:' + n_ for n_ in org_npis)
                 and hashlib.sha256('\n'.join(org_npis).encode()).hexdigest() == PN['population_npis_sha256']
                 and sp19.get('population_id_basis') == PN['population_id_basis'])
    CIN = set(PN['codes_in'])
    slots = lambda f: [(f.get(f'Healthcare Provider Taxonomy Code_{i}', ''), f.get(f'Healthcare Provider Primary Taxonomy Switch_{i}', '')) for i in range(1, 16)]
    nucc_doc = [x for x in d['documents'] if x['doc_id'] == PN['nucc_document']['doc_id']]
    X['X109'] = (bool(orgs) and all(any(c_ in CIN for c_, _ in slots(r_['fields'])) for r_ in orgs)
                 and all(r_['fields'].get('Provider Business Practice Location Address State Name') == 'WA' for r_ in orgs)
                 and sum(1 for r_ in orgs if any(c_ in CIN and s_ == 'Y' for c_, s_ in slots(r_['fields']))) == PN['primary_figure']
                 and all(tot19.get(i_, {}).get('value') == exp19[i_]['value'] for i_ in ('T68', 'T70', 'T71'))
                 and len(nucc_doc) == 1 and nucc_doc[0].get('file_name') == PN['nucc_document']['file_name'])
    prow = [x for x in spine19 if x['spine_id'] == 'provider_number']
    prec = [rec.get(x['record_id']) for x in prow]
    npi_set = set(org_npis)
    X['X110'] = (len(prow) == PN['rows'] and None not in prec
                 and sorted(f"{x['key_value']}|{x['entity_id']}|{r_['fields'].get('ENROLLMENT ID')}" for x, r_ in zip(prow, prec)) == sorted(PN['pairs'])
                 and all(x['key_system'] == PN['key_system'] and x['key_value'] in npi_set and x['entity_id'] in roster19 and r_['stream'] in PN['link_streams']
                         and r_['fields'].get('NPI') == x['key_value'] and r_['fields'].get('CCN') == x['entity_id'] and x['doc_id'] == r_['doc_id']
                         and x['name_as_listed'] == r_['fields'].get('ORGANIZATION NAME') and x['label'] == 'official_id'
                         and x['visibility'] == 'public' and x['visibility_reason'] is None for x, r_ in zip(prow, prec))
                 and len({r_['doc_id'] for r_ in prec}) == 1
                 and [(x['key_value'], x['entity_id']) for x in prow] == sorted((x['key_value'], x['entity_id']) for x in prow)
                 and sp19.get('rows') == PN['rows'] and sp19.get('official_id_rows') == PN['official_id_rows'] and sp19.get('name_only_rows') == PN['name_only_rows'] == 0
                 and sp19.get('visibility') == K['slice']['visibility_expected']['per_spine']['provider_number']
                 and len({x['key_value'] for x in prow}) == PN['npis_linked'] and len({x['entity_id'] for x in prow}) == PN['ccns_linked']
                 and tot19.get('T69', {}).get('value') == exp19['T69']['value'])
    ER = PN['enrollment_records']
    held_e = [r_ for r_ in d['records'] if r_['stream'] == 'cms_hospital_enrollment']
    new_e = sorted((r_ for r_ in d['records'] if r_['stream'] == ER['new_stream']), key=lambda r_: (r_['fields'].get('NPI', ''), r_['fields'].get('CCN', '')))
    pointed = collections.Counter(x['record_id'] for x in prow)
    held_pairs = {f"{r_['fields'].get('NPI')}|{r_['fields'].get('CCN')}": r_ for r_ in held_e}
    X['X111'] = (all(p_ in held_pairs and pointed[held_pairs[p_]['record_id']] == 1 for p_ in ER['held_since_v6'])
                 and len(new_e) == ER['new_records']
                 and all(r_['entity_id'] == r_['fields'].get('CCN') and r_['entity_id'] in roster19 and not (4000 <= int(r_['entity_id'][2:]) <= 4499)
                         and pointed[r_['record_id']] == 1 for r_ in new_e)
                 and [f"{r_['fields']['NPI']}|{r_['fields']['CCN']}|{r_['fields']['ENROLLMENT ID']}" for r_ in new_e] == ER['new_records_ids']
                 and hashlib.sha256('\n'.join(json.dumps(r_['fields'], sort_keys=True, ensure_ascii=False) for r_ in new_e).encode('utf-8')).hexdigest() == ER['new_records_fields_sha256'])
    gk19 = K.get('gap_keywords_v19') or {'keywords': ['nppes', 'licens']}
    newg = [g for g in d['gaps'] if all(k_ in (g['required_item'] + ' ' + g['why_required']).lower() for k_ in gk19['keywords'])]
    gpre = newg[0]['gap_id'][:12] if len(newg) == 1 else None
    cs19, on_ = [], False
    for l in syn19:
        if l.startswith('## '):
            on_ = (l.strip() == (K.get('synopsis') or {}).get('cannot_show_section'))
        elif on_:
            cs19.append(l)
    X['X112'] = (bool(sec19) and all(any(all(s_ in l for s_ in grp) for l in sec19) for grp in PN['section_must'])
                 and gpre is not None and any(f'[G:{gpre}' in l for l in sec19) and any(f'[G:{gpre}' in l for l in cs19))
    new_ids = {r_['record_id'] for r_ in orgs} | {r_['record_id'] for r_ in new_e}
    old_recs = [r_ for r_ in d['records'] if r_['record_id'] not in new_ids]
    old_docs = [x for x in d['documents'] if x['doc_id'] != PN['nucc_document']['doc_id']]
    old_gaps = [g for g in d['gaps'] if not newg or g['gap_id'] != newg[0]['gap_id']]
    old_ents = [e_ for e_ in d['entities'] if e_['entity_id'] not in npi_set]
    new_ents = [e_ for e_ in d['entities'] if e_['entity_id'] in npi_set]
    prids = {x['record_id'] for x in prow}
    def drop_section(lines, heading):
        out_, on_ = [], False
        for l in lines:
            if l.startswith('## '):
                on_ = (l == heading)
            if not on_:
                out_.append(l)
        return out_
    r01_ = [l for l in drop_section(rep['01-record.md'].split('\n'), PN['section_heading']) if not re.match(r'- T(6[89]|7[01])\. ', l)]
    r03_ = [l for l in rep['03-gaps-and-conflicts.md'].split('\n') if not (gpre and f'[G:{gpre}' in l and l.startswith('- ') and newg[0]['required_item'] in l)]
    ex4 = U19.get('report04_also_without')
    r04_, under_ = [], None
    for l in rep['04-findings-packet.md'].split('\n'):
        if l.startswith('## '): under_ = l
        if l.startswith('- ') and PN['nucc_document']['doc_id'] in l:
            continue
        if ex4 and under_ == ex4['under_heading'] and l.startswith('- ') and ex4['line_contains'] in l and ex4['v17_reads'] in l:
            continue
        r04_.append(l)
    R04SHA = U19.get('report04_without_gap_count_line_sha256') or U19['report_sha256']['04-findings-packet.md']   # key v0.21: dropped from both sides
    RS = U19['report_sha256']
    hs = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
    X['X113'] = (all(hashlib.sha256(open(os.path.join(B, 'data', n + '.json'), 'rb').read()).hexdigest() == s for n, s in U19['data_file_sha256'].items())
                 and len(old_recs) == U19['records_count'] and SJ(old_recs) == U19['records_sha256']
                 and len(d['records']) == U19['records_count'] + PN['population_total'] + ER['new_records']
                 and len(old_docs) == U19['documents_count'] and SJ(old_docs) == U19['documents_sha256'] and len(d['documents']) == U19['documents_count'] + 1
                 and len(old_gaps) == U19['gaps_count'] and SJ(old_gaps) == U19['gaps_sha256'] and len(d['gaps']) == U19['gaps_count'] + 1
                 and len(old_ents) == U19['entities_count'] and SJ(old_ents) == U19['entities_sha256']
                 and len(new_ents) == PN['population_total'] and all(e_.get('id_system') == 'npi' for e_ in new_ents)
                 and LJ([x for x in spine19 if x['spine_id'] != 'provider_number']) == U19['spine_rows_sha256']
                 and LJ([x for x in rs19 if x['record_id'] not in prids]) == U19['records_spine_rows_sha256']
                 and len(rs19) == K['slice']['records_spine_rows']
                 and LJ([t_ for t_ in man19['totals'] if t_['id'] not in ('T68', 'T69', 'T70', 'T71')]) == U19['totals_sha256']
                 and hs(rep['02-findings.md']) == RS['02-findings.md']
                 and hs('\n'.join(r01_)) == RS['01-record.md'] and hs('\n'.join(r03_)) == RS['03-gaps-and-conflicts.md'] and hs('\n'.join(r04_)) == R04SHA)
    if not X['X113']:
        print('X113 parts:', {'r01': hs('\n'.join(r01_)) == RS['01-record.md'], 'r03': hs('\n'.join(r03_)) == RS['03-gaps-and-conflicts.md'],
                              'r04': hs('\n'.join(r04_)) == R04SHA, 'r02': hs(rep['02-findings.md']) == RS['02-findings.md'],
                              'recs': SJ(old_recs) == U19['records_sha256'], 'docs': SJ(old_docs) == U19['documents_sha256'], 'gaps': SJ(old_gaps) == U19['gaps_sha256'],
                              'ents': SJ(old_ents) == U19['entities_sha256'], 'spine': LJ([x for x in spine19 if x['spine_id'] != 'provider_number']) == U19['spine_rows_sha256'],
                              'rs': LJ([x for x in rs19 if x['record_id'] not in prids]) == U19['records_spine_rows_sha256'],
                              'totals': LJ([t_ for t_ in man19['totals'] if t_['id'] not in ('T68', 'T69', 'T70', 'T71')]) == U19['totals_sha256']}, file=sys.stderr)
# added with key v0.23 (written before the v18 build): the DSHS residential settings with a behavior support contract or an
# enhanced services facility listing, their own population in the 'residential_support' spine, with no link rows.
RS23 = (K.get('slice') or {}).get('spines', {}).get('residential_support')
U23 = K.get('unchanged_v23')
if RS23 and U23:
    import hashlib as _h23
    hs23 = lambda s: _h23.sha256(s.encode('utf-8')).hexdigest()
    SJ23 = lambda items: hs23('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in items)))
    LJ23 = lambda v: hs23(json.dumps(v, sort_keys=True, ensure_ascii=False))
    TOK23 = re.compile(r'\[(?:Q|R|L|F|D|G|C):[^\]]+\]')
    idx23 = json.load(open(os.path.join(B, 'data', 'slim_index.json')))
    spine23 = json.load(open(os.path.join(B, 'data', 'spine.json')))
    rs23 = json.load(open(os.path.join(B, 'data', 'records_spine.json')))
    man23 = json.load(open(os.path.join(B, 'manifest.json')))
    tot23 = {t_['id']: t_ for t_ in man23['totals']}
    exp23 = {t_['id']: t_ for t_ in K['expected_totals']}
    si23 = idx23.get('spines', {}).get('residential_support', {})
    ST23 = RS23['streams']
    by_type = {k_: [r_ for r_ in d['records'] if r_['stream'] == s_] for k_, s_ in ST23.items()}
    srecs = [r_ for k_ in ST23 for r_ in by_type[k_]]
    pid = lambda k_, r_: f"dshs:{k_}:{r_['fields'].get('LicenseNumber')}" if r_['fields'].get('LicenseNumber') else None
    UNN = {u_['id']: u_ for u_ in RS23['unnumbered']}
    ids23 = sorted(r_['entity_id'] for r_ in srecs)
    fe23 = idx23.get('facility_entity_ids') or []
    sec23, on_ = [], False
    for l in lines01:
        if l.startswith('## '):
            on_ = (l == RS23['section_heading'])
        elif on_:
            sec23.append(l)
    syn23 = rep.get('00-synopsis.md', '').splitlines()
    tl23 = [l for rp in rep.values() for l in rp.splitlines() if re.search(r'\bT7[2-7]\b', l)]
    bans23 = list(RS23['section_ban_numbers']) + list((K.get('synopsis') or {}).get('ban_numbers') or [])
    banned23 = lambda ls: [(l[:70], n_) for l in ls for n_ in bans23 if re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?!\d|[,.]\d)', TOK23.sub(' ', l))]
    bad114 = banned23(lines01) + banned23(syn23) + banned23(tl23)
    X['X114'] = (idx23.get('facility_total') == K['slice']['facility_total'] == 33 and fe23 == K['slice']['facility_entity_ids']
                 and not any(str(c).startswith('dshs:') for c in fe23) and not (set(fe23) & set(ids23))
                 and si23.get('population_total') == RS23['population_total'] == len(srecs) and si23.get('population_unit') == RS23['population_unit']
                 and si23.get('population_by_type') == RS23['population_by_type'] and si23.get('population_id_basis') == RS23['population_id_basis']
                 and (si23.get('population_ids') or []) == ids23 and hs23('\n'.join(ids23)) == RS23['population_ids_sha256']
                 and si23.get('population_total') != idx23.get('facility_total') and not bad114)
    if bad114: print('X114 banned numbers:', bad114[:6], file=sys.stderr)
    RK = RS23['records']
    ents23 = {e_['entity_id']: e_ for e_ in d['entities']}
    rows115 = sorted(json.dumps({'id': r_['entity_id'], 'fields': r_['fields']}, sort_keys=True, ensure_ascii=False) for r_ in srecs)
    X['X115'] = (all(len(by_type[k_]) == RS23['population_by_type'][k_] for k_ in ST23) and len(set(ids23)) == len(srecs)
                 and all((r_['entity_id'] == pid(k_, r_)) if pid(k_, r_) else (k_ == 'esf' and r_['entity_id'] in UNN and r_['fields'].get('Reports Location') is None
                                                                             and r_['fields'].get('FacilityName') == UNN[r_['entity_id']]['FacilityName']
                                                                             and r_['fields'].get('LocationCity') == UNN[r_['entity_id']]['LocationCity'])
                         for k_ in ST23 for r_ in by_type[k_])
                 and sum(1 for r_ in srecs if r_['entity_id'] in UNN) == len(UNN)
                 and all(r_.get('label') == RS23['record_label'] and r_['doc_id'] == RK['doc_ids'][k_] and r_.get('release') == RK['release'][k_]
                         and set(r_['fields']) == set(RK['fields_kept'][k_]) and len(r_['fields']) == len(RK['fields_kept'][k_])
                         and not (set(r_['fields']) & set(RK['fields_not_kept'])) for k_ in ST23 for r_ in by_type[k_])
                 and hs23('\n'.join(rows115)) == RK['fields_sha256']
                 and all(r_['entity_id'] in ents23 and ents23[r_['entity_id']].get('id_system') == 'dshs_setting'
                         and ents23[r_['entity_id']].get('name_as_listed') == r_['fields'].get('FacilityName') for r_ in srecs))
    labs = lambda r_: [x_.strip() for x_ in (r_['fields'].get('contract') or '').split(',')]
    bedsum = lambda rows_: sum(int(r_['fields']['LicensedBedCount']) for r_ in rows_)
    afh_sbs = [r_ for r_ in by_type['afh'] if 'Specialized Behavior Support' in labs(r_)]
    alf_css = [r_ for r_ in by_type['alf'] if any(x_.startswith('Community Stability Supports') or x_ == 'EARC Community Stability Supports' for x_ in labs(r_))]
    own23 = [l for l in rep['01-record.md'].splitlines() + syn23 if '"' not in l]
    t74 = [l for l in lines01 if l.startswith('- T74. ')]
    X['X116'] = (all('Expanded Community Services' in labs(r_) for r_ in by_type['afh']) and all('Assisted Living Services ECS' in labs(r_) for r_ in by_type['alf'])
                 and [len(afh_sbs), len(alf_css)] == exp23['T73']['value']
                 and [bedsum(by_type['afh']), bedsum(afh_sbs), bedsum(by_type['alf'])] == exp23['T74']['value']
                 and all(tot23.get(i_, {}).get('value') == exp23[i_]['value'] for i_ in ('T72', 'T73', 'T74', 'T75', 'T76'))
                 and len(t74) == 1 and 'every licensed bed' in t74[0] and 'not beds set aside' in t74[0]
                 and not any(re.search(r'\b(serves?|served|houses?|housed|holds?|held)\s+[\d,]+\s+(residents|people|clients|persons)\b', l, re.I) for l in own23))
    srids = {r_['record_id'] for r_ in srecs}
    X['X117'] = (not any(x_['spine_id'] == 'residential_support' for x_ in spine23)
                 and si23.get('rows') == 0 and si23.get('official_id_rows') == 0 and si23.get('name_only_rows') == 0
                 and si23.get('visibility') == K['slice']['visibility_expected']['per_spine']['residential_support'] == {'public': 0, 'admin': 0}
                 and not (srids & {r_['record_id'] for r_ in rs23}) and tot23.get('T77', {}).get('value') == [0, 0, 0] == exp23['T77']['value'])
    docs23 = {x_['doc_id']: x_ for x_ in d['documents']}
    ok118 = True
    for c, e in K['law_v23'].items():
        rows_ = [x_ for x_ in d['law'] if x_['cite'] == c]
        q_ = qt.get(rows_[0]['quote_id']) if len(rows_) == 1 else None
        doc_ = docs23.get(q_['doc_id']) if q_ else None
        ok118 = ok118 and bool(q_) and q_['quote_text'] == e['quote'] and q_.get('quote_kind') == 'law_text' and bool(doc_) and doc_['doc_id'] == e['doc_id'] \
            and doc_['file_name'] == e['file'] and doc_['source_url'] == e['source_url'] and rows_[0]['read_on'] == e['read_on']
    QV = K['quote_v23']
    qv = [q_ for q_ in d['quotes'] if q_['quote_text'] == QV['quote']]
    ok118 = ok118 and len(qv) == 1 and qv[0]['doc_id'] == QV['doc_id'] and qv[0].get('quote_kind') == QV['quote_kind'] and qv[0].get('visibility') == 'public'
    for k_, e in RS23['documents'].items():
        x_ = docs23.get(e['doc_id'])
        ok118 = ok118 and bool(x_) and all(x_.get(a_) == e[b_] for a_, b_ in (('file_name', 'file'), ('doc_type', 'doc_type'), ('source_party', 'source_party'),
                                                                                 ('source_url', 'source_url'), ('release', 'release'), ('read_at_date', 'read_at_date')))
    X['X118'] = ok118
    gk23 = K.get('gap_keywords_v23')
    newg23 = [g for g in d['gaps'] if all(k_ in (g['required_item'] + ' ' + g['why_required']).lower() for k_ in gk23['keywords'])]
    gp23 = newg23[0]['gap_id'][:12] if len(newg23) == 1 else None
    cs23, on_ = [], False
    for l in syn23:
        if l.startswith('## '):
            on_ = (l.strip() == (K.get('synopsis') or {}).get('cannot_show_section'))
        elif on_:
            cs23.append(l)
    esf_rows = [l for l in sec23 if l.startswith('| ') and not re.fullmatch(r'\|[\s\-|]+\|', l) and any(f'[R:{r_["record_id"][:12]}' in l for r_ in by_type['esf'])]
    X['X119'] = (bool(sec23) and all(any(all(s_ in l for s_ in grp) for l in sec23) for grp in RS23['section_must'])
                 and all(any(f'[L:{c}]' in l for l in sec23) for c in RS23['section_must_cite_law'])
                 and len(esf_rows) == RS23['esf_table_rows'] and all(sum(1 for l in esf_rows if f'[R:{r_["record_id"][:12]}' in l) == 1 for r_ in by_type['esf'])
                 and gp23 is not None and any(f'[G:{gp23}' in l for l in sec23) and any(f'[G:{gp23}' in l for l in cs23)
                 and not banned23(sec23))
    # X120: v18 against v17
    new_rec = srids
    lawc = set(K['law_v23'])
    new_q = {x_['quote_id'] for x_ in d['law'] if x_['cite'] in lawc} | {q_['quote_id'] for q_ in qv}
    new_docs = {e['doc_id'] for e in RS23['documents'].values()}
    old_recs = [r_ for r_ in d['records'] if r_['record_id'] not in new_rec]
    old_q = [q_ for q_ in d['quotes'] if q_['quote_id'] not in new_q]
    old_law = [x_ for x_ in d['law'] if x_['cite'] not in lawc]
    old_docs = [x_ for x_ in d['documents'] if x_['doc_id'] not in new_docs]
    old_gaps = [g for g in d['gaps'] if not newg23 or g['gap_id'] != newg23[0]['gap_id']]
    old_ents = [e_ for e_ in d['entities'] if e_['entity_id'] not in set(ids23)]
    new_ents = [e_ for e_ in d['entities'] if e_['entity_id'] in set(ids23)]
    def drop_sec23(lines, heading):
        out_, on_ = [], False
        for l in lines:
            if l.startswith('## '):
                on_ = (l == heading)
            if not on_:
                out_.append(l)
        return out_
    NP = U23['new_doc_prefixes']
    r01 = [l for l in drop_sec23(rep['01-record.md'].split('\n'), RS23['section_heading']) if not re.match(r'- T7[2-7]\. ', l)]
    r03 = [l for l in rep['03-gaps-and-conflicts.md'].split('\n') if not (gp23 and l.startswith('- ') and f'[G:{gp23}' in l)]
    r04, under_ = [], None
    for l in rep['04-findings-packet.md'].split('\n'):
        if l.startswith('## '): under_ = l
        if l.startswith('- ') and (any(f'[L:{c}]' in l for c in lawc) or any(f'[D:{p_}' in l for p_ in NP) or any(e in l for e in new_docs)):
            continue
        if under_ == '## 4. Gaps' and l.startswith('- ') and ' gaps and 0 contradictions are listed in report 03.' in l:
            continue
        r04.append(l)
    r00, under_ = [], None
    for l in rep.get('00-synopsis.md', '').split('\n'):
        if l.startswith('## '): under_ = l.strip()
        if l.startswith('- ') and (under_ == '## Sources' or any(f'[D:{p_}' in l for p_ in NP) or (gp23 and f'[G:{gp23}' in l)):
            continue
        r00.append(l)
    RS_ = U23['report_sha256']
    kept_ix = {k_: v_ for k_, v_ in idx23.items() if k_ not in ('supersedes', 'spines', 'entities', 'totals', 'gaps', 'visibility')}
    parts120 = {
        'data': all(_h23.sha256(open(os.path.join(B, 'data', n + '.json'), 'rb').read()).hexdigest() == s for n, s in U23['data_file_sha256'].items()),
        'records': len(old_recs) == U23['records_count'] and SJ23(old_recs) == U23['records_sha256'] and len(d['records']) == U23['records_count'] + len(srecs) == K['slice']['records']['record_count'],
        'quotes': len(old_q) == U23['quotes_count'] and SJ23(old_q) == U23['quotes_sha256'] and len(d['quotes']) == U23['quotes_count'] + len(lawc) + 1,
        'law': len(old_law) == U23['law_count'] and SJ23(old_law) == U23['law_sha256'] and len(d['law']) == U23['law_count'] + len(lawc),
        'docs': len(old_docs) == U23['documents_count'] and SJ23(old_docs) == U23['documents_sha256'] and len(d['documents']) == U23['documents_count'] + len(new_docs),
        'gaps': len(old_gaps) == U23['gaps_count'] and SJ23(old_gaps) == U23['gaps_sha256'] and len(d['gaps']) == U23['gaps_count'] + 1,
        'ents': len(old_ents) == U23['entities_count'] and SJ23(old_ents) == U23['entities_sha256'] and len(new_ents) == len(srecs),
        'totals': LJ23([t_ for t_ in man23['totals'] if not re.fullmatch(r'T7[2-7]', t_['id'])]) == U23['totals_sha256'],
        'slim': (LJ23(kept_ix) == U23['slim_index_kept_sha256'] and LJ23({k_: v_ for k_, v_ in idx23.get('spines', {}).items() if k_ != 'residential_support'}) == U23['slim_index_spines_sha256']
                 and LJ23([e_ for e_ in idx23.get('entities', []) if e_.get('entity_id') not in set(ids23)]) == U23['slim_index_entities_sha256']
                 and LJ23([g for g in idx23.get('gaps', []) if not gp23 or not g['gap_id'].startswith(gp23)]) == U23['slim_index_gaps_sha256']
                 and idx23.get('visibility', {}).get('findings') == U23['slim_index_findings_visibility']
                 and idx23.get('visibility', {}).get('quotes') == K['slice']['visibility_expected']['quotes']
                 and hs23(idx23.get('visibility', {}).get('rule', '')) == U23['slim_index_visibility_rule_sha256']),
        'r02': hs23(rep['02-findings.md']) == RS_['02-findings.md'],
        'r01': hs23('\n'.join(r01)) == RS_['01-record.md'],
        'r03': hs23('\n'.join(r03)) == RS_['03-gaps-and-conflicts.md'],
        'r04': hs23('\n'.join(r04)) == U23['report04_without_gap_count_line_sha256'],
        'r00': hs23('\n'.join(r00)) == U23['synopsis_without_scope_list_and_sources_sha256']}
    X['X120'] = all(parts120.values())
    if not X['X120']:
        print('X120 parts:', parts120, file=sys.stderr)
# added with key v0.24 (written before the v19 build): the hospital-by-hospital cross-vector view of the elder-care packet
# (data/cross_vector.json), its report 01 section, synopsis section 6 and totals T78 to T80; X128 checks v19 against v18.
CV24 = K.get('cross_vector_v24')
U24 = K.get('unchanged_v24')
if CV24 and U24:
    import hashlib as _h24
    hs24 = lambda s: _h24.sha256(s.encode('utf-8')).hexdigest()
    hf24 = lambda p: _h24.sha256(open(p, 'rb').read()).hexdigest()
    LJ24 = lambda v: hs24(json.dumps(v, sort_keys=True, ensure_ascii=False))
    TOK24 = re.compile(r'\[(?:Q|R|L|F|D|G|C):[^\]]+\]')
    cvp = os.path.join(B, 'data', 'cross_vector.json')
    cv = json.load(open(cvp, encoding='utf-8')) if os.path.exists(cvp) else None
    sums24 = {ln.split('  ', 1)[1]: ln.split('  ', 1)[0] for ln in open(os.path.join(B, 'SHA256SUMS')).read().splitlines()}
    idx24 = json.load(open(os.path.join(B, 'data', 'slim_index.json')))
    man24 = json.load(open(os.path.join(B, 'manifest.json')))
    tot24 = {t_['id']: t_ for t_ in man24['totals']}
    exp24 = {t_['id']: t_ for t_ in K['expected_totals']}
    ccns24 = sorted(CV24['kinds'])
    fid24 = CV24['finding_ids']
    pairs24 = CV24['pairs']
    cells24 = CV24['cells']
    hosp = [x for x in (cv or []) if x.get('view') == 'hospital']
    ovl = [x for x in (cv or []) if x.get('view') == 'finding_overlap']
    nsh = [x for x in (cv or []) if x.get('view') == 'not_shown']
    vid = lambda s: hs24(s)
    exp_vid = ([vid('hospital|' + c) for c in ccns24] + [vid('overlap|' + p['finding_ids'][0] + '|' + p['finding_ids'][1]) for p in pairs24]
               + [vid('view|not_shown')])
    pos_name = {c: rec.get(CV24['pos_record_ids'][c], {}).get('fields', {}).get('FAC_NAME') for c in ccns24}
    ok121 = (cv is not None and sums24.get('data/cross_vector.json') == hf24(cvp) and len(cv) == len(ccns24) + len(pairs24) + 1
             and [x.get('view') for x in cv] == ['hospital'] * len(ccns24) + ['finding_overlap'] * len(pairs24) + ['not_shown']
             and [x.get('view_id') for x in cv] == exp_vid
             and [x.get('entity_id') for x in hosp] == ccns24 == (idx24.get('facility_entity_ids') or [])
             and all(sorted(x) == CV24['row_keys'][x['view']] and x.get('layer') == CV24['layers'][x['view']] for x in cv)
             and all(x['kind'] == CV24['kinds'][x['entity_id']] and x['name_as_listed'] == CV24['names_as_listed'][x['entity_id']] == pos_name[x['entity_id']]
                     for x in hosp))
    X['X121'] = bool(ok121)
    ok122 = bool(hosp) and len(hosp) == len(ccns24)
    lines_rid = []
    for x in hosp:
        cs = x.get('cells') or []
        c_ = x['entity_id']
        if len(cs) != len(cells24):
            ok122 = False; continue
        for n, (cl, kc) in enumerate(zip(cs, cells24), 1):
            nc_ = cl.get('value') is None
            keys_ok = sorted(cl) == (CV24['cell_keys_not_carried'] if nc_ else CV24['cell_keys'])
            v_ok = (cl.get('vector') == kc['vector'] and cl.get('field') == kc['field'] and cl.get('value') == CV24['cell_values_by_ccn'][c_][n - 1]
                    and (cl.get('value') is None or (isinstance(cl['value'], int) and not isinstance(cl['value'], bool)))
                    and len(cl.get('record_ids') or []) == CV24['cell_record_counts_by_ccn'][c_][n - 1]
                    and all(r_ in rec for r_ in cl.get('record_ids') or []) and cl.get('record_ids') == sorted(set(cl.get('record_ids') or [])))
            if nc_:
                nk = CV24['not_carried'].get(str(n))
                r_ok = (CV24['kinds'][c_] == 'general hospital with psychiatric unit beds' and nk is not None and not cl.get('record_ids')
                        and cl.get('blank_reason') == nk['reason'] and cl.get('gap_id') == nk['gap_id'] and any(g['gap_id'] == nk['gap_id'] for g in d['gaps']))
            elif not cl.get('record_ids'):
                r_ok = cl.get('value') == 0 and cl.get('blank_reason') == CV24['zero_reasons'].get(str(n))
            else:
                r_ok = cl.get('blank_reason') is None
            ok122 = ok122 and keys_ok and v_ok and r_ok
            lines_rid.append(f"{c_}|{n}|{','.join(cl.get('record_ids') or [])}")
    X['X122'] = bool(ok122 and hs24('\n'.join(sorted(lines_rid))) == CV24['cell_record_ids_sha256'])
    fdef = {f_['finding_id']: f_['definition_id'] for f_ in d['findings']}
    ok123 = (bool(hosp) and all(x.get('in_findings') == CV24['in_findings_by_ccn'][x['entity_id']]
                                and x.get('finding_ids') == [fid24[k_] for k_ in CV24['in_findings_by_ccn'][x['entity_id']]] for x in hosp)
             and len(ovl) == len(pairs24)
             and all(o.get('findings') == p['findings'] and o.get('finding_ids') == p['finding_ids'] and o.get('ccns') == p['ccns']
                     and o.get('hospitals_in_both') == p['hospitals_in_both'] == len(p['ccns']) and o.get('rule') == CV24['pair_rule']
                     and all(fdef.get(i_) == k_ for i_, k_ in zip(p['finding_ids'], p['findings'])) for o, p in zip(ovl, pairs24))
             and len(nsh) == 1 and nsh[0].get('not_shown') == CV24['not_shown'] and nsh[0].get('vectors') == CV24['vectors'])
    X['X123'] = bool(ok123)
    six = {t_['id']: t_ for t_ in idx24.get('totals') or []}
    NC24 = [int(k_) - 1 for k_ in CV24['not_carried']]
    GC24 = [i_ for i_ in range(len(cells24)) if i_ not in NC24]
    P24 = [x for x in hosp if x['kind'] == 'psychiatric hospital']
    G24 = [x for x in hosp if x['kind'] == 'general hospital with psychiatric unit beds']
    re78 = [sum(1 for x in P24 if x['cells'][i_]['value']) for i_ in range(len(cells24))] if ok122 else None
    re79 = [sum(1 for x in G24 if x['cells'][i_]['value']) for i_ in GC24] if ok122 else None
    re80 = ([len(hosp), sum(len(x['cells']) for x in hosp), sum(1 for x in hosp for c_ in x['cells'] if c_['value'] is None), len(ovl),
             sum(1 for o in ovl if o['hospitals_in_both']), sum(1 for x in hosp if len(x['in_findings']) > 1)] if ok122 else None)
    X['X124'] = bool(ok122 and len(P24) == 9 and len(G24) == 24
                     and all(tot24.get(i_, {}).get('value') == six.get(i_, {}).get('value') == exp24[i_]['value'] for i_ in ('T78', 'T79', 'T80'))
                     and re78 == exp24['T78']['value'] and re79 == exp24['T79']['value'] and re80 == exp24['T80']['value'])
    sec24, on_ = [], False
    for l in lines01:
        if l.startswith('## '):
            on_ = (l == CV24['section_heading'])
        elif on_:
            sec24.append(l)
    nonblank = [l for l in sec24 if l.strip()]
    dash = [l for l in sec24 if l.startswith('- ')]
    ok125 = bool(nonblank) and nonblank[0].startswith('_') and nonblank[0].endswith('_') and bool(dash) \
        and all(s_ in dash[0] for s_ in CV24['section_first_line_must'])
    for cl in CV24['cell_lines']:
        m_ = [l for l in dash if l.startswith(cl['starts'])]
        ok125 = ok125 and len(m_) == 1 and all(s_ in m_[0] for s_ in cl['must']) and all(f'[D:{p_}' in m_[0] for p_ in cl['doc_prefixes']) \
            and (cl['gap_prefix'] is None or f"[G:{cl['gap_prefix']}" in m_[0])
    short24 = lambda k_: k_.split('.', 2)[-1] if k_.startswith('export.mh.') else k_
    pi = sec24.index(CV24['pair_heading']) if CV24['pair_heading'] in sec24 else -1
    under_pair = []
    if pi >= 0:
        for l in sec24[pi + 1:]:
            if l.startswith('#'):
                break
            under_pair.append(l)
    for p in pairs24:
        want = f"- {short24(p['findings'][0])} and {short24(p['findings'][1])}: {p['hospitals_in_both']} hospitals in both. [F:{p['finding_ids'][0][:12]}] [F:{p['finding_ids'][1][:12]}]"
        ok125 = ok125 and sum(1 for l in under_pair if l == want) == 1
    ok125 = ok125 and sum(1 for l in dash if all(s_ in l for s_ in CV24['none_in_two_line_must'])) == 1
    for t_ in CV24['not_shown']:
        cs_ = CV24['not_shown_cites'][t_]
        want = f'- Not shown by this view: {t_}. ' + ' '.join(f'[{c_}]' for c_ in cs_)
        ok125 = ok125 and sum(1 for l in dash if l == want) == 1
    th = [i_ for i_, l in enumerate(sec24) if l.startswith(CV24['table_header_starts'])]
    trows = []
    if len(th) == 1:
        for l in sec24[th[0] + 1:]:
            if not l.startswith('|'):
                break
            if not re.fullmatch(r'\|[\s\-|]+\|', l):
                trows.append(l)
    want_rows = ['| ' + ' | '.join(CV24['table_rows'][c_]) + f" | [R:{CV24['pos_record_ids'][c_][:12]}] |" for c_ in ccns24]
    ok125 = ok125 and len(th) == 1 and trows == want_rows and len({l.count('|') for l in trows + [sec24[th[0]]]}) == 1
    X['X125'] = bool(ok125)
    syn24 = rep.get('00-synopsis.md', '').splitlines()
    s6, on_ = [], False
    for l in syn24:
        if l.startswith('## '):
            on_ = (l.strip() == '## 6. Hospital by hospital')
        elif on_:
            s6.append(l)
    BAN24 = re.compile(CV24['section_ban_regex'], re.I)
    bn24 = list((K.get('synopsis') or {}).get('ban_numbers') or [])
    hit24 = [l for l in sec24 + s6 if BAN24.search(TOK24.sub(' ', l))
             or any(re.search(r'(?<![\d,.])' + re.escape(n_) + r'(?!\d|[,.]\d)', TOK24.sub(' ', l)) for n_ in bn24)]
    X['X126'] = (bool(sec24) and bool(s6) and not hit24
                 and any(all(f'[F:{fid24[k_][:12]}' in l for k_ in fid24) and 'more than one' in l for l in s6)
                 and any('[G:32f6d8941b5d' in l and '[G:b0ff354ca2ed' in l and 'not carried' in l for l in s6))
    if hit24: print('X126 lines:', [l[:80] for l in hit24[:4]], file=sys.stderr)
    X['X127'] = bool(cv is not None and ok121 and all(sorted(c_) in (CV24['cell_keys'], CV24['cell_keys_not_carried']) for x in hosp for c_ in x['cells'])
                     and not any('name' in k_ for x in cv for k_ in x if k_ != 'name_as_listed')
                     and not any('name' in k_ for x in hosp for c_ in x['cells'] for k_ in c_))
    # X128: v19 against v18
    def drop_from(lines, heading):
        out_, on_ = [], False
        for l in lines:
            if l.startswith('## '):
                on_ = (l.strip() == heading)
            if not on_:
                out_.append(l)
        return out_
    r01 = [l for l in drop_from(rep['01-record.md'].split('\n'), CV24['section_heading']) if not re.match(r'- T(78|79|80)\. ', l)]
    r00 = drop_from(rep.get('00-synopsis.md', '').split('\n'), '## 6. Hospital by hospital')
    RS24 = U24['report_sha256']
    parts128 = {
        'data': all(hf24(os.path.join(B, 'data', n + '.json')) == s for n, s in U24['data_file_sha256'].items()),
        'totals': LJ24([t_ for t_ in man24['totals'] if t_['id'] not in ('T78', 'T79', 'T80')]) == U24['totals_sha256'],
        'slim_totals': LJ24([t_ for t_ in idx24.get('totals') or [] if t_['id'] not in ('T78', 'T79', 'T80')]) == U24['slim_index_totals_sha256'],
        'slim': (LJ24({k_: v_ for k_, v_ in idx24.items() if k_ not in ('supersedes', 'totals')}) == U24['slim_index_without_totals_and_supersedes_sha256']
                 and idx24.get('supersedes') == U24['supersedes']),
        'r02': hs24(rep['02-findings.md']) == RS24['02-findings.md'],
        'r03': hs24(rep['03-gaps-and-conflicts.md']) == RS24['03-gaps-and-conflicts.md'],
        'r04': hs24(rep['04-findings-packet.md']) == RS24['04-findings-packet.md'],
        'r01': hs24('\n'.join(r01).rstrip('\n')) == U24['report_sha256_rstripped']['01-record.md'],
        'r00': hs24('\n'.join(r00).rstrip('\n')) == U24['report_sha256_rstripped']['00-synopsis.md']}
    X['X128'] = all(parts128.values())
    if not X['X128'] and any(t_['id'] == 'X128' for t_ in K['traps_must_not_appear']):
        print('X128 parts:', parts128, file=sys.stderr)
# added with key v0.25 (written before the v20 build): each of the 9 OIG exclusion records carries the name the OIG list prints
# (Alexander's names rule), and an empty bed count is never printed as 0. X129 checks v20 against v19, X130 the names, X131 the beds.
U25 = K.get('unchanged_v25')
if U25:
    import hashlib as _h25
    hs25 = lambda s_: _h25.sha256(s_.encode('utf-8')).hexdigest()
    hf25 = lambda p_: _h25.sha256(open(p_, 'rb').read()).hexdigest()
    LJ25 = lambda v_: hs25(json.dumps(v_, sort_keys=True, ensure_ascii=False))
    EX25 = K['slice']['spines']['exclusions']; N25_ = EX25['names_v25']; STR25 = EX25['stream']
    sums25 = {ln.split('  ', 1)[1]: ln.split('  ', 1)[0] for ln in open(os.path.join(B, 'SHA256SUMS')).read().splitlines()}
    idx25 = json.load(open(os.path.join(B, 'data', 'slim_index.json'), encoding='utf-8'))
    man25 = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
    spine25 = json.load(open(os.path.join(B, 'data', 'spine.json'), encoding='utf-8'))
    rs25 = json.load(open(os.path.join(B, 'data', 'records_spine.json'), encoding='utf-8'))
    rep25 = {r_: open(os.path.join(B, 'report', r_), encoding='utf-8').read() for r_ in sorted(os.listdir(os.path.join(B, 'report')))}
    RS25 = U25['report_sha256']
    cols25 = man25.get('record_columns_kept') or {}
    parts129 = {
        'files': sorted(sums25) == U25['files_in_sha256sums'],
        'data': all(hf25(os.path.join(B, 'data', n_ + '.json')) == h_ for n_, h_ in U25['data_file_sha256'].items()),
        'content': all(LJ25(json.load(open(os.path.join(B, 'data', n_ + '.json'), encoding='utf-8'))) == h_ for n_, h_ in U25['content_sha256'].items()),
        'slim': LJ25({k_: v_ for k_, v_ in idx25.items() if k_ != 'supersedes'}) == U25['slim_index_without_supersedes_sha256'] and idx25.get('supersedes') == U25['supersedes'],
        'reports': sorted(rep25) == sorted(RS25) and all(hs25(rep25[r_]) == RS25[r_] for r_ in RS25 if r_ in rep25),
        'totals': LJ25(man25.get('totals')) == U25['totals_sha256'],
        'manifest_rest': LJ25({k_: v_ for k_, v_ in man25.items() if k_ not in U25['manifest_moves']}) == U25['manifest_rest_sha256'],
        'manifest_scope': LJ25({k_: v_ for k_, v_ in (man25.get('scope') or {}).items() if k_ != 'answer_key'}) == U25['manifest_scope_rest_sha256']
                          and U25['manifest_answer_key_must_name'] in ((man25.get('scope') or {}).get('answer_key') or ''),
        'manifest_columns': LJ25({k_: v_ for k_, v_ in cols25.items() if k_ != STR25}) == U25['manifest_record_columns_rest_sha256'] and cols25.get(STR25) == U25['manifest_leie_columns'],
        'manifest_notes': man25.get('prescribers_note') == U25['manifest_prescribers_note'] and man25.get('supersedes') == U25['supersedes']}
    X['X129'] = all(parts129.values())
    if not X['X129']:
        print('X129 parts:', parts129, file=sys.stderr)
    lx25 = {r_['record_id']: r_ for r_ in d['records'] if r_['stream'] == STR25}
    rows25 = N25_['rows']
    nm25 = lambda f_: ((f_.get('BUSNAME') or '').strip() or
                       ((f_.get('LASTNAME') or '').strip() + (', ' + ' '.join(v_ for v_ in ((f_.get('FIRSTNAME') or '').strip(), (f_.get('MIDNAME') or '').strip()) if v_)
                                                              if ((f_.get('FIRSTNAME') or '').strip() or (f_.get('MIDNAME') or '').strip()) else '')))
    sp_by25 = collections.defaultdict(list)
    for x_ in spine25:
        sp_by25[x_['record_id']].append(x_)
    old25 = {x_['v19_record_id'] for x_ in rows25}
    l01 = rep25['01-record.md'].split('\n')
    R125 = N25_['report_01']
    hi25 = [i_ for i_, l_ in enumerate(l01) if l_ == R125['table_header']]
    got25 = []
    if len(hi25) == 1:
        for l_ in l01[hi25[0] + 2:]:
            if not l_.startswith('| '):
                break
            got25.append(l_)
    parts130 = {
        'records': set(lx25) == {x_['record_id'] for x_ in rows25} and len(lx25) == len(rows25) == EX25['records'],
        'names': all(x_['record_id'] in lx25 and all(lx25[x_['record_id']]['fields'].get(k_) == x_[k_] for k_ in N25_['fields_added'] + ['NPI', 'EXCLTYPE', 'EXCLDATE']) for x_ in rows25),
        'has_name': all((r_['fields'].get('LASTNAME') or '').strip() or (r_['fields'].get('BUSNAME') or '').strip() for r_ in lx25.values()),
        'field_set': all(sorted(r_['fields']) == sorted(EX25['fields_kept']) and not (set(r_['fields']) & set(N25_['still_left_out'])) for r_ in lx25.values()),
        'id_rule': all(hs25(STR25 + '|' + json.dumps(r_['fields'], sort_keys=True, ensure_ascii=False)) == i_ for i_, r_ in lx25.items()),
        'no_v19_id': not (old25 & (set(rec) | {x_['record_id'] for x_ in spine25} | {r_['record_id'] for r_ in rs25})) and not any(i_[:12] in t_ for i_ in old25 for t_ in rep25.values()),
        'name_rule': all(x_['record_id'] in lx25 and nm25(lx25[x_['record_id']]['fields']) == x_['name_as_listed'] for x_ in rows25),
        'spine_rows': all(sp_by25.get(x_['record_id']) == [x_['spine_row']] for x_ in rows25),
        'spine_row_id_rule': all(hs25('spine|' + json.dumps({k_: v_ for k_, v_ in y_.items() if k_ != 'spine_row_id'}, sort_keys=True, ensure_ascii=False)) == y_['spine_row_id']
                                 for x_ in rows25 for y_ in sp_by25.get(x_['record_id'], [])),
        'no_name_only': not any(y_.get('label') == 'name_only' or y_.get('visibility_reason') == 'name_only' for y_ in spine25 if y_['spine_id'] == 'exclusions'),
        'table': len(hi25) == 1 and l01[hi25[0] + 1] == R125['table_rule_line'] and got25 == [x_['table_row'] for x_ in rows25],
        'carried_line': l01.count(R125['carried_line_with_cite']) == 1}
    X['X130'] = all(parts130.values())
    if not X['X130']:
        print('X130 parts:', parts130, file=sys.stderr)
    BB25 = K['blank_beds_v25']
    psy25 = [r_ for r_ in d['records'] if r_['stream'] == 'cms_pos_psych_hospital' and r_['fields'].get('STATE_CD') == 'WA']   # the table lists the WA rows; the stream holds every state's
    blank25 = sorted(r_['entity_id'] for r_ in psy25 if not (r_['fields'].get('BED_CNT') or '').strip().isdigit())
    th25 = [i_ for i_, l_ in enumerate(l01) if l_.startswith('| CCN | Name as listed | City | Ownership type | Beds listed | ')]
    bed25 = {}
    if len(th25) == 1:
        for l_ in l01[th25[0] + 2:]:
            if not l_.startswith('| '):
                break
            c_ = [v_.strip() for v_ in l_.strip().strip('|').split('|')]
            bed25[c_[0]] = c_[4]
    parts131 = {
        'blank_as_keyed': blank25 == BB25['ccns_with_empty_bed_count'],
        'table_found': len(th25) == 1 and len(bed25) == len(psy25) == BB25['wa_psych_hospital_rows_every_status'],
        'blank_cells': all(bed25.get(c_) == BB25['cell_text'] for c_ in blank25),
        'other_cells': all(bed25.get(r_['entity_id']) == f"{int(r_['fields']['BED_CNT']):,}" for r_ in psy25 if r_['entity_id'] not in blank25)}
    X['X131'] = all(parts131.values())
    if not X['X131']:
        print('X131 parts:', parts131, file=sys.stderr)
# added with key v0.26 (written before the v21 build): the directory spine follows the link rule of 2026-12-21 (Prism key explorer-link-visibility v0.2).
# A pair of a listing and a roster hospital is public only when the listed name AND the street address with ZIP are both equal in the two records.
# X97 is read the v0.26 way, X132 checks v21 against v20, X133 the match records, X134 that no pair is missing or extra.
LR = K.get('link_rule_v26'); U26 = K.get('unchanged_v26')
if LR and U26:
    import hashlib as _h26
    hs26 = lambda s_: _h26.sha256(s_.encode('utf-8')).hexdigest()
    hf26 = lambda p_: _h26.sha256(open(p_, 'rb').read()).hexdigest()
    LJ26 = lambda v_: hs26(json.dumps(v_, sort_keys=True, ensure_ascii=False))
    J26 = lambda n_: json.load(open(os.path.join(B, 'data', n_ + '.json'), encoding='utf-8'))
    # the comparison, written here from link_rule_v26.compare (not taken from the builder)
    n26 = lambda s_: re.sub(r'[^A-Z0-9]+', ' ', (s_ or '').upper()).strip()
    z26 = lambda z_: re.sub(r'[^0-9]', '', z_ or '')[:5]
    def box26(s_):
        m_ = re.search(r'(?:^| )(?:P O|PO|POST OFFICE) BOX ([A-Z0-9]+)(?: |$)', n26(s_))
        return m_.group(1) if m_ else None
    DIR26 = set('N S E W NE NW SE SW NORTH SOUTH EAST WEST NORTHEAST NORTHWEST SOUTHEAST SOUTHWEST'.split())
    ORD26 = {w_: f"{i_}{'TH' if 11 <= i_ % 100 <= 13 else {1: 'ST', 2: 'ND', 3: 'RD'}.get(i_ % 10, 'TH')}" for i_, w_ in enumerate(
        'FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH ELEVENTH TWELFTH THIRTEENTH FOURTEENTH FIFTEENTH SIXTEENTH SEVENTEENTH EIGHTEENTH NINETEENTH TWENTIETH'.split(), 1)}
    def key26(line_, city_):
        t_ = n26(line_).split()
        h_ = next((i_ for i_, w_ in enumerate(t_) if w_.isdigit()), None)
        if h_ is None:
            return None
        c_ = next((ORD26.get(w_, w_) for w_ in t_[h_ + 1:] if w_ not in DIR26), None)
        return None if c_ is None else '|'.join((t_[h_], c_, ' '.join('MOUNT' if w_ == 'MT' else w_ for w_ in n26(city_).split())))
    def cmp26(lf_, hf_):
        """(name_equal, also_shared, address_key_equal) for a listing record's fields and a hospital record's fields."""
        ne_ = n26(lf_.get('name1')) != '' and n26(lf_.get('name1')) == n26(hf_.get('FAC_NAME'))
        ze_ = len(z26(lf_.get('zip'))) == 5 and z26(lf_.get('zip')) == z26(hf_.get('ZIP_CD'))
        sz_ = n26(lf_.get('street1')) != '' and n26(lf_.get('street1')) == n26(hf_.get('ST_ADR')) and ze_
        pz_ = (not sz_) and box26(lf_.get('street1')) is not None and box26(lf_.get('street1')) == box26(hf_.get('ST_ADR')) and ze_
        ka_, kb_ = key26(lf_.get('street1'), lf_.get('city')), key26(hf_.get('ST_ADR'), hf_.get('CITY_NAME'))
        return ne_, ('street_and_zip' if sz_ else 'po_box_and_zip' if pz_ else ''), ka_ is not None and ka_ == kb_
    cls26 = lambda ne_, sh_: 'name_and_address' if ne_ and sh_ else 'name_only' if ne_ else 'address_only' if sh_ else 'address_key_only'
    yn26 = lambda v_: 'yes' if v_ else 'no'
    MR = LR['match_record']; CL = LR['classes']; krows = LR['rows']
    spine26, rs26, idx26 = J26('spine'), J26('records_spine'), J26('slim_index')
    man26 = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
    rep26 = {r_: open(os.path.join(B, 'report', r_), encoding='utf-8').read() for r_ in sorted(os.listdir(os.path.join(B, 'report')))}
    sums26 = {ln.split('  ', 1)[1]: ln.split('  ', 1)[0] for ln in open(os.path.join(B, 'SHA256SUMS')).read().splitlines()}
    DS26 = K['slice']['spines']['directory']
    roster26 = set(K['slice']['facility_entity_ids'])
    mrecs = {r_['record_id']: r_ for r_ in d['records'] if r_['stream'] == MR['stream']}
    lrecs = {r_['record_id']: r_ for r_ in d['records'] if r_['stream'] == MR['listing_stream']}
    hrecs = {r_['entity_id']: r_ for r_ in d['records'] if r_['stream'] in MR['hospital_streams'] and r_['entity_id'] in roster26}
    dsp26 = [x_ for x_ in spine26 if x_['spine_id'] == 'directory']
    rs_by26 = {r_['record_id']: r_ for r_ in rs26}
    srid26 = lambda y_: hs26('spine|' + json.dumps({k_: v_ for k_, v_ in y_.items() if k_ != 'spine_row_id'}, sort_keys=True, ensure_ascii=False))
    skey26 = lambda y_: (y_['key_value'], y_['entity_id'], y_['record_id'])
    want26 = sorted((y_ for x_ in krows for y_ in x_['spine_rows']), key=skey26)
    tot26 = {t_['id']: t_ for t_ in man26.get('totals') or []}
    exp26 = {t_['id']: t_ for t_ in K['expected_totals']}
    sd26 = (idx26.get('spines') or {}).get('directory') or {}
    def pair_ok26(x_):
        got_ = [y_ for y_ in dsp26 if y_['key_value'] == x_['ccn'] and y_['record_id'] in (x_['match_record_id'], x_['listing_record_id'])]
        l_ = lrecs.get(x_['listing_record_id'])
        return (len(got_) == 2 and {y_['record_id'] for y_ in got_} == {x_['match_record_id'], x_['listing_record_id']} and l_ is not None
                and all(y_['key_system'] == 'ccn' and y_['key_value'] == y_['entity_id'] and y_['entity_id'] in roster26 and y_['name_as_listed'] == l_['fields']['name1']
                        and y_['label'] == x_['label'] == CL[x_['class']]['label'] and y_['visibility'] == x_['visibility'] == CL[x_['class']]['visibility']
                        and y_['visibility_reason'] == x_['visibility_reason'] == CL[x_['class']]['visibility_reason'] and y_['spine_row_id'] == srid26(y_) for y_ in got_)
                and all(rs_by26.get(i_, {}).get('visibility') == x_['visibility'] and rs_by26.get(i_, {}).get('visibility_reason') == x_['visibility_reason']
                        for i_ in (x_['match_record_id'], x_['listing_record_id'])))
    parts97 = {
        'rows': sorted(dsp26, key=skey26) == want26 and len(dsp26) == DS26['rows'] == 2 * len(krows),
        'pairs_sha': hs26('\n'.join(sorted(f"{y_['key_value']}|{y_['entity_id']}|{y_['record_id']}" for y_ in dsp26))) == DS26['pairs_sha256'],
        'per_pair': all(pair_ok26(x_) for x_ in krows),
        'labels': (sum(1 for y_ in dsp26 if y_['visibility'] == 'public') == LR['spine']['public_rows'] and sum(1 for y_ in dsp26 if y_['visibility'] == 'admin') == LR['spine']['admin_rows']
                   and all((y_['label'], y_['visibility_reason']) == ('name_and_address_as_listed', None) for y_ in dsp26 if y_['visibility'] == 'public')
                   and all(y_['label'] == 'shared_detail_not_identity' and y_['visibility_reason'] in ('name_only', 'address_only', 'address_key_only') for y_ in dsp26 if y_['visibility'] == 'admin')),
        'slim': ({k_: v_ for k_, v_ in sd26.items() if k_ != 'population_ids'} == LR['slim_index']['spines_directory_without_population_ids']
                 and sd26.get('visibility') == K['slice']['visibility_expected']['per_spine']['directory']),
        'match_rs': all(rs_by26.get(i_) is not None and all(rs_by26[i_][k_] == m_[k_] for k_ in ('doc_id', 'entity_id', 'stream', 'release', 'fields')) for i_, m_ in mrecs.items()),
        'ccns': sorted({y_['entity_id'] for y_ in dsp26}) == DS26['ccns_matched'] and len({x_['listing_record_id'] for x_ in krows}) == DS26['listings_matched'],
        'T67': tot26.get('T67', {}).get('value') == exp26['T67']['value'] and tot26.get('T67', {}).get('count_unit') == exp26['T67']['count_unit'],
        'listing_labels': bool(lrecs) and all(r_.get('label') == DS26['record_label'] for r_ in lrecs.values())}
    X['X97'] = all(parts97.values())
    if not X['X97']:
        print('X97 parts (v0.26):', parts97, file=sys.stderr)
    # X132: v21 against v20
    cols26 = man26.get('record_columns_kept') or {}
    RS26 = U26['report_sha256']
    parts132 = {
        'files': sorted(sums26) == U26['files_in_sha256sums'],
        'data': all(hf26(os.path.join(B, 'data', n_ + '.json')) == h_ for n_, h_ in U26['data_file_sha256'].items()),
        'content': all(LJ26(J26(n_)) == h_ for n_, h_ in U26['content_sha256'].items()),
        'v20_records': (lambda o_: len(o_) == U26['v20_records'] and LJ26(o_) == U26['v20_records_content_sha256'])([r_ for r_ in d['records'] if r_['stream'] != MR['stream']]),
        'slim': (LJ26({k_: v_ for k_, v_ in idx26.items() if k_ not in U26['slim_index_moves']}) == U26['slim_index_rest_sha256']
                 and LJ26({k_: v_ for k_, v_ in (idx26.get('spines') or {}).items() if k_ != 'directory'}) == U26['slim_index_other_spines_sha256']
                 and LJ26({k_: v_ for k_, v_ in (idx26.get('visibility') or {}).items() if k_ != 'rule'}) == U26['slim_index_visibility_without_rule_sha256']
                 and (idx26.get('visibility') or {}).get('rule') == LR['slim_index']['visibility_rule'] and idx26.get('records_spine') == LR['slim_index']['records_spine']
                 and idx26.get('supersedes') == U26['supersedes'] and idx26.get('totals') == man26.get('totals') and LJ26(idx26) == U26['slim_index_content_sha256']),
        'reports': sorted(rep26) == sorted(RS26) and all(hs26(rep26[r_]) == RS26[r_] for r_ in RS26 if r_ in rep26),
        'totals': LJ26(man26.get('totals')) == U26['totals_sha256'] and LJ26([t_ for t_ in man26.get('totals') or [] if t_['id'] not in ('T67', 'T81')]) == U26['totals_without_T67_T81_sha256'],
        'manifest_rest': LJ26({k_: v_ for k_, v_ in man26.items() if k_ not in U26['manifest_moves']}) == U26['manifest_rest_sha256'],
        'manifest_scope': LJ26({k_: v_ for k_, v_ in (man26.get('scope') or {}).items() if k_ != 'answer_key'}) == U26['manifest_scope_rest_sha256']
                          and U26['manifest_answer_key_must_name'] in ((man26.get('scope') or {}).get('answer_key') or ''),
        'manifest_columns': LJ26({k_: v_ for k_, v_ in cols26.items() if k_ != MR['stream']}) == U26['manifest_record_columns_rest_sha256'] and cols26.get(MR['stream']) == U26['manifest_match_columns'],
        'manifest_notes': man26.get('slice_note') == U26['manifest_slice_note'] and man26.get('supersedes') == U26['supersedes']}
    X['X132'] = all(parts132.values())
    if not X['X132']:
        print('X132 parts:', parts132, file=sys.stderr)
    # X133: the match records, each rechecked from the two records it names
    def match_ok26(m_):
        f_ = m_['fields']
        l_ = lrecs.get(f_.get('listing_record_id')); h_ = hrecs.get(f_.get('ccn'))
        if sorted(f_) != sorted(MR['fields']) or l_ is None or h_ is None or h_['record_id'] != f_.get('hospital_record_id'):
            return False
        ne_, sh_, ke_ = cmp26(l_['fields'], h_['fields'])
        c_ = CL[cls26(ne_, sh_)]
        return (hs26(MR['stream'] + '|' + json.dumps(f_, sort_keys=True, ensure_ascii=False)) == m_['record_id'] and m_['entity_id'] == f_['ccn'] and m_['doc_id'] == l_['doc_id']
                and m_.get('release') == MR['release'] and m_.get('layer') == MR['layer'] and m_.get('label') == f_['label'] == c_['label'] and f_['match_basis'] == c_['match_basis']
                and (f_['name_as_source_lists'], f_['street_as_source_lists'], f_['city_as_source_lists'], f_['zip_as_source_lists']) == tuple(l_['fields'][k_] for k_ in ('name1', 'street1', 'city', 'zip'))
                and (f_['name_as_cms_lists'], f_['street_as_cms_lists'], f_['city_as_cms_lists'], f_['zip_as_cms_lists']) == tuple(h_['fields'][k_] for k_ in ('FAC_NAME', 'ST_ADR', 'CITY_NAME', 'ZIP_CD'))
                and (f_['name_equal'], f_['also_shared'], f_['address_key_equal']) == (yn26(ne_), sh_, yn26(ke_)))
    by_pair26 = {(m_['fields'].get('ccn'), m_['fields'].get('listing_record_id')): m_ for m_ in mrecs.values()}
    def row_pair26(y_):
        if y_['record_id'] in mrecs:
            return mrecs[y_['record_id']]
        return by_pair26.get((y_['key_value'], y_['record_id']))
    pub_ok26 = lambda m_: m_['fields'].get('name_equal') == 'yes' and (m_['fields'].get('also_shared') or '') != ''
    cnt26 = collections.Counter(cls26(m_['fields'].get('name_equal') == 'yes', m_['fields'].get('also_shared') or '') for m_ in mrecs.values())
    parts133 = {
        'records': set(mrecs) == {x_['match_record_id'] for x_ in krows} and len(mrecs) == len(krows) and all(mrecs.get(x_['match_record_id']) == x_['match_record'] for x_ in krows),
        'each': bool(mrecs) and all(match_ok26(m_) for m_ in mrecs.values()),
        'public_iff': bool(dsp26) and all(row_pair26(y_) is not None and (y_['visibility'] == 'public') == pub_ok26(row_pair26(y_)) for y_ in dsp26),
        'never_official_id': not any(y_['label'] == 'official_id' for y_ in dsp26) and sd26.get('official_id_rows') == 0,
        'T81': tot26.get('T81', {}).get('value') == [cnt26.get(c_, 0) for c_ in LR['class_order']] == exp26['T81']['value'],
        'not_cited_by_findings': not any(i_ in mrecs or i_ in lrecs for f_ in d['findings'] for i_ in f_['record_ids'])}
    X['X133'] = all(parts133.values())
    if not X['X133']:
        print('X133 parts:', parts133, file=sys.stderr)
    # X134: every listing against every roster hospital
    kept26, pubs26 = set(), set()
    for l_ in lrecs.values():
        for c_, h_ in hrecs.items():
            ne_, sh_, ke_ = cmp26(l_['fields'], h_['fields'])
            if ke_ or (ne_ and sh_):
                kept26.add((c_, l_['record_id']))
            if ne_ and sh_:
                pubs26.add((c_, l_['record_id']))
    public_pairs26 = {(m_['fields']['ccn'], m_['fields']['listing_record_id']) for m_ in mrecs.values()
                      if any(y_['visibility'] == 'public' for y_ in dsp26 if y_['record_id'] == m_['record_id'])}
    parts134 = {
        'roster_read': len(hrecs) == len(roster26) and len(lrecs) == DS26['population_total'],
        'pairs': kept26 == {(x_['ccn'], x_['listing_record_id']) for x_ in krows} == set(by_pair26),
        'public': pubs26 == public_pairs26 == {(x_['ccn'], x_['listing_record_id']) for x_ in krows if x_['visibility'] == 'public'}}
    X['X134'] = all(parts134.values())
    if not X['X134']:
        print('X134 parts:', parts134, file=sys.stderr)
for t in K['traps_must_not_appear']:
    v = X.get(t['id'])
    put(t['id'], v is True, 'not graded (no blocked list given)' if v is None else t['check'])

# seal checks
sums = open(os.path.join(B, 'SHA256SUMS')).read()
meta = json.load(open(os.path.join(B, 'export_meta.json')))
if REPLAY:
    put('S01', open(os.path.join(REPLAY, 'SHA256SUMS')).read() == sums and json.load(open(os.path.join(REPLAY, 'export_meta.json')))['seal'] == meta['seal'], 'replay SHA256SUMS and seal equal')
else:
    put('S01', False, 'no replay bundle given')
sealed = ''.join(open(os.path.join(B, p.split('  ', 1)[1])).read() for p in sums.splitlines())
host = os.uname().nodename
put('S02', host not in sealed and not re.search(r'\b2026-12-(1[89]|2\d)T\d\d:\d\d', sealed), 'no host name, no build-day timestamp inside sealed files')   # 20 to 29 added with key v0.13
zp = B.rstrip('/') + '.zip'
if os.path.exists(zp):
    infos = zipfile.ZipFile(zp).infolist()
    put('S03', all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in infos) and [i.filename for i in infos] == sorted(i.filename for i in infos), f'{len(infos)} zip entries')
else:
    put('S03', False, 'zip missing')

npass = sum(r['pass'] for r in res)
print(json.dumps({'key': K['key_id'], 'key_version': K['key_version'], 'passed': npass, 'of': len(res),
                  'failed': [r for r in res if not r['pass']], 'results': res}, indent=1))
sys.exit(0 if npass == len(res) else 1)
