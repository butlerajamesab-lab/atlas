"""Second group of cities: exact-address match and map-location check, reusing match.py's address rules unchanged (exact number with suffix, direction, street, type; ZIP equal where printed).
Two details = HUD's point and the city's mean point for that address within 250 m. A HUD property is in a city when HUD's own census place field names that city."""
import csv,json,os,re,collections,math,importlib.util,sys,time
HERE=os.path.dirname(os.path.abspath(__file__))
C=collections.Counter; csv.field_size_limit(10**9)
sp=importlib.util.spec_from_file_location('m',next(p for p in (os.path.join(HERE,'..','match.py'),os.path.join(HERE,'match.py')) if os.path.exists(p))); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
ONLY=sys.argv[1:] ; rd=lambda k:csv.DictReader(open(f'raw/{k}.csv'))
G=json.load(open('raw/hud_geo.json')); MF={r['id'] for r in rd('hud_mf')}
PLACE={'cle':('CLEVELAND','Cleveland city'),'col':('COLUMBUS','Columbus city'),'det':('DETROIT','Detroit city'),'ind':('INDIANAPOLIS','Indianapolis city (balance)'),'lou':('LOUISVILLE','Louisville/Jefferson County metro govern'),'pit':('PITTSBURGH','Pittsburgh city'),'stl':('ST LOUIS','St. Louis city')}
def incity(k,r):
    '''The whole census place name must equal the city's: Cleveland Heights is not Cleveland. A blank place falls back to HUD's standardized city name.'''
    p=re.sub(r'\s*\(part\)\s*$','',(r['PLACE_NM2KX'] or '').strip())
    if p: return p==PLACE[k][1]
    return re.sub(r'^SAINT ','ST ',(r['STD_CITY'] or '').strip().upper().replace('.',''))==PLACE[k][0]
zp=lambda a:(re.findall(r'\b(\d{5})(?:-\d{0,4})?\s*$',a.strip()) or [''])[-1]
STL={'Violation Letter','Notice to Secure','Certificate Denial Letter - Major Violations','Certificate Issued w/Minor Violations','Non-Compliance - Re-Send','Abandoned'}
def rows(k):
    """(raw address, zip, lon, lat, record id, violation?, open?) ; None = the city's file does not say"""
    for r in rd(k):
        if k=='cle': yield r['ADDRESS'].split(',')[0],zp(r['ADDRESS']),r['LON'],r['LAT'],r['OBJECTID'],True,r['ACTIVE_VIOLATION']=='Yes'
        if k=='det': yield (' '.join([r['street_number'],r['street_prefix'],r['street_name'],r['street_type']]) if r['street_type'].strip() else r['address']),m.z5(r['zip_code']),r['longitude'],r['latitude'],r['ticket_id'],r['disposition'].startswith('Responsible') and 'Dismissal' not in r['disposition'],None
        if k=='lou': yield r['FullAddress'].split(',')[0],zp(r['FullAddress']),r['Longitude'],r['Latitude'],r['ObjectId'],r['GUIDE_ITEM_STATUS'] not in('','No Entry'),None
        if k=='col': yield r['SITE_ADDRESS'],'',r['LON'],r['LAT'],r['OBJECTID'],None,r['B1_APPL_STATUS'] in('Active','Court','PACE - Active')
        if k=='pit': yield r['address'].split(',')[0],zp(r['address'].rstrip('- ')),r['longitude'],r['latitude'],r['casefile_number'],r['investigation_outcome']=='Violation Found',r['status'] in('In Violation','In Court')
        if k=='ind': yield r['streetaddress'],m.z5(r['zip']),'','',r['OBJECTID'],r['casetype'].startswith('Enforcement/Violation/') and r['casestatus'] not in('Void','Closed, No Violation'),None
        if k=='stl':
            x=r['CurrentResult']; yield r['ProjectAddress'].split(',')[0],m.z5(r['ProjectZipCode']),r['LON'],r['LAT'],r['InspectionID'],x in STL or 'ondemn' in x or x.startswith('CFO') or x=='Emergency CFO',None
out={}
for k in ONLY or PLACE:
    t=time.time(); m.I.pop(k,None); P={}; REC=collections.defaultdict(dict); n=0
    for a,z,lo,la,i,v,o in rows(k):
        n+=1; x,y,s=m.split(a)
        if not x: continue
        key=a.strip().upper()+'|'+z
        if key not in REC: m.add(k,int(x),int(y) if y else None,s,z,key)
        p=REC[key].get(i,(False if v is not None else None,o)); REC[key][i]=((p[0] or v) if v is not None else None,o)
        try:
            lo,la=float(lo),float(la)
            if abs(la)>1: q=P.setdefault(key,[0,0,0]); q[0]+=la;q[1]+=lo;q[2]+=1
        except ValueError: pass
    res={}
    for lay,name in(('MULTIFAMILY_PROPERTIES_ASSISTED','assisted'),('Public_Housing_Buildings','public housing')):
        W=C();seen=set();tot=0;two={};one={}
        for r in G[f'{k}|{lay}']:
            pid=str(r.get('PROPERTY_ID') or r.get('NATIONAL_BLDG_ID')); z=m.z5(r['STD_ZIP5'])
            if name=='assisted' and pid not in MF: W['not in the July contracts file']+=1; continue
            if not incity(k,r): W['outside city']+=1; continue
            q=pid if name=='assisted' else (r['STD_ADDR'] or '').strip()+z
            if q in seen: continue
            seen.add(q); tot+=1; w,ks=m.find(k,r['STD_ADDR'] or '',z); W[w]+=1
            if not ks: continue
            near=[h for h in ks if h in P and r['LAT'] and math.hypot((r['LAT']-P[h][0]/P[h][2])*111320,(r['LON']-P[h][1]/P[h][2])*111320*math.cos(math.radians(r['LAT'])))<=250]
            (two if near else one)[q]=near or ks
        def tally(H):
            K={h for ks in H.values() for h in ks}; R=[v for h in K for v in REC[h].values()]
            nk=lambda j,f:'not known' if all(x[j] is None for x in R) else f()
            pv=sum(any(v[0] for h in ks for v in REC[h].values()) for ks in H.values()); po=sum(any(v[1] and v[0] is not False for h in ks for v in REC[h].values()) for ks in H.values())
            return dict(hud_units=len(H),city_places=len(K),records=len(R),violations=nk(0,lambda:sum(bool(x[0]) for x in R)) if R else 0,open=nk(1,lambda:sum(bool(x[1]) and x[0] is not False for x in R)) if R else 0,hud_units_with_violation=nk(0,lambda:pv) if R else 0,hud_units_with_open=nk(1,lambda:po) if R else 0)
        res[name]=dict(two_ids=sorted(two),one_ids=sorted(one),looked_up=tot,ways=dict(W),two_details=tally(two) if P else 'not known',address_only=tally(one))
        print(k,name,'looked up',tot,'| TWO',res[name]['two_details'],'| ADDR',res[name]['address_only'],'|',dict(W))
    out[k]=dict(rows=n,addresses=len(REC),result=res); print(k,'rows',n,round(time.time()-t),'s')
    json.dump(out[k],open(f'out_{k}.json','w'),indent=1)
