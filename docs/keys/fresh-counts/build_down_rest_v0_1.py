#!/usr/bin/env python3
"""Down run for key v0.3's added measures, with SQL from the rule to the rows. Writes one row per thing counted.
Usage: build_down_rest_v0_1.py <nov csv folder> <pbj csv in UTF-8> <owners csv> <enrollments csv> <cost report folder> <tag list text> <out folder>"""
import duckdb, sys, json, re
N, PBJ, OWN, ENR, HC, TAGS, OUT = sys.argv[1:8]; q = duckdb.connect()
def load(t, p, head=True): q.sql(f"create table {t} as select row_number() over () + {1 if head else 0} src_row, * from read_csv('{p}', all_varchar=true, header={str(head).lower()}, parallel=false)")
for t, p in (('h0', f'{N}/NH_ProviderInfo_Nov2026.csv'), ('cit', f'{N}/NH_HealthCitations_Nov2026.csv'), ('dates', f'{N}/NH_SurveyDates_Nov2026.csv'), ('o', OWN), ('e', ENR), ('p', PBJ)): load(t, p)
load('al', f'{HC}/SNF10_2024_alpha.csv', False); load('rp', f'{HC}/SNF10_2024_rpt.csv', False)
I = '"CMS Certification Number (CCN)"'
q.sql(f'create view h as select {I} ccn, * from h0')
RT, CM = '"Reported Total Nurse Staffing Hours per Resident per Day"', '"Case-Mix Total Nurse Staffing Hours per Resident per Day"'
q.sql(f"""create view sv as select {I} ccn, "Survey Date" d, src_row, row_number() over (partition by {I} order by "Survey Date" desc) k from dates where "Type of Survey"='Health Standard'""")
H = '+'.join(f'{c}::decimal(12,2)' for c in 'Hrs_RNDON Hrs_RNadmin Hrs_RN Hrs_LPNadmin Hrs_LPN Hrs_CNA Hrs_NAtrn Hrs_MedAide'.split()); RN = '+'.join(H.split('+')[:3])
q.sql(f"create view d as select PROVNUM ccn, strptime(WorkDate,'%Y%m%d')::date dt, MDScensus::int n, {RN} rn, {H} tot, src_row, PROVNAME pn, CITY pc, STATE ps from p where MDScensus::int>0")
S = lambda p: p.split('/')[-1]; P_ = 'NH_ProviderInfo_Nov2026.csv'; PB = 'PBJ_dailynursestaffing_CY2026Q2.csv'; OF = 'SNF_All_Owners_2026.11.12.csv'; CR = 'SNF10FY2024.ZIP/SNF10_2024_alpha.csv'
red = "','".join(sorted({'0' + x for x in re.findall(r'F(\d{3})\s+\*(?!\*)', open(TAGS).read())} | {'0684'}))
LL = "('LESSOR','LANDLORD','LEASE','REAL ESTATE','REAL ESTATE HOLDING','PROPERTY COMPANY','BUILDING LESSOR','BUILDING OWNER','BUILDING OWNER/LESSOR','BUILDING OWNER / LESSOR')"
nz = lambda s: f"trim(regexp_replace(upper(coalesce({s},'')),'[^A-Z0-9]+',' ','g'))"
q.sql(f"""create table part2 as select r.column02 ccn, a.column0 rpt, a.column2 ln, r.column05 b, r.column06 e, max(a.column4) filter (a.column3='00600') biz, max(a.column4) filter (a.column3='00400') org, max(a.column4) filter (a.column3='00200') holder, max(a.src_row) filter (a.column3='00600') src_row
 from al a join rp r on a.column0=r.column00 where a.column1='A810002' group by all having biz is not null""")
q.sql(f"""create table own as select left(e.CCN,6) ccn, o.*, coalesce("ORGANIZATION NAME - OWNER", concat_ws(' ',"FIRST NAME - OWNER","MIDDLE NAME - OWNER","LAST NAME - OWNER")) owner_name, {nz('"ORGANIZATION NAME - OWNER"')} n1, {nz('concat_ws(\' \',"FIRST NAME - OWNER","LAST NAME - OWNER")')} n2, {nz('concat_ws(\' \',"FIRST NAME - OWNER","MIDDLE NAME - OWNER","LAST NAME - OWNER")')} n3 from o join e using ("ENROLLMENT ID")""")
ll = "'type of business: '||biz||' | related organization: '||coalesce(org,'(blank)')||' | interest held by: '||coalesce(holder,'(blank)')"
own = lambda f: f"'owner: '||owner_name||' | role: '||\"ROLE TEXT - OWNER\"||' | {f}: '||coalesce(\"{f}\",'(blank)')"
R = {
 'R008': ('NH_SurveyDates_Nov2026.csv', f"select a.ccn, b.d||' to '||a.d ev, (a.d::date-b.d::date)||' days between full inspections' why, 'Survey Date: '||b.d||' | Survey Date: '||a.d txt, a.src_row r from sv a join sv b using (ccn) join h using (ccn) where a.k=1 and b.k=2 and b.d>='2022-01-01' and h.State in (select State from (select h.State, avg(a.d::date-b.d::date) m from sv a join sv b using (ccn) join h using (ccn) where a.k=1 and b.k=2 and b.d>='2022-01-01' group by 1) where m>365.25)"),
 'R009': (PB, "select ccn, dt::varchar ev, rn||' registered nurse hours for '||n||' residents'||case when dayofweek(dt) in (0,6) then ', a weekend day' else '' end why, 'WorkDate: '||strftime(dt,'%Y%m%d')||' | MDScensus: '||n||' | RN hours, three columns added: '||rn txt, src_row r from d where rn<8"),
 'R010': ('NH_HealthCitations_Nov2026.csv', f"""select {I} ccn, c."Survey Date" ev, 'Standard inspection '||sv.k||' of the last three, tag '||"Deficiency Prefix"||"Deficiency Tag Number"||' at level '||"Scope Severity Code" why, "Deficiency Description"||' | Scope Severity Code: '||"Scope Severity Code"||' | Deficiency Corrected: '||"Deficiency Corrected" txt, c.src_row r
   from cit c join sv on sv.ccn=c.{I} and sv.d=c."Survey Date" and sv.k<=3 where "Standard Deficiency"='Y' and "Deficiency Tag Number" in ('{red}') and "Scope Severity Code" in ('F','H','I','J','K','L') qualify count(distinct sv.k) over (partition by c.{I})=3"""),
 'R014': (OF, f"""select own.ccn, owner_name||' #'||own.src_row ev, 'Has operational or managerial control and is not marked nonprofit' why, 'Ownership Type: '||h."Ownership Type"||' | '||{own('NON PROFIT - OWNER')} txt, own.src_row r from own join h using (ccn) where h."Ownership Type" like 'Non profit%' and "ROLE CODE - OWNER"='43' and "TYPE - OWNER"='O' and coalesce("NON PROFIT - OWNER",'')<>'Y'"""),
 'R015': (P_, f"select ccn, '' ev, 'Reported '||{RT}||', Medicare''s figure for those residents '||{CM} why, 'Reported Total Nurse Staffing Hours per Resident per Day: '||{RT}||' | Case-Mix Total Nurse Staffing Hours per Resident per Day: '||{CM} txt, src_row r from h where try_cast({RT} as decimal(12,5))<try_cast({CM} as decimal(12,5))"),
 'R016': (PB, "select ccn, 'April to June 2026' ev, 'Weekend '||round(wh/wn,2)||' nurse hours for each resident, other days '||round(dh/dn,2) why, 'Weekend: '||wh||' hours over '||wn||' resident-days | Other days: '||dh||' hours over '||dn||' resident-days' txt, r from (select ccn, sum(tot) filter (dayofweek(dt) in (0,6)) wh, sum(n) filter (dayofweek(dt) in (0,6)) wn, sum(tot) filter (dayofweek(dt) not in (0,6)) dh, sum(n) filter (dayofweek(dt) not in (0,6)) dn, min(src_row) r from d group by 1) where wn>0 and dn>0 and wh*dn<dh*wn"),
 'R018a': (CR, f"select ccn, b||' to '||e||' #'||src_row ev, 'Landlord reported on the cost report: '||coalesce(org,holder,'(blank)') why, {ll} txt, src_row r from part2 where upper(trim(biz)) in {LL}"),
 'R018b': (CR, f"select distinct x.ccn, b||' to '||x.e||' #'||x.src_row ev, 'The same name is on the landlord line and in Medicare''s owner list: '||w.owner_name why, {ll}||' | owner list: '||w.owner_name txt, x.src_row r from part2 x join own w on w.ccn=x.ccn and ({nz('org')} in (w.n1,w.n2,w.n3) and {nz('org')}<>'' or {nz('holder')} in (w.n1,w.n2,w.n3) and {nz('holder')}<>'') where upper(trim(biz)) in {LL}"),
 'R018w': (CR, f"select ccn, b||' to '||e||' #'||src_row ev, 'Related company with a property or lease word: '||coalesce(org,holder,'(blank)') why, {ll} txt, src_row r from part2 where regexp_matches(upper(biz),'REAL ?EST|REALTY|LANDLORD|LESSOR|LEASE|PROPERT|RENT|BUILDING')"),
 'R019a': (OF, f"select ccn, owner_name||' #'||src_row ev, 'Owner marked private equity: '||owner_name why, {own('PRIVATE EQUITY COMPANY - OWNER')} txt, src_row r from own where \"PRIVATE EQUITY COMPANY - OWNER\"='Y'"),
 'R019b': (OF, f"select ccn, owner_name||' #'||src_row ev, 'Owner marked real estate investment trust: '||owner_name why, {own('REIT - OWNER')} txt, src_row r from own where \"REIT - OWNER\"='Y'")}
q.sql("create table who as select ccn, State st, \"Provider Name\" nm, \"Provider Address\" ad, \"City/Town\" ct, \"ZIP Code\" zip from h union all select ccn, any_value(ps), any_value(pn), '', any_value(pc), '' from d where ccn not in (select ccn from h) group by 1")
res = {}
for m, (f, s) in R.items():
    q.sql(f"create table m_{m} as select '{m}' measure, {2024 if m.startswith('R018') else 2026} as year, w.st state, 'cms_ccn' number_type, w.ccn number, w.nm \"name\", w.ad address, w.ct city, w.zip zip, ev event, min(why) reason, min(txt) source_text, '{f}' source_file, min(r) source_row from ({s}) t join who w using (ccn){' where w.ad<>' + chr(39)*2 if m[:4] in ('R018', 'R019') else ''} group by all")
    res[m] = [x[0] for x in q.sql(f"select distinct {'state' if m == 'R008' else 'number'} from m_{m} order by 1").fetchall()]
q.sql(f"copy (select * from ({' union all '.join(f'select * from m_{m}' for m in R)}) order by measure, state, \"name\", event) to '{OUT}/items_rest.csv' (header)")
res['R009_days'] = list(q.sql("select count(*), count(*) filter (rn=0), count(*) filter (dayofweek(dt) in (0,6)) from d where rn<8").fetchall()[0])
json.dump(res, open(f'{OUT}/down_rest.json', 'w')); print({m: (len(res[m]), q.sql(f'select count(*) from m_{m}').fetchall()[0][0]) for m in R}, res['R009_days'])
