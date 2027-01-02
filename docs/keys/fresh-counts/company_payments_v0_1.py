"""R025. Args: work dir, output dir, 'up' or 'down' or 'compare'."""
import csv, sys, json, collections, duckdb
W, O, mode = sys.argv[1:4]; M = W + '/med'; F = ('snf', 'hospital', 'hha', 'hospice', 'rhc', 'fqhc'); P = W + '/op/OP_DTL_GNRL_PGYR2024_P06302026_06032026.csv'
enc = lambda p: 'utf-8-sig' if not p.endswith(('_o.csv', '_e.csv', 'ppef.csv')) else 'latin-1'
rows = lambda p: csv.DictReader(open(p, encoding=enc(p), newline=''))
if mode == 'up':
    st = {r['Prscrbr_NPI']: r['Prscrbr_State_Abrvtn'] for r in rows(W + '/x/partd.csv')}
    pac = collections.defaultdict(set)
    for r in rows(M + '/ppef.csv'):
        if r['NPI'] in st: pac[r['PECOS_ASCT_CNTL_ID']].add(r['NPI'])
    role = collections.defaultdict(set)
    for f in F:
        for r in rows(f'{M}/{f}_o.csv'):
            for n in pac.get(r['ASSOCIATE ID - OWNER'], ()): role[n].add(f)
    n, a = collections.Counter(), collections.Counter()
    with open(P, encoding='utf-8', newline='') as fh:
        r = csv.reader(fh); h = next(r); i, j = h.index('Covered_Recipient_NPI'), h.index('Total_Amount_of_Payment_USDollars')
        for x in r:
            if x[i] in role: n[x[i]] += 1; a[x[i]] += round(float(x[j]) * 100)
    json.dump({k: [st[k], n[k], a[k], sorted(role[k])] for k in role}, open(W + '/r025_up.json', 'w'))
elif mode == 'down':
    q = duckdb.connect(W + '/r025.db'); q.sql("set preserve_insertion_order=false"); C = lambda p, e='': f"read_csv('{p}',header=true,all_varchar=true,quote='\"',escape='\"'{e})"
    q.sql(f"create or replace table pd as select Prscrbr_NPI npi, Prscrbr_State_Abrvtn state, concat_ws(' ',Prscrbr_First_Name,Prscrbr_Last_Org_Name) name, Prscrbr_City city, Prscrbr_Type specialty, Tot_Clms claims from {C(W+'/x/partd.csv')}")
    u = ' union all '.join(f"select '{f}' facility_type, \"ASSOCIATE ID - OWNER\" a, \"ORGANIZATION NAME\" facility, \"ROLE TEXT - OWNER\" role, \"ASSOCIATION DATE - OWNER\" since from m.{f}_o" for f in F); q.sql(f"attach '{M}/m.db' as m (read_only)")
    q.sql(f"create or replace table ro as with b as (select distinct PECOS_ASCT_CNTL_ID a, NPI npi from m.ppef) select distinct pd.*, o.facility_type, o.facility, o.role, o.since from ({u}) o join b using(a) join pd using(npi)")
    q.sql(f"create or replace table pay as select Covered_Recipient_NPI npi, Record_ID record_id, Date_of_Payment paid_on, Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name company, Total_Amount_of_Payment_USDollars::decimal(14,2) amount, Nature_of_Payment_or_Transfer_of_Value nature, Form_of_Payment_or_Transfer_of_Value form, Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_1 product, Recipient_City city, Recipient_State recipient_state from {C(P)} where Covered_Recipient_NPI in (select npi from ro)")
else:
    q = duckdb.connect(W + '/r025.db', read_only=True); U = json.load(open(W + '/r025_up.json'))
    dn = {n: [s, c, int(a * 100), list(t)] for n, s, c, a, t in q.sql("select npi, any_value(state), (select count(*) from pay where pay.npi=ro.npi), coalesce((select sum(amount) from pay where pay.npi=ro.npi),0), list_sort(list(distinct facility_type)) from ro group by npi").fetchall()}
    print('AGREE' if U == dn else 'DIFFER', len(U), len(dn), [(k, U.get(k), dn.get(k)) for k in set(U) | set(dn) if U.get(k) != dn.get(k)][:4])
    T = lambda v: (len(v), sum(x[1] > 0 for x in v), sum(x[1] for x in v), sum(x[2] for x in v) / 100)
    print('all', T(list(U.values())))
    for s in ('WA', 'NV', 'FL', 'NY'): print(s, T([x for x in U.values() if x[0] == s]))
    by = collections.Counter(x[0] for x in U.values() if x[1]); json.dump(by, open(W + '/r025_state.json', 'w'))
    import os; os.makedirs(O + '/prescribers', exist_ok=True)
    q.sql(f"copy (select 'R025' measure, 2024 as \"year\", ro1.state, 'NPI' number_type, p.npi \"number\", ro1.name, ro1.specialty, ro1.roles, p.record_id, p.paid_on, p.company, p.amount, p.nature, p.form, p.product, p.recipient_state from pay p join (select npi, any_value(state) state, any_value(name) name, any_value(specialty) specialty, string_agg(distinct role||' at '||facility,' | ' order by role||' at '||facility) roles from ro group by 1) ro1 using(npi) order by 3,5,10) to '{O}/prescribers/R025-company-payments-to-prescribers-with-a-facility-role.csv.gz' (header)")
