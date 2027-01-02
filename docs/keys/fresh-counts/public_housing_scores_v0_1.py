"""Public housing scores. Up: csv. Down: DuckDB. Args: csv of the April public housing file, csv of the April multifamily file, December multifamily csv (x/mf.csv), output dir, old findings json."""
import csv, sys, re, json, collections, duckdb
P, M, D, O, OLD = sys.argv[1:6]; R = list(csv.DictReader(open(P, newline='')))
last = {}
for r in R:
    k = r['DEVELOPMENT_ID']
    if k not in last or (r['INSPECTION_DATE'], r['INSPECTION_ID']) > (last[k]['INSPECTION_DATE'], last[k]['INSPECTION_ID']): last[k] = r
print('rows', len(R), 'developments', len(last), 'dates', min(r['INSPECTION_DATE'] for r in R)[:10], max(r['INSPECTION_DATE'] for r in R)[:10])
f = {n: collections.Counter(r['STATE_NAME'].strip() for r in last.values() if t(int(float(r['INSPECTION_SCORE'])))) for n, t in (('59', lambda s: s == 59), ('30 or less', lambda s: s <= 30), ('under 60', lambda s: s < 60))}
q = duckdb.connect(); q.sql(f"create table a as select * from (select *, row_number() over (partition by DEVELOPMENT_ID order by INSPECTION_DATE desc, INSPECTION_ID desc) n, INSPECTION_SCORE::double::int sc from read_csv('{P}',header=true,all_varchar=true)) where n=1")
for n, w in (('59', 'sc=59'), ('30 or less', 'sc<=30'), ('under 60', 'sc<60')):
    d = dict(q.sql(f"select trim(STATE_NAME),count(*) from a where {w} group by 1").fetchall()); print(n, sum(f[n].values()), 'AGREE' if f[n] == d else 'DIFFER', 'WA', f[n]['WA'])
old = {}
for r in json.load(open(OLD)):
    if r[1] == 51 and r[0] != 'us':
        m = re.search(r'([\d,]+) [A-Z][A-Za-z. ]* public housing development', r[2]); old[r[0].upper()] = int(m[1]) if m else 0
print('old public housing', sum(old.values()), 'places that differ', {s: (old.get(s, 0), f['59'][s]) for s in set(old) | set(f['59']) if old.get(s, 0) != f['59'][s]})
q.sql(f"copy (select case when sc=59 then 'R051' else 'public housing, 30 or less' end measure, left(INSPECTION_DATE,4) \"year\", trim(STATE_NAME) state, 'HUD development code' number_type, DEVELOPMENT_ID \"number\", trim(DEVELOPMENT_NAME) \"name\", trim(ADDRESS) address, trim(CITY) city, lpad(ZIPCODE,5,'0') zip, sc score, left(INSPECTION_DATE,10) inspection_date, INSPECTION_PROTOCOL protocol, trim(PHA_NAME) housing_authority, INSPECTION_ID inspection_id, '{P.split('/')[-1]}' source_file from a where sc=59 or sc<=30 order by 1,3,5) to '{O}/R051-public-housing-scores-59-and-30-or-less.csv' (header)")
A = {r['PROPERTY_ID']: int(float(r['INSPECTION_SCORE'])) for r in sorted(csv.DictReader(open(M, newline='')), key=lambda r: r['INSPECTION_DATE'])}
N = {r['REMS Property Id']: int(re.match(r'\d+', r['Inspection Score1'])[0]) for r in csv.DictReader(open(D, newline='')) if re.match(r'\d+', r['Inspection Score1'])}
print('multifamily April', len(A), 'December', len(N), 'in both', len(A.keys() & N.keys()))
for n, t in (('59', lambda s: s == 59), ('30 or less', lambda s: s <= 30)):
    a, b = {k for k, v in A.items() if t(v)}, {k for k, v in N.items() if t(v)}; print(n, 'April', len(a), 'December', len(b), 'same', len(a & b), 'of April: left the file', len(a - N.keys()), 'new score', len([k for k in a - b if k in N]))
