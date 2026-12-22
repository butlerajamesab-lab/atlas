import json,os,shutil,subprocess,re,sys
t=open('/tmp/blocked.txt').read().strip()
SRC='/mnt/project-files/epa-lane/every-state-2026-12/names-check-v1/bundles/pa-epa-water-2026-12-v1'
SP="epa_sdwis_public_water_system:ADMIN_NAME,epa_sdwis_public_water_system:ORG_NAME,epa_icis_npdes_permit_facility:FACILITY_NAME,epa_icis_npdes_individual_permit:PERMIT_NAME"
R=json.load(open(SRC+'/data/records.json'))
adm=[r for r in R if r.get('stream')=='epa_sdwis_public_water_system' and t.lower() in str(r['fields'].get('ADMIN_NAME','')).lower()][0]['fields']['ADMIN_NAME']
sur=adm.split()[-1]
cases={
 'A bare term added to findings': ('report/02-findings.md', lambda s: s+'\nA note about '+t+' was added.\n'),
 'B term with another surname, one space': ('report/02-findings.md', lambda s: s+'\n'+t+' Zzyzxqa spoke.\n'),
 'C term with another surname, many spaces': ('report/02-findings.md', lambda s: s+'\n'+t+'      Zzyzxqa spoke.\n'),
 'D term, many spaces, then nothing': ('report/02-findings.md', lambda s: s+'\nsaid   '+t+'   \n'),
 'E term in a record field that is not set aside': ('data/records.json', lambda s: s.replace('"PWS_NAME": "', '"PWS_NAME": "'+t+' ',1)),
 'F term inside the gaps file': ('data/gaps.json', lambda s: s.replace('"',' "',0) if False else s[:-2]+', {"note":"'+t.upper()+'  told us"}]' if s.rstrip().endswith(']') else s+t),
 'G control: unaltered copy': ('report/02-findings.md', lambda s: s),
 'H control: contact name with one space added again': ('report/02-findings.md', lambda s: s+'\n'+' '.join(adm.split())+'\n'),
 'I contact name with two spaces (neither as filed nor folded)': ('report/02-findings.md', lambda s: s+'\n'+t+'  '+sur+'\n'),
}
for name,(rel,fn) in cases.items():
    d='/tmp/ck/alt/'+name[0]; shutil.copytree(SRC,d)
    p=d+'/'+rel; s=open(p,encoding='utf-8').read(); s2=fn(s); open(p,'w',encoding='utf-8').write(s2)
    out={}
    for lab,ck in (('old','/mnt/project-files/export-format/tools/check_bundle.py'),('new','/tmp/ck/check_bundle_ws.py')):
        o=subprocess.run(['python3','-I',ck,d,'--blocked','/tmp/blocked.txt','--system-name-streams',SP],capture_output=True,text=True).stdout
        l=[x for x in o.splitlines() if re.match(r'\s*9 ',x)]; out[lab]=l[0].split()[1] if l else 'NOLINE'
    print(name,'| changed:',s!=s2,'|',out)
