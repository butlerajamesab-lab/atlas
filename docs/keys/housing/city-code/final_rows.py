"""Row-level recount, after final.py. One line per city record at a tied place, checked against final.py's counts, and the ties each line hangs on.
Writes CV/city_ties.json (every HUD address tested, how it tied or why not, its city places, their class) and CV/city_code_rows_recount.json (the numbers for key v0.4)."""
import collections,csv,hashlib,json,math,os,re,importlib.util
CV=os.environ.get('CV_DIR','/tmp/cv'); HERE=os.path.dirname(os.path.abspath(__file__))
sp=importlib.util.spec_from_file_location('m',os.path.join(HERE,'match.py')); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
M=json.load(open(CV+'/match.json')); O=json.load(open(CV+'/city_code_recount_v3_output.json')); P=json.load(open(CV+'/raw/lookup_city_coordinates.json')); G=json.load(open(CV+'/raw/hud_geo.json'))
for r_c,rows in json.load(open(CV+'/raw/lookup_tied_rows.json')).items():
    if r_c in('nyc','chi','cin'):
        P[r_c]={}
        for r in rows:
            if r.get('la'): P[r_c][r['k']]=(float(r['la']),float(r['lo']))
rows=lambda c:list(csv.DictReader(open(f'{CV}/raw/rows_{c}.csv',newline='')))
# place key and record ID of every line, by the same rule match.py uses
L=collections.defaultdict(list)   # city -> [(dataset, place key, record id, status, row)]
for r in rows('nyc'): L['nyc'].append(('wvxf-dwi5',r['buildingid'],r['violationid'],r['violationstatus'],r))
for r in rows('chi'): L['chi'].append(('22u3-xenr',r['address'],r['id'],r['violation_status'],r))
for f,d in(('la_open','u82d-eh7z'),('la_closed','rken-a55j')):
    for r in m.rd(f): L['la'].append((d,'LADBS:'+r['stno']+' '+m.st(' '.join([r['predir'],r['stname'],r['suffix']]))+'|'+m.z5(r['zip']),r['apno'],r['stat'],r))
for r in m.rd('la_lahd'): L['la'].append(('cr8f-uc4j','LAHD:'+r['address'],r['criscase']+'|'+r['violationtype'],'',r))
for r in rows('sf'): L['sf'].append(('nbtm-fbw5',r['street_number']+' '+m.st(r['street_name']+' '+r['street_suffix'])+'|'+r['block']+'/'+r['lot'],r['primary_key'],r['status'],r))
for r in rows('bos'): L['bos'].append(('800a2663-1d6a-46e7-9356-bedb70f5332c',(r['violation_stno'] or '')+' '+m.st((r['violation_street'] or '')+' '+(r['violation_suffix'] or ''))+'|'+(r['sam_id'] or ''),r['case_no']+'|'+r['code'],r['status'],r))
for r in rows('phl'): L['phl'].append(('violations',r['address']+'|'+r['opa_account_num'],r['violationnumber'],r['violationstatus'],r))
for r in m.rd('aus_cases'): L['aus'].append(('6wtj-zbtb','CASES:'+r['address']+'|'+r['parcelid'],r['case_id'],r['status'],r))
for r in m.rd('aus_rop'): L['aus'].append(('cdze-ufp8','ROP:'+r['registered_address'],r['rop_registration_number']+'|'+r['violation_case_number'],'',r))
for r in rows('cin'): L['cin'].append(('cncm-znd6',r['full_address'],r['number_key'],r['data_status_display'],r))
nycha=[('im9z-53hg',r['bldg_id'],r['viol_seq_no'],r['issued_in_err'],r) for r in rows('nycha_rows')]
np=collections.defaultdict(list)
for _,k,_,_,r in nycha:
    if r['latitude'] and float(r['latitude']): np[k].append((float(r['latitude']),float(r['longitude'])))
NP={k:tuple(sum(x)/len(v) for x in zip(*v)) for k,v in np.items()}
dist=lambda h,p:math.hypot((h['lat']-p[0])*111320,(h['lon']-p[1])*111320*math.cos(math.radians(h['lat'])))
dev=collections.defaultdict(set)
for c in('nyc','chi','la','sf','bos','phl','aus','cin'):
    for r in G[f'{c}|Public_Housing_Buildings']: dev[c,(r['STD_ADDR'] or '').strip()+m.z5(r['STD_ZIP5'])].add(r['DEVELOPMENT_CODE'])
KIND={'cin':{'Closed - No Violation':'case the city closed with no violation','Closed - No Violations Found':'case the city closed with no violation','Duplicate Case':'case the city calls a duplicate','Closed - Duplicate Complaint':'case the city calls a duplicate','Case Voided':'case the city voided'}}
def kind(c,d,s,r):
    if c=='aus': return 'complaint case' if d=='6wtj-zbtb' else 'repeat offender violation case'
    if c=='cin': return KIND['cin'].get(s.strip(),'code enforcement case')
    # Los Angeles: a case is also closed "when no Code violation is found", and LAHD says its file "does not indicate ... that a violation was found"
    if c=='la': return 'violation type listed on a housing department case' if d=='cr8f-uc4j' else 'building and safety case'
    if d=='im9z-53hg' and s=='Y': return 'violation the city marks as issued in error'   # "These violation are not considered on record."
    if c=='chi' and s=='NO ENTRY': return 'inspection where the inspector could not get in'
    if c=='phl' and s=='ERROR': return 'violation with the city status ERROR'
    return 'item in a notice of violation' if c=='sf' else 'violation'
VIOL={'violation','item in a notice of violation','repeat offender violation case'}   # what a city itself calls a violation; every other kind is shown and counted apart
# the city's own word for "still open". Cincinnati and Boston: no count (Cincinnati prints many statuses and no open/closed column; every tied Boston row is closed). NYCHA file: the city keeps only open ones or not is not said, so no open count.
OPEN={'nyc':'Open','chi':'OPEN','phl':'OPEN','sf':'active'}
T={}; OUT={}
for c in('nyc','chi','la','sf','bos','phl','aus','cin'):
    have=collections.Counter(k for _,k,_,_,_ in L[c]); T[c]={}
    for l in('assisted','public housing'):
        u=[]; A=set(); B=set(); cls=collections.Counter(); X=M[f'{c}|{l}']; NA=set(); NB=set(); ncls=collections.Counter()
        for key,h in sorted(X['hits'].items()):
            one=lambda src,cnt:([k for k in h['keys'] if cnt[k] and k in src and h['lat'] and dist(h,src[k])<=250],[k for k in h['keys'] if cnt[k]])
            near,al=one(P.get(c,{}),have); far=[k for k in al if k not in near]
            e=dict(unit=key,hud_id=h['hud_id'],hud_address=h['addr'],how=h['how'],two_detail=near,address_only=far,held_ranges=len(h['held']),
                   metres={k:round(dist(h,P[c][k])) for k in near})
            if l!='assisted': e['development_codes']=sorted(dev[c,key])
            if c=='nyc':
                nc=collections.Counter(k for _,k,_,_,_ in nycha); nn,na=one(NP,nc); e['nycha_two_detail']=nn; e['nycha_address_only']=[k for k in na if k not in nn]; NA|=set(nn); NB|=set(e['nycha_address_only'])
                ncls['two details' if nn else 'address only' if na else 'none']+=1
            A|=set(near); B|=set(far); cls['two details' if near else 'address only' if far else 'no city record']+=1; u.append(e)
        B-=A; NB-=NA; T[c][l]=dict(tested=X['total'],ways=X['ways'],ties=u)
        ra=[x for x in L[c] if x[1] in A]; rb=[x for x in L[c] if x[1] in B]
        w=O['counts'][f'{c}|{l}']
        assert (len(A),len(ra),len(B),len(rb))==(w['two_detail']['city_places'],w['two_detail']['records'],w['address_only']['city_places'],w['address_only']['records']),(c,l,len(A),len(ra),len(B),len(rb),w['two_detail']['records'],w['address_only']['records'])
        one_each=lambda R:list({(x[0],x[2]) if c!='la' else i:x for i,x in enumerate(R)}.values())   # San Francisco prints 29 lines twice, identical in every field: one record each
        def z(R):
            R=one_each(R); v=[x for x in R if kind(c,x[0],x[3],x[4]) in VIOL]; o=[x for x in v if c in OPEN and x[0]!='im9z-53hg' and x[3]==OPEN[c]]
            g=dict(records=len(R),violations=len(v))
            if c in OPEN and not any(x[0]=='im9z-53hg' for x in R): g['open_violations']=len(o)
            if c=='nyc': g['violations_by_class']=dict(collections.Counter(x[4].get('class') or x[4].get('hzrd_clas') for x in v)); g['open_by_class']=dict(collections.Counter(x[4]['class'] for x in o))
            return g|z0(R)
        z0=lambda R:dict(by_kind=dict(collections.Counter(kind(c,d,s,r) for d,_,_,s,r in R)))
        ok=collections.Counter(x[1] for x in ra if c in OPEN and x[3]==OPEN[c]); oc=collections.Counter(x[1] for x in ra if c=='nyc' and x[3]=='Open' and x[4]['class']=='C'); vk=collections.Counter(x[1] for x in ra if kind(c,x[0],x[3],x[4]) in VIOL)
        own=lambda e:[e['unit']] if l=='assisted' else e['development_codes']
        hv=lambda cnt:len({d for e in u if any(cnt[k] for k in e['two_detail']) for d in own(e)})
        extra=dict(owners_unit='HUD properties' if l=='assisted' else 'public housing developments',with_a_record=len({d for e in u if e['two_detail'] for d in own(e)}),with_a_violation=hv(vk),**({'with_an_open_violation':hv(ok)} if c in OPEN else {}),**({'with_an_open_class_C':hv(oc)} if c=='nyc' else {}),
            address_only=len({d for e in u if e['address_only'] and not e['two_detail'] for d in own(e)}))
        OUT[f'{c}|{l}']=dict(places_of=extra,units_two_details=cls['two details'],units_address_only=cls['address only'],two_detail=z(ra),address_only=z(rb))
        if c=='nyc' and l!='assisted':
            OUT[f'{c}|{l}']['nycha_file']=dict(places_of=dict(owners_unit='public housing developments',with_a_record=len({d for e in u if e['nycha_two_detail'] for d in e['development_codes']}),with_a_record_in_either_file=len({d for e in u if e['nycha_two_detail'] or e['two_detail'] for d in e['development_codes']})),units_two_details=ncls['two details'],units_address_only=ncls['address only'],two_detail=z([x for x in nycha if x[1] in NA]),address_only=z([x for x in nycha if x[1] in NB]))
        print(c,l,json.dumps(OUT[f'{c}|{l}']))
J=lambda o:json.dumps(o,indent=1,sort_keys=True,ensure_ascii=False)+'\n'
open(CV+'/city_ties.json','w').write(J(T))
fp={os.path.basename(f):hashlib.sha256(open(f,'rb').read()).hexdigest() for f in sorted(os.path.join(CV,'raw',x) for x in os.listdir(CV+'/raw')) if os.path.basename(f).startswith(('rows_','la_','aus_','hud_geo'))}
open(CV+'/city_code_rows_recount.json','w').write(J(dict(pulled=O['pulled'],counts=OUT,inputs=fp,ties_sha256=hashlib.sha256(open(CV+'/city_ties.json','rb').read()).hexdigest())))
