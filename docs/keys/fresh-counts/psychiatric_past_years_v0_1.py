"""R030-R032 by archive year. Args: folder with files, output csv. Two runs that share no counting code; same author, so not blind."""
import csv,glob,sys,duckdb,collections
D,O=sys.argv[1:3]; d=duckdb.connect(); d.execute("set memory_limit='2GB'")
def pick(y,w):
    f=sorted(glob.glob(f'{D}/{y}__*{w}*.csv')); r=[x for x in f if 'Revised' in x]; return (r or f)[0]
def rd(f): return list(csv.DictReader(open(f,encoding='utf-8-sig',errors='replace',newline='')))
def num(v):
    try: return float(v.replace(',',''))
    except ValueError: return None
def key(R,*opts):
    for o in opts:
        for k in R:
            if k.strip().lower()==o.lower(): return k
    raise KeyError(list(R)[:12])
out=[];names=[]
for y in range(2019,2027):
    S,N,F=pick(y,'State'),pick(y,'National'),pick(y,'Facility'); s,n,f=rd(S),rd(N)[0],rd(F)
    R,Q='HBIPS-2 Overall Rate Per 1000','HBIPS-3 Overall Rate Per 1000'
    nr,nq=num(n['N '+R]),num(n['N '+Q]); up={'R030':set()}
    for r in s:
        a,b=num(r['S '+R]),num(r['S '+Q])
        if (a is not None and a>nr) or (b is not None and b>nq): up['R030'].add(r['State'])
    K=key(f[0],'Facility ID','Provider Number','Provider ID','CMS Certification Number (CCN)','CCN')
    have={r[K].strip().zfill(6) for r in f}
    P=f'{D}/pos{y}.pq'; cols=[x[0] for x in d.execute(f"describe select * from read_parquet('{P}')").fetchall()]
    rows=[dict(zip(cols,r)) for r in d.execute(f"select * from read_parquet('{P}')").fetchall()]
    act=[r for r in rows if (r['PGM_TRMNTN_CD'] or '').strip() in('00','0')]
    psy=[r for r in act if (r['PRVDR_CTGRY_SBTYP_CD'] or '').strip() in('04','24','25')]
    unit=[r for r in act if r not in psy and (r['PSYCH_UNIT_SW'] or '').strip()=='Y' and (r['PSYCH_UNIT_TRMNTN_CD'] or '').strip() in('0','00')]
    up['R031']={r['PRVDR_NUM'] for r in psy if r['PRVDR_NUM'] not in have}; up['R032']={r['PRVDR_NUM'] for r in unit if r['PRVDR_NUM'] not in have}
    # down: SQL straight from the files
    c=lambda p:f"read_csv('{p}',all_varchar=true,header=true,ignore_errors=true)"
    t=lambda a,x:f"try_cast(replace({a}.\"{x}\",',','') as double)"
    dn={'R030':{r[0] for r in d.execute(f"select s.\"State\" from {c(S)} s, {c(N)} n where {t('s','S '+R)}>{t('n','N '+R)} or {t('s','S '+Q)}>{t('n','N '+Q)}").fetchall()}}
    base=f"from read_parquet('{P}') p where trim(PGM_TRMNTN_CD) in ('0','00') and not exists(select 1 from {c(F)} f where lpad(trim(f.\"{K}\"),6,'0')=p.PRVDR_NUM)"
    dn['R031']={r[0] for r in d.execute(f"select PRVDR_NUM {base} and trim(PRVDR_CTGRY_SBTYP_CD) in ('04','24','25')").fetchall()}
    dn['R032']={r[0] for r in d.execute(f"select PRVDR_NUM {base} and coalesce(trim(PRVDR_CTGRY_SBTYP_CD),'') not in ('04','24','25') and trim(PSYCH_UNIT_SW)='Y' and trim(PSYCH_UNIT_TRMNTN_CD) in ('0','00')").fetchall()}
    of={'R030':len(s),'R031':len(psy),'R032':len(unit)}
    sd,ed=s[0].get('Start Date'),s[0].get('End Date')
    for m in up:
        out.append([m,y,len(up[m]),of[m],len(dn[m]),'agree' if up[m]==dn[m] else 'DIFFER',sd,ed,nr,nq,len(have)]); print(*out[-1])
    for r in s:
        if r['State'] in up['R030']: names.append(['R030',y,r['State'],'',r['State'],'','',f"restraint {r['S '+R]} (national {nr}); seclusion {r['S '+Q]} (national {nq})",sd,ed])
    for m,L in(('R031',psy),('R032',unit)):
        for r in L:
            if r['PRVDR_NUM'] in up[m]: names.append([m,y,r['STATE_CD'],r['PRVDR_NUM'],r['FAC_NAME'],r.get('ST_ADR',''),r['CITY_NAME'],'no row in the quality file',sd,ed])
w=csv.writer(open(O+'/R030-R032-by-year.csv','w',newline='')); w.writerow('question,edition_year,count,out_of,second_count,check,care_start,care_end,national_restraint,national_seclusion,facilities_in_quality_file'.split(',')); w.writerows(out)
w=csv.writer(open(O+'/R030-R032-names-by-year.csv','w',newline='')); w.writerow('question,edition_year,state,medicare_number,name,address,city,what_the_file_shows,care_start,care_end'.split(',')); w.writerows(names)
