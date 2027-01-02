"""Settles names v0.1 left out. Key v0.3. Args: contract dir, register dir, IRS dir, v0.1 output csv, key v0.1 json, output dir."""
import csv,json,re,sys,glob,collections
C,G,I,V1,K1,O=sys.argv[1:7]; rd=lambda f:csv.DictReader(open(f,encoding='utf-8-sig',errors='replace',newline=''))
END=r'(incorporated|inc|llc|l l c|pllc|corporation|corp|llp|ltd|co|company|ps|pc|lp)'
def norm(s):
    s=re.sub(r"['’.]",'',s.lower()).replace('&',' and '); s=re.sub(r'[^a-z0-9]+',' ',s).strip(); s=re.sub(r'^the ','',s)
    while re.search(r' '+END+'$',s): s=re.sub(r' '+END+'$','',s)
    return re.sub(r' the$','',s)
LEGAL=re.compile(r"(?i)(?<![a-z])(inc|incorporated|l\.?l\.?c|p\.?l\.?l\.?c|corp|corporation|l\.?l\.?p|ltd)\.?(?![a-z])")
reg=collections.defaultdict(dict)
def put(n,src,as_):
    k=norm(n)
    if len(k)>3: reg[k].setdefault(src,as_)
for f in sorted(glob.glob(I+'/eo*.csv')):
    for r in rd(f):
        if r['STATE']=='WA' or ' ' in r['NAME'].strip(): put(r['NAME'],'6 IRS exempt organization list' if r['STATE']=='WA' else '9 IRS exempt organization list, same name in another state',f"{r['NAME']}, {r['CITY']} {r['STATE']}, EIN {r['EIN']}")
for r in rd(G+'/lni.csv'):
    if r['businesstypecodedesc'] in('Limited Liability Company','Corporation','Partnership','Limited Liability Partnership','Limited Partnership'): put(r['businessname'],'5 L&I contractor licence, '+r['businesstypecodedesc'],f"{r['businessname']}, {r['city']}, UBI {r['ubi']}")
for r in rd(G+'/cc.csv'):
    for c in('providername','doingbusinessas'):
        if r[c]: put(r[c],'4 DCYF licensed child care center list',f"{r[c]}, {r['physicalcity']}")
for f in glob.glob(G+'/fac*.json'):
    for r in json.load(open(f)): put(r['auditee_name'],'3 Federal single audit list, Washington',r['auditee_name'])
CS=('In-State Intensive Residential Child Specific','Out of State Intensive Residential Child Specific')
rows=[]
for y in(2019,2021,2022,2023,2024,2025,2026):
    L=list(rd(f'{C}/fy{y}.csv')); K=list(L[0]); a='agency_number_agency_name' if 'agency_number_agency_name' in K else 'agency_name'; n='contractor_name_search_for' if 'contractor_name_search_for' in K else 'contractor_name'
    for x in L:
        ag=re.sub(r'^\d+\s*-\s*','',x[a]); ag=re.sub(r'\s*\([^)]*\)$','',ag); put(ag,'2 State agency named in the same contract file',x[a])
        if x[a].startswith('307') or 'DCYF' in x[a]: rows.append((y,x[n].strip(),x))
v1r=[(int(r['fiscal_year']),r['name']) for r in rd(V1)]; v1={n for _,n in v1r}; v1y=set(v1r)
names={n for _,n,_ in rows if n not in v1}; cs={n for n in names if all((x.get('purpose_of_the_contract_1')or'').strip() in CS for _,m,x in rows if m==n)}
v1n={norm(n):n for n in v1}
PUB=re.compile(r"(?i)(school dist|school district|educational service dist|^county of|county (health|human|public|department|council|school)|^city of|indian tribe|\btribes?\b|tribal council|tribal counsel|^department of|state (department|office|board|school|employment|secretary|auditors|community college|caseload)|^office of|administrative office of (the )?courts|housing authority|health district|hospital district|parks district|community colleges?\b|^(university|regents|harvard)|regents of|air force base|^joint base|social security administration|department of (health|human))")
person=re.compile(r"^[A-Za-z'’\-. ]+,\s*[A-Za-z'’\-.]+(\s+[A-Za-z'’\-.]+){0,2}$")
out={}; held=collections.Counter(); heldn={}
for n in names:
    k=norm(n); g=None
    if n in cs: held['child-specific contracts only']+=1; heldn[n]='cs'; continue
    lg=LEGAL.search(n)
    if k in v1n: g=('1','marked as an organization in another year',v1n[k])
    else:
        src=sorted(reg.get(k,{})) if not (person.match(n) and not lg) else []
        if src and src[0][0]!='9': g=('2',src[0][2:],reg[k][src[0]])
        elif PUB.search(n) and not person.match(n): g=('4','public body by the name the State prints',n)
        elif lg: g=('3','legal ending the State prints',lg.group(0))
        elif src: g=('5',src[0][2:],reg[k][src[0]])
    if g: out[n]=g
    else: w='last, first' if person.match(n) else 'no record found'; held[w]+=1; heldn[n]=w
json.dump({'out':out,'held':heldn},open('/tmp/w/reg/result.json','w'))
print(len(names),'named now',len(out),collections.Counter(g[0] for g in out.values()),dict(held))
for y in(2019,2021,2022,2023,2024,2025,2026):
    A={n for z,n,_ in rows if z==y}; print(y,len(A),'named',len([n for n in A if n in v1 or n in out]),'left out',len([n for n in A if n not in v1 and n not in out]))

NB=re.compile(r'(?i)^NB')
def pur(x): return (x.get('purpose_of_the_contract') or '').strip()
Y=collections.defaultdict(lambda:[collections.Counter(),collections.Counter()])
cost=lambda x:(x.get('cost_of_contract') or '').strip()
w=csv.writer(open(O+'/R082-contractors-settled-from-government-records.csv','w',newline='',encoding='utf-8')); w.writerow('fiscal_year,name,why_it_is_named,record,record_prints,purpose_as_printed,contract_number,cost_of_contract_as_printed'.split(','))
for n in v1: out.setdefault(n,('1','marked as an organization in another year',n))
c=0
for y,n,x in sorted(rows,key=lambda t:(t[0],t[1])):
    if n in out and (y,n) not in v1y:
        g=out[n]; c+=1
        p=pur(x) or (x.get('explanation_of_costs_optional') or '')
        hide=bool(NB.match(pur(x))) or not pur(x)
        w.writerow([y,n,'ground '+g[0],g[1],g[2],pur(x),x.get('agency_contract_amendment') or x.get('agency_contract_no') or x.get('contract_number',''),'left out' if hide else cost(x)])
print('rows written',c)
