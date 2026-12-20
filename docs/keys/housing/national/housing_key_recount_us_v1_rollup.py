#!/usr/bin/env python3
"""Roll-up recount for US_HOUSING_FEDERAL_SLICE_KEY v0.1: what the 52 jurisdiction slices do NOT hold, from the same pinned raw files.

Counts, on each national file, the rows whose state is outside the 52 members (50 states, DC, PR) or blank, and the
national USAspending award records that no slice holds under the rule (Award ID = contract number + '-' + suffix). These become
gaps of the national roll-up (never zeros, never dropped). Written before any national slice is built.

Usage: python3 -I housing_key_recount_us_v1_rollup.py <hud_dir> <usa_programs.jsonl> <cfpb_aggs.json> <out.json>
"""
import collections, json, os, sys
from python_calamine import CalamineWorkbook

HUD, USA, CFPB_AGGS, OUT = sys.argv[1:5]
MEM = set('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY'.split())


def sheet(name):
    rows = CalamineWorkbook.from_path(os.path.join(HUD, name)).get_sheet_by_index(0).to_python()
    head = [str(h).strip() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:]]


def t(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


out = {}
props = sheet('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx')
by = collections.defaultdict(set)
for p in props:
    by[t(p.get('state_code'))].add(t(p.get('property_id')))
allp = {x for s in by.values() for x in s}
out['hud_mf_properties'] = {'national': len(allp), 'in_members': len({x for s, v in by.items() if s in MEM for x in v}),
                            'outside_members_by_state_code': {(s or '(blank)'): len(v) for s, v in sorted(by.items()) if s not in MEM}}
cons = sheet('MF-Assistance-Sec8-Contracts1.xlsx')
cn = {t(c.get('contract_number')) for c in cons}
pid_state = {t(p.get('property_id')): t(p.get('state_code')) for p in props}
cby = collections.Counter(pid_state.get(t(c.get('property_id')), '(not on property file)') or '(blank)' for c in cons)
out['hud_mf_contracts'] = {'national': len(cn), 'outside_members_by_property_state': {s: n for s, n in sorted(cby.items()) if s not in MEM}}
for name, key, idf in (('multifamily_physical_inspection_scores_04082026.xlsx', 'hud_mf_inspections', 'INSPECTION_ID'),
                       ('public_housing_physical_inspection_scores_04082026.xlsx', 'hud_ph_inspections', 'INSPECTION_ID')):
    rows = sheet(name)
    c = collections.Counter(t(r.get('STATE_NAME')) or '(blank)' for r in rows)
    out[key] = {'national': len({t(r.get(idf)) for r in rows}), 'outside_members_by_state': {s: n for s, n in sorted(c.items()) if s not in MEM}}
li = sheet('LIHTCPUB.xlsx')
c = collections.Counter(t(r.get('proj_st')) or '(blank)' for r in li)
out['lihtc_projects'] = {'national': len({t(r.get('hud_id')) for r in li}), 'outside_members_by_proj_st': {s: n for s, n in sorted(c.items()) if s not in MEM}}
ids = set()
c_state = {t(c.get('contract_number')): (pid_state.get(t(c.get('property_id')), '(not on property file)') or '(blank)') for c in cons}
for line in open(USA, encoding='utf-8'):
    ids.add(json.loads(line).get('Award ID') or '')
cls = collections.Counter()
outside = collections.Counter()
for a in ids:
    if '-' not in a:
        cls['no_hyphen_equal_to_a_hud_contract_number' if a in cn else 'no_hyphen_not_a_hud_contract_number'] += 1
    elif a.split('-', 1)[0] not in cn:
        cls['prefix_is_no_hud_contract_number'] += 1
    elif c_state[a.split('-', 1)[0]] not in MEM:
        outside[c_state[a.split('-', 1)[0]]] += 1
    else:
        cls['on_contracts_at_member_properties'] += 1
out['usaspending_fy2025_program_pull'] = {'distinct_award_ids': len(ids), **dict(sorted(cls.items())),
                                          'on_contracts_at_properties_outside_members': dict(sorted(outside.items())),
                                          'rule': "an award belongs to a slice only when its Award ID begins with a contract number followed by '-'"}
ag = json.load(open(CFPB_AGGS, encoding='utf-8'))
out['cfpb_mortgage_complaints_national'] = {'all_states_and_blank': ag['hits']['total']['value'], 'index_last_updated': ag['_meta']['last_updated']}
json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))
