"""Up: csv module and dicts. Down: DuckDB. Args: work dir, output dir."""
import csv, sys, re, json, itertools, collections, os, duckdb
W, O = sys.argv[1:3]; M, X, N = W + '/med', W + '/x', W + '/nh'
def rows(p, e='utf-8'):
    csv.field_size_limit(10**8); return csv.DictReader(open(p, encoding=e, errors='replace', newline=''))
DT = ('0605', '0755', '0756', '0757', '0758', '0759', '0760', '0761')
U = collections.defaultdict(dict)
def add(l, c, n): U[l].setdefault(c, n) if c else None
for f, l in (('snf', 'V-0a'), ('hospital', 'V-07'), ('rhc', 'V-10'), ('fqhc', 'V-10'), ('hha', 'V-25'), ('hospice', 'V-25')):
    for r in rows(f'{M}/{f}_e.csv', 'latin-1'):
        c = r['CCN'][:6]; add(l, c, r['ORGANIZATION NAME'])
        if f == 'hospital' and (r['SUBGROUP - PSYCHIATRIC'] == 'Y' or r['SUBGROUP - PSYCHIATRIC UNIT'] == 'Y' or c[2:3] in 'SM' and c[2:3]): add('V-0b', c, r['ORGANIZATION NAME'])
TY = {'20': 'V-0a', '4': 'V-0b', '9': 'V-10', '11': 'V-10', '15': 'V-10', '3': 'V-25', '12': 'V-25', '8': 'V-26'}
for r in rows(f'{X}/iqies.csv'):
    if r['prvdr_type_id'] in TY: add(TY[r['prvdr_type_id']], r['prvdr_num'], r['fac_name'])
    if r['acrdtn_type_cd'].isdigit(): add('S-5', r['prvdr_num'], r['fac_name'])
for r in rows(f'{X}/qies.csv'):
    add('V-07', r['PRVDR_NUM'], r['FAC_NAME'])
    if r['PRVDR_CTGRY_SBTYP_CD'] in ('04', '24', '25'): add('V-0b', r['PRVDR_NUM'], r['FAC_NAME'])
    if r['ACRDTN_TYPE_CD'] != '0': add('S-5', r['PRVDR_NUM'], r['FAC_NAME'])
for r in rows(f'{N}/NH_HealthCitations_Nov2026.csv'):
    if r['Deficiency Tag Number'] in DT: add('S-0', r['CMS Certification Number (CCN)'], r['Provider Name'])
for r in rows(f'{W}/pbj_u.csv'): add('S-2', r['PROVNUM'], r['PROVNAME'])
for r in rows(f'{X}/hcost.csv'): add('S-9', r['Provider CCN'], r['Hospital Name'])
for r in rows(f'{W}/hhac/cr.csv'): add('S-9', r['Provider CCN'], r['HHA Name'])
for r in csv.reader(open(f'{W}/hc/SNF10_2024_rpt.csv')): add('S-9', r[2], '')
up = {(a, b): len(U[a].keys() & U[b].keys()) for a, b in itertools.combinations(sorted(U), 2)}
q = duckdb.connect(); q.sql(f"attach '{M}/m.db' as m (read_only); attach '{W}/ccn.db' as p (read_only)")
C = lambda p: f"read_csv('{p}',header=true,all_varchar=true)"; e = lambda f: f'select left(CCN,6) c, "ORGANIZATION NAME" n from m.{f}_e'
SQ = {'V-0a': e('snf') + " union all select ccn,n from p.iq where t='20'", 'V-07': e('hospital') + ' union all select ccn,n from p.qi',
 'V-0b': e('hospital') + """ where "SUBGROUP - PSYCHIATRIC"='Y' or "SUBGROUP - PSYCHIATRIC UNIT"='Y' or regexp_matches(CCN,'^..[SM]') union all select ccn,n from p.qi where s in ('04','24','25') union all select ccn,n from p.iq where t='4'""",
 'V-10': e('rhc') + ' union all ' + e('fqhc') + " union all select ccn,n from p.iq where t in ('9','11','15')", 'V-25': e('hha') + ' union all ' + e('hospice') + " union all select ccn,n from p.iq where t in ('3','12')",
 'V-26': "select ccn,n from p.iq where t='8'", 'S-0': f"select \"CMS Certification Number (CCN)\",\"Provider Name\" from {C(N+'/NH_HealthCitations_Nov2026.csv')} where \"Deficiency Tag Number\" in {DT}",
 'S-2': f"select PROVNUM,PROVNAME from {C(W+'/pbj_u.csv')}", 'S-5': "select ccn,n from p.qi where ac<>'0' union all select ccn,n from p.iq where ac not like 'Not%'",
 'S-9': f"select \"Provider CCN\",\"Hospital Name\" from {C(X+'/hcost.csv')} union all select \"Provider CCN\",\"HHA Name\" from {C(W+'/hhac/cr.csv')} union all select column02,null from read_csv('{W}/hc/SNF10_2024_rpt.csv',header=false,all_varchar=true)"}
q.sql("create table l(lane varchar, c varchar, n varchar)")
for k, s in SQ.items(): q.sql(f"insert into l select '{k}', c, coalesce(max(n),'') from ({s}) t(c,n) where c<>'' group by c")
dn = {(a, b): k for a, b, k in q.sql("select a.lane,b.lane,count(*) from l a join l b using(c) where a.lane<b.lane group by 1,2").fetchall()}
old = {tuple(sorted(x[:2])): x[2] for x in json.load(open(W + '/npiccn_old.json')).get('CCN', [])}
os.makedirs(O, exist_ok=True); bad = 0
with open(O + '/pairs-old-and-new-facility-numbers.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['lane_a', 'lane_b', 'december_30', 'jan_2_rows_up', 'jan_2_rule_down'])
    for k in sorted(up):
        bad += up[k] != dn.get(k, 0); w.writerow([*k, old.get(k, ''), up[k], dn.get(k, 0)])
        if up[k] or old.get(k): print(k, old.get(k), up[k], dn.get(k, 0))
print('pairs', len(up), 'differ', bad, {k: len(v) for k, v in U.items()})
q.sql("create table nm as select c, max(n) n from l where n<>'' group by c")
q.sql(f"copy (select 'CCN pair' measure, a.lane lane_a, b.lane lane_b, 'Medicare facility number' number_type, c \"number\", coalesce(nullif(a.n,''),nm.n) name_in_a, coalesce(nullif(b.n,''),nm.n) name_in_b, left(c,2) state_code from l a join l b using(c) left join nm using(c) where a.lane<b.lane order by 2,3,5) to '{O}/matches-by-facility-number.csv.gz' (header)")
print('blank names', q.sql(f"select count(*) from read_csv('{O}/matches-by-facility-number.csv.gz',all_varchar=true) where name_in_a is null or name_in_b is null").fetchall())
