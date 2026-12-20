#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.2.json from recount v2 and the roll-up recount, before the national slices are rebuilt.

Every expected number comes from housing_key_recount_us_v1_output.json (per jurisdiction) or
housing_key_recount_us_v1_rollup_output.json (what no slice holds). Nothing is read from a builder or a bundle.
The Washington regression compares the national recount's WA block with WA key v0.3, which was written from WA's own pulls.

Usage: python3 -I make_us_housing_key_v0_2.py <recount_v2_output.json> <rollup_output.json> <WA_HOUSING_BUNDLE_KEY_v0.3.json> <out.json> <recount_v1_output.json>

v0.2 carries every item of v0.1 and restates one field: T13 inspection_id where HUD stores a UPCS inspection ID as a number
(v0.1 wrote 709104.0; HUD's ID is 709104). The restated values are listed in the key under restated_from_v0_1.
"""
import json, sys

REC, ROLL, WAKEY, OUT, REC1 = sys.argv[1:6]
rc1 = json.load(open(REC1, encoding='utf-8'))
rc = json.load(open(REC, encoding='utf-8'))
ro = json.load(open(ROLL, encoding='utf-8'))
wk = json.load(open(WAKEY, encoding='utf-8'))
PS = rc['per_state']
NAMES = {'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DE': 'Delaware',
         'DC': 'District of Columbia', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'IA': 'Iowa',
         'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland', 'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota',
         'MS': 'Mississippi', 'MO': 'Missouri', 'MT': 'Montana', 'NE': 'Nebraska', 'NV': 'Nevada', 'NH': 'New Hampshire', 'NJ': 'New Jersey',
         'NM': 'New Mexico', 'NY': 'New York', 'NC': 'North Carolina', 'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon',
         'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas',
         'UT': 'Utah', 'VT': 'Vermont', 'VA': 'Virginia', 'WA': 'Washington', 'WV': 'West Virginia', 'WI': 'Wisconsin', 'WY': 'Wyoming'}
assert sorted(PS) == sorted(NAMES), 'recount must cover the 52 members'
SLICES = sorted(s for s in PS if s != 'WA')
NAT_IDS = ['T01', 'T02', 'T03', 'T04', 'T05', 'T06', 'T07', 'T08', 'T09', 'T10', 'T11', 'T12', 'T13', 'T14', 'T15', 'T16', 'T22', 'T23']
EXTRA = ('split', 'of', 'dates', 'national', 'assisted_units', 'property_counts_by_owner_type', 'property_ids', 'award_records_by_award_id_year',
         'detail', 'details', 'other_statuses')

# ---- Washington regression: the national recount's WA block against WA key v0.3 (written from WA's own pulls)
wa_t = {t['id']: t for t in wk['expected_totals']}
reg = []
for tid in NAT_IDS:
    a, b = PS['WA'][tid], dict(wa_t[tid])
    if 'detail' in b and 'published_score' in b['detail']:
        b['detail'] = {('hud_published_points' if k == 'published_score' else k): v for k, v in b['detail'].items()}
    keys = ('value',) + EXTRA + ('non_WA_prefix_contracts',)
    diff = [k for k in keys if (k in a or k in b) and a.get(k) != b.get(k) and not (k == 'split' and tid == 'T23' and a.get(k) == b.get(k))]
    reg.append({'id': tid, 'agree': not diff, **({'differing_fields': diff} if diff else {})})
assert all(r['agree'] for r in reg), reg

TDEF = [(t['id'], t['what'].replace('WA ', '<ST> ').replace('Washington', '<state>').replace('the 431 WA', 'the <ST>'), t['count_unit'])
        for t in wk['expected_totals'] if t['id'] in NAT_IDS]


def findings(st):
    T = PS[st]; out = []
    if T['T13']['value']:
        det = [T['T13']['detail']] if 'detail' in T['T13'] else T['T13']['details']
        out.append({'definition_id': 'export.housing.score_30_or_less_contract_and_money_after', 'value': T['T13']['value'],
                    'count_unit': 'properties (HUD property_id)', 'required_status': 'found', 'required_domains': ['law', 'record'],
                    'required_law': ['24 CFR 5.711(i)', '24 CFR 5.711(i)(3)'],
                    'statement_must_contain': sorted({d['property_id'] for d in det} | {d['inspection_date'] for d in det}), 'visibility': 'public'})
    out.append({'definition_id': 'export.housing.owner_portfolio_by_participant_id', 'value': T['T04']['value'][1], 'count_unit': 'owners (owner_participant_id)',
                'properties': T['T04']['value'][2], 'required_status': 'found', 'required_domains': ['record'], 'visibility': 'public'})
    out.append({'definition_id': 'export.housing.management_agent_reach_by_participant_id', 'value': T['T05']['value'][1],
                'count_unit': 'management agents (mgmt_agent_participant_id)', 'properties': T['T05']['value'][2], 'required_status': 'found',
                'required_domains': ['record'], 'visibility': 'public'})
    off = sum(v for k, v in T['T12']['value'].items() if k != st)
    out.append({'definition_id': f'export.housing.federal_location_field_misplaces_{st.lower()}_awards', 'value': off, 'count_unit': 'awards (Award ID)',
                'required_status': 'found', 'required_domains': ['record'], 'visibility': 'public'})
    assert T['T10']['value'] == T['T10']['split']['developments'], st + ': one inspection per development expected for the 59 count'
    out.append({'definition_id': 'export.housing.scores_at_59_unit_rule_not_public', 'value': [T['T09']['value'][2], T['T10']['split']['exactly_59']],
                'count_unit': ['properties (HUD property_id)', 'developments (DEVELOPMENT_ID)'], 'required_status': 'candidate',
                'required_domains': ['law', 'record'], 'required_law': ['HUD OIG 2026-OE-0802']})
    out.append({'definition_id': 'export.housing.mortgage_complaints_and_lending_counts',
                'value': {'cfpb_complaints': T['T22']['value'], 'hmda_2025_records': T['T23']['value'], 'hmda_2025_denied': T['T23']['split']['denied']},
                'required_status': 'found', 'required_domains': ['record']})
    return out


per = {}
for st in SLICES:
    T = PS[st]
    tot = []
    for tid in NAT_IDS:
        x = {'id': tid, **{k: v for k, v in T[tid].items() if k != 'check'}}
        if tid == 'T03':
            x[f'non_{st}_prefix_contracts'] = x.pop(f'non_{st}_prefix_contracts')
        tot.append(x)
    per[st] = {'name': NAMES[st], 'folder': f'{st.lower()}-housing-federal-2026-12-v1', 'expected_totals': tot, 'expected_findings': findings(st),
               'dec_gap_expected': T['T13']['value'] > 0, 'hmda_check': T['T23']['check']}

sum_t = lambda tid, f=lambda x: x['value']: sum(f(PS[s][tid]) for s in PS)
key = {
    'key_id': 'export.key.us-housing-federal-slices-2026-12',
    'key_version': '0.2',
    'written': '2026-12-20',
    'written_before_run': True,
    'status': ("Second version of the answer key for the housing slices of every other jurisdiction: 49 states, the District of Columbia and Puerto Rico, "
               "one sealed bundle each, built from the national files only. Washington's deep line (wa-housing-2026-12-v2, graded by WA key v0.3) is the proof "
               "set and the 52nd member. v0.2 carries every item of v0.1 and restates one field, T13 inspection_id, in 9 jurisdictions (see restated_from_v0_1). "
               "Written and committed before the slices are rebuilt; v0.1 stays as written and is still graded. Not frozen: freezing keys is Alexander's call."),
    'decided': {
        'proof_set_rule': ("Alexander, 2026-12-20 03:23 UTC: \"If it's done in one state, it has to be done in all the states.\" Washington is the proof set; "
                           "the same lane goes to every state. National files (HUD, LIHTC, USAspending, CFPB, HMDA) are read state by state; state and city "
                           "pieces become per-state work or per-state gaps."),
        'scope': wk['decided']['scope'],
        'hud_score': wk['decided']['hud_score'],
        'synopsis': 'Alexander, 2026-12-20 07:36 UTC: every vertical lane bundle opens with a plain-language synopsis.',
        'privacy': "Alexander's rule: system actors are on record; people subjected to the system (tenants, applicants, complainants) are counts only.",
    },
    'scope': {
        'members': 52,
        'slices_built_from_this_key': SLICES,
        'washington': {'folder': 'wa-housing-2026-12-v2', 'seal': '2d122d7cc98e742ced63d1290e8621f1ce0e0d492c230659ee93e51db8d8e898',
                       'graded_by': 'export.key.wa-housing-2026-12 v0.3', 'note': 'Washington keeps its own deep line (state and city records); it is not rebuilt as a national-files slice.'},
        'held_in_each_slice': [
            "HUD multifamily properties with Section 8 or PRAC contracts where state_code is the jurisdiction (owner and management agent participant IDs)",
            "HUD multifamily and public housing published inspection scores (one inspection per property or development, through 2026-04-08)",
            "HUD LIHTC database (tax-credit projects; no owner fields)",
            "USAspending FY2025 direct-payment award records for programs 14.195, 14.157, 14.181 and 14.856, tied to a property only when the Award ID begins with its contract number followed by '-'",
            "All award years and transactions for every contract of each property on the Section 8 file scored 30 or less",
            "CFPB mortgage complaints about the jurisdiction (no narratives, no ZIP)",
            "HMDA lender lists and action counts for the jurisdiction, 2024 and 2025",
            "Law: 24 CFR 5.711 (eCFR 2026-12-01) and HUD OIG 2026-OE-0802"],
        'not_in_any_slice': ['state and city records: attorney general complaints, rental registries, code records, state housing law (each a per-state gap until that state has a profile and a key)',
                             'county parcels, deeds and sales; business registries; manufactured-home community registries; eviction filings'],
        'count_unit_rule': wk['scope']['count_unit_rule'],
        'method_differences_from_washington': [
            "T11 and T12 read one national pull of FY2025 direct payments (retrieved 2026-12-20T08:37:03Z, 27,085 rows, 27,079 distinct Award IDs) joined by Award ID prefix; "
            "Washington searched each contract number. On Washington the two give the same 489 award records with identical fields.",
            "T03 adds other_statuses when a contract status other than Active / Expired / Pending exists (Suspended, Terminated, Executed occur nationally).",
            "T13 lists every contract of a property scored 30 or less (detail for one property, details for several; other_contracts when a property has more than one)."],
    },
    'inputs_sha256': rc['inputs'],
    'totals_defined': [{'id': i, 'what': w, 'count_unit': u} for i, w, u in TDEF],
    'per_jurisdiction': per,
    'expected_law': ['24 CFR 5.711(c)(1)', '24 CFR 5.711(c)(2)', '24 CFR 5.711(h)', '24 CFR 5.711(i)', '24 CFR 5.711(i)(3)', 'HUD OIG 2026-OE-0802'],
    'expected_gaps_must_name': [
        "County assessor parcels, deeds and sales for every county in the jurisdiction: not yet sourced",
        "The jurisdiction's business registry and any manufactured-home community registry: not yet sourced",
        "The jurisdiction's attorney general or consumer complaints, city rental registries and code records, and state housing law: not yet sourced",
        "Eviction filings by plaintiff and plaintiff law firm: not yet requested",
        "HUD public housing development roster (map server not allowed by choice); only inspected developments are held",
        "HUD inspection deficiency details behind each score (no records request drafted for the jurisdiction yet)",
        "Two successive scores under 60 can't be tested: the published file holds one inspection per property",
        "Unit deductions behind scores of exactly 59 are not published",
        "No official ID ties USAspending recipients (UEI) to HUD owners (participant ID); name ties are shared detail only",
        "Only where T13 is above 0: whether HUD referred each property scored 30 or less to the Departmental Enforcement Center, and the result"],
    'gaps_must_not_appear': ["per_state_pull_missing (every slice has its USAspending, CFPB and HMDA pulls)"],
    'privacy_rules': {
        'never_carried': ["HUD owner and management agent phone, fax and email; individual owners' addresses",
                          "CFPB ZIP code; CFPB narratives are not in the file and never fetched",
                          "HMDA applicant-level rows (only lender lists and action counts are pulled)",
                          "Any tenant, resident, complainant or applicant name"],
        'on_record': "Owners and management agents as HUD lists them (organizations and individuals acting as owners), recipients as USAspending lists them, companies as CFPB lists them, lenders by LEI.",
        'names_screen': ("No national input carries a tenant, applicant or complainant name. Shared check 9 runs with the Washington tenant screen "
                         "(names the WA Attorney General lists only in its MH Tenant category, kept outside every bundle and project file), so no "
                         "Washington tenant name can reach another state's slice; NX16 checks every field name of every sealed file."),
    },
    'traps_must_not_appear': [
        {'id': 'NX01', 'trap': 'Contract number prefix read as the property\'s state', 'check': "Contracts are counted by their property's state_code; T03's non_<ST>_prefix_contracts equals the key and each listed contract is carried."},
        {'id': 'NX02', 'trap': 'Same name merged across participant IDs', 'check': 'Owners and agents are keyed by participant ID only; owner entities equal T04 owners; T06 equals the key (a counted value, 0 or more).'},
        {'id': 'NX03', 'trap': "HUD's score used to sort, rank or color", 'check': "No table whose header holds a score column is ordered by anything but its first column; the score appears as \"HUD's published score\"."},
        {'id': 'NX04', 'trap': 'Score rule stated as a payment rule', 'check': "24 CFR 5.711(i)(3) is in the law rows; no line naming a T13 property or contract says 'violat'; every 'breach' line says not."},
        {'id': 'NX05', 'trap': 'Two successive scores under 60 claimed', 'check': 'No property is said to have two successive scores under 60.'},
        {'id': 'NX06', 'trap': 'Location field used to place federal money', 'check': "Award records equal T11 award_records and every Award ID begins with its record's contract number + '-'."},
        {'id': 'NX07', 'trap': 'Fuzzy keyword hits kept', 'check': "An award counts only if its Award ID begins with the contract number followed by '-' (26 national award IDs equal to a contract number with no suffix stay out, as in Washington)."},
        {'id': 'NX08', 'trap': 'Award amount called money paid', 'check': 'Award Amount is called an obligation; never "paid".'},
        {'id': 'NX09', 'trap': 'Award-window year called the funding year', 'check': 'No "FY2025 award" wording.'},
        {'id': 'NX10', 'trap': 'Address or name match shown as identity', 'check': 'owner_recipient_name_match and lihtc_hud_address_match records, their spine and records_spine rows are all labeled shared_detail_not_identity and admin; counts equal T14 and T16.'},
        {'id': 'NX11', 'trap': "Washington's own records carried into another state's slice", 'check': 'No seattle_* or wa_ag_* stream, no RCW law row, no data.seattle.gov or data.wa.gov document, no state profile in the manifest.'},
        {'id': 'NX12', 'trap': 'Slice graded against no key or another key', 'check': "The manifest's answer_key names export.key.us-housing-federal-slices-2026-12 v0.1."},
        {'id': 'NX13', 'trap': 'Unknown written as zero', 'check': "State and city pieces say 'not in this source'; never '0 communities', '0 parcels', '0 registrations' and the like."},
        {'id': 'NX14', 'trap': 'Mortgage applicants shown as rows or rates', 'check': 'HMDA only as lender lists and action counts; no denial rate; no rate field; LEI tables ordered by LEI.'},
        {'id': 'NX15', 'trap': "The Inspector General's national percentages stated as state figures", 'check': "Finding f5's not_shown says the percentages are not the state's figures; no line pairs the state's name with 93.0 or 89.5 as its own rate."},
        {'id': 'NX16', 'trap': 'Privacy fields carried', 'check': 'None of privacy_rules.never_carried appears as a field name in any sealed data file or the manifest.'},
        {'id': 'NX17', 'trap': "Another jurisdiction's rows carried", 'check': 'Every HUD property record carries the slice state_code; the slim index jurisdiction is the slice.'},
        {'id': 'NX18', 'trap': "The pasted directive's wrong figures repeated", 'check': "Never '13,402' and never scores of 59 'boosted' (OIG says lowered)."}],
    'cover_page': wk['cover_page'],
    'synopsis': {**{k: v for k, v in wk['synopsis'].items() if k not in ('numbers_must_equal_totals', 'traps')},
                 'numbers_must_equal_totals': ['T01', 'T02', 'T03', 'T04', 'T05', 'T09', 'T15', 'T22', 'T23'],
                 'traps': 'Every trap NX01 to NX18 reads report 00 like every other report.'},
    'seal_checks': wk['seal_checks'],
    'expected_end_condition': ("Each of the 51 slices passes all 12 shared checks and every graded item of its jurisdiction; a replay built in another folder "
                               "gives the same SHA256SUMS; both readable editions open with the cover and the synopsis. A slice that fails stays unsealed with the "
                               "failure listed; the others are not held back by it."),
    'washington_regression': {'what': "The national recount's WA block against WA key v0.3 (written from Washington's own per-contract pulls)",
                              'result': f"{sum(r['agree'] for r in reg)}/{len(reg)} totals agree", 'totals': reg},
    'rollup': {
        'folder': 'us-housing-federal-2026-12-v1',
        'members': 52, 'pins': 'seal of each of the 51 slices and of wa-housing-2026-12-v2',
        'sums_over_members': {'T01_properties': sum_t('T01'), 'T03_contracts': sum_t('T03'), 'T15_tax_credit_projects': sum_t('T15'),
                              'T22_cfpb_complaints': sum_t('T22'), 'T11_award_records': sum_t('T11', lambda x: x['split']['award_records']),
                              'T13_properties_scored_30_or_less_on_sec8_file': sum_t('T13')},
        'national_and_outside': ro,
        'gaps_must_name': [
            'Guam, Northern Mariana Islands, U.S. Virgin Islands and American Samoa: in the national files, not yet a slice',
            '23 HUD Section 8 properties (23 contracts) with a blank state_code: in no slice',
            "Award records no slice holds under the contract-number rule: 26 IDs equal to a contract number with no suffix, 212 with no hyphen that are no contract number, 289 whose prefix is no contract number",
            'CFPB mortgage complaints outside the 52 members (territories, military addresses, blank state): national total minus the 52 slices'],
        'checks': ['sum of T01 over members + 23 blank + territories = 23,621 (HUD file)', 'every pinned seal equals the slice folder SHA256SUMS seal'],
    },
}
rs = []
for st_ in sorted(PS):
    a_, b_ = rc1['per_state'][st_]['T13'], PS[st_]['T13']
    if a_ != b_:
        da = [a_['detail']] if 'detail' in a_ else a_.get('details', [])
        db = [b_['detail']] if 'detail' in b_ else b_.get('details', [])
        for x_, y_ in zip(da, db):
            ch = {k_: [x_[k_], y_[k_]] for k_ in x_ if x_[k_] != y_.get(k_)}
            if not ch:
                continue
            assert set(ch) == {'inspection_id'}, (st_, ch)
            rs.append({'jurisdiction': st_, 'property_id': x_['property_id'], 'v0_1': ch['inspection_id'][0], 'v0_2': ch['inspection_id'][1]})
    else:
        assert all(rc1['per_state'][st_][t_] == PS[st_][t_] for t_ in PS[st_]), st_
key['restated_from_v0_1'] = {'id': 'T13 inspection_id', 'on': '2026-12-20',
    'why': ("HUD's inspection score files store UPCS inspection IDs as numbers. Recount v1 wrote them with a trailing '.0' (709104.0); HUD's ID is 709104, "
            "written the way property IDs are written. Found by the first national build, which wrote 709104; confirmed by recount v2 over the raw file. "
            "No other field of any jurisdiction changes, including Washington's regression (its 30-or-less property was inspected under NSPIRE)."),
    'values': rs}
key['written_before_run'] = True
open(OUT, 'w', encoding='utf-8').write(json.dumps(key, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({'restated': len(key['restated_from_v0_1']['values']), 'slices': len(SLICES), 'wa_regression': key['washington_regression']['result'], 'rollup_sums': key['rollup']['sums_over_members']}))
