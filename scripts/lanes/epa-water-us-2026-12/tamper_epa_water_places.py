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

KEY = json.load(open(os.path.join(KD, C.KEYFILE), encoding='utf-8'))
LEFT = lambda pl: KEY['jurisdictions'][pl]['expected']['names_left_out']['permits']


class Copy:
    def __init__(self, i, pl):
        self.d, self.pl = os.path.join(WORK, f'{i:03d}'), pl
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
t('a gap reworded', 'NM', 'gaps: the twelve', lambda c: c.js('data/gaps.json', lambda v: v[0].update(required_item='Nothing is missing.')))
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
def put_back(c, stream, col):
    """EPA's own name written back at the first permit where it was left out."""
    def fn(f):
        p = f.get('EXTERNAL_PERMIT_NMBR') or f['NPDES_ID']
        f[col] = S['left_out'][p][0 if col == 'PERMIT_NAME' else -1]
    c.rec(stream, fn, lambda f: f[col] == C.NAME_OUT and len(C.words_of(S['left_out'][f.get('EXTERNAL_PERMIT_NMBR') or f['NPDES_ID']][0 if col == 'PERMIT_NAME' else -1])) > 1)


a_name = lambda c: next(x for p, v in sorted(S['left_out'].items()) if p[:2] == c.pl for x in v if len(C.words_of(x)) > 1)
t("a name left out put back in a record", 'NY', 'names: none of the names', lambda c: put_back(c, PER, 'PERMIT_NAME'))
t("a name left out put back in a record, seen against EPA's row", 'NY', 'records: each permit record', lambda c: put_back(c, PER, 'PERMIT_NAME'))
t("a facility name left out put back in a record", 'NY', 'names: none of the names', lambda c: put_back(c, FAC, 'FACILITY_NAME'))
t("a name left out put back in a page row", 'NY', ': every permit is on its page', lambda c: c.text(R2, r'^(\| NY\w{7} \| )\[name left out\]', lambda m: m.group(1) + a_name(c)))
t("a name left out in the entity list only", 'NY', 'names: none of the names', lambda c: c.js('data/entities.json', lambda v: next(e for e in v if e['name_as_listed'] == C.NAME_OUT).update(name_as_listed=a_name(c))))
t("a name left out on the readable page only", 'NY', 'names: none of the names', lambda c: c.text('', r'</body>', lambda m: f'<p>{a_name(c)}</p></body>', True), 'page')
t('a company turned into a name left out', 'NY', 'names: the marker stands', lambda c: c.rec(PER, lambda f: f.update(PERMIT_NAME=C.NAME_OUT), lambda f: f['PERMIT_NAME'] != C.NAME_OUT))
t('the sentence on names left out dropped', 'NY', 'names: report 01 says how many', lambda c: c.text(R1, f'^- At {LEFT("NY"):,} of the permits in this packet a name is left out.*\n', ''))
t('the sentence on names left out with a wrong number', 'PA', 'names: report 01 says how many', lambda c: c.text(R1, f'^- At {LEFT("PA"):,} of the permits', '- At 1,440 of the permits'))
t('a wrong count of names left out in the total', 'PA', 'totals: names_left_out', total('names_left_out', lambda v: v.update(permits=v['permits'] - 1)))
SYS_ = 'epa_sdwis_public_water_system'
s_name = lambda p, i=0: S['system_left_out'][p][i]
t('a system name left out put back in a record', 'NC', 'system names: none of the names', lambda c: c.rec(SYS_, lambda f: f.update(PWS_NAME=s_name(f['PWSID'])), lambda f: f['PWS_NAME'] == C.NAME_OUT))
t("a contact's name put back at a listed system", 'MT', 'system names: none of the names', lambda c: c.rec(SYS_, lambda f: f.update(ADMIN_NAME=s_name(f['PWSID'], -1)), lambda f: f['ADMIN_NAME'] == C.NAME_OUT))
t('a system name left out on the readable page only', 'AZ', 'system names: none of the names', lambda c: c.text('', r'</body>', lambda m: f"<p>{s_name('AZ0407473')}</p></body>", True), 'page')
t('a system name left out put back in a page row', 'NC', 'system names: none of the names', lambda c: c.text(R1, r'^\| (0437000\d\d) \| \[name left out\]', lambda m: f'| {m.group(1)} | {s_name(m.group(1))}'))
t('a system that stays named turned into a name left out', 'MT', 'system names: the marker stands', lambda c: c.rec(SYS_, lambda f: f.update(PWS_NAME=C.NAME_OUT), lambda f: f['PWS_NAME'] != C.NAME_OUT))
t('the facility name on an order put back at a listed system', 'VI', 'records: each order repeats', lambda c: c.rec(ORD, lambda f: f.update({'Case Facility Name': s_name('VI3000560')}), lambda f: f['PWSID'] == 'VI3000560'))
t('the sentence on system names left out dropped', 'NC', 'system names: report 01 says how many', lambda c: c.text(R1, r'^- At 38 of the water systems in this packet the name.*\n', ''))
t('a wrong count of system names left out in the total', 'NC', 'totals: system_names_left_out', total('system_names_left_out', lambda v: v.update(systems=v['systems'] - 1)))
t('a line without its citation', 'NM', 'reports: every line carries', lambda c: c.text(R3, r'^(- .*?) \[G:[0-9a-f]+\]$', r'\1'))
t('the wrong EPA source file named', 'NM', "sources: every cut names", lambda c: c.js('manifest.json', lambda m: next(iter(m['extract']['files'].values())).update(from_sha256='0' * 64)))
t('a sealed file changed and not sealed again', 'NM', 'seal: every file is listed', lambda c: c.text(R3, r'^## What', '## What now'), 'unsealed')
t('a file added that the seal does not list', 'NM', 'seal: every file is listed', lambda c: open(os.path.join(c.b, 'data', 'extra.json'), 'w').write('{}'), 'unsealed')
t('a table row taken off the readable page', 'NM', 'page: 02-findings.md', lambda c: c.text('', r'<tr><td class=nw>NM\w{7}</td>.*?</tr>', '', True), 'page')
t('a number changed on the readable page', 'NM', 'page: 01-record.md', lambda c: c.text('', r'(<td>Marked Expired</td><td class=nw>)[\d,]+', r'\g<1>0', True), 'page')
t('a sentence added to the cover', 'NM', 'traps: none of the words', lambda c: c.text('', r'(<h2>In short</h2>)', r'<p>This state ranks among the worst.</p>\1', True), 'page')
t('a sentence added after the reports', 'NM', 'page: nothing is added', lambda c: c.text('', r'</body>', '<p>More to follow.</p></body>', True), 'page')


# the parts added in key v0.4: visits, formal actions, complete sanitary surveys
VIS, ACT, SUR, SCN = ('epa_icis_npdes_permit_visits', 'epa_icis_npdes_permit_formal_actions', 'epa_sdwis_complete_sanitary_surveys', 'epa_sdwis_complete_sanitary_survey_counts')
rows = lambda f: next(v for v in f.values() if isinstance(v, list) and v and isinstance(v[0], list))
has = lambda f: any(isinstance(v, list) and v for v in f.values())
drop = lambda st: (lambda c: c.js('data/records.json', lambda v: v.remove(next(r for r in v if r['stream'] == st))))
def under(head, pat, new, f=R2):
    """Change the first match below one heading of a report."""
    def fn(c):
        p_ = os.path.join(c.b, f); x = open(p_, encoding='utf-8').read(); i = re.search(r'^#+ ' + head, x, re.M).end()
        y, k = re.subn(pat, new, x[i:], count=1, flags=re.M)
        assert k == 1 and y != x[i:], 'nothing changed: ' + pat
        open(p_, 'w', encoding='utf-8').write(x[:i] + y)
    return fn
other = lambda m: m.group(1) + ('yes' if m.group(2) == 'no' else 'no') + m.group(3)
t('a visit taken off a permit', 'CO', 'records: each record of visits', lambda c: c.rec(VIS, lambda f: rows(f).pop(), has))
t('a visit dated later than EPA has it', 'CO', 'records: each record of visits', lambda c: c.rec(VIS, lambda f: rows(f)[0].__setitem__(0, '12/19/2026'), has))
t('a visit to an industrial user not marked as left out', 'CO', 'records: each record of visits', lambda c: c.rec(VIS, lambda f: f.update({'Rows For Visits To Industrial Users (Left Out Of Every Count)': '0'}), lambda f: f['Rows For Visits To Industrial Users (Left Out Of Every Count)'] != '0'))
t('an unusable visit date corrected and used', 'PA', 'records: each record of visits', lambda c: c.rec(VIS, lambda f: f.update({'Latest Visit': '2026-12-19'}), lambda f: has(f) and any(not v[0] or C.iso(v[0]) < '1972-10-18' for v in rows(f))))
t('a record of visits dropped', 'CO', 'records: one record of visits', drop(VIS))
t('a formal action taken off a permit', 'CO', 'records: each record of formal actions', lambda c: c.rec(ACT, lambda f: rows(f).pop(), has))
t('a penalty changed in a record', 'CO', 'records: each record of formal actions', lambda c: c.rec(ACT, lambda f: rows(f)[0].__setitem__(6, '1.00'), has))
t('an action said to follow the end date', 'CO', 'records: each record of formal actions', lambda c: c.rec(ACT, lambda f: f.update({'Formal Action Recorded After The End Date': 'yes'}), lambda f: f.get('Formal Action Recorded After The End Date') == 'no'))
t('a record of formal actions dropped', 'CO', 'records: one record of formal actions', drop(ACT))
t('a survey date added to a system', 'CO', 'records: each record of surveys', lambda c: c.rec(SUR, lambda f: f['Complete Sanitary Surveys (VISIT_DATE)'].append('2026-06-01')))
t('what a survey found added to its record', 'CO', 'records: each record of surveys', lambda c: c.rec(SUR, lambda f: f.update(SOURCE_WATER_EVAL_CODE='S')))
t('a record of surveys dropped', 'CO', 'records: one record of surveys', drop(SUR))
t('a survey count changed in its record', 'DE', 'records: the survey counts', lambda c: c.rec(SCN, lambda f: f.update({'None Recorded': '3'})))
t('visits to industrial users counted in the total', 'CO', 'totals: visits', total('visits', lambda v: v.update(distinct_visits=v['distinct_visits_with_industrial_user_visits'])))
t('penalties added up row by row', 'CO', 'totals: formal_actions', total('formal_actions', lambda v: v.update(federal_penalties_each_action_once=v['federal_penalties_each_action_once'] + 308173)))
t('surveys counted back from the wrong day', 'CO', 'totals: sanitary_surveys', total('sanitary_surveys', lambda v: v['own_program']['CWS'].update(in_five_years=v['own_program']['CWS']['in_five_years'] - 9)))
t('Expired permits put among the Continued after the end date', 'CO', 'totals: after_the_end_date', total('after_the_end_date', lambda v: v['continued'].update(permits=v['continued']['permits'] + v['marked_expired']['permits'])))
t('one of the three new source cuts not named', 'CO', 'sources: every cut names', lambda c: c.js('manifest.json', lambda m: m['extract']['files'].pop(next(k for k, v in m['extract']['files'].items() if v['from'] == 'SDWA_SITE_VISITS.csv'))))
t('a major permit left off its page', 'CO', 'F10: every major permit', under('The major permits in force', r'^\| CO\w{7} \|.*\n', ''))
t('a yes turned to no in the visits list', 'CO', 'F10: every major permit', under('The major permits in force', r'^(\| CO\w{7} \|.*\| )(yes|no)( \| \[R:.*)$', other))
t('the latest visit changed on the page only', 'CO', 'F10: every major permit', under('The major permits in force', r'(\| ST6 \| )\d{4}', r'\g<1>2026'))
t('a major permit marked Expired counted in the title', 'CO', 'F10: the title', lambda c: c.find('F10', lambda f: f.update(title=f['title'].replace('120', '121'))))
t('the visits finding given a number of its own', 'CO', 'F10: every number', lambda c: c.find('F10', lambda f: f.update(statement=f['statement'].replace('at 52', 'at 53'))))
t('the visits finding made to rest on other permits', 'CO', 'F10: its records', lambda c: c.js('data/findings.json', lambda v: next(f for f in v if f['key_item'] == 'F10').update(record_ids=next(f for f in v if f['key_item'] == 'F11')['record_ids'])))
t('the state named for the permits EPA issues', 'CO', 'F10: the duty-holder', lambda c: c.find('F10', lambda f: f.update(duty_holder="Colorado's permitting authority")))
t('the yearly rule for states quoted where EPA issues the permits', 'NM', 'F10: it carries and prints no other law', lambda c: c.js('data/findings.json', lambda v: next(f for f in v if f['key_item'] == 'F10').update(law_quote_ids=next(f for f in v if f['key_item'] == 'F12')['law_quote_ids'])))
t('a permit with no visit since left off the page', 'CO', 'F11: every permit with no visit', under('The permits with no visit recorded since', r'^\| CO\w{7} \|.*\n', ''))
t('a formal action after the end date left off the page', 'CO', 'F11: every formal action', under('The formal enforcement actions dated after', r'^\| CO\w{7} \|.*\n', ''))
t('a formal action listed twice', 'CO', 'F11: every formal action', under('The formal enforcement actions dated after', r'^(\| CO\w{7} \|.*\n)', r'\1\1'))
t("EPA's blank penalty printed as zero", 'CO', 'F11: every formal action', under('The formal enforcement actions dated after', r'\(blank\)', '$0'))
t('neither turned into visited in the sentence', 'CO', 'F11: every number', lambda c: c.find('F11', lambda f: f.update(statement=f['statement'].replace('neither at 55', 'neither at 54'))))
t('a system with no recent survey left off the page', 'CO', 'F12: every community system', under('The community systems with no complete survey', r'^\| CO\w{7} \|.*\n', ''))
t('none recorded replaced by a date', 'CO', 'F12: every community system', under('The community systems with no complete survey', r'none recorded', '2019-05-01'))
t('Wyoming named for the surveys EPA answers for', 'WY', 'F12: the duty-holder', lambda c: c.find('F12', lambda f: f.update(duty_holder="Wyoming's drinking water program")))
t('the survey rule for states quoted where EPA runs the program', 'WY', 'F12: it carries and prints no other law', lambda c: c.js('data/findings.json', lambda v: next(f for f in v if f['key_item'] == 'F12').update(law_quote_ids=next(f for f in v if f['key_item'] == 'F10')['law_quote_ids'])))
t('the counts behind an every-system finding taken away', 'DE', 'F12: its records', lambda c: c.js('data/findings.json', lambda v: next(f for f in v if f['key_item'] == 'F12').update(record_ids=next(f for f in v if f['key_item'] == 'F10')['record_ids'])))
t('a survey said to follow the violation', 'CO', 'F04: the latest survey', under('Complete sanitary surveys at the systems', r'^(\| CO\w{7} \|.*\| )(no)( \| \[R:.*)$', other))
t('a law sentence of another finding printed in this one', 'CO', 'F11: it carries and prints no other law', under(r"What EPA's file shows after", r'^(### How to read this\n\n)', r'\1- "Inspecting the facilities of all major dischargers at least annually." 40 CFR 123.26(e)(5)\n'))
t('a number changed in the visits table', 'CO', 'report 01: the visits table', under('Visits at the permits', r'(\| In force, major facilities \| 120 \| )25', r'\g<1>26', R1))
t('federal and state penalties added together', 'CO', 'report 01: the formal actions table', under('Formal enforcement actions at', r'(\| Federal penalties \| )\$1,553,148', r'\g<1>$11,736,042.54', R1))
t('a kind of formal action left out', 'CO', 'report 01: the kinds', under('Kinds of formal action', r'^\| Civil Judicial Action \|.*\n', '', R1))
t('two groups of systems added in the survey table', 'CO', 'report 01: the survey table', under('Complete sanitary surveys at active', r'(\(CWS\) \| )1,058', r'\g<1>1,061', R1))
t('surveys dated after the quarter not disclosed', 'CO', 'report 01: surveys dated after', under('Complete sanitary surveys at active', r'^- At 25 active systems.*\n', '', R1))
t('visits without a usable date not disclosed', 'PA', 'report 01: visits without', under('Visits at the permits', r'^.*is placed in no time window.*\n', '', R1))
for k_, pl_, head in (('F10', 'CO', r"EPA's file records a visit in the last year"), ('F11', 'CO', r"What EPA's file shows after"), ('F12', 'CO', r"EPA's file records no complete sanitary survey")):
    t(f'{k_}: the line on what a blank means taken out', pl_, f'{k_}: says what the key requires', under(head, r"^- A blank in EPA's file does not show.*\n", ''))
t('the line that a survey is not enforcement taken out', 'CO', 'F04: says what the key requires', under('Health-based|[^\\n]*marked Unaddressed at', r'[^.\n]*[Aa] survey is not an enforcement action[^.\n]*\.', ''))
t("EPA's own note on the state's data taken out", 'WA', "quotes: EPA's own note", under(r"What EPA's file shows after", r"^- \".*Known Data Problems page, Clean Water Act, entry for Washington.*\n", ''))
for words in ('These permits were never inspected.', 'The visits are overdue.', 'Nobody went to these facilities.', 'The penalties came to more when taken together.', 'The action was prompted by the end date.', 'The date was corrected to 2002.', "This is EPA's third quarter file.", 'VISIT_COMMENTS were read.'):
    t(f'a sentence added: {words}', 'CO', 'traps: none of the words', lambda c, w=words: c.say(w))


def check(i, pl, d):
    return [r['item'] for r in C.Place(pl, S, d, d, None).run() if not r['pass']]


def unaltered(pl):
    c = Copy(999, pl); c.render()
    return pl, check(999, pl, c.d)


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
    with multiprocessing.get_context('fork').Pool(4) as pool:
        for pl, bad in pool.imap_unordered(unaltered, sorted({x[1] for x in T})):
            if bad: sys.exit(f'the unaltered copy of {pl} fails: {bad}')
    with multiprocessing.get_context('fork').Pool(4) as pool:
        res = pool.map(one, range(len(T)), chunksize=1)
    json.dump({'tests': len(res), 'caught': sum(r['caught'] for r in res), 'results': res}, open(OUT, 'w'), indent=1)
    for r in res:
        if not r['caught']: print('NOT CAUGHT', r['place'], r['test'], '| aimed at', r['aimed_at'], '| failed', r['failed_items'][:4])
    print(sum(r['caught'] for r in res), 'of', len(res), 'altered copies caught')
