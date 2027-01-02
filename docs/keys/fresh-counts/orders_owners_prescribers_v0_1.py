#!/usr/bin/env python3
"""Water orders, visits after a permit's end date, prescribers who own a cited place, and state mismatches. Each counted twice: plain
Python up from the rows, then SQL down from the rule. Usage: ... <epa> <med> <nh> <x> <hospital csv without narrative> <hospital key> <unaddressed csv> <out>"""
import csv, json, sys, os, duckdb
from collections import defaultdict, Counter
from datetime import date
E, M, N, X, H, HK, UN, O = sys.argv[1:9]; csv.field_size_limit(10**9)
def rows(p):
    for e in ('utf-8-sig', 'cp1252'):
        try: f = open(p, encoding=e, newline=''); [None for _ in f]; break
        except UnicodeDecodeError: pass
    return csv.DictReader(open(p, encoding=e, newline=''))
def dt(s):
    try: m, d, y = s.split('/'); return date(int(y), int(m), int(d))
    except ValueError: return None
q = duckdb.connect(); q.sql("set threads=4; set memory_limit='8GB'"); D = lambda c: f"try_strptime({c},'%m/%d/%Y')::date"
C = lambda p: f"read_csv('{p}', all_varchar=true, header=true)"
def cmp(m, up, sql):
    dn = {tuple(r) for r in q.sql(sql).fetchall()}; print('  ', m, 'up', len(up), 'down', len(dn), 'SAME' if dn == up else ('CONFLICT', sorted(up - dn)[:3], sorted(dn - up)[:3]))
os.makedirs(O + '/water', exist_ok=True); os.makedirs(O + '/prescribers', exist_ok=True)
# R040
T = {'SDWA 1414G2 AO For Compliance (PWS)', 'SDWA 1414G3 AO For Penalties (PWS)', 'SDWA 1431 AO For Imm. Hazard'}
first = {}
for r in csv.DictReader(open(UN)): first[r['number']] = min(first.get(r['number'], date(9999, 1, 1)), dt(r['began']))
reg = {r['PWSID']: r['REGISTRY_ID'] for r in rows(f'{E}/SDWA_SYSTEM_SEARCH.csv') if r['PWSID'] in first and r['REGISTRY_ID']}
at = defaultdict(set); fac = set(reg.values())
for r in rows(f'{E}/CASE_FACILITIES.csv'):
    if r['REGISTRY_ID'] in fac: at[r['REGISTRY_ID']].add((r['ACTIVITY_ID'], r['CASE_NUMBER']))
ok = {r['ACTIVITY_ID'] for r in rows(f'{E}/CASE_ENFORCEMENT_TYPE.csv') if r['ENF_TYPE_DESC'] in T}; fin = defaultdict(set)
for r in rows(f'{E}/CASE_MILESTONES.csv'):
    if r['SUB_ACTIVITY_TYPE_DESC'] == 'Final Order Issued' and r['ACTUAL_DATE']: fin[r['ACTIVITY_ID']].add(dt(r['ACTUAL_DATE']))
up = {(p, n, next(iter(fin[a])), 'before' if next(iter(fin[a])) < first[p] else 'on or after') for p, g in reg.items() for a, n in at[g] if a in ok and len(fin[a]) == 1}
q.sql(f"""create table u as select number, any_value(name) nm, any_value(state_program) sp, any_value(city) city, min({D('began')}) b, count(*) n from read_csv('{UN}', all_varchar=true, header=true) group by 1;
create table fo as select ACTIVITY_ID, min({D('ACTUAL_DATE')}) d from {C(E+'/CASE_MILESTONES.csv')} where SUB_ACTIVITY_TYPE_DESC='Final Order Issued' and ACTUAL_DATE is not null group by 1 having count(distinct ACTUAL_DATE)=1;
create table R040 as select distinct u.sp state_program, u.number, u.nm "name", u.city, u.b earliest_unaddressed_violation_began, u.n unaddressed_violations, f.CASE_NUMBER case_number, fo.d final_order_issued, case when fo.d<u.b then 'before' else 'on or after' end order_dated, (select string_agg(distinct ENF_TYPE_DESC,'; ') from {C(E+'/CASE_ENFORCEMENT_TYPE.csv')} t where t.ACTIVITY_ID=f.ACTIVITY_ID) order_type, trim(k.ENF_SUMMARY_TEXT) epa_summary_in_its_own_words, 'EPA case_downloads.zip, 2026-12-19' source_file
 from u join {C(E+'/SDWA_SYSTEM_SEARCH.csv')} s on s.PWSID=u.number join {C(E+'/CASE_FACILITIES.csv')} f on f.REGISTRY_ID=s.REGISTRY_ID join fo on fo.ACTIVITY_ID=f.ACTIVITY_ID left join {C(E+'/CASE_ENFORCEMENTS.csv')} k on k.ACTIVITY_ID=f.ACTIVITY_ID
 where f.ACTIVITY_ID in (select ACTIVITY_ID from {C(E+'/CASE_ENFORCEMENT_TYPE.csv')} where ENF_TYPE_DESC in ({','.join("'" + t + "'" for t in T)}))""")
print('R040 orders', len({x[1] for x in up}), 'pairs', len(up), Counter(x[3] for x in up), 'systems', len({x[0] for x in up})); cmp('R040', up, 'select number, case_number, final_order_issued, order_dated from R040')
q.sql(f"copy (select * from R040 order by 1,3) to '{O}/water/R040-federal-orders-at-systems-with-open-violations.csv' (header)")
# R046
P = {r['EXTERNAL_PERMIT_NMBR']: (r['PERMIT_STATUS_CODE'], dt(r['EXPIRATION_DATE'])) for r in rows(f'{E}/ICIS_PERMITS.csv') if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0' and r['PERMIT_STATUS_CODE'] in ('ADC', 'EXP')}
vis, act = set(), set()
for r in rows(f'{E}/NPDES_INSPECTIONS.csv'):
    p = P.get(r['NPDES_ID'])
    if p and p[1] and not r['COMP_MONITOR_TYPE_DESC'].strip().endswith('(IU)'):
        d = dt(r['ACTUAL_END_DATE'])
        if d and d > p[1]: vis.add(r['NPDES_ID'])
for r in rows(f'{E}/NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv'):
    p = P.get(r['NPDES_ID']); d = dt(r['SETTLEMENT_ENTERED_DATE'])
    if p and p[1] and d and d > p[1]: act.add(r['NPDES_ID'])
for s in ('ADC', 'EXP'):
    a = {k for k, v in P.items() if v[0] == s}; print('R046', s, len(a), 'visit', len(a & vis), 'action', len(a & act), 'both', len(a & vis & act), 'neither', len(a - vis - act))
q.sql(f"""create table R046 as with p as (select EXTERNAL_PERMIT_NMBR n, PERMIT_NAME nm, PERMIT_STATUS_CODE s, EXPIRATION_DATE x, {D('EXPIRATION_DATE')} e from {C(E+'/ICIS_PERMITS.csv')} where PERMIT_TYPE_CODE='NPD' and VERSION_NMBR='0' and PERMIT_STATUS_CODE in ('ADC','EXP')),
 v as (select n, max({D('ACTUAL_END_DATE')}) d from {C(E+'/NPDES_INSPECTIONS.csv')} i join p on p.n=i.NPDES_ID where {D('ACTUAL_END_DATE')}>p.e and (COMP_MONITOR_TYPE_DESC is null or not ends_with(trim(COMP_MONITOR_TYPE_DESC),'(IU)')) group by 1),
 a as (select n, max({D('SETTLEMENT_ENTERED_DATE')}) d, string_agg(distinct ENF_TYPE_DESC,'; ') t from {C(E+'/NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv')} i join p on p.n=i.NPDES_ID where {D('SETTLEMENT_ENTERED_DATE')}>p.e group by 1)
 select 'R046' measure, left(p.n,2) "state", p.n number, p.nm "name", p.s status, p.x end_date_printed, v.d latest_visit_after, a.d latest_formal_action_after, a.t action_in_epa_words from p left join v using (n) left join a using (n)""")
cmp('R046', {(k, k in vis, k in act) for k in P}, 'select number, latest_visit_after is not null, latest_formal_action_after is not null from R046')
q.sql(f"copy (select * from R046 order by 2,4) to '{O}/water/R046-what-happened-after-the-end-date.csv' (header)")
# R024
TG = set(json.load(open(HK))['drug_tags']); NT = {'0605', '0755', '0756', '0757', '0758', '0759', '0760', '0761'}
cited = {('nh', r['CMS Certification Number (CCN)']) for r in rows(f'{N}/NH_HealthCitations_Nov2026.csv') if r['Deficiency Tag Number'] in NT} | {('h', r['CCN']) for r in rows(H) if r['Deficiency Tag'] in TG}
enr = {r['ENROLLMENT ID']: (k, r['CCN'][:6]) for f, k in (('snf', 'nh'), ('hospital', 'h')) for r in rows(f'{M}/{f}_e.csv')}
st = {r['Prscrbr_NPI']: r['Prscrbr_State_Abrvtn'] for r in rows(f'{X}/partd.csv')}; pac = defaultdict(set)
for r in rows(f'{M}/ppef.csv'):
    if r['NPI'] in st: pac[r['PECOS_ASCT_CNTL_ID']].add(r['NPI'])
up = {(n, *enr[r['ENROLLMENT ID']], r['ROLE TEXT - OWNER']) for f in ('snf', 'hospital') for r in rows(f'{M}/{f}_o.csv') if r['ENROLLMENT ID'] in enr and enr[r['ENROLLMENT ID']] in cited for n in pac.get(r['ASSOCIATE ID - OWNER'], ())}
q.sql(f"""create table ct as select distinct 'nh' k, "CMS Certification Number (CCN)" c from {C(N+'/NH_HealthCitations_Nov2026.csv')} where "Deficiency Tag Number" in ('{"','".join(NT)}') union select distinct 'h', CCN from {C(H)} where "Deficiency Tag" in ('{"','".join(TG)}');
attach '{M}/m.db' as m (read_only); create table pd as select Prscrbr_NPI n, Prscrbr_State_Abrvtn s, concat_ws(' ',Prscrbr_First_Name,Prscrbr_Last_Org_Name) nm, Prscrbr_Type t, Tot_Clms c from {C(X+'/partd.csv')};
create table br as select distinct PECOS_ASCT_CNTL_ID a, NPI n from m.ppef semi join pd on pd.n=NPI;
create table R024 as select distinct 'R024' measure, pd.s prescriber_state, pd.n npi, pd.nm prescriber_name_in_drug_data, concat_ws(' ',o.f,o.l) name_in_owner_file, pd.t specialty, pd.c claims_2024, o.role role_in_medicare_words, o.since, o.k, left(o.ccn,6) ccn, o.org facility_legal_name, o.st facility_state
 from (select 'nh' k, e.CCN ccn, e."ENROLLMENT STATE" st, x."ORGANIZATION NAME" org, x."ASSOCIATE ID - OWNER" a, x."ROLE TEXT - OWNER" role, x."ASSOCIATION DATE - OWNER" since, x."FIRST NAME - OWNER" f, x."LAST NAME - OWNER" l from m.snf_o x join m.snf_e e using ("ENROLLMENT ID")
 union all select 'h', e.CCN, e."ENROLLMENT STATE", x."ORGANIZATION NAME", x."ASSOCIATE ID - OWNER", x."ROLE TEXT - OWNER", x."ASSOCIATION DATE - OWNER", x."FIRST NAME - OWNER", x."LAST NAME - OWNER" from m.hospital_o x join m.hospital_e e using ("ENROLLMENT ID")) o join br on br.a=o.a join pd on pd.n=br.n join ct on ct.k=o.k and ct.c=left(o.ccn,6)""")
cmp('R024', up, 'select distinct npi, k, ccn, role_in_medicare_words from R024')
print('R024 prescribers', len({x[0] for x in up}), 'roles', len(up), 'facilities', len({x[1:3] for x in up}), Counter(st[n] for n in {x[0] for x in up}).most_common(4))
for s in ('WA', 'NV'): z = [x for x in up if st[x[0]] == s]; print('   ', s, len({x[0] for x in z}), len(z), len({x[1:3] for x in z}), Counter(k for k, _ in {x[1:3] for x in z}))
q.sql(f"copy (select * from R024 order by 2,4,11) to '{O}/prescribers/R024-prescribers-who-own-or-run-a-cited-place.csv' (header)")
# R093
L = {(r['NPI'], r['STATE']) for r in rows(f'{X}/leie.csv') if r['NPI'] in st}; same = {n for n, s in L if s == st[n]}; df = {n for n, _ in L} - same; print('R093', len(df), 'of', len({n for n, _ in L}))
cmp('R093', {(n,) for n in df}, f"select l.NPI from {C(X+'/leie.csv')} l join pd on pd.n=l.NPI group by 1 having bool_and(l.STATE<>pd.s)")
q.sql(f"copy (select 'R093' measure, l.NPI npi, concat_ws(' ',FIRSTNAME,MIDNAME,LASTNAME) name_on_exclusion_list, l.CITY list_city, l.STATE list_state, EXCLTYPE exclusion_type, EXCLDATE exclusion_date, pd.nm name_in_drug_data, pd.s drug_data_state, pd.t specialty, pd.c claims_2024 from {C(X+'/leie.csv')} l join pd on pd.n=l.NPI where l.NPI in ({','.join(repr(n) for n in df)}) order by 5,3) to '{O}/prescribers/R093-excluded-in-one-state-on-file-in-another.csv' (header)")
