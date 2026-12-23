"""One map point per city place: the mean of the points the city prints on that place's own records (rows_ files). Up to key v0.4 the last status group or row read won,
so a place whose records carry more than one point depended on the order the city's server answered in. The second recount found it (one Cincinnati address)."""
import collections,csv,re
def load(CV,m):
    rows=lambda c:csv.DictReader(open(f'{CV}/raw/rows_{c}.csv',newline='')); X=collections.defaultdict(lambda:collections.defaultdict(list))
    def add(c,k,a,b):
        if a and b and float(a): X[c][k].append((float(a),float(b)))
    for r in rows('nyc'): add('nyc',r['buildingid'],r['latitude'],r['longitude'])
    for r in rows('nycha_rows'): add('nycha',r['bldg_id'],r['latitude'],r['longitude'])
    for r in rows('chi'): add('chi',r['address'],r['latitude'],r['longitude'])
    for r in rows('cin'): add('cin',r['full_address'],r['latitude'],r['longitude'])
    for r in rows('phl'): add('phl',r['address']+'|'+r['opa_account_num'],r['latitude'],r['longitude'])
    for r in rows('sf'):
        g=sorted(re.findall(r'-?\d+\.\d+',r['location'] or ''),key=float,reverse=True)
        if len(g)>1: add('sf',r['street_number']+' '+m.st(r['street_name']+' '+r['street_suffix'])+'|'+r['block']+'/'+r['lot'],g[0],g[-1])
    for r in rows('bos'): add('bos',(r['violation_stno'] or '')+' '+m.st((r['violation_street'] or '')+' '+(r['violation_suffix'] or ''))+'|'+(r['sam_id'] or ''),r['latitude'],r['longitude'])
    case={r['case_id']:'CASES:'+r['address']+'|'+r['parcelid'] for r in m.rd('aus_cases')}
    for r in rows('aus_more'):
        if r['case_id'] in case: add('aus',case[r['case_id']],r['latitude'],r['longitude'])
    for r in rows('aus_rop_more'): add('aus','ROP:'+r['registered_address'],r['latitude'],r['longitude'])
    return {c:{k:tuple(sum(x)/len(v) for x in zip(*v)) for k,v in d.items()} for c,d in X.items()}
