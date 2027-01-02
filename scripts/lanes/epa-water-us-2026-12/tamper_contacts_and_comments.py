#!/usr/bin/env python3
"""Altered-copy tests for check_contacts_and_comments.py: one change to one packet each, all checked in one run, after the unaltered packets pass.

Run: python3 -I tamper_contacts_and_comments.py <dir with EPA's CSV files> <key folder> <folder of packets> <Washington's own packet> <folder of pages> <work folder> <out.json>
"""
import csv, json, os, re, shutil, subprocess, sys

csv.field_size_limit(1 << 30)
NAT, KD, SRC, WA, PAGES, WORK, OUT = sys.argv[1:8]
CON, ADR, COM = 'epa_sdwis_water_system_contact_details', 'epa_icis_npdes_facility_address', 'epa_sdwis_sanitary_survey_comments'
R05 = 'report/01-record.md'
path = lambda p, f: os.path.join(WORK, 'pages', p + '.html') if f == 'page' else os.path.join(WORK, 'built', p, f)


def text(f, pat, new):
    def fn(p):
        t = open(path(p, f), encoding='utf-8').read(); t2 = re.sub(pat, new, t, count=1, flags=re.M)
        assert t2 != t, 'the change changed nothing'
        open(path(p, f), 'w', encoding='utf-8').write(t2)
    return fn


def rec(stream, fn, pick=lambda f: True):
    def go(p):
        v = json.load(open(path(p, 'data/records.json'), encoding='utf-8')); f = next(r['fields'] for r in v if r['stream'] == stream and pick(r['fields']))
        before = dict(f); fn(f); assert f != before, 'the change changed nothing'
        json.dump(v, open(path(p, 'data/records.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    return go


def total(p):
    v = json.load(open(path(p, 'manifest.json'))); next(t for t in v['totals'] if t['id'] == 'contacts_and_comments')['value']['comments'] += 1
    json.dump(v, open(path(p, 'manifest.json'), 'w'))


def home_address(p):
    homes = {l.split('\t')[0] for l in open(os.path.join(KD, 'US_EPA_WATER_annex_home_permits_v0.9.tsv'))}
    with open(os.path.join(NAT, 'ICIS_FACILITIES.csv'), encoding='utf-8', errors='replace') as fh:
        return next(r['LOCATION_ADDRESS'] for r in csv.DictReader(fh) if r['NPDES_ID'] in homes and r['NPDES_ID'][:2] == p and re.match(r'\d+ \w+ \w+ \w+', r['LOCATION_ADDRESS']))


def comment_name(p):
    g = next(l.split('\t') for l in open(os.path.join(KD, 'US_EPA_WATER_annex_comment_names_left_out_v0.9.tsv')) if l.startswith(p))
    with open(os.path.join(NAT, 'SDWA_SITE_VISITS.csv'), encoding='utf-8', errors='replace') as fh:
        return next(r['VISIT_COMMENTS'][int(g[2]):int(g[3])] for r in csv.DictReader(fh) if r['PWSID'] == g[0] and r['VISIT_ID'] == g[1])


T = [('a phone number changed in a record', 'NM', 'records: every contact row', rec(CON, lambda f: f.update(PHONE_NUMBER='555-010-0100'))),
     ('an e-mail address shortened in a record', 'OR', 'records: every contact row', rec(CON, lambda f: f.update(EMAIL_ADDR=f['EMAIL_ADDR'][:-4]), lambda f: f['EMAIL_ADDR'])),
     ('a street address changed in a record', 'SC', 'records: every facility address', rec(ADR, lambda f: f.update(LOCATION_ADDRESS='1 MAIN ST'))),
     ('a comment reworded in a record', 'CO', 'records: every comment', rec(COM, lambda f: f.update(VISIT_COMMENTS=f['VISIT_COMMENTS'] + ' No issues.'))),
     ('a comment row taken off the page', 'MO', 'page: every comment', text(R05, r'^\| MO\w+ \| \d{4}-.*\n', '')),
     ('a contact row taken off the page', 'LA', 'page: every contact row', text(R05, r'^\| LA\w{7} \| .*@.*\n', '')),
     ('an address row changed on the page', 'MT', 'page: the address', text(R05, r'^(\| MT\w{7} \| )[^|]+( \| [^|]* \| [^|]* \|)$', r'\g<1>1 MAIN ST\g<2>')),
     ('the count of comments changed', 'UT', 'total: equals the key', total),
     ("a person's name put back in a comment", 'MD', 'names: none of the names', lambda p: text(R05, r'\[name left out\](?= stands)', comment_name(p))(p)),
     ("a person's name put back on the readable page only", 'NJ', 'names: none of the names', lambda p: text('page', r'</body>', '<p>' + comment_name(p) + '</p></body>')(p)),
     ("a home's street address put back in a report", 'NY', 'addresses: no street address', lambda p: text(R05, r'\Z', '\n' + home_address(p) + '\n')(p)),
     ("a home's street address put back in a record", 'PA', 'records: every facility address', lambda p: rec(ADR, lambda f: f.update(LOCATION_ADDRESS=home_address(p)), lambda f: f['LOCATION_ADDRESS'] == '[address left out]')(p)),
     ('the security evaluation code added', 'ID', 'X17', rec('epa_sdwis_complete_sanitary_surveys', lambda f: f.update(SECURITY_EVAL_CODE='N'))),
     ('a line of it changed on the readable page only', 'KS', 'page: the last part of report 01 is printed whole', text('page', r'\d{3}-\d{3}-\d{4}(?=</td>)', '555-010-0100')),
     ('a line without a citation', 'NE', 'the last part of report 01: every line carries', text(R05, r'\Z', '\nThese comments show the trouble.\n'))]
shutil.rmtree(WORK, ignore_errors=True); os.makedirs(os.path.join(WORK, 'pages'))
only = ','.join(p for _, p, _, _ in T)
assert len(set(only.split(','))) == len(T)
for p in only.split(','):
    shutil.copytree(os.path.join(SRC, p), os.path.join(WORK, 'built', p)); shutil.copy(os.path.join(PAGES, p + '.html'), os.path.join(WORK, 'pages'))


def check(out):
    j = os.path.join(WORK, out)
    subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'check_contacts_and_comments.py'), NAT, KD, os.path.join(WORK, 'built'), WA, '--pages', os.path.join(WORK, 'pages'), '--only', only, '--json', j], stdout=subprocess.DEVNULL)
    return [(r['packet'], r['item']) for r in json.load(open(j)) if not r['pass']]


first = check('unaltered.json')
if first:
    raise SystemExit(f'the unaltered packets fail: {first}')
for _, p, _, fn in T:
    fn(p)
bad = check('altered.json')
rows = [{'test': n, 'place': p, 'aimed_at': aim, 'caught': any(q == p and aim in i for q, i in bad)} for n, p, aim, _ in T]
json.dump(rows, open(OUT, 'w'), indent=1)
for r in rows:
    if not r['caught']:
        print('NOT CAUGHT', r)
print(sum(r['caught'] for r in rows), 'of', len(rows), 'altered copies caught')
raise SystemExit(not all(r['caught'] for r in rows))
