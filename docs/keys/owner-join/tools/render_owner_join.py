"""Renders the public and admin editions of one sealed Washington owner join bundle (HTML, then PDF via pdf_owner_join.js), the two
spreadsheets and the README. Reads only the sealed bundle. Usage: python3 -I render_owner_join.py <edition_dir>"""
import collections, csv, gzip, hashlib, html, json, os, subprocess, sys
ED = sys.argv[1].rstrip('/'); B = ED + '/bundle'; name = os.path.basename(ED)
E = lambda s: html.escape(str(s) if s is not None else '')
N = lambda v: f'{v:,}'
J = lambda p: json.load(open(f'{B}/data/{p}'))
JL = lambda p: [json.loads(l) for l in gzip.open(f'{B}/data/{p}', 'rt', encoding='utf-8')]
T = J('totals.json'); law = J('law.json'); gaps = J('gaps.json'); slices = J('slices.json'); man = json.load(open(f'{B}/manifest.json'))
parties = {p['party_id']: p for p in JL('parties.jsonl.gz')}; links = JL('links.jsonl.gz')
fac = {(f['lane'], f['facility']): f['label'] for f in J('facilities.json')}
LANE = {'ec': 'Elder care', 'mh': 'Mental health', 'ho': 'Housing', 'ph': 'Pharmacy'}; LO = {'ec': 0, 'mh': 1, 'ho': 2, 'ph': 3}
seal = hashlib.sha256(open(f'{B}/SHA256SUMS', 'rb').read()).hexdigest()
CSS = """body{font-family:Georgia,serif;font-size:10pt;color:#1d2329;line-height:1.35} h1{font-size:20pt;margin:0 0 6pt}
h2{font-size:14pt;border-bottom:1px solid #9aa5b1;padding-bottom:2pt;margin:14pt 0 6pt} h3{font-size:10.5pt;margin:8pt 0 3pt}
.page{page-break-before:always} table{border-collapse:collapse;width:100%;font-size:8pt;margin:3pt 0 7pt}
th,td{border:1px solid #c6ced6;padding:2pt 4pt;text-align:left;vertical-align:top} th{background:#eef2f5}
.law{border-left:3px solid #44617b;background:#f4f7fa;padding:5pt 8pt;margin:6pt 0;font-size:9.4pt} .note{color:#4a5560;font-size:8.8pt}
code{font-size:8pt} .cover{padding-top:30pt} .edition{font-family:sans-serif;font-size:10pt;color:#44617b;text-transform:uppercase;letter-spacing:1px}
.lk{break-inside:avoid;margin:0 0 6pt} .lk h3{margin:6pt 0 2pt;font-family:monospace;font-size:8.2pt}"""

def fl(lane, f): return '; '.join(fac.get((lane, x)) or x for x in f.split('; ')) if f else ''
def member_rows(l):
    ms = sorted((parties[m] for m in l['members']), key=lambda p: (LO[p['lane']], p['party_type'], p['name_as_listed'], p['record_id']))
    return ms
def pname(p): return p['name_as_listed'] or 'the source lists no name for this ID'
def lines(l):
    return [(p, '; '.join(p['facilities'])) for p in member_rows(l)]      # one line per member row; its facilities joined
def tbl(l):
    h = ['<table><tr><th>Name as listed</th><th>Lane</th><th>Role as listed</th><th>Facility or parcel</th><th>Record</th></tr>']
    for p, f in lines(l):
        h.append(f"<tr><td>{E(pname(p))}</td><td>{LANE[p['lane']]}</td><td>{E(p['role_as_listed'])}</td><td>{E(fl(p['lane'], f))}</td><td><code>{p['record_id'][:8]}</code></td></tr>")
    return ''.join(h) + '</table>'

oid = [l for l in links if l['level'] == 'official_id']; cross = [l for l in oid if l['cross_lane']]; within = [l for l in oid if not l['cross_lane']]
nm = [l for l in links if l['level'] == 'name_only']; pa = [l for l in links if l['level'] == 'name_and_address']; ao = [l for l in links if l['level'] == 'address_only']
byc = lambda d: ', '.join(f'{k} {N(v)}' for k, v in d.items()) or 'none'

def page(admin):
    kind = 'admin edition' if admin else 'public edition'
    H = [f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>',
         f'<div class="cover"><div class="edition">{kind}</div><h1>Washington owner join: who is listed across elder care, mental health, housing and pharmacy</h1>'
         f'<p>Edition <code>{E(name)}</code>. Seal <code>{seal[:12]}</code>. Draft, not a notice. It names no one as having done wrong.</p>'
         f'<p class="note">Every name here is printed as a government record lists it. An official ID is a number a government file gives; the same ID in two places is a shared official ID. '
         f'A shared name is never shown to be the same person or entity.</p></div>']
    H.append('<div class="page"><h2>Synopsis</h2><ol>')
    H.append(f"<li>{N(T['rows'])} party rows were read from four sealed Washington slices (elder care {N(T['rows_by_lane']['ec'])}, mental health {N(T['rows_by_lane']['mh'])}, housing {N(T['rows_by_lane']['ho'])}, pharmacy {N(T['rows_by_lane']['ph'])}). [slices.json, parties]</li>")
    H.append(f"<li>{N(T['l1_links'])} official IDs sit at two or more places (a place is a lane and a facility), out of {N(sum(T['distinct_official_ids_by_system'].values()))} distinct official IDs. [Finding 1, 2]</li>")
    H.append(f"<li>{N(T['l1_cross_lane'])} of those {N(T['l1_links'])} connect two or more lanes ({byc(T['l1_cross_lane_by_lanes'])}); {N(T['l1_within_lane_by_lane'].get('ec',0)+T['l1_within_lane_by_lane'].get('ho',0)+T['l1_within_lane_by_lane'].get('mh',0)+T['l1_within_lane_by_lane'].get('ph',0))} stay inside one lane at several facilities. [Finding 1, 2]</li>")
    H.append(f"<li>{N(T['name_groups_name_only_admin'])} names appear on rows of two or more lanes with no official ID between them ({byc(T['name_groups_name_only_by_lanes'])}), {N(T['name_group_member_rows'])} rows. These stay behind the admin gate" + ('; they are printed in this edition.' if admin else '; this edition gives counts only.') + ' [Finding 3]</li>')
    H.append(f"<li>{N(T['name_groups_public_v02']+T['name_groups_public_v02b'])} name-and-address matches across lanes. Only {N(T['rows_with_street_and_zip'])} of {N(T['rows'])} rows carry a street and ZIP at all, so the test cannot reach most rows. [Finding 4]</li>")
    H.append(f"<li>{N(T['address_only_groups'])} address-only groups (same street and ZIP, different names, two lanes). [Finding 3]</li></ol>")
    H.append('<h3>The law behind the owner lists</h3>' + ''.join(f"<div class='law'>&ldquo;{E(q['quote'])}&rdquo; &mdash; {E(q['cite'])} (eCFR, point in time {q['point_in_time']}). It is the reason the owner lists exist; nothing more is claimed from it.</div>" for q in law) + '</div>')
    H.append(f"<div class='page'><h2>Finding 1: official IDs that connect lanes ({N(len(cross))} of {N(len(oid))})</h2><p class='note'>Visibility public. Link rule V01: the same official ID on rows at two or more places. Each line ends with the first 8 characters of its record id.</p>")
    for l in cross: H.append(f"<div class='lk'><h3>{E(l['id_system'])} {E(l['id_value'])} &middot; {' + '.join(LANE[x] for x in l['lanes'])}</h3>{tbl(l)}</div>")
    H.append(f"</div><div class='page'><h2>Finding 2: official IDs at several facilities in one lane ({N(len(within))} of {N(len(oid))})</h2><p class='note'>Visibility public. By lane: {byc(T['l1_within_lane_by_lane'])}.</p>")
    for l in within: H.append(f"<div class='lk'><h3>{E(l['id_system'])} {E(l['id_value'])} &middot; {LANE[l['lanes'][0]]}, {len({tuple(p) for p in l['places']})} places</h3>{tbl(l)}</div>")
    H.append(f"</div><div class='page'><h2>Finding 3: names shared across lanes with no official ID between them</h2><p>{N(len(nm))} names, {N(T['name_group_member_rows'])} rows, of {N(T['rows'])} party rows. By lanes: {byc(T['name_groups_name_only_by_lanes'])}. Label <code>shared_detail_not_identity</code>, reason <code>name_only</code>: same name as listed, not shown to be the same person or entity. Address-only groups: {N(len(ao))}.</p>")
    if admin:
        for l in nm + ao: H.append(f"<div class='lk'><h3>{E(l['key'])} &middot; {' + '.join(LANE[x] for x in l['lanes'])} &middot; admin, {l['reason']}</h3>{tbl(l)}</div>")
    else: H.append("<p class='note'>The names themselves are in the admin edition.</p>")
    H.append(f"</div><div class='page'><h2>Finding 4: name and address</h2><p>{N(len(pa))} public name-and-address links. {N(T['rows_with_street_and_zip'])} of {N(T['rows'])} rows carry a street and ZIP, all of them elder care owner organizations. The housing files give a city and state for a HUD owner or agent and no street, and a county deed party has no address. A name-and-address match across lanes therefore cannot be tested here.</p>")
    H.append('<h2>Gaps</h2><ol>' + ''.join(f"<li>{E(g['text'])}</li>" for g in gaps) + '</ol></div>')
    H.append("<div class='page'><h2>How to check</h2><ol><li><code>cd bundle &amp;&amp; sha256sum -c SHA256SUMS</code> passes, and <code>sha256sum SHA256SUMS</code> equals the seal on the cover.</li>"
             "<li>Each printed line's record id begins the <code>record_id</code> of a row in <code>data/parties.jsonl.gz</code>; that row names its source slice record in the sealed slice named in <code>data/slices.json</code>.</li>"
             "<li>Every link member is a party row (<code>data/links.jsonl.gz</code> lists party ids). The counts on this page equal <code>data/totals.json</code>.</li></ol>"
             '<h2>Fingerprints</h2><table><tr><th>Input slice</th><th>Lane</th><th>Seal</th></tr>' + ''.join(f"<tr><td>{E(s['folder'])}</td><td>{LANE[s['lane']]}</td><td><code>{s['seal']}</code></td></tr>" for s in slices) +
             f"</table><p>Bundle seal <code>{seal}</code>. Key <code>{E(man['key_id'])} {E(man['key_version'])}</code>. Builder {man['builder_version']} <code>{man['builder_sha256'][:12]}</code>. Field list <code>{man['field_list_sha256'][:12]}</code>.</p></div></body></html>")
    return ''.join(H)

def csv_rows(admin):
    out = []
    for l in oid + (nm + ao if admin else []):
        for p, f in lines(l):
            out.append([l['level'], l['visibility'], l['label'], l['reason'], l['key'], LANE[p['lane']], p['party_type'], pname(p), p['role_as_listed'], f, fl(p['lane'], f), p['record_id']])
    return out
os.makedirs(f'{ED}/render', exist_ok=True)
for admin in (False, True):
    k = 'admin' if admin else 'public'
    open(f'{ED}/render/{k}.html', 'w', encoding='utf-8').write(page(admin))
    with open(f'{ED}/{name}-{k}.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['level', 'visibility', 'label', 'reason', 'link_key', 'lane', 'party_type', 'name_as_listed', 'role_as_listed', 'facility_ref', 'facility_label', 'record_id'])
        w.writerows(csv_rows(admin))
    subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pdf_owner_join.js'), B, f'{ED}/render/{k}.html', f'{ED}/{name}-{k}.pdf', f'{k} edition'], check=True, env=dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip()))
print(json.dumps({'public_csv_lines': len(csv_rows(False)), 'admin_csv_lines': len(csv_rows(True))}))
