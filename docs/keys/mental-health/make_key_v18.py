#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.18 from key v0.17 and the sealed v15 bundle. v16 changes one thing: a plain-language
synopsis at the front of the bundle, report/00-synopsis.md, inside the seal (Alexander 2026-12-20 07:36 UTC: "Every lane, vertical
lane should have a human readable easily readable synopsis attached to the front of the packet bundle"; the housing lane's convention,
relayed by the coordinator: every line cited so shared check 7 verifies it, the readable PDF prints it right after the cover).
No number is typed by hand: every number the synopsis must show is read from the v15 manifest's sealed totals or the v15 data files.
Usage: python3 -I make_key_v18.py <key v0.17> <v15 bundle dir> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); B15 = sys.argv[2]
assert K['key_version'] == '0.17'
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
man = json.load(open(os.path.join(B15, 'manifest.json')))
meta = json.load(open(os.path.join(B15, 'export_meta.json')))
dat = {n: json.load(open(os.path.join(B15, 'data', n + '.json'))) for n in ('documents', 'law', 'findings', 'gaps')}
T = {t['id']: t['value'] for t in man['totals']}
TW = {t['id']: t['what'] for t in man['totals']}
assert [t['id'] for t in man['totals']][-1] == 'T67' and len(man['totals']) == 67
def f(v):
    # thousands commas, decimals kept as published; totals carry some published values as text ("9028.11")
    if isinstance(v, str) and re.fullmatch(r'\d+(\.\d+)?', v):
        i, _, d = v.partition('.')
        return f'{int(i):,}' + ('.' + d if d else '')
    return f'{v:,}' if isinstance(v, (int, float)) else str(v)
fid = {x['finding_id'][:12]: x['finding_id'] for x in dat['findings']}
gid = {x['gap_id'][:12]: x['gap_id'] for x in dat['gaps']}
assert all(x.get('visibility') == 'public' for x in dat['findings']) and len(fid) == 4
t25_date = re.search(r'field reads (\d{4}-\d\d-\d\d)', TW['T25']).group(1)
FILE = 'report/00-synopsis.md'
TITLE = '# Washington mental health facilities: what public records show'
H = ['## Scope', '## Sources', '## Method', '## At a glance: the core numbers', '## 1. Hospitals and their inspections',
     '## 2. Restraint, seclusion and drugs', '## 3. Owners', '## 4. Prescribers', '## 5. Beyond the hospitals', '## What public files cannot show']
MUST = {
    '## Scope': [[f"{T['T29'][2]} Washington hospitals", 'psychiatric beds'], [f(T['T53'][0]), f(T['T66'][0]), 'never added together']],
    '## Sources': [[f"{len(dat['documents'])} source documents", f"{len(dat['law'])} law"]],
    '## Method': [['official IDs'], ['self-reported'], ['only a name or an address', 'admin edition'], ['missing', 'never counted as zero'], ['never named']],
    '## At a glance: the core numbers': [
        [f"{T['T29'][2]} hospitals", f"{T['T29'][0]} psychiatric hospitals", f"{f(T['T03'])} beds", f"{T['T29'][1]} general", f"{f(T['T28'][1])} psychiatric unit beds"],
        [f"{f(T['T31'][2])} citations", f"{T['T31'][3]} of the {T['T01']}", f(T['T32'][0]), f(T['T32'][2]), f(T['T32'][4])],
        [f"{f(T['T34'][0])} citations", 'whole hospital'],
        [f(T['T23'][0]), f(T['T24'][0]), 'Harborview', f(T['T23'][2]), f(T['T24'][2])],
        [f"{T['T30'][1]} of the {T['T28'][0]}"],
        [f"{T['T61'][1]} of the {f(T['T53'][0])}", 'exclusion list'],
        [f"{T['T57'][1]} people", f"{T['T17'][2]} organizations"],
        [f"${f(T['T41'][5])}", f"{T['T41'][4]} person-days"]],
    '## 1. Hospitals and their inspections': [
        [f"{T['T01']} Washington psychiatric hospital", f"{T['T02']} active"], ['Western State Hospital', 'Puget Sound Behavioral Health', 'health and safety'],
        [T['T33'][0], T['T33'][1]], [f(T['T43'][1]), "inspectors' own words"], ['RCW 72.01.050(1)'], ['BHC Fairfax', t25_date]],
    '## 2. Restraint, seclusion and drugs': [
        [f(T['T14'][0]), f(T['T14'][2]), f(T['T14'][1]), f(T['T14'][3])], ['chemical restraint', 'not measured'],
        [f(T['T27'][0]), f(T['T27'][1]), 'blank', 'not zero']],
    '## 3. Owners': [
        [f"{T['T17'][2]} organizations", f"{T['T57'][0]} individual owner records", f"{T['T57'][1]} people"], ['private-equity', 'REIT', 'blank box'],
        [f"{T['T58'][2]}", 'official ID'], [f"{T['T59'][3]}", 'same name']],
    '## 4. Prescribers': [
        [f"{f(T['T53'][0])} Washington prescribers"], [f(T['T63'][0]), f(T['T63'][3]), f"{T['T63'][4]} of the {T['T29'][2]}"],
        [f"{T['T61'][1]}", T['T61'][2], T['T61'][3]], [f(T['T56'][0])]],
    '## 5. Beyond the hospitals': [
        [f"{T['T66'][0]} listings", 'no facility ID'], [f"{T['T39'][0]}", f"{T['T39'][1]}"], [f(T['T40'][2]), 'court orders'],
        [f"${f(T['T41'][5])}"], [f(T['T44'][0]), 'Disability Rights Washington'], [f"{T['T15'][3]}", 'psychiatric residential treatment']]}
CANNOT = ['f7a23302366c', '0b02e43997f5', 'da7a5115c828', 'cf12b616d64f', '2d47d418f944', 'bb53e77ba206', '27d9d004c6ff', 'fde4fcc675e4',
          '446ae8d4bae5', '2df31e247850', 'f984a4e59780']
pops = {'roster': T['T29'][2], 'prescribers': T['T53'][0], 'listings': T['T66'][0]}
ban_numbers = sorted({pops['roster'] + pops['listings'], pops['roster'] + pops['prescribers'], pops['prescribers'] + pops['listings'], sum(pops.values())})
K['key_version'] = '0.18'
K['written'] = '2026-12-20, before any v16 builder change'
K['written_before_run'] = True
K['status'] = ('Answer key v0.18 for the WA mental-health facilities bundle, written before any v16 builder change. v16 changes one thing: a plain-language '
               f'synopsis at the front of the bundle, {FILE}, inside the seal, every line cited so shared check 7 verifies it, every number read from the '
               'sealed totals (Alexander 2026-12-20 07:36 UTC; the housing lane\'s convention). Records, quotes, gaps, findings, law, totals, spines and '
               'reports 01 to 04 are v15\'s, unchanged.')
K['slice']['checker'] = 'export-format/tools/check_bundle.py'
K['slice']['checker_sha256_prefix'] = '4f1a2f9a'
K['slice']['checker_note'] = ('4f1a2f9a = 4f08b07e plus two additive allowances (the optional report/00-synopsis.md, held to checks 7 and 12 when present, '
                              'and optional compressed explorer copies); the old checker is kept beside it as check_bundle_909991e2.py')
K['synopsis'] = {
    'file': FILE, 'title': TITLE, 'headings_in_order': H,
    'intro_rule': 'the line after the title is one italic line (skipped by check 7) saying the codes at line ends name what each line rests on',
    'section_must': MUST,
    'must_cite_findings': sorted(fid.values()),
    'cannot_show_section': '## What public files cannot show',
    'cannot_show_must_cite_gaps': [gid[g] for g in CANNOT],
    'ban_numbers': [f(n) for n in ban_numbers] + [str(n) for n in ban_numbers],
    'ban_numbers_why': 'sums of populations that are never added together: the 33-hospital roster, the 33,339 Part D prescribers and the 328 SAMHSA listings',
    'ban_words_regex': r'\b(score[sd]?|scoring|rank(s|ed|ing|ings)?|rating[s]?|rated|stars?|worst|best|top|grade[sd]?|risk[sy]?|dangerous)\b',
    'number_rule': ('every number in a synopsis fact line, with its citation codes removed, is a number that appears in the sealed manifest totals '
                    '(what, value, count unit or rule), in a finding or law cite the same line cites, in a document release or read date, or is the '
                    'count of the bundle\'s documents or law rows; numbers are compared with commas removed'),
    'visibility_rule': 'no synopsis line cites a quote, record or finding whose visibility is admin, so the public edition prints the synopsis whole',
    'pdf_rule': 'the readable editions print the synopsis right after the cover, without the codes (renderer; not graded by this key)'}
K['traps_must_not_appear'] += [
    {'id': 'X100', 'trap': 'No synopsis, a synopsis outside the seal, or one without its parts in order',
     'check': f'{FILE} exists and is listed in SHA256SUMS; its first line is the title; the next non-empty line is italic; synopsis.headings_in_order appear as '
              'the only ## headings, in that order, each followed by at least one fact line.'},
    {'id': 'X101', 'trap': 'A synopsis line without a citation, with one that does not resolve, or citing an admin item',
     'check': 'every synopsis fact line carries a citation code that resolves to exactly one bundle item (or a law cite in law.json); none cites a quote, '
              'record or finding marked admin.'},
    {'id': 'X102', 'trap': 'A number in the synopsis that is not in the sealed bundle',
     'check': 'synopsis.number_rule holds on every fact line.'},
    {'id': 'X103', 'trap': 'Populations added together, or score words, in the synopsis',
     'check': 'no synopsis line holds a synopsis.ban_numbers value at a number boundary or a word matching synopsis.ban_words_regex (case-insensitive).'},
    {'id': 'X104', 'trap': 'A synopsis that leaves out the core numbers or bends them',
     'check': 'for each heading in synopsis.section_must, every group appears together in one fact line of that section.'},
    {'id': 'X105', 'trap': 'A synopsis that skips a finding or the limits',
     'check': "all 4 findings are cited somewhere in the synopsis; each gap in cannot_show_must_cite_gaps is cited in a line of 'What public files cannot show'."},
    {'id': 'X106', 'trap': 'Anything besides the synopsis moving in v16',
     'check': 'data files records, quotes, gaps, contradictions, documents, entities, findings, law, routing, spine and records_spine are byte-identical to v15\'s; '
              "slim_index equals v15's except 'supersedes'; manifest totals equal v15's; reports 01 to 04 are byte-identical to v15's."}]
K['unchanged_v18'] = {
    'from_seal': meta['seal'],
    'data_file_sha256': {n: sha_f(os.path.join(B15, 'data', n + '.json')) for n in
                         ('records', 'quotes', 'gaps', 'contradictions', 'documents', 'entities', 'findings', 'law', 'routing', 'spine', 'records_spine')},
    'slim_index_without_supersedes_sha256': hashlib.sha256(json.dumps({k: v for k, v in json.load(open(os.path.join(B15, 'data', 'slim_index.json'))).items()
                                                                       if k != 'supersedes'}, sort_keys=True).encode()).hexdigest(),
    'totals_sha256': hashlib.sha256(json.dumps(man['totals'], sort_keys=True).encode()).hexdigest(),
    'report_sha256': {r: sha_f(os.path.join(B15, 'report', r)) for r in sorted(os.listdir(os.path.join(B15, 'report')))},
    'rule': 'v16 = v15 plus report/00-synopsis.md (listed in SHA256SUMS) and the supersedes line naming v15'}
assert sorted(K['unchanged_v18']['report_sha256']) == ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']
K['decision_v18'] = {
    'basis': ('Alexander 2026-12-20 07:36 UTC, after the elder-care synopsis he pasted: "Every lane, vertical lane should have a human readable easily readable '
              'synopsis attached to the front of the packet bundle." Its parts follow his pasted elder-care synopsis: scope, sources and method, the core numbers '
              'at a glance, themed sections, and what public files cannot show.'),
    'one_change': f'{FILE}, written by the builder from the sealed totals, findings and gaps',
    'no_new_facts': 'the synopsis restates sealed facts in plain words; it adds no finding, total, record or join',
    'not_changed': 'every v15 data file, total and report 01 to 04',
    'standing_rule': 'Alexander 2026-12-20 03:23 UTC: the national slices get a synopsis too, under their own key.'}
json.dump(K, open(sys.argv[3], 'w'), indent=1, ensure_ascii=False)
print('written v0.18', len(K['traps_must_not_appear']), ban_numbers)
print(json.dumps(MUST, ensure_ascii=False)[:3000])
