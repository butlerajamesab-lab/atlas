#!/usr/bin/env python3
"""2026-12-22: as housing_key_recount_crossvector_v1.py, with one change: HUD participant ID 0 is a placeholder for "none listed", never an owner or an agent (side_id).

Independent recount of the cross-finding ("vectors side by side") values for the housing keys
(Washington key v0.4, and the national slice key v0.3 after it).

Written 2026-12-20, before any housing builder writes a cross-vector view, after Alexander's word on the elder-care v24
packet ("All lanes should be like this", 18:31 UTC). It reads only the pinned raw files, the same ones the earlier recounts
read, and never a bundle. It prints, per jurisdiction:

  T24       how many HUD Section 8 properties carry each kind of linked record (contract rows, an inspection row,
            an owner participant ID, an agent participant ID, an award record found by contract number, and the
            address-only matches, which are shared detail, not identity)
  sets      the HUD property IDs each property-touching finding holds
  overlap   for every pair of those findings, the number of property IDs in both
  entities  the entity rows each finding's page must print (owners, agents, properties, awards)
  spot      three property rows, chosen by rule (lowest property ID in a set), with the cell values the view must show

Usage:
  python3 -I housing_key_recount_crossvector_v1.py wa <wa_inputs_dir> <out.json>
  python3 -I housing_key_recount_crossvector_v1.py us <hud_dir> <usa_fy25_pbra_programs.jsonl> <out.json> [ST ...]

A finding sits in the grid when at least one of its records points to a property or a public housing development, so a
finding with a count of 0 (no records) is not in it. Corrected 2026-12-20 before the national run: the first version put the
misplaced-award finding in the grid whenever award records were pulled, even with none misplaced; Washington has 34 misplaced
awards, so its output is unchanged (checked byte for byte), and the Washington key v0.4 values stand. Added the same day for
the national key v0.3: sec8_property_ids_sha256, the sha256 of the property IDs in number order joined by a newline, so a key
can pin the order of a property table without listing every ID; no other value changes.

Nothing here scores, ranks or orders by count. Property IDs are listed in number order. A count of findings per
property is never made: a property's findings are listed by name.
"""
import collections, csv, datetime, hashlib, json, os, re, sys
from python_calamine import CalamineWorkbook

csv.field_size_limit(1 << 30)
MODE = sys.argv[1]
STS = ['AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'DC', 'FL', 'GA', 'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD', 'MA', 'MI', 'MN',
       'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ', 'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'PR', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA',
       'WA', 'WV', 'WI', 'WY']
if MODE == 'wa':
    HUD, OUT = sys.argv[2], sys.argv[3]
    USA = None
    RUN = ['WA']
elif MODE == 'us':
    HUD, USA, OUT = sys.argv[2], sys.argv[3], sys.argv[4]
    RUN = sys.argv[5:] or [s for s in STS if s != 'WA']
else:
    raise SystemExit('mode is wa or us')


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def sheet(name):
    rows = CalamineWorkbook.from_path(os.path.join(HUD, name)).get_sheet_by_index(0).to_python()
    head = [str(h).strip() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:]]


def text(v):
    return '' if v is None else str(v).strip()


def ident(v):
    if v is None or v == '':
        return ''
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return text(v)


def side_id(p, side):
    """The participant ID HUD lists for a property's owner or management agent, or '' when it lists none. HUD writes participant ID 0,
    with no name, company type, address or phone, where it lists none (found by the Prism lane on Washington, 2026-12-22; measured here on the
    raw file: 34 owner and 86 agent rows, of which 2 and 1 hold a contact email and nothing else). An ID 0 beside a name, a type, an address
    or a phone would be something else, so that stops the recount."""
    col, pre = {'owner': ('owner_participant_id', 'owner_'), 'agent': ('mgmt_agent_participant_id', 'mgmt_')}[side]
    v = ident(p.get(col))
    if v == '0':
        filled = [k for k in p if str(k).startswith(pre) and k != col and 'email' not in k and text(p.get(k))]
        assert not filled, f'participant ID 0 beside filled fields: {filled}'
        return ''
    return v


def norm_addr(street, city):
    s = re.sub(r'[^A-Z0-9 ]', ' ', text(street).upper())
    c = re.sub(r'[^A-Z0-9 ]', ' ', text(city).upper())
    s = re.sub(r'\s+', ' ', s).strip()
    c = re.sub(r'\s+', ' ', c).strip()
    return (s, c) if s and c else None


def iso(v):
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.strftime('%Y-%m-%d')
    return text(v)[:10]


def num(v):
    if isinstance(v, (int, float)):
        return float(v)
    return float(text(v)) if re.fullmatch(r'-?\d+(\.\d+)?', text(v)) else None


def pts(r):
    return float(r['INSPECTION_SCORE'])


def byint(xs):
    return sorted(xs, key=lambda x: (len(x), x))


R = {'recount': 'housing_key_recount_crossvector_v1', 'mode': MODE, 'inputs': {}, 'per_state': {}}
for n in sorted(os.listdir(HUD)):
    p = os.path.join(HUD, n)
    if os.path.isfile(p) and not n.endswith(('.part', '.log')):
        R['inputs'][n] = sha256(p)
if USA:
    R['inputs'][os.path.basename(USA)] = sha256(USA)

props = sheet('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx')
contracts = sheet('MF-Assistance-Sec8-Contracts1.xlsx')
mf_all = sheet('multifamily_physical_inspection_scores_04082026.xlsx')
ph_all = sheet('public_housing_physical_inspection_scores_04082026.xlsx')
lihtc_all = sheet('LIHTCPUB.xlsx')

# award records: Washington searched each contract number (one file); the national slices read one program pull.
# Either way an award belongs to a property only through the contract number its Award ID begins with, followed by "-".
if MODE == 'wa':
    _rows = [json.loads(l) for l in open(os.path.join(HUD, 'usa_wa_contract_awards.jsonl'), encoding='utf-8')]
    AW_ROWS = [(a['contract'], a) for a in _rows if 'error' not in a and text(a.get('Award ID')).startswith(a['contract'] + '-')]
else:
    _by_prefix = collections.defaultdict(dict)
    for l in open(USA, encoding='utf-8'):
        a = json.loads(l)
        aid = text(a.get('Award ID'))
        if '-' in aid:
            _by_prefix[aid.split('-', 1)[0]][aid] = a


def state(ST):
    sp = [p for p in props if text(p.get('state_code')) == ST]
    ids = {ident(p['property_id']) for p in sp}
    pname = {ident(p['property_id']): text(p.get('property_name_text')) for p in sp}
    sc = [c for c in contracts if ident(c['property_id']) in ids]
    con_prop = {text(c['contract_number']): ident(c['property_id']) for c in sc}
    p_cons = collections.defaultdict(list)
    p_units = collections.Counter()
    for c in sc:
        pid = ident(c['property_id'])
        p_cons[pid].append(text(c['contract_number']))
        p_units[pid] += int(num(c.get('assisted_units_count')) or 0)
    mf = [r for r in mf_all if text(r['STATE_NAME']) == ST]
    mf_by = collections.defaultdict(list)
    for r in mf:
        mf_by[ident(r['PROPERTY_ID'])].append(r)
    ph = [r for r in ph_all if text(r['STATE_NAME']) == ST]
    own, agt = collections.defaultdict(set), collections.defaultdict(set)
    p_own, p_agt = {}, {}
    for p in sp:
        pid = ident(p['property_id'])
        oid, aid = side_id(p, 'owner'), side_id(p, 'agent')
        if oid:
            own[oid].add(pid); p_own[pid] = oid
        if aid:
            agt[aid].add(pid); p_agt[pid] = aid
    if MODE == 'wa':
        aw = {}
        for c, a in AW_ROWS:
            aw[a['Award ID']] = (c, a)
    else:
        aw = {}
        for c in sorted(con_prop):
            for aid, a in _by_prefix.get(c, {}).items():
                aw[aid] = (c, a)
    p_aw = collections.defaultdict(list)
    for aid, (c, a) in aw.items():
        p_aw[con_prop[c]].append(aid)
    addr_props = collections.defaultdict(set)
    for p in sp:
        k = norm_addr(p.get('address_line1_text'), p.get('city_name_text'))
        if k:
            addr_props[k].add(ident(p['property_id']))
    li = [r for r in lihtc_all if text(r.get('proj_st')) == ST]
    li_at = collections.defaultdict(set)
    for r in li:
        k = norm_addr(r.get('proj_add'), r.get('proj_cty'))
        if k:
            li_at[k].add(text(r['hud_id']))
    p_li = {}
    for k, ps in addr_props.items():
        if k in li_at:
            for pid in ps:
                p_li[pid] = sorted(li_at[k])
    p_lt, lt_addrs = {}, set()
    if MODE == 'wa':
        lt_at = collections.defaultdict(set)
        with open(os.path.join(HUD, 'seattle_code.csv'), newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if 'landlord/tenant' in r['recordtypedesc'].lower():
                    k = norm_addr(r['originaladdress1'], r['originalcity'])
                    if k:
                        lt_at[k].add(r['recordnum'])
        for k, ps in addr_props.items():
            if k[1] == 'SEATTLE' and k in lt_at:
                lt_addrs.add(k)
                for pid in ps:
                    p_lt[pid] = sorted(lt_at[k])

    # ---- each property-touching finding's property set (by HUD property_id) ----
    low30 = {ident(r['PROPERTY_ID']) for r in mf if pts(r) <= 30}
    mo = {k: v for k, v in own.items() if len(v) >= 2}
    ma = {k: v for k, v in agt.items() if len(v) >= 2}
    off = sorted(aid for aid, (c, a) in aw.items() if text(a.get('Place of Performance State Code')) != ST)
    at59 = {ident(r['PROPERTY_ID']) for r in mf if pts(r) == 59}
    ph59 = sorted({text(r['DEVELOPMENT_ID']) for r in ph if pts(r) == 59})
    st = ST.lower()
    sets = collections.OrderedDict()
    if low30 & ids:
        sets['export.housing.score_30_or_less_contract_and_money_after'] = low30 & ids
    if mo:
        sets['export.housing.owner_portfolio_by_participant_id'] = set().union(*mo.values())
    if ma:
        sets['export.housing.management_agent_reach_by_participant_id'] = set().union(*ma.values())
    if off:   # a finding sits in the grid only when one of its records points to a property (a 0 finding has no records)
        sets[f'export.housing.federal_location_field_misplaces_{st}_awards'] = {con_prop[aw[a][0]] for a in off}
    if at59 or ph59:
        sets['export.housing.scores_at_59_unit_rule_not_public'] = at59
    if MODE == 'wa':
        sets['export.housing.seattle_landlord_tenant_records_at_hud_addresses'] = set(p_lt)
    names = list(sets)
    overlap = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = byint(sets[a] & sets[b])
            overlap.append({'findings': sorted([a, b]), 'properties_in_both': len(both), 'property_ids': both})

    T24 = {'properties': len(ids),
           'with_contract_rows': len([p for p in ids if p_cons.get(p)]),
           'with_inspection_row': len([p for p in ids if mf_by.get(p)]),
           'with_owner_participant_id': len([p for p in ids if p in p_own]),
           'with_agent_participant_id': len([p for p in ids if p in p_agt]),
           'with_award_record_by_contract_number': len([p for p in ids if p_aw.get(p)]),
           'with_tax_credit_address_match_shared_detail': len([p for p in ids if p in p_li])}
    if MODE == 'wa':
        T24['with_seattle_landlord_tenant_address_match_shared_detail'] = len([p for p in ids if p in p_lt])

    ent = {}
    if low30 & ids:
        ent['export.housing.score_30_or_less_contract_and_money_after'] = {'unit': 'properties', 'rows': len(low30 & ids), 'ids': byint(low30 & ids)}
    if mo:
        ent['export.housing.owner_portfolio_by_participant_id'] = {'unit': 'owners (owner_participant_id)', 'rows': len(mo),
                                                                  'properties_listed': sum(len(v) for v in mo.values())}
    if ma:
        ent['export.housing.management_agent_reach_by_participant_id'] = {'unit': 'management agents (mgmt_agent_participant_id)', 'rows': len(ma),
                                                                         'properties_listed': sum(len(v) for v in ma.values())}
    if off:
        ent[f'export.housing.federal_location_field_misplaces_{st}_awards'] = {'unit': 'properties', 'rows': len({con_prop[aw[a][0]] for a in off}),
                                                                             'awards_listed': len(off)}
    if at59 or ph59:
        ent['export.housing.scores_at_59_unit_rule_not_public'] = {'unit': 'properties and developments', 'rows': len(at59) + len(ph59),
                                                                  'property_ids': byint(at59), 'development_ids': ph59}
    if MODE == 'wa':
        ent['export.housing.seattle_landlord_tenant_records_at_hud_addresses'] = {'unit': 'addresses (admin only)',
                                                                                 'rows': len(lt_addrs),
                                                                                 'properties': len(p_lt)}

    def row(pid):
        i = mf_by.get(pid, [])
        return {'property_id': pid, 'name_as_listed': pname[pid],
                'contracts': sorted(p_cons.get(pid, [])), 'assisted_units': p_units.get(pid, 0),
                'hud_published_points': [int(pts(r)) if pts(r).is_integer() else pts(r) for r in i],
                'inspection_dates': [iso(r['INSPECTION_DATE']) for r in i],
                'owner_participant_id': p_own.get(pid), 'agent_participant_id': p_agt.get(pid),
                'award_ids': sorted(p_aw.get(pid, [])),
                'award_amount_sum': round(sum(float(aw[a][1].get('Award Amount') or 0) for a in p_aw.get(pid, [])), 2),
                'tax_credit_ids_same_address': p_li.get(pid, []),
                **({'seattle_lt_recordnums_same_address': len(p_lt.get(pid, []))} if MODE == 'wa' else {}),
                'in_findings': [n for n in names if pid in sets[n]]}
    spot = {}
    for label, pool in (('lowest_property_id_scored_30_or_less', low30 & ids), ('lowest_property_id_scored_59_on_sec8_file', at59 & ids),
                        ('lowest_property_id_held_by_a_multi_property_owner', set().union(*mo.values()) if mo else set())):
        if pool:
            spot[label] = row(byint(pool)[0])
    return {'T24': T24, 'finding_property_sets': {n: {'properties': len(sets[n]), 'property_ids': byint(sets[n])} for n in names},
            'overlap': overlap, 'entity_tables': ent, 'spot_rows': spot,
            'sec8_property_ids_in_order': len(ids), 'sec8_property_ids_sha256': hashlib.sha256('\n'.join(byint(ids)).encode()).hexdigest(),
            'findings_touching_no_property': (
                ['export.housing.mh_landlord_complaints_without_community_registry'] if MODE == 'wa' else []) + ['export.housing.mortgage_complaints_and_lending_counts']}


for ST in RUN:
    R['per_state'][ST] = state(ST)
out = json.dumps(R, indent=1, sort_keys=True)
open(OUT, 'w').write(out + '\n')
print(json.dumps({ST: {'T24': v['T24'], 'overlap_pairs': len(v['overlap'])} for ST, v in R['per_state'].items()} if len(RUN) < 4 else {'states': len(RUN)}, indent=1))
