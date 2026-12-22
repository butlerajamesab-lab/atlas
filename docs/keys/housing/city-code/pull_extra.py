"""The three raw files that pull.py and geo.py don't fetch: Boston's violations, New York's NYCHA violations, and HUD's property list cut to the set's states.
Run: python3 -I pull_extra.py <HUD MF-Properties-with-Assistance-Sec8-Contracts1.xlsx> [output folder]
The HUD workbook is the one the housing bundles already use (its download address and sha256 are in the housing bundles' source list)."""
import csv,json,os,subprocess,sys,urllib.parse as u
import openpyxl
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
xlsx=sys.argv[1]; out=sys.argv[2] if len(sys.argv)>2 else CV+'/raw'
A=['-K','-']; AUTH='user = "%s:%s"\n'%(os.environ['SOCRATA_KEY_ID'],os.environ['SOCRATA_KEY_SECRET'])   # the key goes in on stdin, so no error message or process list can show it
def get(url,a=[]): return subprocess.run(['curl','-sS','--retry','4','--retry-all-errors','--fail','-m','280']+a+[url],input=AUTH,capture_output=True,text=True,check=True).stdout
# Boston: no contact or free-text columns are requested
b=get('https://data.boston.gov/api/3/action/datastore_search?'+u.urlencode({'resource_id':'800a2663-1d6a-46e7-9356-bedb70f5332c','limit':32000,
  'fields':'case_no,status,status_dttm,code,violation_stno,violation_sthigh,violation_street,violation_suffix,violation_city,violation_zip,sam_id'}))
j=json.loads(b)['result']; assert len(j['records'])==j['total'],('Boston incomplete',len(j['records']),j['total'])
open(os.path.join(out,'bos.json'),'w').write(b); print('bos',j['total'])
n=get('https://data.cityofnewyork.us/resource/im9z-53hg.csv?'+u.urlencode({'$select':'viol_seq_no,bldg_id,bin,hzrd_clas,insp_dt,issued_in_err','$limit':100000}),A)
open(os.path.join(out,'nycha.csv'),'w').write(n); print('nycha',n.count('\n')-1)
rows=openpyxl.load_workbook(xlsx,read_only=True).active.iter_rows(values_only=True); H=next(rows); g=lambda r,k:str(r[H.index(k)] if r[H.index(k)] is not None else '').strip()
C=['property_id','property_name_text','address_line1_text','address_line2_text','city_name_text','state_code','zip_code','county_name_text','property_total_unit_count']; k=0
with open(os.path.join(out,'hud_mf.csv'),'w',newline='') as f:
    w=csv.writer(f); w.writerow(['id','name','addr','addr2','city','state','zip','county','units'])
    for r in rows:
        if g(r,'state_code') in('NY','IL','CA','PA','MA','TX','OH'): w.writerow([g(r,c).upper() if c in('city_name_text','county_name_text') else g(r,c) for c in C]); k+=1
print('hud_mf',k)
