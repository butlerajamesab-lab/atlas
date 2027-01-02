"""R063 to R066. Up: csv module. Down: DuckDB. Args: folder with the five county files, output dir."""
import csv, sys, os, collections, duckdb
X, O = sys.argv[1:3]; os.makedirs(O, exist_ok=True); R = lambda f: csv.DictReader(open(f'{X}/EXTR_{f}.csv', encoding='latin-1', newline=''))
pid = lambda r: r['Major'].strip().zfill(6) + r['Minor'].strip().zfill(4)
apt = {pid(r): int(r['NbrUnits'] or 0) for r in R('AptComplex')}; roster = set(apt) | {pid(r) for r in R('Parcel') if r['PresentUse'].strip() == '38'}
st = collections.defaultdict(list)
for r in R('RPAcct_NoName'):
    if pid(r) in apt: st[pid(r)].append(r['TaxStat'].strip())
ex = {p: 'all' if set(v) == {'X'} else 'some' for p, v in st.items() if 'X' in v}
up = {'R063': (len(ex), sum(apt[p] for p in ex), sum(v == 'all' for v in ex.values()), sum(v == 'some' for v in ex.values()))}
S = collections.defaultdict(list); DW = {'13', '14', '23', '60'}
for r in R('RPSale'):
    if pid(r) in roster:
        w = set(r['SaleWarning'].split()); t = (r['ExciseTaxNbr'].strip(), pid(r))
        if w & DW or r['SaleReason'].strip() == '4': S['R064'].append(t)
        if '11' in w: S['R065'].append(t)
        if '59' in w: S['R066'].append(t)
for k, v in S.items(): up[k] = (len({a for a, _ in v}), len(v), len({b for _, b in v}))
q = duckdb.connect(); C = lambda f: f"read_csv('{X}/EXTR_{f}.csv',header=true,all_varchar=true,quote='\"',escape='\"',encoding='latin-1')"
P = "lpad(trim(\"Major\"),6,'0')||lpad(trim(\"Minor\"),4,'0')"
q.sql(f"create table a as select {P} p,* from {C('AptComplex')}; create table pa as select {P} p,* from {C('Parcel')}; create table t as select {P} p,* from {C('RPAcct_NoName')} where {P} in (select p from a); create table l as select trim(LUType) y,trim(LUItem) i,trim(LUDescription) d from {C('LookUp')}")
q.sql(f"create table s as select {P} p, string_split_regex(trim(coalesce(SaleWarning,'')),'\\s+') w, * from {C('RPSale')} where {P} in (select p from a union select p from pa where trim(PresentUse)='38')")
dn = {'R063': q.sql("select count(*),sum(u),sum((n=x)::int),sum((n>x)::int) from (select p,any_value(NbrUnits::int) u,count(*) n,count(*) filter (where trim(TaxStat)='X') x from t join a using(p) group by p) where x>0").fetchall()[0]}
W = {'R064': "(list_has_any(w,['13','14','23','60']) or trim(SaleReason)='4')", 'R065': "list_contains(w,'11')", 'R066': "list_contains(w,'59')"}
for k, w in W.items(): dn[k] = q.sql(f"select count(distinct trim(ExciseTaxNbr)),count(*),count(distinct p) from s where {w}").fetchall()[0]
for k in up: print(k, up[k], dn[k], 'AGREE' if tuple(map(int, up[k])) == tuple(map(int, dn[k])) else 'DIFFER')
q.sql(f"copy (select 'R063' measure, 'King County parcel number' number_type, p \"number\", trim(any_value(ComplexDescr)) \"name\", trim(any_value(Address)) address, any_value(NbrUnits) units, count(*) accounts, count(*) filter (where trim(TaxStat)='X') exempt_accounts, string_agg(distinct trim(TaxValReason),' ') filter (where trim(TaxStat)='X') county_reason_codes, any_value(BillYr) bill_year from t join a using(p) group by p having count(*) filter (where trim(TaxStat)='X')>0 order by 3) to '{O}/R063-apartment-complexes-with-an-exempt-account.csv' (header)")
for k, w in W.items(): q.sql(f"""copy (select '{k}' measure, right(trim(DocumentDate),4) "year", 'King County excise tax number' number_type, trim(ExciseTaxNbr) "number", s.p parcel, trim(a.ComplexDescr) complex_name, trim(a.Address) address, a.NbrUnits units, trim(DocumentDate) document_date, SalePrice sale_price, trim(SellerName) seller_as_printed, trim(BuyerName) buyer_as_printed, (select string_agg(d,' | ') from l where y='7' and list_contains(s.w,i)) county_warning_words, (select any_value(d) from l where y='5' and i=trim(s.SaleReason)) county_reason_words, 'EXTR_RPSale.csv posted 2026-12-25' source_file from s left join a using(p) where {w} order by 2,4,5) to '{O}/{k}-sales.csv' (header)""")
