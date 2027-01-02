import re,html,csv,os
from multiprocessing import Pool
F='/tmp/w/hosp/u/xl/worksheets/sheet1.xml';N=os.path.getsize(F);C=re.compile(rb'<c r="([A-N])\d+"[^>]*?(?:/>|>(.*?)</c>)',re.S);T=re.compile(rb'<[^>]+>')
def go(i,k=24):
    a,b=i*N//k,(i+1)*N//k;out=[]
    with open(F,'rb') as h:
        h.seek(a);buf=h.read(b-a)
        while True:
            x=h.read(1<<20)
            j=(buf[-6:]+x).find(b'</row>')
            buf+=x
            if j>=0 or not x: break
    p=0
    while True:
        s=buf.find(b'<row ',p)
        if s<0 or s>=b-a: break
        e=buf.find(b'</row>',s)
        if e<0: break
        # narrative columns O to R are skipped
        o=re.search(rb'<c r="O\d+"',buf[s:e]);seg=buf[s:s+o.start()] if o else buf[s:e]
        d={m[0].decode():html.unescape(T.sub(b'',m[1]).decode('utf8')).strip() for m in C.findall(seg)}
        out.append([buf[s:s+40].split(b'r="')[1].split(b'"')[0].decode()]+[d.get(c,'') for c in 'ABCDEFGHIJKLMN']);p=e
    return out
if __name__=='__main__':
    with Pool(4) as p,open('/tmp/w/hosp/h.csv','w',newline='') as f:
        w=csv.writer(f);first=True;n=0
        for o in p.imap(go,range(24)):
            for r in o:
                if first: w.writerow(['source_row']+r[1:]);first=False
                else: w.writerow(r);n+=1
        print(n)
    # Rows up: the same two counts in plain Python, no SQL (key v0.2).
    import json, sys
    tags = set(json.load(open(sys.argv[1]))['drug_tags']); R = list(csv.DictReader(open('/tmp/w/hosp/h.csv', newline='')))
    d = [r for r in R if r['Deficiency Tag'] in tags]; s = [r for r in R if 'Psychiatric' in r['Hospital Subtype'] and re.fullmatch(r'A0\d{3}', r['Deficiency Tag']) and 154 <= int(r['Deficiency Tag'][1:]) <= 214]
    for m, x in (('R023', d), ('R029', s)): print('up', m, len({r['CCN'] for r in x}), len(x))
