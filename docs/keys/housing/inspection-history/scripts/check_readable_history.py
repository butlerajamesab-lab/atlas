#!/usr/bin/env python3
"""Hold the property-by-property table of both readable editions to the sealed inspection history, property by property, from the sealed records (not from the sealed grid cell).
Usage: python3 -I check_readable_history.py <bundle_dir> <public.html> <admin.html> [<earlier public.html> <earlier admin.html>]
With the earlier pages it also shows that nothing else on the pages changed: taking the new column out gives the earlier table back, and every other part is equal."""
import gzip, html, json, os, re, sys
B = sys.argv[1]
def load(p):
    with (gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')) as f: return f.read()
recs = {}
for f in sorted(os.listdir(f'{B}/data')):
    if re.fullmatch(r'records(_part\d+)?\.json', f) or re.fullmatch(r'records[-_]\w+\.json', f) and f != 'records_spine.json':
        j = json.loads(load(f'{B}/data/{f}'))
        for r in (j['records'] if isinstance(j, dict) and 'records' in j else j.values() if isinstance(j, dict) else j):
            if isinstance(r, dict) and r.get('stream') == 'hud_mf_inspection_history': recs.setdefault(r['fields']['property_id'], {})[r['record_id']] = r['fields']
if not recs: raise SystemExit('no sealed inspection history records found')
HEAD = "HUD's published scores in its December 1, 2026 file"
txt = lambda s: html.unescape(re.sub(r'<[^>]+>', '', s)).strip()
def table(p):
    s = load(p); m = re.search(r"<table class='props.*?</table>", s, re.S); return s, m
def parse(t):
    heads = [txt(h) for h in re.findall(r'<th>(.*?)</th>', t, re.S)]
    return heads, {pid: re.findall(r'<td>(.*?)</td>', row, re.S) for pid, row in re.findall(r"<tr data-pid='(\d+)'>(.*?)</tr>", t, re.S)}
bad, out = [], {}
for i, name in ((2, 'public'), (3, 'admin')):
    s, m = table(sys.argv[i]); heads, rows = parse(m.group(0)); col = [j for j, h in enumerate(heads) if h.startswith(HEAD)]
    if len(col) != 1: bad.append(f'{name}: {len(col)} history columns'); continue
    col = col[0]; shown = 0
    for pid, tds in rows.items():
        if len(tds) != len(heads): bad.append(f'{name} {pid}: {len(tds)} cells under {len(heads)} heads'); continue
        got = [txt(x) for x in tds[col].split('<br>')]; rs = recs.get(pid)
        if not rs:
            if got != ['–']: bad.append(f'{name} {pid}: a history is printed and none is sealed')
            continue
        shown += 1; fs = sorted(rs.values(), key=lambda f: f['listed_in']); want = []
        for f in fs:   # HUD's Excel edition first; where the two editions differ, each list stands under its own label
            if len(fs) > 1: want.append((f['listed_in'].split(' edition')[0] + ' edition', None))
            want += [(x['HUD_PUBLISHED_POINTS'] or 'no score printed', x['RELEASE_DATE'] or 'no date printed') for x in f['inspections']] or [('listed with no inspection', None)]
        # exact: the same score and date on the same line, in the sealed order, and nothing more
        ok = len(got) == len(want) and all((g == f'{a} ({d})') if d else g.startswith(a) for g, (a, d) in zip(got, want))
        if not ok: bad.append(f'{name} {pid}: printed {got}, sealed {want}')
    out[name] = {'rows': len(rows), 'with_history': shown, 'listed_not_on_table': len(set(recs) - set(rows))}
    if len(sys.argv) > 5:
        o, om = table(sys.argv[i + 2]); oh, orow = parse(om.group(0)); drop = lambda l: l[:col] + l[col + 1:]
        if drop(heads)[:col - 1] + drop(heads)[col:] != oh[:col - 1] + oh[col:]: bad.append(f'{name}: other column heads changed')
        if list(orow) != list(rows) or any(drop(rows[p]) != orow[p] for p in rows if len(rows[p]) == len(heads)): bad.append(f'{name}: another cell of the table changed')
        note = re.findall(r"<p class='note history'>(.*?)</p>", s); off = len(set(recs) - set(rows)); said = re.search(r'([\d,]+) more propert', note[0]) if note else None
        if len(note) != 1 or (int(said.group(1).replace(',', '')) if said else 0) != off: bad.append(f'{name}: the note does not give the {off} listed properties that are not on the table')
        head = re.sub(r"<p class='note history'>.*?</p>\n?", '', s[:m.start()])
        if head != o[:om.start()] or s[m.end():] != o[om.end():]: bad.append(f'{name}: text outside the table changed')
print(json.dumps({'bundle': os.path.basename(os.path.dirname(os.path.abspath(B))), 'sealed_properties': len(recs), **out, 'problems': len(bad), 'result': 'FAIL' if bad else 'PASS'}))
for b in bad[:12]: print('  ', b)
sys.exit(bool(bad))
