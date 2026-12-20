"""Stream the national QCOR hospital 2567 xlsx and keep the header plus every row whose CCN is
in the national mental health roster (every psychiatric hospital CCN on the POS file, any status,
plus active general hospitals with psychiatric unit beds). Usage:
python3 -I qcor_us_extract.py <xlsx> <roster.json> <out.jsonl>"""
import sys, zipfile, json, re, collections
from xml.etree.ElementTree import iterparse
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
src, roster_p, out = sys.argv[1:4]
S = json.load(open(roster_p))
roster = set(S['psych_all']) | set(S['unit'])
z = zipfile.ZipFile(src)
ss = []
if 'xl/sharedStrings.xml' in z.namelist():
    for ev, el in iterparse(z.open('xl/sharedStrings.xml')):
        if el.tag == NS + 'si':
            ss.append(''.join(t.text or '' for t in el.iter(NS + 't'))); el.clear()
def col(ref):
    n = 0
    for ch in re.match(r'[A-Z]+', ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1
header = None; kept = 0; seen = 0; ccn_i = None; by_state = collections.Counter()
with open(out, 'w') as fh:
    for ev, el in iterparse(z.open('xl/worksheets/sheet1.xml')):
        if el.tag != NS + 'row':
            continue
        vals = {}
        for c in el.findall(NS + 'c'):
            t = c.get('t'); v = None
            if t == 'inlineStr':
                v = ''.join(x.text or '' for x in c.iter(NS + 't'))
            else:
                ve = c.find(NS + 'v')
                if ve is not None:
                    v = ss[int(ve.text)] if t == 's' else ve.text
            vals[col(c.get('r'))] = v
        el.clear()
        row = [vals.get(i) for i in range(max(vals) + 1)] if vals else []
        if header is None:
            header = row
            ccn_i = header.index('CCN')
            fh.write(json.dumps({'header': header}) + '\n'); continue
        seen += 1
        v = str(row[ccn_i] or '') if ccn_i < len(row) else ''
        if v in roster:
            fh.write(json.dumps(row) + '\n'); kept += 1; by_state[row[header.index('State/Territory')]] += 1
        if seen % 200000 == 0:
            print('rows', seen, 'kept', kept, flush=True)
print('done rows', seen, 'kept', kept, 'states', len(by_state), flush=True)
print(json.dumps(dict(sorted(by_state.items()))))
