"""R092. Up: csv module. Down: DuckDB. Args: work dir, output dir."""
import csv, sys, collections, duckdb
W, O = sys.argv[1:3]; M = W + '/med'; FS = ('snf', 'hospital', 'hha', 'hospice', 'rhc', 'fqhc'); st, psy = collections.defaultdict(set), collections.defaultdict(set); R = lambda p: csv.DictReader(open(p, encoding='latin-1', newline=''))
for f in FS:
    e = {r['ENROLLMENT ID']: r for r in R(f'{M}/{f}_e.csv')}
    for r in R(f'{M}/{f}_o.csv'):
        x = e.get(r['ENROLLMENT ID'])
        if x:
            k = (r['ASSOCIATE ID - OWNER'], r['TYPE - OWNER']); st[k].add(x['ENROLLMENT STATE'])
            if f == 'snf' or f == 'hospital' and x['SUBGROUP - PSYCHIATRIC'] == 'Y': psy[k].add(x['ENROLLMENT STATE'])
up = {k: len(v) for k, v in st.items() if len(v) > 1}; C = lambda d: (len(d), sum(k[1] == 'I' for k in d)); lf = {k for k, v in psy.items() if len(v) > 1}
q = duckdb.connect(); q.sql(f"attach '{M}/m.db' as m (read_only)")
q.sql('create table o as ' + ' union all '.join(f"""select '{f}' f, o."ASSOCIATE ID - OWNER" a, o."TYPE - OWNER" ty, e."ENROLLMENT STATE" s, e."ENROLLMENT ID" e, coalesce(nullif(concat_ws(' ',o."FIRST NAME - OWNER",o."MIDDLE NAME - OWNER",o."LAST NAME - OWNER"),''),nullif(o."ORGANIZATION NAME - OWNER",''),o."DOING BUSINESS AS NAME - OWNER",'') nm, o."ROLE TEXT - OWNER" role from m.{f}_o o join m.{f}_e e using("ENROLLMENT ID")""" for f in FS))
dn = {(a, t): n for a, t, n in q.sql("select a,ty,count(distinct s) from o group by 1,2 having count(distinct s)>1").fetchall()}
print('R092', C(up), 'AGREE' if up == dn else 'DIFFER', 'like for like', C(lf), 'most states', sorted(up.values())[-5:])
q.sql(f"""copy (select 'R092' measure, 'Medicare owner number' number_type, a "number", max(nm) "name", case ty when 'I' then 'person' else 'organization' end kind, count(distinct s) states, count(distinct e) enrollments, string_agg(distinct s,' ' order by s) state_list, string_agg(distinct f,' ' order by f) owner_files, string_agg(distinct role,' | ' order by role) roles_in_medicare_words from o group by a,ty having count(distinct s)>1 order by states desc, 3) to '{O}/connections/medicare-owner-id/R092-owners-in-two-or-more-states.csv' (header)""")
q.sql("select kind, c, n from (select case ty when 'I' then 'person' else 'org' end kind, role c, count(distinct a) n from o join (select a from o group by a having count(distinct s)>1) using(a) group by 1,2) order by n desc limit 8").show()
