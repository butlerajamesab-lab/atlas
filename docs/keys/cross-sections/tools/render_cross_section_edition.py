"""Renders the public and admin readable editions (HTML, then PDF via pdf_cross_section.js) of one sealed
cross-section edition. Reads only the sealed bundle. Usage: python3 -I render_cross_section_edition.py <edition_dir>"""
import collections, gzip, hashlib, html, json, os, subprocess, sys
E = lambda s: html.escape(str(s) if s is not None else '')
n = lambda v: f'{v:,}' if isinstance(v, int) else E(v)
LANE = {'ec': 'Elder care', 'mh': 'Mental health', 'ho': 'Housing'}
CSS = """body{font-family:Georgia,serif;font-size:10pt;color:#1d2329;line-height:1.35} h1{font-size:20pt;margin:0 0 6pt}
h2{font-size:14pt;border-bottom:1px solid #9aa5b1;padding-bottom:2pt;margin:14pt 0 6pt} h3{font-size:11pt;margin:10pt 0 4pt}
.page{page-break-before:always} table{border-collapse:collapse;width:100%;font-size:8.2pt;margin:4pt 0}
th,td{border:1px solid #c6ced6;padding:2pt 4pt;text-align:left;vertical-align:top} th{background:#eef2f5}
.law{border-left:3px solid #44617b;background:#f4f7fa;padding:5pt 8pt;margin:6pt 0;font-size:9.4pt} .note{color:#4a5560;font-size:8.8pt}
.tag{font-family:sans-serif;font-size:7.5pt;background:#7a2e2e;color:#fff;padding:0 3pt;border-radius:2pt} code{font-size:8.2pt}
.cover{padding-top:30pt} .edition{font-family:sans-serif;font-size:10pt;color:#44617b;text-transform:uppercase;letter-spacing:1px}"""

def md_lines(text):
    out = []
    for l in text.splitlines():
        if l.startswith('# '): continue
        if l.startswith('- '): out.append(f'<li>{E(l[2:])}</li>')
        elif l.strip(): out.append(f'<p>{E(l)}</p>')
    return '\n'.join(out).replace('<li>', '<ul><li>', 1).replace('</li>\n<p>', '</li></ul>\n<p>') + ('</ul>' if out and out[-1].startswith('<li>') else '')

def render(ed_dir, edition_kind):
    b = f'{ed_dir}/bundle'; J = lambda p: json.load(open(f'{b}/{p}'))
    man, tot, slices, cl, cs, law = J('manifest.json'), J('data/totals.json'), J('data/slices.json'), J('data/cross_lane.json'), J('data/cross_state.json'), J('data/law.json')
    rows = [json.loads(l) for l in gzip.open(f'{b}/data/rows.jsonl.gz', 'rt', encoding='utf-8')]
    seal = hashlib.sha256(open(f'{b}/SHA256SUMS', 'rb').read()).hexdigest()
    admin = edition_kind == 'admin'
    H = [f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>']
    H.append(f'<div class="cover"><div class="edition">{"Admin edition: includes name-only rows" if admin else "Public edition"}</div><h1>{E(man["title"])}</h1>')
    H.append(f'<p>One horizontal cross-section of the Luminari explorer, taken from every current sealed slice that carries it. Draft, not a notice.</p>')
    H.append(f'<table><tr><th>Edition</th><td><code>{E(man["edition"])}</code></td></tr><tr><th>Seal</th><td><code>{seal}</code></td></tr>'
             f'<tr><th>Answer key</th><td>{E(man["answer_key"]["id"])} v{E(man["answer_key"]["version"])}</td></tr>'
             f'<tr><th>Slices read</th><td>{n(tot["slices_read"])} (carrying it: {n(tot["slices_declaring"])})</td></tr>'
             f'<tr><th>Rows</th><td>{n(tot["rows"])} carried exactly as sealed</td></tr>'
             f'<tr><th>Who decides the spine rules</th><td>{E(man["spine_rules_owned_by"])}</td></tr></table>')
    sup = man.get('supersedes')
    H.append('<p class="note">' + (f'Supersedes edition <code>{E(sup["edition"])}</code>, seal <code>{E(sup["seal"])}</code>.' if sup else 'First edition of this cross-section.') + '</p>')
    V1_NOTE = 'Elder care Washington is read from slice v25 (it adds real estate). The national elder care roll-up v3 still pins v24; its next version pins v25.'
    if 'cover_note' in man:  # builder 0.2.0 and later
        H.append(f'<p class="note">{E(man["cover_note"])}</p></div>')
    else:  # a version 1 bundle (builder 0.1.0): render it exactly as the 0.1.0 renderer did
        H[-1] = f'<p class="note">{V1_NOTE}</p></div>'
    H.append('<div class="page"><h2>Synopsis</h2>' + md_lines(open(f'{b}/report/00-synopsis.md').read()) + '</div>')
    lawbox = ''.join(f'<div class="law"><b>{E(l["cite"])}</b>: "{E(l["quote"])}"<br><span class="note">eCFR point in time 2026-12-01; file sha256 {E(l["file_sha256"][:16])}…</span></div>' for l in law) or \
        '<div class="law">No rule is claimed for this cross-section. It sets records side by side; it does not say a rule was broken.</div>'
    if man.get('law_not_quoted'): lawbox += f'<p class="note">{E(man["law_not_quoted"])}</p>'
    readings = J('data/readings.json') if os.path.exists(f'{b}/data/readings.json') else []  # absent in version 1 bundles
    # Finding 1
    H.append('<div class="page"><h2>Finding 1. Where this cross-section is recorded</h2>' + lawbox)
    for rd in readings:
        H.append(f'<div class="law"><b>What a row means here, in the slices\' own words</b> (declared by {n(rd["declared_by_slices"])} slice{"" if rd["declared_by_slices"] == 1 else "s"}; text sha256 {E(rd["sha256"][:16])}…):<br>{E(rd["text"])}</div>')
    H.append('<p>Each line is one sealed slice. Population is what the slice counts against; rows are spine rows. A slice that does not declare this cross-section is listed at the end as not in this source.</p>')
    H.append('<table><tr><th>Lane</th><th>Jurisdiction</th><th>Slice</th><th>Population</th><th>Rows</th><th>Public</th><th>Admin</th></tr>')
    cnt = collections.Counter((r['folder'], r['row']['visibility']) for r in rows)
    for s in slices:
        if not s.get('declared'): continue
        d = s['declaration']
        H.append(f'<tr><td>{LANE[s["lane"]]}</td><td>{E(s["jurisdiction"])}{" (WA proof)" if s["role"] == "wa_proof" else ""}</td><td><code>{E(s["folder"])}</code></td>'
                 f'<td>{n(d.get("population_total"))} {E(d.get("population_unit"))}</td><td>{n(s["rows"])}</td><td>{n(cnt[(s["folder"], "public")])}</td><td>{n(cnt[(s["folder"], "admin")])}</td></tr>')
    H.append('</table>')
    nd = collections.Counter(s['lane'] for s in slices if not s.get('declared'))
    if nd: H.append('<p><b>Not in this source:</b> ' + '; '.join(f'{LANE[l]} ({n(c)} slices)' for l, c in sorted(nd.items())) + '. These read "not in this source", never 0.</p>')
    H.append('</div>')
    # Finding 2
    H.append(f'<div class="page"><h2>Finding 2. The same official ID in more than one lane ({n(len(cl))})</h2>' + lawbox)
    H.append('<p>Joined only by an official ID in one key system. A name or an address alone never joins two records here.</p>')
    if cl:
        H.append('<table><tr><th>ID</th><th>Name as listed</th><th>Where it appears</th></tr>')
        for g in cl:
            H.append(f'<tr><td><code>{E(g["key_system"])}:{E(g["key_value"])}</code></td><td>{E("; ".join(g["names_as_listed"]))}</td><td>' +
                     '<br>'.join(f'{LANE[a["lane"]]}, {E(a["jurisdiction"])}: {E(a["entity_name_as_listed"] or "(no name in slice)")} ({E(a["entity_id"])})' for a in g['appearances']) + '</td></tr>')
        H.append('</table>')
    else: H.append('<p>0 found. This means no official ID in this cross-section is shared by two lanes in these slices, not that no link exists outside them.</p>')
    H.append('</div>')
    # Finding 3
    H.append(f'<div class="page"><h2>Finding 3. The same official ID in more than one jurisdiction ({n(len(cs))})</h2>' + lawbox)
    if cs:
        H.append('<p>Ordered by ID. "Entities" counts the distinct facilities or properties the ID is tied to in each jurisdiction, as each slice lists them; the full list is in data/cross_state.json.</p>')
        H.append('<table><tr><th>ID</th><th>Name as listed</th><th>Jurisdictions (entities)</th></tr>')
        for g in cs:
            per = collections.Counter(); seen = set()
            for a in g['appearances']:
                k = (a['jurisdiction'], a['lane'], a['entity_id'])
                if k not in seen: seen.add(k); per[a['jurisdiction']] += 1
            H.append(f'<tr><td><code>{E(g["key_system"])}:{E(g["key_value"])}</code></td><td>{E("; ".join(g["names_as_listed"]))}</td><td>{", ".join(f"{j} ({c})" for j, c in sorted(per.items()))}</td></tr>')
        H.append('</table>')
    else: H.append('<p>0 found in these slices.</p>')
    H.append('</div>')
    # Finding 4
    adm = [r for r in rows if r['row']['visibility'] == 'admin']
    H.append(f'<div class="page"><h2>Finding 4. Rows behind the admin gate ({n(len(adm))})</h2>')
    H.append('<p>These rows rest on a name or an address alone (shared detail, not identity). Decided rule: an item that rests on one piece of evidence stays behind a human gate.</p>')
    byl = collections.Counter((r['lane'], r['row']['key_system']) for r in adm)
    if byl:
        H.append('<table><tr><th>Lane</th><th>Kind</th><th>Rows</th></tr>' + ''.join(f'<tr><td>{LANE[l]}</td><td>{E(k)}</td><td>{n(c)}</td></tr>' for (l, k), c in sorted(byl.items())) + '</table>')
    if admin and adm:
        H.append('<h3>Every admin row, by slice then row ID</h3><table><tr><th>Jurisdiction</th><th>Entity</th><th>Text as listed</th><th>Reason</th></tr>')
        for r in sorted(adm, key=lambda r: (r['lane'], r['jurisdiction'], r['folder'], r['row']['spine_row_id'])):
            x = r['row']
            H.append(f'<tr><td>{LANE[r["lane"]]}, {E(r["jurisdiction"])}</td><td>{E(r["entity_name_as_listed"] or "")} ({E(x["entity_id"])})</td><td><span class="tag">ADMIN</span> {E(x.get("name_as_listed") or x["key_value"])}</td><td>{E(x.get("visibility_reason") or x["label"])}</td></tr>')
        H.append('</table>')
    elif adm: H.append('<p>The public edition shows these as counts only. The admin edition lists each one.</p>')
    H.append('</div>')
    # Finding 5
    H.append('<div class="page"><h2>Finding 5. Washington, the proof set</h2><p>Washington is the proof set: whatever Washington gets, every state gets. These are the Washington figures in this cross-section, from the deep Washington slices.</p>')
    if tot['wa_proof']:
        H.append('<table><tr><th>Lane</th><th>Slice</th><th>Rows</th><th>Entities</th><th>Official IDs</th><th>Population</th></tr>')
        for l, w in sorted(tot['wa_proof'].items()):
            H.append(f'<tr><td>{LANE[l]}</td><td><code>{E(w["folder"])}</code></td><td>{n(w["rows"])}</td><td>{n(w["entities"])}</td><td>{n(w["official_ids"])}</td><td>{n(w["population_total"])} {E(w["population_unit"])}</td></tr>')
        H.append('</table>')
    else: H.append('<p>No deep Washington slice carries this cross-section; Washington appears only through the national slice.</p>')
    H.append('</div>')
    # How to check + fingerprints
    H.append('<div class="page"><h2>How to check this edition</h2><ol>'
             '<li>In the <code>bundle</code> folder run <code>sha256sum -c SHA256SUMS</code>: every line must say OK.</li>'
             '<li>The seal is <code>sha256sum SHA256SUMS</code>; it must equal the seal on the cover and in the registry.</li>'
             '<li>Every row in <code>data/rows.jsonl.gz</code> names its slice folder and seal. Open that slice, check its seal the same way, and find the row by <code>spine_row_id</code> in its <code>data/spine.json</code>: the row object must be identical.</li>'
             '<li>Each law quote must appear word for word in the eCFR file named in <code>data/law.json</code> (sha256 given).</li>'
             '<li>The cross lists can be recomputed from the rows: group official-ID rows by key system and value; keep those in two or more lanes, or two or more jurisdictions.</li>'
             + ('<li>If this edition supersedes one, <code>data/carry_forward.json</code> can be recomputed: compare that edition\'s rows with these by lane, jurisdiction, slice role and <code>spine_row_id</code>.</li>' if 'cover_note' in man else '') + '</ol>')
    H.append('<h2>Fingerprints</h2><h3>Files in this bundle</h3><table><tr><th>File</th><th>sha256</th></tr>' +
             ''.join(f'<tr><td><code>{E(k)}</code></td><td><code>{E(v)}</code></td></tr>' for k, v in man['files'].items()) + '</table>')
    H.append('<h3>Slices read</h3><table><tr><th>Slice</th><th>Seal</th><th>Carries it</th></tr>' +
             ''.join(f'<tr><td><code>{E(s["folder"])}</code></td><td><code>{E(s["seal"])}</code></td><td>{"yes" if s.get("declared") else "no"}</td></tr>' for s in slices) + '</table></div>')
    H.append('</body></html>')
    return '\n'.join(H)

def main(ed_dir):
    name = os.path.basename(ed_dir.rstrip('/'))
    js = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pdf_cross_section.js')
    for kind in ('public', 'admin'):
        h = f'/tmp/{name}-{kind}.html'; open(h, 'w').write(render(ed_dir, kind))
        subprocess.run(['node', js, f'{ed_dir}/bundle', h, f'{ed_dir}/{name}-{kind}.pdf', kind], check=True)
        print(kind, os.path.getsize(f'{ed_dir}/{name}-{kind}.pdf'))

if __name__ == '__main__':
    main(sys.argv[1])
