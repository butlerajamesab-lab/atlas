import os,json,subprocess,urllib.parse as u,csv
from concurrent.futures import ThreadPoolExecutor as T
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
B='https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/'
FC={'nyc':['36005','36047','36061','36081','36085'],'chi':['17031'],'la':['06037'],'sf':['06075'],'bos':['25025'],'phl':['42101'],'aus':['48453','48491'],'cin':['39061']}
def q(s,where,f,off):
    d=dict(where=where,outFields=f,returnGeometry='false',orderByFields='OBJECTID',resultOffset=off,resultRecordCount=1000,f='json')
    r=subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','-m','60',B+s+'/FeatureServer/0/query?'+u.urlencode(d)],capture_output=True,text=True).stdout
    return json.loads(r)
def run(a):
    k,s,f=a;w=' OR '.join("(STATE2KX='%s' AND CNTY2KX='%s')"%(x[:2],x[2:]) for x in FC[k]) ; o=[];off=0
    while 1:
        j=q(s,w,f,off)
        if 'error' in j: raise SystemExit(str(j['error'])[:300])
        o+=[x['attributes'] for x in j['features']];off+=1000
        if not j.get('exceededTransferLimit'): break
    return k,s,o
A=[(k,'MULTIFAMILY_PROPERTIES_ASSISTED','PROPERTY_ID,STD_ADDR,STD_CITY,STD_ZIP5,LAT,LON,LVL2KX') for k in FC]+[(k,'Public_Housing_Buildings','PARTICIPANT_CODE,DEVELOPMENT_CODE,NATIONAL_BLDG_ID,STD_ADDR,STD_CITY,STD_ZIP5,LAT,LON,LVL2KX,TOTAL_DWELLING_UNITS') for k in FC]
R={}
with T(6) as e:
    for k,s,o in e.map(run,A): R[k+'|'+s]=o; print(k,s,len(o) if isinstance(o,list) else o)
json.dump(R,open(CV+'/raw/hud_geo.json','w'))
