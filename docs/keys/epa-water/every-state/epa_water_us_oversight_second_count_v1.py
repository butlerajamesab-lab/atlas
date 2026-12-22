#!/usr/bin/env python3
"""Second count for the key v0.4 additions (visits, formal actions, sanitary surveys): SQL (DuckDB) over the same national CSV files.

Run:  python3 -I epa_water_us_oversight_second_count_v1.py <dir with EPA's CSV files> <permits_as_of> <key.json or first_count.json> <annex_dir> [results.json]

Written separately from epa_water_us_oversight_recount_v1.py and imports nothing from it. It works every number out again and compares it
with the key (or the first count), then compares the four new lists row by row. Exit code 1 on any difference.
"""
import collections, json, os, sys
import duckdb

D, ASOF, FIRST, ANNEX = sys.argv[1:5]
db = duckdb.connect()
q = lambda s: db.execute(s).fetchall()
T = lambda n: f"read_csv('{os.path.join(D, n)}.csv', all_varchar=true, header=true, quote='\"', escape='\"', max_line_size=20000000)"
L = lambda n: f"read_csv('{os.path.join(ANNEX, 'US_EPA_WATER_annex_' + n)}.tsv', all_varchar=true, header=true, delim='\t', quote='')"
day = lambda c: f"strptime({c}, '%m/%d/%Y')::date"
first = json.load(open(FIRST)); FN = first['national']
FJ = {j: x['expected'] for j, x in first['jurisdictions'].items()} if 'key_id' in first else dict(first['jurisdictions'])
if 'key_id' in first:
    FN = FN['oversight']
FJ['US'] = FN
bad, good = [], 0


def same(name, mine, theirs):
    global good
    if mine == theirs:
        good += 1
    else:
        bad.append((name, mine, theirs))


db.execute('create table js (j varchar)'); db.executemany('insert into js values (?)', [(j,) for j in FJ if j != 'US'])
q(f"""create table p as select EXTERNAL_PERMIT_NMBR n, left(EXTERNAL_PERMIT_NMBR, 2) j, PERMIT_STATUS_CODE s, AGENCY_TYPE_CODE a, MAJOR_MINOR_STATUS_FLAG = 'M' m, {day('EXPIRATION_DATE')} e
      from {T('ICIS_PERMITS')} where PERMIT_TYPE_CODE = 'NPD' and VERSION_NMBR = '0' and PERMIT_STATUS_CODE in ('EFF', 'ADC', 'EXP')""")
same('permits outside the 57', [r[0] for r in q("select n from p where j not in (select j from js) order by 1")], FN['permits_outside_the_57'])
q("delete from p where j not in (select j from js)")
q(f"""create table i as select NPDES_ID n, ACTIVITY_ID v, any_value(STATE_EPA_FLAG) lead, max(case when {day('ACTUAL_END_DATE')} >= date '1972-10-18' then {day('ACTUAL_END_DATE')} end) d,
      bool_or(COMP_MONITOR_TYPE_DESC not like '%(IU)') own from {T('NPDES_INSPECTIONS')} where NPDES_ID in (select n from p) group by 1, 2""")
q(f"""create table f as select NPDES_ID n, ACTIVITY_ID v, any_value(AGENCY) ag, any_value({day('SETTLEMENT_ENTERED_DATE')}) d, coalesce(any_value(FED_PENALTY_ASSESSED_AMT), '') fed, coalesce(any_value(STATE_LOCAL_PENALTY_AMT), '') loc,
      list_sort(list(distinct ENF_TYPE_DESC)) ty from {T('NPDES_FORMAL_ENFORCEMENT_ACTIONS')} where NPDES_ID in (select n from p) group by 1, 2""")
q(f"""create table x as select p.*, date_part('year', age(date '{ASOF}', e)) y, exists (select 1 from i where i.n = p.n and own) seen, (select max(d) from i where i.n = p.n and own) last, (select max(d) from i where i.n = p.n) lastall,
      exists (select 1 from f where f.n = p.n) acted, exists (select 1 from f where f.n = p.n and d is null) blank, (select max(d) from f where f.n = p.n) lastact, (select count(*) from f where f.n = p.n and d > e) since from p""")
B = lambda k: f"last >= date '{ASOF}' - interval {k} year"
WIN = f"count(*), count(*) filter ({B(1)}), count(*) filter ({B(2)}), count(*) filter ({B(5)}), count(*) filter (not seen), count(*) filter (seen and last is null)"
WK = ('permits', 'visited_in_last_year', 'visited_in_last_2_years', 'visited_in_last_5_years', 'no_visit_recorded', 'only_visits_without_a_usable_date')


def both(sql):
    """Runs a query once per place and once for all places together; {} marks where the place goes."""
    return {r[0]: r[1:] for r in q(sql.replace('{j}', 'p.j')) + q(sql.replace('{j}', "'US'"))}


def split(sql):
    out = collections.defaultdict(dict)
    for j, k, *c in q(sql.replace('{j}', 'p.j')) + q(sql.replace('{j}', "'US'")):
        out[j][k] = c[0] if len(c) == 1 else tuple(c)
    return out


wins = {name: both(f"select {{j}}, {WIN} from x p where {w} group by 1") for name, w in (('majors', "m and s <> 'EXP'"), ('not_majors', "not m and s <> 'EXP'"), ('majors_marked_expired', "m and s = 'EXP'"))}
byc = split(f"select {{j}}, a, {WIN} from x p where m and s <> 'EXP' group by 1, 2")
codes = split("select {j}, a, count(*) from x p where s <> 'EXP' group by 1, 2")
iu = both(f"select {{j}}, count(*) from x p where m and s <> 'EXP' and lastall >= date '{ASOF}' - interval 1 year group by 1")
vis = both("""select {j}, count(distinct v) filter (own), count(distinct v), count(distinct v) filter (own and d is null), max(d) filter (own)::varchar, count(distinct n) filter (own) from i join p using (n) where s <> 'EXP' group by 1""")
lead = split("select {j}, lead, count(distinct v) from i join p using (n) where s <> 'EXP' and own group by 1, 2")
AF = {s: both(f"""select {{j}}, count(*), count(*) filter (last > e), count(*) filter (last is null or last <= e), count(*) filter ((last is null or last <= e) and y < 1), count(*) filter ((last is null or last <= e) and y >= 5),
      count(*) filter (since > 0), count(*) filter (since > 0 and last > e), count(*) filter (since = 0 and (last is null or last <= e)), count(*) filter (since = 0 and (last is null or last <= e) and blank), sum(since)::bigint,
      sha256(coalesce(string_agg(n, chr(10) order by n) filter (last > e), '')), sha256(coalesce(string_agg(n, chr(10) order by n) filter (since = 0 and (last is null or last <= e)), '')) from x p where s = '{s}' group by 1""") for s in ('ADC', 'EXP')}
afc = {s: split(f"select {{j}}, a, count(*) from x p where s = '{s}' and last > e group by 1, 2") for s in ('ADC', 'EXP')}
afa = {s: both(f"select {{j}}, count(distinct v) from f join p using (n) where s = '{s}' and d > e group by 1") for s in ('ADC', 'EXP')}
AK = ('permits', 'visited_since_end_date', 'not_visited_since_end_date', 'not_visited_and_under_one_year_past', 'not_visited_and_five_years_or_more_past', 'with_a_formal_action_since_end_date', 'of_those_also_visited_since', 'with_neither',
      'with_neither_but_an_action_without_a_date', 'permit_and_action_pairs_since_end_date', 'visited_since_permit_numbers_sha256', 'with_neither_permit_numbers_sha256')
EMPTY = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
act = both(f"select {{j}}, count(*) filter (acted), count(*) filter (lastact >= date '{ASOF}' - interval 5 year) from x p where s <> 'EXP' group by 1")
ones = both("""with o as (select distinct {j} j, v, ag, d, fed, loc, len(ty) k from f join p using (n) where s <> 'EXP') select j, count(*), count(*) filter (d is null), count(*) filter (k > 1),
      coalesce(sum(try_cast(fed as decimal(18,2))), 0)::double, coalesce(sum(try_cast(loc as decimal(18,2))), 0)::double from o group by 1""")
aby = split("select {j}, ag, count(distinct v) from f join p using (n) where s <> 'EXP' group by 1, 2")
aty = split("select {j}, t, count(distinct v) from (select n, v, unnest(ty) t from f) join p using (n) where s <> 'EXP' group by 1, 2")
for j, X in FJ.items():
    V, A = X['visits'], X['formal_actions']
    for name in wins:
        same(f'{j} {name}', wins[name].get(j, (0,) * 6), tuple(V[name][k] for k in WK))
    same(j + ' issuer codes in force', sorted(codes.get(j, {})), sorted(V['majors_by_issuer_code']))
    for c, y in V['majors_by_issuer_code'].items():
        same(f'{j} majors {c}', byc.get(j, {}).get(c, (0,) * 6), tuple(y[k] for k in WK))
    same(j + ' industrial user visits', iu.get(j, (0,))[0], V['majors_visited_in_last_year_if_industrial_user_visits_were_counted'])
    same(j + ' visits', vis.get(j, (0, 0, 0, None, 0)), tuple(V[k] for k in ('distinct_visits', 'distinct_visits_with_industrial_user_visits', 'visits_without_a_usable_date', 'latest_visit', 'permits_with_a_visit_recorded')))
    same(j + ' lead', lead.get(j, {}), V['by_lead'])
    for s, k in (('ADC', 'continued'), ('EXP', 'marked_expired')):
        y = X['after_the_end_date'][k]
        same(f'{j} after, {k}', AF[s].get(j, (0,) * 10 + (EMPTY, EMPTY)), tuple(y[c] for c in AK))
        same(f'{j} after, {k}, issuers', afc[s].get(j, {}), y['visited_since_by_issuer_code']); same(f'{j} after, {k}, actions', afa[s].get(j, (0,))[0], y['formal_actions_since_end_date'])
    same(j + ' permits with an action', act.get(j, (0, 0)), (A['permits_with_an_action'], A['permits_with_an_action_in_last_5_years']))
    same(j + ' actions', ones.get(j, (0, 0, 0, 0.0, 0.0)), tuple(A[k] for k in ('distinct_actions', 'actions_without_a_date', 'actions_naming_more_than_one_type', 'federal_penalties_each_action_once', 'state_local_penalties_each_action_once')))
    same(j + ' agencies', aby.get(j, {}), A['by_agency']); same(j + ' types', aty.get(j, {}), A['actions_naming_each_type'])
same('actions in more than one place', [r[0] for r in q("select v from f join p using (n) where s <> 'EXP' group by 1 having count(distinct j) > 1 order by 1")], FN['actions_shown_in_more_than_one_place'])

# surveys
q(f"create table s as select PWSID, PRIMACY_AGENCY_CODE a, PWS_TYPE_CODE ty, {day('FIRST_REPORTED_DATE')} fr from {T('SDWA_PUB_WATER_SYSTEMS')} where PWS_ACTIVITY_CODE = 'A'")
q(f"create table sv as select PWSID, max({day('VISIT_DATE')}) d, count(*) k, count(*) filter (VISIT_DATE is null) nodate, count(*) filter ({day('VISIT_DATE')} > date '2026-06-30') late from {T('SDWA_SITE_VISITS')} where VISIT_REASON_CODE = 'SNSV' group by 1")
q(f"""create table m as select a j, 'own_program' g, PWSID from s where a not similar to '[0-9]+' union all select jurisdiction, "group", PWSID from {L('epa_run_systems_v0.1')} where PWS_ACTIVITY_CODE = 'A'""")
q(f"""create table u as select jurisdiction j, "group" g, PWSID, min(period_begin::date) b from {L('violations_v0.1')} where status = 'Unaddressed' group by all""")
q("create table ms as select m.*, s.ty, s.fr, sv.d, sv.k from m join s using (PWSID) left join sv using (PWSID)")
SW = "count(*), count(*) filter (d >= date '2023-06-30'), count(*) filter (d >= date '2021-06-30'), count(*) filter (d < date '2021-06-30'), count(*) filter (k is null), count(*) filter (k > 0 and d is null)"
SK = ('systems', 'in_three_years', 'in_five_years', 'latest_is_older_than_five_years', 'none_recorded', 'only_surveys_without_a_date')
by = {(r[0], r[1], r[2]): r[3:] for r in q(f"select j, g, ty, {SW} from ms group by all")}
more = {(r[0], r[1]): r[2:] for r in q("""select j, g, max(d)::varchar, count(*) filter (d > date '2026-06-30'), count(*) filter (ty = 'CWS' and k is null and fr >= date '2023-06-30'),
        sha256(coalesce(string_agg(PWSID, chr(10) order by PWSID) filter (ty = 'CWS' and (d is null or d < date '2021-06-30')), '')) from ms group by all""")}
opened = {(r[0], r[1]): r[2:] for r in q("select u.j, u.g, count(*), count(*) filter (sv.d > u.b) from u left join sv using (PWSID) group by all")}
for j in FJ:
    if j != 'US':
        for g, y in FJ[j]['sanitary_surveys'].items():
            for t in ('CWS', 'NTNCWS', 'TNCWS'):
                same(f'{j} {g} {t} surveys', by.get((j, g, t), (0,) * 6), tuple(y[t][k] for k in SK))
            same(f'{j} {g} surveys, more', more.get((j, g), (None, 0, 0, EMPTY)), tuple(y[k] for k in ('latest_survey', 'systems_whose_latest_survey_is_dated_after_the_quarter', 'community_none_recorded_first_reported_in_three_years', 'community_not_in_five_years_sha256')))
            same(f'{j} {g} surveys at open violations', opened.get((j, g), (0, 0)), (y['systems_with_an_unaddressed_violation'], y['of_those_surveyed_since_the_first_listed_violation_began']))
N = FN['sanitary_surveys']
for r in q(f"select ty, {SW} from s left join sv using (PWSID) group by 1"):
    same(f'US {r[0]} surveys', r[1:], tuple(N['all_active_systems'][r[0]][k] for k in SK))
same('US survey rows', q("select sum(k)::bigint, sum(late)::bigint, sum(nodate)::bigint from sv")[0], (N['survey_rows'], N['survey_rows_dated_after_the_quarter'], N['survey_rows_without_a_date']))
same('US calendar quarter trap', list(q("select count(*) filter (d >= date '2023-09-30'), count(*) filter (d >= date '2021-09-30') from s join sv using (PWSID) where ty = 'CWS'")[0]), N['community_if_the_quarter_were_read_as_a_calendar_quarter'])

# the lists, row by row
A = lambda n: [tuple(x.rstrip('\n').split('\t')) for x in list(open(os.path.join(ANNEX, f'US_EPA_WATER_annex_{n}_v0.4.tsv')))[1:]]
for n, sql in (('major_permit_visits', "select j, n, s, a, case when last is not null then last::varchar when seen then 'no usable date' else '' end from x where m"),
               ('formal_actions_after_end_date', "select j, n, s, v, d::varchar, array_to_string(ty, '; '), ag, fed, loc from f join p using (n) where s <> 'EFF' and d > e"),
               ('community_systems_without_a_survey_in_five_years', "select j, g, PWSID, case when d is not null then d::varchar when k > 0 then 'no usable date' else '' end from ms where ty = 'CWS' and (d is null or d < date '2021-06-30')"),
               ('surveys_at_systems_with_an_unaddressed_violation', "select u.j, u.g, PWSID, coalesce(sv.d::varchar, ''), b::varchar, case when sv.d > b then 'yes' else 'no' end from u left join sv using (PWSID)")):
    mine, theirs = sorted(q(sql)), sorted(A(n))
    same('list ' + n, (len(mine), [r for r in mine if r not in set(theirs)][:3]), (len(theirs), []))
    same('list ' + n + ', every row', mine, theirs)

for n, a, b in bad[:40]:
    print('DIFFERENT', n, '| second count:', str(a)[:300], '| key:', str(b)[:300])
print(f'{good} of {good + len(bad)} comparisons agree')
if len(sys.argv) > 5:
    json.dump({'agree': good, 'compared': good + len(bad), 'different': [b[0] for b in bad]}, open(sys.argv[5], 'w'), indent=1)
sys.exit(1 if bad else 0)
