#!/usr/bin/env python3
"""Writes US_HOUSING_CITY_CODE_KEY_v0.6.json: v0.5 with Los Angeles house fractions and suffix directions read. v0.5 stays as it is.
Usage: make_city_code_key_v0_6.py (reads city_code_rows_recount_v6.json and city_code_recount_v6_output.json beside it)"""
import hashlib,json,os
H=os.path.dirname(os.path.abspath(__file__)); p=lambda f:os.path.join(H,f); sha=lambda f:hashlib.sha256(open(p(f),'rb').read()).hexdigest()
K=json.load(open(p('US_HOUSING_CITY_CODE_KEY_v0.5.json'))); R=json.load(open(p('city_code_rows_recount_v6.json'))); O=json.load(open(p('city_code_recount_v5_output.json'))); C=R['counts']; moved=[]
def walk(a,b,w):
    for k in b:
        if isinstance(b[k],dict): walk(a.setdefault(k,{}),b[k],w+[k])
        elif a.get(k)!=b[k]: moved.append(' '.join(w+[k])+f': {a.get(k)} is now {b[k]}'); a[k]=b[k]
for s,cs in K['expected'].items():
    for c,ls in cs.items():
        for l,x in ls.items():
            t=O['counts'][f'{c}|{l}']; walk(x,dict(tested=t['hud_units_tested'],how_each_was_tested=t['match_ways'],held_ranges=t['held_ranges'],**C[f'{c}|{l}']),[c,l])
K['key_version']='0.6'
K['carries_forward']='Every rule and number of v0.5 stands apart from restated_from_v0_5. v0.3, v0.4 and v0.5 are kept unchanged.'
K['restated_from_v0_5']=dict(why='Los Angeles Building and Safety prints house fractions (12 1/2) and suffix directions in two columns that were not pulled, so a case at 12 1/2 could tie to 12, which the suffix rule forbids. Both columns are now pulled and read. 252 open and 35,090 closed cases in the whole file carry one.',
 where='Los Angeles only, address-only ties only (admin); no public number moves',moved=moved)
K['must_not_appear'].append('a Los Angeles case at a house fraction (12 1/2) tied to the whole number, or a suffix direction ignored')
K['inputs']['rows_recount']=dict(file='city_code_rows_recount_v6.json',sha256=sha('city_code_rows_recount_v6.json')); K['inputs']['ties_recount']=dict(file='city_code_recount_v5_output.json',sha256=sha('city_code_recount_v5_output.json')); 
al=[x for cs in K['expected'].values() for ls in cs.values() for y in ls.values() for x in([y]+([y['nycha_file']] if 'nycha_file' in y else []))]
K['totals'].update(records_two_details=sum(x['two_detail']['records'] for x in al),records_address_only=sum(x['address_only']['records'] for x in al))
open(p('US_HOUSING_CITY_CODE_KEY_v0.6.json'),'w').write(json.dumps(K,indent=1,ensure_ascii=False)+'\n'); print('\n'.join(moved)); print(K['totals'])
