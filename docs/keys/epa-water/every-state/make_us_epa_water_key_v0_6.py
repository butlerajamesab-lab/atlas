#!/usr/bin/env python3
"""Writes US_EPA_WATER_KEY_v0.6.json: key v0.5 with every figure kept, and the longer lists of names left out.

Run: python3 -I make_us_epa_water_key_v0_6.py <key v0.5.json> <dir with the v0.6 lists and the other annexes> <ICIS_PERMITS.csv> <written UTC> <out.json>
"""
import collections, csv, hashlib, json, os, sys

OLD, KD, PERMITS, WRITTEN, OUT = sys.argv[1:6]
csv.field_size_limit(1 << 30)
k = json.load(open(OLD, encoding='utf-8')); J = k['jurisdictions']
tsv = lambda f: list(csv.DictReader(open(os.path.join(KD, f), encoding='utf-8'), delimiter='\t'))
PL, SL = 'US_EPA_WATER_annex_names_left_out_v0.6.tsv', 'US_EPA_WATER_annex_system_names_left_out_v0.6.tsv'
L, S = tsv(PL), tsv(SL)
status = {r['EXTERNAL_PERMIT_NMBR']: r['PERMIT_STATUS_CODE'] for r in csv.DictReader(open(PERMITS, newline='', encoding='utf-8', errors='replace')) if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0'}
assert all(status[r['permit']] in ('EFF', 'ADC', 'EXP') and r['permit'][:2] in J for r in L) and len({r['permit'] for r in L}) == len(L)
# the packets a water system is carried in: those whose lists in this key name it
where = collections.defaultdict(set)
for f in ('epa_run_systems_v0.1', 'violations_v0.1', 'community_systems_without_a_survey_in_five_years_v0.4'):
    for r in tsv(f'US_EPA_WATER_annex_{f}.tsv'):
        where[r['PWSID']].add(r['jurisdiction'])
assert all(where[r['system']] for r in S)


def permits(rows):
    return {'permits': len(rows), 'held_for_one_home': sum(r['group'] == 'one home' for r in rows), 'not_clear': sum(r['group'] == 'not clear' for r in rows),
            'holder_name_left_out': sum(r['holder_name_left_out'] == '1' for r in rows), 'facility_name_left_out': sum(r['facility_name_left_out'] == '1' for r in rows),
            'marked_continued': sum(status[r['permit']] == 'ADC' for r in rows), 'marked_expired': sum(status[r['permit']] == 'EXP' for r in rows)}


def systems(rows):
    return {'systems': len(rows), **{c: sum(r[c] == '1' for r in rows) for c in ('system_name_left_out', 'organization_left_out', 'contact_left_out')}}


old = k['national']['names_left_out']
for j, x in J.items():
    x['expected']['names_left_out'] = permits([r for r in L if r['permit'][:2] == j])
    x['expected']['system_names_left_out'] = systems([r for r in S if j in where[r['system']]])
E = [x['expected'] for x in J.values()]
k['national']['names_left_out'] = {**permits(L), 'places': sum(e['names_left_out']['permits'] > 0 for e in E)}
k['national']['system_names_left_out'] = {**systems(S), 'places': sum(e['system_names_left_out']['systems'] > 0 for e in E)}
del k['annexes']['US_EPA_WATER_annex_names_left_out_v0.5.tsv']
for f, r in ((PL, L), (SL, S)):
    k['annexes'][f] = {'sha256': hashlib.sha256(open(os.path.join(KD, f), 'rb').read()).hexdigest(), 'rows': len(r)}
k.update(key_version='0.6', written=WRITTEN, supersedes='0.5 (every figure, quote and trap in it is kept)', written_before_run=True, status='written before the builder was changed to match it; not frozen')
k['decided'].append({'when': '2027-01-02T09:28Z', 'who': 'Alexander (decision card)', 'what': 'The water packets also leave out every name the Explorer withholds.'})
k['names_rule'].update({
    'same_as_the_explorer': "Every permit and water system whose name Prism's key private-names-withheld v0.1 keeps off the public findings page is on these lists. That page shows no name at such a number, and neither does a packet.",
    'water_systems': "At a listed water system its name, its organization and its contact are left out, and so are the case name and the facility name on a federal order at it. The system number, type, owner type, counts and dates stay.",
    'limit': "EPA's file has no field that says a name is a private person's, so the lists are a judgment made by reading names. They can miss one, and they hold some numbers whose name is plainly a town, an agency or a company; those stay out until Alexander judges them."})
k['traps_must_not_appear'] = [({**t, 'trap': 'a name or home address at a permit or water system on the lists of names left out, in any file of a packet or on its page'} if t['id'] == 'X25' else t) for t in k['traps_must_not_appear']]
n = k['national']['names_left_out']
k['changed_from_0_5'] = [{'what': f"The lists of names left out match the Explorer's: {n['permits']:,} permits (from {old['permits']:,}) and {len(S)} water systems (from none).", 'figures_changed': 0}]
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(n, k['national']['system_names_left_out'])
