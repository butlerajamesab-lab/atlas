"""R026 and R027. Up: json and csv modules. Down: DuckDB. Args: work dir (sd_*.json, p1..p4.json, cls.json, FDA zips), output dir."""
import csv, io, sys, json, glob, os, zipfile, collections, duckdb
W, O = sys.argv[1:3]; os.makedirs(O, exist_ok=True)
# FDA: package code to product, 11 digits
def fda():
    out = {}
    for z, pk, pr in (('ndctext.zip', 'package.txt', 'product.txt'), ('ndc_excluded.zip', 'Packages_excluded.txt', 'Products_excluded.txt')):
        Z = zipfile.ZipFile(f'{W}/{z}'); n = {x.split('/')[-1].lower(): x for x in Z.namelist()}
        rd = lambda f: csv.DictReader(io.TextIOWrapper(Z.open(n[f.lower()]), 'latin-1', newline=''), delimiter='\t', quoting=csv.QUOTE_NONE)
        P = {r['PRODUCTID']: r for r in rd(pr)}
        for r in rd(pk):
            a = r['NDCPACKAGECODE'].split('-')
            if len(a) == 3: out.setdefault(a[0].zfill(5) + a[1].zfill(4) + a[2].zfill(2), P.get(r['PRODUCTID'], {}))
    return out
F = fda(); pm = {(r['ndc'], str(q)) for q in range(1, 5) for r in json.load(open(f'{W}/p{q}.json'))}
S = [r for f in sorted(glob.glob(W + '/sd_*.json')) for r in json.load(open(f))['results']]; tot = {json.load(open(f))['count'] for f in glob.glob(W + '/sd_*.json')}; print('Medicaid rows', len(S), 'published', tot)
rx = collections.Counter(); nm = {}
for r in S:
    if str(r['suppression_used']).lower() != 'true' and r['number_of_prescriptions'] not in (None, ''): k = (r['ndc'], str(r['quarter'])); rx[k] += int(float(r['number_of_prescriptions'])); nm[k[0]] = r['product_name']
up = {k: v for k, v in rx.items() if F.get(k[0], {}).get('DEASCHEDULE', '') in ('CII', 'CIII', 'CIV', 'CV') and k not in pm}
q = duckdb.connect(); q.execute("create table f(ndc varchar, sch varchar, nm varchar, sub varchar)")
q.executemany("insert into f values (?,?,?,?)", [(k, v.get('DEASCHEDULE', ''), v.get('PROPRIETARYNAME', ''), v.get('NONPROPRIETARYNAME', '')) for k, v in F.items() if v.get('DEASCHEDULE')])
q.sql(f"create table s as select unnest(results, recursive:=true) from read_json('{W}/sd_*.json', maximum_object_size=100000000)")
q.sql("create table p as " + ' union all '.join(f"select ndc::varchar ndc, '{i}' qt from read_json('{W}/p{i}.json', columns={{ndc:'VARCHAR', n:'VARCHAR'}})" for i in range(1, 5)))
q.sql("""create table R026 as select 'R026' measure, 2024 as "year", 'WA' state, 'drug code (NDC)' number_type, s.ndc::varchar "number", s.quarter::varchar qtr, trim(any_value(s.product_name)) "name", any_value(f.nm) fda_name, any_value(f.sub) fda_ingredient, any_value(f.sch) fda_schedule, sum(s.number_of_prescriptions::double)::int prescriptions
 from s join f on f.ndc=s.ndc::varchar where lower(s.suppression_used::varchar)<>'true' and s.number_of_prescriptions is not null and f.sch in ('CII','CIII','CIV','CV') group by s.ndc, s.quarter""")
q.sql("delete from R026 where exists (select 1 from p where p.ndc=\"number\" and p.qt=qtr)")
dn = {(a, b): c for a, b, c in q.sql('select "number",qtr,prescriptions from R026').fetchall()}
print('R026', len(up), sum(up.values()), 'AGREE' if up == dn else 'DIFFER', len(dn), sum(dn.values()))
q.sql(f"copy (select * from R026 order by prescriptions desc) to '{O}/R026-controlled-drug-codes-with-no-monitoring-record.csv' (header)")
print(q.sql("select fda_ingredient, fda_schedule, count(*), sum(prescriptions) from R026 group by 1,2 order by 4 desc limit 12").fetchall())
C = json.load(open(W + '/cls.json')); A = sorted((r['yearqtr'], int(r['n'])) for r in C if r.get('drugclass') == 'Anabolic Stimulant')
B = [(a, int(b)) for a, b in q.sql(f"select yearqtr, n::int from read_json('{W}/cls.json') where drugclass='Anabolic Stimulant' order by 1").fetchall()]
print('R027', len(A), 'AGREE' if A == B else 'DIFFER', A[-6:], sorted({c: sum(int(r['n']) for r in C if r.get('drugclass') == c and r['yearqtr'] == '2026Q2') for c in {r.get('drugclass') for r in C}}.items(), key=lambda x: -x[1])[:8])
w = csv.writer(open(O + '/R027-class-records-by-quarter.csv', 'w', newline='')); w.writerow(['quarter', 'class_in_health_department_words', 'records']); w.writerows(sorted((r['yearqtr'], r.get('drugclass', ''), r['n']) for r in C))
