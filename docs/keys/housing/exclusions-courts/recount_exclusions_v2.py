"""Independent recount for the housing exclusions layer, every jurisdiction (v2).
v1 read a jurisdiction's awards by the Award ID prefix, which is trap X01 (a contract number prefix is not the property's state:
WA properties hold OR16 contracts). v2 takes each jurisdiction's awards the way its bundle does: award records whose Award ID begins
with a contract number at one of its HUD Section 8 properties (by the property's state_code) followed by '-'. Washington reads its
own award pull (usa_wa_contract_awards.jsonl); every other jurisdiction is selected from the national FY2025 program pull.
Usage: python3 -I recount_exclusions_v2.py <sam_csv> <mf_props_xlsx> <mf_contracts_xlsx> <usa_national_jsonl> <usa_wa_jsonl> <out_json>
Individuals' names are never read into the output: only counts. Firm and special-entity names enter only as a sha256 fingerprint."""
import csv, json, re, sys, collections, hashlib
from python_calamine import CalamineWorkbook
sam_csv, props_x, cons_x, usa_nat, usa_wa, out = sys.argv[1:7]
def name_key(s):
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())
def sheet(p):
    rows = CalamineWorkbook.from_path(p).get_sheet_by_index(0).to_python()
    h = [str(x).strip() for x in rows[0]]
    return [dict(zip(h, r)) for r in rows[1:]]
ident = lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else ('' if v is None else str(v).strip())
fp = lambda xs: hashlib.sha256('|'.join(xs).encode()).hexdigest()[:16]
sam = list(csv.DictReader(open(sam_csv, newline='', encoding='utf-8', errors='replace')))
assert all(r['Record Status'] == 'Active' for r in sam)
uei_ex = collections.defaultdict(set)
for r in sam:
    if r['Unique Entity ID'].strip(): uei_ex[r['Unique Entity ID'].strip()].add(r['SAM Number'])
org_ex = collections.defaultdict(set)
for r in sam:
    if r['Classification'] in ('Firm', 'Special Entity Designation') and r['Name'].strip(): org_ex[name_key(r['Name'])].add(r['SAM Number'])
props = sheet(props_x); cons = sheet(cons_x)
prop_st = {ident(p['property_id']): str(p.get('state_code') or '').strip() for p in props}
con_st = {}
for c in cons:
    st = prop_st.get(ident(c['property_id']))
    if st: con_st[str(c['contract_number']).strip()] = st
nat = {}
for line in open(usa_nat, encoding='utf-8'):
    a = json.loads(line); aid = (a.get('Award ID') or '').strip()
    if '-' in aid and aid.split('-', 1)[0] in con_st: nat[aid] = a          # last row read wins, as the staging does
wa = {}
for line in open(usa_wa, encoding='utf-8'):
    a = json.loads(line); wa[a['Award ID']] = a
aw_by_st = collections.defaultdict(dict)
for aid, a in nat.items():
    st = con_st[aid.split('-', 1)[0]]
    if st != 'WA': aw_by_st[st][aid] = a
aw_by_st['WA'] = wa
hud = [r for r in sam if r['Excluding Agency'] == 'HUD']
res = {'files': {'sam_rows': len(sam), 'sam_distinct_uei': len(uei_ex), 'sam_org_name_keys': len(org_ex), 'hud_rows': len(hud),
                 'hud_rows_blank_state': sum(1 for r in hud if not r['State / Province'].strip()),
                 'hud_rows_blank_state_by_country': dict(collections.Counter(r['Country'] for r in hud if not r['State / Province'].strip())),
                 'mf_properties': len(props), 'contracts_at_properties': len(con_st), 'national_award_rows_by_contract': len(nat), 'wa_award_rows': len(wa)},
       'states': {}}
states = sorted({s for s in prop_st.values() if re.fullmatch(r'[A-Z]{2}', s)} | {r['State / Province'] for r in hud if re.fullmatch(r'[A-Z]{2}', r['State / Province'])})
for st in states:
    h = [r for r in hud if r['State / Province'] == st]
    firms = sorted(name_key(r['Name']) for r in h if r['Classification'] != 'Individual')
    awards = aw_by_st.get(st, {})
    ueis = {a.get('Recipient UEI') for a in awards.values() if a.get('Recipient UEI')}
    sp = [p for p in props if str(p.get('state_code') or '').strip() == st]
    own = {name_key(p['owner_organization_name']) for p in sp if p.get('owner_organization_name')}
    agt = {name_key(p['mgmt_agent_org_name']) for p in sp if p.get('mgmt_agent_org_name')}
    oh = sorted(k for k in own if k in org_ex); ah = sorted(k for k in agt if k in org_ex)
    res['states'][st] = {
        'hud_exclusions': len(h), 'hud_by_classification': dict(sorted(collections.Counter(r['Classification'] for r in h).items())),
        'hud_by_type': dict(sorted(collections.Counter(r['Exclusion Type'] for r in h).items())),
        'hud_by_program': dict(sorted(collections.Counter(r['Exclusion Program'] for r in h).items())),
        'hud_termination_indefinite': sum(1 for r in h if r['Termination Date'].startswith('Indef')),
        'hud_active_date_blank': sum(1 for r in h if not r['Active Date'].strip()),
        'hud_with_uei': sum(1 for r in h if r['Unique Entity ID'].strip()),
        'hud_firm_or_entity_names': len(firms), 'hud_firm_names_fingerprint': fp(firms),
        'award_records': len(awards), 'awards_without_uei': sum(1 for a in awards.values() if not a.get('Recipient UEI')),
        'recipient_ueis': len(ueis), 'recipient_ueis_on_exclusion_list': len([u for u in ueis if u in uei_ex]),
        'properties': len(sp), 'owner_org_names': len(own), 'agent_org_names': len(agt),
        'owner_org_name_equal_excluded_org': len(oh), 'agent_org_name_equal_excluded_org': len(ah),
        'name_hits_fingerprint': fp(oh + ['#'] + ah)}
json.dump(res, open(out, 'w'), indent=1, sort_keys=True)
print(json.dumps(res['files'])); print('WA', json.dumps(res['states']['WA']))
tot = collections.Counter()
for v in res['states'].values():
    for k in ('hud_exclusions', 'award_records', 'recipient_ueis', 'recipient_ueis_on_exclusion_list', 'owner_org_name_equal_excluded_org', 'agent_org_name_equal_excluded_org'): tot[k] += v[k]
print('SUM', dict(tot), 'jurisdictions', len(res['states']))
