#!/usr/bin/env python3
"""Second count for the every-state EPA water answer key: SQL (DuckDB) over the same national CSV files.

Run:  python3 -I epa_water_us_second_count_v1.py <dir with EPA's CSV files> <permits_as_of> <key.json or first_count.json> <annex_dir> [results.json]

Written separately from epa_water_us_recount_v1.py and imports nothing from it. It works the numbers out again and
compares each one with the key (or with the first count); the lists are compared row by row with the annex files. Exit code 1 on any difference.
"""
import collections, json, os, sys
import duckdb

D, ASOF, FIRST, ANNEX = sys.argv[1:5]
db = duckdb.connect()
q = lambda s: db.execute(s).fetchall()
T = lambda n: f"read_csv('{os.path.join(D, n)}.csv', all_varchar=true, header=true, quote='\"', escape='\"', max_line_size=20000000)"
day = lambda c: f"strptime({c}, '%m/%d/%Y')::date"
first = json.load(open(FIRST)); FJ, FN = first['jurisdictions'], first['national']
if 'key_id' in first:
    FJ = {j: x['expected'] for j, x in FJ.items()}
bad, good = [], 0


def same(name, mine, theirs):
    global good
    if mine == theirs:
        good += 1
    else:
        bad.append((name, mine, theirs))


# ------------------------------------------------------------------ permits
q(f"""create table p as select EXTERNAL_PERMIT_NMBR n, left(EXTERNAL_PERMIT_NMBR, 2) j, PERMIT_STATUS_CODE s, AGENCY_TYPE_CODE a, MAJOR_MINOR_STATUS_FLAG m, {day('EXPIRATION_DATE')} e
      from {T('ICIS_PERMITS')} where PERMIT_TYPE_CODE = 'NPD' and VERSION_NMBR = '0'""")
q(f"create table f as select NPDES_ID n, any_value(FACILITY_TYPE_CODE) t, any_value(STATE_CODE) st from {T('ICIS_FACILITIES')} group by 1")
q("alter table p add column y integer"); q(f"update p set y = date_part('year', age(date '{ASOF}', e))")
agg = {r[0]: r[1:] for r in q(f"""select j, count(*), count(*) filter (s in ('EFF','ADC')), count(*) filter (s = 'ADC'), count(*) filter (s='ADC' and y < 1), count(*) filter (s='ADC' and y = 1),
       count(*) filter (s='ADC' and y between 2 and 4), count(*) filter (s='ADC' and y between 5 and 9), count(*) filter (s='ADC' and y >= 10), count(*) filter (s='ADC' and m='M'),
       count(*) filter (s='ADC' and t='TRB'), count(*) filter (s in ('EFF','ADC') and st <> j), min(e) filter (s='ADC') from p join f using (n) group by 1""")}


def split(sql):
    out = collections.defaultdict(dict)
    for j, k, c in q(sql):
        out[j][k] = c
    return out


st = split("select j, s, count(*) from p group by all")
li = split("select j, a, count(*) from p where s in ('EFF','ADC') group by all")
ci = split("select j, a, count(*) from p where s = 'ADC' group by all")
la = split(f"select j, a, count(*) from p where s = 'ADC' and date '{ASOF}' - e > 180 group by all")
pe = collections.defaultdict(list)
for j, n in q(f"select j, n from p where s = 'EFF' and e < date '{ASOF}' order by n"):
    pe[j].append(n)
fp = dict(q("select j, sha256(string_agg(n, chr(10) order by n)) from p where s = 'ADC' group by 1"))
for j in FJ:
    x, a = FJ[j]['permits'], agg.get(j, (0,) * 11 + (None,))
    b = x['continued_by_years_past_end_date']
    same(j + ' permits', list(a[:11]), [x['individual'], x['in_force'], x['continued'], b['under_1'], b['1_to_2'], b['2_to_5'], b['5_to_10'], b['over_10'], x['continued_majors'], x['continued_at_tribal_facility_type'], x['in_force_with_facility_in_another_state']])
    same(j + ' permits five years', a[6] + a[7], x['five_years_or_more'])
    same(j + ' permits share', round(a[2] * 100 / a[1] + 1e-9, 1) if a[1] else None, x['continued_share_pct'])
    same(j + ' permits earliest', str(a[11]) if a[11] else None, x['earliest_end_dates'][0]['end_date'] if x['earliest_end_dates'] else None)
    for name, m, k in (('status', st, 'by_status'), ('in force issuer', li, 'in_force_by_issuer_code'), ('continued issuer', ci, 'continued_by_issuer_code'), ('180 days', la, 'continued_more_than_180_days_by_issuer_code')):
        same(f'{j} permits {name}', m.get(j, {}), x[k])
    same(j + ' permits past end but effective', pe.get(j, []), x['effective_but_end_date_passed'])
    if x['continued']:
        same(j + ' permits list', fp[j], x['continued_permit_numbers_sha256'])
ex = {r[0]: r[1:] for r in q(f"""select j, count(*), count(*) filter (m='M'), count(*) filter (y<1), count(*) filter (y=1), count(*) filter (y between 2 and 4), count(*) filter (y between 5 and 9), count(*) filter (y>=10),
       min(e)::varchar, sha256(string_agg(n, chr(10) order by n)) from p where s = 'EXP' group by 1""")}
xi = split("select j, a, count(*) from p where s = 'EXP' group by all"); un3 = split("select j, a, count(*) from p where s in ('EFF','ADC','EXP') group by all")
l3 = split(f"select j, a, count(*) from p where s in ('ADC','EXP') and date '{ASOF}' - e > 180 group by all"); ser = split("select j, left(n, 4), count(*) from p where s in ('EFF','ADC','EXP') group by all")
for j in FJ:
    x = FJ[j]['permits']; z, b, a = x['marked_expired'], x['marked_expired']['by_years_past_end_date'], ex.get(j, (0,) * 7 + (None, None))
    same(j + ' marked expired', list(a[:8]), [z['permits'], z['majors'], b['under_1'], b['1_to_2'], b['2_to_5'], b['5_to_10'], b['over_10'], z['earliest_end_dates'][0]['end_date'] if z['earliest_end_dates'] else None])
    same(j + ' marked expired five years', a[5] + a[6], z['five_years_or_more']); same(j + ' marked expired issuer', xi.get(j, {}), z['by_issuer_code'])
    if z['permits']:
        same(j + ' marked expired list', a[8], z['permit_numbers_sha256'])
    same(j + ' three statuses by issuer', un3.get(j, {}), x['effective_continued_and_expired_by_issuer_code'])
    same(j + ' past 180 days, both statuses', l3.get(j, {}), x['continued_or_expired_more_than_180_days_by_issuer_code'])
    same(j + ' number series', ser.get(j, {}), x['effective_continued_and_expired_by_number_series'])
same('US marked expired', q("select count(*) from p where s = 'EXP'")[0][0], FN['permits']['marked_expired']['permits'])
same('US permits', q("select count(*), count(*) filter (s in ('EFF','ADC')), count(*) filter (s='ADC') from p")[0], tuple(FN['permits'][k] for k in ('individual', 'in_force', 'continued')))

# ------------------------------------------------------------------ systems and where EPA's file places them
q(f"create table s as select PWSID, PRIMACY_AGENCY_CODE a, PWS_ACTIVITY_CODE = 'A' act, PWS_TYPE_CODE ty, OWNER_TYPE_CODE ow, coalesce(try_cast(POPULATION_SERVED_COUNT as bigint), 0) pop from {T('SDWA_PUB_WATER_SYSTEMS')}")
q(f"create table g as select distinct PWSID, STATE_SERVED ss, TRIBAL_CODE tc from {T('SDWA_GEOGRAPHIC_AREAS')}")
q(f"create table an as select distinct ANSI_STATE_CODE c, STATE_CODE st from {T('SDWA_REF_ANSI_AREAS')}")
q(f"create table words as select VALUE_CODE c, VALUE_DESCRIPTION w from {T('SDWA_REF_CODE_VALUES')} where VALUE_TYPE = 'TRIBAL_CODE'")
NAMES = dict(zip('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split(),
             'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming'.split('|')))
db.execute('create table nm (st varchar, nom varchar)'); db.executemany('insert into nm values (?, ?)', list(NAMES.items()))
q("create table tn as select c, st from words join nm on regexp_matches(w, '\\b' || nom || '\\b')")
# tribes whose own name holds another state's name: drop that state (EPA's words: Sac Tribe of the Mississippi in Iowa; Iowa Tribe of Oklahoma; Alabama-Coushatta of Texas; Iowa Tribe of Kansas and Nebraska; Sac Nation of Missouri in Kansas and Nebraska; Colorado River Tribes, Arizona and California)
q("delete from tn where (c, st) in (('490','MS'),('822','IA'),('830','AL'),('860','IA'),('863','MO'),('603','CO'))")
q("""create table reg as select s.PWSID, an.st idst from s left join an on an.c = substr(s.PWSID, 3, 2) and left(s.PWSID, 2) = s.a where s.a similar to '[0-9]{2}'""")
q("create table listed as select distinct reg.PWSID, g.ss j from reg join g using (PWSID) where g.ss is not null")
q("create table named as select distinct reg.PWSID, tn.st from reg join g using (PWSID) join tn on tn.c = g.tc")
q("""create table tied as
     with n as (select reg.PWSID, idst, (select count(*) from named where named.PWSID = reg.PWSID) k, exists (select 1 from named where named.PWSID = reg.PWSID and named.st = idst) agree from reg)
     select PWSID, idst j, 'ID number only' why from n where k = 0 and idst is not null
     union all select PWSID, idst, 'tribe code and ID number' from n where k > 1 and agree
     union all select n.PWSID, named.st, case when k = 1 then 'tribe code' else 'tribe code naming more than one state' end from n join named using (PWSID) where k = 1 or (k > 1 and not agree)""")
J = list(FJ)
q("delete from tied where (PWSID, j) in (select PWSID, j from listed)")
db.execute('create table js (j varchar)'); db.executemany('insert into js values (?)', [(j,) for j in J])
q("""create table m as select a j, 'own_program' grp, PWSID, 'own' why from s where a in (select j from js) union all select j, 'epa_listed', PWSID, 'state served' from listed where j in (select j from js)
     union all select j, 'epa_tied', PWSID, why from tied where j in (select j from js)""")

# ------------------------------------------------------------------ health-based violations
q(f"""create table v as select PWSID, VIOLATION_ID vid, any_value(VIOLATION_STATUS) st, any_value({day('COMPL_PER_BEGIN_DATE')}) b, any_value(RULE_CODE) rc, any_value(VIOLATION_CODE) vc,
      count(ENFORCEMENT_ID) > 0 linked, max(case when ENF_ACTION_CATEGORY = 'Formal' then {day('ENFORCEMENT_DATE')} end) lastformal
      from {T('SDWA_VIOLATIONS_ENFORCEMENT')} where IS_HEALTH_BASED_IND = 'Y' and VIOLATION_ID is not null group by 1, 2""")
q(f"create table pn as select distinct PWSID, RELATED_VIOLATION_ID vid from {T('SDWA_PN_VIOLATION_ASSOC')}")
q("create table mv as select m.j, m.grp, v.*, s.pop, (v.PWSID, v.vid) in (select (PWSID, vid) from pn) pnl from m join s using (PWSID) join v using (PWSID) where s.act")


def grouped(sql):
    out = collections.defaultdict(dict)
    for j, g, k, c in q(sql):
        out[j, g][k] = c
    return out


sysagg = {(r[0], r[1]): r[2:] for r in q("select j, grp, count(*), count(*) filter (act), coalesce(sum(pop) filter (act), 0) from m join s using (PWSID) group by all")}
ty = grouped("select j, grp, ty, count(*) from m join s using (PWSID) where act group by all"); ow = grouped("select j, grp, ow, count(*) from m join s using (PWSID) where act group by all")
hs = grouped("select j, grp, st, count(*) from mv group by all")
grpv = {(r[0], r[1], r[2]): r[3:] for r in q("""select j, grp, st, count(*), count(distinct PWSID), min(b)::varchar, count(*) filter (linked), count(*) filter (lastformal is not null), count(*) filter (lastformal < b), count(*) filter (pnl)
        from mv where st in ('Unaddressed','Addressed') group by all""")}
popv = {(r[0], r[1], r[2]): r[3] for r in q("select j, grp, st, sum(pop) from (select distinct j, grp, st, PWSID, pop from mv) group by all")}
rule = grouped("select j, grp || st, rc, count(*) from mv where st in ('Unaddressed','Addressed') group by all"); code = grouped("select j, grp || st, vc, count(*) from mv where st in ('Unaddressed','Addressed') group by all")

# ------------------------------------------------------------------ federal drinking water orders
q(f"""create table o as select c.ACTIVITY_ID id, any_value(c.CASE_NUMBER) num, bool_and(coalesce(trim(c.ENF_SUMMARY_TEXT), '') = '') nowords,
      (select count(distinct ACTUAL_DATE) from {T('CASE_MILESTONES')} k where k.ACTIVITY_ID = c.ACTIVITY_ID and k.SUB_ACTIVITY_TYPE_DESC = 'Final Order Issued') nd,
      (select min({day('ACTUAL_DATE')}) from {T('CASE_MILESTONES')} k where k.ACTIVITY_ID = c.ACTIVITY_ID and k.SUB_ACTIVITY_TYPE_DESC = 'Final Order Issued') d
      from {T('CASE_ENFORCEMENTS')} c where c.ACTIVITY_ID in (select ACTIVITY_ID from {T('CASE_ENFORCEMENT_TYPE')} where ENF_TYPE_CODE is not null and
      (ENF_TYPE_DESC like 'SDWA 1414G2 AO%(PWS)' or ENF_TYPE_DESC like 'SDWA 1414G3 AO%(PWS)' or ENF_TYPE_DESC = 'SDWA 1431 AO For Imm. Hazard')) group by 1""")
q(f"create table r as select PWSID, REGISTRY_ID rid, count(*) over (partition by REGISTRY_ID) sh from {T('SDWA_SYSTEM_SEARCH')} where REGISTRY_ID is not null")
q(f"create table cf as select distinct REGISTRY_ID rid, ACTIVITY_ID id from {T('CASE_FACILITIES')}")
q("""create table po as with u as (select j, grp, PWSID, min(b) b from mv where st = 'Unaddressed' group by all) select u.*, o.num, o.d, o.nd, o.nowords, r.sh from u join r using (PWSID) join cf using (rid) join o using (id)""")
oa = {(r[0], r[1]): r[2:] for r in q("""select j, grp, count(distinct PWSID) filter (nd = 1), count(distinct num) filter (nd = 1), count(*) filter (nd = 1), count(*) filter (nd = 1 and d < b), count(*) filter (nd = 1 and d >= b),
       count(distinct num) filter (nd = 1 and nowords), count(distinct PWSID) filter (nd = 1 and sh > 1), count(distinct num) filter (nd <> 1) from po group by all""")}

for j in J:
    for g in ('own_program', 'epa_listed', 'epa_tied'):
        x, n = FJ[j][g], f'{j} {g}'
        same(n + ' systems', tuple(sysagg.get((j, g), (0, 0, 0))), (x['systems'], x['active'], x['active_population_estimates_summed']))
        same(n + ' types', ty.get((j, g), {}), x['active_by_type']); same(n + ' owners', ow.get((j, g), {}), x['active_by_owner_type'])
        same(n + ' statuses', hs.get((j, g), {}), x['active_health_based_by_status'])
        for word in ('Unaddressed', 'Addressed'):
            y, z = x[word.lower()], grpv.get((j, g, word), (0, 0, None, 0, 0, 0, 0))
            same(f'{n} {word}', tuple(z), (y['violations'], y['systems'], y['earliest_period_begin'], y['with_any_linked_enforcement'], y['with_formal_enforcement'], y['every_formal_action_dated_before_period_began'], y['with_linked_public_notice_violation']))
            same(f'{n} {word} population', popv.get((j, g, word), 0), y['population_estimates_summed'])
            same(f'{n} {word} rules', rule.get((j, g + word), {}), y['by_rule_code']); same(f'{n} {word} codes', code.get((j, g + word), {}), y['by_violation_code'])
        w = x['federal_orders']
        same(n + ' orders', tuple(oa.get((j, g), (0,) * 8)), tuple(w[k] for k in ('systems_with_an_order', 'distinct_orders', 'system_and_order_pairs', 'pairs_dated_before_every_listed_violation_began', 'pairs_dated_on_or_after_the_first_listed_violation_began', 'orders_without_a_summary', 'systems_whose_facility_id_is_shared', 'order_cases_without_one_final_date')))
        same(n + ' systems checked for orders', x['unaddressed']['systems'], w['systems_checked'])
basis = split("select j, why, count(*) from m where grp = 'epa_tied' group by all"); basis_a = split("select j, why, count(*) from m join s using (PWSID) where grp = 'epa_tied' and act group by all")
for j in J:
    same(j + ' tied by', basis.get(j, {}), FJ[j]['epa_tied']['by_basis']); same(j + ' active tied by', basis_a.get(j, {}), FJ[j]['epa_tied']['active_by_basis'])

# ------------------------------------------------------------------ nation, and the parts against the whole
same('US systems', q("select count(*), count(*) filter (act) from s")[0], (FN['systems'], FN['active_systems']))
same('US statuses', dict(q("select st, count(*) from v join s using (PWSID) where act group by 1")), FN['health_based_by_status_active_systems'])
same('US health-based', q("select count(*) from v")[0][0], FN['health_based_violations'])
same('US violation rows', q(f"select count(*) from {T('SDWA_VIOLATIONS_ENFORCEMENT')}")[0][0], FN['violation_file_rows'])
same('US unaddressed', q("select count(*), count(distinct PWSID), count(lastformal) from v join s using (PWSID) where act and st = 'Unaddressed'")[0], (FN['unaddressed_active']['violations'], FN['unaddressed_active']['systems'], FN['unaddressed_active']['with_formal_enforcement']))
same('US EPA-run', q("select count(*), count(*) filter (act), count(*) filter (act and PWSID not in (select PWSID from g where ss is not null)) from s join reg using (PWSID)")[0], (FN['epa_run_systems'], FN['epa_run_active'], FN['epa_run_active_no_state_listed']))
same('US not placed', [r[0] for r in q("select PWSID from s where PWSID not in (select PWSID from m) order by 1")], FN['epa_run_not_placed'])
same('US none active among the not placed', q("select count(*) from s where act and PWSID not in (select PWSID from m)")[0][0], 0)
same('US shown twice', [r[0] for r in q("select PWSID from m group by 1 having count(*) > 1 order by 1")], FN['epa_run_shown_in_more_than_one_jurisdiction'])
same('every unaddressed violation is in some jurisdiction', q("select count(distinct (PWSID, vid)) from mv where st = 'Unaddressed'")[0][0], FN['unaddressed_active']['violations'])

# ------------------------------------------------------------------ the lists, row by row
A = lambda n: [tuple(x.rstrip('\n').split('\t')) for x in list(open(os.path.join(ANNEX, n)))[1:]]
same('list of violations', set(q("select j, grp, PWSID, vid, st, b::varchar, rc, vc from mv where st in ('Unaddressed','Addressed')")), set(A('US_EPA_WATER_annex_violations_v0.1.tsv')))
same('list of orders', set(q("select j, grp, PWSID, num, d::varchar, case when d < b then 'before' else 'on_or_after' end from po where nd = 1")), set(A('US_EPA_WATER_annex_orders_v0.1.tsv')))
same('list of EPA-run systems', {(a, b, c, e) for a, b, c, e in q("select j, grp, PWSID, why from m where grp <> 'own_program'")}, {(a, b, c, e) for a, b, c, _, e in A('US_EPA_WATER_annex_epa_run_systems_v0.1.tsv')})

for n, a, b in bad[:40]:
    print('DIFFERENT', n, '| second count:', str(a)[:200], '| key:', str(b)[:200])
print(f'{good} of {good + len(bad)} comparisons agree')
if len(sys.argv) > 5:
    json.dump({'agree': good, 'compared': good + len(bad), 'different': [b[0] for b in bad]}, open(sys.argv[5], 'w'), indent=1)
sys.exit(1 if bad else 0)
