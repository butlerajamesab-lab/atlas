# Independent recount for the WA mental-health facilities answer key.
# Written before any bundle builder exists; the builder must not import this file.
import csv, sys, json, collections
R='/tmp/mh/raw/'
PSY={'04','24','25'}
pos=[r for r in csv.DictReader(open(R+'cms/pos_qies_hospital_and_other_Q3_2026.csv',encoding='latin-1')) if r['PRVDR_CTGRY_SBTYP_CD'] in PSY and r['PRVDR_CTGRY_CD']=='01']
act=[r for r in pos if r['PGM_TRMNTN_CD']=='00']
out={}
out['psych_ccns_national']=len(pos)
out['psych_active_national']=len(act)
out['psych_active_jurisdictions']=len({r['STATE_CD'] for r in act})
dee=[r for r in act if r['ACRDTN_TYPE_CD'] not in ('0','')]
out['active_deemed']=len(dee); out['active_not_deemed']=sum(r['ACRDTN_TYPE_CD']=='0' for r in act); out['active_acrdtn_blank']=sum(r['ACRDTN_TYPE_CD']=='' for r in act)
out['deemed_by_ao']=dict(collections.Counter(r['ACRDTN_TYPE_CD'] for r in dee))
out['deemed_expiry_before_20261001']=sum(1 for r in dee if r['ACRDTN_EXPRTN_DT'] and r['ACRDTN_EXPRTN_DT']<'20261001')
out['term_code_counts']=dict(collections.Counter(r['PGM_TRMNTN_CD'] for r in pos))
out['state_run_active']=sum(r['GNRL_CNTL_TYPE_CD']=='06' for r in act); out['state_run_active_deemed']=sum(r['GNRL_CNTL_TYPE_CD']=='06' for r in dee)
out['forprofit_active']=sum(r['GNRL_CNTL_TYPE_CD']=='04' for r in act)
wa=[r for r in pos if r['STATE_CD']=='WA']; waa=[r for r in wa if r['PGM_TRMNTN_CD']=='00']
out['wa_psych_ccns']=len(wa); out['wa_active']=sorted(r['PRVDR_NUM'] for r in waa)
out['wa_active_beds']=sum(int(r['BED_CNT'] or 0) for r in waa)
out['wa_active_control']=dict(collections.Counter(r['GNRL_CNTL_TYPE_CD'] for r in waa))
out['wa_active_ao']=dict(collections.Counter(r['ACRDTN_TYPE_CD'] for r in waa))
out['wa_deemed_expiry_before']=sorted((r['PRVDR_NUM'],r['ACRDTN_EXPRTN_DT']) for r in waa if r['ACRDTN_TYPE_CD'] not in ('0','') and r['ACRDTN_EXPRTN_DT'] and r['ACRDTN_EXPRTN_DT']<'20261001')
out['wa_terminated']=sorted((r['PRVDR_NUM'],r['FAC_NAME'],r['PGM_TRMNTN_CD'],r['TRMNTN_EXPRTN_DT'],r['GNRL_CNTL_TYPE_CD'],r['BED_CNT'],r['CRTFD_BED_CNT'],r['CRTFCTN_ACTN_TYPE_CD']) for r in wa if r['PGM_TRMNTN_CD']!='00')
c05=[r for r in pos if r['PGM_TRMNTN_CD']=='05']
out['code05_national']=len(c05); out['code05_wa']=sorted(r['PRVDR_NUM'] for r in c05 if r['STATE_CD']=='WA')
# IPFQR
ipf=list(csv.DictReader(open(R+'pdc/ipf_quality_by_facility__q9vs-r7wp__2026-10-19.csv',encoding='utf-8-sig')))
ids={r['Facility ID'] for r in ipf}
out['ipf_rows_national']=len(ipf); out['ipf_rows_wa']=sum(r['State']=='WA' for r in ipf)
out['active_with_ipf']=sum(r['PRVDR_NUM'] in ids for r in act); out['active_without_ipf']=sum(r['PRVDR_NUM'] not in ids for r in act)
out['wa_active_without_ipf']=sorted(r['PRVDR_NUM'] for r in waa if r['PRVDR_NUM'] not in ids)
out['terminated_with_ipf']=sorted(r['PRVDR_NUM'] for r in pos if r['PGM_TRMNTN_CD']!='00' and r['PRVDR_NUM'] in ids)
out['wa_ipf_ids']=sorted(r['Facility ID'] for r in ipf if r['State']=='WA')
st=list(csv.DictReader(open(R+'pdc/ipf_quality_by_state__dc76-gh7x.csv',encoding='utf-8-sig'))) if False else None
# PRTF
prtf=[]; 
with open(R+'cms/pos_iqies_Q3_2026.csv',encoding='latin-1') as f:
    rd=csv.DictReader(f)
    flds=rd.fieldnames
    for r in rd:
        if r.get('prvdr_type_id')=='4': prtf.append(r)
out['iqies_fields_sample']=[x for x in flds if 'trmntn' in x.lower() or 'state' in x.lower() or 'type' in x.lower()][:20]
out['prtf_rows']=len(prtf)
tk=[x for x in flds if 'trmntn' in x.lower() and 'cd' in x.lower()]
out['prtf_term_field']=tk
if tk:
    pa=[r for r in prtf if r[tk[0]] in ('00','0')]
    out['prtf_active']=len(pa); sk=[x for x in flds if x.lower() in ('state_cd','state')]
    out['prtf_state_field']=sk
    if sk: out['prtf_active_states']=len({r[sk[0]] for r in pa}); out['prtf_wa_rows']=sum(r[sk[0]]=='WA' for r in prtf)
# owners
enr=list(csv.DictReader(open(R+'cms/hospital_enrollments_2026.11.12.csv',encoding='latin-1')))
aset={r['PRVDR_NUM'] for r in act}
e_by=collections.defaultdict(list)
for r in enr:
    if r['CCN'] in aset: e_by[r['CCN']].append(r)
out['active_with_enrollment']=len(e_by); out['max_enrollments_per_ccn']=max(len(v) for v in e_by.values())
eid2ccn={r['ENROLLMENT ID']:r['CCN'] for v in e_by.values() for r in v}
own=[r for r in csv.DictReader(open(R+'cms/hospital_owners_2026.11.12.csv',encoding='latin-1')) if r['ENROLLMENT ID'] in eid2ccn]
org=[r for r in own if r['TYPE - OWNER']=='O' and r['ROLE CODE - OWNER'] in ('34','35','43')]
st_of={r['PRVDR_NUM']:r['STATE_CD'] for r in act}
o_c=collections.defaultdict(set); o_s=collections.defaultdict(set)
for r in org:
    c=eid2ccn[r['ENROLLMENT ID']]; o_c[r['ORGANIZATION NAME - OWNER']].add(c); o_s[r['ORGANIZATION NAME - OWNER']].add(st_of[c])
out['org_owners_distinct']=len(o_c); out['org_owners_multistate']=sum(len(s)>1 for s in o_s.values())
out['org_top5_by_ccn_count']=sorted(((len(v),len(o_s[k]),k) for k,v in o_c.items()),reverse=True)[:6]
out['pe_flag_Y_active']=len({eid2ccn[r['ENROLLMENT ID']] for r in own if r['PRIVATE EQUITY COMPANY - OWNER']=='Y'})
out['reit_flag_Y_active']=len({eid2ccn[r['ENROLLMENT ID']] for r in own if r['REIT - OWNER']=='Y'})
waset=set(out['wa_active'])
out['wa_with_org_rows']=sorted({eid2ccn[r['ENROLLMENT ID']] for r in org if eid2ccn[r['ENROLLMENT ID']] in waset})
out['wa_distinct_orgs']=len({r['ORGANIZATION NAME - OWNER'] for r in org if eid2ccn[r['ENROLLMENT ID']] in waset})
out['wa_individual_owner_rows']=sum(1 for r in own if r['TYPE - OWNER']=='I' and eid2ccn[r['ENROLLMENT ID']] in waset)
json.dump(out,sys.stdout,indent=1,default=list)
