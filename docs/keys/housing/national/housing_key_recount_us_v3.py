#!/usr/bin/env python3
"""2026-12-22: as housing_key_recount_us_v2.py, with one change: HUD participant ID 0 is a placeholder for "none listed", never an owner or an agent (side_id).

Independent recount for US_HOUSING_FEDERAL_SLICE_KEY v0.2 (recount v2): one housing slice per jurisdiction (50 states, DC, PR).

Written before any national housing slice is built. Reads only pinned raw files: HUD's national files (the same
files the Washington key v0.3 pins), the national USAspending program pull, the per-contract history pulls for
properties scored 30 or less, and the per-state CFPB and HMDA pulls. Prints, per jurisdiction, the totals the key
states, in the shape the Washington key uses (T01-T16, T22, T23; Washington's own T17-T21 are not national).

Usage: python3 -I housing_key_recount_us_v1.py <hud_dir> <pulls_dir> <hist_dir> <usa_programs.jsonl> <out.json>

Nothing here scores, ranks or orders by count. Every count carries its unit. Differences from the Washington
recount, each stated in the key: (1) T03 also lists any contract status other than Active / Expired / Pending;
(2) T13 lists every contract of a property scored 30 or less, not only one; (3) T11/T12 read one national pull of
FY2025 direct payments for HUD's project-based rental assistance programs (14.195, 14.157, 14.181, 14.856) joined
by Award ID prefix, where Washington searched each contract number; the Washington slice checks the two agree.

Recount v2 (2026-12-20) differs from v1 in one place: HUD's inspection score files store UPCS inspection IDs as numbers, and
v1 wrote them with a trailing ".0" (709104.0) in T13's inspection_id. HUD's ID is 709104; v2 reads every inspection ID
the way it reads property IDs (a whole number without ".0"). T07 and T10 counts are unchanged (distinct IDs either way).
Found by the first national build, which wrote 709104; confirmed here over the raw file, not copied from a bundle.
"""
import collections, csv, datetime, hashlib, json, os, re, sys
from python_calamine import CalamineWorkbook

csv.field_size_limit(1 << 30)
HUD, PULLS, HIST, USA, OUT = sys.argv[1:6]
STS = ['AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'DC', 'FL', 'GA', 'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD', 'MA', 'MI', 'MN',
       'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ', 'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'PR', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA',
       'WA', 'WV', 'WI', 'WY']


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


def norm_name(s):
    s = text(s).upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return re.sub(r'\s+', ' ', s).strip()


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


R = {'inputs': {}, 'per_state': {}}
for d in (HUD, PULLS, HIST):
    for n in sorted(os.listdir(d)):
        p = os.path.join(d, n)
        if os.path.isfile(p) and not n.endswith(('.part', '.log')):
            R['inputs'][n] = sha256(p)
R['inputs'][os.path.basename(USA)] = sha256(USA)

props = sheet('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx')
contracts = sheet('MF-Assistance-Sec8-Contracts1.xlsx')
mf_all = sheet('multifamily_physical_inspection_scores_04082026.xlsx')
ph_all = sheet('public_housing_physical_inspection_scores_04082026.xlsx')
lihtc_all = sheet('LIHTCPUB.xlsx')
national_props = len({ident(p['property_id']) for p in props})
usa_rows = [json.loads(l) for l in open(USA, encoding='utf-8')]
usa_by_prefix = collections.defaultdict(dict)
for a in usa_rows:
    aid = text(a.get('Award ID'))
    if '-' in aid:
        usa_by_prefix[aid.split('-', 1)[0]][aid] = a   # one row per Award ID (the same award can carry two programs)
R['national'] = {'hud_mf_properties': national_props, 'properties_without_state_code': len([p for p in props if not text(p.get('state_code'))]),
                 'usa_program_rows': len(usa_rows), 'usa_distinct_award_ids': len({text(a.get('Award ID')) for a in usa_rows}),
                 'contract_numbers_with_hyphen': len([c for c in contracts if '-' in text(c['contract_number'])])}

for ST in STS:
    T = {}
    sp = [p for p in props if text(p.get('state_code')) == ST]
    ids = {ident(p['property_id']) for p in sp}
    T['T01'] = {'value': len(ids), 'national': national_props}
    T['T02'] = {'value': sum(int(num(p.get('property_total_unit_count')) or 0) for p in sp)}
    sc = [c for c in contracts if ident(c['property_id']) in ids]
    con_ids = sorted({text(c['contract_number']) for c in sc})
    stat = collections.Counter(text(c['tracs_status_name']) for c in sc)
    t3 = {'value': len(con_ids), 'split': [stat['Active'], stat['Expired'], stat['Pending']],
          'assisted_units': sum(int(num(c.get('assisted_units_count')) or 0) for c in sc),
          f'non_{ST}_prefix_contracts': sorted(c for c in con_ids if not c.startswith(ST))}
    other = {k: v for k, v in sorted(stat.items()) if k not in ('Active', 'Expired', 'Pending')}
    if other:
        t3['other_statuses'] = other
    T['T03'] = t3
    own, agent, names = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
    otype = collections.Counter()
    for p in sp:
        pid = ident(p['property_id']); oid = side_id(p, 'owner'); aid = side_id(p, 'agent')
        if oid:
            own[oid].add(pid)
            names[norm_name(text(p.get('owner_organization_name')) or text(p.get('owner_individual_full_name')))].add(oid)
        if aid:
            agent[aid].add(pid)
        otype[text(p.get('owner_company_type')) or '(blank)'] += 1
    mo = {k: v for k, v in own.items() if len(v) >= 2}
    ma = {k: v for k, v in agent.items() if len(v) >= 2}
    T['T04'] = {'value': [len(own), len(mo), sum(len(v) for v in mo.values())], 'property_counts_by_owner_type': dict(sorted(otype.items()))}
    T['T05'] = {'value': [len(agent), len(ma), sum(len(v) for v in ma.values())]}
    T['T06'] = {'value': len([n for n, s in names.items() if n and len(s) > 1])}
    mf = [r for r in mf_all if text(r['STATE_NAME']) == ST]
    mfp = collections.defaultdict(list)
    for r in mf:
        mfp[ident(r['PROPERTY_ID'])].append(r)
    pr = collections.Counter(text(r['INSPECTION_PROTOCOL']) for r in mf)
    T['T07'] = {'value': len({ident(r['INSPECTION_ID']) for r in mf}),
                'split': {'distinct_properties': len(mfp), 'NSPIRE': pr['NSPIRE'], 'UPCS': pr['UPCS'], 'on_sec8_file': len(set(mfp) & ids),
                          'not_on_sec8_file': len(set(mfp) - ids), 'sec8_without_inspection_row': len(ids - set(mfp))},
                'dates': [min(iso(r['INSPECTION_DATE']) for r in mf), max(iso(r['INSPECTION_DATE']) for r in mf)] if mf else []}
    sc_ = lambda r: float(r['INSPECTION_SCORE'])
    low30 = sorted({ident(r['PROPERTY_ID']) for r in mf if sc_(r) <= 30}, key=int)
    T['T08'] = {'value': len(low30), 'property_ids': low30}
    u60 = {ident(r['PROPERTY_ID']) for r in mf if sc_(r) < 60}
    T['T09'] = {'value': [len(u60), len(u60 & ids), len({ident(r['PROPERTY_ID']) for r in mf if sc_(r) == 59})]}
    ph = [r for r in ph_all if text(r['STATE_NAME']) == ST]
    pp = collections.Counter(text(r['INSPECTION_PROTOCOL']) for r in ph)
    T['T10'] = {'value': len({ident(r['INSPECTION_ID']) for r in ph}),
                'split': {'developments': len({text(r['DEVELOPMENT_ID']) for r in ph}), 'phas': len({text(r['PHA_CODE']) for r in ph}),
                          'NSPIRE': pp['NSPIRE'], 'UPCS': pp['UPCS'], 'under_60': len([r for r in ph if sc_(r) < 60]),
                          'exactly_59': len([r for r in ph if sc_(r) == 59]), 'at_or_below_30': len([r for r in ph if sc_(r) <= 30])},
                'dates': [min(iso(r['INSPECTION_DATE']) for r in ph), max(iso(r['INSPECTION_DATE']) for r in ph)] if ph else []}
    aw = {}
    for c in con_ids:
        for aid, a in usa_by_prefix.get(c, {}).items():
            aw[aid] = (c, a)
    T['T11'] = {'value': len({c for c, _ in aw.values()}), 'of': len(con_ids),
                'split': {'award_records': len(aw), 'award_amount_sum': round(sum(float(a.get('Award Amount') or 0) for _, a in aw.values()), 2),
                          'recipient_ueis': len({text(a.get('Recipient UEI')) for _, a in aw.values()} - {''}),
                          'awards_without_uei': len([1 for _, a in aw.values() if not text(a.get('Recipient UEI'))])},
                'award_records_by_award_id_year': dict(sorted(collections.Counter(aid.split('-')[1][:2] for aid in aw).items()))}
    pop = collections.Counter(text(a.get('Place of Performance State Code')) for _, a in aw.values())
    T['T12'] = {'value': dict(sorted(pop.items(), key=lambda x: (-x[1], x[0])))}
    L30 = [p for p in low30 if p in ids]
    details = []
    for pid in L30:
        i30 = mfp[pid][0]
        cs = sorted([c for c in sc if ident(c['property_id']) == pid], key=lambda c: text(c['contract_number']))
        def cinfo(c):
            return {'contract_number': text(c['contract_number']), 'program': text(c['program_type_name']), 'assisted_units': int(num(c['assisted_units_count']) or 0),
                    'contract_status': text(c['tracs_status_name']), 'current_term': [iso(c['tracs_effective_date']), iso(c['tracs_current_expiration_date'])]}
        after = []
        for c in cs:
            hf = os.path.join(HIST, f"usa_{text(c['contract_number'])}_all_years.json")
            h = json.load(open(hf, encoding='utf-8'))
            after += [{'award_id': t['award_id'], 'action_date': t['action_date'], 'obligation': t['federal_action_obligation']}
                      for t in h['transactions'] if t['award_id'].startswith(text(c['contract_number']) + '-') and t['action_date'] > iso(i30['INSPECTION_DATE'])]
        pts = float(i30['INSPECTION_SCORE'])
        d = {'property_id': pid, 'hud_published_points': int(pts) if pts.is_integer() else pts, 'inspection_id': ident(i30['INSPECTION_ID']),
             'inspection_date': iso(i30['INSPECTION_DATE']), 'protocol': text(i30['INSPECTION_PROTOCOL']), **cinfo(cs[0]),
             'obligations_dated_after_inspection': sorted(after, key=lambda x: (x['action_date'], x['award_id'], x['obligation']))}
        if len(cs) > 1:
            d['other_contracts'] = [cinfo(c) for c in cs[1:]]
        details.append(d)
    T['T13'] = {'value': len(L30), **({'detail': details[0]} if len(details) == 1 else {'details': details} if details else {})}
    oorg = {norm_name(p.get('owner_organization_name')) for p in sp if text(p.get('owner_organization_name'))}
    rnames = {norm_name(a.get('Recipient Name')) for _, a in aw.values() if text(a.get('Recipient Name'))}
    T['T14'] = {'value': len(oorg & rnames)}
    li = [r for r in lihtc_all if text(r.get('proj_st')) == ST]
    T['T15'] = {'value': len({text(r['hud_id']) for r in li}),
                'split': {'units': sum(int(num(r.get('n_units'))) for r in li if num(r.get('n_units')) is not None),
                          'low_income_units': sum(int(num(r.get('li_units'))) for r in li if num(r.get('li_units')) is not None)}}
    ha = {norm_addr(p.get('address_line1_text'), p.get('city_name_text')) for p in sp} - {None}
    la = {norm_addr(r.get('proj_add'), r.get('proj_cty')) for r in li} - {None}
    T['T16'] = {'value': len(ha & la)}
    lo = ST.lower()
    cf = list(csv.DictReader(open(os.path.join(PULLS, f'cfpb_{lo}_mortgage.csv'), newline='', encoding='utf-8')))
    T['T22'] = {'value': len({r['Complaint ID'] for r in cf}),
                'split': {'companies': len({r['Company'] for r in cf}), 'timely_no': len([r for r in cf if r['Timely response?'] == 'No'])},
                'dates': [min(r['Date received'][:10] for r in cf), max(r['Date received'][:10] for r in cf)] if cf else []}
    hm = {}
    for yr in ('2025', '2024'):
        fl = json.load(open(os.path.join(PULLS, f'hmda_filers_{lo}_{yr}.json'), encoding='utf-8'))['institutions']
        ag = json.load(open(os.path.join(PULLS, f'hmda_agg_{lo}_{yr}.json'), encoding='utf-8'))['aggregations']
        ba = {a['actions_taken']: a['count'] for a in ag}
        hm[yr] = {'records': sum(ba.values()), 'lenders': len({x['lei'] for x in fl}), 'filer_sum': sum(x['count'] for x in fl), 'by_action': ba}
    T['T23'] = {'value': hm['2025']['records'], 'split': {'lenders': hm['2025']['lenders'], 'originated': hm['2025']['by_action'].get('1', 0),
                                                          'denied': hm['2025']['by_action'].get('3', 0)},
                'check': {yr: {'action_sum': hm[yr]['records'], 'filer_sum': hm[yr]['filer_sum'], 'lenders': hm[yr]['lenders'],
                               'agree': hm[yr]['records'] == hm[yr]['filer_sum']} for yr in hm}}
    R['per_state'][ST] = T

out = json.dumps(R, indent=1, sort_keys=True, default=str)
open(OUT, 'w').write(out + '\n')
print(json.dumps({'national': R['national'], 'states': len(R['per_state'])}))
