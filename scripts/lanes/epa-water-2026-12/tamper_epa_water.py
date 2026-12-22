#!/usr/bin/env python3
"""Altered-copy tests for the EPA water bundle and its two readable editions.

Each test copies the sealed bundle and both editions, changes one thing, runs the checker against the key and records
which items newly fail. A test is caught only when an item it is aimed at fails. A change to a sealed file is re-sealed,
so the content has to catch it, not the seal (one test leaves the seal alone on purpose). The unaltered copy must pass
every item first.

Usage: python3 -I tamper_epa_water.py <grader.py> <key.json> <bundle_dir> <public.html> <admin.html> <pinned inputs dir> <work_dir> <results.json> [workers]
"""
import concurrent.futures, hashlib, json, os, re, shutil, subprocess, sys

GRADER, KEY, BUNDLE, PUB, ADM, INPUTS, WORK, OUT = sys.argv[1:9]
WORKERS = int(sys.argv[9]) if len(sys.argv) > 9 else 4
ORDER = 'epa_federal_formal_order_at_water_system'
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


def unsealed(w):
    jedit(w, 'gaps.json', lambda v: v[1:], seal=False)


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
