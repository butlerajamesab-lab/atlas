"""Renders the public edition of one sealed national owner join bundle (HTML, then PDF via pdf_owner_join.js), the spreadsheet and the README.
There is no admin edition (key item UJ-10). Reads only the sealed bundle. Usage: python3 -I render_us_owner_join.py <edition_dir>"""
import collections, csv, gzip, hashlib, html, json, os, subprocess, sys, zipfile
ED = sys.argv[1].rstrip('/'); B = ED + '/bundle'; name = os.path.basename(ED)
E = lambda s: html.escape(str(s) if s is not None else ''); N = lambda v: f'{v:,}'
J = lambda p: json.load(open(f'{B}/data/{p}')); JL = lambda p: [json.loads(l) for l in gzip.open(f'{B}/data/{p}', 'rt', encoding='utf-8')]
T = J('totals.json'); law = J('law.json'); gaps = J('gaps.json'); slices = J('slices.json'); man = json.load(open(f'{B}/manifest.json'))
parties = {p['party_id']: p for p in JL('parties.jsonl.gz')}; links = JL('links.jsonl.gz')
fac = {(f['state'], f['lane'], f['facility']): f['label'] for f in J('facilities.json')}
LANE = {'ec': 'Elder care', 'mh': 'Mental health', 'ho': 'Housing', 'ph': 'Pharmacy'}; LS = {'ec': 'EC', 'mh': 'MH', 'ho': 'HO', 'ph': 'PH'}
KIND = {'individual': 'person', 'organization': 'company', 'unknown': 'person or company not given'}
SRC = {'ec_owner_individual': 'CMS skilled nursing owner individuals file', 'ec_owner_org': 'CMS skilled nursing owner organizations file', 'mh_owner_individual': 'CMS hospital owner individuals file',
       'mh_owner_org': 'CMS hospital owner organizations file', 'ec_prescriber': 'prescriber NPI', 'mh_prescriber': 'prescriber NPI', 'ph_owner_prescriber': 'prescriber NPI', 'ho_hud_individual': 'HUD individual participant'}
seal = hashlib.sha256(open(f'{B}/SHA256SUMS', 'rb').read()).hexdigest()
CSS = """body{font-family:Georgia,serif;font-size:9.6pt;color:#1d2329;line-height:1.32} h1{font-size:19pt;margin:0 0 6pt} h2{font-size:13pt;border-bottom:1px solid #9aa5b1;padding-bottom:2pt;margin:12pt 0 5pt}
.page{page-break-before:always} table{border-collapse:collapse;width:100%;font-size:8pt;margin:3pt 0 7pt} th,td{border:1px solid #c6ced6;padding:2pt 4pt;text-align:left;vertical-align:top} th{background:#eef2f5}
.law{border-left:3px solid #44617b;background:#f4f7fa;padding:5pt 8pt;margin:6pt 0;font-size:9.2pt} .note{color:#4a5560;font-size:8.6pt} code{font-size:7.6pt}
.cover{padding-top:30pt} .edition{font-family:sans-serif;font-size:10pt;color:#44617b;text-transform:uppercase;letter-spacing:1px}
.en{break-inside:avoid;margin:0 0 5pt;font-size:8.2pt;line-height:1.25;border-top:1px solid #e1e6eb;padding-top:2pt} .en b{font-family:monospace;font-size:8pt} .st{font-family:monospace;font-size:7pt;color:#33414e} .nm{color:#1d2329}"""
def entry(l):
    ms = [parties[m] for m in l['members']]
    by = collections.defaultdict(list)
    for p in ms: by[p['state']].append(p)
    src = ', '.join(sorted({SRC.get(t, 'the source file') for t in l['kind_party_types']})) if l['kind'] != 'unknown' else 'the HUD file does not say'
    names = '; '.join(f"{E(n)}{' (' + str(c) + ' rows)' if c > 1 else ''}" for n, c in l['names'][:4]) + (f" and {len(l['names']) - 4} more spellings" if len(l['names']) > 4 else '') if l['names'] else 'the source lists no name for this ID'
    h = [f"<div class='en'><b>{E(l['id_system'])} {E(l['id_value'])}</b> &middot; {KIND[l['kind']]} ({E(src)}) &middot; {len(l['states'])} states &middot; {' + '.join(LANE[x] for x in l['lanes'])} &middot; {l['facilities']} facilities<br><span class='nm'>{names}</span><br>"]
    for st in l['states']:
        rs = sorted(by[st], key=lambda p: (p['lane'], p['record_id'])); ids = ' '.join(p['record_id'][:8] for p in rs[:6]); more = f" +{len(rs) - 6} more" if len(rs) > 6 else ''
        h.append(f"<span class='st'>{st} {'/'.join(sorted({LS[p['lane']] for p in rs}))} {len(rs)}: {ids}{more}</span> ")
    return ''.join(h) + '</div>'
def page():
    H = [f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>',
         f'<div class="cover"><div class="edition">public edition</div><h1>Official IDs held in two or more states: owners, managers and prescribers across elder care, mental health, housing and pharmacy</h1>'
         f'<p>Edition <code>{E(name)}</code>. Seal <code>{seal[:12]}</code>. Draft, not a notice. It names no one as having done wrong.</p>'
         f'<p class="note">Every name here is printed as a government record lists it. An official ID is a number a government file gives; the same ID on records in two states is a shared official ID. A state is the state of the slice that holds the record. '
         f'Two states side by side are two records, not a conclusion about anyone. A shared name is never shown to be the same person or entity.</p></div>']
    tot_ids = sum(T['distinct_official_ids_by_system'].values()); k = T['ids_in_two_or_more_states_by_kind']
    H.append('<div class="page"><h2>Synopsis</h2><ol>')
    H.append(f"<li>{N(T['rows'])} party rows were read from {T['slices']} sealed slices in {T['jurisdictions']} jurisdictions (elder care {N(T['rows_by_lane']['ec'])}, mental health {N(T['rows_by_lane']['mh'])}, housing {N(T['rows_by_lane']['ho'])}, pharmacy {N(T['rows_by_lane']['ph'])}); {N(T['rows_with_an_official_id'])} carry an official ID. [slices.json]</li>")
    H.append(f"<li>{N(T['ids_in_two_or_more_states'])} of {N(tot_ids)} distinct official IDs are held on records of two or more states, {N(T['member_rows_of_cross_state_ids'])} member rows. By system: {', '.join(f'{a} {N(b)}' for a, b in T['ids_in_two_or_more_states_by_system'].items())}. [Findings 1 to 3]</li>")
    H.append(f"<li>By the source's own file or column: {N(k.get('individual', 0))} persons, {N(k.get('organization', 0))} companies, {N(k.get('unknown', 0))} HUD participants whose file does not say. [Findings 1 to 3]</li>")
    H.append(f"<li>{N(T['ids_in_ten_or_more_states_by_kind'].get('individual', 0))} persons, {N(T['ids_in_ten_or_more_states_by_kind'].get('organization', 0))} companies and {N(T['ids_in_ten_or_more_states_by_kind'].get('unknown', 0))} HUD participants are held in ten or more states, of the {N(T['ids_in_two_or_more_states'])} IDs in two or more.</li>")
    H.append(f"<li>An individual's NPI (the prescribers) is held in one state only here: 0 of {N(T['distinct_official_ids_by_system'].get('npi', 0))} NPIs sit in two states by official ID. A person reaches a second state through the PECOS associate ID on a facility's owner file.</li>")
    H.append("<li>There is no admin edition: every link here is an official ID link, which the Prism link key makes public. A shared name across states is the admin kind and is not built in this version.</li></ol>")
    H.append('<h3>The law behind the owner lists</h3>' + ''.join(f"<div class='law'>&ldquo;{E(q['quote'])}&rdquo; &mdash; {E(q['cite'])} (eCFR, point in time {q['point_in_time']}). It is the reason the owner lists exist; nothing more is claimed from it.</div>" for q in law) + '</div>')
    H.append('<div class="page"><h2>IDs by number of states</h2><table><tr><th>States</th><th>IDs</th></tr>' + ''.join(f'<tr><td>{a}</td><td>{N(b)}</td></tr>' for a, b in sorted(T['ids_in_two_or_more_states_by_state_count'].items(), key=lambda t: int(t[0]))) + f'</table><p class="note">Out of {N(T["ids_in_two_or_more_states"])} IDs in two or more states.</p>')
    H.append('<h2>Cross-state IDs touching each state</h2><table><tr><th>State</th><th>IDs</th><th>State</th><th>IDs</th><th>State</th><th>IDs</th><th>State</th><th>IDs</th></tr>')
    st = sorted(T['ids_with_a_state_in_each'].items())
    for i in range(0, len(st), 4): H.append('<tr>' + ''.join(f'<td>{a}</td><td>{N(b)}</td>' for a, b in st[i:i + 4]) + '<td></td><td></td>' * (4 - len(st[i:i + 4])) + '</tr>')
    H.append(f'</table><p class="note">Out of {N(T["ids_in_two_or_more_states"])} IDs in two or more states; an ID touches every state it is held in.</p></div>')
    for tag, ttl, kd in (('1', 'persons', 'individual'), ('2', 'companies', 'organization'), ('3', 'HUD participants (the file does not say person or company)', 'unknown')):
        ls = [l for l in links if l['kind'] == kd]
        H.append(f"<div class='page'><h2>Finding {tag}: {ttl} held in two or more states ({N(len(ls))} of {N(len(links))})</h2><p class='note'>Visibility public. Each entry: system and value, kind and where the kind comes from, lanes, number of facilities, the names as listed, then state by state: lanes, rows, and the first 8 characters of the record ids (at most six per state; the spreadsheet holds every row).</p>")
        H.extend(entry(l) for l in ls); H.append('</div>')
    H.append('<div class="page"><h2>Gaps</h2><ol>' + ''.join(f"<li>{E(g['text'])}</li>" for g in gaps) + '</ol>')
    H.append("<h2>How to check</h2><ol><li><code>cd bundle &amp;&amp; sha256sum -c SHA256SUMS</code> passes, and <code>sha256sum SHA256SUMS</code> equals the seal on the cover.</li>"
             "<li>Each printed record id begins the <code>record_id</code> of a row in <code>data/parties.jsonl.gz</code>; that row names its source slice in <code>data/slices.json</code>.</li>"
             "<li>The counts on these pages equal <code>data/totals.json</code>; every link member is a party row (<code>data/links.jsonl.gz</code> lists party ids).</li></ol>"
             f'<h2>Fingerprints</h2><p>Bundle seal <code>{seal}</code>. Key <code>{E(man["key_id"])} {E(man["key_version"])}</code>. Builder {man["builder_version"]} <code>{man["builder_sha256"][:12]}</code>. Field list <code>{man["field_list_sha256"][:12]}</code>. Slice list <code>{man["slice_list_sha256"][:12]}</code>. The {len(slices)} input slices and their seals are in <code>data/slices.json</code>.</p></div></body></html>')
    return ''.join(H)
rows = []
for l in links:
    for m in l['members']:
        p = parties[m]; fr = '; '.join(p['facilities']); fl = '; '.join(fac.get((p['state'], p['lane'], f)) or f for f in p['facilities'])
        rows.append([l['id_system'], l['id_value'], l['kind'], p['state'], LANE[p['lane']], p['party_type'], p['name_as_listed'] or 'the source lists no name for this ID', p['role_as_listed'], fr, fl, p['record_id']])
rows.sort(key=lambda r: (r[0], r[1], r[3], r[10]))
os.makedirs(f'{ED}/render', exist_ok=True)
open(f'{ED}/render/public.html', 'w', encoding='utf-8').write(page())
csvp = f'{ED}/{name}-public.csv'
with open(csvp, 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh); w.writerow(['id_system', 'id_value', 'kind', 'state', 'lane', 'party_type', 'name_as_listed', 'role_as_listed', 'facility_ref', 'facility_label', 'record_id']); w.writerows(rows)
subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pdf_owner_join.js'), B, f'{ED}/render/public.html', f'{ED}/{name}-public.pdf', 'public edition'], check=True,
               env=dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip()))
zipped = os.path.getsize(csvp) > 20 * 1024 * 1024
if zipped:
    with zipfile.ZipFile(csvp + '.zip', 'w', zipfile.ZIP_DEFLATED) as z: z.write(csvp, os.path.basename(csvp))
    os.remove(csvp)
print(json.dumps({'csv_lines': len(rows), 'csv_zipped': zipped}))
