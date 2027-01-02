#!/usr/bin/env python3
"""Writes US_EPA_WATER_KEY_v0.5.json: key v0.4 with every figure kept, plus the rule that private people are not named.

Run: python3 -I make_us_epa_water_key_v0_5.py <key v0.4.json> <list of names left out.tsv> <ICIS_PERMITS.csv> <written UTC> <out.json>
The list holds permit numbers and no names. 1,369 of its rows are the withdrawn draft 0.3 list, made again by make_private_household_list_v1.py with the
same result; the other 462 come from reading, on 2026-12-31 and 2027-01-02, the holder and facility names of the permits that list did not hold.
"""
import collections, csv, hashlib, json, os, sys

OLD, LIST, PERMITS, WRITTEN, OUT = sys.argv[1:6]
csv.field_size_limit(1 << 30)
k = json.load(open(OLD)); J = k['jurisdictions']
L = list(csv.DictReader(open(LIST, encoding='utf-8'), delimiter='\t'))
status = {r['EXTERNAL_PERMIT_NMBR']: r['PERMIT_STATUS_CODE'] for r in csv.DictReader(open(PERMITS, newline='', encoding='utf-8', errors='replace')) if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0'}
assert all(status[r['permit']] in ('EFF', 'ADC', 'EXP') and r['permit'][:2] in J for r in L) and len({r['permit'] for r in L}) == len(L)


def count(rows):
    return {'permits': len(rows), 'held_for_one_home': sum(r['group'] == 'one home' for r in rows), 'not_clear': sum(r['group'] == 'not clear' for r in rows),
            'holder_name_left_out': sum(r['holder_name_left_out'] == '1' for r in rows), 'facility_name_left_out': sum(r['facility_name_left_out'] == '1' for r in rows),
            'marked_continued': sum(status[r['permit']] == 'ADC' for r in rows), 'marked_expired': sum(status[r['permit']] == 'EXP' for r in rows)}


by = collections.defaultdict(list)
for r in L: by[r['permit'][:2]].append(r)
for j, x in J.items(): x['expected']['names_left_out'] = count(by[j])
k['national']['names_left_out'] = {**count(L), 'places': sum(1 for v in by.values() if v)}
k['annexes'][os.path.basename(LIST)] = {'sha256': hashlib.sha256(open(LIST, 'rb').read()).hexdigest(), 'rows': len(L)}
k.update(key_version='0.5', written=WRITTEN, supersedes='0.4 (every figure, quote and trap in it is kept)', written_before_run=False,
         status='every figure and rule was written before the builder was changed; 36 permits were added to the names list after a first build, when its pages and names were read again, and 3 more on 2027-01-02, when a separate check read the names still standing; not frozen')
void = next(d for d in k['decided'] if d['when'] == '2026-12-22T14:36Z')
void['void'] = '2026-12-31T01:17Z: Alexander, by voice, told that this was their choice: "No, I didn\'t." It is not a decision of theirs and is not used.'
k['decided'].append({'when': '2026-12-31T01:17Z', 'who': 'Alexander (voice)', 'what': 'I said system side names only.'})
k['names_rule'] = {
    'rule': 'Agencies, companies, facilities and the people who run them are named as EPA prints them. A private person is not named, and neither is a home address standing in the facility name.',
    'one_home': "a permit held for one home, or a private person's own ground",
    'not_clear': "EPA's file does not show whether the name is a private person's or a business's (farms, land work and small properties named only after a person; a person's name inside the facility name of a company's site). Left out until Alexander says which side they are on.",
    'in_its_place': '[name left out]', 'stays': 'permit number, city, state, county, status, dates and issuer; every count includes these permits',
    'limit': "EPA's file has no field that says a holder is a private person, so the list is a judgment made by reading names. It can miss one.", 'trap': 'X25'}
k['traps_must_not_appear'].append({'id': 'X25', 'trap': 'a name or home address on the list of names left out, in any file of a packet or on its page'})
k['changed_from_0_4'] = [{'what': 'Private people are no longer named. 1,831 permits are on the list by number: 1,375 held for one home and 456 where it is not clear.', 'figures_changed': 0}]
json.dump(k, open(OUT, 'w'), indent=1, ensure_ascii=False)
print(k['national']['names_left_out'])
