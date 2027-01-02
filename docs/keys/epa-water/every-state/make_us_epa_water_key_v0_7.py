#!/usr/bin/env python3
"""Writes US_EPA_WATER_KEY_v0.7.json: key v0.6 with every figure kept, and the permits list longer by the permits in force under a bare personal name.

Run: python3 -I make_us_epa_water_key_v0_7.py <key v0.6.json> <permits list v0.7.tsv> <ICIS_PERMITS.csv> <written UTC> <out.json>
"""
import csv, hashlib, json, os, sys

OLD, LIST, PERMITS, WRITTEN, OUT = sys.argv[1:6]
csv.field_size_limit(1 << 30)
k = json.load(open(OLD, encoding='utf-8')); J = k['jurisdictions']
L = list(csv.DictReader(open(LIST, encoding='utf-8'), delimiter='\t'))
status = {r['EXTERNAL_PERMIT_NMBR']: r['PERMIT_STATUS_CODE'] for r in csv.DictReader(open(PERMITS, newline='', encoding='utf-8', errors='replace')) if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0'}
assert all(status[r['permit']] in ('EFF', 'ADC', 'EXP') and r['permit'][:2] in J for r in L) and len({r['permit'] for r in L}) == len(L)


def permits(rows):
    return {'permits': len(rows), 'held_for_one_home': sum(r['group'] == 'one home' for r in rows), 'not_clear': sum(r['group'] == 'not clear' for r in rows),
            'holder_name_left_out': sum(r['holder_name_left_out'] == '1' for r in rows), 'facility_name_left_out': sum(r['facility_name_left_out'] == '1' for r in rows),
            'marked_continued': sum(status[r['permit']] == 'ADC' for r in rows), 'marked_expired': sum(status[r['permit']] == 'EXP' for r in rows)}


old = k['national']['names_left_out']
for j, x in J.items():
    x['expected']['names_left_out'] = permits([r for r in L if r['permit'][:2] == j])
k['national']['names_left_out'] = n = {**permits(L), 'places': sum(x['expected']['names_left_out']['permits'] > 0 for x in J.values())}
del k['annexes']['US_EPA_WATER_annex_names_left_out_v0.6.tsv']
k['annexes'][os.path.basename(LIST)] = {'sha256': hashlib.sha256(open(LIST, 'rb').read()).hexdigest(), 'rows': len(L)}
k.update(key_version='0.7', written=WRITTEN, supersedes='0.6 (every figure, quote and trap in it is kept)', written_before_run=True, status='written before the builder was changed to match it; not frozen')
k['decided'].append({'when': '2027-01-02T09:58Z', 'who': "the project's coordinator, a Claude session; not Alexander, who can reverse it",
                     'what': 'A bare personal name on a permit still in force is left out too.'})
k['names_rule'].update({
    'rule': "Agencies, companies and facilities are named as EPA prints them, and so is a person EPA names together with the company or agency they act for. A private person is not named, and neither is a home address standing in the facility name.",
    'permits_in_force': "Where the holder field of a permit in force is a personal name and nothing else, the name is left out. The facility stays named, unless its name carries the same person's name; an incorporated company that only shares the surname stays named. "
                        "Many of these people seem to sign for the company named as the facility, so this is narrower than version 0.6, which named the people who run a site."})
added = n['permits'] - old['permits']
k['changed_from_0_6'] = [{'what': f"{added} permits in force whose holder is a bare personal name join the list: {n['permits']:,} permits, from {old['permits']:,}. The facility name is left out at {n['facility_name_left_out'] - old['facility_name_left_out']} of them.", 'figures_changed': 0}]
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(n, k['changed_from_0_6'])
