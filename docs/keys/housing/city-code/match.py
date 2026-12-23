"""Exact-address match of HUD properties to city violation files. No fuzzy matching: number, direction, street name and type must all be equal after
standard abbreviations; ZIP must agree where the city prints one. A city range (low-high) matches a number inside it with the same parity, counted apart."""
import os,csv,json,re,collections,sys
CV=os.environ.get('CV_DIR','/tmp/cv')   # working folder: raw files in CV/raw, results in CV
csv.field_size_limit(10**9)
SF={'STREET':'ST','AVENUE':'AVE','AV':'AVE','BOULEVARD':'BLVD','ROAD':'RD','DRIVE':'DR','PLACE':'PL','COURT':'CT','LANE':'LN','PARKWAY':'PKWY','PKY':'PKWY','PWKY':'PKWY','TERRACE':'TER','TERR':'TER','CIRCLE':'CIR','SQUARE':'SQ','HIGHWAY':'HWY','HW':'HWY','PLAZA':'PLZ','EXPRESSWAY':'EXPY','WALK':'WALK','TRAIL':'TRL','ALLEY':'ALY','CONCOURSE':'CONCOURSE','HEIGHTS':'HTS','EXTENSION':'EXT','TURNPIKE':'TPKE','COVE':'CV','POINT':'PT','CROSSING':'XING','SAINT':'ST','FORT':'FT','MOUNT':'MT'}
D={'NORTH':'N','SOUTH':'S','EAST':'E','WEST':'W','NORTHEAST':'NE','NORTHWEST':'NW','SOUTHEAST':'SE','SOUTHWEST':'SW'}
OR={'FIRST':'1','SECOND':'2','THIRD':'3','FOURTH':'4','FIFTH':'5','SIXTH':'6','SEVENTH':'7','EIGHTH':'8','NINTH':'9','TENTH':'10'}
UN={'APT','UNIT','STE','SUITE','#','BLDG','FL','RM','OFC','OFFICE','LOWR','UPPR','LBBY'}
def st(s):
    s=re.sub(r"[.'’]",'',s.upper()); s=re.sub(r'[^A-Z0-9#/ ]',' ',s); o=[]
    for w in s.split():
        if w in UN or w.startswith('#'): break
        w=D.get(w,SF.get(w,OR.get(w,w))); m=re.fullmatch(r'0*(\d+)(ST|ND|RD|TH)?',w); o.append(m.group(1) if m else w)
    return ' '.join(o)
def num(s):
    """(whole number, suffix). 12, 12A and 12 1/2 are three different addresses."""
    m=re.fullmatch(r'0*(\d+)\s*([A-Z]|1/2)?',str(s or '').strip().upper())
    return (int(m.group(1)),m.group(2) or '') if m else (None,'')
sfx=lambda street,x: street+' #'+x if x and street else street   # the suffix travels with the street, so it must be equal on both sides
def split(a):
    a=re.sub(r'\s+',' ',a.strip().upper()); m=re.match(r'(\d+)(?:\s*-\s*(\d+))?([A-Z]|\s1/2)?\s+(.*)',a)
    return (m.group(1),m.group(2),sfx(st(m.group(4)),(m.group(3) or '').strip())) if m else (None,None,None)
z5=lambda z:(re.match(r'\d{5}',str(z or '').strip()) or [''])[0]
rd=lambda f:csv.DictReader(open(CV+'/raw/'+f+'.csv',encoding='utf-8',errors='replace'))
isopen=lambda s:s.strip().upper()
I={}   # city -> street -> list of (lo,hi,zip,key)
def add(c,lo,hi,street,zp,key):
    if lo is None or not street: return
    I.setdefault(c,collections.defaultdict(list))[street].append((lo,hi if hi and hi>=lo and hi-lo<400 else lo,zp,key))
N=collections.defaultdict(collections.Counter)  # city -> key -> records ; key is the city's own ID or address
QN=lambda s:s.replace(' ','')
lakey=lambda r:'LADBS:'+' '.join(filter(None,[r['stno'],r['stsub'].strip(),st(' '.join([r['predir'],r['stname'],r['suffix'],r['postdir']]))]))+'|'+z5(r['zip'])
def loadcity():
    for r in rd('nyc_buildings'):
        # Queens numbers are hyphenated: compare as digits with the hyphen removed, both sides
        (lo,lx),(hi,hx),(h,x0)=(num(r[x].replace('-','')) for x in('lowhousenumber','highhousenumber','housenumber'))
        s=st(r['streetname']); 
        if h is not None: add('nyc',h,h,sfx(s,x0),z5(r['zip']),r['buildingid'])
        if lo is not None and hi is not None and hi>lo and not lx and not hx: add('nyc',lo,hi,s,z5(r['zip']),r['buildingid'])
    for r in rd('chi'):
        a,b,s=split(r['address']); k=r['address']; N['chi'][k]+=int(r['n'])
        if a: add('chi',int(a),int(b) if b else None,s,'',k)
    for f in('la_open','la_closed'):
        for r in rd(f):
            s=st(' '.join([r['predir'],r['stname'],r['suffix'],r['postdir']])); k=lakey(r)
            n,x=num(r['stno']); x=(x+' '+r['stsub'].strip()).strip()   # 1/2, 1/4 and so on sit in their own column
            if k not in N['la']: add('la',n,None,sfx(s,x),z5(r['zip']),k)
            N['la'][k]+=1
    for r in rd('la_lahd'):
        p=r['address'].split(',')[0]; a,b,s=split(p); k='LAHD:'+r['address']
        if a and k not in N['la']: add('la',int(a),int(b) if b else None,s,z5(r['address'][-10:].split()[-1]) ,k)
        N['la'][k]+=1
    for r in rd('sf'):
        s=st(r['street_name']+' '+r['street_suffix']); k=r['street_number']+' '+s+'|'+r['block']+'/'+r['lot']
        n,x=num(r['street_number'])
        if k not in N['sf']: add('sf',n,None,sfx(s,x),z5(r['zipcode']),k)
        N['sf'][k]+=int(r['n'])
    for r in rd('phl'):
        a,b,s=split(r['address']); k=r['address']+'|'+r['opa_account_num']
        if a:
            hi=int(b) if b else None
            if hi is not None and hi<int(a): hi=int(a)//100*100+hi if len(b)<=2 else None
            if k not in N['phl']: add('phl',int(a),hi,s,z5(r['zip']),k)
        N['phl'][k]+=int(r['n'])
    for r in rd('aus_cases'):
        a,b,s=split(r['address']); k='CASES:'+r['address']+'|'+r['parcelid']
        if a and k not in N['aus']: add('aus',int(a),int(b) if b else None,s,z5(r['zip_code']),k)
        N['aus'][k]+=1
    for r in rd('aus_rop'):
        a,b,s=split(r['registered_address']); k='ROP:'+r['registered_address']
        if a and k not in N['aus']: add('aus',int(a),int(b) if b else None,s,z5(r['zip_code']),k)
        N['aus'][k]+=1
    for r in rd('cin'):
        if '(' in r['comp_type_desc'] : continue   # other Hamilton County communities in the same file
        a,b,s=split(r['full_address']); k=r['full_address']
        if a and k not in N['cin']: add('cin',int(a),int(b) if b else None,s,'',k)
        N['cin'][k]+=int(r['n'])
    for r in json.load(open(CV+'/raw/bos.json'))['result']['records']:
        s=st((r['violation_street'] or '')+' '+(r['violation_suffix'] or '')); k=(r['violation_stno'] or '')+' '+s+'|'+(r['sam_id'] or '')
        n,x=num(re.sub(r'\s*-.*','',r['violation_stno'] or '')); h,hx=num(r['violation_sthigh'])
        if n is not None and k not in N['bos']: add('bos',n,None if hx else h,sfx(s,x),z5(r['violation_zip']),k)
        N['bos'][k]+=1
DIRS=('N','S','E','W')
CITY={'chi':{'CHICAGO'},'sf':{'SAN FRANCISCO'},'phl':{'PHILADELPHIA'},'aus':{'AUSTIN'},'cin':{'CINCINNATI'}}
def hud(c,addr):
    a=re.sub(r'\s+',' ',addr.strip().upper())
    if c=='nyc': a=re.sub(r'^(\d+)-(\d{2}[A-Z]?)\s',r'\1\2 ',a)
    return split(a)
def held(c,addr,zp,ks):
    """Other city places whose range also covers an address that the city already lists exactly. Often a neighbour, so they are held and counted, not tied."""
    lo,_,s=hud(c,addr); lo=int(lo)
    return sorted({k for l,h,z,k in I[c].get(s,[]) if l<lo<=h and (l-lo)%2==0 and (not z or z==zp)}-set(ks))
def find(c,addr,zp):
    """(how, city places). When HUD's own address is a range (10-20 MAIN ST), only its first number is looked up, and that is said in the label."""
    how,ks=look(c,addr,zp)
    return (how+HR if ks and hud(c,addr)[1] else how),ks
HR=", first number of HUD's range"
def look(c,addr,zp):
    lo,hi,s=hud(c,addr)
    if not lo: return 'no street number',[]
    lo=int(lo); E=I[c].get(s,[]); ok=lambda z:(not z or z==zp)   # where the city prints a ZIP, HUD's must be present and equal
    ex=[k for l,h,z,k in E if l==lo==h and ok(z)]
    if ex: return 'same address',sorted(set(ex)|{k for l,h,z,k in E if l==lo<h and ok(z)})   # a range that starts at this number prints the number itself
    rg=[k for l,h,z,k in E if l<h and l<=lo<=h and (l-lo)%2==0 and ok(z)]
    if rg: return 'inside a city range',sorted(set(rg))
    if s.split()[0] not in DIRS:
        alt={}; fits=set()   # a direction fits when the number equals an entry or falls in a same-side range
        for d in DIRS:
            k2=[k for l,h,z,k in I[c].get(d+' '+s,[]) if l==lo==h and ok(z)]
            if k2: alt[d]=k2
            if k2 or any(l<h and l<=lo<=h and (l-lo)%2==0 and ok(z) for l,h,z,k in I[c].get(d+' '+s,[])): fits.add(d)
        if len(alt)==1 and len(fits)==1: return 'same address, direction only in the city file',sorted(set(next(iter(alt.values()))))
        if len(fits)==1: return 'not tied: direction and range would both be inferred',[]   # direction and range would both be inferred
        if len(fits)>1: return 'more than one direction fits',[]
    return ('street in file, number not' if E or I[c].get(s.split(' #')[0]) else 'street not in file'),[]
if __name__=='__main__':
    loadcity(); G=json.load(open(CV+'/raw/hud_geo.json'))
    mf={r['id']:r for r in rd('hud_mf')}; out={}
    for c in ('nyc','chi','la','sf','bos','phl','aus','cin'):
        zs=set(z for v in I[c].values() for _,_,z,_ in v if z); 
        for lay,name in(('MULTIFAMILY_PROPERTIES_ASSISTED','assisted'),('Public_Housing_Buildings','public housing')):
            C=collections.Counter(); hits={}; tot=0; seen=set()
            for r in G[f'{c}|{lay}']:
                pid=str(r.get('PROPERTY_ID') or r.get('NATIONAL_BLDG_ID')); z=z5(r['STD_ZIP5']); ct=(r['STD_CITY'] or '').strip().upper()
                if name=='assisted' and pid not in mf: C['not in the July contracts file']+=1; continue
                if c in CITY and ct not in CITY[c]: C['outside city']+=1; continue
                if c in('la','bos') and z not in zs: C['outside city']+=1; continue
                key=(pid if name=='assisted' else (r['STD_ADDR'] or '').strip()+z)
                if key in seen: continue
                seen.add(key); tot+=1; w,ks=find(c,r['STD_ADDR'] or '',z); C[w]+=1
                if ks: hits[key]=dict(hud_id=pid,how=w,keys=ks,held=held(c,r['STD_ADDR'],z,ks) if w.startswith('same address') and 'direction' not in w else [],lat=r['LAT'],lon=r['LON'],lvl=r['LVL2KX'],addr=(r['STD_ADDR'] or '').strip())
            rec=sum(N[c][k] for h in hits.values() for k in h['keys']) if c!='nyc' else None
            multi=sum(len(h['keys'])>1 for h in hits.values())
            print(f"{c:4}{name:15} units of match {tot:5} tied {len(hits):5} records at them {rec} | {dict(C)}")
            out[c+'|'+name]=dict(total=tot,ways=dict(C),hits=hits,records=rec)
    json.dump(out,open(CV+'/match.json','w'))
