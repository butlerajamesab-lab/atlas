import json,csv,subprocess,sys,re,os,duckdb,itertools
y=sys.argv[1]; d=json.load(open('cms_rel.json')); S={}
N={'nursing home':'Skilled Nursing Facility','hospital':'Hospital','home health':'Home Health Agency','hospice':'Hospice','health center':'Federally Qualified Health Center','rural clinic':'Rural Health Clinic'}
for k in d:
    n,_,t=k.partition(' : '); S.setdefault(n,[]).append((t,d[k][0][1]))
NM={};L={};L2={};used={}; q=duckdb.connect()
for l,n in N.items():
    L[l]=set();L2[l]=set()
    for s,cols in((' All Owners',['ASSOCIATE ID - OWNER']),(' Enrollments',['ASSOCIATE ID'])):
        c=[x for x in sorted(S[n+s]) if x[0][:4]==y and x[0][5:7]>='10']
        if not c: L[l]=None;break
        t,u=c[-1]; p=f'med/y_{y}_{l[:6].strip()}{s[1]}.csv'; subprocess.run(['curl','-sS','--retry','3','-o',p,u],check=True); used[l+s]=u.split('/')[-1]
        b=open(p,'rb').read()
        try: x=b.decode('utf-8-sig')
        except UnicodeDecodeError: x=b.decode('cp1252')
        open(p,'w').write(x)
        for r in csv.DictReader(x.splitlines()):
            i=r[cols[0]]; L[l].add(i)
            if i not in NM.setdefault(l,{}): NM[l][i]=(r.get('ORGANIZATION NAME - OWNER') or ' '.join(filter(None,(r.get('FIRST NAME - OWNER'),r.get('MIDDLE NAME - OWNER'),r.get('LAST NAME - OWNER')))) if 'ASSOCIATE ID - OWNER' in r else r['ORGANIZATION NAME'],r['ORGANIZATION NAME'],u.split('/')[-1])
        L2[l]|={r[0] for r in q.sql(f"select distinct \"{cols[0]}\" from read_csv('{p}',all_varchar=true,header=true) where \"{cols[0]}\"<>''").fetchall()}
        os.remove(p)
    if L[l]: L[l].discard(''); assert L[l]==L2[l],l
out=[[y,a,b,len(L[a]),len(L[b]),len(L[a]&L[b])] for a,b in itertools.combinations(N,2) if L[a] and L[b]]
os.makedirs('out/pairs_year',exist_ok=True)
for _,a,b,_,_,n in out:
    w=csv.writer(open(f'out/pairs_year/{a}-with-{b}-{y}.csv'.replace(' ','_'),'w',newline='')); w.writerow(['year','number_type','number',f'name_in_{a}_file',f'first_listed_at ({a})','file_1',f'name_in_{b}_file',f'first_listed_at ({b})','file_2'])
    w.writerows(sorted([y,'pecos_associate_id',i,*NM[a][i],*NM[b][i]] for i in L[a]&L[b]))
json.dump([out,used],open(f'out/py_{y}.json','w')); print(y,[(a[:7],b[:7],n) for _,a,b,_,_,n in out],{k:len(v) if v else None for k,v in L.items()})
