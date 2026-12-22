import json,os,subprocess,urllib.parse as u,math,csv,io,collections,re
from concurrent.futures import ThreadPoolExecutor as T
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
A=['-K','-']; AUTH='user = "%s:%s"\n'%(os.environ['SOCRATA_KEY_ID'],os.environ['SOCRATA_KEY_SECRET'])   # the key goes in on stdin, so no error message or process list can show it
M=json.load(open(CV+'/match.json')); q=lambda s:"'"+s.replace("'","''")+"'"
def soc(h,i,sel,wh,grp):
    r=subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','--fail','-m','90']+A+['-G','https://%s/resource/%s.json'%(h,i)]+sum([['--data-urlencode',f'{a}={b}'] for a,b in(('$select',sel),('$where',wh),('$group',grp),('$limit','50000'))],[]),input=AUTH,capture_output=True,text=True).stdout
    j=json.loads(r); assert isinstance(j,list),str(j)[:300]; return j
def chunks(L,n): return [L[i:i+n] for i in range(0,len(L),n)]
keys=lambda c:sorted({k for l in('assisted','public housing') for h in M[f'{c}|{l}']['hits'].values() for k in h['keys']})
jobs=[]
for x in chunks(keys('nyc'),250): jobs.append(('nyc','data.cityofnewyork.us','wvxf-dwi5','buildingid as k,violationstatus as s,class as cl,count(*) as n,max(inspectiondate) as mx,avg(latitude::number) as la,avg(longitude::number) as lo','buildingid in(%s)'%','.join(map(q,x)),'buildingid,violationstatus,class'))
for x in chunks(keys('chi'),120): jobs.append(('chi','data.cityofchicago.org','22u3-xenr','address as k,violation_status as s,count(*) as n,max(violation_date) as mx,avg(latitude::number) as la,avg(longitude::number) as lo','address in(%s)'%','.join(map(q,x)),'address,violation_status'))
for x in chunks(keys('cin'),120): jobs.append(('cin','data.cincinnati-oh.gov','cncm-znd6','full_address as k,data_status_display as s,count(*) as n,max(entered_date) as mx,avg(latitude::number) as la,avg(longitude::number) as lo','full_address in(%s) and comp_type_desc not like \'%%(%%\''%','.join(map(q,x)),'full_address,data_status_display'))
R=collections.defaultdict(list)
with T(5) as e:
    for j,rows in zip(jobs,e.map(lambda j:soc(*j[1:]),jobs)): R[j[0]]+=rows
json.dump(R,open(CV+'/raw/lookup_tied_rows.json','w'))
def dist(a,b,c,d): return math.hypot((a-c)*111320,(b-d)*111320*math.cos(math.radians(a)))
for c in('nyc','chi','cin'):
    P={};S=collections.defaultdict(collections.Counter)
    for r in R[c]:
        S[r['k']][r.get('s','(blank)')]+=int(r['n'])
        if r.get('la'): P[r['k']]=(float(r['la']),float(r['lo']))
    for l in('assisted','public housing'):
        D=collections.Counter(); st=collections.Counter(); w=0; far=[]
        for pid,h in M[f'{c}|{l}']['hits'].items():
            if any(S[k] for k in h['keys']): w+=1
            for k in h['keys']: st.update(S[k])
            p=[P[k] for k in h['keys'] if k in P]
            if not p: D['no city coordinates']+=1; continue
            m=min(dist(h['lat'],h['lon'],*x) for x in p) if h['lat'] else None
            D['no HUD coordinates' if m is None else '<=100 m' if m<=100 else '<=250 m' if m<=250 else '<=1 km' if m<=1000 else '>1 km']+=1
        print(c,l,'tied',len(M[f'{c}|{l}']['hits']),'with a violation',w,'records',sum(st.values()),dict(st.most_common(6)),dict(D))
