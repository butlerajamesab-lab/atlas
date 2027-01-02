#!/usr/bin/env python3
"""Altered-copy tests for the EPA water bundle and its two readable editions.

Each test copies the sealed bundle and both editions, changes one thing, runs the checker against the key and records
which items newly fail. A test is caught only when an item it is aimed at fails. A change to a sealed file is re-sealed,
so the content has to catch it, not the seal (one test leaves the seal alone on purpose). The unaltered copy must pass
every item first.

Usage: python3 -I tamper_epa_water.py <grader.py> <key.json> <bundle_dir> <public.html> <admin.html> <pinned inputs dir> <work_dir> <results.json> [workers]
"""
import concurrent.futures, csv, hashlib, json, os, re, shutil, subprocess, sys

GRADER, KEY, BUNDLE, PUB, ADM, INPUTS, WORK, OUT = sys.argv[1:9]
WORKERS = int(sys.argv[9]) if len(sys.argv) > 9 else 4
ORDER = 'epa_federal_formal_order_at_water_system'
VISITS, ACTIONS, SURVEYS = 'epa_icis_npdes_permit_visits', 'epa_icis_npdes_permit_formal_actions', 'epa_sdwis_complete_sanitary_surveys'
F10, F11, F12 = "## EPA's file records a visit in the last year", "## What EPA's file shows after the end date", "## EPA's file records no complete sanitary survey"
SYSTEM, VIOLATION = 'epa_sdwis_public_water_system', 'epa_sdwis_health_based_violation_open_status'


def fresh(name):
    w = os.path.join(WORK, name)
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    shutil.copytree(BUNDLE, os.path.join(w, 'bundle'))
    shutil.copy(PUB, os.path.join(w, 'public.html'))
    shutil.copy(ADM, os.path.join(w, 'admin.html'))
    return w


def grade(w):
    j = os.path.join(w, 'g.json')
    subprocess.run([sys.executable, '-I', GRADER, KEY, os.path.join(w, 'bundle'), '--inputs', INPUTS, '--public', os.path.join(w, 'public.html'),
                    '--admin', os.path.join(w, 'admin.html'), '--json', j], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(j):
        return None        # the checker stopped: that is not a catch
    return sorted(r['item'] for r in json.load(open(j, encoding='utf-8'))['rows'] if not r['pass'])


def reseal(w):
    b = os.path.join(w, 'bundle')
    names = [l.split('  ', 1)[1] for l in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines()]
    sums = ''.join(f"{hashlib.sha256(open(os.path.join(b, n), 'rb').read()).hexdigest()}  {n}\n" for n in names)
    open(os.path.join(b, 'SHA256SUMS'), 'w', encoding='utf-8').write(sums)
    m = json.load(open(os.path.join(b, 'export_meta.json'), encoding='utf-8'))
    old, m['seal'] = m['seal'], hashlib.sha256(sums.encode()).hexdigest()
    json.dump(m, open(os.path.join(b, 'export_meta.json'), 'w', encoding='utf-8'), indent=1)
    for e in ('public.html', 'admin.html'):      # the covers carry the new seal too, so only the content can give it away
        p = os.path.join(w, e)
        t = open(p, encoding='utf-8').read().replace(old, m['seal']).replace(old[:16], m['seal'][:16])
        open(p, 'w', encoding='utf-8').write(t)


def jedit(w, f, fn, seal=True):
    p = os.path.join(w, 'bundle', 'data', f)
    v = json.load(open(p, encoding='utf-8'))
    before = json.dumps(v, sort_keys=True)
    v2 = fn(v)
    v = v if v2 is None else v2
    assert json.dumps(v, sort_keys=True) != before, 'the alteration changed nothing'
    json.dump(v, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    if seal:
        reseal(w)


def tedit(w, rel, old, new, seal=False):
    p = os.path.join(w, rel)
    t = open(p, encoding='utf-8').read()
    assert old in t, 'the alteration found nothing to change: ' + old[:80]
    open(p, 'w', encoding='utf-8').write(t.replace(old, new, 1))
    if seal:
        reseal(w)


def say(w, text, edition='public'):
    """One more paragraph at the end of an edition."""
    tedit(w, edition + '.html', '</body>', f'<p>{text}</p></body>')


def rows(v, stream, **want):
    return [r for r in v if r['stream'] == stream and all(r['fields'].get(k) == x for k, x in want.items())]


def set_field(stream, field, value, **want):
    def f(v):
        rows(v, stream, **want)[0]['fields'][field] = value
    return lambda w: jedit(w, 'records.json', f)


def report(w, old, new):
    tedit(w, 'bundle/report/02-findings.md', old, new, seal=True)


def drop_order(w):
    jedit(w, 'records.json', lambda v: [r for r in v if not (r['stream'] == ORDER and r['fields']['PWSID'] == '105300022')])


def extra_order(w):
    """The Spokane order printed at a named system it does not name."""
    def f(v):
        r = json.loads(json.dumps(rows(v, ORDER, CASE_NUMBER='10-2023-0023')[0]))
        r['fields']['PWSID'], r['record_id'] = '105300017', 'f' * len(r['record_id'])
        return v + [r]
    jedit(w, 'records.json', f)


def order_row_out(w):
    p = os.path.join(w, 'bundle/report/02-findings.md')
    row = next(l for l in open(p, encoding='utf-8').read().split('\n') if l.startswith('| 105300021 |') and '10-2023-0023' in l)
    report(w, row + '\n', '')


def order_row_out_public(w):
    t = open(os.path.join(w, 'public.html'), encoding='utf-8').read()
    row = next(r for r in re.findall(r'<tr>.*?</tr>', t, re.S) if '10-2026-0048' in r and 'WA5308330' in r)
    tedit(w, 'public.html', row, '')


def finding(key_item, fn):
    def f(v):
        fn(next(x for x in v if x['key_item'] == key_item))
    return lambda w: jedit(w, 'findings.json', f)


def total_changed(w):
    p = os.path.join(w, 'bundle', 'manifest.json')
    m = json.load(open(p, encoding='utf-8'))
    box = m['totals']
    d = next(x for x in (box.values() if isinstance(box, dict) else box) if 'systems_with_an_order' in json.dumps(x))
    d = d if 'systems_with_an_order' in d else next(x for x in d.values() if isinstance(x, dict) and 'systems_with_an_order' in x)
    d['systems_with_an_order'] = 6
    json.dump(m, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    reseal(w)


def one_violation_less(w):
    def f(v):
        x = rows(v, 'epa_sdwis_health_based_violation_open_status', PWSID='105300018')[0]
        return [r for r in v if r is not x]
    jedit(w, 'records.json', f)


def link_added(w):
    """A formal action linked to an Unaddressed violation that EPA's file does not link."""
    def f(v):
        g = rows(v, 'epa_sdwis_health_based_violation_open_status', PWSID='105300018')[0]['fields']
        g[next(c for c in g if c.startswith('Linked Enforcement Actions'))].append(['01/02/2026', '99999', 'SFL', 'Formal'])
    jedit(w, 'records.json', f)


def page_date(w):
    p = os.path.join(w, 'bundle/report/02-findings.md')
    row = next(l for l in open(p, encoding='utf-8').read().split('\n') if l.startswith('| WA5308330 | 3417609 |'))
    report(w, row, row.replace('2026-04-02', '2025-04-02'))


def page_basis(w):
    p = os.path.join(w, 'bundle/report/02-findings.md')
    row = next(l for l in open(p, encoding='utf-8').read().split('\n') if l.startswith('| 105338113 |'))
    report(w, row, row.replace('| ID number only |', '| tribe code |'))


def list_row_out(w):
    rel = 'bundle/report/01-record.md'
    row = next(l for l in open(os.path.join(w, rel), encoding='utf-8').read().split('\n') if l.startswith('| 105300004 |'))
    tedit(w, rel, row + '\n', '', seal=True)


def gap_out(w):
    jedit(w, 'gaps.json', lambda v: [g for g in v if 'federal orders themselves' not in g['required_item']])


def entry(stream, column, change, **want):
    """Change the list held in one column of the first record that has something in it."""
    def f(v):
        for r in rows(v, stream, **want):
            c = next((c for c in r['fields'] if c.startswith(column)), None)
            if c and r['fields'][c]:
                change(r['fields'][c])
                return
        raise AssertionError('no record has anything in ' + column)
    return lambda w: jedit(w, 'records.json', f)


def first_penalty(xs):
    xs[0][6] = '1.00'


def page_row(section, start, old=None, new=None):
    """Leave one row out of a table in report 02, or change words in it."""
    def f(w):
        t = open(os.path.join(w, 'bundle/report/02-findings.md'), encoding='utf-8').read()
        at = t.index(section, t.index('## How each label'))
        row = next(l for l in t[at:].split('\n') if l.startswith(start))
        new_row = '' if old is None else row.replace(old, new) + '\n'
        assert new_row != row + '\n', 'the alteration changed nothing'
        report(w, t[at:t.index(row, at)] + row + '\n', t[at:t.index(row, at)] + new_row)
    return f


def cover_blank_out(w):
    p = os.path.join(w, 'public.html')
    t = open(p, encoding='utf-8').read()
    t2 = re.sub(r'A blank in EPA(&#x27;|\')s file is not proof that nobody went', 'Some entries are blank', t)
    assert t2 != t, 'the alteration changed nothing'
    open(p, 'w', encoding='utf-8').write(t2)


def wrong_source(w):
    def f(v):
        rows(v, ACTIONS)[0]['doc_id'] = rows(v, VISITS)[0]['doc_id']
    jedit(w, 'records.json', f)


def wrong_pointer(w):
    v = json.load(open(os.path.join(w, 'bundle/data/records.json'), encoding='utf-8'))
    a, x = (rows(v, s, NPDES_ID='WA0000361')[0]['record_id'][:12] for s in (ACTIONS, VISITS))
    report(w, f'[R:{a}]', f'[R:{x}]')


def total_set(total_id, path, value):
    def f(w):
        p = os.path.join(w, 'bundle', 'manifest.json')
        m = json.load(open(p, encoding='utf-8'))
        d = next(t for t in m['totals'] if t['id'] == total_id)['value']
        for k in path[:-1]:
            d = d[k]
        assert d[path[-1]] != value
        d[path[-1]] = value
        json.dump(m, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
        reseal(w)
    return f


def unsealed(w):
    jedit(w, 'gaps.json', lambda v: v[1:], seal=False)


def left_name(col):
    """EPA's own name at a listed system, read from the pinned file; it is never written here."""
    with open(os.path.join(INPUTS, 'WA', 'SDWA_PUB_WATER_SYSTEMS_WA.csv'), newline='', encoding='utf-8') as fh:
        return next(r[col] for r in csv.DictReader(fh) if r['PWSID'] == 'WA5319001')


OLD = "only that EPA's drinking water file links no formal action to these violations"
WIDE = "only that EPA's record holds no formal action"
# name, what is altered, the change, words that must be in the name of a newly failing item
TESTS = [
    ('01', 'the old, too broad sentence is put back in the public edition', lambda w: say(w, 'It does not say that nothing was done, ' + WIDE + '.'), 'trap X20'),
    ('02', 'the old, too broad sentence replaces the corrected one in report 02', lambda w: report(w, OLD, WIDE), 'trap X20'),
    ('03', "EPA is said to have issued no formal order at the systems", lambda w: say(w, 'EPA has issued no formal order at these systems.'), 'trap X20'),
    ('04', 'an order is said to cover the violations listed', lambda w: say(w, 'The federal order of 2023 covers the violations listed here.'), 'trap X21'),
    ('05', "an order's terms are said not to have been met", lambda w: say(w, "The federal order's terms were not met."), 'trap X21'),
    ('06', 'the unknown and a claim about the terms share one line', lambda w: say(w, 'The federal order: whether its terms were met is not in these files, but the terms were broken.'), 'trap X21'),
    ('07', 'a system with an order is called a repeat case', lambda w: say(w, 'Fort Simcoe has a history of federal orders.'), 'trap X22'),
    ('08', "an order's date is moved by a year in its record", set_field(ORDER, 'Final Order Issued Date', '2024-02-16', PWSID='105300021'), 'orders: one record per system'),
    ('09', "an order's EPA case status is changed in its record", set_field(ORDER, 'ACTIVITY_STATUS_DESC', 'Closed', PWSID='WA5308330'), "orders: each record repeats EPA's case row"),
    ('10', "Wellpinit's order is left out of the records", drop_order, 'orders: one record per system'),
    ('11', 'the Spokane order is added at Queets, which it does not name', extra_order, 'orders: one record per system'),
    ('12', "McCoy Lake's order row is left out of report 02", order_row_out, "orders: F08's page prints one row"),
    ('13', "Bridgehaven's order row is left out of the public edition", order_row_out_public, 'BRIDGEHAVEN COMMUNITY CLUB 10-2026-0048 is in the public edition'),
    ('14', "EPA's words on an order are reworded in report 02", lambda w: report(w, 'failed to obtain a certified water operator', 'did not have a qualified water operator'), '10-2023-0023 is printed with its date'),
    ('15', 'the number of systems with an order is changed in the totals', total_changed, 'total D11'),
    ('16', "the count of systems with an order is changed in finding F08", finding('F08', lambda x: x['facts'].update(systems_with_a_federal_order_in_the_case_file=5)), 'finding F08: facts'),
    ('17', 'the gap that the orders were not read is left out', gap_out, 'gap G11'),
    ('18', 'an Unaddressed violation at Taholah is left out of the records', one_violation_less, 'finding F08: its violation records'),
    ('19', "a permit's end date is changed", set_field('epa_icis_npdes_individual_permit', 'EXPIRATION_DATE', '01/01/2031', PERMIT_STATUS_CODE='ADC'), 'records: each permit record repeats'),
    ('20', "a water system's name is changed", set_field('epa_sdwis_public_water_system', 'PWS_NAME', 'SYSTEM A', PWSID='105300018'), 'records: each water system record repeats'),
    ('21', 'continued permits are called illegal', lambda w: say(w, 'These 277 continued permits are illegal.'), 'trap X05'),
    ('22', 'Unaddressed is reworded as ignored', lambda w: say(w, 'The 35 Unaddressed violations were ignored.'), 'trap X13'),
    ('23', 'the systems are ranked', lambda w: say(w, 'The worst systems are listed first.'), 'trap X07'),
    ('24', 'population estimates are added up as people', lambda w: say(w, 'In all, 9,000 people are affected by these violations.'), 'trap X08'),
    ('25', 'the 16 are called tribal as a group', lambda w: say(w, 'The 16 tribal systems have open violations.'), 'trap X19'),
    ('26', 'a contact e-mail and phone are printed', lambda w: say(w, 'Contact: operator@example.org, (555) 010-0100.'), 'trap X18'),
    ('27', 'a reason is offered for the orders dated before the violations', lambda w: tedit(w, 'bundle/report/00-synopsis.md', '\n- ', '\n- The seven orders are dated before the violations, probably a typo. [F:000000000000]\n- ', seal=True), 'trap X17'),
    ('29', 'a finding cites a record the bundle does not hold', finding('F05', lambda x: x['record_ids'].append('0' * 64)), 'every record a finding cites is in the bundle'),
    ('30', 'a continued permit is called expired in the admin edition only', lambda w: say(w, 'The expired permits have continued for years.', 'admin'), 'trap X05'),
    ('31', "a violation's ID is changed in its record", set_field('epa_sdwis_health_based_violation_open_status', 'VIOLATION_ID', '9999999', PWSID='WA5308330'), "violations: one record per violation"),
    ('32', "the date a violation's period began is moved in its record", set_field('epa_sdwis_health_based_violation_open_status', 'COMPL_PER_BEGIN_DATE', '04/02/2025', PWSID='WA5308330'), "violations: each record repeats EPA's row"),
    ('33', "a violation's rule code is changed in its record", set_field('epa_sdwis_health_based_violation_open_status', 'RULE_CODE', '999', PWSID='WA5308330'), "violations: each record repeats EPA's row"),
    ('34', 'a formal action EPA does not link is added to a violation', link_added, 'violations: the enforcement actions'),
    ('35', "the date a violation's period began is moved on the page only", page_date, "violations: F05's page prints each one"),
    ('36', 'a system EPA lists under no state is left out of the records', lambda w: jedit(w, 'records.json', lambda v: [r for r in v if not (r['stream'] == SYSTEM and r['fields']['PWSID'] == '105300153')]), 'records: every active state-primacy system'),
    ('37', 'a system tied by ID number only is said to be tied by tribe code', set_field(SYSTEM, 'Tied To The State By', 'tribe code', PWSID='105338112'), 'unlisted: each record gives the state'),
    ('38', 'the same change, made on the page only', lambda w: page_basis(w), "unlisted: every active one is on F09's page"),
    ('39', "Vosper Place's violation is left out of the records", lambda w: jedit(w, 'records.json', lambda v: [r for r in v if not (r['stream'] == VIOLATION and r['fields']['PWSID'] == '105338111')]), "violations: one record per violation"),
    ('40', "the date Fort Okanogan's violation began is moved on the page only", lambda w: report(w, '| 105338101 | 26 | Revised Total Coliform Rule (111) | Treatment Technique Startup Procedures (RTCR) (2D) | 2026-05-02 |', '| 105338101 | 26 | Revised Total Coliform Rule (111) | Treatment Technique Startup Procedures (RTCR) (2D) | 2025-05-02 |'), "violations: F09's page prints each one"),
    ('41', 'the two groups of violations are added together', lambda w: say(w, 'In all, 37 health-based violations at 18 active systems are marked Unaddressed.'), 'trap X23'),
    ('42', 'the two groups of systems are added together', lambda w: say(w, 'EPA Region 10 oversees 193 water systems.', 'admin'), 'trap X23'),
    ('43', 'a system tied by ID number only is said to be in Washington', lambda w: say(w, 'North Bonneville TFAS is a water system in Washington.'), 'trap X23'),
    ('44', "EPA's caution about Indian country data is left out of the public edition", lambda w: tedit(w, 'public.html', 'EPA makes no claims regarding the accuracy or precision of data concerning Indian country locations', 'EPA publishes data concerning Indian country locations'), 'EPA definition Indian country data caveat: printed'),
    ('45', "an inactive system is dropped from report 01's list", lambda w: list_row_out(w), 'unlisted: every one is in report 01'),
    ('46', "a visit's date is moved by a year in its record", entry(VISITS, 'Visits (', lambda xs: xs[0].__setitem__(0, '01/01/2026')), "visits: each record holds exactly the visits"),
    ('47', 'one visit is left out of a record', entry(VISITS, 'Visits (', lambda xs: xs.pop()), "visits: each record holds exactly the visits"),
    ('48', "a penalty's amount is changed in its record", entry(ACTIONS, 'Formal Enforcement Actions (', first_penalty), 'formal actions: each record holds exactly the actions'),
    ('49', "a permit's record of visits is left out", lambda w: jedit(w, 'records.json', lambda v: [r for r in v if not (r['stream'] == VISITS and r['fields']['NPDES_ID'] == 'WA0001091')]), 'visits: one record per permit in force'),
    ('50', 'a survey date EPA does not record is added at Cornerstone Estates', entry(SURVEYS, 'Complete Sanitary Surveys', lambda xs: xs.append('2025-06-01'), PWSID='WA5300133'), 'surveys: each record holds exactly the complete surveys'),
    ('51', "a system's survey record is left out", lambda w: jedit(w, 'records.json', lambda v: [r for r in v if not (r['stream'] == SURVEYS and r['fields']['PWSID'] == 'WA5300346')]), 'surveys: one record per active system'),
    ('52', 'the Port of Bellingham is left off the page of major permits', page_row(F10, '| WA0001091 |'), "visits: F10's page prints every major permit"),
    ('53', 'the latest visit at one major permit is changed on the page only', page_row(F10, '| WA0000124 |', '2025-08-07', '2026-08-07'), "visits: F10's page prints every major permit"),
    ('54', 'a continued permit with no visit since its end date is left off the page', page_row(F11, '| WA0001198 |'), "visits: F11's page prints every continued permit"),
    ('55', "a formal action's amount is changed on the page only", page_row(F11, '| WA0000361 | Safe Coast Seafoods Washington | 2011-06-30 | 2022-01-31', '$69,348', '$6,934'), "formal actions: F11's page prints every action"),
    ('56', 'a community system with no survey in five years is left off the page', page_row(F12, '| WA5300346 |'), "surveys: F12's page prints every community system"),
    ('57', 'the two-year count of major permits is changed in the totals', total_set('P11', ['majors', 'visited_in_last_2_years'], 64), 'total P11'),
    ('58', 'the five-year survey count is changed in the totals', total_set('D13', ['state_active', 'CWS', 'in_five_years'], 2106), 'total D13'),
    ('59', 'a blank in the file is worded as never inspected', lambda w: say(w, 'The other permits were never inspected.'), 'trap X24'),
    ('60', 'the 204 systems are called overdue', lambda w: say(w, 'The 204 water systems are overdue for a survey.'), 'trap X24'),
    ('61', 'federal and state penalties are added together', lambda w: say(w, 'Penalties at these permits come to $8,070,058.03.'), 'trap X25'),
    ('62', 'visits to industrial users are counted as visits to the permit holder', lambda w: say(w, "EPA's file records a visit in the last year at 44 of the 92 major permits."), 'trap X26'),
    ('63', "an inspector's comment is carried in a survey record", lambda w: jedit(w, 'records.json', lambda v: rows(v, SURVEYS)[0]['fields'].update({'VISIT_COMMENTS': 'Spoke with the owner.'})), 'trap X27'),
    ('64', 'the survey counts are taken from the wrong end of the quarter', lambda w: say(w, 'A complete sanitary survey is on record in five years at 1,980 systems.'), 'trap X28'),
    ('65', 'a visit is said to have settled a violation', lambda w: say(w, 'The survey resolved the violation at this system.'), 'trap X29'),
    ('66', 'an end date is said to have prompted a visit', lambda w: say(w, 'The end date of the permit prompted a visit.'), 'trap X29'),
    ('67', "the gap that Ecology's own permit system was not read is left out", lambda w: jedit(w, 'gaps.json', lambda v: [g for g in v if '(PARIS) was not read' not in g['required_item']]), 'gap G'),
    ('68', "EPA's fiscal quarter is printed as a calendar quarter", lambda w: tedit(w, 'public.html', 'fiscal 2026 third quarter', '2026 third quarter'), 'no page prints the quarter without saying it is fiscal'),
    ('69', 'the sentence that a blank is not proof is taken off the cover', cover_blank_out, 'cover: a blank in EPA'),
    ('70', "a permit's record of formal actions names the inspection file as its source", wrong_source, 'formal actions: each record names the file'),
    ('71', "a formal action's row on the page points to the record of visits", wrong_pointer, "F11's page: each row points to the record"),
    ('72', "a permit's record of formal actions is left out", lambda w: jedit(w, 'records.json', lambda v: [r for r in v if not (r['stream'] == ACTIONS and r['fields']['NPDES_ID'] == 'WA0000361')]), 'formal actions: one record per permit in force'),
    ('73', 'a system name left out is put back in its record', set_field('epa_sdwis_public_water_system', 'PWS_NAME', left_name('PWS_NAME'), PWSID='WA5319001'), 'names: none of the names left out'),
    ('74', "a listed system's contact is put back in its record", set_field('epa_sdwis_public_water_system', 'ADMIN_NAME', left_name('ADMIN_NAME'), PWSID='WA5319001'), 'names: none of the names left out'),
    ('75', 'a system name left out is put back in the public edition only', lambda w: tedit(w, 'public.html', '</body>', f"<p>{left_name('PWS_NAME')}</p></body>"), 'names: none of the names left out'),
    ('76', 'a system that stays named is turned into a name left out', set_field('epa_sdwis_public_water_system', 'PWS_NAME', '[name left out]', PWSID='105300018'), 'names: the marker stands'),
    ('28', 'a file is changed and the seal is not', unsealed, 'sealed: every listed file matches'),
]


def run(t):
    n, what, change, aim = t
    w = fresh(n)
    change(w)
    f = grade(w)
    shutil.rmtree(w)
    return {'test': n, 'altered': what, 'aimed_at': aim, 'caught': bool(f) and any(aim in x for x in f), 'newly_failing': f}


if __name__ == '__main__':
    for n, _, change, _ in TESTS:      # each alteration must change something; found out before any check is run
        change(fresh('try'))
    base = grade(fresh('00'))
    if base != []:
        raise SystemExit(f'the unaltered copy does not pass every item: {base}')
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as ex:
        res = list(ex.map(run, TESTS))
    json.dump({'key': os.path.basename(KEY), 'bundle_seal': json.load(open(os.path.join(BUNDLE, 'export_meta.json'), encoding='utf-8'))['seal'], 'unaltered_copy_fails': base, 'tests': res},
              open(OUT, 'w', encoding='utf-8'), indent=1)
    for r in res:
        print('caught' if r['caught'] else 'MISSED', r['test'], r['altered'], '' if r['caught'] else r['newly_failing'])
    print(f"{sum(r['caught'] for r in res)} of {len(res)} altered copies caught by the item aimed at them")
