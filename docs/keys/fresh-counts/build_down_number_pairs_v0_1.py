#!/usr/bin/env python3
"""Down run: each lane's rule as SQL over the raw files, then one line per shared number with both sources' printed names.
Usage: build_down_number_pairs_v0_1.py <medicare folder with m.db> <x folder> <housing inputs> <audits folder> <old counts json> <work folder> <out folder> <out json>"""
import duckdb, sys, json, os, hashlib, zipfile, subprocess, glob
M, X, I, A, OLD, W, OUT, J = sys.argv[1:9]; os.makedirs(W, exist_ok=True); os.makedirs(OUT, exist_ok=True)
for z, n, o in (('f5500_2024.zip', 'f_5500_2024_latest.csv', 'f5500'), ('hd2024.zip', 'HD2024.csv', 'hd'), ('mlr2024.zip', 'MR_Submission_Template_Header.csv', 'mlr')):
    open(f'{W}/{o}.csv', 'w').write(zipfile.ZipFile(f'{I}/{z}').read(n).decode('utf-8-sig', 'replace'))
for p in glob.glob(f'{I}/br/*.zip'):
    z = zipfile.ZipFile(p); open(f'{W}/br{p[-8:-4]}.csv', 'w').write(z.read([n for n in z.namelist() if n.lower().endswith('.csv')][0]).decode('utf-8-sig', 'replace'))
for n in '1234': open(f'{W}/eo{n}.csv', 'w').write(open(f'{I}/eo{n}.csv', encoding='latin-1').read())
subprocess.run(['python3', '-I', '-c', "import openpyxl,csv,sys\nw=csv.writer(open(sys.argv[2],'w',newline=''))\nfor r in openpyxl.load_workbook(sys.argv[1],read_only=True).worksheets[0].iter_rows(values_only=True): w.writerow([r[1],r[3]])", f'{I}/pbgc.xlsx', f'{W}/pbgc.csv'], check=True)
q = duckdb.connect(); q.sql(f"attach '{M}/m.db' as m (read_only)"); q.sql("set memory_limit='9GB'")
# The lenient reader dropped 381 opt-out rows on the first run, which the up run caught. It is kept only for the files the plain reader can't open.
R = lambda p: f"(select row_number() over ()+1 src_row, * from read_csv('{p}', all_varchar=true, header=true, parallel=false{'' if p.startswith(X) else ', strict_mode=false, null_padding=true'}))"
T = []
def npi(l, frm, w, name, src, col='NPI'): T.append(f"select 'npi' t, '{l}' lane, {col} n, {name} nm, '{src}' src, src_row r from {frm} where {w} and {col} is not null and {col} not in ('','0000000000')")
for n, l, f in (('snf', 'V-0a', 'SNF_Enrollments_2026.11.12'), ('hospital', 'V-07', 'Hospital_Enrollments_2026.11.12'), ('hha', 'V-25', 'HHA_Enrollments_2026.09.29'), ('hospice', 'V-25', 'Hospice_Enrollments_2026.09.29'), ('fqhc', 'V-10', 'FQHC_Enrollments_2026.09.29'), ('rhc', 'V-10', 'RHC_Enrollments_2026.09.29')): npi(l, f'm.{n}_e', 'true', '"ORGANIZATION NAME"', f)
npi('V-0b', 'm.hospital_e', "('Y' in (\"SUBGROUP - PSYCHIATRIC\",\"SUBGROUP - PSYCHIATRIC UNIT\"))", '"ORGANIZATION NAME"', 'Hospital_Enrollments_2026.11.12')
PN = "coalesce(ORG_NAME, concat_ws(' ',FIRST_NAME,MDL_NAME,LAST_NAME))"
for l, w in (('V-10', "contains(PROVIDER_TYPE_DESC,'CLINIC/GROUP')"), ('V-20', "PROVIDER_TYPE_DESC like 'PRACTITIONER%'"), ('V-28', "contains(PROVIDER_TYPE_DESC,'OPIOID')"), ('S-0', "PROVIDER_TYPE_DESC like '%PHARMACY'")): npi(l, 'm.ppef', w, PN, 'PPEF_Enrollment_Extract_2026.09.29')
npi('V-20', R(f'{X}/optout.csv'), 'true', "concat_ws(' ',\"First Name\",\"Last Name\")", 'Opt_Out_List_October2026_v2'); npi('V-28', R(f'{X}/otp.csv'), 'true', '"PROVIDER NAME"', 'OPIOID_TREATMENT_PROGRAM_PROVIDERS_12282026')
npi('S-0', R(f'{X}/partd.csv'), 'true', "concat_ws(' ',Prscrbr_First_Name,Prscrbr_Last_Org_Name)", 'Part D prescribers 2024 (mup_dpr_ry26_p04_v20_dy24_npi)', 'Prscrbr_NPI')
npi('S-8', R(f'{X}/leie.csv'), 'true', "coalesce(nullif(BUSNAME,''), concat_ws(' ',FIRSTNAME,MIDNAME,LASTNAME))||' | '||EXCLTYPE||' | excluded '||EXCLDATE", 'Exclusion list UPDATED.csv, 2026-12-10'); npi('S-8', R(f'{X}/revoked.csv'), 'true', "concat_ws(' | ', " + PN + ", REVOCATION_RSN, 'revoked '||REVOCATION_EFCTV_DT)", 'Revocation_Extract_2026.10.21')
def e(c): return f"(case when regexp_matches(replace(trim({c}),'-',''),'^[0-9]{{1,9}}$') then lpad(replace(trim({c}),'-',''),9,'0') end)"
OUTN = {'V-02': ['ST VINCENT CHARITY'], 'V-07': ['UCARE MINNESOTA', 'MEMORIALCARE SELECT', 'CARESOURCE KENTUCKY', 'KAISER FOUNDATION HEALTH PLAN OF WASH', 'WOODLAND POND', 'INDIANA MASONIC HOME'], 'V-10': ['HEALTH INSURANCE PLAN OF GREATER', 'DELTA DENTAL PLAN OF MICHIGAN'], 'V-25': ['DELTA DENTAL OF KANSAS'], 'S-2': ['ENBRIDGE EMPLOYEE', 'EMPLOYMENT SERVICES']}
def num(t, l, frm, w, name, src, col): T.append(f"select '{t}' t, '{l}' lane, {col} n, {name} nm, {src} src, src_row r from {frm} where {w}" + ''.join(f" and not starts_with(upper(coalesce({name},'')), '{x}')" for x in OUTN.get(l, [])))
q.sql(f"create table irs as {' union all '.join(f'select *, {k} part from {R(f'{W}/eo{k}.csv')}' for k in '1234')}")
for l, s in {'V-0a': 'E91', 'V-0b': 'F30 F31 F32 F33', 'V-02': 'P30 P31 P32 P33', 'V-07': 'E20 E21 E22 E24', 'V-10': 'E30 E32', 'V-12': 'W80', 'V-21': 'B29', 'V-25': 'E92 P74', 'V-28': 'F20 F21 F22'}.items():
    num('ein', l, 'irs', "left(NTEE_CD,3) in ('" + "','".join(s.split()) + "')", 'NAME', "'IRS nonprofit master file eo'||part||', category '||left(NTEE_CD,3)", e('EIN'))
q.sql(f"create table plans as select * from {R(f'{W}/f5500.csv')}")
for l, c in {'V-07': '622', 'V-12': '221[123]', 'V-13': '237', 'V-14': '3116', 'V-16': '441[12]', 'V-25': '6216', 'S-2': '5613'}.items():
    num('ein', l, 'plans', f"regexp_matches(BUSINESS_CODE,'^{c}')" + (f" and {e('SPONS_DFE_EIN')} not in (select {e('EIN')} from irs)" if l in ('S-2', 'V-16') else ''), 'SPONSOR_DFE_NAME', "'benefit plan filings 2024, industry '||BUSINESS_CODE", e('SPONS_DFE_EIN'))
num('ein', 'V-11', R(f'{W}/hd.csv'), "trim(CONTROL)='3'", 'INSTNM', "'college directory HD2024'", e('EIN'))
T.append(f"select 'uei','V-11',u,INSTNM,'college directory HD2024',src_row from (select INSTNM,src_row,unnest(string_split(replace(upper(UEIS),'|',' '),' ')) u from {R(f'{W}/hd.csv')} where trim(CONTROL)='3')")
num('ein', 'V-09', R(f'{W}/mlr.csv'), 'true', 'company_name', "'insurer loss ratio filings 2024'", e('federal_ein'))
for y in range(2014, 2021): num('ein', 'V-09', R(f'{W}/br{y}.csv'), 'true', "'insurer number '||IssuerId", f"'HealthCare.gov business rules {y}'", e('TIN'))
T.append(f"select 'ein','V-24',{e('column1')},column0,'PBGC trusteed plans',r from (select row_number() over () r,* from read_csv('{W}/pbgc.csv',all_varchar=true,header=false)) where r>1")
T.append(f"select 'uei', k, j->>'uei', j->>'name', 'USAspending recipient search, read 2027-01-02', null from (select key k, unnest(from_json(value,'[\"json\"]')) j from json_each((select content from read_text('{I}/usa_recipients.json')))) where k not like 'V-01%'")
F = "'federal audits, '||regexp_extract(filename,'fac_[a-z]+_[0-9]+')||', report '||report_id"
JS = lambda g, c: f"read_json('{A}/{g}_*.json', format='array', columns={{{c}}}, filename=true, maximum_object_size=100000000)"
GEN = JS('fac_general', "report_id:'VARCHAR',auditee_uei:'VARCHAR',auditee_ein:'VARCHAR',auditee_name:'VARCHAR'")
T.append(f"select 'ein','S-6',{e('auditee_ein')},auditee_name,{F},null from {GEN}"); T.append(f"select 'uei','S-6',upper(trim(auditee_uei)),auditee_name,{F},null from {GEN}")
T.append(f"select 'ein','S-6',{e('additional_ein')},'(additional number on the audit of) '||g.auditee_name,{F.replace('filename','x.filename').replace('report_id','x.report_id')},null from {JS('fac_addein', "report_id:'VARCHAR',additional_ein:'VARCHAR'")} x left join (select report_id,any_value(auditee_name) auditee_name from {GEN} group by 1) g using (report_id)")
T.append(f"select 'uei','S-6',upper(trim(additional_uei)),'(additional number on the audit of) '||g.auditee_name,{F.replace('filename','x.filename').replace('report_id','x.report_id')},null from {JS('fac_adduei', "report_id:'VARCHAR',additional_uei:'VARCHAR'")} x left join (select report_id,any_value(auditee_name) auditee_name from {GEN} group by 1) g using (report_id)")
SN = "concat_ws(' | ', coalesce(nullif(Name,''), concat_ws(' ',First,Middle,Last)), \"Excluding Agency\", \"Exclusion Type\", 'active '||\"Active Date\", nullif(\"Additional Comments\",''))"  # no name is lost when a field is blank  # key v0.2
npi('S-8', R(f'{X}/sam.csv'), 'true', SN, 'SAM exclusions, 2027-01-01', 'trim(NPI)')
T.append(f"select 'uei','S-8',upper(trim(\"Unique Entity ID\")),{SN},'SAM exclusions, 2027-01-01',src_row from {R(f'{X}/sam.csv')}")
num('ein', 'V-06', R(f'{X}/ebsa.csv'), 'true', "concat_ws(' | ', PLAN_ADMIN, CASE_TYPE, PLAN_YEAR, FINAL_CLOSE_REASON, PENALTY_AMOUNT)", "'benefit plan filing cases, 2026-12-28'", e('EIN'))
q.sql('create table a as select * from (' + ' union all '.join(T) + ") where n is not null and n<>'' and (t<>'ein' or not regexp_matches(n,'^(0{9}|1{9}|2{9}|3{9}|4{9}|5{9}|6{9}|7{9}|8{9}|9{9})$')) and (t<>'uei' or regexp_matches(n,'^[A-Za-z0-9]{12}$'))")
q.sql("create table k as select t,lane,n, arg_min({'nm':coalesce(nm,''),'src':src,'r':r}, (case when nm like '(additional%' then '1' else '0' end)||src||lpad(coalesce(r,0)::varchar,9,'0')) b, count(*) c from a group by all")
old = {(t, a, b): n for t, a, b, n in json.load(open(OLD))}; res = {}; tab = []
NM = {'V-0a': 'Nursing homes', 'V-0b': 'Psychiatric facilities', 'V-02': 'Child welfare, foster care', 'V-03': 'Prisons and jails', 'V-05': 'Policing', 'V-06': 'Benefit plan filing cases', 'V-07': 'Hospitals', 'V-09': 'Insurers', 'V-10': 'Clinics', 'V-11': 'For-profit colleges', 'V-12': 'Utilities', 'V-13': 'Public works', 'V-14': 'Meatpacking', 'V-16': 'Auto dealers', 'V-19': 'Food aid and unemployment systems', 'V-20': 'Practitioners', 'V-21': 'Charter schools', 'V-22': 'VA community care', 'V-24': 'Failed pension plans', 'V-25': 'Home health and hospice', 'V-28': 'Substance use treatment', 'V-29': 'Immigration detention', 'V-30': 'Tribal health and self-determination', 'S-0': 'Prescribers and pharmacies', 'S-2': 'Temporary staffing', 'S-6': 'Federal audits', 'S-8': 'Exclusions and revocations'}
import itertools
for t in ('npi', 'ein', 'uei'):
    for x, y in itertools.combinations(sorted(r[0] for r in q.sql(f"select distinct lane from k where t='{t}'").fetchall()), 2):
        q.sql(f"create or replace temp table z as select p.n, p.b.nm n1, p.c c1, p.b.src s1, p.b.r r1, s.b.nm n2, s.c c2, s.b.src s2, s.b.r r2 from k p join k s using (t,n) where t='{t}' and p.lane='{x}' and s.lane='{y}'")
        ids = [i[0] for i in q.sql('select n from z order by n').fetchall()]; res[f'{t}|{x}|{y}'] = [len(ids), hashlib.sha256('\n'.join(ids).encode()).hexdigest()]
        f = f'{t}/{x}_with_{y}.csv' if ids else ''; os.makedirs(f'{OUT}/{t}', exist_ok=True); big = len(ids) > 60000
        if ids:
            for i, w in enumerate([f"n like '{d}%'" for d in range(10)] + ["not regexp_matches(n,'^[0-9]')"] if big else ['true']):
                g = f.replace('.csv', f'_part{i + 1:02d}.csv') if big else f
                if big:
                    if t == 'npi': w = f"right(n,2)::int between {i * 9} and {i * 9 + 8 if i < 10 else 99}"
                q.sql(f"copy (select '{t}' number_type, n number, n1 name_in_{x.replace('-', '')}, s1 source_1, r1 source_row_1, c1 records_1, n2 name_in_{y.replace('-', '')}, s2 source_2, r2 source_row_2, c2 records_2 from z where {w} order by 3) to '{OUT}/{g}' (header)")
        o = old.get((t, *sorted((x, y))), ''); tab.append((t, x, NM[x], y, NM[y], o, len(ids), '' if o == '' else len(ids) - o, f.replace('.csv', '_part01 to part11.csv') if big else f))
import csv
with open(f'{OUT}/pairs-old-and-new-other-numbers.csv', 'w', newline='') as h: w = csv.writer(h); w.writerow('number_type lane_1 name_1 lane_2 name_2 workbook_count fresh_count change file'.split()); w.writerows(tab)
json.dump(res, open(J, 'w')); print(len(res), 'pairs,', sum(v[0] > 0 for v in res.values()), 'with a shared number')
