#!/usr/bin/env python3
"""Down run: starts from each rule in the key and pulls the rows that meet it, with SQL. Writes one row per thing counted.
Usage: build_down_v0_1.py <folder of November 2026 csv files> <folder of parquet files made from the monthly copies> <out folder>"""
import duckdb, sys, json, os, csv
NOW, PQ, OUT = sys.argv[1:4]; q = duckdb.connect(); os.makedirs(OUT, exist_ok=True)
def load(name, f):
    q.sql(f"""create table {name} as select row_number() over () + 1 as src_row, * from read_csv('{NOW}/{f}', all_varchar=true, header=true, parallel=false)""")
for n, f in (('cit', 'NH_HealthCitations_Nov2026.csv'), ('fire', 'NH_FireSafetyCitations_Nov2026.csv'), ('pen', 'NH_Penalties_Nov2026.csv'), ('home', 'NH_ProviderInfo_Nov2026.csv'), ('dates', 'NH_SurveyDates_Nov2026.csv')): load(n, f)
C = '"CMS Certification Number (CCN)"'; SEV = '"Scope Severity Code"'; SD = '"Survey Date"'; TAG = 'ltrim("Deficiency Tag Number",\'0\')'
q.sql(f"create view std as select {C} ccn, {SD}::date d, src_row, lead({SD}::date) over w nxt, lead({SD}::date,2) over w nxt2, row_number() over (partition by {C} order by {SD}::date desc) back from dates where \"Type of Survey\"='Health Standard' window w as (partition by {C} order by {SD}::date)")
q.sql(f"create view newest as select h.State st, max(d.{SD}::date) top from dates d join home h using ({C}) group by 1")
q.sql(f"create view fines as select {C} ccn, \"Penalty Date\"::date d, \"Fine Amount\"::double amt, src_row from pen where \"Penalty Type\"='Fine' and \"Fine Amount\"::double>0")
H, P, F_, D_ = 'NH_HealthCitations_Nov2026.csv', 'NH_Penalties_Nov2026.csv', 'NH_FireSafetyCitations_Nov2026.csv', 'NH_SurveyDates_Nov2026.csv'; I = 'NH_ProviderInfo_Nov2026.csv'
lv = "case when s in ('J','K','L') then 'immediate jeopardy' else 'actual harm' end"
R = {}
R['R000'] = (H, f"select {C} ccn, year({SD}::date) yr, {SD} ev, 'Cited under F600 (abuse and neglect) and F609 (reporting) on '||{SD} why, min(src_row) r from cit where {TAG} in ('600','609') group by 1,2,3 having count(distinct {TAG})=2")
R['R001'] = (H, f"select {C} ccn, year({SD}::date) yr, {SD}||' '||{SEV} ev, 'F600 citation at level '||{SEV}||' on '||{SD} why, src_row r from cit where {TAG}='600' and {SEV} between 'A' and 'F'")
R['R002'] = (H, f"select ccn, yr, ev, 'Tag '||t||' at level '||s||' ('||{lv}||') on '||ev why, r from (select {C} ccn, year({SD}::date) yr, {SD} ev, \"Deficiency Prefix\"||\"Deficiency Tag Number\" t, {SEV} s, src_row r from cit where {SEV} between 'G' and 'L')")
R['R013'] = (H, f"select ccn, yr, ev, 'Tag '||t||' at level '||s||' (immediate jeopardy) on '||ev why, r from (select {C} ccn, year({SD}::date) yr, {SD} ev, \"Deficiency Prefix\"||\"Deficiency Tag Number\" t, {SEV} s, src_row r from cit where {SEV} between 'J' and 'L')")
R['R003'] = (H, f"select {C} ccn, year({SD}::date) yr, {SD} ev, 'Tag '||\"Deficiency Prefix\"||\"Deficiency Tag Number\"||' on '||{SD}||': \"Deficient, Provider has no plan of correction\"' why, src_row r from cit where \"Deficiency Corrected\"='Deficient, Provider has no plan of correction'")
R['R004'] = (H, f"select {C} ccn, year({SD}::date) yr, {SD} ev, 'Tag '||\"Deficiency Prefix\"||\"Deficiency Tag Number\"||' at level '||{SEV}||' on '||{SD}||', and no fine or payment denial listed for this home' why, src_row r from cit c where {SEV} between 'G' and 'L' and {SD}::date>=date '2023-11-18' and not exists (select 1 from pen p where p.{C}=c.{C})")
pair = f"""select s.ccn, s.d a, s.nxt b, coalesce(s.nxt2, date '9999-12-31') z, s.src_row from std s where s.nxt is not null and exists (select 1 from cit x join cit y on x."Deficiency Category"=y."Deficiency Category" and x.{C}=y.{C} where x.{C}=s.ccn and x.{SD}::date=s.d and y.{SD}::date=s.nxt and x."Standard Deficiency"='Y' and y."Standard Deficiency"='Y')"""
q.sql(f"create table pairs as {pair}")
q.sql("""create table pf as select p.*, (select f.amt from fines f where f.ccn=p.ccn and f.d>=p.a and f.d<p.b order by f.d desc, f.amt desc limit 1) f1, (select f.amt from fines f where f.ccn=p.ccn and f.d>=p.b and f.d<p.z order by f.d, f.amt limit 1) f2,
 (select sum(amt) from fines f where f.ccn=p.ccn and f.d>=p.a and f.d<p.b) t1, (select sum(amt) from fines f where f.ccn=p.ccn and f.d>=p.b and f.d<p.z) t2, (select min(src_row) from fines f where f.ccn=p.ccn and f.d>=p.b and f.d<p.z) fr from pairs p""")
R['R005'] = (P, "select ccn, year(b) yr, a||' to '||b ev, 'Same category at full inspections on '||a||' and '||b||'. Fine of $'||format('{:,}',f1::bigint)||' after the first, $'||format('{:,}',f2::bigint)||' after the second' why, fr r from pf where f2<f1")
R['R005t'] = (P, "select ccn, year(b) yr, a||' to '||b ev, 'Same category at full inspections on '||a||' and '||b||'. Fines of $'||format('{:,}',t1::bigint)||' in all after the first, $'||format('{:,}',t2::bigint)||' after the second' why, fr r from pf where t2<t1")
R['R006'] = (D_, "select ccn, year(nxt) yr, d||' to '||nxt ev, 'Full inspections on '||d||' and '||nxt||'. The 15 months ended '||strftime(d + interval 15 month,'%Y-%m-%d') why, src_row r from std where back=2 and nxt > d + interval 15 month and d>=date '2022-01-01'")
R['R007'] = (D_, f"select s.ccn, year(d + interval 15 month) yr, d::varchar ev, 'Last full inspection '||d||'. The 15 months ended '||strftime(d + interval 15 month,'%Y-%m-%d')||'. Newest inspection of any kind in the state: '||top why, s.src_row r from std s join home h on h.{C}=s.ccn join newest n on n.st=h.State where back=1 and d + interval 15 month < top")
R['R011'] = (F_, f"select {C} ccn, year({SD}::date) yr, {SD} ev, 'Fire safety tag '||\"Deficiency Prefix\"||\"Deficiency Tag Number\"||' at level '||{SEV}||' on '||{SD} why, src_row r from fire where {SEV} between 'G' and 'L'")
R['R017'] = (I, f"select {C} ccn, 2026 yr, '' ev, 'In the chain Medicare lists as '||\"Chain Name\" why, src_row r from home where trim(\"Chain ID\")<>''")
R['R020a'] = (I, f"select {C} ccn, 2026 yr, '' ev, 'On the Special Focus Facility list' why, src_row r from home where \"Special Focus Status\"='SFF'")
R['R020b'] = (I, f"select {C} ccn, 2026 yr, '' ev, 'Candidate for the Special Focus Facility list' why, src_row r from home where \"Special Focus Status\"='SFF Candidate'")
res = {}
for m, (f, s) in R.items():
    # one row per home and event; the first source row stands for the event
    q.sql(f"create table m_{m} as select '{m}' measure, yr as year, h.State state, 'cms_ccn' number_type, ccn number, h.\"Provider Name\" \"name\", h.\"City/Town\" city, ev event, min(why) reason, '{f}' source_file, min(r) source_row from ({s}) t join home h on h.{C}=t.ccn group by all")
    res[m] = {'homes': sorted(x[0] for x in q.sql(f"select distinct number from m_{m}").fetchall()), 'rows': q.sql(f"select count(*) from m_{m}").fetchall()[0][0]}
q.sql('create table items as ' + ' union all '.join(f'select * from m_{m}' for m in R))
q.sql(f"copy (select * from items order by measure, state, \"name\", event) to '{OUT}/items_newest_files.csv' (header)")
# past copies
g = lambda k: f"read_parquet('{PQ}/{k}_*.parquet')"
Y = {}
if os.path.isdir(PQ):
    q.sql(f"create table last_list as select ccn, date, left(std,1) k, max(snap) snap from {g('cit')} group by all")
    q.sql(f"create table hc as select distinct c.ccn, left(c.date,10) d, left(c.std,1) k, ltrim(c.tag,'0') tag, c.sev, c.snap, c.snap||'/'||c.file file, min(c.row) r from {g('cit')} c join last_list l on c.ccn=l.ccn and c.date=l.date and left(c.std,1)=l.k and c.snap=l.snap group by all")
    q.sql(f"create table who as select ccn, arg_max(name,snap) \"name\", arg_max(state,snap) state from (select ccn,name,state,snap from {g('prov')} union all select ccn,name,state,snap from {g('cit')} union all select ccn,name,state,snap from {g('sum')}) group by 1")
    q.sql(f"create table sd as select ccn, left(date,10)::date d, max(snap) snap, arg_max(snap||'/'||file,snap) file, arg_max(row,snap) r from {g('sum')} where date<>'' group by 1,2")
    q.sql("create table gap as select *, lag(d) over (partition by ccn order by d) p from sd")
    q.sql(f"create table pl as select ccn,date,max(snap) snap from {g('pen')} where type='Fine' group by all")
    q.sql(f"create table fn as select p.ccn, left(p.date,10) d, try_cast(p.amt as double) amt, p.snap, p.snap||'/'||p.file file, p.row r from {g('pen')} p join pl l on p.ccn=l.ccn and p.date=l.date and p.snap=l.snap where p.type='Fine'")
    YS = {'Y002': "select ccn, d, d ev, 'Cited at level '||string_agg(distinct sev, ', ' order by sev)||' on '||d why, file, min(r) r from hc where sev between 'G' and 'L' group by ccn,d,file",
          'Y013': "select ccn, d, d ev, 'Cited for immediate jeopardy, level '||string_agg(distinct sev, ', ' order by sev)||', on '||d why, file, min(r) r from hc where sev between 'J' and 'L' group by ccn,d,file",
          'Y000': "select ccn, d, d ev, 'Cited under F600 and F609 on '||d why, max(file) file, arg_max(r,file) r from hc where tag in ('600','609') group by ccn,d having count(distinct tag)=2",
          'Y006': "select ccn, d::varchar d, p||' to '||d ev, 'Full inspections on '||p||' and '||d||'. The 15 months ended '||strftime(p + interval 15 month,'%Y-%m-%d') why, file, r from gap where d > p + interval 15 month",
          'Y004': "select ccn, d, d||' #'||r ev, 'Fine of $'||format('{:,.2f}',amt)||' dated '||d why, file, r from fn"}
    q.sql('create table yitems as ' + ' union all '.join(f"select '{m}' measure, left(d,4)::int as year, w.state, 'cms_ccn' number_type, t.ccn number, w.\"name\" \"name\", ev event, why reason, file source_file, r source_row from ({s}) t join who w using (ccn)" for m, s in YS.items()))
    q.sql(f"copy (select * from yitems order by measure, year, state, \"name\", event) to '{OUT}/items_by_year.csv' (header)")
    for m in YS:
        Y[m] = {str(y): sorted(set(v)) for y, v in q.sql(f"select year, list(" + ("number||' '||replace(event,' to ',' ')" if m == 'Y006' else 'number') + f") from yitems where measure='{m}' group by 1 order by 1").fetchall()}
    fy = {str(y): [n, round(a, 2), h] for y, n, a, h in q.sql("select left(d,4)::int, count(*), sum(amt), count(distinct ccn) from fn group by 1 order by 1").fetchall()}
    ins = {y: n for y, n in q.sql("select year(d)::varchar, count(*) from sd group by 1 order by 1").fetchall()}
json.dump({'current': {k: v['homes'] for k, v in res.items()}, 'rows': {k: v['rows'] for k, v in res.items()}, 'yearly': Y, 'fines': fy if Y else {}, 'inspections_by_year': ins if Y else {}}, open(f'{OUT}/down.json', 'w'))
print({k: (len(v['homes']), v['rows']) for k, v in res.items()}); print({m: {y: len(v) for y, v in x.items()} for m, x in Y.items()}); print(fy if Y else '')
