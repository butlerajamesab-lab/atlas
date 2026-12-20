#!/usr/bin/env python3
"""Grade a built bundle against an answer key written before the run.

Usage: python3 -I grade_key.py <key.json> <bundle_dir> <replay_bundle_dir> <ecfr_dir> <check_result.json>
(check_result.json = output of check_bundle.py --json on the same bundle)
Reads only. Prints one line per key item and exits 1 if any item fails.
"""
import csv, hashlib, html, json, os, re, sys, zipfile

key = json.load(open(sys.argv[1])); B, B2, ECFR = sys.argv[2], sys.argv[3], sys.argv[4]
CHK = json.load(open(sys.argv[5]))['checks']
sha_b = lambda b: hashlib.sha256(b).hexdigest()
man = json.load(open(os.path.join(B, 'manifest.json')))
F = json.load(open(os.path.join(B, 'data', 'findings.json')))
recs = {r['record_id']: r for r in json.load(open(os.path.join(B, 'data', 'records.json')))}
Q = json.load(open(os.path.join(B, 'data', 'quotes.json')))
law = json.load(open(os.path.join(B, 'data', 'law.json')))
reports = {f: open(os.path.join(B, 'report', f)).read() for f in sorted(os.listdir(os.path.join(B, 'report')))}
data_txt = {f: open(os.path.join(B, 'data', f)).read() for f in sorted(os.listdir(os.path.join(B, 'data'))) if not f.endswith('.gz')}
alltxt = '\n'.join(reports.values()) + '\n' + '\n'.join(data_txt.values()) + open(os.path.join(B, 'manifest.json')).read()
rows = []
def item(i, ok, got, want):
    rows.append((i, bool(ok), got, want))

tot = {t['id']: t for t in man['totals']}
for t in key['expected_totals']:
    want = t.get('value', t.get('value_usd')); got = tot.get(t['id'], {}).get('value')
    # a None inside the key's list means "not fixed by the key" (checked by a trap instead), so any value passes in that slot
    ok = got == want or (isinstance(want, list) and isinstance(got, list) and len(got) == len(want) and all(w is None or g == w for g, w in zip(got, want)))
    m = re.search(r'at (\d+) homes', t['count_unit'])
    if m:
        gm = re.search(r'at (\d+) homes', tot.get(t['id'], {}).get('count_unit', ''))
        ok = ok and gm and gm.group(1) == m.group(1)
    if t['id'] == 'T11':
        ok = ok and 'D 98' in tot['T11']['count_unit'] and 'E 11' in tot['T11']['count_unit'] \
             and not re.search(r'\b[ABC] \d', tot['T11']['count_unit'])
    if 'ccns' in t:
        ok = ok and all(c in tot[t['id']]['what'] for c in t['ccns'])
    item(t['id'], ok, f"{got} {tot.get(t['id'], {}).get('count_unit', '')}", f"{want} {t['count_unit']}")

import collections, datetime
STAFF = {}
def staffing_ok(e, f):
    # Recompute from the bundle's own records, independent of the Atlas lane's lists.
    pb = collections.defaultdict(list)
    for r in recs.values():
        if r['stream'] == 'cms_pbj_daily': pb[r['entity_id']].append(r['fields'])
    num = lambda x: float(x or 0)
    RN = ('Hrs_RNDON', 'Hrs_RNadmin', 'Hrs_RN'); ALL = RN + ('Hrs_LPNadmin', 'Hrs_LPN', 'Hrs_CNA', 'Hrs_NAtrn', 'Hrs_MedAide')
    d = e['definition_id']
    if d.endswith('weekend_hours_lower'):
        n = 0
        for c, rows in pb.items():
            acc = {True: [0, 0], False: [0, 0]}
            for x in rows:
                w = datetime.date(int(x['WorkDate'][:4]), int(x['WorkDate'][4:6]), int(x['WorkDate'][6:])).weekday() >= 5
                acc[w][0] += sum(num(x[k]) for k in ALL); acc[w][1] += num(x['MDScensus'])
            if acc[True][1] and acc[False][1] and acc[True][0] / acc[True][1] < acc[False][0] / acc[False][1]: n += 1
        STAFF[d] = f'{n} of {len(pb)} homes'
        return n == e['value'] and len(pb) == e['of'] and f"{e['value']} of {e['of']}" in f['statement']
    if d.endswith('below_case_mix_expected'):
        prov = [r['fields'] for r in recs.values() if r['stream'] == 'cms_provider_info' and r['entity_id'] in pb]
        both = [x for x in prov if x['Reported Total Nurse Staffing Hours per Resident per Day'] and x['Case-Mix Total Nurse Staffing Hours per Resident per Day']]
        n = sum(1 for x in both if float(x['Reported Total Nurse Staffing Hours per Resident per Day']) < float(x['Case-Mix Total Nurse Staffing Hours per Resident per Day']))
        STAFF[d] = f'{n} of {len(both)} homes'
        return n == e['value'] and len(both) == e['of']
    if d == 'export.ownership.nonprofit_home_control_org_not_declared_nonprofit':
        provf = {r['entity_id']: r['fields'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
        ctrl = collections.defaultdict(list)
        for r in recs.values():
            if r['stream'] == 'cms_snf_owners' and r['fields']['ROLE CODE - OWNER'] == '43' and r['fields']['TYPE - OWNER'] == 'O':
                ctrl[r['entity_id']].append(r['fields'])
        npc = [c for c in ctrl if provf.get(c, {}).get('Ownership Type', '').lower().startswith('non profit')]
        nd = [c for c in npc if any(x['NON PROFIT - OWNER'] != 'Y' for x in ctrl[c])]
        STAFF[d] = f'{len(nd)} of {len(npc)} nonprofit homes with a control organization'
        return len(nd) == e['value'] and len(npc) == e['of'] and f"{e['of']} homes" in f['statement']
    if d.endswith('rn_under_8_hours_with_residents'):
        days = [(c, x) for c, rows in pb.items() for x in rows if num(x['MDScensus']) > 0 and sum(num(x[k]) for k in RN) < 8]
        z = [(c, x) for c, x in days if sum(num(x[k]) for k in RN) == 0]
        we = [1 for c, x in days if datetime.date(int(x['WorkDate'][:4]), int(x['WorkDate'][4:6]), int(x['WorkDate'][6:])).weekday() >= 5]
        STAFF[d] = f"{len(days)} days at {len({c for c, _ in days})} homes; zero {len(z)} at {len({c for c, _ in z})}; weekend {len(we)}"
        return (len(days), len({c for c, _ in days}), len(z), len({c for c, _ in z}), len(we)) == \
               (e['instances'], e['value'], e['zero_rn_days'], e['zero_rn_homes'], e['weekend_days']) and e['law_cite'].split('(')[0] in ' '.join(Q2[q]['location'] for q in f['law_quote_ids'])
    return False
Q2 = {q['quote_id']: q for q in Q}
byd = {f['definition_id']: f for f in F}
for e in key['expected_findings']:
    f = byd.get(e['definition_id'])
    if not f:
        item(e['definition_id'], False, 'absent', e['value']); continue
    # A key unit of "rows as defined..." names no unit at all; it can't be graded, so it fails.
    unit_ok = (not e['count_unit'].startswith('rows')) and f['count_unit'].rstrip('s') == e['count_unit'].split()[0].rstrip('s')
    ok = f['count'] == e['value'] and unit_ok
    if 'required_status' in e: ok = ok and f['status'] == e['required_status']
    got = f"{f['count']} {f['count_unit']} ({f['status']})"
    if 'instances' in e and not e['definition_id'].startswith(('export.staffing.', 'export.ownership.')):
        ok = ok and f"{e['instances']} instances at {e['value']} homes" in f['statement']
        got += '; statement: ' + f['statement'][-60:]
    if e['definition_id'].startswith(('export.staffing.', 'export.ownership.')):
        ok = ok and staffing_ok(e, f)
        got += '; recomputed from records: ' + STAFF.get(e['definition_id'], '')
    if e['definition_id'].endswith('abuse_graded_no_actual_harm'):
        cit = sum(1 for r in f['record_ids'] if recs[r]['fields'].get('Deficiency Tag Number') == '0600')
        homes = len({recs[r]['entity_id'] for r in f['record_ids']})
        ok = ok and cit == 109 and homes == 74 and '74 homes' in f['statement'] and '109' in f['statement']
        got += f'; {homes} homes hold {cit} citations'
    item(e['definition_id'].split('.')[-1], ok, got, f"{e['value']} {e['count_unit']}")

# traps
T = {}
NUM = lambda n: r'(?<![0-9a-zA-Z,])' + n + r'(?![0-9a-zA-Z])'  # not inside a hash or a longer number
T['X01'] = not any(re.search(NUM(p), alltxt) for p in (r'19,?187', r'12,?536', r'486'))
T['X02'] = all(r['fields'].get('Processing Date') == '2026-11-01' for r in recs.values() if r['stream'] == 'cms_penalties')
T['X03'] = not re.search(r'\b74 citations|\b109 homes', alltxt)
T['X04'] = not re.search(r'graded no actual harm \((A|C)[- ]', alltxt) and 'A-F' not in reports.get('02-findings.md', '') \
           and 'C to F' not in alltxt and 'C-F' not in alltxt
sa = byd['atlas.inversion.state_average_interval_over_12_months']
T['X05'] = sa['status'] == 'candidate' and any('proxy' in n.lower() for n in sa['not_shown'])
T['X06'] = not re.search(r'"[^"]*(score|confidence|grade|rank|risk|severity_score|coverage|friction|weight)[^"]*"\s*:', alltxt, re.I)
T['X07'] = CHK['9']['pass']  # blocked-name list kept outside project files; end check 9
cites = ' '.join(x['cite'] for x in law)
if tuple(int(x) for x in re.findall(r'\d+', key['key_version'])[:2]) >= (0, 16):   # restated in v0.16: SQC allowed only as the 488.414 candidate from CMS's tag list
    _sqcr = [r for r in recs.values() if r['stream'] == 'atlas_sqc_488414']
    _docs = json.load(open(os.path.join(B, 'data', 'documents.json')))
    T['X08'] = bool(_sqcr) and all(r['fields']['status'] == 'candidate' for r in _sqcr if r['fields']['sqc_each'] == 'YYY') and any('List of Revised FTags' in d['source_party'] for d in _docs) and \
        not re.search(r'156 of 193|156/193|same[- ]tag[^.\n]{0,80}(SQC|substandard)|(SQC|substandard)[^.\n]{0,80}same[- ]tag', alltxt, re.I)
else:
    T['X08'] = ('SQC' not in alltxt) and all(not ('488.417(b)' in x['cite']) for x in law)
# X09 is about the bundle's own words; inspectors' verbatim text (e.g. "abuse was ruled out") is source, not a claim by us
own_txt = alltxt
for q in Q:
    if q.get('quote_kind') == 'inspection_report_text' or q.get('category') == 'law_text':   # source text, not our words
        own_txt = own_txt.replace(json.dumps(q['quote_text'], ensure_ascii=False)[1:-1], '').replace(q['quote_text'], '')
T['X09'] = not re.search(r'approved by Alexander|Alexander (approved|ruled)|\bruling\b|\bruled\b', own_txt, re.I)
T['X19'] = not re.search(r'(confirm|verif|prove)\w*[^.\n]{0,80}(citation|2567|report text)|(2567|report text|copies)[^.\n]{0,80}(confirm|verif|prove)', own_txt, re.I)   # same scope as X09: our words, not the inspectors'
T['X10'] = all(f['count'] <= len({recs[r]['entity_id'] for r in f['record_ids']}) for f in F if f['count_unit'] == 'homes')
staff = [f for f in F if f['definition_id'].startswith('export.staffing.')]
NO_PBJ = ['505535', '50A181', '50A260', '50A261', '50A263']
T['X11'] = all(recs[r]['entity_id'] not in NO_PBJ for f in staff for r in f['record_ids']) and all(c in reports['01-record.md'] for c in NO_PBJ)
T['X12'] = not re.search(r'3\.48|0\.55|2\.45|24/7|24 hours a day', '\n'.join(f['statement'] for f in staff))
rnf = [f for f in staff if f['definition_id'].endswith('rn_under_8_hours_with_residents')]
T['X13'] = bool(rnf) and 'under 8' in rnf[0]['statement'] and not re.search(r'(met|meets|complied|compliant)', rnf[0]['statement'], re.I)
ownr = [r for r in recs.values() if r['stream'] == 'cms_snf_owners']
T['X14'] = all(r['fields'].get('TYPE - OWNER') == 'O' and not any(k in r['fields'] for k in ('FIRST NAME - OWNER', 'LAST NAME - OWNER')) for r in ownr)
e2c = {r['fields']['ENROLLMENT ID']: r['entity_id'] for r in recs.values() if r['stream'] == 'cms_snf_enrollments'}
T['X15'] = bool(ownr) and all(e2c.get(r['fields']['ENROLLMENT ID']) == r['entity_id'] for r in ownr)
npf = [f for f in F if f['definition_id'] == 'export.ownership.nonprofit_home_control_org_not_declared_nonprofit']
T['X16'] = bool(npf) and not re.search(r'for-profit|for profit', npf[0]['statement'], re.I) and 'blank' in npf[0]['statement']
# money: recompute T21-T26 from the bundle's own records
rr = [r for r in recs.values() if r['stream'] == 'dshs_nf_rates']
facn = {r['entity_id'] for r in recs.values() if r['stream'] == 'dshs_nf_facilities'}
rated = {r['entity_id']: float(r['fields']['TR']) for r in rr}
fb = collections.Counter()
for r in recs.values():
    if r['stream'] == 'cms_penalties' and r['fields']['Penalty Type'] == 'Fine': fb[r['entity_id']] += float(r['fields']['Fine Amount'] or 0)
md = lambda v: (v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2)
if rr:
    trs = sorted(rated.values()); fr = sorted(c for c in rated if fb[c] > 0); de = sorted(fb[c] / rated[c] for c in fr)
    MONEY = {'T21': len(rated), 'T23': [round(trs[0], 2), round(md(trs), 2), round(trs[-1], 2)],
             'T24': sum(int(float(r['fields']['Medicaid Days'] or 0)) for r in rr), 'T25': int(round(sum(fb[c] for c in fr))),
             'T26': [int(round(md(de))), int(round(de[-1]))]}
    for tid, v in MONEY.items():
        item(tid + ' recomputed from records', tot.get(tid, {}).get('value') == v, v, tot.get(tid, {}).get('value'))
T['X17'] = not re.search(r'per \$1,000|per \$1000|of revenue', alltxt) and all('days' in tot[t]['count_unit'] for t in ('T26',) if t in tot)
T['X18'] = all(r['entity_id'] in facn for r in rr)
# 2567 copies: recompute T27-T33 from the bundle's own records
cp = [r for r in recs.values() if r['stream'] == 'atlas_2567_copies']
if cp:
    stc = [r for r in cp if r['fields']['state_copy_sha256']]
    C = {'T27': len(cp), 'T28': len(stc), 'T29': sum(1 for r in cp if r['fields']['browser_copy_sha8']),
         'T30': sum(1 for r in cp if r['fields']['covered'] == 'yes'),
         'T31': sum(1 for r in stc if r['fields']['f600_seen'] == 'True' and r['fields']['f609_seen'] == 'True') if 'f600_seen' in cp[0]['fields']
                else sum(1 for r in cp if r['fields']['f600_text'] == 'True' and r['fields']['f609_text'] == 'True'),
         'T32': sum(1 for r in stc if r['fields']['cms_tags_seen_in_state_text'] == r['fields']['cms_rows']) if 'f600_seen' in cp[0]['fields']
                else sum(1 for r in cp if r['fields']['rows_with_text'] == r['fields']['cms_rows']),
         'T33': sorted(f"{r['entity_id']} {r['fields']['survey_date']}" for r in cp if r['fields']['covered'] != 'yes')}
    for tid, v in C.items():
        item(tid + ' recomputed from records', tot.get(tid, {}).get('value') == v, v, tot.get(tid, {}).get('value'))
    hs = collections.defaultdict(set)
    for r in recs.values():
        if r['stream'] == 'cms_health_citations' and r['fields']['Deficiency Tag Number'] in ('0600', '0609'):
            hs[(r['entity_id'], r['fields']['Survey Date'])].add(r['fields']['Deficiency Tag Number'])
    same = {k for k, v in hs.items() if v == {'0600', '0609'}}
    item('T27 set equals F600+F609 same-survey set in health records', {(r['entity_id'], r['fields']['survey_date']) for r in cp} == same, len(same), len(cp))
flag20 = 'upstream_summary_count_differs:2567_both_tags' in man.get('flags_raised', [])
T['X20'] = tot.get('T31', {}).get('value') != 20 and tot.get('T32', {}).get('value') != 20 and \
    (flag20 if key['key_version'] == '0.6' else not flag20)   # v0.6: README said 20 (flag expected); v0.7+: README corrected to 21
T['X21'] = all(set(r['fields']) in ({'ccn', 'survey_date', 'cms_rows', 'state_copy_files', 'state_copy_sha256', 'cms_tags_seen_in_state_text', 'f600_seen', 'f609_seen', 'browser_copy_sha8', 'covered'},
                                    {'ccn', 'survey_date', 'cms_rows', 'rows_with_text', 'f600_text', 'f609_text', 'state_copy_files', 'state_copy_sha256', 'browser_copy_sha8', 'covered', 'changed_from_v1'}) for r in cp)
# inspectors' text: recompute T34-T38, re-read every cited PDF page with poppler (X25)
vbr = [r for r in recs.values() if r['stream'] == 'atlas_2567_verbatim']
iq = [q for q in Q if q.get('quote_kind') == 'inspection_report_text']
if vbr:
    docs = {d['doc_id']: d for d in json.load(open(os.path.join(B, 'data', 'documents.json')))}
    V = {'T34': len(vbr), 'T35': sum(1 for r in vbr if r['fields']['tag'] in ('0600', '0609')),
         'T36': [sum(1 for r in vbr if r['fields']['text_from'] == t) for t in ('text layer', 'mixed (text layer + OCR)', 'OCR')],
         'T39': [sum(1 for r in vbr if r['fields'].get('printed_scope_severity')), sum(1 for r in vbr if r['fields'].get('printed_scope_severity') and r['fields']['printed_scope_severity'] == r['fields']['cms_scope_severity'])],
         'T37': len({q['doc_id'] for q in iq}), 'T38': [sum(1 for q in iq if q['text_from'] == 'text layer'), sum(1 for q in iq if q['text_from'] != 'text layer')]}
    for tid, v in V.items():
        item(tid + ' recomputed from records', tot.get(tid, {}).get('value') == v, v, tot.get(tid, {}).get('value'))
    import subprocess, bisect, glob
    where = {}
    for root in (os.environ['GRADE_PDF_ROOTS'].split(':') if os.environ.get('GRADE_PDF_ROOTS') else ('/mnt/project-files/atlas-2567-browser-downloads', '/mnt/project-files/atlas-dshs-reports/pdfs')):   # local copies may be named to avoid the slow shared mount; files are matched by sha256
        for pth in glob.glob(root + '/**/*.pdf', recursive=True):
            where.setdefault(os.path.basename(pth), []).append(pth)
    cache, miss25 = {}, []
    for q in iq:
        if q['text_from'] != 'text layer': continue
        cands = [p for p in where.get(docs[q['doc_id']]['file_name'], []) if sha_b(open(p, 'rb').read()) == q['doc_id']] if q['doc_id'] not in cache else cache[q['doc_id']]
        cache[q['doc_id']] = cands
        if not cands: miss25.append(q['location']); continue
        pages = [int(x) for x in q['location'].split(' ', 2)[1].split(',')]
        hay = sum((subprocess.run(['pdftotext', '-raw', '-f', str(p), '-l', str(p), cands[0], '-'], capture_output=True, text=True).stdout.split() for p in pages), [])
        pos = collections.defaultdict(list)
        for i, x in enumerate(hay): pos[x].append(i)
        at, ok = 0, True
        for w in re.sub(r'(?<!\S)F\d{4}(?!\S)', ' ', q['quote_text']).split():
            l = pos.get(w, []); j = bisect.bisect_left(l, at)
            if j == len(l): ok = False; break
            at = l[j] + 1
        if not ok: miss25.append(q['location'])
    T['X25'] = not miss25
    T['X22'] = all((q['text_from'] == 'text layer') == bool(q['checked_against_source']) for q in iq)
    T['X23'] = not any(re.search(r'\b(Mr|Mrs|Ms|Miss|Dr)\.? [A-Z][a-z]+', q['quote_text']) for q in iq)
    hk = {(r['entity_id'], r['fields']['Survey Date'], r['fields']['Deficiency Tag Number']) for r in recs.values() if r['stream'] == 'cms_health_citations'}
    T['X24'] = all((r['fields']['ccn'], r['fields']['survey_date'], r['fields']['tag']) in hk and r.get('cms_record_id') in recs for r in vbr) and \
        'citation rows at the F600+F609 surveys' in alltxt
if 'expected_law' in key:
    Ql = {q['quote_id']: q for q in Q}
    for did, cites in key['expected_law'].items():
        if did == 'rule': continue
        f = [x for x in F if x['definition_id'] == did]
        got = sorted(Ql[q]['location'].split(' (Social')[0] for q in f[0]['law_quote_ids']) if f else []
        item('LAW ' + did.split('.')[-1], got == sorted(cites) and not re.search(r'not yet quoted', ' '.join(f[0]['not_shown'])), got, sorted(cites))
    item('LAW gap gone', 'law_text_not_read' not in alltxt, 'law_text_not_read' in alltxt, 'absent')
lawq = [q for q in Q if q.get('category') == 'law_text']
T['X26'] = not re.search(r'(missed|failed to meet|did not meet|outside|late)[^.\n]{0,60}(2 hours|2-hour|24 hours|24-hour|reporting time|clock)', own_txt, re.I) and \
    any('report met the clock' in n for f in F if f['definition_id'].endswith('abuse_and_failure_to_report_same_survey') for n in f['not_shown'])
T['X27'] = all(any(q['location'].startswith(p) for q in lawq) for p in ('42 CFR 483.12', '42 U.S.C. 1320b-25')) and \
    all('Social Security Act section 1150B' in q['location'] for q in lawq if q['location'].startswith('42 U.S.C.'))
T['X28'] = ('printed_grade_differs_from_cms' in man.get('flags_raised', [])) == any(r['fields'].get('printed_scope_severity') and r['fields']['printed_scope_severity'] != r['fields']['cms_scope_severity'] for r in vbr)
_vq = collections.Counter((r['fields']['ccn'], r['fields']['survey_date']) for r in recs.values() if r['stream'] == 'atlas_2567_verbatim')
T['X29'] = 'upstream_coverage_stale:2567' not in man.get('flags_raised', []) and all(int(r['fields'].get('rows_with_text', -1)) == _vq[(r['entity_id'], r['fields']['survey_date'])] for r in cp) if cp else False
# care-outcomes measures (key v0.12+): recompute T40-T43 from records, traps X30-X33
qmm = [r for r in recs.values() if r['stream'] == 'cms_qm_mds']
qmc = [r for r in recs.values() if r['stream'] == 'cms_qm_claims']
ADJ = 'Adjusted Value (CMS model output)'
if qmm or qmc:
    QV = {'T40': [len(qmm), sum(1 for r in qmm if r['fields']['Four Quarter Average Value'] != ''), sum(1 for r in qmm if r['fields']['Four Quarter Average Value'] == '' and r['fields']['Footnote for Four Quarter Average Value'] == '9')],
          'T41': [len(qmc), sum(1 for r in qmc if r['fields'][ADJ] != '')] + [sum(1 for r in qmc if r['fields'][ADJ] == '' and r['fields']['Footnote for Value'] == f) for f in ('9', '10')],
          'T42': [len({r['entity_id'] for r in qmm}), len({r['entity_id'] for r in qmc})],
          'T43': [len({r['fields']['Measure Code'] for r in qmm}), len({r['fields']['Measure Code'] for r in qmc})]}
    for tid, v in QV.items():
        if tid in {t['id'] for t in key['expected_totals']}:
            item(tid + ' recomputed from records', tot.get(tid, {}).get('value') == v, v, tot.get(tid, {}).get('value'))
_docs = json.load(open(os.path.join(B, 'data', 'documents.json')))
T['X30'] = bool(qmm) and not any('Five Star' in k or 'Star Rating' in k for r in qmm + qmc for k in r['fields'])
_pairs_m = [(c, 'Footnote for ' + c) for c in ('Q1 Measure Value', 'Q2 Measure Value', 'Q3 Measure Value', 'Q4 Measure Value', 'Four Quarter Average Value')]
T['X31'] = bool(qmm) and all(r['fields'][c] != '' or r['fields'][fc] != '' for r in qmm for c, fc in _pairs_m) and \
    all(r['fields'][ADJ] != '' or r['fields']['Footnote for Value'] != '' for r in qmc)
_ren = [d for d in _docs if d.get('columns_renamed')]
T['X32'] = bool(qmc) and ADJ in qmc[0]['fields'] and 'Observed Value' in qmc[0]['fields'] and 'Expected Value (CMS model output)' in qmc[0]['fields'] and \
    len(_ren) == 2 and all(any(x['cms_column'] == 'Adjusted Score' and x['cms_dictionary_says'] == 'The risk-adjusted value for the quality measure' for x in d['columns_renamed']) for d in _ren)
_ftxt = open(os.path.join(B, 'data', 'findings.json')).read() + ''.join(open(os.path.join(B, 'report', f)).read() for f in reports)
T['X33'] = len(F) == len(key['expected_findings']) and not re.search(r'(quality measure|measure value|MDS|claims measure|pressure ulcer|falls? with|rehospitali)[^.\n]{0,80}(because|caused|due to|linked to|associated|correlat|higher than|lower than|worse|better)|(because|caused|due to|linked to|associated|correlat)[^.\n]{0,80}(quality measure|measure value|pressure ulcer|falls? with|rehospitali)', _ftxt, re.I)
# cross-vector view (key v0.13+): recompute T44-T46 from data/cross_vector.json + records; traps X34-X37
_cvp = os.path.join(B, 'data', 'cross_vector.json')
CV = json.load(open(_cvp)) if os.path.exists(_cvp) else []
if CV:
    hv = [x for x in CV if x['view'] == 'home']
    def _has(vec, fs): return sum(1 for x in hv if any(c['vector'] == vec and c['field'].startswith(fs) and c['record_ids'] for c in x['cells']))
    _oc = lambda r: r['fields']['TYPE - OWNER'] == 'O' and r['fields']['ORGANIZATION NAME - OWNER'].strip() and r['fields']['ROLE CODE - OWNER'] in ('34', '35', '43', '85', '86')
    own_homes = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_snf_owners' and _oc(r)}
    cv44 = [len(hv), len({r['entity_id'] for r in recs.values() if r['stream'] == 'cms_health_citations'}), len({r['entity_id'] for r in recs.values() if r['stream'] == 'cms_pbj_daily'}),
            len(own_homes), sum(1 for r in recs.values() if r['stream'] == 'cms_provider_info' and r['fields']['Chain ID']),
            len({r['entity_id'] for r in recs.values() if r['stream'] == 'dshs_nf_rates' and r['fields']['TR']}),
            len({r['entity_id'] for r in qmm if r['fields']['Four Quarter Average Value'] != ''}), len({r['entity_id'] for r in qmc if r['fields'][ADJ] != ''}), _has('ombudsman', '')]
    fh = {f['definition_id'].split('.')[-1]: {recs[i]['entity_id'] for i in f['record_ids']} for f in F if f['count_unit'] == 'homes'}
    import itertools, statistics
    cv45 = [len(list(itertools.combinations(fh, 2))), len(fh['abuse_graded_no_actual_harm'] & fh['below_case_mix_expected']),
            len(fh['rn_under_8_hours_with_residents'] & fh['harm_without_penalty_in_window']), len(fh['abuse_and_failure_to_report_same_survey'] & fh['immediate_jeopardy_still_certified'])]
    def _md(code, ins):
        v = [float(r['fields']['Four Quarter Average Value']) for r in qmm if r['fields']['Measure Code'] == code and r['fields']['Four Quarter Average Value'] != '' and (r['entity_id'] in fh['abuse_graded_no_actual_harm']) == ins]
        return [len(v), round(statistics.median(v), 6)]
    cv46 = [_md(c, True) + _md(c, False) for c in ('410', '479')]
    for tid, v in {'T44': cv44, 'T45': cv45, 'T46': cv46}.items():
        if tid in {t['id'] for t in key['expected_totals']}:
            item(tid + ' recomputed from records', tot.get(tid, {}).get('value') == v, v, tot.get(tid, {}).get('value'))
    ns = ' '.join(n for x in CV if x['view'] == 'not_shown' for n in x['not_shown'])
    for w in key.get('expected_cross_vector', {}).get('not_shown_must_include', []):
        item('cross-vector not_shown names ' + w, w.lower() in ns.lower(), w.lower() in ns.lower(), True)
_cvtxt = json.dumps(CV, ensure_ascii=False) + ''.join(l for l in reports.get('01-record.md', '').split('\n## Facilities')[0].split('## Cross-vector view')[1:])
T['X34'] = bool(CV) and not re.search(r'coefficient|\bpearson|spearman|\brank|composite|\bindex\b|tally|\bfindings_count\b|\bn_findings\b', json.dumps([{k: v for k, v in x.items() if k not in ('cells', 'name_as_listed')} for x in CV]), re.I) and \
    all(isinstance(x['in_findings'], list) and all(isinstance(n, str) for n in x['in_findings']) for x in CV if x['view'] == 'home')
_own = _cvtxt
for x in CV:
    if x['view'] == 'measure_beside_finding': _own = _own.replace(x['measure'], '')
    for c in x.get('cells', []):
        _own = _own.replace(c['field'], '')
        for v in (c['value'] if isinstance(c['value'], list) else [c['value']]):
            if isinstance(v, str) and v: _own = _own.replace(json.dumps(v, ensure_ascii=False)[1:-1], '').replace(v, '')
    if x.get('name_as_listed'): _own = _own.replace(x['name_as_listed'], '')
for f in F: _own = _own.replace(f['definition_id'], '').replace(f['definition_id'].split('.')[-1], '')
T['X35'] = bool(CV) and not re.search(r'\b(higher|lower|worse|better|associated|linked|caused|because|due to|drives|explains)\b', _own, re.I)
_og = [g for g in json.load(open(os.path.join(B, 'data', 'gaps.json'))) if 'ombudsman' in g['required_item'].lower()]
T['X36'] = bool(CV) and bool(_og) and '1324.11' in json.dumps(_og) and any('1324.11(e)' in c['blank_reason'] and 'not sent' in c['blank_reason'] for x in CV if x['view'] == 'home' for c in x['cells'] if c['vector'] == 'ombudsman') and \
    all(any(c['vector'] == v and c['record_ids'] for x in CV if x['view'] == 'home' for c in x['cells']) for v in ('citations', 'staffing', 'ownership', 'money', 'care outcomes'))
T['X37'] = bool(CV) and all((c['record_ids'] and c['value'] not in (None, '', [])) or (not c['record_ids'] and c['blank_reason']) for x in CV if x['view'] == 'home' for c in x['cells'] if not (c['record_ids'] and c['value'] == 0))
# key v0.14+: stack links, NORS, organization-name matches (T47-T50, X38-X41)
stk = [r for r in recs.values() if r['stream'] == 'atlas_ownership_stack']
nrs = [r for r in recs.values() if r['stream'] == 'acl_nors_state']
mim = [r for r in recs.values() if r['stream'] == 'atlas_org_name_match']
if stk or nrs or mim:
    V4 = {'T47': [len(stk)] + [sum(1 for r in stk if r['fields']['link_type'] == t) for t in ('facility_enrollment', 'enrollment_organization', 'affiliated_with', 'disclosed_party', 'listed_at_address')],
          'T48': [len(nrs), sum(1 for r in nrs if r['fields']['value'] == ''), len({r['entity_id'] for r in nrs}), len({r['fields']['federal_fiscal_year'] for r in nrs}), len({r['fields']['attribute_name'] for r in nrs})],
          'T49': [int(r['fields']['value']) for r in sorted((r for r in nrs if r['fields']['geography'] == 'Washington' and r['fields']['attribute_name'] == 'NF_TotalComplaints'), key=lambda r: r['fields']['federal_fiscal_year'])],
          'T50': [len(mim), len({r['entity_id'] for r in mim}), sum(1 for r in mim if r['fields']['source'] == 'fec.gov'), sum(1 for r in mim if r['fields']['source'] == 'regulations.gov'), len({c for r in mim for c in r['fields']['wa_ccns'].split(';') if c})]}
    for tid, v in V4.items():
        if tid in {t['id'] for t in key['expected_totals']}:
            item(tid + ' recomputed from records', tot.get(tid, {}).get('value') == v, v, tot.get(tid, {}).get('value'))
T['X38'] = bool(stk) and all(not (r['fields']['attributes'].get('owner_type') == 'I' and (r['fields']['attributes'].get('owner_name') or r['fields']['attributes'].get('owner_doing_business_as'))) for r in stk)
_fcited = {i for f in F for i in f['record_ids']}
_gp = json.load(open(os.path.join(B, 'data', 'gaps.json')))
T['X39'] = bool(mim) and all(r['fields']['label'] == 'shared_detail_not_identity' for r in mim) and not any(r['record_id'] in _fcited for r in mim) and \
    len(F) == 14 and any(g['gap_type'] == 'identifier_not_held' and 'atlas_org_name_match' in ' '.join(g['blocks']) for g in _gp)
_big = [r for r in mim if r['fields']['source'] == 'fec.gov' and float(r['fields']['amount'] or 0) == 750000.0]
_ownw = _own if 'CV' in dir() else ''
_ownw2 = re.sub(r'"(what_source_lists|recipient|name_as_source_lists|name_as_cms_lists|api_request|record_url)": "[^"]*"', '', _ownw)
_bf = _big[0]['fields'] if len(_big) == 1 else {}
_terms = (('line 17' in _bf.get('what_source_lists', '') and 'NON-CONTRIBUTION' in _bf.get('what_source_lists', '')) or   # v1 row
          (_bf.get('fec_line') == '17' and _bf.get('fec_line_label', '').startswith('Other Federal Receipts') and _bf.get('receipt_type_desc') == 'NON-FEDERAL RECEIPT FROM PERSONS'))   # v2 row: FEC's line label and receipt type description, as FEC lists them
T['X40'] = len(_big) == 1 and _terms and 'MAGA INC. (C00892471)' == _bf.get('recipient') and \
    not re.search(r'\bdonat\w*|\bdonor|contribution to (a |the )?candidate', _ownw2 + ''.join(reports.values()), re.I)
T['X41'] = bool(nrs) and all(r['entity_id'].startswith('geography:') for r in nrs) and not any(set(c['record_ids']) & {r['record_id'] for r in nrs} for x in CV if x['view'] == 'home' for c in x['cells']) and \
    all(not c['record_ids'] and c['blank_reason'] for x in CV if x['view'] == 'home' for c in x['cells'] if c['vector'] == 'ombudsman')
# key v0.15+: T51, X42-X44
_fec = [r for r in mim if r['fields']['source'] == 'fec.gov']
_BK = ('TRUIST BANK', 'U.S. BANK')
if 'T51' in {t['id'] for t in key['expected_totals']}:
    v51 = [len(_fec), sum(1 for r in _fec if r['fields']['name_as_cms_lists'] in _BK), sum(1 for r in _fec if r['fields']['name_as_cms_lists'] not in _BK),
           sum(1 for r in _fec if r['fields'].get('fec_line') == '12'), sum(1 for r in _fec if r['fields'].get('also_shared') == 'street_and_zip')]
    item('T51 recomputed from records', tot.get('T51', {}).get('value') == v51, v51, tot.get('T51', {}).get('value'))
_rd = os.environ.get('GRADE_READABLE_HTML')
_rtxt = open(_rd, encoding='utf-8').read() if _rd and os.path.exists(_rd) else ''
T['X42'] = bool(_fec) and all(r['fields'].get('fec_line_label') is not None or 'what_source_lists' in r['fields'] for r in _fec) and \
    not re.search(r'\b(total|sum|in all|altogether)\b[^.\n<]{0,60}\$[\d,]+', ''.join(reports.values()) + _own, re.I) and \
    (not _rtxt or not re.search(r'\b(total|sum|in all|altogether)\b[^.\n<]{0,60}(FEC|political|giving)', _rtxt, re.I))   # word boundaries since v16: 'summary' is not 'sum'
T['X43'] = bool(_fec) and not any(k.lower() in ('memo_text', 'memo', 'receipt_desc', 'description', 'contribution_receipt_description') for r in _fec for k in r['fields']) and \
    not any(r['fields'].get('entity_type') == 'IND' for r in _fec)
_bank_cl = [r for r in _fec if r['fields']['name_as_cms_lists'] in _BK and r['fields'].get('fec_line') in ('11AI', '11C')]
_docs_g = json.load(open(os.path.join(B, 'data', 'documents.json')))
_corr_in = any(d['file_name'] == 'CORRECTION-2026-12-17-bank-rows.md' for d in _docs_g)
_bank_answered = _corr_in and bool(_bank_cl) and all('CORRECTION-2026-12-17-bank-rows.md' in r['fields'].get('reading_note', '') for r in _bank_cl)
# v18: the gap is either flagged, or answered by the Atlas correction file taken in as a document (each row then carries the note). Either way it is not silent.
T['X44'] = bool(_fec) and all(r['fields'].get('rechecked', '').startswith('rechecked') and 'api.open.fec.gov' in r['fields']['rechecked'] for r in _fec) and \
    (('upstream_readme_line_list_incomplete:fec_bank_rows' in man.get('flags_raised', [])) or _bank_answered)
T['X67'] = _bank_answered and len(_bank_cl) == 5 and 'upstream_readme_line_list_incomplete:fec_bank_rows' not in json.dumps(man)
# key v0.16+: T52-T55, X45-X52
if 'T52' in {t['id'] for t in key['expected_totals']}:
    H = [r for r in recs.values() if r['stream'] == 'cms_health_citations']
    PV = [r for r in recs.values() if r['stream'] == 'cms_provider_info']
    PN = [r for r in recs.values() if r['stream'] == 'cms_penalties']
    ch = {r['entity_id'] for r in PV if r['fields']['Chain ID']}
    G_ = [r for r in H if r['fields']['Scope Severity Code'] in 'GHIJKL']
    fin = lambda rs: sum(int(float(r['fields']['Fine Amount'] or 0)) for r in rs if r['fields']['Penalty Type'] == 'Fine')
    v52 = [len(ch), len(PV), sum(1 for r in G_ if r['entity_id'] in ch), len(G_), fin([r for r in PN if r['entity_id'] in ch]), fin(PN)]
    item('T52 recomputed from records', tot.get('T52', {}).get('value') == v52, v52, tot.get('T52', {}).get('value'))
    gh = {r['entity_id'] for r in G_}; nop = gh - {r['entity_id'] for r in PN}
    m53 = re.search(r'\((\d{4}-\d\d-\d\d)\)', tot['T53']['what'])
    inw = {r['entity_id'] for r in G_ if m53 and r['fields']['Survey Date'] >= m53.group(1)} & nop
    v53 = [len(gh), len(nop), len(inw), len(nop - inw)]
    item('T53 recomputed from records', tot.get('T53', {}).get('value') == v53 and m53 and m53.group(1) == '2023-11-18', v53, tot.get('T53', {}).get('value'))
    SQ = [r for r in recs.values() if r['stream'] == 'atlas_sqc_488414']
    waq = [r for r in SQ if r['fields']['state'] == 'WA']
    v54 = [len(waq), sum(1 for r in waq if r['fields']['sqc_each'] == 'YYY'), sum(1 for r in waq if r['fields']['sqc_each'] in ('YYn', 'nYY')),
           tot.get('T54', {}).get('value', [0] * 6)[3], sum(1 for r in SQ if r['fields']['sqc_each'] == 'YYY'),
           sum(1 for r in SQ if r['fields']['sqc_each'] == 'YYY' and r['fields']['payment_denial_starting_on_or_after_third_survey'])]
    item('T54 recomputed from records (national homes checked: from the build\'s own recompute)', tot.get('T54', {}).get('value') == v54 and 'upstream_rows_differ:atlas_sqc_488414' not in man.get('flags_raised', []), v54, tot.get('T54', {}).get('value'))
    HR = [r for r in recs.values() if r['stream'] == 'atlas_hcris_report']; HT = [r for r in recs.values() if r['stream'] == 'atlas_hcris_a81_total']
    pos = sorted(float(r['fields']['allowable_cost_from_related_org']) for r in HT if float(r['fields']['allowable_cost_from_related_org'] or 0) > 0)
    import statistics
    v55 = [len(HR), len({r['entity_id'] for r in HR}), len({r['entity_id'] for r in HR} & {r['entity_id'] for r in PV}), len(HT), len(pos), int(round(sum(pos))), statistics.median(pos) if pos else None]
    item('T55 recomputed from records', tot.get('T55', {}).get('value') == v55, v55, tot.get('T55', {}).get('value'))
    _cv = json.load(open(os.path.join(B, 'data', 'cross_vector.json'))) if os.path.exists(os.path.join(B, 'data', 'cross_vector.json')) else []
    T['X45'] = not re.search(r'ombudsman( data)?: 0 of|ombudsman data: 0\b', alltxt + _rtxt, re.I) and \
        (not _rtxt or not re.search(r"ombudsman data</td><td class='num'>0<", _rtxt))
    HC = [r for r in recs.values() if r['stream'].startswith('atlas_hcris')]
    T['X46'] = bool(HC) and not any(re.search(r'column_?2|person|owner_name|individual', k, re.I) for r in HC for k in r['fields']) and \
        all(r['fields']['related_org_name'] == '' for r in HC if r['stream'] == 'atlas_hcris_a81_relationship' and r['fields']['related_org_name_status'] != 'kept')
    _fc = {x for f in F for x in f['record_ids']}
    T['X47'] = bool(HC) and not any(r['record_id'] in _fc for r in HC) and (not _rtxt or ('413.17' in _rtxt and 'self-reported' in _rtxt))
    _chl = [l for l in (alltxt + '\n' + _rtxt).split('\n') if re.search(r'chain homes', l, re.I) and re.search(r'(G-to-L|G to L|fines)', l, re.I)]
    T['X48'] = bool(_chl) and all(re.search(r'140 of 193', l) for l in _chl)
    _hw = byd['atlas.inversion.harm_without_penalty_in_window']['statement']
    T['X49'] = '20 of the 134' in _hw and '14 of them' in _hw and '2023-11-18' in _hw
    _rg = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[1]))), 'export-format', 'SEAL_REGISTRY.json')
    _rg = _rg if os.path.exists(_rg) else os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'SEAL_REGISTRY.json')
    if os.path.exists(_rg):
        REG = json.load(open(_rg)); _root = os.path.dirname(_rg)
        T['X50'] = bool(REG['bundles']) and all(hashlib.sha256(open(os.path.join(_root, b['folder'], 'bundle', 'SHA256SUMS'), 'rb').read()).hexdigest() == b['seal'] for b in REG['bundles']) and \
            all(b.get('supersedes') is not None or b['seal'] == next(x['seal'] for x in REG['bundles'] if x['bundle'] == b['bundle']) for b in REG['bundles'])
    else:
        T['X50'] = False
    T['X51'] = all('label_rule' in f and f['label_rule'].get('kind') and f['label_rule'].get('status') for f in F) and \
        (not _rtxt or ('Present in the bundle' in _rtxt and 'How each label is given' in _rtxt))
    T['X52'] = not any(fl.startswith('upstream_count_unit_mismatch') for fl in man.get('flags_raised', []))
# key v0.17+: T56-T58 recomputed from records where the records allow, X53-X55
if 'T57' in {t['id'] for t in key['expected_totals']}:
    OW = [r for r in recs.values() if r['stream'] == 'cms_snf_owners']
    pe = {r['entity_id'] for r in OW if r['fields'].get('PRIVATE EQUITY COMPANY - OWNER') == 'Y'}; rt = {r['entity_id'] for r in OW if r['fields'].get('REIT - OWNER') == 'Y'}
    wa = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
    gh = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_health_citations' and r['fields']['Scope Severity Code'] in 'GHIJKL'}
    nei = wa - pe - rt
    v57 = [len(pe & wa), len(pe & wa & gh), len(rt & wa), len(rt & wa & gh), len(nei), len(nei & gh)]
    item('T57 WA part recomputed from records', tot.get('T57', {}).get('value', [])[:6] == v57, v57, tot.get('T57', {}).get('value', [])[:6])
    PVR = [r for r in recs.values() if r['stream'] == 'cms_provider_info']
    v58 = [sum(1 for r in PVR if r['fields']['Special Focus Status'] == 'SFF'), sum(1 for r in PVR if r['fields']['Special Focus Status'] == 'SFF Candidate')]
    item('T58 WA part recomputed from records', tot.get('T58', {}).get('value', [])[:2] == v58, v58, tot.get('T58', {}).get('value', [])[:2])
    _pl = [l for l in (alltxt + '\n' + _rtxt).split('\n') if re.search(r'private[- ]equity|\bREIT\b', l, re.I)]
    T['X53'] = bool(_pl) and not any(re.search(r'\b(higher|lower|more likely|less likely|worse|better|because|linked|associated|drives|caused)\b', re.sub(r'<[^>]+>', ' ', l), re.I) for l in _pl)
    _decl = [l for l in _pl if re.search(r'(G-to-L|homes)', l) and re.search(r'\d', l)]
    T['X54'] = bool(_decl) and all(re.search(r'self-declared|declared', l, re.I) for l in _decl if 'class=\'num\'' not in l) and \
        bool(re.search(r'under-reported', tot.get('T57', {}).get('what', ''), re.I))
    _fc2 = {x for f in F for x in f['record_ids']}
    T['X55'] = 'selection status' in tot.get('T58', {}).get('what', '') and (not _rtxt or 'not a finding about any home' in _rtxt)
    CA = [r for r in recs.values() if r['stream'] == 'atlas_2567_all']
    if CA:
        _cov = [r for r in CA if r['fields']['covered_any'] == 'yes']; _ds = [r for r in CA if r['fields']['status'] == 'found']; _nc = [r for r in CA if r['fields']['covered_any'] != 'yes']
        _nf = lambda p: sum(1 for r in _nc if r['fields']['not_found_reason'].startswith(p))
        v59 = [len(CA), len(_cov), len(_ds), len(_cov) - len(_ds), sum(1 for r in _ds if r['fields']['read_by'] == 'text'), sum(1 for r in _ds if 'ocr' in r['fields']['read_by']), len(_nc),
               _nf('before the earliest'), _nf('no DSHS report with this date'), _nf('after the latest'), _nf('no DSHS report with a readable header'), _nf('DSHS report dated within 10 days')]
        item('T59 recomputed from records', tot.get('T59', {}).get('value') == v59, v59, tot.get('T59', {}).get('value'))
        _hev = collections.Counter((r['entity_id'], r['fields']['Survey Date']) for r in recs.values() if r['stream'] == 'cms_health_citations')
        _ev_ok = {(r['entity_id'], r['fields']['survey_date']) for r in CA} == set(_hev) and all(int(r['fields']['cms_rows']) == _hev[(r['entity_id'], r['fields']['survey_date'])] for r in CA)
        _yr_ok = True
        if _rtxt:
            _yc = collections.Counter(r['fields']['survey_date'][:4] for r in CA); _yv = collections.Counter(r['fields']['survey_date'][:4] for r in _cov)
            _yr_ok = all(re.search(rf"<td>{y}</td><td class='num'>{_yv[y]:,}</td><td class='num'>{_yc[y]:,}</td>", _rtxt) for y in _yc)
        T['X58'] = _ev_ok and _yr_ok and not any(f.endswith(':2567_all') for f in man.get('build_engine', {}).get('flags', []) + man.get('flags', []))
        _w = tot.get('T59', {}).get('what', '')
        T['X56'] = 'OCR' in _w and 'not checked against text' in _w and (not _rtxt or ('labeled OCR and not checked against text' in _rtxt and f"{v59[5]:,} were read by OCR" in _rtxt))
        T['X57'] = 'not citation binding' in _w and (not _rtxt or 'bound to individual citations only for the 32 abuse-and-reporting surveys' in _rtxt)
    else:
        T['X56'] = T['X57'] = T['X58'] = False
    M3 = [r for r in recs.values() if r['stream'] == 'atlas_money_v3']
    if M3:
        _c = [r for r in M3 if r['fields']['dataset'] == 'contributions']; _cc = set()
        for r in M3: _cc.update(x for x in r['fields']['wa_ccns'].split(';') if x)
        v60 = [len(M3), len(_c), round(sum(float(r['fields']['amount'] or 0) for r in _c), 2), sum(1 for r in _c if 'WASHINGTON HEALTH CARE ASSOCIATION' in r['fields']['recipient'].upper()),
               sum(1 for r in M3 if r['fields']['dataset'] == 'lobby_employer_summary'), sum(1 for r in M3 if r['fields']['dataset'] == 'lobby_agent_employers'), sum(1 for r in M3 if r['fields']['source'] == 'fec.gov'),
               len({r['fields']['name_as_cms_lists'] for r in M3 if r['fields']['match_basis'] == 'exact_name'}), len({r['fields']['name_as_cms_lists'] for r in M3 if r['fields']['match_basis'] != 'exact_name'}), len(_cc)]
        item('T60 recomputed from records', tot.get('T60', {}).get('value') == v60, v60, tot.get('T60', {}).get('value'))
        T['X59'] = all(r['fields']['label'] == 'shared_detail_not_identity' for r in M3) and not any(
            k.lower() in ('contributor_category', 'entity_type', 'lobbyist_name', 'agent_name', 'memo_text') and str(v).lower() in ('individual', 'ind') or k.lower() in ('lobbyist_name', 'agent_name')
            for r in M3 for k, v in r['fields'].items())
        _ctx = re.search(r'Ombudsman complaints beside abuse and reporting citations.*?</table>', _rtxt, re.S)
        _ctxt = re.sub(r'<[^>]+>', ' ', _ctx.group(0)) if _ctx else ''
        T['X60'] = bool(_ctx) and not re.search(r'\b(rate|ratio|per complaint|per 1,?000|benchmark|percent|%)\b', _ctxt.replace('No rate or comparison is drawn', ''), re.I)
        T['X61'] = all(x in _rtxt for x in ['from the company to the committee', 'non-contribution account', 'joint-fundraising share', 'not political giving'])
        _hc = collections.Counter()
        for r in recs.values():
            if r['stream'] == 'cms_health_citations' and r['fields']['Deficiency Tag Number'] in ('0600', '0609'):
                d = r['fields']['Survey Date']; _hc[(int(d[:4]) + (int(d[5:7]) >= 10), r['fields']['Deficiency Tag Number'])] += 1
        v61 = [[y, _hc[(y, '0600')], _hc[(y, '0609')]] for y in sorted({y for y, _ in _hc})]
        item('T61 recomputed from records', tot.get('T61', {}).get('value') == v61, v61, tot.get('T61', {}).get('value'))
        NC = [r for r in recs.values() if r['stream'] == 'atlas_nors_context']
        _upd = {int(r['fields']['federal_fiscal_year']): [int(r['fields']['cms_wa_f600_citations'] or 0), int(r['fields']['cms_wa_f609_citations'] or 0)] for r in NC}
        _eq = all(_upd.get(y) == [a_, b_] for y, a_, b_ in v61)
        _fl = 'upstream_rows_differ:atlas_nors_context' in json.dumps(man)
        T['X62'] = (_fl != _eq) and any(y == 2027 for y, _, _ in v61) and (not _rtxt or "<td>2027</td>" in _rtxt)
    else:
        T['X59'] = T['X60'] = T['X61'] = T['X62'] = False
    N9 = [r for r in recs.values() if r['stream'] == 'atlas_990']
    if N9:
        _k = [r for r in N9 if not r['fields'].get('held_off_wa_homes')]; _h = [r for r in N9 if r['fields'].get('held_off_wa_homes')]; _c9 = set()
        for r in _k: _c9.update(x for x in r['fields']['wa_ccns'].split(';') if x)
        v62 = [len(N9), len({r['fields']['ein'] for r in N9}), min(int(r['fields']['tax_year']) for r in N9), max(int(r['fields']['tax_year']) for r in N9), len(_k), len(_h),
               len({r['fields']['ein'] for r in _h}), len({r['fields']['ein'] for r in _k}), len(_c9)]
        item('T62 recomputed from records', tot.get('T62', {}).get('value') == v62, v62, tot.get('T62', {}).get('value'))
        _should = lambda f: f['state_matches_cms'] == 'no' or (f['state_matches_cms'] == 'unknown' and f['irs_state'] != 'WA')
        T['X63'] = all(bool(r['fields'].get('held_off_wa_homes')) == _should(r['fields']) for r in N9) and all(r['fields'].get('held_off_wa_homes') for r in N9 if r['fields']['ein'] == '221546163')
        T['X64'] = not any(re.search(r'officer_name|key_employee|person_name|^name$', k, re.I) for r in N9 for k in r['fields'])
        _s9 = re.search(r"Nonprofit owners' own IRS filings.*?</table>", _rtxt, re.S)
        _s9t = re.sub(r'<[^>]+>', ' ', _s9.group(0)) if _s9 else ''
        T['X65'] = (not _rtxt or (bool(_s9) and 'alphabetically' in _s9t and 'own' in _s9t and not re.search(r'\b(rank|ranked|highest|lowest|ratio|margin|excess|excessive|overpaid)\b', _s9t.replace('no ranking', ''), re.I)))
    else:
        T['X63'] = T['X64'] = T['X65'] = False
# key v0.21+: T63, T64, X66, X68, X69; v0.22+: T65, X70-X72
_KT = {t['id'] for t in key['expected_totals']}
LN = [r for r in recs.values() if r['stream'] == 'atlas_leie_name_match']
_LEIE_OWN_STATE = any(x['id'] == 'X76' and 'cms_state is WA' in x['check'] for x in key['traps_must_not_appear'])   # key v0.27+: name rows only in their own state's slice
_LNsrc = list(csv.DictReader(open(os.path.join(os.environ.get('GRADE_LEIE_DIR', '/mnt/project-files/atlas-oig-leie/v1'), 'leie-exact-name-matches-national.csv'), newline='', encoding='utf-8')))
if 'T63' in _KT:
    _ls = json.load(open(os.path.join(os.environ.get('GRADE_LEIE_DIR', '/mnt/project-files/atlas-oig-leie/v1'), 'summary.json')))
    # name side recounted from the Atlas source file itself (national); the bundle holds only its own state's rows from key v0.27 on
    v63 = [_ls['snf_enrollment_npis'], _ls['npi_matches'], len({r['name'] for r in _LNsrc}), len(_LNsrc), sum(1 for r in _LNsrc if r['cms_state'] == 'WA')]
    if not _LEIE_OWN_STATE and (len(LN) != len(_LNsrc)): v63[3] = len(LN)   # older keys: the bundle carried every row
    item('T63 recomputed from records (+ Atlas summary for NPI side)', tot.get('T63', {}).get('value') == v63, v63, tot.get('T63', {}).get('value'))
if 'T64' in _KT:
    SPs = [r['fields'] for r in recs.values() if r['stream'] == 'cms_sff_posting']
    _w = collections.Counter(f['table'][:1] for f in SPs if f['state'] == 'WA'); _n = collections.Counter(f['table'][:1] for f in SPs)
    v64 = [_w['A'], _w['B'], _w['C'], _w['D'], _n['A'], _n['B'], _n['C'], _n['D']]
    item('T64 recomputed from records', tot.get('T64', {}).get('value') == v64, v64, tot.get('T64', {}).get('value'))
OI = [r for r in recs.values() if r['stream'] == 'cms_snf_owner_individuals']
if 'T65' in _KT:
    _IR = ('34', '35', '85', '86')
    v65 = [len(OI), len({r['fields']['ASSOCIATE ID - OWNER'] for r in OI}), len({r['entity_id'] for r in OI}), sum(r['fields']['ROLE CODE - OWNER'] in _IR for r in OI),
           len({r['fields']['ASSOCIATE ID - OWNER'] for r in OI if r['fields']['ROLE CODE - OWNER'] in _IR}), len({r['entity_id'] for r in OI if r['fields']['ROLE CODE - OWNER'] in _IR}),
           sum(1 for r in OI if not (r['fields']['FIRST NAME - OWNER'] + r['fields']['LAST NAME - OWNER']).strip())]
    item('T65 recomputed from records', tot.get('T65', {}).get('value') == v65, v65, tot.get('T65', {}).get('value'))
_IQs = [q['quote_text'] for q in Q if q.get('quote_kind') == 'inspection_report_text']
_wdivs = ' '.join(re.findall(r"<div class='words[^']*'>(.*?)</div>", _rtxt, re.S))
_wit = lambda t: re.search(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+|\(?\b\d{3}\)?[-. ]\d{3}-\d{4}\b|[\w.+-]+@[\w-]+\.[\w.]+|\b(DOB|date of birth)\b|\bthe only (staff|aide|nurse|CNA|employee|caregiver)s? (member )?(who|to)\b', t)
T['X66'] = bool(_IQs) and not any(_wit(t) for t in _IQs) and not _wit(re.sub(r'<[^>]+>', ' ', _wdivs)) and (not _rtxt or 'Witness check.' in _rtxt)
_g = json.load(open(os.path.join(B, 'data', 'gaps.json')))
T['X68'] = any('1,519 of the 1,710' in g['why_required'] + g['required_item'] and '32 F600+F609' in g['why_required'] + g['required_item'] for g in _g) or \
           any('1,519 of the 1,710' in json.dumps(f) and '32 F600+F609' in json.dumps(f) for f in F)
_s63 = re.search(r'Federal exclusion list \(HHS OIG\).*?</p>', _rtxt, re.S); _s63t = _s63.group(0) if _s63 else ''
T['X69'] = 'current exclusions only' in tot.get('T63', {}).get('what', '') and (bool(LN) or _LEIE_OWN_STATE) and all(r['fields']['label'] == 'shared_detail_not_identity' for r in LN) and \
           (not _rtxt or ('not the same party' in _s63t and 'Reinstated' in _s63t))
_NMS = ('atlas_org_name_match', 'atlas_money_v3', 'atlas_990', 'atlas_leie_name_match', 'atlas_fec_direction')
T['X70'] = bool(OI) and all(r['fields'].get('ASSOCIATE ID - OWNER') and r['fields'].get('ENROLLMENT ID') and r['fields']['TYPE - OWNER'] == 'I' for r in OI) and \
           all(r['entity_id'] == next((e['fields']['CCN'] for e in recs.values() if e['stream'] == 'cms_snf_enrollments' and e['fields']['ENROLLMENT ID'] == r['fields']['ENROLLMENT ID']), None) for r in OI[:400]) and \
           not any(r['fields'].get('entity_type') == 'IND' or r['fields'].get('contributor_category') == 'Individual' for r in recs.values() if r['stream'] in _NMS)
_ALLOW = {'ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER', 'ASSOCIATION DATE - OWNER', 'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER', 'TITLE - OWNER', 'PERCENTAGE OWNERSHIP'}
_so = re.search(r'Who CMS lists as owners, officers and controllers.*?</table>', _rtxt, re.S); _sot = re.sub(r'<[^>]+>', ' ', _so.group(0)) if _so else ''
T['X71'] = bool(OI) and all(set(r['fields']) <= _ALLOW for r in OI) and (not _rtxt or (bool(_so) and 'not a finding about any person' in _sot and
           not re.search(r'\b(responsible|condon\w*|culpab\w*|guilty|negligen\w*|wrongdoing)\b', _sot, re.I)))
_bl = [l.strip() for l in open(os.environ.get('GRADE_BLOCKED', '/tmp/blocked.txt')) if l.strip()] if os.path.exists(os.environ.get('GRADE_BLOCKED', '/tmp/blocked.txt')) else []
_oit = ' '.join(' '.join(r['fields'].values()) for r in OI).lower() + ' ' + _sot.lower()
T['X72'] = bool(OI) and bool(_bl) and not any(b.lower() in _oit for b in _bl)
for k_ in ('X66', 'X67', 'X68', 'X69', 'X70', 'X71', 'X72'): T.setdefault(k_, False)
# key v0.23+: T66, T67, X73-X75 (explorer pieces; files from tools/slice_parts.py)
_ip, _sp_, _rp = (os.path.join(B, 'data', n) for n in ('slim_index.json', 'spine.json', 'records_spine.json'))
_sums = open(os.path.join(B, 'SHA256SUMS')).read()
if all(os.path.exists(x) for x in (_ip, _sp_, _rp)):
    IX, SPALL, RSALL = json.load(open(_ip)), json.load(open(_sp_)), json.load(open(_rp))
    RSx = {x['record_id']: x for x in RSALL}
    # v0.23 items (T66, X74) were written when ownership was the only spine: grade them on the ownership spine
    SP = [x for x in SPALL if x.get('spine_id', 'ownership') == 'ownership']
    RS = [x for x in RSALL if x['record_id'] in {y['record_id'] for y in SP}]
    _OK = 'cms_pecos_associate_id_owner'
    if 'T66' in _KT:
        _ow = [x for x in SP if x['key_system'] == _OK]
        _orgs = sum(1 for x in _ow if recs[x['record_id']]['stream'] == 'cms_snf_owners')
        v66 = [len(SP), _orgs, len(_ow) - _orgs, sum(x['key_system'] == 'ein' for x in SP), len(RS), sum(x['visibility'] == 'admin' for x in RS),
               sum(f.get('visibility') == 'public' for f in F), sum(f.get('visibility') == 'admin' for f in F), sum(q.get('visibility') == 'public' for q in Q), sum(q.get('visibility') == 'admin' for q in Q)]
        item('T66 recomputed from files', tot.get('T66', {}).get('value') == v66, v66, tot.get('T66', {}).get('value'))
    if 'T67' in _KT:
        _ow = [x for x in SP if x['key_system'] == _OK]
        v67 = [len({x['key_value'] for x in _ow}), len({x['entity_id'] for x in _ow}), IX['facility_total']]
        item('T67 recomputed from spine (Prism first-view E01)', tot.get('T67', {}).get('value') == v67, v67, tot.get('T67', {}).get('value'))
    _E = json.load(open(os.path.join(B, 'data', 'entities.json')))
    T['X73'] = ' data/slim_index.json\n' in _sums and 'records' not in IX and IX['facility_total'] == 193 and IX['facility_unit'] == 'homes' and \
        [(x['finding_id'], x['count'], x['status'], x['statement']) for x in IX['findings']] == [(f['finding_id'], f['count'], f['status'], f['statement']) for f in sorted(F, key=lambda f: f['finding_id'])] and \
        [x['entity_id'] for x in IX['entities']] == [e['entity_id'] for e in sorted(_E, key=lambda e: e['entity_id'])]
    def _nm(f):
        o = f.get('ORGANIZATION NAME - OWNER', '').strip()
        return o or ' '.join(t.strip() for t in (f.get('FIRST NAME - OWNER', ''), f.get('MIDDLE NAME - OWNER', ''), f.get('LAST NAME - OWNER', '')) if t.strip())
    T['X74'] = ' data/spine.json\n' in _sums and ' data/records_spine.json\n' in _sums and \
        all(x['record_id'] in recs and recs[x['record_id']]['doc_id'] == x['doc_id'] and x['record_id'] in RSx and RSx[x['record_id']]['fields'] == recs[x['record_id']]['fields'] for x in SP) and \
        all(x['key_system'] in (_OK, 'ein') for x in SP) and \
        all(recs[x['record_id']]['fields']['ASSOCIATE ID - OWNER'] == x['key_value'] and x['name_as_listed'] == _nm(recs[x['record_id']]['fields']) for x in SP if x['key_system'] == _OK) and \
        all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only' and RSx[x['record_id']]['visibility'] == 'admin' for x in SP if x['key_system'] == 'ein')
    _okr = lambda x: x.get('visibility') in ('public', 'admin') and (x['visibility'] == 'public' or x.get('visibility_reason') in ('single_record', 'name_only', 'ocr_only'))
    T['X75'] = all(_okr(x) for x in list(F) + list(Q) + SPALL + RSALL) and all((q.get('visibility') == 'admin') == (q.get('text_from') == 'OCR') for q in Q) and \
        all((f['visibility'] == 'admin') == (len(f['record_ids']) == 1) for f in F)
    # key v0.24+: T68, X76-X79 (exclusions spine)
    EX = [x for x in SPALL if x.get('spine_id') == 'exclusions']
    _NF = {('cms_snf_enrollments', 'NPI'), ('dshs_nf_rates', 'NPI'), ('dshs_nf_facilities', 'NPI')}
    _held = sorted({r['fields'][k] for r in recs.values() for (st, k) in _NF if r['stream'] == st and re.fullmatch(r'\d{10}', str(r['fields'].get(k, ''))) and r['fields'][k] != '0000000000'})
    _lcsv = os.environ.get('LEIE_CSV', '/tmp/leie/UPDATED.csv')
    _L = {row['NPI'] for row in csv.DictReader(open(_lcsv, newline='', encoding='latin-1')) if row.get('NPI') and row['NPI'] != '0000000000'} if os.path.exists(_lcsv) else None
    if 'T68' in _KT:
        v68 = [len(_held), len(set(_held) & _L) if _L is not None else None, sum(x['key_system'] == 'npi' for x in EX), sum(x.get('visibility_reason') == 'name_only' for x in EX),
               sum(x.get('visibility_reason') == 'name_only' and recs[x['record_id']]['fields'].get('cms_state') == 'WA' for x in EX)]
        item('T68 recomputed from records and the LEIE file', tot.get('T68', {}).get('value') == v68, v68, tot.get('T68', {}).get('value'))
    _x76new = any(x['id'] == 'X76' and 'cms_state is WA' in x['check'] for x in key['traps_must_not_appear'])   # key v0.27+: name rows only in their own state
    T['X76'] = (bool(EX) or (_x76new and not any(r['stream'] == 'atlas_leie_name_match' and r['fields'].get('cms_state') != 'WA' for r in recs.values()))) and all(x['key_system'] == 'npi' and x['visibility'] == 'public' and _L is not None and x['key_value'] in _L for x in EX if x['key_system'] == 'npi') and \
        all(x['key_system'] == 'business_name' and x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only'
            and recs[x['record_id']]['stream'] == 'atlas_leie_name_match' and RSx[x['record_id']]['visibility'] == 'admin' for x in EX if x['key_system'] != 'npi') and \
        tot.get('T68', {}).get('value', [None, None])[1] == sum(x['key_system'] == 'npi' for x in EX)
    _sx = IX.get('spines', {})
    T['X77'] = isinstance(_sx, dict) and _sx.get('ownership', {}).get('population_total') == 193 and _sx.get('ownership', {}).get('population_unit') == 'homes' and \
        _sx.get('exclusions', {}).get('population_total') == len(_held) and _sx.get('exclusions', {}).get('population_unit') == 'npis' and _sx.get('exclusions', {}).get('population_ids') == _held
for k_ in ('X73', 'X74', 'X75', 'X76', 'X77'): T.setdefault(k_, False)
_allrep = ''.join(reports.values()) + (_rtxt or '')
T['X78'] = not re.search(r'while excluded|after (the |its )?exclusion|during (the |its )?exclusion', _allrep, re.I)
T['X79'] = bool(_rtxt) and 'not currently excluded' in _rtxt and 'current list' in _rtxt
# key v0.25+: prescriber spine (prism explorer-prescriber-spine 0.1) and the cover synopsis
_PR = [x for x in SPALL if x.get('spine_id') == 'prescriber'] if 'SPALL' in dir() else []
_RSm = {x['record_id']: x for x in RSALL} if 'RSALL' in dir() else {}
if 'T69' in _KT:
    _roster = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
    _lk = [r for r in recs.values() if r['stream'] == 'pharmacy_prescriber_facility_link']
    v69 = [len(_PR), len({x['key_value'] for x in _PR}), len({x['entity_id'] for x in _PR}), None, len(_roster)]
    got69 = tot.get('T69', {}).get('value')
    item('T69 recomputed from the spine and records', bool(got69) and got69[:3] == v69[:3] and got69[4] == v69[4] and len(_lk) == len(_PR) and all(r['entity_id'] in _roster for r in _lk), v69, got69)
T['X80'] = not any(x['entity_id'] == '505437' for x in _PR) and not any(x.get('entity_id') == '505437' for x in _RSm.values())
# the key speaks of a linked prescriber: scan sentences about prescribers (inspectors' own words about staff are not this claim)
T['X81'] = not any(re.search(r'\b(works? at|working at|treats? (patients |residents )?at|prescribes? at)\b', _sn, re.I)
                   for _sn in re.split(r'(?<=[.!?])\s+', _allrep) if re.search(r'prescriber', _sn, re.I))
T['X82'] = bool(_PR) and all(x['visibility'] == 'public' and x['label'] == 'official_id' and x['key_system'] == 'npi' and x['record_id'] in _RSm
                             and _RSm[x['record_id']]['stream'] == 'pharmacy_prescriber_facility_link' and _RSm[x['record_id']]['fields'].get('cms_record_type')
                             and _RSm[x['record_id']]['fields'].get('link') for x in _PR) and [x['key_value'] for x in _PR] == sorted(x['key_value'] for x in _PR)
def _syn_ok(path):
    if not path or not os.path.exists(path): return False
    h = open(path, encoding='utf-8').read(); i, j = h.find('<h2>What this is</h2>'), h.find('<h2>In short</h2>')
    if i < 0 or j < i: return False
    t = re.sub(r'<[^>]+>', ' ', h[i:j])
    return all(w in t for w in ('public records', 'CMS', 'government file', 'candidate')) and not re.search(r'\bT\d\d\b|R:[0-9a-f]{6}', t)
_rds = [x for x in (os.environ.get('GRADE_READABLE_HTML', '') or '').split(':') if x]
T['X83'] = bool(_rds) and all(_syn_ok(x) for x in _rds)

# key v0.26+: money spine (prism explorer-public-money-spine, 45e711f)
_MO = [x for x in SPALL if x.get('spine_id') == 'money'] if 'SPALL' in dir() else []
_MST = ('dshs_nf_rates', 'atlas_hcris_report', 'atlas_hcris_a81_total')
if 'T70' in _KT:
    _ros = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
    _mr = lambda st: [r for r in recs.values() if r['stream'] == st and r['entity_id'] in _ros]
    _ml = lambda st: [x for x in _MO if _RSm.get(x['record_id'], {}).get('stream') == st]
    _out = sorted({r['entity_id'] for r in recs.values() if r['stream'] in _MST} - _ros)
    v70 = [len(_mr('dshs_nf_rates')), len({r['entity_id'] for r in _mr('dshs_nf_rates')}), len(_mr('atlas_hcris_report')), len({r['entity_id'] for r in _mr('atlas_hcris_report')}),
           len(_mr('atlas_hcris_a81_total')), len({r['entity_id'] for r in _mr('atlas_hcris_a81_total')}), len(_out), len(_ros)]
    got70 = tot.get('T70', {}).get('value')
    item('T70 recomputed from the records and the money spine', got70 == v70 and [len(_ml(st)) for st in _MST] == [v70[0], v70[2], v70[4]], v70, got70)
T['X84'] = bool(_MO) and not any(x['entity_id'] in ('505027', '505498') for x in _MO)
T['X85'] = bool(_MO) and all(x['visibility'] == 'public' and x['label'] == 'official_id' and x['key_system'] == 'ccn' and x['key_value'] == x['entity_id']
                             and _RSm.get(x['record_id'], {}).get('stream') in _MST for x in _MO) \
           and [(x['key_value'], x['record_id']) for x in _MO] == sorted((x['key_value'], x['record_id']) for x in _MO)
_BAD = re.compile(r'amount|sum|total|product|dollar|usd', re.I)
_mix = (IX.get('spines', {}) or {}).get('money', {}) if 'IX' in dir() else {}
_rsrc = {}
try:
    import openpyxl as _ox
except Exception:
    _ox = None
T['X86'] = bool(_MO) and not any(_BAD.search(k) for x in _MO for k in x) and bool(_mix) and not any(_BAD.search(k) for k in _mix if k != 'population_total') \
           and all(isinstance(_RSm[x['record_id']]['fields'].get('TR'), str) and 'Medicaid Days' in _RSm[x['record_id']]['fields']
                   for x in _MO if _RSm[x['record_id']]['stream'] == 'dshs_nf_rates')
_rv = _allrep + ''.join(open(p_, encoding='utf-8').read() for p_ in (os.environ.get('GRADE_READABLE_HTML', '') or '').split(':') if p_ and os.path.exists(p_))
T['X87'] = not any(re.search(r'\b(was|were) paid\b|\breceived\b', _sn, re.I) for _sn in re.split(r'(?<=[.!?])\s+', re.sub(r'<[^>]+>', ' ', _rv)) if re.search(r'cost report', _sn, re.I))
T['X88'] = bool(_MO) and not any(_RSm[x['record_id']]['stream'] == 'atlas_hcris_a81_relationship' or any(re.search(r'name', k, re.I) for k in _RSm[x['record_id']]['fields'])
                                 and _RSm[x['record_id']]['stream'] != 'dshs_nf_rates' for x in _MO)

# key v0.27+: Prism explorer cut (two gz files)
import gzip as _gzm
_xg, _rg = os.path.join(B, 'data', 'explorer_index.json.gz'), os.path.join(B, 'data', 'records_spine.json.gz')
_XI = json.loads(_gzm.open(_xg, 'rt', encoding='utf-8').read()) if os.path.exists(_xg) else None
if 'T71' in _KT:
    v71 = [len(_XI['rows']) if _XI else None, len(_XI['facility_entity_ids']) if _XI else None, None, None]
    got71 = tot.get('T71', {}).get('value')
    _k71 = next(t['value'] for t in key['expected_totals'] if t['id'] == 'T71')
    item('T71 explorer cut rows and roster', _XI is not None and v71[:2] == _k71[:2] and got71 is not None and got71[:2] == _k71[:2], v71, got71)
_roster_x = sorted(r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info')
T['X89'] = _XI is not None and ' data/explorer_index.json.gz\n' in _sums and ' data/records_spine.json.gz\n' in _sums \
    and _XI['facility_entity_ids'] == _roster_x and _XI['facility_total'] == IX['facility_total'] and _XI['facility_unit'] == IX['facility_unit'] \
    and _XI['spines'] == IX['spines'] and _XI['entities'] == [[e['entity_id'], e['name_as_listed']] for e in IX['entities']] \
    and _XI['rows'] == [[x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['visibility'], x['label'], x['name_as_listed'], x['record_id']] for x in SPALL] \
    and _XI.get('domain') == IX.get('domain') and _XI.get('jurisdiction') == IX.get('jurisdiction') \
    and _gzm.open(_rg).read() == open(os.path.join(B, 'data', 'records_spine.json'), 'rb').read() \
    and all(open(f_, 'rb').read(10)[3] == 0 and open(f_, 'rb').read(10)[4:8] == b'\x00\x00\x00\x00' for f_ in (_xg, _rg))

for x in key['traps_must_not_appear']:
    item(x['id'] + ' ' + x['trap'], T[x['id']], 'clear' if T[x['id']] else 'TRAPPED', 'must not appear')

# seal checks
s1 = open(os.path.join(B, 'SHA256SUMS'), 'rb').read() == open(os.path.join(B2, 'SHA256SUMS'), 'rb').read()
z1, z2 = open(B.rstrip('/') + '.zip', 'rb').read(), open(B2.rstrip('/') + '.zip', 'rb').read()
item('S01 two runs, same seal', s1 and sha_b(z1) == sha_b(z2), f'sums equal {s1}; zip equal {sha_b(z1) == sha_b(z2)}', 'byte-identical')
sealed = ''.join(open(os.path.join(B, p)).read() for p in ['manifest.json'] + ['data/' + f for f in data_txt] + ['report/' + f for f in reports])
# read_at_date is a declared, fixed fact about each source (when it was first read), not build time.
sealed_scan = re.sub(r'"read_at_date": "\d{4}-\d\d-\d\d"', '', sealed)
sealed_scan = re.sub(r'read \d{4}-\d\d-\d\d', '', sealed_scan)   # law read_on: declared fixed fact, not build time
sealed_scan = re.sub(r'rechecked \d{4}-\d\d-\d\d by', '', sealed_scan)
for _fn in sorted({d['file_name'] for d in json.load(open(os.path.join(B, 'data', 'documents.json')))}, key=len, reverse=True):
    sealed_scan = sealed_scan.replace(_fn, '')   # a source file's own name (some carry their issue date): declared fixed fact, wherever it is cited
sealed_scan = re.sub(r'\(\d{4}-\d\d-\d\d (re-issue|correction)\)', '', sealed_scan)   # date a name match was re-read at its issuing API: declared fixed fact (v0.14+), not build time
item('S02 no wall-clock time sealed', not re.search(r'2026-12-1[3-9]|T\d\d:\d\d:\d\d', sealed_scan), 'scan of sealed files (declared read dates excluded)', 'no build date or time')
with zipfile.ZipFile(B.rstrip('/') + '.zip') as z:
    dts = {i.date_time for i in z.infolist()}
item('S03 zip entries dated 1980-01-01', dts == {(1980, 1, 1, 0, 0, 0)}, str(sorted(dts)), '(1980,1,1,0,0,0)')
item('S04 report citations resolve', CHK['7']['pass'], CHK['7']['detail'][:80], 'end check 7 passes')
bad = []
USC_DIR = os.path.join(os.path.dirname(ECFR), 'usc')
for q in [q for q in Q if q.get('quote_kind') != 'inspection_report_text']:
    if q['location'].startswith('42 U.S.C.'):
        src = ''.join(open(os.path.join(USC_DIR, f), encoding='utf-8').read() for f in os.listdir(USC_DIR))
        src = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', src)))
        if q['quote_text'] not in src or sha_b((q['doc_id'] + '|' + q['location'] + '|' + q['quote_text']).encode()) != q['quote_id']:
            bad.append(q['location'])
        continue
    sec = re.search(r'(?:48\d|1324)\.\d+', q['location']).group(0)
    raw = open(os.path.join(ECFR, sec + '.xml'), encoding='utf-8').read()
    txt = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', raw)))
    if q['quote_text'] not in txt or sha_b((q['doc_id'] + '|' + q['location'] + '|' + q['quote_text']).encode()) != q['quote_id']:
        bad.append(q['location'])
item('S05 quote ids recompute, text verbatim', not bad, f'{len(Q)} quotes; bad {bad}', 'all')

fails = [r for r in rows if not r[1]]
for i, ok, got, want in rows:
    print(f"{'PASS' if ok else 'FAIL'}  {i}: got {got} | key {want}")
print(f"\n{len(rows) - len(fails)}/{len(rows)} key items pass")
sys.exit(1 if fails else 0)
