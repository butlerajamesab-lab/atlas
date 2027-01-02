"""Past years from older files. Args: parquet folder of the monthly nursing home copies, contracts folder, intakes csv, complaints csv, output folder."""
import csv, sys, re, collections, decimal, os, duckdb
PQ, CT, IN, AG, O = sys.argv[1:6]; csv.field_size_limit(10**9); os.makedirs(O, exist_ok=True); C = collections.Counter; out = []
def both(name, up, dn): print(name, 'AGREE' if dict(up) == dict(dn) else ('DIFFER', len(up), len(dn), list(set(up.items()) ^ set(dn.items()))[:4])); return up
# nursing home medicine citations
rule = {'R021': lambda t, s: (t == '605' or '755' <= t <= '761') and 'G' <= s <= 'L', 'R022': lambda t, s: t in ('605', '758') and 'A' <= s <= 'F'}
duckdb.sql("set memory_limit='2GB'"); duckdb.sql("set threads=2"); last, keep = {}, {}
def stream(sql):
    c = duckdb.connect(); c.execute("set memory_limit='1500MB'"); c.execute(sql)
    while (b := c.fetchmany(50000)): yield from b
for c, d, k, s in stream(f"select distinct ccn, left(date,10), left(std,1), snap from read_parquet('{PQ}/cit_*.parquet') where left(date,10)>='2017-11-28'"): last[c, d, k] = max(s, last.get((c, d, k), ''))
for c, d, k, s, t, v, st, nm in stream(f"select ccn, left(date,10), left(std,1), snap, tag, sev, state, name from read_parquet('{PQ}/cit_*.parquet') where right(tag,3) in ('605','755','756','757','758','759','760','761')"):
    if v and d >= '2017-11-28' and last.get((c, d, k)) == s: keep[c, d, k, t.lstrip('0'), v] = (st, nm)
duckdb.sql(f"create table z as with l as (select ccn, left(date,10) d, left(std,1) k, max(snap) m from read_parquet('{PQ}/cit_*.parquet') group by all) select distinct c.ccn, l.d, l.k, ltrim(c.tag,'0') t, c.sev from read_parquet('{PQ}/cit_*.parquet') c join l on c.ccn=l.ccn and left(c.date,10)=l.d and left(c.std,1)=l.k and c.snap=l.m where l.d>='2017-11-28' and ltrim(c.tag,'0') in ('605','755','756','757','758','759','760','761')")
for q, f in rule.items():
    S = [k for k in keep if f(k[3], k[4])]; w = {'R021': "(t='605' or t between '755' and '761') and sev between 'G' and 'L'", 'R022': "t in ('605','758') and sev between 'A' and 'F'"}[q]
    a = both(q, C(k[1][:4] for k in S), dict(duckdb.sql(f"select left(d,4), count(*) from z where {w} group by 1").fetchall())); h = C(y for y, _ in {(k[1][:4], k[0]) for k in S})
    for y in sorted(a): out += [(q, 'citations, by inspection year', 'US', y, a[y]), (q, 'homes cited, by inspection year', 'US', y, h[y])]
    w = csv.writer(open(f'{O}/{q}-citations-since-2017-11-28.csv', 'w', newline='')); w.writerow('name,state,inspection_date,tag,level,medicare_number'.split(',')); w.writerows([keep[k][1], keep[k][0], k[1], 'F' + k[3].zfill(4), k[4], k[0]] for k in sorted(S, key=lambda k: (k[1], k[0], k[3])))
# the department's contracts
def cents(x):
    t = re.sub(r'[$,\s]', '', x or ''); n = t.startswith('('); t = t.strip('()')
    if t in ('', '-', '-0'): return 0
    if not re.fullmatch(r'-?\d*\.?\d+(E\+?\d+)?|\d+\.', t): bad.append(x); return 0
    c = int((decimal.Decimal(t) * 100).to_integral_value(decimal.ROUND_HALF_UP)); return -c if n else c
for y in range(2019, 2027):
    f = f'{CT}/fy{y}.csv'; bad = []; R = list(csv.DictReader(open(f, encoding='utf-8'))); a = next(k for k in R[0] if k.startswith('agency_n')); R = [r for r in R if r[a].startswith('307') or 'DCYF' in r[a]]; N = [r for r in R if r['purpose_of_the_contract'].startswith('NB')]
    up = dict(rows=len(R), described=sum(bool((r['purpose_of_the_contract_1'] or '').strip()) for r in R), provider=len(N), net=sum(cents(r['cost_of_contract']) for r in N))
    c = "regexp_replace(coalesce(cost_of_contract,''),'[$, ]','','g')"
    x = duckdb.sql(f"with t as (select *, {c} c from read_csv('{f}', all_varchar=true) where starts_with({a},'307') or contains({a},'DCYF')), v as (select *, case when c like '(%' then -1 else 1 end*coalesce(try_cast(replace(replace(c,'(',''),')','') as double),0) m from t) select count(*), count(*) filter (trim(purpose_of_the_contract_1)<>''), count(*) filter (starts_with(purpose_of_the_contract,'NB')), cast(round(100*coalesce(sum(m) filter (starts_with(purpose_of_the_contract,'NB')),0)) as bigint) from v").fetchall()[0]
    both(f'contracts {y} {up} unreadable amounts {len(bad)}', up, dict(zip(('rows', 'described', 'provider', 'net'), x)))
    out += [('R081', 'contract rows', 'WA', y, up['rows']), ('R081', 'rows with a description', 'WA', y, up['described']), ('R082', 'provider payment rows', 'WA', y, up['provider']), ('R082', 'provider payment net amount listed', 'WA', y, f"{up['net'] / 100:.2f}")]
# intakes by reporter type
I = [r for r in csv.DictReader(open(IN, encoding='utf-8')) if r['county'] == 'STATEWIDE' and r['age_group'] == 'Under 18']
u = {(r['intake_year'], r['referent_type'], r['decision']): int(r['child_count']) for r in I if r['child_count']}
both('R084', u, {(a, b, c): int(n) for a, b, c, n in duckdb.sql(f"select intake_year, referent_type, decision, child_count from read_csv('{IN}', all_varchar=true) where county='STATEWIDE' and age_group='Under 18' and child_count is not null").fetchall()}); out += [('R084', f'children in intakes, {b}, {c}', 'WA', a, n) for (a, b, c), n in sorted(u.items())]
# landlord complaints
A = [r for r in csv.DictReader(open(AG, encoding='utf-8'))]; a = both('R062', C(r['openedyear'] for r in A), dict(duckdb.sql(f"select openedyear, count(distinct id) from read_csv('{AG}', all_varchar=true) group by 1").fetchall())); print('  total', sum(a.values()), 'businesses', len({r['business_id'] for r in A if r['business_id']})); out += [('R062', 'manufactured home landlord complaints, by year opened', 'WA', y, a[y]) for y in sorted(a)]
w = csv.writer(open(O + '/past-years.csv', 'w', newline='')); w.writerow(['question', 'what', 'place', 'year', 'number']); w.writerows(out)
for q in ('R021', 'R022', 'R062'): print(q, [(y, n) for a, b, _, y, n in out if a == q and 'homes' not in b.split(',')[0]])
