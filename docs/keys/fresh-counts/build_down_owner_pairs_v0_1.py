#!/usr/bin/env python3
"""Down run: from each lane's rule to its rows in SQL, then one line per shared ID with both agencies' own words side by side.
Usage: build_down_owner_pairs_v0_1.py <folder> <old counts json> <out folder> <out json>"""
import duckdb, sys, json, os, hashlib, itertools
F, OLD, OUT, J = sys.argv[1:5]; q = duckdb.connect(f'{F}/m.db'); q.sql("set memory_limit='8GB'"); os.makedirs(OUT, exist_ok=True)
FN = {'snf': ('nursing home', 'SNF', '2026.11.12'), 'hospital': ('hospital', 'Hospital', '2026.11.12'), 'hha': ('home health agency', 'HHA', '2026.09.29'), 'hospice': ('hospice', 'Hospice', '2026.09.29'), 'fqhc': ('health center', 'FQHC', '2026.09.29'), 'rhc': ('rural clinic', 'RHC', '2026.09.29')}
PSY = "(\"SUBGROUP - PSYCHIATRIC\"='Y' or \"SUBGROUP - PSYCHIATRIC UNIT\"='Y')"
parts = []
for n, (w, f, d) in FN.items():
    psy = f"{PSY}" if n == 'hospital' else 'false'
    of = f'Hospital_Owners_{d}.csv' if n == 'hospital' else f'{f}_All_Owners_{d}.csv'
    parts.append(f"""select "ASSOCIATE ID" a, "ORGANIZATION NAME" nm, 'O' t, 'Enrolled {w}: '||coalesce("DOING BUSINESS AS NAME","ORGANIZATION NAME") txt, "ENROLLMENT STATE" st, '{f}_Enrollments_{d}.csv' f, src_row, '{n}' src, {psy} psy, false pe, false ms, 'E' rec from {n}_e""")
    parts.append(f"""select "ASSOCIATE ID - OWNER", coalesce("ORGANIZATION NAME - OWNER", concat_ws(' ',"FIRST NAME - OWNER","MIDDLE NAME - OWNER","LAST NAME - OWNER")), "TYPE - OWNER", "ROLE TEXT - OWNER"||', {w}: '||o."ORGANIZATION NAME", e."ENROLLMENT STATE", '{of}', o.src_row, '{n}', {psy.replace('"SUB', 'e."SUB')}, "PRIVATE EQUITY COMPANY - OWNER"='Y', "MEDICAL STAFFING COMPANY - OWNER"='Y', 'W' from {n}_o o left join {n}_e e using ("ENROLLMENT ID")""")
parts.append("""select PECOS_ASCT_CNTL_ID, coalesce(ORG_NAME, concat_ws(' ',FIRST_NAME,MDL_NAME,LAST_NAME)), '', PROVIDER_TYPE_DESC, STATE_CD, 'PPEF_Enrollment_Extract_2026.09.29.csv', src_row, 'ppef', false, false, false, 'P' from ppef""")
q.sql('create or replace temp table r as ' + ' union all '.join(parts))
W = {'V-0a': "src='snf'", 'V-07': "src='hospital'", 'V-0b': "src='hospital' and psy", 'V-25': "src in ('hha','hospice')", 'V-10': "(src in ('fqhc','rhc') or src='ppef' and contains(txt,'CLINIC/GROUP'))", 'V-20': "src='ppef' and txt like 'PRACTITIONER%'", 'S-0': "src='ppef' and txt like '%PHARMACY'", 'V-28': "src='ppef' and contains(txt,'OPIOID')", 'V-24': 'pe', 'S-1': "rec='W' and t='O'", 'S-3': "rec='W' and t='I'", 'S-2': 'ms'}
for k, w in W.items(): q.sql(f"""create or replace temp table "{k}" as select distinct a from r where a<>'' and {w}""")
old = {tuple(sorted((a, b))): n for a, b, n in json.load(open(OLD))}; res = {}; tot = 0
def lane(k, o): return f"""(select a, b.nm nm, b.txt txt, n, st, b.f f, b.src_row sr from (select a, arg_min({{'nm': nm, 'txt': txt, 'f': f, 'src_row': src_row}}, f||lpad(src_row::varchar, 9, '0')) b, count(*) n, string_agg(distinct st, ' ' order by st) st from r where {W[k]} and a in (select a from "{k}" join "{o}" using (a)) group by a))"""
for x, y in itertools.combinations(sorted(W), 2):
    ids = [i[0] for i in q.sql(f'select a from "{x}" join "{y}" using (a) order by a').fetchall()]; res[f'{x}|{y}'] = [len(ids), hashlib.sha256('\n'.join(ids).encode()).hexdigest()]
    if ids:
        q.sql(f"""copy (select 'pecos_associate_id' number_type, p.a number, p.nm name_in_{x.replace('-', '')}, p.txt first_record_in_{x.replace('-', '')}, p.n records_in_{x.replace('-', '')}, p.st states_in_{x.replace('-', '')}, p.f file_1, p.sr source_row_1, s.nm name_in_{y.replace('-', '')}, s.txt first_record_in_{y.replace('-', '')}, s.n records_in_{y.replace('-', '')}, s.st states_in_{y.replace('-', '')}, s.f file_2, s.sr source_row_2, upper(p.nm)=upper(s.nm) same_name_printed from {lane(x, y)} p join {lane(y, x)} s using (a) order by 3) to '{OUT}/{x}_with_{y}.csv' (header)""")
json.dump(res, open(J, 'w')); print(len(res), sum(v[0] for v in res.values()), [k for k, v in res.items() if old.get(tuple(sorted(k.split('|'))), v[0]) != v[0]])
