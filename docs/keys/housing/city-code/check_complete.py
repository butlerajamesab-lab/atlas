"""Compares each raw file with the row count the city's own API reports. A short file is a cut-off download and must not be used."""
import csv,json,os,subprocess,urllib.parse as u
from concurrent.futures import ThreadPoolExecutor as T
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
A=['-K','-']; AUTH='user = "%s:%s"\n'%(os.environ['SOCRATA_KEY_ID'],os.environ['SOCRATA_KEY_SECRET'])   # the key goes in on stdin, so no error message or process list can show it
F={'nyc_buildings':('data.cityofnewyork.us','kj4p-ruqc',0),'nycha':('data.cityofnewyork.us','im9z-53hg',0),'chi':('data.cityofchicago.org','22u3-xenr',1),'la_open':('data.lacity.org','u82d-eh7z',0),'la_closed':('data.lacity.org','rken-a55j',0),'la_lahd':('data.lacity.org','cr8f-uc4j',0),
'sf':('data.sf.gov','nbtm-fbw5',1),'aus_cases':('data.austintexas.gov','6wtj-zbtb',0),'aus_rop':('data.austintexas.gov','cdze-ufp8',0),'cin':('data.cincinnati-oh.gov','cncm-znd6',1),'phl':('phl.carto.com','violations',1)}
def go(k):
    h,i,g=F[k]
    url='https://phl.carto.com/api/v2/sql?'+u.urlencode({'q':'select count(*) n from violations'}) if k=='phl' else 'https://%s/resource/%s.json?'%(h,i)+u.urlencode({'$select':'count(*) as n'})
    j=json.loads(subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','--fail','-m','90']+([] if k=='phl' else A)+[url],input=AUTH,capture_output=True,text=True,check=True).stdout)
    want=int((j['rows'] if k=='phl' else j)[0]['n'])
    rows=csv.DictReader(open(CV+f'/raw/{k}.csv',encoding='utf-8',errors='replace')); have=sum(int(r['n']) if g else 1 for r in rows)
    return k,have,want
def count(h,i): return int(json.loads(subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','--fail','-m','90']+A+['https://%s/resource/%s.json?'%(h,i)+u.urlencode({'$select':'count(*) as n'})],input=AUTH,capture_output=True,text=True,check=True).stdout)[0]['n'])
bad=0; SRC={}
# A city can be reloading its file while it is read (Cincinnati, 2026-12-22 19:08 UTC: 774,879 rows, then 627,696). Its live count is then short too,
# so each file is also held against the last committed pull. More than 2 percent fewer rows stops the run.
LAST=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'city_code_recount_v3_output.json')))['source_rows']
# Cincinnati's lower count stands: 774,879 rows on 2026-12-22 18:23 UTC, 627,696 from 19:03 UTC, and still 627,696 on 2026-12-23 03:48 UTC. All but 0.7 percent of the
# address, type and status combinations of the first file are in the second, and the loss sits in the combinations that held many rows, so the city took rows out, not places.
LAST['cin']=627696
with T(4) as e:
    for k,h,w in e.map(go,F):
        SRC[k]=h; d=h-w; ok=abs(d)<=w*0.0005 and h>=LAST[k]*0.98; bad+=not ok; print(f'{k:14} file {h:9} city now {w:9} difference {d:6} {"ok" if ok else "SHORT: cut off, or the city is reloading it (last pull %d)"%LAST[k]}',flush=True)
if not bad:   # the published totals of this pull, kept with the raw files for the key
    SRC['bos']=len(json.load(open(CV+'/raw/bos.json'))['result']['records']); SRC['nyc_violations']=count('data.cityofnewyork.us','wvxf-dwi5')
    json.dump(SRC,open(CV+'/raw/lookup_source_rows.json','w'),indent=1,sort_keys=True); print('nyc_violations published',SRC['nyc_violations'])
raise SystemExit(bad)
