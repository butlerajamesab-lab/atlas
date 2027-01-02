"""R026 by year. Args: folder (sdYYYY.json, pYYYYQ.json), FDA folder, output folder. Up plain Python, down DuckDB; same author."""
import json,sys,zipfile,io,csv,collections,os,duckdb,re
W,X,O=sys.argv[1:4]
def p11(v):
    a,b,c=v.split('-'); return a.zfill(5)+b.zfill(4)+c.zfill(2)
F={}
for z in ('ndc_excluded.zip','ndctext.zip'):   # listed file read last, so it wins
    Z=zipfile.ZipFile(f'{X}/{z}'); N={n.lower():n for n in Z.namelist()}
    L=lambda n:list(csv.DictReader(io.StringIO(Z.read(n).decode('cp1252','replace')),delimiter='\t'))
    pr=next(v for k,v in N.items() if 'product' in k); pk=next(v for k,v in N.items() if 'package' in k)
    P={r['PRODUCTID']:r for r in L(pr)}
    for r in L(pk):
        q=P.get(r['PRODUCTID'])
        if q and r['NDCPACKAGECODE'].count('-')==2: F[p11(r['NDCPACKAGECODE'])]=q
S={k:v for k,v in F.items() if v.get('DEASCHEDULE') in('CII','CIII','CIV','CV')}
d=duckdb.connect(); d.execute("set memory_limit='2GB'"); d.execute("create table f(ndc varchar,sch varchar,nm varchar,sub varchar)")
d.executemany("insert into f values(?,?,?,?)",[(k,v['DEASCHEDULE'],v['PROPRIETARYNAME'],v['NONPROPRIETARYNAME']) for k,v in S.items()])
rows=[];T=[]
for y in range(2019,2026):
    R=json.load(open(f'{W}/sd{y}.json')); qs=[q for q in '1234' if len(json.load(open(f'{W}/p{y}{q}.json')))]
    have={(r['ndc'],q) for q in qs for r in json.load(open(f'{W}/p{y}{q}.json')) if 'ndc' in r}
    c=collections.Counter();nm={};allc=set();m=set()
    for r in R:
        if str(r['suppression_used']).lower()=='true' or r['number_of_prescriptions'] in(None,''): continue
        k=(r['ndc'],str(r['quarter']))
        m.add(k[1])
        if k[1] not in qs or k[0] not in S: continue
        allc.add(k)
        if k not in have: c[k]+=int(float(r['number_of_prescriptions'])); nm[k]=r['product_name'].strip()
    pu=' union all '.join(f"select ndc,'{q}' q from read_json('{W}/p{y}{q}.json',columns={{ndc:'VARCHAR'}})" for q in qs)
    dn={(a,b):int(n) for a,b,n in d.execute(f"select s.ndc::varchar a,s.quarter::varchar b,sum(s.number_of_prescriptions::double) from read_json('{W}/sd{y}.json',maximum_object_size=200000000) s join f on f.ndc=s.ndc::varchar where s.suppression_used::varchar<>'true' and s.number_of_prescriptions is not null and s.quarter::varchar in ({','.join(repr(q) for q in qs)}) and not exists(select 1 from ({pu}) p where p.ndc=s.ndc::varchar and p.q=s.quarter::varchar) group by 1,2").fetchall()}
    T.append([y,len(c),sum(c.values()),len(allc),''.join(qs),'agree' if dict(c)==dn else 'DIFFER',len(dn),sum(dn.values())]); print(*T[-1],'Medicaid quarters',sorted(m))
    top=collections.Counter()
    for (a,b),n in c.items(): top[S[a]['NONPROPRIETARYNAME'][:30]]+=n; rows.append(['R026',y,b,a,S[a]['PROPRIETARYNAME'],nm[(a,b)],S[a]['NONPROPRIETARYNAME'],S[a].get('LABELERNAME',''),S[a]['DEASCHEDULE'],n])
    print('   ',top.most_common(5))
w=csv.writer(open(O+'/R026-by-year.csv','w',newline='')); w.writerow('year,drug_code_quarters,prescriptions,out_of_controlled_code_quarters,quarters_covered,check,second_count,second_prescriptions'.split(',')); w.writerows(T)
w=csv.writer(open(O+'/R026-drug-codes-by-year.csv','w',newline='')); w.writerow('question,year,quarter,drug_code,fda_brand_name,medicaid_name,fda_ingredient,fda_labeler,fda_schedule,prescriptions'.split(',')); w.writerows(sorted(rows))
