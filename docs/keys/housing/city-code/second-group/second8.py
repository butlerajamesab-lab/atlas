"""Independent recount: shares no code with match8.py. Own address reader, own distance formula, nearest single row instead of the mean point."""
import csv,json,re,math,sys,collections
W=dict(street='st',avenue='ave',av='ave',boulevard='blvd',road='rd',drive='dr',place='pl',court='ct',lane='ln',parkway='pkwy',pky='pkwy',terrace='ter',terr='ter',circle='cir',square='sq',highway='hwy',plaza='plz',trail='trl',alley='aly',heights='hts',extension='ext',cove='cv',point='pt',crossing='xing',saint='st',fort='ft',mount='mt',north='n',south='s',east='e',west='w',northeast='ne',northwest='nw',southeast='se',southwest='sw',first='1',second='2',third='3',fourth='4',fifth='5',sixth='6',seventh='7',eighth='8',ninth='9',tenth='10',turnpike='tpke')
STOP={'apt','unit','ste','suite','bldg','fl','rm','ofc','office','lowr','uppr','lbby'}
def norm(a):
    a=re.sub(r"[.'’]",'',a.lower()).strip(); g=re.match(r'0*(\d+)(-\d+)?([a-z](?=\s)|\s1/2(?=\s))?\s+(.+)',a)
    if not g: return None
    o=[]
    for t in re.findall(r'[a-z0-9]+|#',re.sub(r'(?<=\d)/(?=\d)','_',g[4]).replace('_','/').replace('/',' / ') if '/' in g[4] else g[4]):
        if t in STOP or t=='#': break
        t=W.get(t,t); t=re.sub(r'^0*(\d+)(st|nd|rd|th)$',r'\1',t); o.append(t)
    return int(g[1]),bool(g[2]),(g[3] or '').strip(),' '.join(o)
def zipof(a): x=re.findall(r'(\d{5})(?:-\d*)?\s*$',a.strip().rstrip('- ')); return x[-1] if x else ''
A=lambda k,r:{'cle':lambda:(r['ADDRESS'].split(',')[0],zipof(r['ADDRESS']),r['LON'],r['LAT']),'pit':lambda:(r['address'].split(',')[0],zipof(r['address']),r['longitude'],r['latitude']),
 'det':lambda:((f"{r['street_number']} {r['street_prefix']} {r['street_name']} {r['street_type']}" if r['street_type'].strip() else r['address']),r['zip_code'][:5],r['longitude'],r['latitude']),
 'lou':lambda:(r['FullAddress'].split(',')[0],zipof(r['FullAddress']),r['Longitude'],r['Latitude']),'col':lambda:(r['SITE_ADDRESS'],'',r['LON'],r['LAT']),'ind':lambda:(r['streetaddress'],r['zip'].strip()[:5],'',''),'stl':lambda:(r['ProjectAddress'].split(',')[0],r['ProjectZipCode'].strip()[:5],r['LON'],r['LAT'])}[k]()
G=json.load(open('raw/hud_geo.json'))
def km(a,b,c,d):
    p=math.radians; h=math.sin(p(c-a)/2)**2+math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2; return 12742*math.asin(math.sqrt(h))
for k in sys.argv[1:] or ['cle','col','det','pit','lou','stl','ind']:
    need=collections.defaultdict(list); O=json.load(open(f'out_{k}.json'))['result']
    for lay,n in(('MULTIFAMILY_PROPERTIES_ASSISTED','assisted'),('Public_Housing_Buildings','public housing')):
        for r in G[f'{k}|{lay}']:
            x=norm(r['STD_ADDR'] or ''); q=str(r['PROPERTY_ID']) if n=='assisted' else (r['STD_ADDR'] or '').strip()+(r['STD_ZIP5'] or '')[:5]
            if x: need[(x[0],x[2],x[3])].append((n,q,(r['STD_ZIP5'] or '')[:5],r['LAT'],r['LON']))
    T=collections.defaultdict(set); E=collections.defaultdict(set)
    for r in csv.DictReader(open(f'raw/{k}.csv')):
        a,z,lo,la=A(k,r); x=norm(a)
        if not x: continue
        for n,q,hz,hla,hlo in need.get((x[0],x[2],x[3]),()):
            if z and z!=hz: continue
            E[n].add(q)
            if lo and la and hla and float(la) and km(hla,hlo,float(la),float(lo))<=.25: T[n].add(q)
    for n in('assisted','public housing'):
        a=set(O[n]['two_ids']); b=set(O[n]['one_ids']); first=a|b; mine=E[n]
        print(k,n,'first count two',len(a),'also two here',len(a&T[n]),'| any tie first',len(first),'also here',len(first&mine),'| only here (first run looked up city only)',len(mine-first))
