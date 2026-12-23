#!/usr/bin/env python3
"""Writes US_HOUSING_CITY_CODE_KEY_v0.5.json: v0.4 with one rule stated (which map point stands for a city place) and the six numbers it moves. v0.4 stays as it is.
Usage: make_city_code_key_v0_5.py (reads city_code_rows_recount_v5.json and city_code_recount_v5_output.json beside it)"""
import hashlib,json,os
H=os.path.dirname(os.path.abspath(__file__)); p=lambda f:os.path.join(H,f); sha=lambda f:hashlib.sha256(open(p(f),'rb').read()).hexdigest()
K=json.load(open(p('US_HOUSING_CITY_CODE_KEY_v0.4.json'))); R=json.load(open(p('city_code_rows_recount_v5.json'))); O=json.load(open(p('city_code_recount_v5_output.json'))); C=R['counts']; moved=[]
def walk(a,b,w):
    for k in b:
        if isinstance(b[k],dict): walk(a.setdefault(k,{}),b[k],w+[k])
        elif a.get(k)!=b[k]: moved.append(' '.join(w+[k])+f': {a.get(k)} is now {b[k]}'); a[k]=b[k]
for s,cs in K['expected'].items():
    for c,ls in cs.items():
        for l,x in ls.items():
            t=O['counts'][f'{c}|{l}']; walk(x,dict(tested=t['hud_units_tested'],how_each_was_tested=t['match_ways'],held_ranges=t['held_ranges'],**C[f'{c}|{l}']),[c,l])
K['key_version']='0.5'
K['status']=K['status'].replace('Written and committed before any builder code for this layer.','Written and committed before any builder code for this layer, after the second recount.')
K['carries_forward']='Every rule and number of v0.4 stands apart from restated_from_v0_4. v0.3 and v0.4 are kept unchanged.'
K['link_rule']['city_map_point']='The map point of a city place is the mean of the points the city prints on that place\'s own records. HUD\'s point is the first one its layer lists for the address.'
K['restated_from_v0_4']=dict(why='The second recount, written apart from the first, found that v0.4 took the point of whichever status group the city\'s server answered last when a place\'s records carry more than one point. That is an accident of order, not a rule. The mean is now the rule in every script.',
 where='one Cincinnati public housing address moves from address only to two details',moved=moved)
K['second_recount']=dict(script='second_recount.py',output='second_recount_output.json',rule='it imports neither the first recount nor the builder, and must agree with this key on every comparison before any slice is built')
K['builder_inputs']=['the city record files (rows_*, and for Los Angeles and Austin the lines at tied places), HUD\'s own map layer for the tested addresses, and city_ties.json cut to the state, each pinned by sha256','the builder takes which addresses are the same from city_ties.json, measures every distance again from the two pinned sources, counts every record itself, and stops if a place moves across the 250 metre line']
K['inputs']['rows_recount']=dict(file='city_code_rows_recount_v5.json',sha256=sha('city_code_rows_recount_v5.json')); K['inputs']['ties_recount']=dict(file='city_code_recount_v5_output.json',sha256=sha('city_code_recount_v5_output.json')); K['inputs']['scripts']+=['city_points.py']
al=[x for cs in K['expected'].values() for ls in cs.values() for y in ls.values() for x in([y]+([y['nycha_file']] if 'nycha_file' in y else []))]
K['totals'].update(records_two_details=sum(x['two_detail']['records'] for x in al),records_address_only=sum(x['address_only']['records'] for x in al))
open(p('US_HOUSING_CITY_CODE_KEY_v0.5.json'),'w').write(json.dumps(K,indent=1,ensure_ascii=False)+'\n'); print('\n'.join(moved)); print(K['totals'])
