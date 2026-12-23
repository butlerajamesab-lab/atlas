"""City code layer recount: ties, their second detail (HUD and city coordinates within 250 m), and the city records at them, by the city's own status word."""
import json,csv,collections,math,hashlib,glob,os,importlib.util,re
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
sp=importlib.util.spec_from_file_location('m',os.path.join(os.path.dirname(os.path.abspath(__file__)),'match.py')); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
sc=importlib.util.spec_from_file_location('cp',os.path.join(os.path.dirname(os.path.abspath(__file__)),'city_points.py')); cp=importlib.util.module_from_spec(sc); sc.loader.exec_module(cp)
M=json.load(open(CV+'/match.json')); P=cp.load(CV,m)   # one mean point per city place
S=collections.defaultdict(lambda:collections.defaultdict(collections.Counter)); W=lambda s:(s or '').strip() or '(blank)'
R=json.load(open(CV+'/raw/lookup_tied_rows.json'))
for c in('nyc','chi','cin'):
    for r in R[c]: S[c][r['k']][W(r.get('s'))]+=int(r['n'])
for f in('la_open','la_closed'):
    for r in m.rd(f): S['la']['LADBS:'+r['stno']+' '+m.st(' '.join([r['predir'],r['stname'],r['suffix']]))+'|'+m.z5(r['zip'])][{'O':'Open','C':'Closed'}.get(r['stat'],W(r['stat']))+' (LADBS case)']+=1
for r in m.rd('la_lahd'): S['la']['LAHD:'+r['address']]['LAHD case line']+=1
for r in m.rd('sf'): S['sf'][r['street_number']+' '+m.st(r['street_name']+' '+r['street_suffix'])+'|'+r['block']+'/'+r['lot']][W(r['status'])]+=int(r['n'])
for r in m.rd('phl'): S['phl'][r['address']+'|'+r['opa_account_num']][W(r['violationstatus'])]+=int(r['n'])
for r in m.rd('aus_cases'): S['aus']['CASES:'+r['address']+'|'+r['parcelid']][W(r['status'])+' (complaint case)']+=1
for r in m.rd('aus_rop'): S['aus']['ROP:'+r['registered_address']]['repeat offender violation case']+=1
for r in json.load(open(CV+'/raw/bos.json'))['result']['records']:
    S['bos'][(r['violation_stno'] or '')+' '+m.st((r['violation_street'] or '')+' '+(r['violation_suffix'] or ''))+'|'+(r['sam_id'] or '')][W(r['status'])]+=1
nb=collections.Counter(r['bldg_id'] for r in m.rd('nycha'))
O={}
for c in('nyc','chi','la','sf','bos','phl','aus','cin'):
    for l in('assisted','public housing'):
        x=M[f'{c}|{l}']; assert len(x['hits'])==sum(n for w,n in x['ways'].items() if w.startswith(('same address','inside a city range'))),(c,l,len(x['hits']),x['ways']); A=collections.Counter(); keysA=set(); keysB=set(); wa=wb=0; use=collections.Counter()
        for h in x['hits'].values():
            near=[k for k in h['keys'] if k in P.get(c,{}) and h['lat'] and math.hypot((h['lat']-P[c][k][0])*111320,(h['lon']-P[c][k][1])*111320*math.cos(math.radians(h['lat'])))<=250]
            has=any(S[c][k] for k in h['keys']); 
            if not has: A['address in the city building list, no violation record']+=1; continue
            if any(S[c][k] for k in near): A['two details: address and map location']+=1; keysA|={k for k in near if S[c][k]}; use.update(k for k in near if S[c][k])
            else: A['address only']+=1
            keysB|={k for k in h['keys'] if S[c][k] and k not in near}   # places without the second detail stay address only, even when the property has another place that has it
        keysB-=keysA   # a city place already counted under two details is not counted again
        st=lambda ks:dict(sorted(sum((S[c][k] for k in ks),collections.Counter()).items(),key=lambda x:(-x[1],x[0])))
        O[f'{c}|{l}']=dict(hud_units_tested=x['total'],tied_with_city_record=A['two details: address and map location']+A['address only'],classes=dict(A),match_ways=x['ways'],held_ranges=dict(hud_units=sum(bool(h['held']) for h in x['hits'].values()),city_places=len({k for h in x['hits'].values() for k in h['held']})),
          two_detail=dict(city_places=len(keysA),records=sum(st(keysA).values()),by_city_status=st(keysA)),address_only=dict(city_places=len(keysB),records=sum(st(keysB).values()),by_city_status=st(keysB)),
          city_places_shared_by_more_than_one_hud_unit=sum(v>1 for v in use.values()))
        if c=='nyc' and l!='assisted': O[f'{c}|{l}']['nycha_file']={'rows':sum(nb.values()),'rows_at_tied_building_ids':sum(nb[k] for k in {k for h in x['hits'].values() for k in h['keys']})}
        print(c,l,x['total'],O[f'{c}|{l}']['classes'],'A',O[f'{c}|{l}']['two_detail']['records'],'B',O[f'{c}|{l}']['address_only']['records'],'shared',O[f'{c}|{l}']['city_places_shared_by_more_than_one_hud_unit'],O[f'{c}|{l}'].get('nycha_file',''))
F={os.path.basename(f):dict(bytes=os.path.getsize(f),sha256=hashlib.sha256(open(f,'rb').read()).hexdigest()) for f in sorted(glob.glob(CV+'/raw/*')) if os.path.isfile(f) and 'meta' not in f and 'info' not in f}
json.dump(dict(pulled=os.environ.get('CV_PULLED','2026-12-22'),source_rows=json.load(open(CV+'/raw/lookup_source_rows.json')),inputs=F,counts=O),open(CV+'/city_code_recount_v3_output.json','w'),indent=1,sort_keys=True)
