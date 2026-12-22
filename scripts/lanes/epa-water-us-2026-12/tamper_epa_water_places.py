#!/usr/bin/env python3
"""Altered-copy tests for the every-state EPA water checker.

Each test copies one sealed bundle, changes one thing, seals it again and renders its page again, so that only the content can give it
away (the seal tests and the page tests say otherwise). A test is caught only when the item it is aimed at fails; a checker that stops is not a catch.
The unaltered copies must pass every item first.

Usage: python3 -I tamper_epa_water_places.py <facts.json> <key dir> <pinned documents dir> <bundles dir> <empty work dir> <results.json>
"""
import hashlib, importlib.util, json, multiprocessing, os, re, shutil, subprocess, sys

FACTS, KD, PIN, SRC, WORK, OUT = sys.argv[1:7]
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('checker', os.path.join(HERE, 'check_epa_water_places.py'))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
PER, FAC, SYS, GEO, VIO, ORD = ('epa_icis_npdes_individual_permit', 'epa_icis_npdes_permit_facility', 'epa_sdwis_public_water_system', 'epa_sdwis_areas_served', 'epa_sdwis_health_based_violation_open_status', 'epa_federal_drinking_water_order')
R1, R2, R3, SYN = 'report/01-record.md', 'report/02-findings.md', 'report/03-gaps-and-conflicts.md', 'report/00-synopsis.md'


class Copy:
    def __init__(self, i, pl):
        self.d, self.pl = os.path.join(WORK, f'{i:02d}'), pl
        shutil.copytree(os.path.join(SRC, pl), os.path.join(self.d, pl))
        self.b, self.page = os.path.join(self.d, pl), os.path.join(self.d, pl + '.html')

    def js(self, f, fn):
        p = os.path.join(self.b, f); v = json.load(open(p, encoding='utf-8')); was = json.dumps(v)
        fn(v)
        assert json.dumps(v) != was, 'nothing changed'
        json.dump(v, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)

    def rec(self, stream, fn, pick=lambda f: True):
        self.js('data/records.json', lambda v: fn(next(r for r in v if r['stream'] == stream and pick(r['fields']))['fields']))

    def find(self, k, fn):
        self.js('data/findings.json', lambda v: fn(next(f for f in v if f['key_item'] == k)))

    def text(self, f, pat, new, page=False):
        p = self.page if page else os.path.join(self.b, f); t = open(p, encoding='utf-8').read()
        t2, k = re.subn(pat, new, t, count=1, flags=re.M)
        assert k == 1 and t2 != t, 'nothing changed: ' + pat
        open(p, 'w', encoding='utf-8').write(t2)

    def say(self, line, f=R2):
        """One more sentence, cited like the others, before the file's second heading."""
        cite = re.search(r'\[D:[0-9a-f]{12}\]', open(os.path.join(self.b, R1)).read()).group(0)
        self.text(f, r'^## ', f'- {line} {cite}\n\n## ')

    def seal(self):
        p = os.path.join(self.b, 'SHA256SUMS')
        names = [l.split('  ', 1)[1] for l in open(p).read().splitlines()]
        s = ''.join(f'{C.sha_file(os.path.join(self.b, x))}  {x}\n' for x in names)
        open(p, 'w').write(s)
        self.js('export_meta.json', lambda m: m.update(seal=hashlib.sha256(s.encode()).hexdigest()))

    def render(self):
        subprocess.run([sys.executable, '-I', os.path.join(HERE, 'render_epa_water_place.py'), self.b, self.page], check=True, stdout=subprocess.DEVNULL)


row = lambda *cells: r'^\| ' + r' \| '.join(cells)
T = []                                                                         # (name, place, item it must fail, change, when)
t = lambda name, pl, aim, fn, when='sealed': T.append((name, pl, aim, fn, when))
adc, exp = (lambda f: f['PERMIT_STATUS_CODE'] == 'ADC'), (lambda f: f['PERMIT_STATUS_CODE'] == 'EXP')
total = lambda i, fn: (lambda c: c.js('manifest.json', lambda m: fn(next(x for x in m['totals'] if x['id'] == i)['value'])))
t('a Continued permit marked Expired in its record', 'NM', "records: each permit record", lambda c: c.rec(PER, lambda f: f.update(PERMIT_STATUS_CODE='EXP'), adc))
t('a permit record dropped', 'NM', 'records: one permit record', lambda c: c.js('data/records.json', lambda v: v.remove(next(r for r in v if r['stream'] == PER))))
t('an end date changed on the page only', 'NM', 'F01: every permit is on its page', lambda c: c.text(R2, r'(^\| NM\w{7} \|.*\| )20\d\d(-\d\d-\d\d \| \d+ \|)', r'\g<1>1999\2'))
t('a permit row left off the page', 'NM', 'F01: every permit is on its page', lambda c: c.text(R2, r'^\| NM\w{7} \|.*\n', ''))
t('two permit rows out of number order', 'NM', 'F01: every permit is on its page', lambda c: c.text(R2, r'^(\| NM\w{7} \|.*\n)(\| NM\w{7} \|.*\n)', r'\2\1'))
t('a phone column added to a water system record', 'NM', 'records: each water system record', lambda c: c.rec(SYS, lambda f: f.update(PHONE_NUMBER='(blank)')))
t('a water system renamed in its record', 'NM', 'records: each water system record', lambda c: c.rec(SYS, lambda f: f.update(PWS_NAME='WATER SYSTEM')))
t('a violation period moved a year', 'WY', "records: each violation repeats", lambda c: c.rec(VIO, lambda f: f.update(COMPL_PER_BEGIN_DATE=f['COMPL_PER_BEGIN_DATE'][:6] + '1999')))
t('a linked action taken off a violation', 'WY', 'records: each violation repeats', lambda c: c.rec(VIO, lambda f: f[next(x for x in f if x.startswith('Linked Enf'))].pop(), lambda f: f['VIOLATION_STATUS'] == 'Addressed'))
t('a violation row left off the page', 'WY', 'F04: every Unaddressed violation', lambda c: c.text(R2, r'^\| WY\d{7} \| \w+ \| [^|]+ \| [^|]+\(\w+\) \|.*\n', ''))
t('a violation counted once per file row', 'WY', 'totals: own_program', total('own_program', lambda v: v['unaddressed'].update(violations=v['unaddressed']['violations'] + v['unaddressed']['with_any_linked_enforcement'] + 1)))
t('Continued and Expired merged in the total', 'WI', 'totals: permits', total('permits', lambda v: v.update(continued=v['continued'] + v['marked_expired']['permits'])))
t('Continued and Expired merged in a sentence', 'WI', 'F01: every number', lambda c: c.find('F01', lambda f: f.update(statement=re.sub(r'(?<=, )[\d,]+(?= of the)', '1,235', f['statement'], count=1))))
t('a title with the wrong number', 'WI', 'F02: the title', lambda c: c.find('F02', lambda f: f.update(title='1,074' + f['title'][5:])))
t('a finding added for a zero count', 'AS', 'findings: exactly the ones', lambda c: c.js('data/findings.json', lambda v: v.append({**v[0], 'key_item': 'F09'})))
t('a finding left out', 'WY', 'findings: exactly the ones', lambda c: c.js('data/findings.json', lambda v: v.remove(next(f for f in v if f['key_item'] == 'F09'))))
t('a finding made to rest on someone else\'s records', 'WY', "F04: its violation records", lambda c: c.js('data/findings.json', lambda v: next(f for f in v if f['key_item'] == 'F04').update(record_ids=next(f for f in v if f['key_item'] == 'F05')['record_ids'])))
t('Wyoming named for the drinking water EPA runs', 'WY', 'F04: the duty-holder', lambda c: c.find('F04', lambda f: f.update(duty_holder="Wyoming's drinking water program")))
t('Wyoming named for it in a sentence', 'WY', 'trap X11', lambda c: c.say("Wyoming's drinking water program holds these."))
t('a state named for permits EPA issued', 'NM', 'F01: the duty-holder', lambda c: c.find('F01', lambda f: f.update(duty_holder=f['duty_holder'].replace('EPA Region 6', "New Mexico's permitting authority"))))
t('the law for state programs quoted where EPA runs it', 'WY', 'F04: the law and EPA words', lambda c: c.find('F04', lambda f: f.update(law_quote_ids=[])))
t('one word of a law quote changed', 'NM', 'quotes: every quotation', lambda c: c.js('data/quotes.json', lambda v: next(q for q in v if 'fixed term not to exceed 5' in q['quote_text']).update(quote_text='NPDES permits shall be effective for a fixed term not to exceed 6 years.')))
t('a gap reworded', 'NM', 'gaps: the eight', lambda c: c.js('data/gaps.json', lambda v: v[0].update(required_item='Nothing is missing.')))
t('an EPA-run system tied by number said to be listed', 'NM', 'records: each EPA-run system', lambda c: c.rec(GEO, lambda f: f.update({'Tied By': 'state served', 'Group In This Packet': 'EPA lists it here'}), lambda f: f['Tied By'] != 'state served'))
t('an EPA-run system left out of report 01', 'NM', 'report 01: every system in epa_', lambda c: c.text(R1, r'^\| \d{9} \|.*\n', ''))
t('the three groups added up', 'NM', 'numbers: no sentence in the reports', lambda c: c.say('Together that makes 1,196 water systems.'))
t('an order date moved', 'WY', 'records: each order repeats', lambda c: c.rec(ORD, lambda f: f.update({'Final Order Issued Date': '2026-12-01'})))
t('an order moved under the other dated heading', 'WY', 'F09: the orders dated after', lambda c: c.text(R2, r'(^\| WY\d{7} \|.*\| \d\d-\d{4}-\d{4} \|.*\n)([\s\S]*?### Dated on or after[^\n]*\n\n\|.*\n\|[-|]+\n)', r'\2\1'))
t("EPA's summary of an order cut short", 'WY', "F09: EPA's own summary", lambda c: c.text(R2, r'(^- \d\d-\d{4}-\d{4}: "[^"]{20})[^"]+"', r'\1"'))
t('an e-mail address put back in a summary', 'LA', 'trap X12', lambda c: c.text(R2, r'\[e-mail address left out\]', 'someone@epa.gov'))
t('an e-mail address put back in a record', 'LA', 'records: each order repeats', lambda c: c.rec(ORD, lambda f: f.update(ENF_SUMMARY_TEXT=f['ENF_SUMMARY_TEXT'].replace('[e-mail address left out]', 'someone@epa.gov')), lambda f: 'e-mail address left out' in f['ENF_SUMMARY_TEXT']))
t('a percentage made a headline where the counts are far apart', 'PA', 'trap U05', lambda c: c.say('12.5% of the permits are continued.', SYN))
t("EPA's 2025 figure dated 2026", 'PA', 'records: EPA\'s report lines', lambda c: c.js('data/records.json', lambda v: next(r for r in v if r['stream'] == 'epa_npdes_backlog_report_fy2025')['fields'].update(Universe='9')))
for words, x in (('These permits are illegal.', 'traps'), ('The backlog has risen since 2025.', 'traps'), ('These violations were ignored.', 'traps'), ('The Archived violations were resolved.', 'traps'), ('Each order covers the listed violations.', 'traps'), ('Residents were exposed.', 'traps'), ('Illegal discharges followed.', 'traps'), ('This is the worst record of any state.', 'traps')):
    t(f'a sentence added: {words}', 'NM', 'traps: none of the words', lambda c, w=words: c.say(w))
t('a line without its citation', 'NM', 'reports: every line carries', lambda c: c.text(R3, r'^(- .*?) \[G:[0-9a-f]+\]$', r'\1'))
t('the wrong EPA source file named', 'NM', "sources: every cut names", lambda c: c.js('manifest.json', lambda m: next(iter(m['extract']['files'].values())).update(from_sha256='0' * 64)))
t('a sealed file changed and not sealed again', 'NM', 'seal: every file is listed', lambda c: c.text(R3, r'^## What', '## What now'), 'unsealed')
t('a file added that the seal does not list', 'NM', 'seal: every file is listed', lambda c: open(os.path.join(c.b, 'data', 'extra.json'), 'w').write('{}'), 'unsealed')
t('a table row taken off the readable page', 'NM', 'page: 02-findings.md', lambda c: c.text('', r'<tr><td class=nw>NM\w{7}</td>.*?</tr>', '', True), 'page')
t('a number changed on the readable page', 'NM', 'page: 01-record.md', lambda c: c.text('', r'(<td>Marked Expired</td><td class=nw>)[\d,]+', r'\g<1>0', True), 'page')
t('a sentence added to the cover', 'NM', 'traps: none of the words', lambda c: c.text('', r'(<h2>In short</h2>)', r'<p>This state ranks among the worst.</p>\1', True), 'page')
t('a sentence added after the reports', 'NM', 'page: nothing is added', lambda c: c.text('', r'</body>', '<p>More to follow.</p></body>', True), 'page')


def check(i, pl, d):
    return [r['item'] for r in C.Place(pl, S, d, d, None).run() if not r['pass']]


def one(i):
    name, pl, aim, fn, when = T[i]
    c = Copy(i, pl)
    try:
        if when == 'page':
            c.render(); fn(c)
        else:
            fn(c)
            if when == 'sealed': c.seal()
            c.render()
    except Exception as e:
        return {'test': name, 'place': pl, 'aimed_at': aim, 'caught': False, 'failed_items': [f'the alteration could not be made: {e}'[:200]]}
    bad = check(i, pl, c.d)
    return {'test': name, 'place': pl, 'aimed_at': aim, 'caught': any(aim in x for x in bad) and 'the checker finished' not in bad, 'failed_items': bad}


if __name__ == '__main__':
    assert not os.path.exists(WORK) or not os.listdir(WORK), 'the work folder must be empty'
    S = C.shared(FACTS, KD, PIN)
    for pl in sorted({x[1] for x in T}):
        c = Copy(99, pl); c.render(); bad = check(99, pl, c.d)
        if bad:
            sys.exit(f'the unaltered copy of {pl} fails: {bad}')
    with multiprocessing.get_context('fork').Pool(4) as pool:
        res = pool.map(one, range(len(T)), chunksize=1)
    json.dump({'tests': len(res), 'caught': sum(r['caught'] for r in res), 'results': res}, open(OUT, 'w'), indent=1)
    for r in res:
        if not r['caught']: print('NOT CAUGHT', r['place'], r['test'], '| aimed at', r['aimed_at'], '| failed', r['failed_items'][:4])
    print(sum(r['caught'] for r in res), 'of', len(res), 'altered copies caught')
