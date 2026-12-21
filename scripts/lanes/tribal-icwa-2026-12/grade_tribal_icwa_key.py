#!/usr/bin/env python3
"""Grade a sealed tribal health and ICWA bundle against WA_TRIBAL_HEALTH_ICWA_KEY v0.1.

Usage: python3 -I grade_tribal_icwa_key.py <key.json> <bundle_dir> --inputs <pinned inputs dir> --public <public.html> --admin <admin.html> [--json out.json]

The key was written and merged before the builder. This grader reads the bundle's own files and the two rendered
editions; it shares no code with the builder. Exit 0 only if every item passes.
"""
import argparse, hashlib, html, json, os, re, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument('key'); ap.add_argument('bundle'); ap.add_argument('--inputs', required=True)
ap.add_argument('--public', required=True); ap.add_argument('--admin', required=True); ap.add_argument('--json')
a = ap.parse_args()
K = json.load(open(a.key, encoding='utf-8'))
B = a.bundle
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, recs, finds, gaps, law, quotes, docs, spine, ents = (J('manifest.json'), J('data/records.json'), J('data/findings.json'), J('data/gaps.json'), J('data/law.json'),
                                                         J('data/quotes.json'), J('data/documents.json'), J('data/records_spine.json'), J('data/entities.json'))
T = {t['id']: t['value'] for t in man['totals']}
REP = {n: open(os.path.join(B, 'report', n), encoding='utf-8').read() for n in sorted(os.listdir(os.path.join(B, 'report')))}


def text_of(path):
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'<style.*?</style>', ' ', s, flags=re.S)
    s = re.sub(r'</(p|li|tr|h1|h2|h3|div|table|ul|pre)>', '\n', s)
    s = re.sub(r'</t[dh]>', ' | ', s)
    return html.unescape(re.sub(r'<[^>]+>', '', s))


PUB, ADM = text_of(a.public), text_of(a.admin)
PUB_L, ADM_L = [l.strip() for l in PUB.split('\n') if l.strip()], [l.strip() for l in ADM.split('\n') if l.strip()]
rows, fails = [], 0


def put(item, ok, detail=''):
    global fails
    rows.append({'item': item, 'pass': bool(ok), 'detail': detail})
    fails += 0 if ok else 1


def eq(item, want, got):
    put(item, want == got, '' if want == got else f'key {want!r} / bundle {got!r}')


by_stream = {}
for r in recs:
    by_stream.setdefault(r['stream'], []).append(r)
QSW = {int(r['fields']['Question']): r for r in by_stream['dcyf_icw_2025_question_statewide']}
QRG = {(int(r['fields']['Question']), int(r['fields']['Area'].split()[1])): r for r in by_stream['dcyf_icw_2025_question_region']}
cell = lambda f: None if f['Applicable Cases'] == '' else [int(f['Cases Marked Fully Achieved']), int(f['Applicable Cases'])]
SP = {r['record_id']: r for r in spine}
FID = man['finding_ids']
FX = {k: next(f for f in finds if f['finding_id'] == v) for k, v in FID.items()}


def section(report_text, title_starts):
    """The '## ' section of report 02 whose heading starts with the given words."""
    out, on = [], False
    for l in report_text.split('\n'):
        if l.startswith('## '):
            on = l[3:].startswith(title_starts)
        if on:
            out.append(l)
    return '\n'.join(out)


R2 = REP['02-findings.md']
SEC = {'F01': section(R2, 'Notice to the child'), 'F02': section(R2, 'Qualified expert witness') , 'F02A': section(R2, 'Qualified expert witness for guardianship'),
       'F03': section(R2, 'Placement preferences'), 'F04': section(R2, "DCYF's own duty"), 'F04B': section(R2, "Where DCYF's 2025 tables"),
       'F05': section(R2, "Luminari's own ICWA routing"), 'F06': section(R2, 'Washington has no CMS-certified'), 'F06A': section(R2, 'Operator types on HCA')}

# ---------------------------------------------------------------- totals
kt = K['expected_totals']
t = kt['T01_sample']
eq('T01 statewide sample', [t['statewide']['total'], t['statewide']['cps'], t['statewide']['cfws']], T['T01'])
eq('T01 regions', [t['regions'][f'R{i}'] for i in range(1, 7)], T['T01R'])
eq('T01 regions add up to statewide', t['regions_sum_to_statewide'], sum(T['T01R']) == T['T01'][0])
eq('T01 review window', [t['review_window']['practice_from'], t['review_window']['reviewed'], t['review_window']['report_original_date']], T['T01W'])
eq('T01 table of children by tribe: rows, rows of 1-3', [t['table1_rows'], t['table1_rows_with_1_to_3_children']], T['T01T'])
t = kt['T02_questions']
eq('T02 question count', t['question_count'], len(QSW))
eq('T02 Q18 is N/A in every cell', True, cell(QSW[18]['fields']) is None and all(cell(QRG[(18, k)]['fields']) is None for k in range(1, 7)))
eq('T02 statewide cells, every question', t['statewide'], {f'Q{n}': cell(r['fields']) for n, r in sorted(QSW.items()) if cell(r['fields'])})
single = sorted([f'Q{n} R{k}' for (n, k), r in QRG.items() if (cell(r['fields']) or [0, 0])[1] == 1] + [f'Q{n} statewide' for n, r in QSW.items() if (cell(r['fields']) or [0, 0])[1] == 1])
eq('T02 single-case cells', sorted(t['single_case_cells']), single)
eq('T02 source inconsistencies', [(x['question'], x['statewide_printed'], x['regions_sum'], x['printed_pct']) for x in t['source_inconsistencies']],
   [(x['q'], x['printed'], x['regions'], x['pct']) for x in man['table_mismatches']])
eq('T02 printed percentage follows the regions sum', [True] * len(t['source_inconsistencies']), [x['pct_follows_regions'] and not x['pct_follows_printed'] for x in man['table_mismatches']])
recomputed = []
for n, r in sorted(QSW.items()):
    c = cell(r['fields'])
    if c:
        rs = [sum(cell(QRG[(n, k)]['fields'])[i] for k in range(1, 7) if cell(QRG[(n, k)]['fields'])) for i in (0, 1)]
        if rs != c:
            recomputed.append(n)
eq('T02 every other question adds up (recomputed from the records)', [x['question'] for x in t['source_inconsistencies']], recomputed)
t = kt['T03_authority']
law_q = {f'Q{n}': r['fields']['RCW Cited (as printed in the guide)'] for n, r in sorted(QSW.items()) if r['fields']['Authority DCYF Cites'] == 'law cited by DCYF'}
eq('T03 law cited by DCYF, per question', {q: v.replace(' (as printed)', '') for q, v in t['law_cited_by_dcyf'].items()}, {q: 'RCW ' + v for q, v in law_q.items()})
eq('T03 DCYF policy only', sorted(t['dcyf_policy_only'], key=lambda q: int(q[1:])), [f'Q{n}' for n, r in sorted(QSW.items()) if r['fields']['Authority DCYF Cites'] == 'DCYF policy only'])
eq('T03 counts', [len(t['law_cited_by_dcyf']), len(t['dcyf_policy_only'])], T['T03'])
t = kt['T04_review_record']
eq('T04 review years', t['review_years'], T['T04'])
eq('T04 review-year records', t['review_years'], sorted(int(r['fields']['Review Year']) for r in by_stream['dcyf_icw_review_year']))
eq('T04 longest gap', [t['longest_gap_years'], t['longest_gap']], [T['T04G'][0], f"{T['T04G'][1]} to {T['T04G'][2]}"])
eq('T04 DCYF says not comparable (quoted in F04)', t['dcyf_says_not_comparable'], 'results of the current review are not comparable to those of prior reviews' in SEC['F04'])
eq('T04 DCYF cites RCW 13.38.190', t['dcyf_cites_rcw_13_38_190'], 'in accordance with RCW 13.38.190' in SEC['F04'])
t = kt['T05_cms']
eq('T05 CMS counts', [t['hgi_rows'], t['hgi_tribal_national'], t['pos_active_control_10_national'], t['wa_hgi_tribal'], t['wa_hgi_federal'], t['wa_pos_control_05_or_10_active']], T['T05'])
hg = {r['entity_id'] for r in by_stream['cms_hgi_tribal_hospital']}
po = {r['entity_id']: r['fields'] for r in by_stream['cms_pos_tribal_control_hospital']}
eq('T05 in POS only', t['pos_only'], [[c, po[c]['FAC_NAME'], po[c]['STATE_CD']] for c in sorted(set(po) - hg)])
eq('T05 in HGI only', t['hgi_only'], sorted(hg - set(po)))
eq('T05 no Washington row among the records', 0, sum(1 for r in by_stream['cms_hgi_tribal_hospital'] if r['fields']['State'] == 'WA') + sum(1 for f in po.values() if f['STATE_CD'] == 'WA'))
t = kt['T06_bia_copy_office_for_wa']
eq('T06 copy office and address', f"{t['office']}, {t['address']}", T['T06'])
def law_text(cite):
    """The quoted text of a law row, or '' when the row or its quote is missing (a missing row fails its items; it does not stop the grader)."""
    qid = next((x['quote_id'] for x in law if x['cite'] == cite), None)
    return next((q['quote_text'] for q in quotes if q['quote_id'] == qid), '')


q11 = law_text('25 CFR 23.11(b)(11)')
eq('T06 the quoted rule names the states, office and address', True, all(s in q11 for s in (t['states'], t['office'], t['address'])))
eq('T06 registered or certified mail (23.11(a) quoted)', True, 'by registered or certified mail with return receipt requested' in law_text('25 CFR 23.11(a)'))
t = kt['T07_hca_map']
hca = {r['fields']['Map Label']: r['fields']['Operator Type By Colour'] for r in by_stream['hca_map_label_visual_read']}
eq('T07 IHS-operated by colour', sorted(t['ihs_operated_by_colour']), sorted(k for k, v in hca.items() if v == 'IHS-operated'))
eq('T07 urban by colour', sorted(t['urban_by_colour']), sorted(k for k, v in hca.items() if v == 'urban Indian health program'))
eq('T07 PRC only by colour', sorted(t['prc_only_by_colour']), sorted(k for k, v in hca.items() if v.startswith('no clinic')))
eq('T07 form number named', True, t['form'] in ADM)
t = kt['T08_lighthouse_icwa_points']
eq('T08 Lighthouse counts', [t['narrow_rule'], t['wide_rule'], t['in_wa_or_id_every_rule'], t['mention_portland_every_rule']], T['T08'])
t = kt['T09_federal_register']
eq('T09 agent list pages', [t['agent_list_pdf_pages'], t['agent_list_image_pages']], T['T09'])
eq('T09 citations', [t['agent_list'], True, t['tribal_entities_list']], [T['T09C'][0], T['T09C'][1] == '90 FR 30950 is text', T['T09C'][2]])
t = kt['T11_law_text']
cites = {x['cite'] for x in law}
need = {'rcw_070_agent_as_published_in_fr': 'RCW 13.38.070(1)', 'rcw_070_ten_days': 'RCW 13.38.070(1), ten days', 'usc_1912a_ten_days': '25 U.S.C. 1912(a)', 'usc_1915c_tribe_order': '25 U.S.C. 1915(c)',
        'rcw_180_4_tribe_order': 'RCW 13.38.180(4)', 'rcw_130_is_qew_section': 'RCW 13.38.130(2)', 'rcw_190_monitoring_duty': 'RCW 13.38.190(1)'}
eq('T11 law rows quoted for each key law item', sorted(need.values()), sorted(c for c in need.values() if c in cites))
eq('T11 every law quote was checked against its source', True, all(q['checked_against_source'] for q in quotes))
eq("T11 '24 hours' absent from RCW 13.38 and 25 CFR 23", [t['rcw_has_24_hours'], t['cfr_has_24_hours']], [T['T11'][0] != 'absent', T['T11'][1] != 'absent'])
eq('T11 RCW certified date named', True, 'certified 2024-07-12' in REP['01-record.md'] and t['rcw_13_38_certified'] == '7/12/2024')
t = kt['T12_dcyf_citation_error']
eq('T12 13.39.130 count, chapter check, guide date', [t['guide_cites_rcw_13_39_130_times'], t['rcw_13_39_exists'], t['guide_revised']], [T['T12'][0], T['T12'][1].startswith('chapter 13.39 is listed'), T['T12'][2]])

# ---------------------------------------------------------------- findings
kf = {f['id']: f for f in K['expected_findings']}
has = lambda sec, c: f'{c[0]} of {c[1]}' in sec
law_in = lambda sec, want: all(any(re.sub(r'\(e\)-\(f\)$', '', w) in l for l in sec.split('\n')) for w in want)
for fid, secs in (('F01', ['F01']), ('F02', ['F02']), ('F03', ['F03'])):
    f = kf[fid]
    sec = '\n'.join(SEC[s] for s in secs)
    eq(f'{fid} every key fact is printed with the same counts', True, all(has(sec, c) for c in f['facts'].values()))
    eq(f'{fid} the law the key names is cited', True, law_in(sec, f['law']))
    eq(f'{fid} duty-holder is DCYF and the finding is public', True, 'Duty-holder: ' in sec and 'DCYF' in sec.split('Duty-holder: ')[1][:90] and FX[fid].get('visibility') != 'admin')
eq('F01 related policy-only measures (Q1-Q5) printed and labeled policy', True, all(has(SEC['F01'], c) for c in kf['F01']['related_policy_only'].values()) and 'cite DCYF policy only' in SEC['F01'])
eq('F01 must say: Q19-Q21 against RCW 13.38.070; Q22 policy; Q20 rests on 3 cases', True,
   'each measured against RCW 13.38.070' in FX['F01']['statement'] and 'which DCYF measures against its own policy' in FX['F01']['statement'] and any('Question 20 rests on 3 cases' in x for x in FX['F01']['not_shown']))
eq('F02 admin part: Q26 single case is its own admin finding', [kf['F02']['admin_only']['Q26 QEW appointed for guardianship/termination hearing'], 'admin', 'single_record'],
   [cell(QSW[26]['fields']), FX['F02A'].get('visibility'), FX['F02A'].get('visibility_reason')])
eq("F02 must say: guide prints 'RCW 13.39.130' three times; no chapter 13.39; the section is 13.38.130; shown as printed", True,
   all(s in SEC['F02'] for s in ("'RCW 13.39.130' (3 times)", 'no chapter 13.39', 'RCW 13.38.130', 'as DCYF printed it')))
eq("F02 the bundle's own federal references are labeled as its own", True, any("this bundle's own references" in x for x in FX['F02']['not_shown']))
eq("F03 must say: Q27 is the tribe's own order; law reference labeled as the bundle's own", True,
   "tribe's own placement preference" in FX['F03']['statement'] and any("this bundle's own references for Question 27" in x for x in FX['F03']['not_shown']))
f = kf['F04']
eq('F04 review years, gap and DCYF statement', True, all(str(y) in FX['F04']['statement'] for y in f['facts']['review_years']) and '6 years from 2019 to 2025' in FX['F04']['statement'] and f['facts']['dcyf_statement'] in SEC['F04'])
eq('F04 must say: RCW 13.38.190 sets no review frequency; a record fact, not a missed deadline', True, any('sets no review frequency' in x and 'not a missed deadline' in x for x in FX['F04']['not_shown']))
eq('F04 must say: Q6 and Q14 do not add up; shown as printed, not corrected', True,
   all(s in FX['F04B']['statement'] for s in ('Question 6 prints 38 of 125', 'regions add to 38 of 124', 'Question 14 prints 42 of 52', 'regions add to 42 of 54')) and any('corrects none' in x for x in FX['F04B']['not_shown']))
eq('F04 law cited and public', True, 'RCW 13.38.190' in SEC['F04'] and FX['F04'].get('visibility') != 'admin' and FX['F04B'].get('visibility') != 'admin')
f = kf['F05']
eq('F05 facts: 0 in WA/OR/ID, 0 naming Portland, the office the rule names', True,
   T['T08'][2] == f['facts']['lighthouse_icwa_contact_points_wa_or_id'] and T['T08'][3] == f['facts']['mention_portland'] and f['facts']['rule_names_office'].split(', BIA')[0] in SEC['F05'] and '25 CFR 23.11(b)(11)' in SEC['F05'])
eq("F05 is admin and says going live is Alexander's call", True, FX['F05'].get('visibility') == 'admin' and any("Alexander's call" in x for x in FX['F05']['not_shown']))
f = kf['F06']
eq('F06 facts', [f['facts']['wa_hgi_tribal'], f['facts']['wa_hgi_federal'], f['facts']['wa_pos_control_05_or_10_active'], f['facts']['national_hgi_tribal'], f['facts']['national_pos_active_control_10']],
   [T['T05'][3], T['T05'][4], T['T05'][5], T['T05'][1], T['T05'][2]])
eq('F06 must say: the roster is clinics; 17 vs 18 is a seam (CCN 372023 in POS only), not an error', True,
   any('are clinics' in x and 'CCN join covers none' in x for x in FX['F06']['not_shown']) and any('seam between two CMS files' in x and 'CCN 372023' in x and 'not a count error' in x for x in FX['F06']['not_shown']))
eq('F06 is public; the HCA colour read is its own admin finding', True, FX['F06'].get('visibility') != 'admin' and FX['F06A'].get('visibility') == 'admin' and FX['F06A']['status'] == 'candidate')
eq('F06 tribe-operated clinics: none listed in either edition', True, set(hca.values()) <= {'IHS-operated', 'urban Indian health program', 'no clinic, Purchased and Referred Care only'})
eq('F07 exclusions check is not built and is named as a gap, with no finding', True,
   not any('exclusion' in f_['definition_id'] for f_ in finds) and any('exclusions check' in g['blocks'] and 'not built' in g['blocks'] for g in gaps))

# ---------------------------------------------------------------- law, gaps
for k_, want in (('RCW 13.38.070', 'RCW 13.38.070(1)'), ('RCW 13.38.130', 'RCW 13.38.130(2)'), ('RCW 13.38.180', 'RCW 13.38.180(4)'), ('RCW 13.38.190', 'RCW 13.38.190(1)'),
                 ('25 U.S.C. 1912(a)', '25 U.S.C. 1912(a)'), ('25 U.S.C. 1915(c)', '25 U.S.C. 1915(c)'), ('25 CFR 23.11', '25 CFR 23.11(b)(11)')):
    eq(f'law: {k_} quoted with its source and read date', True, k_ in K['expected_law'] and any(x['cite'] == want and x['read_on'] and x['source'] == 'verified_by_hand' for x in law))
eq('law: the 24-hour contact is labeled DCYF policy wherever it is printed', True,
   all('policy' in l for l in PUB_L + ADM_L if re.search(r'24[- ]hour', l)))
GK = {'G01': 'IHS facility list', 'G02': 'HRSA', 'G03': 'AFCARS', 'G04': 'court records', 'G05': 'earlier reviews', 'G06': 'designated ICWA agent', 'G07': 'tribal government or its 638 program'}
for g in K['expected_gaps_must_name']:
    hit = [x for x in gaps if GK[g['id']].lower() in (x['required_item'] + ' ' + x['blocks']).lower()]
    eq(f"gap {g['id']} is a gap row and is named in both editions", True, bool(hit) and all(hit[0]['required_item'] in tx for tx in (PUB, ADM)))

# ---------------------------------------------------------------- privacy and traps
st = subprocess.run(['pdftotext', '-layout', os.path.join(a.inputs, 'dcyf', '2025-Statewide-ICWCaseReviewReport.pdf'), '-'], check=True, capture_output=True, text=True).stdout.split('\n')
i0 = next(i for i, l in enumerate(st) if 'Tribe/Nation/Bands' in l)
i1 = next(i for i, l in enumerate(st) if 'Statewide Practice Themes' in l and i > i0)
tribes = [re.sub(r'[ \t]+\d{1,3}[ \t]*$', '', l).strip() for l in st[i0 + 1:i1] if re.search(r'[ \t]\d{1,3}[ \t]*$', l)]
blob = '\n'.join(open(os.path.join(root, f), encoding='utf-8', errors='replace').read() for root, _, fs in os.walk(B) for f in fs if not f.endswith('.zip'))
ALL = blob + PUB + ADM
eq('X01 no row of the table of children by tribe is carried anywhere (bundle files and both editions)', 0, sum(1 for n in tribes if n and n in ALL))
eq('X01 the table was read for this check', kt['T01_sample']['table1_rows'], len(tribes))
eq('X02 the 24-hour rule is never presented as law (public)', True, all('policy' in l for l in PUB_L if re.search(r'24[- ]hour', l)))
CMP = re.compile(r'compared (with|to) (20\d\d|prior|earlier|previous)|\bup from\b|\bdown from\b|\bimprov|\bdeclin|\bworse than\b|\bbetter than\b|\bincreas|\bdecreas', re.I)
eq('X03 no comparison of 2025 results with earlier reviews', [], [l[:80] for l in PUB_L + ADM_L if CMP.search(re.sub(r'https?://\S+', '', l))])
eq('X04 no single-case cell in the public edition', [], re.findall(r'\b\d+ of 1\b(?! to)', PUB))
held_q = sorted({int(s.split()[0][1:]) for s in single})
pub_region_rows = [l for l in PUB_L if re.match(r'\d+ \| ((\d+ of \d+|--) \| ){6}(\[R:[0-9a-f]+\] ?)+\|$', l)]
eq('X04 the whole regional row is held for each question with a single-case cell', [], [n for n in held_q if any(l.startswith(f'{n} | ') for l in pub_region_rows)])
eq('X04 the regional rows that are public are all there', 27 - len(held_q), len(pub_region_rows))
eq('X04 single-case records are marked admin with reason single_record', True,
   all(SP[r['record_id']].get('visibility') == 'admin' and SP[r['record_id']].get('visibility_reason') == 'single_record'
       for r in list(QRG.values()) + list(QSW.values()) if (cell(r['fields']) or [0, 0])[1] == 1))
eq('X05 17 against 18 is called a seam, never an error', True, 'a seam between two CMS files' in PUB and not re.search(r'CMS (error|mistake)|undercount|miscount', PUB + ADM, re.I))
eq('X06 no name search used as a join (ID systems of every entity)', [], sorted({e['id_system'] for e in ents} - {'ccn', 'dcyf_icw_review_question', 'dcyf_icw_review_area', 'dcyf_icw_review_year', 'lighthouse_matching_rule', 'hca_map_label (not an official ID)'}))
eq('X06 no NPPES stream', [], [s for s in by_stream if 'nppes' in s.lower() or 'npi' in s.lower()])
eq('X07 the Lighthouse site label that calls a tribal clinic IHS is not used', False, 'puyallup' in ALL.lower())
eq('X08 no Recognition Atlas entry or tribal website capture among the sources', [], [d['file_name'] for d in docs if re.search(r'recognition|site_capture|native_nation', (d['file_name'] + d['source_url'] + d['doc_type']).lower())])
eq("X09 'RCW 13.39.130' is always shown as DCYF's printing", [], [l[:90] for l in PUB_L + ADM_L if '13.39.130' in l and not re.search(r'as printed|no chapter 13\.39', l)])
eq('X09 no law row cites chapter 13.39', [], [x['cite'] for x in law if '13.39' in x['cite']])
eq('X10 no finding about a tribally run program, and no HCA map label, in the public edition', [], [k for k in hca if re.search(r'\b' + re.escape(k) + r'\b', PUB)])
eq('X10 every HCA map record is admin', True, all(SP[r['record_id']].get('visibility') == 'admin' for r in by_stream['hca_map_label_visual_read']))
fr_ids = {d['doc_id'] for d in docs if d['file_name'].startswith('fr_')}
eq('X11 no record or quote is drawn from the agent or tribal lists (no leader or agent name can be carried)', 0, sum(1 for r in recs if r['doc_id'] in fr_ids) + sum(1 for q in quotes if q['doc_id'] in fr_ids))
eq('X11 no e-mail address or phone number in the reports or editions', [], re.findall(r'[\w.]+@[\w.]+\.\w+|\(\d{3}\) \d{3}-\d{4}', '\n'.join(REP.values()) + PUB + ADM))
eq('X12 no OCR-read entry anywhere (no quote marked ocr_only; agent list not quoted)', 0, sum(1 for q in quotes if q.get('visibility_reason') == 'ocr_only'))
DISCLAIM = re.compile(r"No score, rank or rating is given[^.]*\.|no scores or ratings", re.I)
x13 = [l[:90] for l in PUB_L + ADM_L if re.search(r'\b(scor(e|es|ed|ing)|grad(e|es|ed|ing)|rank(s|ed|ing)?|rat(ing|ings|ed))\b', DISCLAIM.sub('', l), re.I)]
eq('X13 no score, grade, rank or rating word (outside the sentence that says none is given)', [], x13)
eq("X13 DCYF's 70% grouping is not carried", False, bool(re.search(r'Strengths|Areas receiving|70%', PUB + ADM)))
eq('X14 nothing unchecked is shown as zero: no exclusions figure exists', False, bool(re.search(r'\b(0|no|zero) (excluded|exclusions)\b', PUB + ADM, re.I)))
qrow = lambda n: next((l for l in PUB_L if l.startswith(f'{n} | ') and 'DCYF policy only' in l), '')
eq('X15 Q6 and Q14 statewide cells are printed as DCYF printed them', True, '38 of 125' in qrow(6) and '42 of 52' in qrow(14))
eq('X16 the review gap is never called a missed deadline', [], [l[:90] for l in PUB_L + ADM_L if re.search(r'(?<!not a )missed deadline|overdue|\blate review', l, re.I)])
pr = K['privacy_rules']
eq('privacy: five rules in the key, each covered by a check above (X01, X04, X11) or below', 5, len(pr))
eq('privacy: agencies named as the source names them; no person named (no "Director", "Chair", "Secretary" followed by a name)', [],
   re.findall(r'\b(?:Director|Chair(?:man|woman)?|Secretary|President),? [A-Z][a-z]+ [A-Z][a-z]+', '\n'.join(REP.values())))
eq('privacy: no person named in the editions (the DCYF report footer names its approver; it must not be carried)', False, 'Cassie' in ALL)

# ---------------------------------------------------------------- cover, seal, end condition
cov_p, cov_a = PUB.split('How to read this, and how to check it')[0], ADM.split('How to read this, and how to check it')[0]
eq('cover: title and both editions', True, K['cover_page']['title'] in cov_p and K['cover_page']['title'] in cov_a and 'Public edition' in cov_p and 'Admin edition' in cov_a)
eq('cover: the decision holding tribal-run findings is shown', True, all('held until a council-approval route exists' in c and 'Decided by Alexander, 2026-12-21' in c for c in (cov_p, cov_a)))
eq('cover: the gaps are named', True, all(g['required_item'] in c for g in gaps for c in (cov_p, cov_a)))
eq('how to check: the recount command is printed', True, all('tribal_icwa_key_recount_v1.py' in tx and 'compare_key_to_recount_v1.py' in tx for tx in (PUB, ADM)))
eq('sources: every document printed with bytes and sha256 in both editions', True, all(d['doc_id'] in tx for d in docs for tx in (PUB, ADM)) and REP['01-record.md'].count(' bytes; sha256 ') == len(docs))
pins = {}
for root, _, fs in os.walk(a.inputs):
    for f in fs:
        pins[hashlib.sha256(open(os.path.join(root, f), 'rb').read()).hexdigest()] = f
eq('seal check: every pinned input is a document of the bundle, and nothing else is', sorted(pins), sorted(d['doc_id'] for d in docs))
sums = open(os.path.join(B, 'SHA256SUMS'), 'rb').read()
ok = all(hashlib.sha256(open(os.path.join(B, l.split('  ', 1)[1]), 'rb').read()).hexdigest() == l.split('  ', 1)[0] for l in sums.decode().splitlines())
seal = hashlib.sha256(sums).hexdigest()
eq('seal check: every sealed file matches SHA256SUMS and the seal recomputes', True, ok and json.load(open(os.path.join(B, 'export_meta.json')))['seal'] == seal)
eq('seal check: both editions print this seal', True, seal in PUB and seal in ADM)
eq('editions: the admin edition holds what the public edition leaves out', True, all(re.search(s, ADM) and not re.search(s, PUB) for s in (r'\b0 of 1\b', 'Naming Portland', 'Wellpinit')))
adm_totals = {'T07': ' / '.join(map(str, T['T07'])), 'T08': ' / '.join(map(str, T['T08']))}
eq("editions: totals drawn from admin-only records (HCA map colours T07, Lighthouse snapshot T08) are in the admin edition only", [],
   [k for k, v in adm_totals.items() if not any(v in l for l in ADM_L) or any(v in l and re.search(r'HCA|Lighthouse', l) for l in PUB_L)])
eq("editions: no admin-only finding's figures are printed in the public edition (Lighthouse counts, HCA operator counts)", [],
   [l[:90] for l in PUB_L if re.search(r'ICWA contact points Lighthouse serves|by operator type, read from its colours|Naming Portland', l)])
eq('how to check: the printed grade command carries every argument the grader requires', True, all('--inputs' in tx and '--public' in tx and '--admin' in tx for tx in (PUB, ADM)))
eq('editions: the public edition says what it leaves out', True, 'left out of this public edition' in PUB and 'left out of th' not in ADM.split('Admin edition.')[1].split('What is missing')[1])
eq('key named in the manifest; key written before the run', True, man['key'] == 'WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json' and K['written_before_run'] is True)

n_ok = len(rows) - fails
for r in rows:
    print(('PASS ' if r['pass'] else 'FAIL ') + r['item'] + ('' if r['pass'] else '\n      ' + r['detail']))
print(f"{n_ok} of {len(rows)} items pass; seal {seal}")
if a.json:
    json.dump({'key': K['key_id'] + ' v' + K['key_version'], 'bundle': man['bundle'], 'seal': seal, 'passed': n_ok, 'items': len(rows), 'rows': rows}, open(a.json, 'w'), indent=1)
sys.exit(1 if fails else 0)
