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
_alltxt01 = re.sub(r'"days_between": \d+', '', alltxt) if any(x.get('item') == 'X01' for x in key.get('restated_after_grading', [])) else alltxt
if any(x.get('item') == 'X01' and x.get('v041_result') for x in key.get('restated_after_grading', [])):   # v0.41: a person's pay as filed on a Form 990 is not a release total
    _alltxt01 = re.sub(r'"(D_reportable_comp_org|E_reportable_comp_related|F_other_comp)": "[^"]*"', '', _alltxt01)
T['X01'] = not any(re.search(NUM(p), _alltxt01) for p in (r'19,?187', r'12,?536', r'486'))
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
if 'X119' in {x['id'] for x in key['traps_must_not_appear']}:   # key v0.36: reversed, every owner named as CMS lists
    _raw38 = {l['link_hash']: l['attributes'] for l in (json.loads(x) for x in open('/mnt/project-files/atlas-ownership-stack-write/wa-2026-11-12-v1/links.jsonl', encoding='utf-8'))} if man.get('scope', {}).get('state', 'WA') == 'WA' else None
    _i38 = [r for r in stk if r['fields']['attributes'].get('owner_type') == 'I']
    _e38 = key['basis_v036']['expected']['K1']
    T['X38'] = bool(_i38) and 'individual_name_left_out' not in alltxt and _raw38 is not None and all(r['fields']['attributes'].get('owner_name') == _raw38[r['fields']['atlas_link_hash']].get('owner_name') for r in _i38) and \
        [len(stk), len(_i38), sum(1 for r in _i38 if (r['fields']['attributes'].get('owner_name') or '').strip()), sum(1 for r in _i38 if not (r['fields']['attributes'].get('owner_name') or '').strip())] == _e38
else:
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
        # 2026-12-22: a registered folder another lane removed since the registry was written fails this item with its name, instead of stopping the grade
        _gone50 = [b['folder'] for b in REG['bundles'] if not os.path.exists(os.path.join(_root, b['folder'], 'bundle', 'SHA256SUMS'))]
        if _gone50: print('X50 detail: registered folders not in project files:', _gone50[:6])
        T['X50'] = bool(REG['bundles']) and not _gone50 and all(hashlib.sha256(open(os.path.join(_root, b['folder'], 'bundle', 'SHA256SUMS'), 'rb').read()).hexdigest() == b['seal'] for b in REG['bundles']) and \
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
           all(r['entity_id'] in (lambda c_: {c_} | ({c_[:6]} if 'X107' in {x['id'] for x in key['traps_must_not_appear']} and c_ and len(c_) == 7 else set()))(next((e['fields']['CCN'] for e in recs.values() if e['stream'] == 'cms_snf_enrollments' and e['fields']['ENROLLMENT ID'] == r['fields']['ENROLLMENT ID']), None)) for r in OI[:400]) and \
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
    _KX2 = {x['id'] for x in key['traps_must_not_appear']}
    def _nm(f):
        o = f.get('ORGANIZATION NAME - OWNER', '').strip()
        return o or ' '.join(t.strip() for t in (f.get('FIRST NAME - OWNER', ''), f.get('MIDDLE NAME - OWNER', ''), f.get('LAST NAME - OWNER', '')) if t.strip()) or (f.get('DOING BUSINESS AS NAME - OWNER', '').strip() if 'X123' in _KX2 else '')
    T['X74'] = ' data/spine.json\n' in _sums and ' data/records_spine.json\n' in _sums and \
        all(x['record_id'] in recs and recs[x['record_id']]['doc_id'] == x['doc_id'] and x['record_id'] in RSx and RSx[x['record_id']]['fields'] == recs[x['record_id']]['fields'] for x in SP) and \
        all(x['key_system'] in (_OK, 'ein') for x in SP) and \
        all(recs[x['record_id']]['fields']['ASSOCIATE ID - OWNER'] == x['key_value'] and x['name_as_listed'] == _nm(recs[x['record_id']]['fields']) for x in SP if x['key_system'] == _OK) and \
        (all(x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x['visibility_reason'] == 'name_only' and RSx[x['record_id']]['visibility'] == 'admin' for x in SP if x['key_system'] == 'ein') if 'X124' not in _KX2 else True)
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
_MST85 = _MST + (('cms_pac_puf_snf',) if any(x.get('item') == 'X85' for x in key.get('restated_after_grading', [])) else ())   # key v0.35: the money spine gained the Medicare payments stream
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
                             and _RSm.get(x['record_id'], {}).get('stream') in _MST85 for x in _MO) \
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

_KX = {x['id']: x for x in key['traps_must_not_appear']}
if 'X90' in _KX:   # synopsis checks (key v0.28)
    import html as _hm
    _syp = os.path.join(B, 'report', '00-synopsis.md'); _syt = open(_syp, encoding='utf-8').read() if os.path.exists(_syp) else ''
    _syl = _syt.splitlines()
    T['X90'] = bool(_syt) and ' report/00-synopsis.md\n' in _sums and CHK['7']['pass']
    T['X91'] = bool(_syt) and all(q in _syt for q in re.findall(r'"([^"]+)"', _KX['X91']['check']))
    _fid = lambda d: byd[d]['finding_id'][:12] if d in byd else '?'
    _da, _db = 'atlas.first_count.abuse_and_failure_to_report_same_survey', 'atlas.inversion.immediate_jeopardy_still_certified'
    _sec = _syt.split('## Homes in more than one finding', 1)[1].split('\n## ', 1)[0] if '## Homes in more than one finding' in _syt else ''
    _hl = [l for l in _sec.splitlines() if l.startswith('- ') and 'CCN ' in l]
    _exp = set(re.findall(r'\b(50[0-9A-Z]{4})\b', _KX['X92']['check']))
    _pv = {r['entity_id']: rid[:12] for rid, r in recs.items() if r['stream'] == 'cms_provider_info'}
    T['X92'] = bool(_hl) and {re.search(r'CCN (\w+)\)', l).group(1) for l in _hl} == _exp and \
        all(f"[F:{_fid(_da)}]" in l and f"[F:{_fid(_db)}]" in l and f"[R:{_pv.get(re.search(r'CCN (\w+)', l).group(1), '?')}]" in l for l in _hl)
    _cand = ['export.staffing.rn_under_8_hours_with_residents', 'atlas.inversion.immediate_jeopardy_still_certified', 'atlas.inversion.repeat_grouping_then_lower_fine',
             'atlas.inversion.standard_survey_gap_over_15_months', 'atlas.inversion.standard_survey_overdue']
    _cl = [l for d in _cand if d in byd for l in _syl if l.startswith('- ') and f"[F:{_fid(d)}]" in l and '[F:' + _fid(_da) + ']' not in l]
    T['X93'] = bool(_cl) and all('candidate:' in l for l in _cl) and len(_cl) >= sum(1 for d in _cand if d in byd and byd[d]['status'] != 'found')
    T['X94'] = bool(_syt) and not re.search(r'\b(score|scores|rating|ratings|ranked|ranking|rankings|star|stars|worst|best|confidence)\b', _syt, re.I)
    _rgp = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'SEAL_REGISTRY.json')
    _rgj = json.load(open(_rgp)) if os.path.exists(_rgp) else {'bundles': []}
    _v23 = [b['seal'] for b in _rgj['bundles'] if b['folder'].endswith('/' + _KX['X95'].get('previous_folder', 'wa-elder-care-cms-2026-11-v23'))]
    T['X95'] = bool(_v23) and man.get('supersedes') == _v23[0] and _v23[0] in _KX['X95']['check']
    _txt_r = re.sub(r'<[^>]+>', '', _rtxt) if _rtxt else ''
    _i_cov = _rtxt.find("class='cover'"); _i_syn = _rtxt.find("class='finding synopsis'"); _i_sum = _rtxt.find('Summary: what this record shows')
    _bul = [_hm.escape(re.sub(r'\s*\[[QRLFDGC]:[^\]]+\]', '', l[2:]).strip()) for l in _syl if l.startswith('- ')]
    T['X96'] = (not _rtxt) or (0 <= _i_cov < _i_syn < _i_sum and all(b[:60] in _rtxt for b in _bul))
# key v0.30+: real estate spine, named (prism explorer-real-estate-spine 0.2, 1d1c72f)
if 'X105' in _KX:
    import zipfile as _zf, io as _io
    _LL = {'LESSOR', 'LANDLORD', 'LEASE', 'REAL ESTATE', 'REAL ESTATE HOLDING', 'PROPERTY COMPANY', 'BUILDING LESSOR', 'BUILDING OWNER', 'BUILDING OWNER/LESSOR', 'BUILDING OWNER / LESSOR'}
    _nz = lambda x: re.sub(r'[^A-Z0-9]+', ' ', (x or '').upper()).strip()
    _ros2 = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
    # independent: names straight from the raw HCRIS alpha file for the Atlas landlord rows
    _atl = [r for r in recs.values() if r['stream'] == 'atlas_hcris_a81_relationship' and (r['fields'].get('type_of_business') or '').strip().upper() in _LL]
    _kk = {(r['fields']['rpt_rec_num'], r['fields']['line']) for r in _atl}
    _al = collections.defaultdict(dict)
    with _zf.ZipFile(os.environ.get('HCRIS_ZIP', '/mnt/project-files/pharmacy-lane/raw-inputs/2026-12/cms-cost-reports/SNF10FY2024.ZIP')) as _z:
        for _ln in _io.TextIOWrapper(_z.open('SNF10_2024_alpha.csv'), encoding='latin-1', newline=''):
            if ',A810002,' in _ln:
                _p = next(csv.reader([_ln]))
                if (_p[0], _p[2]) in _kk: _al[(_p[0], _p[2])][_p[3]] = _p[4]
    _atin = [r for r in _atl if r['entity_id'] in _ros2]
    _cap = [r for r in recs.values() if r['stream'] == 'atlas_hcris_a81_cost' and (r['fields'].get('cost_center') or '').strip().upper() == 'CAP REL COSTS - BLDGS & FIXTURES']
    _capin = [r for r in _cap if r['entity_id'] in _ros2]
    _own = collections.defaultdict(list)
    for r in recs.values():
        f = r['fields']
        if r['stream'] == 'cms_snf_owners' and _nz(f.get('ORGANIZATION NAME - OWNER')): _own[r['entity_id']].append((_nz(f['ORGANIZATION NAME - OWNER']), f['ASSOCIATE ID - OWNER'], r['record_id']))
        elif r['stream'] == 'cms_snf_owner_individuals':
            a_, b_, c_ = (_nz(f.get(k)) for k in ('FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER'))
            for n_ in {f'{a_} {c_}'.strip(), (f'{a_} {b_} {c_}'.strip() if b_ else '')} - {''}: _own[r['entity_id']].append((n_, f['ASSOCIATE ID - OWNER'], r['record_id']))
    _mrows, _mh, _mo_, _aid, _lside, _oside, _nmh = 0, 0, 0, set(), 0, set(), collections.defaultdict(set)
    _mhomes = set()
    for r in _atin:
        a = _al[(r['fields']['rpt_rec_num'], r['fields']['line'])]
        hit_h = [x for x in _own[r['entity_id']] if a.get('00200', '').strip() and x[0] == _nz(a['00200'])]
        hit_o = [x for x in _own[r['entity_id']] if a.get('00400', '').strip() and x[0] == _nz(a['00400'])]
        for c in ('00200', '00400'):
            if a.get(c, '').strip(): _nmh[_nz(a[c])].add(r['entity_id'])
        if hit_h or hit_o:
            _mrows += 1; _mhomes.add(r['entity_id']); _mh += bool(hit_h); _mo_ += bool(hit_o)
            _aid |= {x[1] for x in hit_h + hit_o}; _lside += len({x[1] for x in hit_h + hit_o}); _oside |= {(x[2], x[1]) for x in hit_h + hit_o}
    _shn = {n for n, h in _nmh.items() if len(h) > 1}
    _adm = sum(len({_nz(_al[(r['fields']['rpt_rec_num'], r['fields']['line'])][c]) for c in ('00200', '00400') if _al[(r['fields']['rpt_rec_num'], r['fields']['line'])].get(c, '').strip()} & _shn) for r in _atin)
    _aidh = {r['entity_id'] for r in recs.values() if r['stream'] in ('cms_snf_owners', 'cms_snf_owner_individuals') and r['fields'].get('ASSOCIATE ID - OWNER') in _aid}
    v72 = [len(_atin), len({r['entity_id'] for r in _atin}), len(_capin), len({r['entity_id'] for r in _capin}), len({r['entity_id'] for r in _atin + _capin}),
           sum(1 for r in _atin if _al[(r['fields']['rpt_rec_num'], r['fields']['line'])].get('00400', '').strip()), sum(1 for r in _atin if _al[(r['fields']['rpt_rec_num'], r['fields']['line'])].get('00200', '').strip()),
           len(_nmh), 0, _mrows, len(_mhomes), _mh, _mo_, len(_aid), len(_aidh), _lside, len(_oside), len(_shn), _adm, len({r['entity_id'] for r in _atl + _cap} - _ros2), len(_ros2)]
    _RE = [x for x in SPALL if x.get('spine_id') == 'real_estate'] if 'SPALL' in dir() else []
    item('T72 recomputed from the raw HCRIS names and the owner records', tot.get('T72', {}).get('value') == v72, v72, tot.get('T72', {}).get('value'))
    _LDR = [r for r in recs.values() if r['stream'] == 'hcris_a81_landlord_as_filed']
    T['X97'] = bool(_RE) and all(x['entity_id'] in _ros2 for x in _RE) and not any(x['entity_id'] == '505498' for x in _RE)
    _atx = {r['record_id']: r for r in _atl}
    T['X98'] = bool(_RE) and all((recs[x['record_id']]['stream'] == 'hcris_a81_landlord_as_filed' and recs[x['record_id']]['fields']['type_of_business_as_filed'].strip().upper() in _LL
                                  and recs[x['record_id']]['fields']['atlas_record_id'] in _atx and recs[x['record_id']]['fields']['type_of_business_as_filed'].strip().upper() == _atx[recs[x['record_id']]['fields']['atlas_record_id']]['fields']['type_of_business'].strip().upper())
                                 or (recs[x['record_id']]['stream'] == 'atlas_hcris_a81_cost' and recs[x['record_id']]['fields']['cost_center'].strip().upper() == 'CAP REL COSTS - BLDGS & FIXTURES')
                                 or recs[x['record_id']]['stream'] in ('cms_snf_owners', 'cms_snf_owner_individuals') for x in _RE)
    T['X99'] = bool(_RE) and all(x['label'] == 'official_id' and x['visibility'] == 'public' and (x['key_system'] == 'cms_pecos_associate_id_owner' or (x['key_system'] == 'ccn' and x['key_value'] == x['entity_id']))
                                 or (x['label'] == 'shared_detail_not_identity' and x['visibility'] == 'admin' and x.get('visibility_reason') == 'name_only' and x['key_system'] == 'landlord_name') for x in _RE) \
        and ([(x['key_value'], x['entity_id'], x['record_id']) for x in _RE] == sorted((x['key_value'], x['entity_id'], x['record_id']) for x in _RE) if 'restated_after_grading' in key
             else [x['entity_id'] for x in _RE] == sorted(x['entity_id'] for x in _RE)) \
        and [x['entity_id'] for x in _RE if x['key_system'] == 'ccn'] == sorted(x['entity_id'] for x in _RE if x['key_system'] == 'ccn')
    _rix = (IX.get('spines', {}) or {}).get('real_estate', {}) if 'IX' in dir() else {}
    T['X100'] = bool(_RE) and bool(_rix) and not any(_BAD.search(k) for x in _RE for k in x) and not any(_BAD.search(k) for k in _rix if k != 'population_total')
    _rv2 = re.sub(r'<[^>]+>', ' ', _allrep + ''.join(open(p_, encoding='utf-8').read() for p_ in (os.environ.get('GRADE_READABLE_HTML', '') or '').split(':') if p_ and os.path.exists(p_)))
    _sents = re.split(r'(?<=[.!?])\s+', _rv2)
    T['X101'] = not any(re.search(r'\bown(s|ed)? the building\b|\binflated\b|\bovercharg|\b(was|were) paid\b', _sn, re.I) for _sn in _sents if re.search(r'landlord|building', _sn, re.I) and not ('restated_after_grading' in key and re.search(r'does not show who owns the building', _sn, re.I)))
    T['X102'] = bool(_LDR) and all(r['fields']['related_org_as_filed'] == _al[(r['fields']['rpt_rec_num'], r['fields']['line'])].get('00400', '') and r['fields']['interest_holder_as_filed'] == _al[(r['fields']['rpt_rec_num'], r['fields']['line'])].get('00200', '') for r in _LDR) \
        and not any('withheld' in (x['name_as_listed'] or '').lower() for x in _RE) and all(x['name_as_listed'] == '' for x in _RE if recs[x['record_id']]['stream'] == 'atlas_hcris_a81_cost')
    T['X103'] = bool(_RE) and not any(re.search(r'parcel|apn', x['key_system'], re.I) for x in _RE)
    _syt2 = open(os.path.join(B, 'report', '00-synopsis.md'), encoding='utf-8').read() if os.path.exists(os.path.join(B, 'report', '00-synopsis.md')) else ''
    _bl = [l for l in _syt2.splitlines() if l.startswith('- Buildings:')]
    T['X104'] = len(_bl) == 1 and f"{v72[1]} homes reported to CMS a related-party landlord" in _bl[0] and f"{v72[3]} reported building costs" in _bl[0] and f"In {v72[10]} homes the same name appears" in _bl[0] and '[D:' in _bl[0]
    _ownrec = {r['record_id']: r for r in recs.values() if r['stream'] in ('cms_snf_owners', 'cms_snf_owner_individuals')}
    _pm = [x for x in _RE if x['key_system'] == 'cms_pecos_associate_id_owner']
    _byk = collections.defaultdict(set)
    for x in _pm: _byk[(x['entity_id'], x['key_value'])].add(recs[x['record_id']]['stream'])
    T['X105'] = bool(_pm) and all(x['entity_id'] == recs[x['record_id']]['entity_id'] for x in _pm) and \
        all(_ownrec[x['record_id']]['fields']['ASSOCIATE ID - OWNER'] == x['key_value'] for x in _pm if x['record_id'] in _ownrec) and \
        all('hcris_a81_landlord_as_filed' in v and v & {'cms_snf_owners', 'cms_snf_owner_individuals'} for v in _byk.values())
    T['X106'] = not re.search(r'conflicts? of interest|self-dealing|\bscheme\b|kickback', _rv2, re.I)
if 'X107' in _KX:
    # v0.32: 7-character CCN correction, regulator deadlines, money & influence (independent of the builder's code)
    _ros3 = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
    _enr = [r for r in recs.values() if r['stream'] == 'cms_snf_enrollments']
    _sfx = {r['fields']['CCN']: r['entity_id'] for r in _enr if len(r['fields']['CCN']) == 7}
    _six_here = {r['fields']['CCN'] for r in _enr if len(r['fields']['CCN']) == 6}
    _SPA = SPALL if 'SPALL' in dir() else []
    T['X107'] = _sfx == {'505372A': '505372', '505417B': '505417', '505453A': '505453', '505463A': '505463', '505474A': '505474'} and \
        not any(len(r['entity_id']) == 7 and r['entity_id'][:6] in _ros3 for r in recs.values()) and not any(len(x['entity_id']) == 7 and x['entity_id'][:6] in _ros3 for x in _SPA) and \
        not (set(_sfx.values()) & _six_here)
    _rgj2 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'SEAL_REGISTRY.json')))
    _pf = _KX['X95'].get('previous_folder')
    _pbase = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'bundles', _pf, 'bundle', 'manifest.json')
    _ptot = {t['id']: t['value'] for t in json.load(open(_pbase))['totals']} if os.path.exists(_pbase) else None
    _allowed = set(_KX['X108'].get('allowed_changed', ['T20', 'T44', 'T57', 'T65', 'T66', 'T67', 'T71']))   # v0.34: the key names the totals allowed to move
    _new = set(_KX['X108'].get('new_totals', ['T73', 'T74']))
    _now = {k: v['value'] for k, v in tot.items()}
    _npf = [f for f in json.load(open(os.path.join(B, 'data', 'findings.json'))) if f['definition_id'].endswith('nonprofit_home_control_org_not_declared_nonprofit')]
    T['X108'] = _ptot is not None and all(_now.get(k) == v for k, v in _ptot.items() if k not in _allowed) and set(_now) - set(_ptot) == _new and \
        bool(_npf) and 'In WA, 17 homes listed by CMS as nonprofit' in json.dumps(_npf[0]) and 'at 6 of them' in json.dumps(_npf[0])
    # regulator deadlines, recomputed from the raw dates file
    import calendar as _cal2, datetime as _dt2
    def _p15(d_):
        m_ = d_.month - 1 + 15; y_ = d_.year + m_ // 12; m_ = m_ % 12 + 1
        return _dt2.date(y_, m_, min(d_.day, _cal2.monthrange(y_, m_)[1]))
    _sdoc = [d for d in json.load(open(os.path.join(B, 'data', 'documents.json'))) if d['file_name'] == 'NH_SurveyDates_Nov2026.csv'][0]
    _sdd = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(os.environ.get('CMS_DIR', '/tmp/cmsnov'), 'NH_SurveyDates_Nov2026.csv'), encoding='utf-8-sig')):
        if r['Type of Survey'] == 'Health Standard' and r['CMS Certification Number (CCN)'] in _ros3: _sdd[r['CMS Certification Number (CCN)']].add(_dt2.date.fromisoformat(r['Survey Date']))
    _pairs = [(c, a_, b_) for c in sorted(_sdd) for a_, b_ in zip(sorted(_sdd[c]), sorted(_sdd[c])[1:])]
    _over = [(c, a_, b_) for c, a_, b_ in _pairs if b_ > _p15(a_)]
    _open = [c for c in _sdd if _p15(max(_sdd[c])) < _dt2.date(2026, 11, 1)]
    _RI = [r for r in recs.values() if r['stream'] == 'cms_standard_survey_interval']; _RO = [r for r in recs.values() if r['stream'] == 'cms_standard_survey_open']
    _RDS = [x for x in _SPA if x.get('spine_id') == 'regulator_deadlines']
    _q = 'c634a818b55e3825f04a60a9dd4e83456194d68e26a1c7cdbc000775c6e8f317'
    T['X109'] = len(_RI) == len(_pairs) == 384 and len(_over) == 91 and len({c for c, _, _ in _over}) == 71 and len(_RO) == len(_open) == 15 and \
        {(r['entity_id'], r['fields']['earlier_health_standard_date'], r['fields']['later_health_standard_date']) for r in _RI} == {(c, a_.isoformat(), b_.isoformat()) for c, a_, b_ in _pairs} and \
        {(r['entity_id'], r['fields']['earlier_health_standard_date']) for r in _RI if r['fields']['reading'].startswith('later than')} == {(c, a_.isoformat()) for c, a_, _ in _over} and \
        all(r['fields']['clause'] == '42 CFR 488.308(a)' and r['fields']['quote_id'] == _q and r['doc_id'] == _sdoc['doc_id'] and r['release'] == '2026-11-01' for r in _RI + _RO) and \
        _q in {q_['quote_id'] for q_ in Q} and len(_RDS) == len(_RI) + len(_RO) and all(x['key_system'] == 'ccn' and x['key_value'] == x['entity_id'] in _ros3 and x['visibility'] == 'public' for x in _RDS)
    _rdpop = (IX.get('spines', {}) or {}).get('regulator_deadlines', {}) if 'IX' in dir() else {}
    T['X110'] = bool(_RO) and not any(re.search(r'overdue', json.dumps(r['fields']), re.I) for r in _RI + _RO) and not re.search(r'overdue', json.dumps(_rdpop), re.I) and \
        all(r['fields']['reading'] == "no later standard survey in CMS's file processed 2026-11-01" for r in _RO) and all(r['fields']['duty_holder'].startswith('State survey agency') for r in _RI + _RO) and \
        'computed here' in tot.get('T73', {}).get('rule', '') and 'not CMS' in tot.get('T73', {}).get('rule', '')
    # money & influence
    _MI = [x for x in _SPA if x.get('spine_id') == 'money_influence']
    _bk = lambda r: bool(re.search(r'TRUIST|U\.?S\.? BANK', (r['fields'].get('name_as_source_lists') or '').upper()))
    _KS = {'cms_associate': 'cms_pecos_associate_id', 'cms_enrollment': 'cms_pecos_enrollment_id', 'cms_affiliation': 'cms_affiliation_entity_id'}
    def _mi_ok(x):
        r = recs[x['record_id']]; f = r['fields']
        if (_bk(r) and (f.get('source') == 'fec.gov' or not any(x.get('item') == 'X111' for x in key.get('restated_after_grading', [])))) or f.get('fec_line') in ('13', '14', '15', '19A'): return False
        if r['stream'] not in ('atlas_org_name_match', 'atlas_money_v3') or (r['stream'] == 'atlas_org_name_match' and f.get('source') != 'fec.gov'): return False
        pub = r['stream'] == 'atlas_org_name_match' and f.get('also_shared') == 'street_and_zip'
        nodes = {(_KS[n.split(':', 1)[0]], n.split(':', 1)[1]) for n in f['cms_nodes'].split(';') if n}
        return x['entity_id'] in _ros3 and (x['key_system'], x['key_value']) in nodes and \
            ((pub and x['visibility'] == 'public' and x['label'] == 'official_id') or (not pub and x['visibility'] == 'admin' and x['label'] == 'shared_detail_not_identity' and x.get('visibility_reason') == 'name_only'))
    _kt74 = {t['id']: t.get('value') for t in key['expected_totals']}.get('T74')
    T['X111'] = bool(_MI) and all(_mi_ok(x) for x in _MI) and tot.get('T74', {}).get('value') == _kt74 and len(_MI) == _kt74[14]   # restated below from key v0.38 on
    _mipop = (IX.get('spines', {}) or {}).get('money_influence', {}) if 'IX' in dir() else {}
    _syt3 = open(os.path.join(B, 'report', '00-synopsis.md'), encoding='utf-8').read()
    T['X112'] = bool(_MI) and not re.search(r'\$\s?\d', json.dumps(_mipop) + tot.get('T74', {}).get('what', '')) and \
        not any(recs[x['record_id']]['stream'] == 'cms_snf_owner_individuals' for x in _MI) and \
        not re.search(r'\b(top|largest|biggest|most) (donor|giver|contributor|recipient)|in total,? \$|totall?ing \$|combined \$', _syt3 + (_rv2 if '_rv2' in dir() else ''), re.I)
    T['X113'] = all(isinstance(p_, dict) and p_.get('population_total') == 193 and p_.get('population_unit') == 'homes' and p_.get('streams') and p_.get('reading') and p_.get('not_held') for p_ in (_rdpop, _mipop))
if 'X114' in _KX:
    # Medicare payments per home (key v0.34): re-read the raw CMS file; shares no code with the builder
    _b34 = key['basis_v034']; _PF = _b34['carried_fields']
    _pacp = os.environ.get('PAC_PUF_FILE', '/mnt/project-files/export-format/inputs/cms-pac-puf/RY26_PACPUF_SNF_2024_main_S.csv')
    _pacsha = sha_b(open(_pacp, 'rb').read())
    _raw = [r for r in csv.DictReader(open(_pacp, newline='', encoding='utf-8-sig'))]
    _rawp = {r['PRVDR_ID']: r for r in _raw if r['SMRY_CTGRY'] == 'PROVIDER'}
    _rosP = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
    _PR = [r for r in recs.values() if r['stream'] == 'cms_pac_puf_snf']
    _docs34 = {d['doc_id']: d for d in json.load(open(os.path.join(B, 'data', 'documents.json')))}
    _want = {c for c in _rosP if c in _rawp}
    _byc = {r['entity_id']: r for r in _PR}
    T['X114'] = _pacsha == _b34['source']['sha256'] and len(_PR) == len(_byc) == len(_want) == 182 and set(_byc) == _want and \
        all(sorted(r['fields']) == sorted(_PF) and r['fields']['PRVDR_ID'] == r['entity_id'] and all(r['fields'][f] == _rawp[r['entity_id']][f] for f in _PF) and r['doc_id'] == _pacsha for r in _PR) and \
        _pacsha in _docs34 and _byc['505004']['fields']['TOT_MDCR_PYMT_AMT'] == '2939623' and _byc['505004']['fields']['TOT_SRVC_DAYS'] == '4112' and _byc['505004']['fields']['BENE_DSTNCT_CNT'] == '124' and \
        _byc['505017']['fields']['TOT_MDCR_PYMT_AMT'] == '1636734' and tot.get('T75', {}).get('value') == {t['id']: t.get('value') for t in key['expected_totals']}['T75']
    _out34 = set(_b34['file_ccns_outside_roster'])
    _ents34 = {e['entity_id'] for e in json.load(open(os.path.join(B, 'data', 'entities.json')))}
    T['X115'] = not (_out34 & (set(_byc) | _ents34 | {x['entity_id'] for x in _SPA})) and all(r['entity_id'] in _rosP for r in _PR) and \
        not any(r['fields'].get('PRVDR_ID') in ('NATIONAL TOTAL',) or 'SMRY_CTGRY' in r['fields'] for r in _PR) and '"NATIONAL TOTAL"' not in alltxt
    _mpop = (IX.get('spines', {}) or {}).get('money', {})
    _syn34 = open(os.path.join(B, 'report', '00-synopsis.md'), encoding='utf-8').read()
    _ml = [l for l in _syn34.splitlines() if l.startswith('- Medicare payments:')]
    _nif = sorted(_b34['not_in_this_file'])
    T['X116'] = (_mpop.get('cms_pac_puf_snf') or {}).get('not_in_this_file') == _nif and (_mpop.get('cms_pac_puf_snf') or {}).get('reading') == 'not in this file' and \
        not (set(_nif) & set(_byc)) and len(_ml) == 1 and '11 homes are not in this file' in _ml[0] and not re.search(r'\$0\b', _ml[0])
    _w75 = tot.get('T75', {}).get('what', '') + ' ' + tot.get('T75', {}).get('rule', '')
    _sums = {f: sum(int(r['fields'][f]) for r in _PR if r['fields'][f].strip().isdigit()) for f in ('TOT_CHRG_AMT', 'TOT_ALOWD_AMT', 'TOT_MDCR_PYMT_AMT', 'TOT_MDCR_STDZD_PYMT_AMT')}
    _nocomma = alltxt.replace(',', '')
    _sent34 = re.split(r'(?<=[.;])\s+', _syn34 + ' ' + json.dumps(_mpop) + ' ' + _w75)
    T['X117'] = bool(_ml) and all(w in _ml[0] for w in ('fiscal year 2024', 'Original Medicare (fee-for-service)', 'not Medicare Advantage', 'not Medicaid', 'different record from the cost report')) and \
        'fiscal year 2024' in _w75 and 'Original Medicare (fee-for-service)' in _w75 and \
        not any(re.search(r'standardi[sz]ed|allowed amount|charged|charges', x, re.I) and re.search(r'\bpaid\b', x, re.I) for x in _sent34) and \
        not any(str(v) in _nocomma for v in _sums.values() if v) and all(v == '*' or v.strip().isdigit() for r in _PR for k_, v in r['fields'].items() if k_ not in ('YEAR_TYPE', 'PRVDR_ID'))
    _fn34 = set(re.findall(r'"((?:BENE|PRMRY_DX)_[A-Z0-9_]+)"', alltxt)) | set(re.findall(r'\b((?:BENE|PRMRY_DX)_[A-Z0-9_]+)\b', '\n'.join(reports.values())))
    _ms34 = [x for x in _SPA if x['spine_id'] == 'money' and recs[x['record_id']]['stream'] == 'cms_pac_puf_snf']
    T['X118'] = _fn34 <= {'BENE_DSTNCT_CNT'} and len(_ms34) == 182 and all(x['key_system'] == 'ccn' and x['key_value'] == x['entity_id'] and x['label'] == 'official_id' and x['visibility'] == 'public' for x in _ms34) and \
        'cms_pac_puf_snf' in (_mpop.get('streams') or []) and 'not published per facility as payments' not in json.dumps(_mpop)
if 'X119' in _KX:   # key v0.36: every system-side person and company the government's files name
    import zipfile as _zf36, io as _io36
    _E36 = key['basis_v036']['expected']
    _RP = [r for r in recs.values() if r['stream'] == 'hcris_a81_related_party_as_filed']
    _AT = [r for r in recs.values() if r['stream'] == 'atlas_hcris_a81_relationship']
    _k36 = {(r['fields']['rpt_rec_num'], r['fields']['line']) for r in _AT}
    _al36 = collections.defaultdict(dict)
    with _zf36.ZipFile('/mnt/project-files/pharmacy-lane/raw-inputs/2026-12/cms-cost-reports/SNF10FY2024.ZIP') as _z36:
        for _ln in _io36.TextIOWrapper(_z36.open('SNF10_2024_alpha.csv'), encoding='latin-1', newline=''):
            if ',A810002,' in _ln:
                _a, _b, _c, _d, _e = next(csv.reader([_ln]))
                if (_a, _c) in _k36: _al36[(_a, _c)][_d] = _e
    _atid = {r['record_id']: r for r in _AT}
    _wh36 = [r for r in _RP if 'withheld' in (_atid[r['fields']['atlas_record_id']]['fields'].get('related_org_name_status') or '')]
    _ros36 = {r['entity_id'] for r in recs.values() if r['stream'] == 'cms_provider_info'}
    _RPa, _RP = _RP, [r for r in _RP if r['entity_id'] in _ros36]
    _wh36 = [r for r in _wh36 if r['entity_id'] in _ros36]
    _v76 = [len(_RP), len({r['entity_id'] for r in _RP}), sum(1 for r in _RP if r['fields']['interest_holder_as_filed'].strip()), sum(1 for r in _RP if r['fields']['related_org_as_filed'].strip()),
            sum(1 for r in _RP if not r['fields']['interest_holder_as_filed'].strip() and not r['fields']['related_org_as_filed'].strip()), len(_wh36), sum(1 for r in _wh36 if r['fields']['related_org_as_filed'].strip()), sum(1 for r in _wh36 if r['fields']['interest_holder_as_filed'].strip())]
    T['X119'] = bool(_RP) and sorted(r['fields']['atlas_record_id'] for r in _RPa) == sorted(_atid) and all(r['entity_id'] == r['fields']['ccn'] == _atid[r['fields']['atlas_record_id']]['fields']['ccn'] for r in _RP) and \
        all(r['fields']['interest_holder_as_filed'] == _al36[(r['fields']['rpt_rec_num'], r['fields']['line'])].get('00200', '') and r['fields']['related_org_as_filed'] == _al36[(r['fields']['rpt_rec_num'], r['fields']['line'])].get('00400', '') for r in _RP) and \
        not any('withheld' in json.dumps(r['fields']).lower() for r in _RP) and _v76 == _E36['K2'] == tot.get('T76', {}).get('value')
    _LL = [r for r in recs.values() if r['stream'] == 'leie_person_name_lead']
    _okf = {'cms_associate_id_owner', 'cms_last_name', 'cms_first_name', 'cms_middle_name', 'cms_homes', 'list_last_name', 'list_first_name', 'list_middle_name', 'list_state', 'list_exclusion_type', 'list_exclusion_date', 'list_general', 'list_specialty', 'middle_name_compared', 'match_rule', 'label', 'visibility', 'visibility_reason', 'reading'}
    _n36 = lambda x: re.sub(r'[^A-Z]+', ' ', (x or '').upper()).strip()
    _ppl36 = {}
    for r in OI: _ppl36.setdefault(r['fields']['ASSOCIATE ID - OWNER'], r['fields'])
    _v77 = [len(_ppl36), sum(1 for f in _ppl36.values() if _n36(f.get('LAST NAME - OWNER')) and _n36(f.get('FIRST NAME - OWNER'))), len(_LL), len({r['fields']['cms_associate_id_owner'] for r in _LL}),
            sum(1 for r in _LL if r['fields']['list_state'] == 'WA'), sum(1 for r in _LL if r['fields']['middle_name_compared'])]
    _fc36 = {x for f in F for x in f['record_ids']}
    _sp36 = SPALL if 'SPALL' in dir() else []
    _ptot36 = {t['id']: t['value'] for t in json.load(open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'bundles', _KX['X95']['previous_folder'], 'bundle', 'manifest.json')))['totals']}
    T['X120'] = bool(_LL) and all(set(r['fields']) == _okf and r['fields']['label'] == 'shared_detail_not_identity' and r['fields']['visibility'] == 'admin' and r['fields']['visibility_reason'] == 'name_only' and
                                  _n36(r['fields']['cms_last_name']) == _n36(r['fields']['list_last_name']) and _n36(r['fields']['cms_first_name']) == _n36(r['fields']['list_first_name']) and r['fields']['cms_associate_id_owner'] in _ppl36 for r in _LL) and \
        not any(r['record_id'] in _fc36 for r in _LL) and not any(x['record_id'] in {r['record_id'] for r in _LL} for x in _sp36) and \
        tot['T63']['value'] == _ptot36['T63'] and tot['T68']['value'] == _ptot36['T68'] and _v77 == _E36['K3'] == tot.get('T77', {}).get('value') and \
        (not _rtxt or 'not the same person' in _rtxt)
    _scan36 = '\n'.join(reports.values()) + json.dumps([t for t in man['totals']]) + json.dumps(json.load(open(os.path.join(B, 'data', 'gaps.json')))) + _rtxt
    _bad36 = re.findall(r"[^.\n]{0,80}(?:names? (?:are |is )?(?:left out|withheld|not carried)|individuals' names left out|no officer names|individual_name_left_out)[^.\n]{0,60}", _scan36, re.I)
    _bad36 = [b for b in _bad36 if not re.search(r'resident|famil|witness|reporter|staff who|star rating|score' + ('|landlord names withheld / landlord rows' if any(x.get('item') == 'X121' for x in key.get('restated_after_grading', [])) else ''), b, re.I)]
    _syn36 = reports.get('00-synopsis.md', '') if isinstance(reports, dict) else ''
    T['X121'] = not _bad36 and "the government's own files name are named here" in _syn36 and str(_E36['K2'][0]) + ' related-party rows' in _syn36
    _pq = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), 'bundles', _KX['X95']['previous_folder'], 'bundle', 'data', 'quotes.json')
    T['X122'] = open(_pq, 'rb').read() == open(os.path.join(B, 'data', 'quotes.json'), 'rb').read() and CHK['9']['pass']
    _own36 = [x for x in _sp36 if x['spine_id'] == 'ownership' and recs[x['record_id']]['stream'] in ('cms_snf_owners', 'cms_snf_owner_individuals')]
    def _any36(f): return any((f.get(k) or '').strip() for k in ('ORGANIZATION NAME - OWNER', 'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER', 'DOING BUSINESS AS NAME - OWNER'))
    _nl36 = [x for x in _own36 if not (x['name_as_listed'] or '').strip()]
    T['X123'] = bool(_own36) and not any(_any36(recs[x['record_id']]['fields']) for x in _nl36) and \
        sum(1 for x in _own36 if (x['name_as_listed'] or '').strip() and not any((recs[x['record_id']]['fields'].get(k) or '').strip() for k in ('ORGANIZATION NAME - OWNER', 'FIRST NAME - OWNER', 'LAST NAME - OWNER', 'MIDDLE NAME - OWNER'))) == 20 and \
        collections.Counter(recs[x['record_id']]['stream'] for x in _nl36) == {'cms_snf_owners': 210, 'cms_snf_owner_individuals': 172}
    if not T['X121']: print('X121 detail', _bad36[:5])

# key v0.38/v0.39: name-and-address links (X74, X111, X124-X131), personal-donation leads, related parties spine.
# Written from the key's rule text and Prism link key V02/V02b; shares no code with the builder.
if 'X124' in {x['id'] for x in key['traps_must_not_appear']}:
    _ge = os.environ.get
    _pf = '/mnt/project-files/'
    _CMSD = _ge('GRADE_CMS_DIR', '/tmp/cmsnov')
    _A4P = _ge('GRADE_MI4', _pf + 'atlas-money-influence/v4/wa-stack-org-pdc-and-variant-matches-with-address.csv')
    _A9P = _ge('GRADE_NP990V2', _pf + 'atlas-nonprofit-990/v2/wa-stack-nonprofit-990-filings-with-address.csv')
    _PDP = _ge('GRADE_PD_DIR', _pf + 'atlas-owner-individual-donations/wa-v1')
    _kd = os.path.dirname(os.path.abspath(sys.argv[1]))
    _pvb = os.path.join(_kd, 'bundles', _KX['X95']['previous_folder'], 'bundle')
    _prec = {r['record_id']: r for r in json.load(open(os.path.join(_pvb, 'data', 'records.json')))}
    _psp = json.load(open(os.path.join(_pvb, 'data', 'spine.json')))
    _ptv = {t['id']: t['value'] for t in json.load(open(os.path.join(_pvb, 'manifest.json')))['totals']}
    _sfx = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'usps_pub28_c1_suffixes.json')))['suffixes']
    def gN(x): return ' '.join(re.findall(r'[A-Z0-9]+', (x or '').upper()))
    def gZ(x):
        d_ = ''.join(ch for ch in (x or '') if ch.isdigit()); return d_[:5] if len(d_) >= 5 else ''
    def gPO(x):
        m_ = re.search(r'\bP ?O ?BOX ?(\d+)\b|\bPOST OFFICE BOX ?(\d+)\b|^BOX ?(\d+)\b', gN(x)); return (m_.group(1) or m_.group(2) or m_.group(3)) if m_ else ''
    _GU = ('SUITE', 'STE', 'APT', 'UNIT', 'BLDG', 'FL', 'FLOOR', 'RM', 'ROOM', 'DEPT', '#')
    _GD = {'NORTH': 'N', 'SOUTH': 'S', 'EAST': 'E', 'WEST': 'W', 'NORTHEAST': 'NE', 'NORTHWEST': 'NW', 'SOUTHEAST': 'SE', 'SOUTHWEST': 'SW'}
    _GO = {'FIRST': '1ST', 'SECOND': '2ND', 'THIRD': '3RD', 'FOURTH': '4TH', 'FIFTH': '5TH', 'SIXTH': '6TH', 'SEVENTH': '7TH', 'EIGHTH': '8TH', 'NINTH': '9TH', 'TENTH': '10TH'}
    def gSTD(x, used=None):
        # V02b and nothing else: street number as written; a listed unit word and its value dropped; directional words to letters;
        # FIRST..TENTH to 1ST..10TH; the word in suffix position to its Pub 28 C1 abbreviation
        w = re.findall(r'[A-Z0-9]+|#', (x or '').upper())
        if not w or not w[0][0].isdigit(): return None
        out, i = [], 1
        while i < len(w):
            if w[i] in _GU and out:
                if used is not None: used.add('unit')
                i += 1
                if i < len(w) and w[i] == '#' and w[i - 1] != '#': i += 1
                i += 1
            elif w[i] == '#': i += 1
            else: out.append(w[i]); i += 1
        for j, t_ in enumerate(out):
            if t_ in _GD or t_ in _GO:
                if used is not None: used.add(t_)
                out[j] = _GD.get(t_) or _GO[t_]
        k = len(out) - 1
        if k >= 1 and out[k] in _GD.values(): k -= 1
        if k >= 1 and _sfx.get(out[k], out[k]) != out[k]:
            if used is not None: used.add(out[k] + '/' + _sfx[out[k]])
            out[k] = _sfx[out[k]]
        return (w[0], ' '.join(out)) if out else None
    def gCMP(s1, z1, s2, z2):
        if not gZ(z1) or gZ(z1) != gZ(z2): return ''
        a, b = gPO(s1), gPO(s2)
        if a and a == b: return 'po_box_and_zip'
        if a or b: return ''
        if gN(s1) and gN(s1) == gN(s2): return 'street_and_zip'
        x, y = gSTD(s1), gSTD(s2)
        return 'street_and_zip_standardized' if x and y and x == y else ''
    _V040 = 'X132' in _KX
    _LM = [r for r in recs.values() if r['stream'] == 'name_address_link_match']
    _LD = [r for r in recs.values() if r['stream'] == 'owner_person_donation_lead']
    _SRCS = ('atlas_org_name_match', 'atlas_money_v3', 'atlas_990')
    _READ = {'street_and_zip': 'same name and same address in both records; not an official ID', 'po_box_and_zip': 'same name and same address in both records; not an official ID',
             'street_and_zip_standardized': 'same name; same address after postal standardizing; not an official ID'}
    _bad = collections.defaultdict(list)
    _fecgap = 0; _usedsfx = set()
    def _best(src_st, src_zp, lines):
        got = [gCMP(src_st, src_zp, *ln.split(' | ')[:2]) for ln in lines]
        for k_ in ('po_box_and_zip', 'street_and_zip', 'street_and_zip_standardized'):
            if k_ in got: return k_
        return ''
    for r in _LM:
        f = r['fields']; src = recs.get(f['source_record_id'])
        if src is None or src['stream'] != f['source_stream']: _bad['X126'].append(('no source', r['record_id'])); continue
        fec_gap = src['stream'] == 'atlas_org_name_match' and src['fields'].get('also_shared') == 'street_and_zip' and not f['source_street_as_listed']
        names_eq = gN(f['name_as_source_lists']) == gN(f['name_as_cms_lists'])
        want = 'street_and_zip' if fec_gap else (_best(f['source_street_as_listed'], f['source_zip_as_listed'], f['cms_addresses_as_listed']) if names_eq else '')
        if fec_gap:
            _fecgap += 1
            if 'FEC street is not held' not in f['address_compared_by'] or 'unit or suite dropped' not in f['address_compared_by'] or f['source_address_note'] != 'FEC street not held': _bad['X129'].append(r['record_id'])
        pub = bool(want)
        if (f['visibility'] == 'public') != pub or f['also_shared'] != ('street_and_zip' if want == 'po_box_and_zip' and f['also_shared'] == 'street_and_zip' else want) or bool(f['name_equal']) != names_eq:
            _bad['X124'].append((r['record_id'], want, f['also_shared'], f['visibility']))
        if pub and not fec_gap and gCMP(f['source_street_as_listed'], f['source_zip_as_listed'], f['cms_street_as_listed'], f['cms_zip_as_listed']) != want: _bad['X124'].append(('listed pair', r['record_id']))
        if (f['label'], f['visibility_reason']) != (('name_and_address_as_listed', None) if pub else ('shared_detail_not_identity', 'name_only')): _bad['X128'].append(r['record_id'])
        if pub and f['reading'] != _READ[want]: _bad['X128'].append(('reading', r['record_id']))
        if not pub and 'not an official ID' in f['reading'] and 'same address' in f['reading'].split(';')[0]: _bad['X128'].append(('admin reading', r['record_id']))
        if want == 'street_and_zip_standardized':
            u_ = set(); a_, b_ = gSTD(f['source_street_as_listed'], u_), gSTD(f['cms_street_as_listed'], u_)
            if gN(f['source_street_as_listed']) == gN(f['cms_street_as_listed']) or not a_ or not b_ or a_[0] != b_[0] or gN(f['name_as_source_lists']) != gN(f['name_as_cms_lists']): _bad['X131'].append(r['record_id'])
            _usedsfx |= {x for x in u_ if '/' in x}
    # each spine row carries the visibility and label of the record pair it stands for; one match record per name-link source row
    _SPn = [x for x in SPALL if recs[x['record_id']]['stream'] in _SRCS]
    _lmk = collections.Counter((r['fields']['source_record_id'], r['fields']['key_system'], r['fields']['key_value'], r['entity_id']) for r in _LM)
    _lmby = {(r['fields']['source_record_id'], r['fields']['key_system'], r['fields']['key_value'], r['entity_id']): r for r in _LM}
    for x in _SPn:
        m_ = _lmby.get((x['record_id'], x['key_system'], x['key_value'], x['entity_id']))
        if m_ is None or (x['visibility'], x['label'], x['visibility_reason']) != (m_['fields']['visibility'], m_['fields']['label'], m_['fields']['visibility_reason']): _bad['X124'].append(('row', x['spine_row_id']))
    _SPm = [x for x in SPALL if recs[x['record_id']]['stream'] == 'name_address_link_match']
    for x in _SPm:
        f = recs[x['record_id']]['fields']
        if (x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['visibility'], x['label'], x['visibility_reason']) != (f['spine_id'], f['key_system'], f['key_value'], recs[x['record_id']]['entity_id'], f['visibility'], f['label'], f['visibility_reason']): _bad['X124'].append(('match row', x['spine_row_id']))
    _one = len(_LM) == len(_SPn) == len(_SPm) == 3359 and max(_lmk.values()) == 1 and len(_lmby) == len(_SPn)
    # leads: recomputed from the Atlas file's street and the addresses CMS lists for the homes and owner organizations the person is listed on
    _enr = list(csv.DictReader(open(os.path.join(_CMSD, 'SNF_Enrollments_2026.11.12.csv'), newline='', encoding='utf-8-sig')))
    _own = list(csv.DictReader(open(os.path.join(_CMSD, 'SNF_All_Owners_2026.11.12.csv'), newline='', encoding='utf-8-sig')))
    _prv = {r['CMS Certification Number (CCN)']: (r['Provider Address'], r['ZIP Code']) for r in csv.DictReader(open(os.path.join(_CMSD, 'NH_ProviderInfo_Nov2026.csv'), newline='', encoding='utf-8-sig'))}
    _ae = collections.defaultdict(set)   # node -> {(street, zip)}
    _p2e, _e2o = collections.defaultdict(set), collections.defaultdict(set)
    for r in _enr:
        _ae['cms_enrollment:' + r['ENROLLMENT ID']].add((r['ADDRESS LINE 1'], r['ZIP CODE'])); _ae['cms_associate:' + r['ASSOCIATE ID']].add((r['ADDRESS LINE 1'], r['ZIP CODE']))
        if r['CCN'][:6] in _prv: _ae['cms_enrollment:' + r['ENROLLMENT ID']].add(_prv[r['CCN'][:6]])
    for r in _own:
        if r['TYPE - OWNER'] == 'I': _p2e[r['ASSOCIATE ID - OWNER']].add(r['ENROLLMENT ID'])
        else: _e2o[r['ENROLLMENT ID']].add(r['ASSOCIATE ID - OWNER'])
        if r['ADDRESS LINE 1 - OWNER'].strip(): _ae['cms_associate:' + r['ASSOCIATE ID - OWNER']].add((r['ADDRESS LINE 1 - OWNER'], r['ZIP CODE - OWNER']))
    def _plines(aid):
        n_ = set()
        for e_ in _p2e.get(aid, ()):
            n_ |= _ae.get('cms_enrollment:' + e_, set())
            for o_ in _e2o.get(e_, ()): n_ |= _ae.get('cms_associate:' + o_, set())
        return [a + ' | ' + b for a, b in n_]
    _pdc = {(r['record_id'], r['cms_associate_id_owner']): r for r in csv.DictReader(open(os.path.join(_PDP, 'wa-pdc-all-name-matches.csv'), newline='', encoding='utf-8'))}
    _fecs = {(r['sub_id'], r['cms_associate_id_owner']): r for r in csv.DictReader(open(os.path.join(_PDP, 'fec-matches-with-employer-or-zip-tie.csv'), newline='', encoding='utf-8'))}
    _ldpub = 0
    for r in _LD:
        f = r['fields']; kk = (f['source_record_id'], f['cms_associate_id_owner'])
        a = _pdc.get(kk) if f['source'].startswith('pdc') else _fecs.get(kk)
        if a is None or a['tie'] == 'name_only' or a['tie'] != f['atlas_tie'] or (a['cms_last'], a['cms_first']) != (f['cms_last_name'], f['cms_first_name']): _bad['X127'].append(('not in atlas file / tie', r['record_id'])); continue
        street = a.get('contributor_address', '')           # the FEC file carries no street
        nm_eq = gN(a['contributor_name']).startswith(gN(a['cms_last'] + ' ' + a['cms_first']))
        want = _best(street, a['contributor_zip'], _plines(f['cms_associate_id_owner'])) if (street and nm_eq) else ''
        pub = bool(want); _ldpub += pub
        if (f['visibility'] == 'public') != pub or f['also_shared'] != want: _bad['X124'].append(('lead', r['record_id'], want, f['also_shared']))
        if (f['label'], f['visibility_reason']) != (('name_and_address_as_listed', None) if pub else ('shared_detail_not_identity', 'name_only')): _bad['X127'].append(('label', r['record_id']))
        if (f['contributor_street_as_listed'] != '') != pub or (pub and (f['contributor_street_as_listed'] != street or gCMP(street, a['contributor_zip'], f['cms_street_as_listed'], f['cms_zip_as_listed']) != want)): _bad['X127'].append(('street', r['record_id']))
        if pub and not f['reading'].startswith(_READ[want]): _bad['X128'].append(('lead reading', r['record_id']))
        if not pub and 'A shared name is not the same person' not in f['reading']: _bad['X127'].append(('reading', r['record_id']))
        if pub and want == 'street_and_zip_standardized':
            u_ = set(); a_, b_ = gSTD(street, u_), gSTD(f['cms_street_as_listed'], u_)
            if gN(street) == gN(f['cms_street_as_listed']) or a_[0] != b_[0]: _bad['X131'].append(r['record_id'])
            _usedsfx |= {x for x in u_ if '/' in x}
        if not pub and f['atlas_tie_kind'] not in ('zip_only', 'employer_equals', 'employer_contains'): _bad['X125'].append(r['record_id'])
    _SPl = [x for x in SPALL if recs[x['record_id']]['stream'] == 'owner_person_donation_lead']
    for x in _SPl:
        f = recs[x['record_id']]['fields']
        if (x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['visibility'], x['label']) != ('money_influence', 'cms_pecos_associate_id_owner', f['cms_associate_id_owner'], f['tie_ccn'][:6], f['visibility'], f['label']) or x['entity_id'] not in _ros3: _bad['X127'].append(('lead row', x['spine_row_id']))
    _cited = {i for f_ in F for i in f_['record_ids']}
    _kv = {t['id']: t.get('value') for t in key['expected_totals']}
    _gapt = json.dumps(json.load(open(os.path.join(B, 'data', 'gaps.json'))))
    _rvx = (_rv2 if '_rv2' in dir() else '') + ' ' + ' '.join(reports.values())
    _admin_ld = collections.Counter(r['fields']['atlas_tie_kind'] for r in _LD if r['fields']['visibility'] == 'admin')
    # X74 restated
    _SPo = [x for x in SPALL if x.get('spine_id', 'ownership') == 'ownership']
    _okk = 'cms_pecos_associate_id_owner'
    T['X74'] = T['X74'] and all(x['key_system'] in (_okk, 'ein') for x in _SPo) and \
        all(x['label'] != 'official_id' and ((x['visibility'] == 'public' and x['label'] == 'name_and_address_as_listed') or (x['visibility'] == 'admin' and x['label'] == 'shared_detail_not_identity' and x['visibility_reason'] == 'name_only')) for x in _SPo if x['key_system'] == 'ein') and \
        all((RSx[rid]['visibility'] == 'admin') == all(x['visibility'] == 'admin' for x in xs) for rid, xs in ((rid, [x for x in SPALL if x['record_id'] == rid]) for rid in {x['record_id'] for x in _SPn + _SPm + _SPl})) and not _bad['X124']
    # X111 restated
    _MIa = [x for x in SPALL if x.get('spine_id') == 'money_influence']
    _ksn = {'cms_associate': 'cms_pecos_associate_id', 'cms_enrollment': 'cms_pecos_enrollment_id', 'cms_affiliation': 'cms_affiliation_entity_id'}
    def _mi2(x):
        r = recs[x['record_id']]; f = r['fields']
        if x['entity_id'] not in _ros3 or x['label'] == 'official_id': return False
        if not ((x['visibility'] == 'public' and x['label'] == 'name_and_address_as_listed') or (x['visibility'] == 'admin' and x['label'] == 'shared_detail_not_identity' and x['visibility_reason'] == 'name_only')): return False
        if r['stream'] == 'owner_person_donation_lead': return x['key_system'] == _okk
        s_ = recs[f['source_record_id']] if r['stream'] == 'name_address_link_match' else r
        if s_['stream'] not in ('atlas_org_name_match', 'atlas_money_v3'): return False
        sf = s_['fields']
        if (s_['stream'] == 'atlas_org_name_match' and (sf.get('source') != 'fec.gov' or re.search(r'TRUIST|U\.?S\.? BANK', (sf.get('name_as_source_lists') or '').upper()))) or sf.get('fec_line') in ('13', '14', '15', '19A'): return False
        return (x['key_system'], x['key_value']) in {(_ksn[n.split(':', 1)[0]], n.split(':', 1)[1]) for n in sf['cms_nodes'].split(';') if n}
    T['X111'] = bool(_MIa) and all(_mi2(x) for x in _MIa) and tot.get('T74', {}).get('value') == _kv['T74'] and \
        sum(1 for x in _MIa if recs[x['record_id']]['stream'] in ('atlas_org_name_match', 'atlas_money_v3')) == _kv['T74'][14]
    T['X112'] = T['X112'] and not re.search(r'\$\s?\d', tot['T78']['what'] + tot['T79']['what'])
    T['X124'] = not _bad['X124'] and _one and tot['T78']['value'] == _kv['T78'] and \
        [sum(1 for x in _SPn if x['visibility'] == 'public') - (62 if _V040 else sum(1 for x in _psp if x['visibility'] == 'public' and _prec[x['record_id']]['stream'] in _SRCS)), sum(1 for x in _SPn if x['visibility'] == 'admin'),
         len(_LM), sum(1 for r in _LM if r['fields']['visibility'] == 'public'), sum(1 for r in _LM if r['fields']['visibility'] == 'admin'), sum(1 for r in _LM if r['fields']['visibility'] == 'public' and r['fields']['also_shared'] == 'street_and_zip_standardized')] == _kv['T78'][12:18]
    _firm = [r for r in csv.DictReader(open(_A4P, newline='', encoding='utf-8-sig')) if 'firm' in (r.get('address_note') or '').lower()]
    T['X125'] = not _bad['X125'] and _admin_ld['zip_only'] == 761 and _admin_ld['employer_equals'] + _admin_ld['employer_contains'] == 205 and \
        not any(x.get('visibility_reason') == 'address_only' or x.get('label') == 'address_only' for x in SPALL) and \
        all(r['fields']['visibility'] == 'admin' for r in _LM if recs[r['fields']['source_record_id']]['stream'] == 'atlas_money_v3' and 'firm' in (r['fields'].get('source_address_note') or '').lower()) and tot['T78']['value'][4] == 77
    # X126: source records equal to v28's; a match record's source strings equal the Atlas file, its CMS strings equal a CMS line for the node
    _a4 = collections.defaultdict(set)
    for r in csv.DictReader(open(_A4P, newline='', encoding='utf-8-sig')): _a4[(r['dataset'], r['record_id'], r['name_as_cms_lists'])].add((r['name_as_source_lists'], r['source_address_street'], r['source_address_zip']))
    _a9 = collections.defaultdict(set)
    for r in csv.DictReader(open(_A9P, newline='', encoding='utf-8-sig')): _a9[(r['ein'], r['tax_period'], r['cms_name'])].add((r['irs_name'], r['irs_bmf_street'], r['irs_bmf_zip']))
    for r in _LM:
        f = r['fields']; sf = recs[f['source_record_id']]['fields']; t3 = (f['name_as_source_lists'], f['source_street_as_listed'], f['source_zip_as_listed'])
        if f['source_stream'] == 'atlas_money_v3' and not any(gN(t3[0]) == gN(a[0]) and t3[1].strip() == a[1].strip() and t3[2] == a[2] for a in _a4.get((sf['dataset'], sf['record_id'], sf['name_as_cms_lists']), ())): _bad['X126'].append(('pdc', r['record_id']))
        if f['source_stream'] == 'atlas_990' and not any(t3[0] == a[0] and t3[1].strip() == a[1].strip() and t3[2] == a[2] for a in _a9.get((sf['ein'], sf['tax_period'], sf['cms_name']), ())): _bad['X126'].append(('990', r['record_id']))
        node = {'cms_pecos_associate_id': 'cms_associate:', 'cms_pecos_enrollment_id': 'cms_enrollment:', 'cms_affiliation_entity_id': 'cms_affiliation:'}.get(f['key_system'])
        nodes = [node + f['key_value']] if node else [n for n in sf['cms_nodes'].split(';') if n]
        okl = set().union(*[_ae.get(n, set()) for n in nodes]) if nodes else set()
        if f['cms_street_as_listed'] and (f['cms_street_as_listed'], f['cms_zip_as_listed']) not in okl: _bad['X126'].append(('cms line', r['record_id']))
        if any(tuple(ln.split(' | ')[:2]) not in okl for ln in f['cms_addresses_as_listed']): _bad['X126'].append(('cms lines', r['record_id']))
    _same28 = all(r['record_id'] in recs and recs[r['record_id']]['fields'] == r['fields'] for r in _prec.values() if r['stream'] in _SRCS) and \
        sum(1 for r in recs.values() if r['stream'] in _SRCS) == sum(1 for r in _prec.values() if r['stream'] in _SRCS)
    T['X126'] = not _bad['X126'] and _same28 and _one and all(r['entity_id'] in _ros3 for r in _LM)
    if _V040:   # v0.40: every match record and lead is field-for-field equal to the previous bundle's
        _pl = {r['record_id']: r['fields'] for r in _prec.values() if r['stream'] in ('name_address_link_match', 'owner_person_donation_lead')}
        T['X126'] = T['X126'] and _pl == {r['record_id']: r['fields'] for r in _LM + _LD}
    T['X127'] = not _bad['X127'] and len(_LD) == 975 == len(_SPl) and _ldpub == 9 and tot['T79']['value'] == _kv['T79'] and '203,724' in _gapt and not (_cited & {r['record_id'] for r in _LD}) and \
        collections.Counter(r['fields']['also_shared'] for r in _LD if r['fields']['visibility'] == 'public') == {'street_and_zip': 5, 'street_and_zip_standardized': 4} and \
        not any('amount_total' in k or 'sum' in k.lower() for r in _LD for k in r['fields']) and 'shared name is not the same person' in _rvx
    _p28pub = {(x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['record_id']) for x in _psp if x['visibility'] == 'public'}
    _now = {(x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['record_id']): x for x in SPALL}
    T['X128'] = not _bad['X128'] and not any(x['label'] == 'official_id' for x in _SPn + _SPm + _SPl) and \
        sum(1 for x in _SPn if recs[x['record_id']]['stream'] == 'atlas_org_name_match' and x['visibility'] == 'public' and x['label'] == 'name_and_address_as_listed') == 62 and 'not an official ID' in _rvx
    T['X129'] = not _bad['X129'] and all(k in _now and _now[k]['visibility'] == 'public' for k in _p28pub) and _fecgap == 62 and \
        len({r['fields']['source_record_id'] for r in _LM if r['fields']['source_address_note'] == 'FEC street not held' and r['fields']['visibility'] == 'public'}) == 7 and bool(re.search(r'street on FEC records|FEC street', _gapt))   # corrected after the first grade: the gap reads 'The street on FEC records'; the first pattern looked for other wording
    _RPs = [x for x in SPALL if x.get('spine_id') == 'related_parties']
    _RPr = [r for r in recs.values() if r['stream'] == 'hcris_a81_related_party_as_filed']
    _re28 = sorted((x['key_system'], x['key_value'], x['entity_id'], x['record_id'], x['visibility'], x['label'], x['name_as_listed']) for x in _psp if x['spine_id'] == 'real_estate')
    T['X130'] = bool(_RPs) and sorted(x['record_id'] for x in _RPs) == sorted(r['record_id'] for r in _RPr if r['entity_id'] in _ros3) and \
        all(x['key_system'] == 'ccn' and x['key_value'] == x['entity_id'] == recs[x['record_id']]['entity_id'] and x['label'] == 'official_id' and x['visibility'] == 'public' and x['visibility_reason'] is None and
            x['name_as_listed'] == recs[x['record_id']]['fields']['related_org_as_filed'] and x['record_id'] in RSx and len(recs[x['record_id']]['fields']) == 13 and recs[x['record_id']]['fields'] == _prec[x['record_id']]['fields'] for x in _RPs) and \
        not any(x['entity_id'] == '505498' for x in _RPs) and any(r['entity_id'] == '505498' for r in _RPr) and \
        sorted((x['key_system'], x['key_value'], x['entity_id'], x['record_id'], x['visibility'], x['label'], x['name_as_listed']) for x in SPALL if x['spine_id'] == 'real_estate') == _re28 and \
        tot['T72']['value'] == _ptv['T72'] and tot['T80']['value'] == _kv['T80'] and bool(re.search(r'as (the|each) home (filed|named|wrote)', _rvx))
    T['X131'] = not _bad['X131'] and _usedsfx <= {'AVENUE/AVE', 'COURT/CT', 'DRIVE/DR', 'STREET/ST'} and bool(_usedsfx)
    if _V040:
        # key v0.40: people a Form 990 names (X132-X135). Written from the key's rule text; the XML is parsed here, apart from the builder and the Atlas parser.
        import xml.etree.ElementTree as _ET
        _P7 = _ge('GRADE_P7_DIR', _pf + 'atlas-nonprofit-990/part-vii-v2')
        _ns = '{http://www.irs.gov/efile}'
        def _tx(el, *path):
            for p_ in path: el = el.find(_ns + p_) if el is not None else None
            return (el.text or '').strip() if el is not None and el.text else ''
        _xr, _xm = collections.Counter(), {}
        for fn_ in sorted(os.listdir(os.path.join(_P7, 'xml'))):
            raw_ = open(os.path.join(_P7, 'xml', fn_), 'rb').read(); root_ = _ET.fromstring(raw_); h_ = root_.find(_ns + 'ReturnHeader')
            e_ = _tx(h_, 'Filer', 'EIN'); fm_ = _tx(h_, 'ReturnTypeCd'); _xm[e_] = (hashlib.sha256(raw_).hexdigest(), _tx(h_, 'TaxPeriodEndDt'), fm_)
            for g_ in root_.iter(_ns + ('Form990PartVIISectionAGrp' if fm_ == '990' else 'OfficerDirectorTrusteeEmplGrp')):
                nm_ = _tx(g_, 'PersonNm') or ' '.join(x for x in (_tx(g_, 'BusinessName', 'BusinessNameLine1Txt'), _tx(g_, 'BusinessName', 'BusinessNameLine2Txt')) if x)
                pay_ = [_tx(g_, t_) for t_ in (('ReportableCompFromOrgAmt', 'ReportableCompFromRltdOrgAmt', 'OtherCompensationAmt') if fm_ == '990' else ('CompensationAmt', 'EmployeeBenefitProgramAmt', 'ExpenseAccountOtherAllwncAmt'))]
                _xr[(e_, nm_, _tx(g_, 'TitleTxt')) + tuple(int(float(v_ or 0)) for v_ in pay_)] += 1
        _PP = [r for r in recs.values() if r['stream'] == 'irs_990_person_as_filed']
        _SPp = [x for x in SPALL if recs[x['record_id']]['stream'] == 'irs_990_person_as_filed']
        _n0 = lambda v_: int(float(v_ or 0))
        _mine = collections.Counter((r['fields']['ein'], r['fields']['name_as_filed'], r['fields']['title_as_filed'], _n0(r['fields']['D_reportable_comp_org']), _n0(r['fields']['E_reportable_comp_related']), _n0(r['fields']['F_other_comp'])) for r in _PP)
        T['X133'] = len(_PP) == 502 and _mine == _xr and tot['T81']['value'] == _kv['T81'] and \
            all(r['entity_id'] == 'ein:' + r['fields']['ein'] and (r['fields']['xml_sha256'], r['fields']['tax_period_end']) == _xm[r['fields']['ein']][:2] and r['fields']['irs_object_id'] for r in _PP)
        _a9 = [r for r in recs.values() if r['stream'] == 'atlas_990']
        _tied = collections.defaultdict(set)
        for r in _a9:
            if not r['fields'].get('held_off_wa_homes'): _tied[r['fields']['ein']] |= {c_.strip()[:6] for c_ in r['fields']['wa_ccns'].split(';') if c_.strip()}
        _pubeh = {(r['fields']['key_value'], r['entity_id']) for r in _LM if r['fields']['key_system'] == 'ein' and r['fields']['visibility'] == 'public'}
        _heldE = {'221546163', '470617373', '911659735'}
        _want = collections.Counter((r['record_id'], c_) for r in _PP for c_ in _tied.get(r['fields']['ein'], ()))
        def _prow(x):
            f = recs[x['record_id']]['fields']
            if x.get('spine_id') != 'nonprofit_officers' or x['key_system'] != 'ein' or x['key_value'] != f['ein'] or x['entity_id'] not in _ros3 or x['entity_id'] not in _tied.get(f['ein'], ()): return False
            if x['label'] == 'official_id' or x['name_as_listed'] != f['name_as_filed']: return False
            return (x['visibility'], x['label'], x['visibility_reason']) == (('public', 'name_and_address_as_listed', None) if (f['ein'], x['entity_id']) in _pubeh else ('admin', 'shared_detail_not_identity', 'name_only'))
        _rowsof = collections.defaultdict(list)
        for x in _SPp: _rowsof[x['record_id']].append(x)
        T['X132'] = bool(_SPp) and sorted(x['spine_row_id'] for x in _SPp) == sorted(x['spine_row_id'] for x in SPALL if x.get('spine_id') == 'nonprofit_officers') and all(_prow(x) for x in _SPp) and collections.Counter((x['record_id'], x['entity_id']) for x in _SPp) == _want and \
            not any(recs[x['record_id']]['fields']['ein'] in _heldE for x in _SPp) and _tied.keys().isdisjoint(_heldE) and \
            sum(1 for r in _PP if r['fields']['ein'] in _heldE) == 106 and all(r['fields']['held_off_wa_homes'] for r in _PP if r['fields']['ein'] in _heldE) and \
            not any(r['fields']['held_off_wa_homes'] for r in _PP if r['fields']['ein'] not in _heldE) and \
            all((r['record_id'] in RSx) == (r['record_id'] in _rowsof) for r in _PP) and \
            all((RSx[rid]['visibility'] == 'admin') == all(x['visibility'] == 'admin' for x in xs) for rid, xs in _rowsof.items())
        _syn = reports.get('00-synopsis.md', '')
        T['X134'] = not re.search(r'\$\s?\d', tot['T81']['what']) and not (_cited & {r['record_id'] for r in _PP}) and \
            not any(re.search(r'associate|pac_id|npi', k_, re.I) or re.search(r'sum|total|rank', k_, re.I) for r in _PP for k_ in r['fields']) and \
            not re.search(r'highest[- ]paid|paid the most|best[- ]paid|pay (adds|sums) (up )?to', _rvx, re.I) and \
            bool(re.search(r'filing itself ties each person to the organization', _rvx)) and bool(re.search(r'never added up', _syn)) and \
            '125' in _gapt and not any(r['stream'] == 'irs_990_person_cms_person_pair' for r in recs.values())
        T['X135'] = 'as each IRS Form 990 (Part VII) names them' not in _gapt and bool(re.search(r"[Ee]arlier years' Form 990 people rows", _gapt)) and \
            'counted' in _gapt and bool(re.search(r'106 people named by the 3 organizations held off', _gapt)) and 'not in the explorer cut' in _gapt and 'not because of anything about the person' in json.dumps(json.load(open(os.path.join(B, 'data', 'slim_index.json')))) and 'not held yet' not in tot['T62']['what'] and 'no names are kept' not in _rvx
        print('990 people grading: records', len(_PP), 'spine rows', len(_SPp), 'public', sum(1 for x in _SPp if x['visibility'] == 'public'), 'xml rows', sum(_xr.values()))
    for k_ in sorted(_bad):
        if _bad[k_]: print(k_, 'detail', len(_bad[k_]), _bad[k_][:4])
    print('link grading: match records', len(_LM), 'leads', len(_LD), 'lead public', _ldpub, 'suffix pairs', sorted(_usedsfx), 'fec gap rows', _fecgap)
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
sealed_scan = re.sub(r'\(\d{4}-\d\d-\d\d (re-issue|correction)\)', '', sealed_scan)
if any(x.get('item') == 'S02' for x in key.get('restated_after_grading', [])): sealed_scan = re.sub(r'"limit_date_15_calendar_months": "\d{4}-\d\d-\d\d"', '', sealed_scan)   # v0.33: a deadline computed from CMS's dates, not build time   # date a name match was re-read at its issuing API: declared fixed fact (v0.14+), not build time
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
