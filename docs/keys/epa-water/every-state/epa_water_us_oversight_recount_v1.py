#!/usr/bin/env python3
"""First count for key v0.4: permit visits, formal enforcement under the permits, and complete sanitary surveys, all 57 places.

Run:  python3 -I epa_water_us_oversight_recount_v1.py <dir with EPA's CSV files> <permits_as_of YYYY-MM-DD> <annex_dir> <out.json>

Standard library only. Reads EPA's national files and two lists from key v0.2 (which water systems EPA runs in each place, and the
Unaddressed violations); both lists were counted twice for that key. Writes four new lists into the annex folder.
Never reads the clock. Rules, each a trap in the key if broken:
  * In force = Effective or Administratively Continued. Permits marked Expired are counted beside them, never added in.
  * A visit is one ACTIVITY_ID at one permit, dated by ACTUAL_END_DATE. Types ending "(IU)" are visits to industrial users that send
    waste to the permit holder; they are not visits to the permit holder.
  * A visit date that is blank or earlier than 1972-10-18 (the day the permit program became law) is not usable. Pennsylvania's file
    holds years such as 0020. The date is not corrected; the visit is counted as recorded without a usable date.
  * One formal action can name several permits, and EPA repeats its row for each permit and each type. It is counted once, and so is
    its penalty. Federal and state amounts are never added together. An action without a date is never called "since the end date".
  * A sanitary survey is a site visit with reason code SNSV (Sanitary Survey, Complete). Windows run back from 2026-06-30, the last
    day of fiscal 2026 third quarter. Five states' rows run past that day; those surveys count, and the file's own dates are kept.
  * The three groups of water systems are never added together.
"""
import collections, csv, datetime, hashlib, json, os, sys

csv.field_size_limit(1 << 30)
D, AS_OF, ANNEX, OUT = sys.argv[1], datetime.date.fromisoformat(sys.argv[2]), sys.argv[3], sys.argv[4]
QUARTER_END, PROGRAM_BEGAN = datetime.date(2026, 6, 30), datetime.date(1972, 10, 18)
PLACES = 'AK AL AR AS AZ CA CO CT DC DE FL GA GU HI IA ID IL IN KS KY LA MA MD ME MI MN MO MP MS MT NC ND NE NH NJ NM NN NV NY OH OK OR PA PR RI SC SD TN TX UT VA VI VT WA WI WV WY'.split()
GROUPS, KINDS = ('own_program', 'epa_listed', 'epa_tied'), ('CWS', 'NTNCWS', 'TNCWS')


def rows(name):
    with open(os.path.join(D, name + '.csv'), newline='', encoding='utf-8', errors='replace') as f:
        yield from csv.DictReader(f)


def mdy(s):
    return datetime.date(int(s[6:10]), int(s[0:2]), int(s[3:5])) if s else None


def back(d, n):
    return datetime.date(d.year - n, d.month, d.day)


def whole_years(e):
    return AS_OF.year - e.year - ((AS_OF.month, AS_OF.day) < (e.month, e.day))


def counter(it):
    return dict(sorted(collections.Counter(it).items()))


def finger(items):
    return hashlib.sha256('\n'.join(sorted(items)).encode()).hexdigest()


def cents(s):
    return round(float(s or 0) * 100)


def annex(name):
    with open(os.path.join(ANNEX, name)) as f:
        return list(csv.DictReader(f, delimiter='\t'))


# permits
PER = {}
for r in rows('ICIS_PERMITS'):
    if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0' and r['PERMIT_STATUS_CODE'] in ('EFF', 'ADC', 'EXP'):
        PER[r['EXTERNAL_PERMIT_NMBR']] = (r['PERMIT_STATUS_CODE'], r['AGENCY_TYPE_CODE'], r['MAJOR_MINOR_STATUS_FLAG'] == 'M', mdy(r['EXPIRATION_DATE']))

# visits: permit -> visit -> [date or None, types that are not industrial user visits, lead]
seen, iu_only = collections.defaultdict(dict), collections.defaultdict(dict)
for r in rows('NPDES_INSPECTIONS'):
    p = r['NPDES_ID']
    if p not in PER:
        continue
    d = mdy(r['ACTUAL_END_DATE'])
    assert d is None or d <= AS_OF
    d = d if d and d >= PROGRAM_BEGAN else None
    box = iu_only if r['COMP_MONITOR_TYPE_DESC'].endswith('(IU)') else seen
    assert box[p].setdefault(r['ACTIVITY_ID'], (d, r['STATE_EPA_FLAG'])) == (d, r['STATE_EPA_FLAG'])
latest = {p: max((d for d, _ in v.values() if d), default=None) for p, v in seen.items()}

# formal actions: one record per ACTIVITY_ID
ACT, on = {}, collections.defaultdict(set)
for r in rows('NPDES_FORMAL_ENFORCEMENT_ACTIONS'):
    if r['NPDES_ID'] not in PER:
        continue
    d, x = mdy(r['SETTLEMENT_ENTERED_DATE']), ACT.setdefault(r['ACTIVITY_ID'], {'date': mdy(r['SETTLEMENT_ENTERED_DATE']), 'agency': r['AGENCY'], 'fed': r['FED_PENALTY_ASSESSED_AMT'], 'state': r['STATE_LOCAL_PENALTY_AMT'], 'types': set(), 'rows': 0})
    assert (x['date'], x['agency'], x['fed'], x['state']) == (d, r['AGENCY'], r['FED_PENALTY_ASSESSED_AMT'], r['STATE_LOCAL_PENALTY_AMT']) and (d is None or d <= AS_OF)
    x['types'].add(r['ENF_TYPE_DESC']); on[r['NPDES_ID']].add(r['ACTIVITY_ID'])


def window(ps):
    has = lambda p, n: bool(latest.get(p)) and latest[p] >= back(AS_OF, n)
    return {'permits': len(ps), 'visited_in_last_year': sum(has(p, 1) for p in ps), 'visited_in_last_2_years': sum(has(p, 2) for p in ps), 'visited_in_last_5_years': sum(has(p, 5) for p in ps),
            'no_visit_recorded': sum(p not in seen for p in ps), 'only_visits_without_a_usable_date': sum(p in seen and latest[p] is None for p in ps)}


def after(ps):
    """What EPA's file shows after the end date of permits past it."""
    end = {p: PER[p][3] for p in ps}
    visited = {p for p in ps if latest.get(p) and latest[p] > end[p]}
    acts = {p: sorted(a for a in on.get(p, ()) if ACT[a]['date'] and ACT[a]['date'] > end[p]) for p in ps}
    acted = {p for p in ps if acts[p]}
    neither = set(ps) - visited - acted
    return {'permits': len(ps), 'visited_since_end_date': len(visited), 'not_visited_since_end_date': len(ps) - len(visited),
            'not_visited_and_under_one_year_past': sum(p not in visited and whole_years(end[p]) < 1 for p in ps), 'not_visited_and_five_years_or_more_past': sum(p not in visited and whole_years(end[p]) >= 5 for p in ps),
            'visited_since_by_issuer_code': counter(PER[p][1] for p in visited), 'with_a_formal_action_since_end_date': len(acted), 'of_those_also_visited_since': len(acted & visited), 'with_neither': len(neither),
            'with_neither_but_an_action_without_a_date': sum(any(ACT[a]['date'] is None for a in on.get(p, ())) for p in neither),
            'formal_actions_since_end_date': len({a for p in ps for a in acts[p]}), 'permit_and_action_pairs_since_end_date': sum(len(acts[p]) for p in ps),
            'visited_since_permit_numbers_sha256': finger(visited), 'with_neither_permit_numbers_sha256': finger(neither)}


def permits(mine):
    live, exp = [p for p in mine if PER[p][0] != 'EXP'], [p for p in mine if PER[p][0] == 'EXP']
    major = [p for p in live if PER[p][2]]
    at = {a: seen[p][a] for p in live for a in seen.get(p, ())}
    acts = {a for p in live for a in on.get(p, ())}
    once = lambda f: sum(cents(ACT[a][f]) for a in acts) / 100
    return {'visits': {'distinct_visits': len(at), 'distinct_visits_with_industrial_user_visits': len(at.keys() | {a for p in live for a in iu_only.get(p, ())}), 'by_lead': counter(lead for _, lead in at.values()), 'visits_without_a_usable_date': sum(d is None for d, _ in at.values()),
                       'latest_visit': max((d for d, _ in at.values() if d), default=None) and max(d for d, _ in at.values() if d).isoformat(),
                       'permits_with_a_visit_recorded': sum(p in seen for p in live),
                       'majors': window(major), 'majors_by_issuer_code': {c: window([p for p in major if PER[p][1] == c]) for c in sorted({PER[p][1] for p in live})},
                       'not_majors': window([p for p in live if not PER[p][2]]), 'majors_marked_expired': window([p for p in exp if PER[p][2]]),
                       'majors_visited_in_last_year_if_industrial_user_visits_were_counted': sum(any(d and d >= back(AS_OF, 1) for d, _ in [*seen.get(p, {}).values(), *iu_only.get(p, {}).values()]) for p in major)},
            'after_the_end_date': {'continued': after([p for p in live if PER[p][0] == 'ADC']), 'marked_expired': after(exp)},
            'formal_actions': {'distinct_actions': len(acts), 'permits_with_an_action': sum(p in on for p in live), 'actions_without_a_date': sum(ACT[a]['date'] is None for a in acts),
                               'permits_with_an_action_in_last_5_years': sum(any(ACT[a]['date'] and ACT[a]['date'] >= back(AS_OF, 5) for a in on.get(p, ())) for p in live),
                               'by_agency': counter(ACT[a]['agency'] for a in acts), 'actions_naming_each_type': counter(t for a in acts for t in ACT[a]['types']), 'actions_naming_more_than_one_type': sum(len(ACT[a]['types']) > 1 for a in acts),
                               'federal_penalties_each_action_once': once('fed'), 'state_local_penalties_each_action_once': once('state')}}


# water systems and surveys
SYS = {r['PWSID']: (r['PRIMACY_AGENCY_CODE'], r['PWS_ACTIVITY_CODE'] == 'A', r['PWS_TYPE_CODE'], mdy(r['FIRST_REPORTED_DATE'])) for r in rows('SDWA_PUB_WATER_SYSTEMS')}
member = {(j, g): set() for j in PLACES for g in GROUPS}
for p, x in SYS.items():
    if x[1] and not x[0].isdigit():
        member[x[0], 'own_program'].add(p)
for r in annex('US_EPA_WATER_annex_epa_run_systems_v0.1.tsv'):
    if r['PWS_ACTIVITY_CODE'] == 'A':
        member[r['jurisdiction'], r['group']].add(r['PWSID'])
began = collections.defaultdict(list)
for r in annex('US_EPA_WATER_annex_violations_v0.1.tsv'):
    if r['status'] == 'Unaddressed':
        began[r['jurisdiction'], r['group'], r['PWSID']].append(datetime.date.fromisoformat(r['period_begin']))
last, undated, survey_rows, late_rows = {}, collections.Counter(), 0, 0
for r in rows('SDWA_SITE_VISITS'):
    assert r['SUBMISSIONYEARQUARTER'] == '2026Q3'
    if r['VISIT_REASON_CODE'] == 'SNSV':
        survey_rows += 1; d = mdy(r['VISIT_DATE'])
        if d is None:
            undated[r['PWSID']] += 1
        else:
            late_rows += d > QUARTER_END
            last[r['PWSID']] = max(d, last.get(r['PWSID'], d))


def surveys(ps):
    has = lambda p, n: p in last and last[p] >= back(QUARTER_END, n)
    return {'systems': len(ps), 'in_three_years': sum(has(p, 3) for p in ps), 'in_five_years': sum(has(p, 5) for p in ps), 'latest_is_older_than_five_years': sum(p in last and not has(p, 5) for p in ps),
            'none_recorded': sum(p not in last and not undated[p] for p in ps), 'only_surveys_without_a_date': sum(p not in last and undated[p] > 0 for p in ps)}


def water(j, g):
    ps = member[j, g]
    com = [p for p in ps if SYS[p][2] == 'CWS']
    bad = [k for k in began if k[:2] == (j, g)]
    return {**{k: surveys([p for p in ps if SYS[p][2] == k]) for k in KINDS}, 'latest_survey': max((last[p] for p in ps if p in last), default=None) and max(last[p] for p in ps if p in last).isoformat(),
            'systems_whose_latest_survey_is_dated_after_the_quarter': sum(p in last and last[p] > QUARTER_END for p in ps),
            'community_none_recorded_first_reported_in_three_years': sum(p not in last and not undated[p] and bool(SYS[p][3]) and SYS[p][3] >= back(QUARTER_END, 3) for p in com),
            'community_not_in_five_years_sha256': finger(p for p in com if p not in last or last[p] < back(QUARTER_END, 5)),
            'systems_with_an_unaddressed_violation': len(bad), 'of_those_surveyed_since_the_first_listed_violation_began': sum(k[2] in last and last[k[2]] > min(began[k]) for k in bad)}


J = {j: {**permits([p for p in PER if p[:2] == j]), 'sanitary_surveys': {g: water(j, g) for g in GROUPS}} for j in PLACES}
in57 = [p for p in PER if p[:2] in J]
shown = collections.defaultdict(set)
for p in in57:
    if PER[p][0] != 'EXP':
        for a in on.get(p, ()):
            shown[a].add(p[:2])
everyone = {p for p in SYS if SYS[p][1]}
US = {**permits(in57), 'permits_outside_the_57': sorted(p for p in PER if p[:2] not in J),
      'sanitary_surveys': {'all_active_systems': {k: surveys([p for p in everyone if SYS[p][2] == k]) for k in KINDS}, 'survey_rows': survey_rows, 'survey_rows_dated_after_the_quarter': late_rows, 'survey_rows_without_a_date': sum(undated.values()),
                           'community_if_the_quarter_were_read_as_a_calendar_quarter': [sum(p in last and last[p] >= datetime.date(2026 - n, 9, 30) for p in everyone if SYS[p][2] == 'CWS') for n in (3, 5)]},
      'actions_shown_in_more_than_one_place': sorted(a for a, where in shown.items() if len(where) > 1)}
json.dump({'permits_as_of': AS_OF.isoformat(), 'survey_window_end': QUARTER_END.isoformat(), 'jurisdictions': J, 'national': US}, open(OUT, 'w'), indent=1, sort_keys=True)

iso = lambda d: d.isoformat() if d else ''
major_rows = [(p[:2], p, PER[p][0], PER[p][1], iso(latest.get(p)) or ('no usable date' if p in seen else '')) for p in sorted(in57, key=lambda p: (p[:2], p)) if PER[p][2]]
act_rows = [(p[:2], p, PER[p][0], a, iso(ACT[a]['date']), '; '.join(sorted(ACT[a]['types'])), ACT[a]['agency'], ACT[a]['fed'], ACT[a]['state'])
            for p in sorted(in57) if PER[p][0] in ('ADC', 'EXP') for a in sorted(on.get(p, ()), key=lambda a: (iso(ACT[a]['date']), a)) if ACT[a]['date'] and ACT[a]['date'] > PER[p][3]]
old_rows = [(j, g, p, iso(last.get(p)) or ('no usable date' if undated[p] else '')) for j in PLACES for g in GROUPS for p in sorted(member[j, g]) if SYS[p][2] == 'CWS' and (p not in last or last[p] < back(QUARTER_END, 5))]
open_rows = [(*k, iso(last.get(k[2])), iso(min(v)), 'yes' if k[2] in last and last[k[2]] > min(v) else 'no') for k, v in sorted(began.items())]
for name, head, data in (('major_permit_visits', 'jurisdiction permit status issuer_code latest_visit', major_rows),
                         ('formal_actions_after_end_date', 'jurisdiction permit status ACTIVITY_ID action_date types agency federal_penalty state_local_penalty', act_rows),
                         ('community_systems_without_a_survey_in_five_years', 'jurisdiction group PWSID latest_survey', old_rows),
                         ('surveys_at_systems_with_an_unaddressed_violation', 'jurisdiction group PWSID latest_survey first_listed_violation_began surveyed_since', open_rows)):
    with open(os.path.join(ANNEX, f'US_EPA_WATER_annex_{name}_v0.4.tsv'), 'w') as f:
        f.write(head.replace(' ', '\t') + '\n' + ''.join('\t'.join(x) + '\n' for x in data))
    print(name, len(data))
print('wrote', OUT)
