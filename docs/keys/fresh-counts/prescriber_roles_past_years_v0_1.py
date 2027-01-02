"""R024 by year, and the role list for R025. Args: owner dir, ppef csv, hospital citations csv, hospital key json, nursing home parquet dir, out dir, year, [partd csv]."""
import csv,sys,json,collections,duckdb
D,PF,HC,HK,PQ,O,y=sys.argv[1:8]; PD=sys.argv[8] if len(sys.argv)>8 else f'{D}/partd_{y}.csv'
def rows(p):
    try: open(p,encoding='utf-8-sig').read(); e='utf-8-sig'
    except UnicodeDecodeError: e='cp1252'
    return csv.DictReader(open(p,encoding=e,newline=''))
TG=json.load(open(HK))['drug_tags']; TG=set(TG); NT=['0605','0755','0756','0757','0758','0759','0760','0761']
q=duckdb.connect(); q.execute("set memory_limit='3GB'")
cols=[x[0] for x in q.execute(f"describe select * from '{PQ}/cit_{y}.parquet'").fetchall()]; cc=next(c for c in cols if 'CCN' in c.upper() or 'PROVIDER NUMBER' in c.upper()); tc=next(c for c in cols if 'tag' in c.lower())
NV=max(x[0] for x in q.execute(f"select distinct snap from '{PQ}/cit_{y}.parquet' where snap like '{y}-11%'").fetchall()); print('citation edition',NV)
T=f"lpad(regexp_replace(\"{tc}\",'[^0-9]','','g'),4,'0')"
cited={('nh',a) for a,b in q.execute(f"select distinct \"{cc}\",\"{tc}\" from '{PQ}/cit_{y}.parquet' where snap='{NV}'").fetchall() if ''.join(ch for ch in str(b) if ch.isdigit()).zfill(4) in NT}
cited|={('h',r['CCN']) for r in csv.DictReader(open(HC,encoding='utf-8',errors='replace',newline='')) if r['Deficiency Tag'] in TG and r['Survey Date']<=f'{y}-12-31'}
st={r['Prscrbr_NPI']:r['Prscrbr_State_Abrvtn'] for r in csv.DictReader(open(PD,encoding='utf-8',errors='replace',newline=''))}
pac=collections.defaultdict(set)
for r in csv.DictReader(open(PF,encoding='utf-8',errors='replace',newline='')):
    if r['NPI'] in st: pac[r['PECOS_ASCT_CNTL_ID']].add(r['NPI'])
FL=[('snf','nh'),('hospital','h')]; enr={r['ENROLLMENT ID']:(k,r['CCN'][:6]) for f,k in FL for r in rows(f'{D}/{f}_e_{y}.csv')}
up=set(); det=set(); roles=collections.defaultdict(set)
import os
for f in('snf','hospital','hha','hospice','rhc','fqhc'):
    if not os.path.exists(f'{D}/{f}_o_{y}.csv'): continue
    for r in rows(f'{D}/{f}_o_{y}.csv'):
        for n in pac.get(r['ASSOCIATE ID - OWNER'],()):
            roles[n].add(f); e=enr.get(r['ENROLLMENT ID'])
            if f in('snf','hospital') and e in cited: up.add((n,*e,r['ROLE TEXT - OWNER'])); det.add((y,st[n],n,' '.join(filter(None,(r['FIRST NAME - OWNER'],r['LAST NAME - OWNER']))),r['ROLE TEXT - OWNER'],'nursing home' if f=='snf' else 'hospital',e[1],r['ORGANIZATION NAME']))
C=lambda p,x='':f"read_csv('{p}',header=true,all_varchar=true,quote='\"',escape='\"'{x})"
for f,_ in FL:
    for t in 'oe':
        p=f'{D}/{f}_{t}_{y}.csv'
        try: q.execute(f"create table {f}_{t} as select * from {C(p)}")
        except duckdb.Error: q.execute(f"create table {f}_{t} as select * from {C(p,",encoding='latin-1'")}")
q.execute(f"create table pd as select distinct Prscrbr_NPI n from {C(PD)}"); q.execute(f"create table br as select distinct PECOS_ASCT_CNTL_ID a,NPI n from {C(PF)} semi join pd on pd.n=NPI")
q.execute(f"create table ct as select distinct 'nh' k,\"{cc}\" c from '{PQ}/cit_{y}.parquet' where snap='{NV}' and {T} in ({','.join(repr(t) for t in NT)}) union select distinct 'h',CCN from {C(HC)} where \"Deficiency Tag\" in ({','.join(repr(t) for t in TG)}) and \"Survey Date\"<='{y}-12-31'")
dn=set(q.execute(' union '.join(f"select br.n,'{k}',left(e.CCN,6),o.\"ROLE TEXT - OWNER\" from {f}_o o join {f}_e e using(\"ENROLLMENT ID\") join br on br.a=o.\"ASSOCIATE ID - OWNER\" join ct on ct.k='{k}' and ct.c=left(e.CCN,6)" for f,k in FL)).fetchall())
P={x[0] for x in up}; own={x[0] for x in up if 'OWNERSHIP INTEREST' in x[3].upper()}
res=dict(year=y,prescribers=len(P),roles=len(up),facilities=len({x[1:3] for x in up}),with_ownership_interest=len(own),washington=sum(st[n]=='WA' for n in P),check='agree' if up==dn else f'DIFFER {len(dn)}',nh=len({x[0] for x in up if x[1]=='nh'}),h=len({x[0] for x in up if x[1]=='h'}),any_role=len(roles),any_role_nh_h=sum(1 for v in roles.values() if v&{'snf','hospital'}))
print(res); json.dump(res,open(f'{O}/r024_{y}.json','w')); json.dump({n:[st[n],sorted(v)] for n,v in roles.items()},open(f'{O}/roles_{y}.json','w'))
w=csv.writer(open(f'{O}/r024_names_{y}.csv','w',newline='')); w.writerows(sorted(det))
