#!/usr/bin/env python3
"""First count for key v0.9: contact rows, facility addresses and inspectors' comments each packet must carry, and the names it must leave out.

Run: python3 -I count_contacts_and_comments_v1.py <dir with EPA's CSV files> <this folder> <Washington's own packet folder> <out.json>
Which systems and permits a packet names was settled by key v0.4 (its annexes); Washington's own, longer packet names the ones in its sealed version 3.
"""
import collections, csv, json, os, sys

csv.field_size_limit(1 << 30)
NAT, KD, WA, OUT = sys.argv[1:5]
read = lambda f: csv.DictReader(open(os.path.join(NAT, f), newline='', encoding='utf-8', errors='replace'))
tsv = lambda f: list(csv.DictReader(open(os.path.join(KD, 'US_EPA_WATER_annex_' + f), encoding='utf-8'), delimiter='\t'))
PLACES = list(json.load(open(os.path.join(KD, 'US_EPA_WATER_KEY_v0.8.json'), encoding='utf-8'))['jurisdictions'])
runs, vios = tsv('epa_run_systems_v0.1.tsv'), tsv('violations_v0.1.tsv')
old, opened = tsv('community_systems_without_a_survey_in_five_years_v0.4.tsv'), tsv('surveys_at_systems_with_an_unaddressed_violation_v0.4.tsv')
homes = {r['permit']: r for r in tsv('home_permits_v0.9.tsv')}
gaps = collections.Counter((r['system'], r['visit']) for r in tsv('comment_names_left_out_v0.9.tsv'))
S = {r['PWSID']: r for r in read('SDWA_PUB_WATER_SYSTEMS.csv')}
named, surveyed = collections.defaultdict(set), collections.defaultdict(set)
for r in runs:
    named[r['jurisdiction']].add(r['PWSID'])
    if S[r['PWSID']]['PWS_ACTIVITY_CODE'] == 'A':
        surveyed[r['jurisdiction']].add(r['PWSID'])
for r in vios:
    named[r['jurisdiction']].add(r['PWSID'])
for r in old:
    if r['group'] == 'own_program':
        named[r['jurisdiction']].add(r['PWSID']); surveyed[r['jurisdiction']].add(r['PWSID'])
for r in opened:
    if r['group'] == 'own_program':
        surveyed[r['jurisdiction']].add(r['PWSID'])
permits = collections.defaultdict(set)
for r in read('ICIS_PERMITS.csv'):
    if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0' and r['PERMIT_STATUS_CODE'] in ('EFF', 'ADC', 'EXP'):
        permits[r['EXTERNAL_PERMIT_NMBR'][:2]].add(r['EXTERNAL_PERMIT_NMBR'])
W = json.load(open(os.path.join(WA, 'data/records.json'), encoding='utf-8'))
ids = lambda st, c: {r['fields'][c] for r in W if r['stream'] == st}
OWN = 'WA_own_packet'
named[OWN], surveyed[OWN], permits[OWN] = ids('epa_sdwis_public_water_system', 'PWSID'), ids('epa_sdwis_complete_sanitary_surveys', 'PWSID'), ids('epa_icis_npdes_individual_permit', 'EXTERNAL_PERMIT_NMBR')
comments = collections.defaultdict(list)
every = set().union(*surveyed.values())
for r in read('SDWA_SITE_VISITS.csv'):
    if r['PWSID'] in every and r['VISIT_REASON_CODE'] == 'SNSV' and r['VISIT_COMMENTS'].strip():
        comments[r['PWSID']].append(r['VISIT_ID'])
F = {r['NPDES_ID']: r for r in read('ICIS_FACILITIES.csv')}
out = {}
for p in PLACES + [OWN]:
    s, c, n = named[p], [(y, v) for y in surveyed[p] for v in comments[y]], permits[p]
    h = {x for x in n if x in homes}
    has = lambda *cols: sum(any(S[y][x].strip() for x in cols) for y in s)
    st = lambda x: F[x]['LOCATION_ADDRESS'].strip() or F[x]['SUPPLEMENTAL_ADDRESS_TEXT'].strip()
    out[p] = {'contacts_and_comments': {'systems': len(s), 'with_an_email': has('EMAIL_ADDR'), 'with_a_phone': has('PHONE_NUMBER', 'ALT_PHONE_NUMBER'), 'with_a_fax': has('FAX_NUMBER'), 'with_a_street_or_box_address': has('ADDRESS_LINE1', 'ADDRESS_LINE2'),
                                       'facilities': len(n), 'facilities_with_a_street_address_printed': sum(bool(st(x)) for x in n - h), 'facilities_where_it_is_left_out': sum(bool(st(x)) for x in h),
                                       'comments': len(c), 'systems_with_a_comment': len({y for y, _ in c}), 'comments_with_a_name_left_out': sum(x in gaps for x in c), 'names_left_out_of_comments': sum(gaps[x] for x in c)},
              'names_left_out': {'permits': len(h), 'holder_name_left_out': sum(homes[x]['holder_name_left_out'] == '1' for x in h), 'facility_name_left_out': sum(homes[x]['facility_name_left_out'] == '1' for x in h)}}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print({a: {k: sum(v[a][k] for p, v in out.items() if p != OWN) for k in out['WA'][a]} for a in out['WA']}, out[OWN])
