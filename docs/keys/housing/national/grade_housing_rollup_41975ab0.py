#!/usr/bin/env python3
"""Grade the US housing roll-up bundle against the rollup block of US_HOUSING_FEDERAL_SLICE_KEY (v0.1 or later).

Usage: python3 -I grade_housing_rollup.py <key.json> <rollup_bundle_dir> <slice_dir_pattern> <wa_bundle_dir> [--blocked names.txt] [--json out.json]
  slice_dir_pattern holds {st} (lower-case code) and points at each slice's sealed bundle folder.

Every item compares a number or a text in the sealed roll-up with the key, which was written from the roll-up recount
before the roll-up was built. Exit 0 only when every item passes.
"""
import hashlib, json, os, re, sys

argv = sys.argv[1:]
opt = {}
for o in ('--blocked', '--json'):
    if o in argv:
        i = argv.index(o); opt[o] = argv[i + 1]; del argv[i:i + 2]
KEYP, RU, PATTERN, WA = argv
K = json.load(open(KEYP, encoding='utf-8'))
RB = K['rollup']
man = json.load(open(os.path.join(RU, 'manifest.json'), encoding='utf-8'))
T = {x['id']: x for x in man['totals']}
rep = {f: open(os.path.join(RU, 'report', f), encoding='utf-8').read() for f in sorted(os.listdir(os.path.join(RU, 'report')))}
data = {f[:-5]: json.load(open(os.path.join(RU, 'data', f), encoding='utf-8')) for f in os.listdir(os.path.join(RU, 'data'))}
items = []


def item(iid, ok, detail):
    items.append({'id': iid, 'pass': bool(ok), 'detail': detail})


def eq(iid, got, want):
    item(iid, got == want, f'bundle {json.dumps(got, sort_keys=True)} / key {json.dumps(want, sort_keys=True)}')


g = lambda tid, i=None, f=None: (T[tid][f] if f else (T[tid]['value'][i] if i is not None else T[tid]['value'])) if tid in T else None
S = RB['sums_over_members']
eq('R_SUM_T01', g('U02', 1), S['T01_properties'])
eq('R_SUM_T03', g('U03', 1), S['T03_contracts'])
eq('R_SUM_T15', g('U06', 1), S['T15_tax_credit_projects'])
eq('R_SUM_T22', g('U08', 1), S['T22_cfpb_complaints'])
eq('R_SUM_T11', g('U07', 1), S['T11_award_records'])
eq('R_SUM_T13', g('U09', 0), S['T13_properties_scored_30_or_less_on_sec8_file'])
N = RB['national_and_outside']
eq('R_MF_PROPS_NATIONAL', g('U02', 0), N['hud_mf_properties']['national'])
eq('R_MF_PROPS_IN', g('U02', 1), N['hud_mf_properties']['in_members'])
eq('R_MF_PROPS_OUT', g('U02', f='outside_by_state_code'), N['hud_mf_properties']['outside_members_by_state_code'])
eq('R_MF_CONTRACTS_NATIONAL', g('U03', 0), N['hud_mf_contracts']['national'])
eq('R_MF_CONTRACTS_OUT', g('U03', f='outside_by_property_state'), N['hud_mf_contracts']['outside_members_by_property_state'])
eq('R_MF_INSP_NATIONAL', g('U04', 0), N['hud_mf_inspections']['national'])
eq('R_MF_INSP_OUT', g('U04', f='outside_by_state'), N['hud_mf_inspections']['outside_members_by_state'])
eq('R_PH_INSP_NATIONAL', g('U05', 0), N['hud_ph_inspections']['national'])
eq('R_PH_INSP_OUT', g('U05', f='outside_by_state'), N['hud_ph_inspections']['outside_members_by_state'])
eq('R_LIHTC_NATIONAL', g('U06', 0), N['lihtc_projects']['national'])
eq('R_LIHTC_OUT', g('U06', f='outside_by_proj_st'), N['lihtc_projects']['outside_members_by_proj_st'])
U = N['usaspending_fy2025_program_pull']
eq('R_USA_DISTINCT', g('U07', 0), U['distinct_award_ids'])
eq('R_USA_IN', g('U07', 1), U['on_contracts_at_member_properties'])
eq('R_USA_OUT', g('U07', f='outside_by_property_state'), U['on_contracts_at_properties_outside_members'])
eq('R_USA_NO_SLICE', g('U07', f='held_by_no_slice'), {k: U[k] for k in ('no_hyphen_equal_to_a_hud_contract_number', 'no_hyphen_not_a_hud_contract_number', 'prefix_is_no_hud_contract_number')})
item('R_USA_RULE', U['rule'] in (T.get('U07') or {}).get('rule', ''), 'the contract-number rule is stated as the key states it')
eq('R_CFPB_NATIONAL', g('U08', 0), N['cfpb_mortgage_complaints_national']['all_states_and_blank'])
eq('R_CFPB_INDEX', g('U08', f='index_last_updated'), N['cfpb_mortgage_complaints_national']['index_last_updated'])
gi = [x['required_item'] for x in data['gaps']]
for i, want in enumerate(RB['gaps_must_name'], 1):
    item(f'R_GAP_{i}', any(want in x for x in gi), want)
# checks block
p = T.get('U02', {}).get('value') or [None, None, None]
item('R_CHECK_T01', p[1] is not None and p[1] + sum(T['U02']['outside_by_state_code'].values()) == p[0] == N['hud_mf_properties']['national'],
     f'members {p[1]} + outside {sum((T.get("U02") or {}).get("outside_by_state_code", {}).values())} = national {p[0]} (key {N["hud_mf_properties"]["national"]})')
pins = man.get('pins', [])
want_members = sorted(list(K['per_jurisdiction']) + ['WA'])
item('R_PINS_COUNT', len(pins) == RB['members'] and sorted(x['jurisdiction'] for x in pins) == want_members, f'{len(pins)} pins; key {RB["members"]} members')
bad = []
for x in pins:
    st = x['jurisdiction']
    folder = K['scope']['washington']['folder'] if st == 'WA' else K['per_jurisdiction'].get(st, {}).get('folder')
    d = WA if st == 'WA' else PATTERN.replace('{st}', st.lower())
    seal = hashlib.sha256(open(os.path.join(d, 'SHA256SUMS'), 'rb').read()).hexdigest()
    if x['seal'] != seal or x['bundle'] != folder:
        bad.append(st)
item('R_PINS_SEALS', pins and not bad, f'every pinned seal equals the member folder seal; differ: {bad}')
wa_pin = next((x['seal'] for x in pins if x['jurisdiction'] == 'WA'), None)
item('R_WA_EDITION', wa_pin == K['scope']['washington']['seal'], f"Washington pinned {wa_pin}; the key pins {K['scope']['washington']['seal']} ({K['scope']['washington']['folder']})")
if 'supersedes' in RB:   # key v0.3 on: the roll-up names the roll-up it replaces, by folder and seal
    item('R_SUPERSEDES', man.get('supersedes') == RB['supersedes'], f"manifest supersedes {man.get('supersedes')!r}; key {RB['supersedes']!r}")
    _pf = {x['jurisdiction']: x['bundle'] for x in man.get('pins', [])}
    _wf = {st: (K['scope']['washington']['folder'] if st == 'WA' else K['per_jurisdiction'][st]['folder']) for st in _pf}
    item('R_PINS_FOLDERS', _pf == _wf, f"pinned folders equal the key's (v2 slices, Washington {K['scope']['washington']['folder']}); differ: {sorted(k for k in _pf if _pf[k] != _wf.get(k))[:5]}")
item('R_KEY_NAMED', man.get('answer_key') == f"{K['key_id']} v{K['key_version']}", f"manifest answer_key {man.get('answer_key')!r}")
item('R_NO_ROWS', not data.get('records') and not data.get('findings'), f"{len(data.get('records', []))} records, {len(data.get('findings', []))} findings (the roll-up carries none)")
syn = rep.get('00-synopsis.md', '')
item('R_SYN', syn.startswith('# ') and '## At a glance' in syn and 'cannot show' in syn, 'report/00-synopsis.md opens the roll-up with scope, sources, method, numbers and what the files cannot show')
alltext = '\n'.join(rep.values()) + json.dumps(man)
item('R_NX18', '13,402' not in alltext and 'boosted' not in alltext.lower(), "never '13,402'; never scores 'boosted'")
rank = [l for l in alltext.splitlines() if re.search(r'\brank', l, re.I) and not re.search(r'\b(no|not|nothing|never)\b', l, re.I)]
item('R_NO_RANK', not rank, f'lines that rank: {rank[:3]}')
# the same banned field names the slice grader reads (grade_housing_national.py), plus any field naming a tenant, complainant or applicant
BANF = {'owner_main_phone_number_text', 'owner_main_fax_number_text', 'owner_contact_email_text', 'mgmt_agent_main_phone_number',
        'mgmt_agent_main_fax_number', 'mgmt_contact_email_text', 'owner_address_line1', 'owner_address_line2', 'owner_zip_code',
        'owner_zip4_code', 'mgmt_agent_address_line1', 'mgmt_agent_address_line2', 'ZIP code', 'Consumer complaint narrative',
        'applicant_age', 'applicant_sex', 'applicant_race-1', 'applicant_ethnicity-1', 'income', 'loan_amount'}
names = set()


def _keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            names.add(k); _keys(v)
    elif isinstance(o, list):
        for v in o:
            _keys(v)


for f in data.values():
    _keys(f)
_keys(man)
bad_f = sorted(x for x in names if x in BANF or re.search(r'tenant|complainant|applicant|resident_name', x, re.I))
item('R_PRIVACY', not bad_f, f'privacy field names carried: {bad_f} ({len(names)} field names read across every data file and the manifest)')
if '--blocked' in opt:
    bl = [l.strip() for l in open(opt['--blocked'], encoding='utf-8') if l.strip()]
    hit = [x for x in bl if x.lower() in alltext.lower()]
    item('R_BLOCKED', not hit, f'{len(bl)} screened names; found {len(hit)}')
ok = sum(i['pass'] for i in items)
print(f'rollup: {ok}/{len(items)} graded items pass' + ('' if ok == len(items) else '; failing ' + ', '.join(i['id'] for i in items if not i['pass'])))
for i in items:
    if not i['pass']:
        print('  FAIL', i['id'], i['detail'])
if '--json' in opt:
    open(opt['--json'], 'w', encoding='utf-8').write(json.dumps({'key': f"{K['key_id']} v{K['key_version']}", 'passed': ok, 'items': items}, indent=1) + '\n')
sys.exit(0 if ok == len(items) else 1)
