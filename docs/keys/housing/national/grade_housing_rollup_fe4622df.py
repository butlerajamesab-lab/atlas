#!/usr/bin/env python3
"""Grade the US housing roll-up bundle against the rollup block of US_HOUSING_FEDERAL_SLICE_KEY (v0.1 or later).

Usage: python3 -I grade_housing_rollup.py <key.json> <rollup_bundle_dir> <slice_dir_pattern> <wa_bundle_dir> [--blocked names.txt] [--json out.json]
                                       [--sam <SAM extract zip>]   (key v0.6 on: no SAM Number and no excluded person's name may appear)
  Key v0.7 on: the restated state, county and city records gap (R_GAP_V07_n, R_NOT_SAID_V07, R_SYN_V07, R_COUNTY_HELD_V07,
  R_NO_STATEWIDE_CLAIM_V07). With an earlier key none of these items is made, so an earlier roll-up grades as it did.
  slice_dir_pattern holds {st} (lower-case code) and points at each slice's sealed bundle folder.

Every item compares a number or a text in the sealed roll-up with the key, which was written from the roll-up recount
before the roll-up was built. Exit 0 only when every item passes.
"""
import csv, hashlib, io, json, os, re, sys, zipfile

argv = sys.argv[1:]
opt = {}
for o in ('--blocked', '--json', '--sam'):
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
if 'sums_over_members_v0_6' in RB:   # key v0.6 on: HUD exclusions (SAM.gov) and 443 court records (FJC)
    S6, N6 = RB['sums_over_members_v0_6'], RB['national_and_outside_v0_6']
    eq('R_SUM_T25', g('U10', 1), S6['T25_hud_exclusions'])
    eq('R_SUM_T27', g('U11', 1), S6['T27_443_case_records'])
    sa, fj = N6['sam_hud_exclusions'], N6['fjc_443_case_records']
    eq('R_SAM_NATIONAL', g('U10', 0), sa['national'])
    eq('R_SAM_IN', g('U10', 1), sa['in_members'])
    eq('R_SAM_OUT', g('U10', f='outside_by_sam_state'), sa['outside_members_by_sam_state'])
    eq('R_SAM_BLANK', g('U10', 3), sa['blank_state'])
    eq('R_SAM_BLANK_COUNTRY', g('U10', f='no_state_by_country'), sa['blank_state_by_country'])
    eq('R_FJC_NATIONAL', g('U11', 0), fj['national'])
    eq('R_FJC_IN', g('U11', 1), fj['in_members'])
    eq('R_FJC_OUT', g('U11', f='outside_by_district_state'), fj['outside_members_by_district_state'])
    eq('R_FJC_DOCKETS', g('U11', f='distinct_dockets_national'), fj['distinct_dockets_national'])
    _gi = [x['required_item'] for x in data['gaps']]
    for i, want in enumerate(RB['gaps_must_name_v0_6'], 1):
        item(f'R_GAP_V06_{i}', any(want in x for x in _gi), want)
    _v = (T.get('U10') or {}).get('value') or [None] * 4
    item('R_CHECK_T25', None not in _v and _v[1] + _v[2] + _v[3] == _v[0] == sa['national'], f'members {_v[1]} + outside {_v[2]} + blank state {_v[3]} = national {_v[0]} (key {sa["national"]})')
    _v = (T.get('U11') or {}).get('value') or [None] * 3
    item('R_CHECK_T27', None not in _v and _v[1] + _v[2] == _v[0] == fj['national'], f'members {_v[1]} + outside districts {_v[2]} = national {_v[0]} (key {fj["national"]})')
if 'gaps_must_name_v0_7' in RB:   # key v0.7 on: the state, county and city records gap says no more than the bundles hold
    _g7 = [x['required_item'] for x in data['gaps']]
    for i, want in enumerate(RB['gaps_must_name_v0_7'], 1):
        item(f'R_GAP_V07_{i}', any(want in x for x in _g7), want)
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
    item('R_PINS_FOLDERS', _pf == _wf, f"pinned folders equal the key's (slices, Washington {K['scope']['washington']['folder']}); differ: {sorted(k for k in _pf if _pf[k] != _wf.get(k))[:5]}")
item('R_KEY_NAMED', man.get('answer_key') == f"{K['key_id']} v{K['key_version']}", f"manifest answer_key {man.get('answer_key')!r}")
item('R_NO_ROWS', not data.get('records') and not data.get('findings'), f"{len(data.get('records', []))} records, {len(data.get('findings', []))} findings (the roll-up carries none)")
syn = rep.get('00-synopsis.md', '')
item('R_SYN', syn.startswith('# ') and '## At a glance' in syn and 'cannot show' in syn, 'report/00-synopsis.md opens the roll-up with scope, sources, method, numbers and what the files cannot show')
alltext = '\n'.join(rep.values()) + json.dumps(man)
if 'must_not_say_v0_7' in RB:   # key v0.7 on
    _all7 = '\n'.join(rep.values()) + json.dumps(man) + json.dumps(data)
    _said = [w for w in RB['must_not_say_v0_7'] if w in _all7]
    item('R_NOT_SAID_V07', not _said, f'wordings the key retires, found anywhere in the reports, the manifest or the data files: {_said}')
    _miss = [w for w in RB['synopsis_must_contain_v0_7'] if w not in syn]
    item('R_SYN_V07', not _miss, f'synopsis phrases the key requires, missing: {_miss}')
    # the county is read from the pinned Washington bundle's own manifest, and the roll-up names that county and no other
    _wc = json.load(open(os.path.join(WA, 'manifest.json'), encoding='utf-8')).get('county_layer') or {}
    _held = RB['county_land_records_held_v0_7']
    _g7t = ' '.join(x['required_item'] for x in data['gaps'])
    item('R_COUNTY_HELD_V07', [x['county'] for x in _held] == [_wc.get('county')] and [x['county_fips'] for x in _held] == [_wc.get('county_fips')]
         and all(x['county'] in syn and x['county'] in _g7t for x in _held),
         f"key {[(x['county'], x['county_fips']) for x in _held]}; Washington's manifest county_layer {(_wc.get('county'), _wc.get('county_fips'))}; named in the synopsis and in a gap")
    # no line may say that county parcels, a business registry, a manufactured-home registry or eviction filings are held for a whole state
    # Read sentence by sentence (split after a full stop or a semicolon), not line by line: on the first altered-copy run a sentence saying a
    # business registry is held for Washington, added to a gap text whose other sentence holds the word "not", passed the line-level reading.
    _lines = [x.strip() for l in [l for t in rep.values() for l in t.splitlines()] + [x['required_item'] for x in data['gaps']]
              for x in re.split(r'(?<=[.;])\s+', l) if x.strip()]
    _over = [l[:160] for l in _lines
             if (re.search(r'county parcels', l, re.I) and not re.search(r'one county only|\bnot\b|\bno\b', l, re.I))
             or (re.search(r'business registr|manufactured-home (community )?registr|eviction filings', l, re.I) and not re.search(r'no state|\bnot\b|\bno\b', l, re.I))]
    item('R_NO_STATEWIDE_CLAIM_V07', not _over, f'{len(_lines)} sentences of the reports and gap texts read; sentences that name those records without saying one county only, no state or not: {_over[:3]}')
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
if '--sam' in opt:   # the roll-up carries no exclusion rows: no SAM Number, and no excluded person's name, may appear anywhere in it
    with zipfile.ZipFile(opt['--sam']) as _z:
        _rows = list(csv.DictReader(io.StringIO(_z.read(_z.namelist()[0]).decode('utf-8'), newline='')))
    _hud = [r for r in _rows if r['Excluding Agency'] == 'HUD']
    _alltx = '\n'.join(rep.values()) + json.dumps(man) + json.dumps(data)
    _sn = [r['SAM Number'] for r in _hud if r['SAM Number'] and r['SAM Number'] in _alltx]
    _pp = [1 for r in _hud if r['Classification'] == 'Individual' and r['First'] and r['Last'] and len(r['Last']) >= 4
           and re.search(r'\b' + re.escape(f"{r['First']} {r['Last']}") + r'\b', _alltx, re.I)]
    item('R_NO_PEOPLE', not _sn and not _pp, f'{len(_hud)} HUD exclusion rows read; SAM Numbers found {len(_sn)}; individuals named {len(_pp)} (names not printed)')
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
