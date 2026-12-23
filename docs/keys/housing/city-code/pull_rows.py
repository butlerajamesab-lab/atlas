"""One line per city record at every place tied to a HUD address, with the city's own field names. Run after match.py, before final_v4.py.
Category codes, dates and status words only. Free text (New York notice wording, Chicago inspector comments, San Francisco item text, Austin complaint descriptions,
Boston contact addresses) and apartment, story and unit numbers are never requested.
Los Angeles and Austin need no second pull: la_*.csv and aus_*.csv already hold one line per record; aus_more.csv adds Austin's closing dates and coordinates."""
import csv,importlib.util,io,json,os,re,subprocess,urllib.parse as u
from concurrent.futures import ThreadPoolExecutor as T
CV=os.environ.get('CV_DIR','/tmp/cv'); HERE=os.path.dirname(os.path.abspath(__file__))
sp=importlib.util.spec_from_file_location('m',os.path.join(HERE,'match.py')); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
AUTH='user = "%s:%s"\n'%(os.environ['SOCRATA_KEY_ID'],os.environ['SOCRATA_KEY_SECRET'])   # on stdin, so no message or process list can show it
M=json.load(open(CV+'/match.json')); q=lambda s:"'"+s.replace("'","''")+"'"
keys=lambda c:sorted({k for l in('assisted','public housing') for h in M[f'{c}|{l}']['hits'].values() for k in h['keys']})
def curl(a,auth):
    r=subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','--compressed','--fail','-m','280']+(['-K','-'] if auth else [])+a,input=AUTH if auth else '',capture_output=True,text=True)
    if r.returncode: raise SystemExit(f'download not complete: curl exit {r.returncode}, {a[-1][:60]}')
    return r.stdout
def soc(h,i,sel,wh=None):
    d={'$select':sel,'$order':':id','$limit':500000,**({'$where':wh} if wh else {})}
    return list(csv.DictReader(io.StringIO(curl(['-G',f'https://{h}/resource/{i}.csv']+sum([['--data-urlencode',f'{a}={b}'] for a,b in d.items()],[]),True))))
chunks=lambda L,n:[L[i:i+n] for i in range(0,len(L),n)]
NY='violationid,buildingid,bin,bbl,class,ordernumber,rentimpairing,inspectiondate,novissueddate,currentstatus,currentstatusdate,violationstatus,latitude,longitude'
NN='viol_seq_no,bldg_id,bin,bbl,hzrd_clas,viol_typ_ordr_no,insp_dt,viol_appr_dt,issued_in_err,latitude,longitude'
CH='id,inspection_number,inspection_category,violation_code,violation_description,violation_date,violation_status,violation_status_date,department_bureau,address,latitude,longitude'
SF='primary_key,complaint_number,item_sequence_number,date_filed,status,receiving_division,nov_category_description,block,lot,street_number,street_name,street_suffix,zipcode,location'
CI='number_key,comp_type_desc,sub_type_desc,entered_date,data_status_display,last_updated,full_address,latitude,longitude'
PH='violationnumber,casenumber,casetype,violationdate,violationcode,violationcodetitle,violationstatus,violationresolutiondate,violationresolutioncode,address,zip,opa_account_num,opa_owner,ST_Y(the_geom) latitude,ST_X(the_geom) longitude'
jobs=[('nyc','data.cityofnewyork.us','wvxf-dwi5',NY,'buildingid in(%s)'%','.join(map(q,x))) for x in chunks(keys('nyc'),120)]
jobs+=[('nycha_rows','data.cityofnewyork.us','im9z-53hg',NN,None)]
jobs+=[('chi','data.cityofchicago.org','22u3-xenr',CH,'address in(%s)'%','.join(map(q,x))) for x in chunks(keys('chi'),120)]
jobs+=[('cin','data.cincinnati-oh.gov','cncm-znd6',CI,'full_address in(%s)'%','.join(map(q,x))) for x in chunks(keys('cin'),120)]
bl=sorted({tuple(k.split('|')[1].split('/')) for k in keys('sf')})
jobs+=[('sf','data.sf.gov','nbtm-fbw5',SF,' or '.join('(block=%s and lot=%s)'%(q(a),q(b)) for a,b in x)) for x in chunks(bl,60)]
jobs+=[('aus_more','data.austintexas.gov','6wtj-zbtb','case_id,closed_date,latitude,longitude',None),('aus_rop_more','data.austintexas.gov','cdze-ufp8','violation_case_number,registered_address,latitude,longitude',None)]
def go(j): return j[0],soc(*j[1:])
def phl(x): return 'phl',list(csv.DictReader(io.StringIO(curl(['--data-urlencode','format=csv','--data-urlencode','q=SELECT %s FROM violations WHERE address IN(%s) ORDER BY violationnumber,objectid'%(PH,','.join(map(q,x))),'https://phl.carto.com/api/v2/sql'],False))))
R={}
with T(6) as e:
    for c,rows in list(e.map(go,jobs))+list(e.map(phl,chunks(sorted({k.split('|')[0] for k in keys('phl')}),200))): R.setdefault(c,[]).extend(rows)
# keep only rows at tied places: an address text or a block and lot can hold more than the tied place
K={c:set(keys(c)) for c in('sf','phl','cin')}
R['sf']=[r for r in R['sf'] if r['street_number']+' '+m.st(r['street_name']+' '+r['street_suffix'])+'|'+r['block']+'/'+r['lot'] in K['sf']]
R['phl']=[r for r in R['phl'] if r['address']+'|'+r['opa_account_num'] in K['phl']]
R['cin']=[r for r in R['cin'] if '(' not in r['comp_type_desc']]   # other Hamilton County communities
nb=set(keys('nyc')); R['nycha_rows']=[r for r in R['nycha_rows'] if r['bldg_id'] in nb]
b=json.loads(curl(['https://data.boston.gov/api/3/action/datastore_search?'+u.urlencode({'resource_id':'800a2663-1d6a-46e7-9356-bedb70f5332c','limit':32000,'sort':'_id',
  'fields':'_id,case_no,status,status_dttm,code,description,violation_stno,violation_sthigh,violation_street,violation_suffix,violation_zip,sam_id,latitude,longitude'})],False))['result']
assert len(b['records'])==b['total'],'Boston incomplete'
kb=set(keys('bos')); R['bos']=[{k:('' if v is None else str(v)) for k,v in r.items()} for r in b['records'] if (r['violation_stno'] or '')+' '+m.st((r['violation_street'] or '')+' '+(r['violation_suffix'] or ''))+'|'+(r['sam_id'] or '') in kb]
for c,rows in sorted(R.items()):
    with open(f'{CV}/raw/rows_{c}.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['none'],lineterminator='\n'); w.writeheader(); w.writerows(rows)
    print(c,len(rows),flush=True)
