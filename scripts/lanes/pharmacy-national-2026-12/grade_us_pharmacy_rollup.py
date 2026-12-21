#!/usr/bin/env python3
"""Grades the pharmacy roll-up bundle against US_PHARMACY_STATE_BUNDLES_KEY v0.3 (expected.rollup, definitions.rollup, traps).
The key's numbers come from the independent recounts; this grader reads only the sealed roll-up and the member folders.

Usage: python3 -I grade_us_pharmacy_rollup.py <key v0.3 json> <rollup bundle dir> <member dir pattern with {st}> <out json>
Exit status: 0 when every check passes, 1 when any check fails (the result file is written either way).
"""
import hashlib, json, os, re, sys
from decimal import Decimal

KEYP, B, PATTERN, OUTJ = sys.argv[1:5]
K = json.load(open(KEYP, encoding='utf-8'))
E, Dn = K['expected']['rollup'], K['definitions']
J = Dn['jurisdictions']
Jd = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, recs, finds = Jd('manifest.json'), Jd('data/records.json'), Jd('data/findings.json')
T = {t['id']: t for t in man['totals']}
V = {k: t['value'] for k, t in T.items()}
by = lambda s: [r for r in recs if r['stream'] == s]
dec = lambda v: Decimal(v) if v not in ('', None) else None
res = {}


def chk(name, ok, detail=''):
    res[name] = {'pass': bool(ok), 'detail': detail if not ok else ''}


# R01 members and pins
pins = man['pins']
seal_ok, bad = True, []
for p in pins:
    d = PATTERN.replace('{st}', p['jurisdiction'].lower())
    sums = open(os.path.join(d, 'SHA256SUMS'), 'rb').read()
    listed = dict(reversed(l.split('  ', 1)) for l in sums.decode().splitlines())
    if hashlib.sha256(sums).hexdigest() != p['seal'] or listed.get('manifest.json') != hashlib.sha256(open(os.path.join(d, 'manifest.json'), 'rb').read()).hexdigest():
        bad.append(p['jurisdiction'])
chk('R01_members_pinned', [p['jurisdiction'] for p in pins] == J and len(pins) == E['members'] and V['U01'] == E['members']
    and [p['bundle'] for p in pins] == [Dn['rollup']['members'][s] for s in J] and not bad, f'bad seals {bad}')
mem = {r['fields']['state']: r['fields'] for r in by('rollup_member')}
chk('R01b_member_records_carry_their_pins', sorted(mem) == J and all(mem[p['jurisdiction']]['seal'] == p['seal'] for p in pins))
# R02 prescribers
xr = {r['fields']['code']: r['fields'] for r in by('rollup_code_without_a_bundle')}
e = E['prescribers']
chk('R02_prescribers', V['U02'] == [e['national'], e['members_sum'], e['codes_without_a_bundle']]
    and {c: int(f['partd_prescribers_2024']) for c, f in xr.items()} == K['expected']['extra_codes_prescribers']
    and sum(int(f['partd_prescribers_2024']) for f in mem.values()) == e['members_sum'], f"{V['U02']} vs {e}")
# R03 payments
e = E['open_payments_general']
chk('R03_payments', [V['U03'][0], V['U05'][0], dec(V['U04'][0])] == [e['national'][0], e['national'][1], dec(e['national'][2])]
    and [V['U03'][1], V['U05'][1], dec(V['U04'][1])] == [e['members_sum'][0], e['members_sum'][1], dec(e['members_sum'][2])]
    and all([int(xr[c]['general_payment_records']), int(xr[c]['prescribers_with_a_general_record']), dec(xr[c]['general_total_usd'])] == [v[0], v[1], dec(v[2])]
            for c, v in e['codes_without_a_bundle'].items()), f"{V['U03']} {V['U04']} {V['U05']}")
# R04 roles
e = E['owner_roles']
chk('R04_owner_roles', [V['U06'][0], V['U07'][0]] == e['national'] and [V['U06'][1], V['U07'][1]] == e['members_sum']
    and all([int(xr[c]['owner_roles']), int(xr[c]['prescribers_with_a_role'])] == v for c, v in e['codes_without_a_bundle'].items()), f"{V['U06']} {V['U07']}")
# R05 nursing homes
e = E['nursing_homes']
chk('R05_nursing_homes', V['U08'] == [e['citations'], e['homes'], e['g_to_l_citations'], e['g_to_l_homes']]
    # U09 is published / held by the name screen / truncated mark; the key's fsod_text_present counts every citation with a CMS text (published + held)
    and [V['U09'][0] + V['U09'][1], V['U09'][1], V['U09'][2]] == [e['fsod_text_present'], e['name_screen_held'], e['fsod_truncated_mark']], f"{V['U08']} {V['U09']} vs {e}")
# R06 hospitals
e = E['hospitals']
hx = {r['fields']['code']: r['fields'] for r in by('rollup_hospitals_outside_the_53')}
chk('R06_hospitals', V['U10'] == [e['national_citations'], e['members_sum']['citations'], sum(v['citations'] for v in e['outside_the_53'].values())]
    and V['U11'][0] == e['members_sum']['hospitals']
    and {c: {'citations': int(f['hospital_drug_citations']), 'hospitals': int(f['hospitals_cited']), 'survey_events': int(f['survey_events'])} for c, f in hx.items()} == e['outside_the_53'],
    f"{V['U10']} {V['U11']}")
# R07 Medicaid
e = E['medicaid_members_with_rows']
chk('R07_medicaid', [V['U12'][0], V['U12'][1], dec(V['U12'][2])] == [e['members'], e['sum'][0], dec(e['sum'][1])], f"{V['U12']} vs {e}")
# R08 DEA national lines
e = E['dea_arcos']
al = {(r['fields']['year'], r['fields']['drug_code']): r['fields'] for r in by('rollup_dea_national_line')}
want = {(y, dc) for y in e for dc in e[y]}
okA = set(al) == want and all(
    dec(al[k]['dea_total_line_grams']) == dec(e[k[0]][k[1]]['dea_total_line']) and dec(al[k]['members_sum_grams']) == dec(e[k[0]][k[1]]['members_sum_total_grams'])
    and int(al[k]['members_with_a_row']) == e[k[0]][k[1]]['members_with_a_row']
    and dec(al[k]['as_grams']) == dec(e[k[0]][k[1]]['AS']) and dec(al[k]['vi_grams']) == dec(e[k[0]][k[1]]['VI'])
    and dec(al[k]['dea_total_line_minus_all_rows_grams']) == dec(e[k[0]][k[1]]['dea_total_line_minus_all_rows']) for k in want)
chk('R08_dea_national_lines', okA, 'differs from key')
# traps
streams = {r['stream'] for r in recs}
chk('T01_no_person_citation_or_role_rows_no_findings', streams == set(Dn['rollup']['streams']) and finds == [], str(sorted(streams)))
txt = {p: open(os.path.join(B, 'report', p), encoding='utf-8').read() for p in sorted(os.listdir(os.path.join(B, 'report')))}
allt = '\n'.join(txt.values())
chk('T02_nothing_added_across_companies_facilities_or_drugs',
    not any(re.search(r'compan|facilit', t['what'], re.I) and 'not added' not in t['rule'] and t['id'] not in ('U06', 'U07') for t in man['totals'])
    and all(r['fields'].get('drug_code') for r in recs if any('grams' in k for k in r['fields']))
    and [t['id'] for t in man['totals'] if 'gram' in t['count_unit']] == ['U13'])
rows = [l for l in txt['01-record.md'].splitlines() if re.match(r'\| [A-Z]{2} \| [a-z]{2}-pharmacy-lane', l)]
chk('T03_members_in_state_code_order', [l.split('|')[1].strip() for l in rows] == J)
BANW = re.compile(r'\b(rank\w*|score\w*|rating|percentile|outlier|worst|best|flagged|top \d+|ratio to)\b', re.I)
chk('T04_no_rank_or_score_words', not BANW.search(allt), str(BANW.findall(allt))[:200])
# synopsis
syn = txt['00-synopsis.md']
fact = [l for l in syn.splitlines() if l.strip() and not l.startswith('#') and not (l.startswith('_') and l.endswith('_'))]
chk('S01_every_synopsis_line_cited', all(re.search(r'\[(D|G|R|F):[0-9a-f]{12}\]', l) for l in fact))
pool = set()
for t in man['totals']:
    for v in (t['value'] if isinstance(t['value'], list) else [t['value']]):
        pool.add(str(v))
for r in recs:
    pool.update(str(v) for v in r['fields'].values())
pool.update({'50', '53', '2024', '2025', '0.10'})
nums = [n.replace(',', '').lstrip('$') for n in re.findall(r'\$?\d[\d,]*(?:\.\d+)?', re.sub(r'\[[A-Z]:[0-9a-f]+\]', '', syn))]
miss = [n for n in nums if n not in pool]
chk('S02_synopsis_numbers_in_the_bundle', not miss, str(miss[:10]))
chk('M01_manifest_names_key_and_releases', man['key'] == 'US_PHARMACY_STATE_BUNDLES_KEY_v0.3.json' and man['supersedes'] is None and man['members'] == J)
out = {'key': f"{K['key_id']} v{K['key_version']}", 'bundle': man['bundle'], 'passed': sum(v['pass'] for v in res.values()), 'of': len(res), 'checks': res}
json.dump(out, open(OUTJ, 'w'), indent=1)
print(f"grade rollup {out['passed']} / {out['of']}", '' if out['passed'] == out['of'] else [k for k, v in res.items() if not v['pass']])
sys.exit(0 if out['passed'] == out['of'] else 1)
