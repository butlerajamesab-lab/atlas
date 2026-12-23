# address-level counts from each city's own API. No free text, no apartment numbers, no contact fields are requested.
import os,subprocess,sys,time,urllib.parse as u,json
from concurrent.futures import ThreadPoolExecutor as T
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
A=['-K','-']; AUTH='user = "%s:%s"\n'%(os.environ['SOCRATA_KEY_ID'],os.environ['SOCRATA_KEY_SECRET'])   # the key goes in on stdin, so no error message or process list can show it
S=lambda h,i,sel,grp:('https://%s/resource/%s.csv?'%(h,i)+u.urlencode({'$select':sel+',count(*) as n','$group':grp,'$order':grp,'$limit':2000000}),A)
P=lambda h,i,sel:('https://%s/resource/%s.csv?'%(h,i)+u.urlencode({'$select':sel,'$order':':id','$limit':2000000}),A)
J={'nyc_buildings':P('data.cityofnewyork.us','kj4p-ruqc','buildingid,boroid,housenumber,lowhousenumber,highhousenumber,streetname,zip,block,lot,bin,recordstatus'),
'chi':S('data.cityofchicago.org','22u3-xenr','address,violation_status','address,violation_status'),
'la_open':P('data.lacity.org','u82d-eh7z','apno,stno,predir,stname,suffix,zip,prclid,aptype,adddttm,stat,stsub,postdir'),
'la_closed':P('data.lacity.org','rken-a55j','apno,stno,predir,stname,suffix,zip,prclid,aptype,adddttm,stat,stsub,postdir'),
'la_lahd':P('data.lacity.org','cr8f-uc4j','apn,address,violationtype,violations_cited,violations_cleared,criscase,casetype,opendate,closedate'),
'sf':S('data.sf.gov','nbtm-fbw5','block,lot,street_number,street_name,street_suffix,zipcode,status','block,lot,street_number,street_name,street_suffix,zipcode,status'),
'aus_cases':P('data.austintexas.gov','6wtj-zbtb','case_id,status,house_number,street_name,address,zip_code,opened_date,case_type,parcelid'),
'aus_rop':P('data.austintexas.gov','cdze-ufp8','rop_registration_number,registered_address,registration_status,zip_code,violation_case_number,violation_case_date,parcelid'),
'cin':S('data.cincinnati-oh.gov','cncm-znd6','full_address,comp_type_desc,data_status_display','full_address,comp_type_desc,data_status_display'),
'phl':('https://phl.carto.com/api/v2/sql?'+u.urlencode({'format':'csv','q':'SELECT address,zip,opa_account_num,violationstatus,count(*) n FROM violations GROUP BY 1,2,3,4'}),[]),
'hud_mf_geo_info':('https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services?f=json',[])}
def go(k):
    t=time.time();url,a=J[k]
    r=subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','--fail','-m','280','-o',CV+f'/raw/{k}.csv','-w','%{http_code} %{size_download}']+a+[url],input=AUTH,capture_output=True,text=True).stdout
    return k,r,round(time.time()-t)
with T(6) as e:
    for x in e.map(go,J): print(*x,flush=True)
