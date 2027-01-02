"""One past file at a time: download, count two ways, keep the rows that count, drop the file."""
import sys,json,os,subprocess,zipfile,re,csv,duckdb
sys.path.insert(0,'/home/user/atlas/docs/keys/fresh-counts'); sys.argv=sys.argv[:1]+['nh','','','','','ft.txt','']+sys.argv[1:]
K=sys.argv[8]; arg=sys.argv[9:]
os.makedirs('hist',exist_ok=True)
def get(u,p): subprocess.run(['curl','-sS','--retry','4','--max-time','280','-o',p,u],check=True)
if K=='pbj':
    q,u=arg; p=f'hist/{q}.csv'; get(u,p)
    src=open(p,encoding='cp1252',errors='strict').read(); 
    open(p+'u','w',encoding='utf-8').write(src); del src
    d=duckdb.connect(); d.sql("set memory_limit='2GB'")
    d.sql(f"create table t as select row_number() over ()+1 r,* from read_csv('{p}u',all_varchar=true,header=true,parallel=false)")
    c={x[0].upper().replace('_','').replace('RNDONADMIN','RNDON'):x[0] for x in d.sql("describe t").fetchall()}; h=lambda *n:'+'.join(f'coalesce(try_cast("{c[x.upper().replace('_','')]}" as double),0)' for x in n)
    d.sql(f"""create table v as select r,"{c['PROVNUM']}" ccn,"{c['PROVNAME']}" nm,"{c['STATE']}" st,"{c['CITY']}" city,"{c['WORKDATE']}" wd,strptime("{c['WORKDATE']}",'%Y%m%d')::date dt,try_cast("{c['MDSCENSUS']}" as double) n,round(({h('Hrs_RNDON','Hrs_RNadmin','Hrs_RN')})*100) rn,round(({h('Hrs_RNDON','Hrs_RNadmin','Hrs_RN','Hrs_LPNadmin','Hrs_LPN','Hrs_CNA','Hrs_NAtrn','Hrs_MedAide')})*100) tot from t""")
    d.sql(f"copy (select '{q}' q,r,ccn,nm,st,city,dt,n,rn/100 rn from v where n>0 and rn<800) to 'hist/low_{q}.parquet'")
    d.sql(f"copy (select '{q}' q,ccn,any_value(nm) nm,any_value(st) st,any_value(city) city,sum(tot) filter(dayofweek(dt) in(0,6))/100 wh,sum(n) filter(dayofweek(dt) in(0,6)) wn,sum(tot) filter(dayofweek(dt) not in(0,6))/100 dh,sum(n) filter(dayofweek(dt) not in(0,6)) dn,min(r) r from v where n>0 group by ccn) to 'hist/we_{q}.parquet'")
    from recount_up_rest_v0_1 import staffing
    low,we,nh=staffing(p)
    A=sorted((a,f'{b[:4]}-{b[4:6]}-{b[6:]}') for a,b,_,_ in low); B=sorted((a,str(b)) for a,b in d.sql(f"select ccn,dt from 'hist/low_{q}.parquet'").fetchall())
    C=[x[0] for x in d.sql(f"select ccn from 'hist/we_{q}.parquet' where wn>0 and dn>0 and wh*dn<dh*wn order by 1").fetchall()]
    out=dict(q=q,url=u,homes=nh,days=len(low),zero=sum(x[2]==0 for x in low),wkend=sum(x[3] for x in low),low_homes=len({x[0] for x in low}),we_homes=len(we),same_days=A==B,same_we=we==C,we_diff=sorted(set(we)^set(C))[:5])
    os.remove(p);os.remove(p+'u')
elif K=='hcris':
    y=arg[0]; z=f'hist/h{y}.zip'; get(f'https://downloads.cms.gov/FILES/HCRIS/SNF10FY{y}.ZIP',z); d=duckdb.connect(); zf=zipfile.ZipFile(z); nm={('rpt' if 'rpt' in n.lower() else 'alpha' if 'alpha' in n.lower() else 'x'):n for n in zf.namelist()}
    LL={'LESSOR','LANDLORD','LEASE','REAL ESTATE','REAL ESTATE HOLDING','PROPERTY COMPANY','BUILDING LESSOR','BUILDING OWNER','BUILDING OWNER/LESSOR','BUILDING OWNER / LESSOR'}
    import io
    rp={x[0]:x for x in csv.reader(io.TextIOWrapper(zf.open(nm['rpt']),encoding='cp1252'))}; rows={}; 
    with zf.open(nm['alpha']) as f, open(f'hist/a{y}.csv','wb') as g:
        for i,l in enumerate(f,1):
            if b'A810002' in l: g.write(str(i).encode()+b','+l)
    for x in csv.reader(open(f'hist/a{y}.csv',encoding='cp1252')): 
        rows.setdefault((x[1],x[3]),{})[x[4]]=(x[5].strip(),x[0])
    keep=[[y,rp[r][2],rp[r][5],rp[r][6],r,ln,v['00600'][0],v.get('00400',('',0))[0],v.get('00200',('',0))[0],v['00600'][1]] for (r,ln),v in rows.items() if '00600' in v and r in rp and v['00600'][0].upper() in LL]
    wide={rp[r][2] for (r,ln),v in rows.items() if '00600' in v and r in rp and re.search('REAL ?EST|REALTY|LANDLORD|LESSOR|LEASE|PROPERT|RENT|BUILDING',v['00600'][0].upper())}
    with open(f'hist/landlord_{y}.csv','w',newline='') as f: w=csv.writer(f); w.writerow('year ccn fy_begin fy_end report line business related_organization interest_holder source_row'.split()); w.writerows(keep)
    open(f'hist/r{y}.csv','wb').write(zf.read(nm['rpt']))
    l="','".join(LL); dn=d.sql(f"select distinct r.column02 from read_csv('hist/a{y}.csv',all_varchar=true,header=false,encoding='CP1252') a join read_csv('hist/r{y}.csv',all_varchar=true,header=false) r on a.column1=r.column00 where a.column4='00600' and upper(trim(a.column5)) in ('{l}')").fetchall() if False else None
    a=duckdb.connect(); open(f'hist/a{y}u.csv','w').write(open(f'hist/a{y}.csv',encoding='cp1252').read())
    dn=a.sql(f"select distinct r.column02 from read_csv('hist/a{y}u.csv',all_varchar=true,header=false) a join read_csv('hist/r{y}.csv',all_varchar=true,header=false) r on a.column1=r.column00 where a.column4='00600' and upper(trim(a.column5)) in ('{l}')").fetchall()
    out=dict(y=y,homes=len({x[2] for x in rp.values()}),landlord=len({x[1] for x in keep}),wide=len(wide),same={x[1] for x in keep}=={x[0] for x in dn}); os.remove(z); [os.remove(f'hist/{n}') for n in (f'a{y}.csv',f'a{y}u.csv',f'r{y}.csv')]
json.dump(out,open(f'hist/done_{K}_{arg[0]}.json','w')); print(out,flush=True)
