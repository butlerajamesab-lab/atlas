#!/usr/bin/env python3
"""Altered-copy tests for the national roll-up's checker.

Each test copies the sealed roll-up, changes one thing, seals it again and renders its page again. It is caught only when the item it is aimed at fails.
The unaltered copy must pass every item first.

Usage: python3 -I tamper_epa_water_rollup.py <national csv dir> <key dir> <pinned documents dir> <roll-up bundle> <dir with XX/ packets> <Washington bundle dir> <empty work dir> <results.json>
"""
import hashlib, importlib.util, json, multiprocessing, os, re, shutil, subprocess, sys

NAT, KD, PIN, SRC, PACKETS, WA, WORK, OUT = sys.argv[1:9]
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('rollup_checker', os.path.join(HERE, 'check_epa_water_rollup.py'))
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
R1, R2, R3, SYN = 'report/01-record.md', 'report/02-findings.md', 'report/03-gaps-and-conflicts.md', 'report/00-synopsis.md'


class Copy:
    def __init__(self, i):
        self.b, self.page = os.path.join(WORK, f'{i:02d}', 'US'), os.path.join(WORK, f'{i:02d}', 'US.html')
        shutil.copytree(SRC, self.b)

    def js(self, f, fn):
        p = os.path.join(self.b, f); v = json.load(open(p, encoding='utf-8')); was = json.dumps(v)
        fn(v)
        assert json.dumps(v) != was, 'nothing changed'
        json.dump(v, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)

    def total(self, k, fn):
        self.js('manifest.json', lambda m: fn(next(t['value'] for t in m['totals'] if t['id'] == k)))

    def rec(self, stream, fn, pick=lambda r: True):
        self.js('data/records.json', lambda v: fn(next(r for r in v if r['stream'] == stream and pick(r))['fields']))

    def find(self, k, fn):
        self.js('data/findings.json', lambda v: fn(next(f for f in v if f['key_item'] == k)))

    def text(self, f, pat, new, page=False):
        p = self.page if page else os.path.join(self.b, f); t = open(p, encoding='utf-8').read()
        t2, k = re.subn(pat, new, t, count=1, flags=re.M | re.S)
        assert k == 1 and t2 != t, 'nothing changed: ' + pat
        open(p, 'w', encoding='utf-8').write(t2)

    def say(self, line, f=R2):
        cite = re.search(r'\[D:[0-9a-f]{12}\]', open(os.path.join(self.b, R1)).read()).group(0)
        self.text(f, r'^## ', f'- {line} {cite}\n\n## ')

    def seal(self):
        p = os.path.join(self.b, 'SHA256SUMS')
        s = ''.join(f'{R.C.sha_file(os.path.join(self.b, x))}  {x}\n' for x in [l.split('  ', 1)[1] for l in open(p).read().splitlines()])
        open(p, 'w').write(s)
        self.js('export_meta.json', lambda m: m.update(seal=hashlib.sha256(s.encode()).hexdigest()))

    def render(self):
        subprocess.run([sys.executable, '-I', os.path.join(HERE, 'render_epa_water_place.py'), self.b, self.page], check=True, stdout=subprocess.DEVNULL)


T, t = [], lambda name, aim, fn, when='sealed': T.append((name, aim, fn, when))
at = lambda c: (lambda r: r['entity_id'] == 'place:' + c)
swap = lambda c: c.text(R1, r'^(\| Alabama \|[^\n]*)\n(\| Alaska \|[^\n]*)\n', r'\2\n\1\n')
t('a system shown in two packets counted twice', 'national systems equals', lambda c: c.total('national', lambda v: v.update(systems=v['systems'] + 11)))
t('Expired permits added to Continued', 'national permits equals', lambda c: c.total('national', lambda v: v['permits'].update(continued=v['permits']['continued'] + v['permits']['marked_expired']['permits'])))
t('the permits outside the 57 places left out of the total', 'national permits equals', lambda c: c.total('national', lambda v: v['permits'].update(individual=v['permits']['individual'] - 15)))
t('one unplaced system dropped from the list', 'national epa_run_not_placed', lambda c: c.total('national', lambda v: v['epa_run_not_placed'].pop()))
t('violations at a system shown twice counted twice', 'national unaddressed_active', lambda c: c.total('national', lambda v: v['unaddressed_active'].update(violations=5984)))
t('the two dated groups of orders merged', 'national federal_orders', lambda c: c.total('national', lambda v: v['federal_orders'].update(pairs_dated_before_every_listed_violation_began=1113)))
t("a packet's seal changed", 'each packet with its seal', lambda c: c.total('places', lambda v: v['OR'].update(seal='0' * 64)))
t("one place's Expired count changed in its record", 'luminari_place_permit_counts', lambda c: c.rec('luminari_place_permit_counts', lambda f: f.update({'Expired (EXP)': '1072'}), at('WI')))
t("one place's Archived count changed in its record", 'luminari_place_drinking_water_counts', lambda c: c.rec('luminari_place_drinking_water_counts', lambda f: f.update({'Own Program: Archived': '0'}), at('TX')))
t("a far-apart mark taken off", 'luminari_place_permit_counts', lambda c: c.rec('luminari_place_permit_counts', lambda f: f.update({'State-Issued Counts Far Apart': 'no'}), at('PA')))
t('a state written in for a system whose state EPA leaves blank', 'where each of those systems', lambda c: c.rec('epa_sdwis_areas_served', lambda f: f.update(STATE_SERVED=['NY']), lambda r: r['fields']['PWSID'] == '020000002'))
t('a permit outside the 57 places given another status', "epa_icis_npdes_individual_permit: each repeats", lambda c: c.rec('epa_icis_npdes_individual_permit', lambda f: f.update(PERMIT_STATUS_CODE='ADC'), lambda r: r['fields']['PERMIT_STATUS_CODE'] == 'EXP'))
t('a street address column added', 'epa_sdwis_public_water_system: each repeats', lambda c: c.rec('epa_sdwis_public_water_system', lambda f: f.update(ADDRESS_LINE1='1')))
t('a place left out of the permit table', "table: Discharge permits", lambda c: c.text(R1, r'^\| Ohio \|[^\n]*\n', ''))
t('two places out of alphabetical order', 'table: Discharge permits', swap)
t('a number changed in the drinking water table', "table: Drinking water: each place's own", lambda c: c.text(R1, r"(## Drinking water: each place's own.*?\| Idaho \| )[\d,]+", r'\g<1>9'))
t('a number changed in the EPA region table', 'table: Drinking water: systems directly', lambda c: c.text(R1, r'(## Drinking water: systems directly.*?\| Montana \| )[\d,]+', r'\g<1>9'))
t('the two order columns swapped for one place', 'table: Federal drinking water orders', lambda c: c.text(R1, r'(## Federal drinking water orders.*?\| Alabama \| 10 \| 3 \| 3 \| )0 \| 3', r'\g<1>3 | 0'))
t("EPA's report line changed", "table: EPA's own backlog report", lambda c: c.text(R1, r'(## EPA\'s own backlog.*?\| Alabama \| )139', r'\g<1>140'))
t('an unplaced system taken off the page', 'could be given no place', lambda c: c.text(R1, r'^\| 020000002 \|[^\n]*\n', ''))
t('a permit outside the 57 places taken off the page', 'table: Individual permits numbered outside', lambda c: c.text(R1, r'^\| GM0000001 \|[^\n]*\n', ''))
t('a seal changed in the packet table', 'table: Each packet', lambda c: c.text(R1, r'(\| or-epa-water-2026-12-v2 \| )\w{8}', r'\g<1>00000000'))
t('a finding counts one place too many', 'N02: the count', lambda c: c.find('N02', lambda f: f.update(count=f['count'] + 1)))
t('a finding title changed', 'N03: the title', lambda c: c.find('N03', lambda f: f.update(title=f['title'].replace('5,983', '5,984'))))
t('a finding statement changed', 'N05: every number', lambda c: c.find('N05', lambda f: f.update(statement=f['statement'].replace('617', '618'))))
t('a far-apart place dropped from the list', 'N07: the places', lambda c: c.text(R2, r'Arizona, Colorado, ', 'Arizona, '))
t('a finding left out of report 04', 'report 04: each finding', lambda c: c.text('report/04-findings-packet.md', r'^- In 10 places[^\n]*\n', ''))
t('a finding made admin', 'N01: public', lambda c: c.find('N01', lambda f: f.update(visibility='admin')), 'page')
t("EPA's sentence on Wyoming changed", 'quote:', lambda c: c.js('data/quotes.json', lambda v: v[0].update(quote_text=v[0]['quote_text'].replace('Wyoming, ', ''))))
t('a ranking sentence', 'traps: none of the words', lambda c: c.say('Wisconsin has the worst record.'))
t('a change since 2025', 'traps: none of the words', lambda c: c.say('The backlog has grown since 2025.'))
t('Archived called resolved', 'traps: none of the words', lambda c: c.say('Archived violations were resolved.'))
t('an order said to cover a violation', 'traps: none of the words', lambda c: c.say('These orders cover the violations listed.'))
t('a percentage', 'trap U05', lambda c: c.say('In all, 18% are continued.'))
t('a number from nowhere', 'numbers: no sentence', lambda c: c.say('There are 777 more.'))
t('an e-mail address', 'trap X12', lambda c: c.say('Write to someone@example.gov.'))
t('a line without a citation', 'every line carries a citation', lambda c: c.text(R3, r'^## ', 'More to come.\n\n## '))
t('a gap taken out of the synopsis', 'gaps: each is printed', lambda c: c.text(SYN, r'^- The federal orders themselves[^\n]*\n', ''))
t('a file changed after sealing', 'seal: every file', lambda c: c.text(R3, r'What is missing', 'What is Missing'), 'unsealed')
t('a row taken off the readable page', 'page: 01-record.md', lambda c: c.text('', r'<tr><td>Ohio</td>.*?</tr>', '', True), 'page')
t('a sentence added to the cover', 'traps: none of the words', lambda c: c.text('', r'(<h2>In short</h2>)', r'<p>These states rank among the worst.</p>\1', True), 'page')
t('a sentence added after the reports', 'page: nothing is added', lambda c: c.text('', r'</body>', '<p>More to follow.</p></body>', True), 'page')

# the parts added in key v0.4
VA, SY = 'luminari_place_visit_and_formal_action_counts', 'luminari_place_sanitary_survey_counts'
over = lambda fn: (lambda c: c.total('national', lambda v: fn(v['oversight'])))
t('visits to industrial users counted nationally', 'national oversight, visits', over(lambda v: v['visits']['majors'].update(visited_in_last_year=3176)))
t('majors in force and majors marked Expired added', 'national oversight, visits', over(lambda v: v['visits']['majors'].update(permits=6845)))
t('the places added up and called the national count of actions', 'national oversight, formal_actions', over(lambda v: v['formal_actions'].update(distinct_actions=57640)))
t('a penalty counted in two places', 'national oversight, formal_actions', over(lambda v: v['formal_actions'].update(federal_penalties_each_action_once=129769795.82)))
t('an action in two places left out of the list', 'national oversight, actions_shown', over(lambda v: v['actions_shown_in_more_than_one_place'].pop()))
t('Expired permits added to Continued after the end date', 'national oversight, after_the_end_date', over(lambda v: v['after_the_end_date']['continued'].update(with_neither=7551)))
t('surveys counted from a calendar quarter', 'national oversight, sanitary_surveys', over(lambda v: v['sanitary_surveys']['all_active_systems']['CWS'].update(in_five_years=47824)))
t('a wrong count printed beside the right one', 'no oversight figure', over(lambda v: v.update(community_if_calendar=[41687, 47824])))
t("Washington's Expired permits left out of its record", VA, lambda c: c.rec(VA, lambda f: f.update({'Expired (EXP), Visited Since The End Date': '0'}), at('WA')))
t("one place's penalties changed in its record", VA, lambda c: c.rec(VA, lambda f: f.update({'Federal Penalties, Each Action Once': '0.01'}), at('AK')))
t("EPA's note on a place's data not marked", VA, lambda c: c.rec(VA, lambda f: f.update({"EPA's Page Of Known Data Problems Is Quoted On This Place's Permit Data": 'no'}), at('OR')))
t("one place's survey count changed in its record", SY, lambda c: c.rec(SY, lambda f: f.update({'Own Program: CWS, None Recorded': '9999'}), at('WA')))
t('a number changed in the visits table', 'table: Visits at the major', lambda c: c.text(R1, r'(## Visits at the major.*?\| Washington \| 92 \| )43', r'\g<1>44'))
t('a place left out of the visits table', 'table: Visits at the major', lambda c: c.text(R1, r'(## Visits at the major.*?)\| Ohio \|[^\n]*\n', r'\1'))
t('visits and actions swapped after the end date', 'table: After the end date', lambda c: c.text(R1, r'(## After the end date.*?\| Washington \| 277 \| )205 \| 38', r'\g<1>38 | 205'))
t('a penalty changed in the actions table', 'table: Formal enforcement actions', lambda c: c.text(R1, r'(## Formal enforcement actions.*?\| Washington \|[^\n]*?\$)(\d)', r'\g<1>9\g<2>'))
t('a number changed in the survey table', 'table: Complete sanitary surveys: each', lambda c: c.text(R1, r'(## Complete sanitary surveys: each.*?\| Washington \| 2,309 \| )1,191', r'\g<1>1,192'))
t('a number changed in the table of systems under a region', 'table: Complete sanitary surveys: systems', lambda c: c.text(R1, r'(## Complete sanitary surveys: systems.*?\| Washington \| )(\d)', r'\g<1>9\g<2>'))
t('the national count of actions called a sum', 'trap X24', lambda c: c.text(R1, r'counted once here, so the lines above add up to more', 'the lines above add up to this'))
t("the line on Washington's Expired permits taken out", "Washington's Expired permits are said", lambda c: c.text(R1, r"its Expired permits are read from EPA's file here", 'it is Washington'))
t('a place with a note left off the line', "the places EPA's page has a note on", lambda c: c.text(R1, r'data for Arizona, ', 'data for '))
t('the visits finding given another number', 'N08: every number', lambda c: c.find('N08', lambda f: f.update(statement=f['statement'].replace('4,863', '4,864'))))
t('the after-the-end-date finding given another number', 'N09: every number', lambda c: c.find('N09', lambda f: f.update(statement=f['statement'].replace('4,369', '4,368'))))
t('the title of the survey finding changed', 'N10', lambda c: c.find('N10', lambda f: f.update(title=f['title'].replace('1,227', '1,241'))))
for k_, head in (('N08', "EPA's file records a visit"), ('N09', "What EPA's file shows after"), ('N10', "EPA's file records no complete")):
    t(f'{k_}: what a blank means changed', f'{k_}: says what the key requires', lambda c, h=head: c.text(R2, r"(\n## " + h + r"(?:(?!\n## ).)*?)[Aa] blank in EPA's file does not show that nobody went", r'\1Some entries are blank'))
for words in ('These facilities were never inspected.', 'The surveys are overdue.', 'Nobody went to them.'):
    t(f'a sentence added: {words}', 'traps: none of the words', lambda c, w=words: c.say(w))

check = lambda c: [r['item'] for r in R.RollUp(S, c.b, PACKETS, WA, c.page).run() if not r['pass']]


def one(i):
    name, aim, fn, when = T[i]
    c = Copy(i)
    try:
        if when == 'page': c.render()
        fn(c)
        if when == 'sealed': c.seal()
        if when != 'page': c.render()
    except Exception as e:
        return {'test': name, 'aimed_at': aim, 'caught': False, 'failed_items': [f'the alteration could not be made: {e}'[:200]]}
    bad = check(c)
    return {'test': name, 'aimed_at': aim, 'caught': any(aim in x for x in bad) and 'the checker finished' not in bad, 'failed_items': bad}


if __name__ == '__main__':
    assert not os.path.exists(WORK) or not os.listdir(WORK), 'the work folder must be empty'
    S = R.build_truth(NAT, KD, PIN)
    c = Copy(99); c.render(); bad = check(c)
    if bad:
        sys.exit(f'the unaltered copy fails: {bad}')
    with multiprocessing.get_context('fork').Pool(4) as pool:
        res = pool.map(one, range(len(T)), chunksize=1)
    json.dump({'tests': len(res), 'caught': sum(r['caught'] for r in res), 'results': res}, open(OUT, 'w'), indent=1)
    for r in res:
        if not r['caught']: print('NOT CAUGHT', r['test'], '| aimed at', r['aimed_at'], '| failed', r['failed_items'][:4])
    print(sum(r['caught'] for r in res), 'of', len(res), 'altered copies caught')
