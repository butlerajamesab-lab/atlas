#!/usr/bin/env python3
"""Checks the every-state key against itself, EPA's published pages, its annexes and the Washington key. No counting from raw files
(epa_water_us_second_count_v1.py does that).

Run: python3 -I check_us_epa_water_key_v1.py <US key.json> <annex_dir> <pinned documents dir> <WA key.json> <documents sha256 list>
"""
import collections, hashlib, html, json, os, re, subprocess, sys

K, ANNEX, DOCS, WAK, SHAS = sys.argv[1:6]
k, w = json.load(open(K)), json.load(open(WAK))['expected_totals']
J, US = k['jurisdictions'], k['national']
bad, n = [], 0


def ok(name, a, b=True):
    global n
    n += 1
    if a != b:
        bad.append(f'{name}: {str(a)[:160]} != {str(b)[:160]}')


sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
pdf = lambda p: ' '.join(subprocess.run(['pdftotext', '-layout', os.path.join(DOCS, p), '-'], capture_output=True, text=True, check=True).stdout.split())
strip = lambda p: pdf(p) if p.endswith('.pdf') else ' '.join(html.unescape(re.sub('<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', '', open(os.path.join(DOCS, p), errors='replace').read()))).split())
for line in open(SHAS):
    h, p = line.split(None, 1)
    ok('document ' + p.strip(), sha(os.path.join(DOCS, p.strip())), h)
for q in k['quotes']:
    ok('quote ' + q['id'], q['text'] in strip(q['source']))
ok('57 places', (len(J), sorted(x['name'] for x in J.values()) == sorted({x['name'] for x in J.values()})), (57, True))

# each place: parts add up
GR = ('own_program', 'epa_listed', 'epa_tied')
for j, x in J.items():
    p, e = x['expected']['permits'], x['expected']['permits']['marked_expired']
    ok(j + ' statuses', sum(p['by_status'].values()), p['individual'])
    ok(j + ' in force', p['by_status'].get('ADC', 0) + p['by_status'].get('EFF', 0), p['in_force'])
    ok(j + ' continued', (p['by_status'].get('ADC', 0), sum(p['continued_by_years_past_end_date'].values()), sum(p['continued_by_issuer_code'].values())), (p['continued'],) * 3)
    ok(j + ' expired', (p['by_status'].get('EXP', 0), sum(e['by_years_past_end_date'].values()), sum(e['by_issuer_code'].values())), (e['permits'],) * 3)
    ok(j + ' three statuses', (sum(p['effective_continued_and_expired_by_issuer_code'].values()), sum(p['effective_continued_and_expired_by_number_series'].values())), (p['in_force'] + e['permits'],) * 2)
    for g in GR:
        d = x['expected'][g]
        ok(f'{j} {g} active', (sum(d['active_by_type'].values()), sum(d['active_by_owner_type'].values())), (d['active'],) * 2)
        for s in ('Unaddressed', 'Addressed'):
            y = d[s.lower()]
            ok(f'{j} {g} {s}', (d['active_health_based_by_status'].get(s, 0), sum(y['by_rule_code'].values()), sum(y['by_violation_code'].values())), (y['violations'],) * 3)
        ok(f'{j} {g} no formal action on an Unaddressed violation', d['unaddressed']['with_formal_enforcement'], 0)
        o = d['federal_orders']
        ok(f'{j} {g} order pairs', o['pairs_dated_before_every_listed_violation_began'] + o['pairs_dated_on_or_after_the_first_listed_violation_began'], o['system_and_order_pairs'])
    t = x['expected']['epa_tied']
    ok(j + ' tied by', (sum(t['by_basis'].values()), sum(t['active_by_basis'].values())), (t['systems'], t['active']))

# places against the nation
P = lambda f: sum(f(x['expected']) for x in J.values())
out = US['permits_outside_the_57']
for f in ('individual', 'in_force', 'continued'):
    ok('nation ' + f, P(lambda e: e['permits'][f]) + sum(v[f] for v in out.values()), US['permits'][f])
ok('nation expired', P(lambda e: e['permits']['marked_expired']['permits']) + sum(v['marked_expired']['permits'] for v in out.values()), US['permits']['marked_expired']['permits'])
A = lambda name: [r.rstrip('\n').split('\t') for r in list(open(os.path.join(ANNEX, name)))[1:]]
for name, m in k['annexes'].items():
    ok('annex ' + name, (sha(os.path.join(ANNEX, name)), len(A(name))), (m['sha256'], m['rows']))
V, O, S = (A(f'US_EPA_WATER_annex_{x}_v0.1.tsv') for x in ('violations', 'orders', 'epa_run_systems'))
c = collections.Counter((r[0], r[1], r[4]) for r in V); co = collections.Counter((r[0], r[1], r[5]) for r in O); cs = collections.Counter((r[0], r[1]) for r in S)
for j, x in J.items():
    for g in GR:
        d = x['expected'][g]
        ok(f'{j} {g} rows in the lists', (c[j, g, 'Unaddressed'], c[j, g, 'Addressed'], co[j, g, 'before'], co[j, g, 'on_or_after']),
           (d['unaddressed']['violations'], d['addressed']['violations'], d['federal_orders']['pairs_dated_before_every_listed_violation_began'], d['federal_orders']['pairs_dated_on_or_after_the_first_listed_violation_began']))
        if g != 'own_program':
            ok(f'{j} {g} systems in the list', cs[j, g], d['systems'])
ok('Unaddressed violations, each once', len({(r[2], r[3]) for r in V if r[4] == 'Unaddressed'}), US['unaddressed_active']['violations'])
ok('Addressed violations, each once', len({(r[2], r[3]) for r in V if r[4] == 'Addressed'}), US['health_based_by_status_active_systems']['Addressed'])
ok('EPA-run systems, each once, with the ones not placed', len({r[2] for r in S} | set(US['epa_run_not_placed'])), US['epa_run_systems'])
ok('shown in two places', sorted(p for p, m in collections.Counter(r[2] for r in S).items() if m > 1), US['epa_run_shown_in_more_than_one_jurisdiction'])

# EPA's own report and program table
def table(p):
    rows = {}
    for line in subprocess.run(['pdftotext', '-layout', os.path.join(DOCS, p), '-'], capture_output=True, text=True, check=True).stdout.splitlines():
        f = line.split()
        if len(f) >= 4 and f[0].isdigit() and len(f[1]) == 2 and f[1].isalpha() and f[2].isdigit():
            rows[f[1]] = [int(f[2]), int(f[3])]
    return rows


R, E = table('ref/npdes-state-individual-permit-backlog_0.pdf'), table('ref/npdes-epa-existing-individual-permit-backlog.pdf')
three = two = 0
for j, x in J.items():
    r = x['epa_report_2025_10_01']
    ok(j + ' EPA report', (r['state_issued'], r['epa_issued']), (R.get(j), E.get(j)))
    if R.get(j):
        p = x['expected']['permits']; u = R[j][0]
        a, b = p['effective_continued_and_expired_by_issuer_code'].get('ST6', 0), p['in_force_by_issuer_code'].get('ST6', 0)
        off = abs(a - u) > 0.10 * u and abs(a - u) >= 10
        ok(j + ' differs from the report', x['state_issued_records_differ_from_epa_report'], off)
        three += not off; two += not (abs(b - u) > 0.10 * u and abs(b - u) >= 10)
ok('close to the report', k['checks_against_epa_report']['within_10_percent_or_under_10_permits'], three)
ok('the three statuses together fit the report better than the two in force', three > two)
page = strip('us/npdes-authority.html')
for j, x in J.items():
    if x['state_permit_program_authorized'] is False:
        ok(j + ' has no state-issued permit in force', x['expected']['permits']['in_force_by_issuer_code'].get('ST6', 0), 0)
        ok(j + ' has no date beside it in EPA\'s table', re.search(r'\b' + x['name'] + r' (?:\d )?\d{1,2}/\d', page) is None)
    elif x['state_permit_program_authorized']:
        ok(j + ' has a date beside it in EPA\'s table', re.search(r'\b' + x['name'] + r' (?:\d )?\d{1,2}/\d', page) is not None)
ok('who runs drinking water', sorted(j for j, x in J.items() if x['drinking_water_run_by'] == 'EPA'), ['DC', 'WY'])

# Washington: the two keys must say the same thing
e = J['WA']['expected']; p, o, l, t = e['permits'], e['own_program'], e['epa_listed'], e['epa_tied']
D5, D6, D9, D11, D12 = w['D05_unaddressed_health_based_active'], w['D06_addressed_health_based_active'], w['D09_epa_region_10_systems'], w['D11_federal_orders'], w['D12_not_listed_as_serving_the_state']
ok('WA permits', (p['by_status'], p['in_force'], p['continued'], p['continued_by_years_past_end_date'], p['continued_by_issuer_code'], p['continued_more_than_180_days_by_issuer_code'], p['five_years_or_more']),
   (w['P02_individual_permits']['by_status'], 436, 277, w['P04_continued_by_years_past_end_date']['all'], w['P05_continued_by_issuer']['by_issuer_code'], w['P07_epa_backlog_definition']['by_issuer_code'], w['P04_continued_by_years_past_end_date']['five_years_or_more']))
ok('WA own program', (o['systems'], o['active'], o['active_by_type'], o['active_health_based_by_status']), (w['D01_water_systems']['state_primacy'], w['D02_state_systems']['active'], w['D02_state_systems']['active_by_type'], w['D04_state_violations']['health_based_on_active_systems_by_status']))
for a, d in ((o['unaddressed'], D5), (o['addressed'], D6)):
    ok('WA violations', [a[f] for f in ('violations', 'systems', 'by_violation_code', 'earliest_period_begin')], [d[f] for f in ('violations', 'systems', 'by_violation_code', 'earliest_period_begin')])
ok('WA EPA-run, listed', (l['systems'], l['active'], l['active_health_based_by_status'], l['unaddressed']['systems']), (D9['systems'], D9['active'], D9['active_health_based_by_status'], D9['active_unaddressed_health_based_systems']))
ok('WA EPA-run, tied', (t['systems'], t['active_health_based_by_status'], t['by_basis'].get('tribe code'), t['by_basis'].get('ID number only')), (D12['systems'], D12['active_health_based_by_status'], D12['tied_by_tribe_code']['systems'], D12['tied_by_id_number_only']['systems']))
ok('WA orders', (o['federal_orders']['system_and_order_pairs'] + l['federal_orders']['system_and_order_pairs'], t['federal_orders']['system_and_order_pairs']), (D11['system_and_order_pairs'], 0))

for b in bad[:30]:
    print('NOT MET', b)
print(f'{n - len(bad)} of {n} checks met; EPA report: three statuses fit {three} of {len(R)} places, the two in force fit {two}')
sys.exit(1 if bad else 0)
