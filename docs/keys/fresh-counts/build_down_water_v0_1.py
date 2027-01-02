#!/usr/bin/env python3
"""Rule down, in SQL, sharing no code with the recount. Writes the named rows and the by-year tables.
Usage: ... <folder of EPA csv files> <out folder> <recount json>"""
import duckdb, json, sys, os
D, O, UP = sys.argv[1:4]; os.makedirs(O, exist_ok=True)
q = duckdb.connect(); q.sql("set threads=4; set memory_limit='9GB'; set preserve_insertion_order=false")
C = lambda f: f"read_csv('{D}/{f}.csv', all_varchar=true, header=true, quote='\"', escape='\"')"
T = lambda c: f"try_strptime({c}, '%m/%d/%Y')::date"
q.sql(f"""create table s as select * from {C('SDWA_PUB_WATER_SYSTEMS')};
create table v as select PWSID, VIOLATION_ID, any_value(VIOLATION_STATUS) st, any_value(NON_COMPL_PER_BEGIN_DATE) b, any_value(NON_COMPL_PER_END_DATE) e, any_value(VIOLATION_CODE) vc, any_value(CONTAMINANT_CODE) cc, any_value(RULE_CODE) rc, string_agg(distinct ENF_ACTION_CATEGORY||' '||ENFORCEMENT_ACTION_TYPE_CODE||' '||ENFORCEMENT_DATE, '; ') acts from {C('SDWA_VIOLATIONS_ENFORCEMENT')} where IS_HEALTH_BASED_IND='Y' group by 1,2;
create table ref as select VALUE_TYPE, VALUE_CODE, VALUE_DESCRIPTION from {C('SDWA_REF_CODE_VALUES')};
create table sv as select PWSID, max({T('VISIT_DATE')}) d from {C('SDWA_SITE_VISITS')} where VISIT_REASON_CODE='SNSV' group by 1;
create table p as select * from {C('ICIS_PERMITS')} where PERMIT_TYPE_CODE='NPD' and VERSION_NMBR='0';
create table f as select NPDES_ID, any_value(FACILITY_NAME) n, any_value(LOCATION_ADDRESS) a, any_value(CITY) c, any_value(STATE_CODE) s, any_value(ZIP) z from {C('ICIS_FACILITIES')} group by 1;
create table i as select NPDES_ID, {T('ACTUAL_END_DATE')} d from {C('NPDES_INSPECTIONS')} where COMP_MONITOR_TYPE_DESC is null or not ends_with(trim(COMP_MONITOR_TYPE_DESC), '(IU)');""")
look = lambda typ, c: f"(select any_value(VALUE_DESCRIPTION) from ref where VALUE_TYPE='{typ}' and VALUE_CODE={c})"
sysc = 's.PRIMACY_AGENCY_CODE state_program, s.STATE_CODE "state", \'epa_water_system_id\' number_type, s.PWSID number, s.PWS_NAME "name", s.CITY_NAME city, s.POPULATION_SERVED_COUNT people_served'
res = {}
def viol(m, st):
    q.sql(f"""create table {m} as select '{m}' measure, right(v.b,4) as "year", {sysc}, v.VIOLATION_ID violation, v.b began, v.e ended, {look('VIOLATION_CODE','v.vc')} violation_in_epa_words, {look('CONTAMINANT_CODE','v.cc')} contaminant_in_epa_words, v.st epa_status, v.acts actions_epa_links, 'SDWA_VIOLATIONS_ENFORCEMENT.csv' source_file from v join s using (PWSID) where s.PWS_ACTIVITY_CODE='A' and v.st='{st}'""")
    res[m] = {f'{a}|{b}' for a, b in q.sql(f"select number, violation from {m}").fetchall()}
viol('R035', 'Unaddressed'); viol('R037', 'Addressed'); viol('R038', 'Archived')
q.sql(f"create table R036 as select 'R036' measure, {sysc}, s.PWS_ACTIVITY_CODE active, 'SDWA_PUB_WATER_SYSTEMS.csv' source_file from s where regexp_matches(s.PRIMACY_AGENCY_CODE,'^[0-9]+$')")
q.sql(f"create table R039 as select 'R039' measure, {sysc}, sv.d latest_full_survey_on_file, 'SDWA_SITE_VISITS.csv' source_file from s left join sv using (PWSID) where s.PWS_ACTIVITY_CODE='A' and s.PWS_TYPE_CODE='CWS' and not regexp_matches(s.PRIMACY_AGENCY_CODE,'^[0-9]+$') and (sv.d is null or sv.d<date '2021-06-30')")
pc = """left(p.EXTERNAL_PERMIT_NMBR,2) "state", 'npdes_permit' number_type, p.EXTERNAL_PERMIT_NMBR number, p.PERMIT_NAME "name", f.n facility_name, f.a address, f.c city, f.z zip, p.PERMIT_STATUS_CODE status, p.MAJOR_MINOR_STATUS_FLAG major, p.AGENCY_TYPE_CODE issuer, p.EFFECTIVE_DATE effective, p.EXPIRATION_DATE end_date_printed, 'ICIS_PERMITS.csv' source_file"""
for m, w in (('R041', "p.PERMIT_STATUS_CODE='ADC'"), ('R042', f"p.PERMIT_STATUS_CODE='ADC' and {T('p.EXPIRATION_DATE')}<=date '2021-12-20'"), ('R043', "p.PERMIT_STATUS_CODE='ADC' and p.AGENCY_TYPE_CODE like 'EP%'"), ('R044', "p.PERMIT_STATUS_CODE='EXP'"), ('R045_base', "p.PERMIT_STATUS_CODE in ('EFF','ADC') and p.MAJOR_MINOR_STATUS_FLAG='M'")):
    q.sql(f"create table {m} as select '{m[:4]}' measure, {pc}, (select max(d) from i where NPDES_ID=p.EXTERNAL_PERMIT_NMBR) latest_visit_on_file from p left join f on f.NPDES_ID=p.EXTERNAL_PERMIT_NMBR where {w}")
q.sql("create table R045 as select * from R045_base where latest_visit_on_file is null or latest_visit_on_file<date '2025-12-20'")
for m in ('R036', 'R039', 'R041', 'R042', 'R043', 'R044', 'R045', 'R045_base'): res[m] = {x[0] for x in q.sql(f'select number from {m}').fetchall()}
up = json.load(open(UP))
for m, x in res.items():
    u = set(up[m]); print(m, 'up', len(u), 'down', len(x), 'SAME' if u == x else ('CONFLICT', sorted(u-x)[:3], sorted(x-u)[:3]), 'rows', q.sql(f'select count(*) from {m}').fetchall()[0][0])
names = {'R035': 'violations-epa-marks-unaddressed', 'R036': 'systems-epa-runs-directly', 'R037': 'violations-epa-marks-addressed', 'R038': 'violations-epa-marks-archived', 'R039': 'town-systems-no-full-survey-in-five-years', 'R041': 'permits-past-their-end-date', 'R044': 'permits-marked-expired', 'R045': 'major-dischargers-no-visit-in-a-year'}
for m, t in names.items(): q.sql(f"copy (select * from {m} order by \"state\", \"name\", number) to '{O}/{m}-{t}.csv' (header)")
q.sql(f"""copy (select right(v.b,4) as year_it_began, count(*) health_based_violations, count(*) filter (st='Resolved') resolved, count(*) filter (st='Archived') archived, count(*) filter (st='Addressed') addressed, count(*) filter (st='Unaddressed') unaddressed from v join s using (PWSID) where s.PWS_ACTIVITY_CODE='A' group by 1 order by 1) to '{O}/drinking-water-by-year.csv' (header)""")
q.sql(f"""copy (select right(v.b,4) as year_it_began, s.PRIMACY_AGENCY_CODE state_program, count(*) health_based_violations, count(*) filter (st='Unaddressed') unaddressed from v join s using (PWSID) where s.PWS_ACTIVITY_CODE='A' group by 1,2 order by 2,1) to '{O}/drinking-water-by-year-and-state.csv' (header)""")
q.sql(f"""copy (select year(i.d) as year_of_visit, count(distinct number) major_permits_visited, (select count(*) from R045_base) majors_in_force_now from i join R045_base b on b.number=i.NPDES_ID where year(i.d) between 2000 and 2026 group by 1 order by 1) to '{O}/visits-to-major-dischargers-by-year.csv' (header)""")
q.sql(f"""copy (select right(end_date_printed,4) as year_the_permit_ended, count(*) still_running, count(*) filter (major='M') major from R041 group by 1 order by 1) to '{O}/continued-permits-by-end-year.csv' (header)""")
