import json,os,subprocess,math,collections,csv,io,importlib.util,urllib.parse as u
sp=importlib.util.spec_from_file_location('m',os.path.join(os.path.dirname(os.path.abspath(__file__)),'match.py')); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
from concurrent.futures import ThreadPoolExecutor as T
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
A=['-K','-']; AUTH='user = "%s:%s"\n'%(os.environ['SOCRATA_KEY_ID'],os.environ['SOCRATA_KEY_SECRET'])   # the key goes in on stdin, so no error message or process list can show it
def c(url,a=[]):
    r=subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','--compressed','--fail','-m','280']+a+[url],input=AUTH,capture_output=True,text=True); assert r.returncode==0,('download not complete',r.returncode,url[:80]); return r.stdout
S=lambda h,i,sel,grp=None:c('https://%s/resource/%s.csv?'%(h,i)+u.urlencode({'$select':sel,'$limit':2000000,**({'$group':grp} if grp else {})}),A)
J={'sf':lambda:S('data.sf.gov','nbtm-fbw5','street_number,street_name,street_suffix,block,lot,location,count(*) as n','street_number,street_name,street_suffix,block,lot,location'),
'aus1':lambda:S('data.austintexas.gov','6wtj-zbtb','address,parcelid,latitude,longitude'),'aus2':lambda:S('data.austintexas.gov','cdze-ufp8','registered_address,latitude,longitude'),
'phl':lambda:c('https://phl.carto.com/api/v2/sql?'+u.urlencode({'format':'csv','q':'SELECT address,opa_account_num,avg(ST_Y(the_geom)) la,avg(ST_X(the_geom)) lo FROM violations GROUP BY 1,2'})),
'bos':lambda:c('https://data.boston.gov/api/3/action/datastore_search?resource_id=800a2663-1d6a-46e7-9356-bedb70f5332c&limit=32000&fields=violation_stno,violation_street,violation_suffix,sam_id,latitude,longitude')}
with T(5) as e: R=dict(zip(J,e.map(lambda k:J[k](),J)))
P=collections.defaultdict(dict); dr=lambda k:csv.DictReader(io.StringIO(R[k])); f=lambda c,k,a,b:P[c].__setitem__(k,(float(a),float(b))) if a and b and float(a) else None
import re
CNT=lambda h,i:int(json.loads(c('https://%s/resource/%s.json?'%(h,i)+u.urlencode({'$select':'count(*) as n'}),A))[0]['n'])
got={'sf':sum(int(r['n']) for r in dr('sf')),'aus1':sum(1 for _ in dr('aus1')),'aus2':sum(1 for _ in dr('aus2'))}
want={'sf':CNT('data.sf.gov','nbtm-fbw5'),'aus1':CNT('data.austintexas.gov','6wtj-zbtb'),'aus2':CNT('data.austintexas.gov','cdze-ufp8')}
bj=json.loads(R['bos'])['result']; got['bos']=len(bj['records']); want['bos']=bj['total']
assert got==want,('incomplete',got,want); print('rows complete',got)
for r in dr('sf'):
    g=re.findall(r'-?\d+\.\d+',r['location'] or '')
    if len(g)>1: f('sf',r['street_number']+' '+m.st(r['street_name']+' '+r['street_suffix'])+'|'+r['block']+'/'+r['lot'],*(sorted(map(float,g),reverse=True)))
for r in dr('aus1'): f('aus','CASES:'+r['address']+'|'+r['parcelid'],r['latitude'],r['longitude'])
for r in dr('aus2'): f('aus','ROP:'+r['registered_address'],r['latitude'],r['longitude'])
for r in dr('phl'): f('phl',r['address']+'|'+r['opa_account_num'],r['la'],r['lo'])
for r in json.loads(R['bos'])['result']['records']: f('bos',(r['violation_stno'] or '')+' '+m.st((r['violation_street'] or '')+' '+(r['violation_suffix'] or ''))+'|'+(r['sam_id'] or ''),r['latitude'],r['longitude'])
M=json.load(open(CV+'/match.json'))
for ct in('sf','bos','phl','aus'):
  for l in('assisted','public housing'):
    D=collections.Counter()
    for h in M[f'{ct}|{l}']['hits'].values():
        p=[P[ct][k] for k in h['keys'] if k in P[ct]]
        if not p: D['no city coordinates']+=1;continue
        if h['lat'] is None or h['lon'] is None: D['no HUD coordinates']+=1;continue
        x=min(math.hypot((h['lat']-a)*111320,(h['lon']-b)*111320*math.cos(math.radians(a))) for a,b in p)
        D['<=100 m' if x<=100 else '<=250 m' if x<=250 else '<=1 km' if x<=1000 else '>1 km']+=1
    print(ct,l,len(M[f'{ct}|{l}']['hits']),dict(D))

json.dump(P,open(CV+'/raw/lookup_city_coordinates.json','w'))
