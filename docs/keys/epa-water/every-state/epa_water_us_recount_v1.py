#!/usr/bin/env python3
"""Recount for the every-state EPA water answer key, straight from EPA's national CSV files.

Run:  python3 -I epa_water_us_recount_v1.py <dir with EPA's CSV files> <permits_as_of YYYY-MM-DD> <out.json> <annex_dir> [workers]

Standard library only. Shares no code with the second count (epa_water_us_second_count_v1.py, DuckDB) or with any builder.
Never reads the clock. Rules, each a trap in the key if broken:
  * A permit belongs to the first two characters of its number. Current version = VERSION_NMBR 0. Individual permit = NPD.
    In force = Effective (EFF) or Administratively Continued (ADC).
    Many states leave a permit past its end date marked Expired (EXP), where Washington marks it ADC. The two are counted
    side by side and never merged into "continued". EPA counts EXP facilities as active (its download summary).
  * A health-based violation is one distinct (PWSID, VIOLATION_ID) with IS_HEALTH_BASED_IND Y. The file repeats it once per action.
  * Drinking water systems are kept in three groups that are never added together:
      own_program  PRIMACY_AGENCY_CODE is the jurisdiction's own code
      epa_listed   PRIMACY_AGENCY_CODE is an EPA region and EPA lists the jurisdiction as the state served
      epa_tied     an EPA region's system that EPA does not list as serving the jurisdiction, tied to it another way:
                   by tribe code (EPA's description names the state), otherwise by ID number only
                   (region number + EPA's ANSI number for the state). A pattern, not proof of location.
    A tribe code that names several states ties to the one the ID number also gives; when the ID number gives none of
    them it ties to each named state and says so.
  * A drinking water order is a federal case joined on EPA's facility ID, with one of EPA's three public water system
    order types and exactly one Final Order Issued date. No name is ever used to join.
"""
import collections, csv, datetime, hashlib, json, multiprocessing, os, re, sys

csv.field_size_limit(1 << 30)
STATES = {'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA', 'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD', 'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO', 'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC', 'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY'}
JURISDICTIONS = sorted(list(STATES.values()) + ['DC', 'AS', 'GU', 'MP', 'PR', 'VI', 'NN'])
# A state's name inside a tribe's name is not a place. Every used code with that problem, read from EPA's own code list.
# Codes whose EPA words name no state (199, 345, 605, and 64727, which is not in the list) tie nothing: the ID number is used.
TRIBE_CODE_READ_BY_HAND = {
    '490': ['IA'], '822': ['OK'], '830': ['TX'], '860': ['KS', 'NE'],   # "Mississippi in Iowa", "Iowa Tribe of Oklahoma", "Alabama-Coushatta Tribes of Texas", "Iowa Tribe of Kansas and Nebraska"
    '863': ['KS', 'NE'], '603': ['AZ', 'CA']}                           # "Sac Nation of Missouri in Kansas and Nebraska", "Colorado River ... Arizona and California"
ORDER_TYPES = {'SDWA 1414G2 AO For Compliance (PWS)', 'SDWA 1414G3 AO For Penalties (PWS)', 'SDWA 1431 AO For Imm. Hazard'}


def mdy(s):
    return datetime.date(int(s[6:10]), int(s[0:2]), int(s[3:5]))


def counter(it):
    return dict(sorted(collections.Counter(it).items()))


def finger(items):
    return hashlib.sha256('\n'.join(sorted(items)).encode()).hexdigest()


def rows(d, name):
    with open(os.path.join(d, name + '.csv'), newline='', encoding='utf-8', errors='replace') as f:
        yield from csv.DictReader(f)


def violations_part(job):
    """Health-based violations in one byte range. A record starts on a line that begins with the submission quarter."""
    p, a, b, mark = job
    with open(p, 'rb') as f:
        head = next(csv.reader([f.readline().decode()]))
        ix = {c: head.index(c) for c in ('PWSID', 'VIOLATION_ID', 'IS_HEALTH_BASED_IND', 'VIOLATION_STATUS', 'COMPL_PER_BEGIN_DATE', 'RULE_CODE', 'VIOLATION_CODE', 'ENFORCEMENT_ID', 'ENFORCEMENT_DATE', 'ENF_ACTION_CATEGORY')}
        if a:
            f.seek(a - 1); f.readline()
            while True:                                 # move to the next line that starts a record
                at = f.tell(); line = f.readline()
                if not line or line.startswith(mark):
                    f.seek(at); break

        def lines():
            while True:
                at = f.tell(); line = f.readline()
                if not line or (at >= b and line.startswith(mark)):
                    return
                yield line.decode('utf-8', 'replace')
        n, out = 0, {}
        for r in csv.reader(lines()):
            n += 1
            if r[ix['IS_HEALTH_BASED_IND']] != 'Y' or not r[ix['VIOLATION_ID']]:
                continue
            k = (r[ix['PWSID']], r[ix['VIOLATION_ID']])
            x = out.setdefault(k, [r[ix['VIOLATION_STATUS']], r[ix['COMPL_PER_BEGIN_DATE']], r[ix['RULE_CODE']], r[ix['VIOLATION_CODE']], set()])
            if r[ix['ENFORCEMENT_ID']]:
                x[4].add((r[ix['ENFORCEMENT_ID']], r[ix['ENFORCEMENT_DATE']], r[ix['ENF_ACTION_CATEGORY']]))
    return n, out


def main():
    D, AS_OF, OUT, ANNEX = sys.argv[1], datetime.date.fromisoformat(sys.argv[2]), sys.argv[3], sys.argv[4]
    workers = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    os.makedirs(ANNEX, exist_ok=True)
    J = {j: {} for j in JURISDICTIONS}

    # permits
    fac = {r['NPDES_ID']: (r['FACILITY_TYPE_CODE'], r['STATE_CODE']) for r in rows(D, 'ICIS_FACILITIES')}
    npd = collections.defaultdict(list)
    version_zero = collections.Counter()
    for r in rows(D, 'ICIS_PERMITS'):
        if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0':
            version_zero[r['EXTERNAL_PERMIT_NMBR']] += 1
            npd[r['EXTERNAL_PERMIT_NMBR'][:2]].append(r)
    assert max(version_zero.values()) == 1

    def years(e):
        return AS_OF.year - e.year - ((AS_OF.month, AS_OF.day) < (e.month, e.day))

    def permits(mine):
        adc = [r for r in mine if r['PERMIT_STATUS_CODE'] == 'ADC']
        live = adc + [r for r in mine if r['PERMIT_STATUS_CODE'] == 'EFF']
        ends = {r['EXTERNAL_PERMIT_NMBR']: mdy(r['EXPIRATION_DATE']) for r in adc}
        b = collections.Counter({k: 0 for k in ('under_1', '1_to_2', '2_to_5', '5_to_10', 'over_10')})
        for e in ends.values():
            y = years(e)
            b['under_1' if y < 1 else '1_to_2' if y < 2 else '2_to_5' if y < 5 else '5_to_10' if y < 10 else 'over_10'] += 1
        late = [r for r in adc if (AS_OF - ends[r['EXTERNAL_PERMIT_NMBR']]).days > 180]
        exp = [r for r in mine if r['PERMIT_STATUS_CODE'] == 'EXP']
        xend = {r['EXTERNAL_PERMIT_NMBR']: mdy(r['EXPIRATION_DATE']) for r in exp}
        assert all(e < AS_OF for e in xend.values())
        xb = collections.Counter({k: 0 for k in ('under_1', '1_to_2', '2_to_5', '5_to_10', 'over_10')})
        for e in xend.values():
            y = years(e)
            xb['under_1' if y < 1 else '1_to_2' if y < 2 else '2_to_5' if y < 5 else '5_to_10' if y < 10 else 'over_10'] += 1
        past = [(e, p) for d in (ends, xend) for p, e in d.items()]
        issuer = {r['EXTERNAL_PERMIT_NMBR']: r['AGENCY_TYPE_CODE'] for r in adc + exp}
        old = sorted(((e.isoformat(), p) for p, e in ends.items()))[:2]
        return {'individual': len(mine), 'by_status': counter(r['PERMIT_STATUS_CODE'] for r in mine), 'in_force': len(live), 'continued': len(adc),
                'continued_share_pct': round(100 * len(adc) / len(live) + 1e-9, 1) if live else None,
                'continued_by_years_past_end_date': dict(b), 'five_years_or_more': b['5_to_10'] + b['over_10'],
                'in_force_by_issuer_code': counter(r['AGENCY_TYPE_CODE'] for r in live), 'continued_by_issuer_code': counter(r['AGENCY_TYPE_CODE'] for r in adc),
                'continued_more_than_180_days_by_issuer_code': counter(r['AGENCY_TYPE_CODE'] for r in late),
                'continued_majors': sum(r['MAJOR_MINOR_STATUS_FLAG'] == 'M' for r in adc),
                'continued_at_tribal_facility_type': sum(fac[r['EXTERNAL_PERMIT_NMBR']][0] == 'TRB' for r in adc),
                'earliest_end_dates': [{'permit': p, 'end_date': e} for e, p in old],
                'effective_but_end_date_passed': sorted(r['EXTERNAL_PERMIT_NMBR'] for r in live if r['PERMIT_STATUS_CODE'] == 'EFF' and r['EXPIRATION_DATE'] and mdy(r['EXPIRATION_DATE']) < AS_OF),
                'in_force_with_facility_in_another_state': sum(fac[r['EXTERNAL_PERMIT_NMBR']][1] != r['EXTERNAL_PERMIT_NMBR'][:2] for r in live),
                'continued_permit_numbers_sha256': finger(ends),
                'marked_expired': {'permits': len(exp), 'by_issuer_code': counter(r['AGENCY_TYPE_CODE'] for r in exp), 'majors': sum(r['MAJOR_MINOR_STATUS_FLAG'] == 'M' for r in exp),
                                   'by_years_past_end_date': dict(xb), 'five_years_or_more': xb['5_to_10'] + xb['over_10'],
                                   'earliest_end_dates': [{'permit': p, 'end_date': e} for e, p in sorted((e.isoformat(), p) for p, e in xend.items())[:2]], 'permit_numbers_sha256': finger(xend)},
                'effective_continued_and_expired_by_issuer_code': counter(r['AGENCY_TYPE_CODE'] for r in live + exp),
                'continued_or_expired_more_than_180_days_by_issuer_code': counter(issuer[p] for e, p in past if (AS_OF - e).days > 180),
                'effective_continued_and_expired_by_number_series': counter(r['EXTERNAL_PERMIT_NMBR'][:4] for r in live + exp)}
    for j in JURISDICTIONS:
        J[j]['permits'] = permits(npd.get(j, []))
    other = {p: permits(v) for p, v in sorted(npd.items()) if p not in J}

    # drinking water systems
    S = {r['PWSID']: r for r in rows(D, 'SDWA_PUB_WATER_SYSTEMS')}
    ref = collections.defaultdict(dict)
    for r in rows(D, 'SDWA_REF_CODE_VALUES'):
        ref[r['VALUE_TYPE']][r['VALUE_CODE']] = r['VALUE_DESCRIPTION']
    ansi = {}
    for r in rows(D, 'SDWA_REF_ANSI_AREAS'):
        ansi.setdefault(r['ANSI_STATE_CODE'], r['STATE_CODE'])
    served, tribe = collections.defaultdict(set), collections.defaultdict(set)
    for r in rows(D, 'SDWA_GEOGRAPHIC_AREAS'):
        if r['STATE_SERVED']:
            served[r['PWSID']].add(r['STATE_SERVED'])
        if r['TRIBAL_CODE']:
            tribe[r['PWSID']].add(r['TRIBAL_CODE'])

    def states_in(code):
        if code in TRIBE_CODE_READ_BY_HAND:
            return set(TRIBE_CODE_READ_BY_HAND[code])
        words = ref['TRIBAL_CODE'].get(code, '').replace('West Virginia', 'WV#')
        return {a for n, a in STATES.items() if re.search(r'\b' + n + r'\b', words)} | ({'WV'} if 'WV#' in words else set())
    groups = {j: {'own_program': set(), 'epa_listed': set(), 'epa_tied': {}} for j in JURISDICTIONS}
    unplaced, odd = [], []
    for p, r in S.items():
        a = r['PRIMACY_AGENCY_CODE']
        if not a.isdigit():
            groups[a]['own_program'].add(p); continue
        listed = {s for s in served[p] if s in groups}
        for s in listed:
            groups[s]['epa_listed'].add(p)
        by_id = ansi.get(p[2:4]) if p[:2] == a else None
        named = set().union(*[states_in(c) for c in tribe[p]]) if tribe[p] else set()
        if len(named) > 1 and by_id in named:
            tie = {by_id: 'tribe code and ID number'}
        elif len(named) > 1:
            tie = {s: 'tribe code naming more than one state' for s in named}
        elif named:
            tie = {s: 'tribe code' for s in named}
        else:
            tie = {by_id: 'ID number only'} if by_id in groups else {}
        for s, why in tie.items():
            if s not in listed:
                groups[s]['epa_tied'][p] = why
        if not listed and not tie:
            unplaced.append(p)
        if listed and tie and not set(tie) & listed:
            odd.append(p)

    # health-based violations
    vp = os.path.join(D, 'SDWA_VIOLATIONS_ENFORCEMENT.csv')
    with open(vp, 'rb') as f:
        f.readline(); mark = f.readline().split(b',')[0] + b','
    size = os.path.getsize(vp)
    cut = [size * i // workers for i in range(workers + 1)]
    V, file_rows = {}, 0
    with multiprocessing.Pool(workers) as pool:
        for n, part in pool.imap(violations_part, [(vp, cut[i], cut[i + 1], mark) for i in range(workers)]):
            file_rows += n
            for k, x in part.items():
                if k in V:
                    assert V[k][:4] == x[:4]; V[k][4] |= x[4]
                else:
                    V[k] = x
    of = collections.defaultdict(list)
    for k in V:
        of[k[0]].append(k)
    PN = set()
    for r in rows(D, 'SDWA_PN_VIOLATION_ASSOC'):
        PN.add((r['PWSID'], r['RELATED_VIOLATION_ID']))

    # federal drinking water orders
    search = {r['PWSID']: r['REGISTRY_ID'] for r in rows(D, 'SDWA_SYSTEM_SEARCH')}
    sharing = collections.Counter(v for v in search.values() if v)
    facs = {search[p] for p, _ in V if search.get(p)}
    at = collections.defaultdict(set)
    for r in rows(D, 'CASE_FACILITIES'):
        if r['REGISTRY_ID'] in facs:
            at[r['REGISTRY_ID']].add(r['ACTIVITY_ID'])
    types, finals = collections.defaultdict(set), collections.defaultdict(set)
    for r in rows(D, 'CASE_ENFORCEMENT_TYPE'):
        types[r['ACTIVITY_ID']].add(r['ENF_TYPE_DESC'])
    for r in rows(D, 'CASE_MILESTONES'):
        if r['SUB_ACTIVITY_TYPE_DESC'] == 'Final Order Issued' and r['ACTUAL_DATE']:
            finals[r['ACTIVITY_ID']].add(mdy(r['ACTUAL_DATE']))
    case = {r['ACTIVITY_ID']: (r['CASE_NUMBER'], r['ACTIVITY_TYPE_DESC'], bool(r['ENF_SUMMARY_TEXT'].strip())) for r in rows(D, 'CASE_ENFORCEMENTS')}

    A_V, A_O, A_S = [], [], []

    def status_group(systems, status):
        ks = [k for p in systems for k in of[p] if V[k][0] == status]
        ps = {k[0] for k in ks}
        formal = [[mdy(d) for _, d, c in V[k][4] if c == 'Formal'] for k in ks]
        return ks, {'violations': len(ks), 'systems': len(ps), 'population_estimates_summed': sum(int(S[p]['POPULATION_SERVED_COUNT'] or 0) for p in ps),
                    'by_rule_code': counter(V[k][2] for k in ks), 'by_violation_code': counter(V[k][3] for k in ks),
                    'earliest_period_begin': min(mdy(V[k][1]) for k in ks).isoformat() if ks else None,
                    'with_any_linked_enforcement': sum(bool(V[k][4]) for k in ks), 'with_formal_enforcement': sum(bool(f) for f in formal),
                    'every_formal_action_dated_before_period_began': sum(bool(f) and max(f) < mdy(V[k][1]) for f, k in zip(formal, ks)),
                    'with_linked_public_notice_violation': sum(k in PN for k in ks), 'violation_ids_sha256': finger('|'.join(k) for k in ks)}

    def orders(systems, j, g):
        n = collections.Counter(); have, before, later, nums, shared, undated, no_words, judicial = set(), 0, 0, set(), set(), set(), set(), set()
        pairs = []
        for p in sorted(systems):
            begins = [mdy(V[k][1]) for k in of[p] if V[k][0] == 'Unaddressed']
            for c in sorted(at.get(search.get(p) or 'none', ())):
                num, kind, words = case[c]
                if not types[c] & ORDER_TYPES:
                    continue
                if len(finals[c]) != 1:
                    undated.add(num); continue
                d = next(iter(finals[c]))
                have.add(p); nums.add(num)
                if not words: no_words.add(num)
                if sharing[search[p]] > 1: shared.add(p)
                first = d < min(begins)
                before += first; later += not first
                pairs.append((p, num, d.isoformat(), 'before every listed violation began' if first else 'on or after the first listed violation began'))
                A_O.append((j, g, p, num, d.isoformat(), 'before' if first else 'on_or_after'))
        return {'systems_checked': len(systems), 'systems_with_an_order': len(have), 'distinct_orders': len(nums), 'system_and_order_pairs': len(pairs),
                'pairs_dated_before_every_listed_violation_began': before, 'pairs_dated_on_or_after_the_first_listed_violation_began': later,
                'orders_without_a_summary': len(no_words), 'systems_whose_facility_id_is_shared': len(shared), 'order_cases_without_one_final_date': len(undated),
                'pairs_sha256': finger('|'.join(x[:3]) for x in pairs)}

    def water(systems, j, g):
        act = {p for p in systems if S[p]['PWS_ACTIVITY_CODE'] == 'A'}
        by = counter(V[k][0] for p in act for k in of[p])
        un, U = status_group(act, 'Unaddressed'); ad, X = status_group(act, 'Addressed')
        for k in sorted(un): A_V.append((j, g, *k, 'Unaddressed', mdy(V[k][1]).isoformat(), V[k][2], V[k][3]))
        for k in sorted(ad): A_V.append((j, g, *k, 'Addressed', mdy(V[k][1]).isoformat(), V[k][2], V[k][3]))
        return {'systems': len(systems), 'active': len(act), 'active_by_type': counter(S[p]['PWS_TYPE_CODE'] for p in act), 'active_by_owner_type': counter(S[p]['OWNER_TYPE_CODE'] for p in act),
                'active_population_estimates_summed': sum(int(S[p]['POPULATION_SERVED_COUNT'] or 0) for p in act), 'active_health_based_by_status': by,
                'unaddressed': U, 'addressed': X, 'systems_in_both': len({k[0] for k in un} & {k[0] for k in ad}), 'federal_orders': orders({k[0] for k in un}, j, g)}
    for j in JURISDICTIONS:
        g = groups[j]
        for name in ('own_program', 'epa_listed'):
            J[j][name] = water(g[name], j, name)
        J[j]['epa_tied'] = water(set(g['epa_tied']), j, 'epa_tied')
        J[j]['epa_tied']['by_basis'] = counter(g['epa_tied'].values())
        J[j]['epa_tied']['active_by_basis'] = counter(w for p, w in g['epa_tied'].items() if S[p]['PWS_ACTIVITY_CODE'] == 'A')
        J[j]['epa_tied']['state_served_blank'] = sum(not served[p] for p in g['epa_tied'])
        A_S += [(j, 'epa_listed', p, S[p]['PWS_ACTIVITY_CODE'], 'state served') for p in sorted(g['epa_listed'])] + [(j, 'epa_tied', p, S[p]['PWS_ACTIVITY_CODE'], w) for p, w in sorted(g['epa_tied'].items())]

    regional = {p for p, r in S.items() if r['PRIMACY_AGENCY_CODE'].isdigit()}
    active = {p for p, r in S.items() if r['PWS_ACTIVITY_CODE'] == 'A'}
    un_all = {k for k, x in V.items() if x[0] == 'Unaddressed' and k[0] in active}
    twice = collections.Counter(p for j in JURISDICTIONS for p in groups[j]['epa_listed'] | set(groups[j]['epa_tied']))
    US = {'permits': permits([r for v in npd.values() for r in v]), 'permits_outside_the_57': other,
          'systems': len(S), 'active_systems': len(active), 'violation_file_rows': file_rows, 'health_based_violations': len(V),
          'health_based_by_status_active_systems': counter(x[0] for k, x in V.items() if k[0] in active),
          'unaddressed_active': {'violations': len(un_all), 'systems': len({k[0] for k in un_all}), 'with_formal_enforcement': sum(any(c == 'Formal' for _, _, c in V[k][4]) for k in un_all)},
          'epa_run_systems': len(regional), 'epa_run_active': len(regional & active), 'epa_run_active_no_state_listed': sum(not served[p] for p in regional & active),
          'epa_run_not_placed': sorted(unplaced), 'epa_run_shown_in_more_than_one_jurisdiction': sorted(p for p, n in twice.items() if n > 1),
          'epa_run_listed_in_one_state_and_tied_to_another': sorted(odd)}
    H = {n: {'bytes': os.path.getsize(os.path.join(D, n))} for n in sorted(os.listdir(D)) if n.endswith('.csv')}
    json.dump({'permits_as_of': AS_OF.isoformat(), 'input_bytes': H, 'jurisdictions': J, 'national': US}, open(OUT, 'w'), indent=1, sort_keys=True)
    for name, head, data in (('US_EPA_WATER_annex_violations_v0.1.tsv', 'jurisdiction group PWSID VIOLATION_ID status period_begin RULE_CODE VIOLATION_CODE', A_V),
                             ('US_EPA_WATER_annex_orders_v0.1.tsv', 'jurisdiction group PWSID case_number final_order_date dated_against_first_listed_violation', A_O),
                             ('US_EPA_WATER_annex_epa_run_systems_v0.1.tsv', 'jurisdiction group PWSID PWS_ACTIVITY_CODE tied_by', A_S)):
        with open(os.path.join(ANNEX, name), 'w') as f:
            f.write(head.replace(' ', '\t') + '\n' + ''.join('\t'.join(x) + '\n' for x in data))
    print('wrote', OUT, len(A_V), len(A_O), len(A_S))


if __name__ == '__main__':
    main()
