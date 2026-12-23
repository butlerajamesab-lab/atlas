"""Whole-table pull from a CKAN datastore, by _id order. Inspector findings, instructions and comments are not requested."""
import json,subprocess,sys,time,csv,urllib.parse as U
from concurrent.futures import ThreadPoolExecutor as T
P='_id,casefile_number,address,parcel_id,status,case_file_type,investigation_date,investigation_outcome,violation_code_section,court_date,court_decision,latitude,longitude'
H='_id,NPPRJID,RecordCreateDate,HCAD,Merged_Situs,Zip,Project_Status,Violation_Category,ViolationSubId,Ordno,ShortDescription,DeadLineDate'
L={'pit':('data.wprdc.org','70c06278-92c5-4040-ab28-17671866f81c',P),'hou':('data.houstontx.gov','1446a3ec-2633-4cf1-b15d-6dae9a07c4ed',H),'hou_old':('data.houstontx.gov','bf766fa4-f2ab-4d59-9875-45ab4229189c',H)}
k=sys.argv[1]; h,i,f=L[k]; t0=time.time(); S=20000
def q(**p):
    for a in range(5):
        r=subprocess.run(['curl','-s','-m','120',f'https://{h}/api/3/action/datastore_search?'+U.urlencode(dict(p,resource_id=i))],capture_output=True,text=True).stdout
        try:
            d=json.loads(r)
            if d.get('success'): return d['result']
        except Exception: pass
        time.sleep(3)
    raise SystemExit(k+' failed')
n0=q(limit=0)['total']; F=f.split(','); seen=set(); n=0
with T(3) as e,open(f'raw/{k}.csv','w',newline='') as o:
    w=csv.DictWriter(o,F,extrasaction='ignore'); w.writeheader()
    for d in e.map(lambda s:q(limit=S,offset=s,sort='_id',fields=f)['records'],range(0,n0,S)):
        for r in d: w.writerow(r); seen.add(r['_id']); n+=1
n1=q(limit=0)['total']
print(k,'listed',n0,'written',n,'distinct',len(seen),'listed after',n1,'seconds',round(time.time()-t0),'WHOLE' if n==len(seen)==n0==n1 else 'NOT WHOLE')
