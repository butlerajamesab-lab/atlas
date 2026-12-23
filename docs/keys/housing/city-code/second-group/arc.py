"""Whole-table pull from a city's ArcGIS layer, by object id ranges. Only named fields: no owner, inspector, contact or free-text field is requested."""
import json,subprocess,sys,time,urllib.parse as U,csv
from concurrent.futures import ThreadPoolExecutor as T
L={'cle':('https://services3.arcgis.com/dty2kHktVXHrqO8i/arcgis/rest/services/Complaint_Violation_Notices/FeatureServer/0','OBJECTID','OBJECTID,V_PERMIT_ID,FILE_DATE,RECORD_STATUS,ISSUE_DATE,ACTIVE_VIOLATION,ADDRESS,PARCEL_NUMBER,TYPE_OF_VIOLATION,OCCUPANCY_OR_USE,CE_PARENT_RECORD_ID,LON,LAT',1000,0),
'det':('https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/blight_tickets/FeatureServer/0','OBJECTID','OBJECTID,ticket_id,address,ordinance_law,disposition,agency_name,ticket_issued_date,judgment_date,amt_judgment,payment_status,zip_code,street_number,street_prefix,street_name,street_type,parcel_id,longitude,latitude',1000,0),
'lou':('https://services1.arcgis.com/79kfd2K6fskCAkyg/arcgis/rest/services/PM_SiteVisit_Violations/FeatureServer/0','ObjectId','ObjectId,B1_ALT_ID,FullAddress,PartialAddress,Longitude,Latitude,PARCEL_ID,G6A_G6_COMPL_DD,G6A_G6_STATUS,OccupancyStatus,VIOLATION_CODE,GUIDE_ITEM_STATUS,CitationAmount',1000,0),
'col':('https://maps2.columbus.gov/arcgis/rest/services/Schemas/BuildingZoning/MapServer/23','OBJECTID','OBJECTID,B1_ALT_ID,B1_PER_TYPE,B1_PER_SUB_TYPE,B1_PER_CATEGORY,B1_PARCEL_NBR,SITE_ADDRESS,B1_FILE_DD,B1_APPL_STATUS,INSP_LAST_DATE,INSP_LAST_RESULT',2000,1),
'ind':('https://gis.indy.gov/server/rest/services/OpenData/OpenData_NonSpatial/MapServer/1','OBJECTID','OBJECTID,city,zip,casenumber,casetype,casestatus,opendate,streetaddress',1000,0)}
k=sys.argv[1]; u,oid,f,step,geo=L[k]; t0=time.time()
def q(p,tries=5):
    for i in range(tries):
        r=subprocess.run(['curl','-s','-m','90',u+'/query?'+U.urlencode(dict(p,f='json'))],capture_output=True,text=True).stdout
        try:
            d=json.loads(r)
            if 'error' not in d: return d
        except Exception: pass
        time.sleep(2*(i+1))
    raise SystemExit(f'{k} failed {p}')
n0=q(dict(where='1=1',returnCountOnly='true'))['count']
ids=sorted(q(dict(where='1=1',returnIdsOnly='true'))['objectIds']); assert len(ids)==n0,(len(ids),n0)
R=[(ids[i],ids[min(i+step,len(ids))-1],len(ids[i:i+step])) for i in range(0,len(ids),step)]
def go(r):
    d=q(dict(where=f'{oid}>={r[0]} AND {oid}<={r[1]}',outFields=f,returnGeometry='true' if geo else 'false',outSR=4326,resultRecordCount=step))['features']
    if len(d)!=r[2]: d=q(dict(where=f'{oid}>={r[0]} AND {oid}<={r[1]}',outFields=f,returnGeometry='true' if geo else 'false',outSR=4326,resultRecordCount=step))['features']
    return [dict(x['attributes'],**({'LON':(x.get('geometry')or{}).get('x'),'LAT':(x.get('geometry')or{}).get('y')} if geo else {})) for x in d]
F=f.split(',')+(['LON','LAT'] if geo else []); seen=set(); n=0
with T(6) as e,open(f'raw/{k}.csv','w',newline='') as h:
    w=csv.DictWriter(h,F,extrasaction='ignore'); w.writeheader()
    for rows in e.map(go,R):
        for r in rows: seen.add(r[oid]); w.writerow(r); n+=1
n1=q(dict(where='1=1',returnCountOnly='true'))['count']
print(k,'listed',n0,'written',n,'distinct',len(seen),'listed after',n1,'seconds',round(time.time()-t0),'WHOLE' if n==len(seen)==n0==n1 else 'NOT WHOLE')
