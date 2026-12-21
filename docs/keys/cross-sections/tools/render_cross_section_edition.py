"""Renders the public and admin readable editions (HTML, then PDF via pdf_cross_section.js) of one sealed
cross-section edition. Reads only the sealed bundle. From builder 0.3.0 it also prints the name index (inside
both PDFs when short, in numbered name volumes beside them when long) and writes the two spreadsheets.
Usage: python3 -I render_cross_section_edition.py <edition_dir>"""
import collections, csv, glob, gzip, hashlib, html, io, json, os, subprocess, sys, zipfile
INLINE_MAX_ROWS = 2000     # a name index up to this many rows is printed inside both PDFs
VOLUME_ROWS = 28000        # a longer one goes to name volumes of about this many rows, never splitting an entry
CSV_ZIP_OVER = 20 * 1024 * 1024
E = lambda s: html.escape(str(s) if s is not None else '')
n = lambda v: f'{v:,}' if isinstance(v, int) else E(v)
LANE = {'ec': 'Elder care', 'mh': 'Mental health', 'ho': 'Housing'}
CSS = """body{font-family:Georgia,serif;font-size:10pt;color:#1d2329;line-height:1.35} h1{font-size:20pt;margin:0 0 6pt}
h2{font-size:14pt;border-bottom:1px solid #9aa5b1;padding-bottom:2pt;margin:14pt 0 6pt} h3{font-size:11pt;margin:10pt 0 4pt}
.page{page-break-before:always} table{border-collapse:collapse;width:100%;font-size:8.2pt;margin:4pt 0}
th,td{border:1px solid #c6ced6;padding:2pt 4pt;text-align:left;vertical-align:top} th{background:#eef2f5}
.law{border-left:3px solid #44617b;background:#f4f7fa;padding:5pt 8pt;margin:6pt 0;font-size:9.4pt} .note{color:#4a5560;font-size:8.8pt}
.tag{font-family:sans-serif;font-size:7.5pt;background:#7a2e2e;color:#fff;padding:0 3pt;border-radius:2pt} code{font-size:8.2pt}
.cover{padding-top:30pt} .edition{font-family:sans-serif;font-size:10pt;color:#44617b;text-transform:uppercase;letter-spacing:1px}
.idx{column-count:2;column-gap:14pt;font-size:7.2pt;line-height:1.25} .e{margin:0 0 3.5pt} .h{break-after:avoid;break-inside:avoid} .h b{font-size:7.6pt}
.t{margin-left:7pt;break-inside:avoid;color:#2a323a} .d{margin-left:14pt} .k{font-family:monospace;font-size:6.6pt;color:#44617b} .f{color:#4a5560} h3.s{column-span:all}"""

def index_lines(b):
    p = f'{b}/data/name_index.jsonl.gz'
    return [json.loads(l) for l in gzip.open(p, 'rt', encoding='utf-8')] if os.path.exists(p) else []

def entries(index):
    """Consecutive index lines of one entry: A and C by (key system, key value); B one line each."""
    out = []
    for x in index:
        k = (x['section'], x['key_system'], x['key_value']) if x['section'] != 'B' else ('B', x['folder'], x['spine_row_id'])
        if out and out[-1][0] == k: out[-1][1].append(x)
        else: out.append((k, [x]))
    return out

def dtext(x):
    return '; '.join(f'{d[0]} {d[3]}' for d in x['details'] if d[2] == 'pdf' and d[0] != 'CMS flag')

def entry_html(k, rows):
    sec = k[0]; H = ['<div class="e">']
    flags = sorted({d[1] for x in rows for d in x['details'] if d[0] == 'CMS flag'})
    fl = f' <span class="f">CMS flags (Y): {E("; ".join(flags))}</span>' if flags else ''
    if sec == 'B':
        x = rows[0]
        H.append(f'<div class="h"><b>{E(x["name_as_listed"])}</b> <span class="f">named in the record of</span> {E(x["entity_name_as_listed"] or "(no name in slice)")} <span class="k">[{E(x["key_system"])}:{E(x["key_value"])}]</span>, {E(x["jurisdiction"])}, {LANE[x["lane"]]}</div>')
        H.append(f'<div class="t">{E(dtext(x))}</div>')
    else:
        names = sorted({x['name_as_listed'] for x in rows if x['name_as_listed']}, key=lambda t: (t.casefold(), t))
        head = f'<b>{E("; ".join(names))}</b>' if names else '<span class="f">the rows list no name for this ID</span>'
        H.append(f'<div class="h">{head} <span class="k">[{E(k[1])}:{E(k[2])}]</span>{fl}</div>')
        if not names:
            src = sorted({f'{f}: {v}' for x in rows for f, v in x['source_name_fields'].items()})
            if src: H.append(f'<div class="t"><span class="f">name fields the source record does carry:</span> {E("; ".join(src))}</div>')
        ties = collections.OrderedDict()
        for x in rows:
            ties.setdefault((x['jurisdiction'], x['lane'], x['entity_id'], x['entity_name_as_listed'] or ''), [])
            d = dtext(x)
            if d and d not in ties[(x['jurisdiction'], x['lane'], x['entity_id'], x['entity_name_as_listed'] or '')]: ties[(x['jurisdiction'], x['lane'], x['entity_id'], x['entity_name_as_listed'] or '')].append(d)
        for (j, l, eid, en), ds in ties.items():
            H.append(f'<div class="t"><b>{E(j)}</b> {E(en or "(no name in slice)")} ({E(eid)}), {LANE[l]}{": " if ds else ""}{E(ds[0]) if ds else ""}</div>' + ''.join(f'<div class="t d">{E(d)}</div>' for d in ds[1:]))
    H.append('</div>')
    return ''.join(H)

SEC_TITLE = {'A': 'Section A. Parties with an official ID and a name', 'B': "Section B. Names printed in a facility's own record, with no ID for the named party", 'C': 'Section C. Official IDs whose rows list no name'}
def index_html(ents, ns):
    H = []; cur = None
    for k, rows in ents:
        if k[0] != cur:
            if cur is not None: H.append('</div>')
            cur = k[0]; H.append(f'<h3>{SEC_TITLE[cur]}</h3><p class="note">{E(ns["field_list"]["sections"][cur])}</p><div class="idx">')
        H.append(entry_html(k, rows))
    if cur is not None: H.append('</div>')
    return '\n'.join(H)

def legend_html(ns):
    H = ['<h3>How to read the name index</h3>',
         '<p>A row is in this index when its slice seals it as public, it rests on an official ID, and it names a party. Either the party has its own official ID (Sections A and C), '
         'or the name is printed in the facility\'s own record and the source gives that party no ID (Section B). Rows behind the admin gate are not in it.</p>',
         '<p>Being named here is not a finding against anyone: it is what the government record lists. Two entries are the same party only when the key system and the ID in square brackets are the same. '
         'Every role, title and other value is printed exactly as the source record carries it. The short label before a value stands for the source field in this table.</p>',
         '<table><tr><th>Record stream</th><th>Label printed</th><th>Source field</th><th>Where</th></tr>']
    for st, m in ns['legend'].items():
        for l, f, kd in m['labels']:
            H.append(f'<tr><td><code>{E(st)}</code></td><td>{E(l)}</td><td><code>{E(f)}</code></td><td>{"PDF and spreadsheet" if kd == "pdf" else "spreadsheet" if kd == "csv" else "printed once below; spreadsheet"}</td></tr>')
        if m['flags']: H.append(f'<tr><td><code>{E(st)}</code></td><td>CMS flags (Y)</td><td>{E("; ".join(m["flags"]))}</td><td>PDF and spreadsheet, when the source value is Y</td></tr>')
    H.append('</table>')
    for st, m in ns['legend'].items():
        for f, vals in m['printed_once'].items():
            for v in vals: H.append(f'<div class="law"><b><code>{E(st)}</code>, source field <code>{E(f)}</code>, every row:</b> {E(v)}</div>')
    H.append(f'<p class="note">{E(ns["field_list"]["value_rule"])} {E(ns["field_list"]["left_out_on_purpose"])}</p>')
    return '\n'.join(H)

def volumes(ents):
    vols = [[]]; n_ = 0
    for k, rows in ents:
        if n_ and n_ + len(rows) > VOLUME_ROWS: vols.append([]); n_ = 0
        vols[-1].append((k, rows)); n_ += len(rows)
    return vols

def vol_label(v):
    def one(k, rows):
        if k[0] == 'A': return sorted({x['name_as_listed'] for x in rows if x['name_as_listed']}, key=lambda t: (t.casefold(), t))[0]
        if k[0] == 'B': return f"{rows[0]['jurisdiction']} {rows[0]['entity_id']}"
        return f'{k[1]}:{k[2]}'
    return f'Section {v[0][0][0]}: {one(*v[0])}', f'Section {v[-1][0][0]}: {one(*v[-1])}'

def write_csv(ed_dir, name, index, rows, kind):
    labels = []
    for x in index:
        for d in x['details']:
            if d[0] != 'CMS flag' and d[0] not in labels: labels.append(d[0])
    head = ['section', 'name_as_listed', 'key_system', 'key_value', 'lane', 'jurisdiction', 'facility_id', 'facility_name_as_listed', 'record_stream'] + labels + \
           ['cms_flags_y', 'source_name_fields', 'visibility', 'visibility_reason', 'slice_folder', 'spine_row_id']
    bio = io.StringIO(newline=''); w = csv.writer(bio, lineterminator='\r\n'); w.writerow(head)
    for x in index:
        d = {a[0]: a[3] for a in x['details'] if a[0] != 'CMS flag'}
        w.writerow([x['section'], x['name_as_listed'], x['key_system'], x['key_value'], LANE[x['lane']], x['jurisdiction'], x['entity_id'], x['entity_name_as_listed'] or '', x['stream']] +
                   [d.get(l, '') for l in labels] + ['; '.join(a[1] for a in x['details'] if a[0] == 'CMS flag'), '; '.join(f'{f}: {v}' for f, v in sorted(x['source_name_fields'].items())), 'public', '', x['folder'], x['spine_row_id']])
    if kind == 'admin':
        for r in sorted((r for r in rows if r['row']['visibility'] == 'admin'), key=lambda r: (r['lane'], r['jurisdiction'], r['folder'], r['row']['spine_row_id'])):
            x = r['row']
            w.writerow(['admin', x.get('name_as_listed') or '', x['key_system'], x['key_value'], LANE[r['lane']], r['jurisdiction'], x['entity_id'], r['entity_name_as_listed'] or '', ''] + [''] * len(labels) +
                       ['', '', 'admin', x.get('visibility_reason') or x['label'], r['folder'], x['spine_row_id']])
    data = ('\ufeff' + bio.getvalue()).encode('utf-8'); base = f'{name}-names-{kind}.csv'
    for old in (f'{ed_dir}/{base}', f'{ed_dir}/{base}.zip'):
        if os.path.exists(old): os.remove(old)
    if len(data) > CSV_ZIP_OVER:
        zi = zipfile.ZipInfo(base, date_time=(2026, 12, 21, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = 0o644 << 16
        with zipfile.ZipFile(f'{ed_dir}/{base}.zip', 'w') as z: z.writestr(zi, data, compresslevel=9)
        return base + '.zip'
    open(f'{ed_dir}/{base}', 'wb').write(data); return base

def md_lines(text):
    out = []
    for l in text.splitlines():
        if l.startswith('# '): continue
        if l.startswith('- '): out.append(f'<li>{E(l[2:])}</li>')
        elif l.strip(): out.append(f'<p>{E(l)}</p>')
    return '\n'.join(out).replace('<li>', '<ul><li>', 1).replace('</li>\n<p>', '</li></ul>\n<p>') + ('</ul>' if out and out[-1].startswith('<li>') else '')

def render(ed_dir, edition_kind, ents=None, vols=None, files=None):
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
    # Finding 6: the name index (builder 0.3.0 and later)
    if os.path.exists(f'{b}/data/name_index_summary.json'):
        ns = J('data/name_index_summary.json'); name = man['edition']
        H.append(f'<div class="page"><h2>Finding 6. Everyone named, with the role the source states ({n(ns["party_rows"])} public rows)</h2>')
        if not ns['party_rows']:
            H.append(f'<p>No public row of this cross-section names a party: {n(ns["non_party_rows"])} public rows are keyed by the facility\'s own number with no name, and {n(tot["admin_rows"])} rows are behind the admin gate. This does not mean no one is involved. The facilities themselves are named in each state\'s slice.</p></div>')
        else:
            H.append(f'<p>Section A: {n(ns["section_A_ids"])} official IDs with a name, on {n(ns["section_A_rows"])} rows. Section B: {n(ns["section_B_rows"])} names printed in a facility\'s own record. Section C: {n(ns["section_C_ids"])} official IDs whose rows list no name, on {n(ns["section_C_rows"])} rows.'
                     + (f' {n(ns["non_party_rows"])} more public rows are keyed by the facility\'s own number and name no other party.' if ns['non_party_rows'] else '') + '</p>')
            if man['spine_id'] == 'ownership': H.append('<p><b>Not in this source yet:</b> board members of nonprofit owners as IRS Form 990 lists them. No sealed slice carries them. This is a gap, not a finding that there are none. Directors, officers and governing-body members that CMS lists are printed, under the role CMS gives them.</p>')
            H.append(legend_html(ns))
            H.append(f'<p>The same rows as a spreadsheet: <code>{E(files["csv_" + edition_kind])}</code>, beside this PDF.' + (' It adds the admin rows, each marked admin.' if admin else '') + '</p>')
            if vols:
                H.append(f'<p>The index is long, so it is printed in {n(len(vols))} name volume{"" if len(vols) == 1 else "s"} beside this PDF. Each holds public rows only.</p><table><tr><th>Volume</th><th>File</th><th>First entry</th><th>Last entry</th><th>Rows</th></tr>')
                for i, v in enumerate(vols):
                    a, z = vol_label(v)
                    H.append(f'<tr><td>{i + 1} of {len(vols)}</td><td><code>{E(files["vols"][i])}</code></td><td>{E(a)}</td><td>{E(z)}</td><td>{n(sum(len(r) for _, r in v))}</td></tr>')
                H.append('</table></div>')
            else:
                H.append('</div><div class="page"><h2>Name index</h2>' + index_html(ents, ns) + '</div>')
    # How to check + fingerprints
    H.append('<div class="page"><h2>How to check this edition</h2><ol>'
             '<li>In the <code>bundle</code> folder run <code>sha256sum -c SHA256SUMS</code>: every line must say OK.</li>'
             '<li>The seal is <code>sha256sum SHA256SUMS</code>; it must equal the seal on the cover and in the registry.</li>'
             '<li>Every row in <code>data/rows.jsonl.gz</code> names its slice folder and seal. Open that slice, check its seal the same way, and find the row by <code>spine_row_id</code> in its <code>data/spine.json</code>: the row object must be identical.</li>'
             '<li>Each law quote must appear word for word in the eCFR file named in <code>data/law.json</code> (sha256 given).</li>'
             '<li>The cross lists can be recomputed from the rows: group official-ID rows by key system and value; keep those in two or more lanes, or two or more jurisdictions.</li>'
             + ('<li>If this edition supersedes one, <code>data/carry_forward.json</code> can be recomputed: compare that edition\'s rows with these by lane, jurisdiction, slice role and <code>spine_row_id</code>.</li>' if 'cover_note' in man else '')
             + ('<li>Each line of <code>data/name_index.jsonl.gz</code> names its slice and its <code>spine_row_id</code>; the row with that ID in <code>data/rows.jsonl.gz</code> gives the <code>record_id</code>. Open that slice\'s <code>data/records_spine.json</code>, find the record, and compare each printed value with the source field the legend names: they must be equal, character for character.</li>' if os.path.exists(f'{b}/data/name_index_summary.json') else '') + '</ol>')
    H.append('<h2>Fingerprints</h2><h3>Files in this bundle</h3><table><tr><th>File</th><th>sha256</th></tr>' +
             ''.join(f'<tr><td><code>{E(k)}</code></td><td><code>{E(v)}</code></td></tr>' for k, v in man['files'].items()) + '</table>')
    H.append('<h3>Slices read</h3><table><tr><th>Slice</th><th>Seal</th><th>Carries it</th></tr>' +
             ''.join(f'<tr><td><code>{E(s["folder"])}</code></td><td><code>{E(s["seal"])}</code></td><td>{"yes" if s.get("declared") else "no"}</td></tr>' for s in slices) + '</table></div>')
    H.append('</body></html>')
    return '\n'.join(H)

def main(ed_dir):
    ed_dir = ed_dir.rstrip('/'); name = os.path.basename(ed_dir); b = f'{ed_dir}/bundle'
    js = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pdf_cross_section.js')
    index = index_lines(b); ents = entries(index); files = {}; vols = None
    for old in glob.glob(f'{ed_dir}/{name}-names-*'): os.remove(old)
    if index:
        rows = [json.loads(l) for l in gzip.open(f'{b}/data/rows.jsonl.gz', 'rt', encoding='utf-8')]
        for kind in ('public', 'admin'): files['csv_' + kind] = write_csv(ed_dir, name, index, rows, kind)
        del rows
        if len(index) > INLINE_MAX_ROWS:
            vols = volumes(ents); files['vols'] = [f'{name}-names-{i + 1:02d}-of-{len(vols):02d}.pdf' for i in range(len(vols))]
            ns = json.load(open(f'{b}/data/name_index_summary.json')); man = json.load(open(f'{b}/manifest.json'))
            seal = hashlib.sha256(open(f'{b}/SHA256SUMS', 'rb').read()).hexdigest()
            for i, v in enumerate(vols):
                a, z = vol_label(v)
                H = [f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>',
                     f'<div class="edition">Name index, volume {i + 1} of {len(vols)}: public rows only</div><h1>{E(man["title"])}</h1>',
                     f'<table><tr><th>Edition</th><td><code>{E(name)}</code></td></tr><tr><th>Seal</th><td><code>{seal}</code></td></tr><tr><th>This volume</th><td>{E(a)} to {E(z)}; {n(sum(len(r) for _, r in v))} rows</td></tr></table>',
                     '<p class="note">Being named here is not a finding against anyone: it is what the government record lists. Two entries are the same party only when the key system and the ID in square brackets are the same. The legend (which source field each label stands for) is under Finding 6 of the edition\'s main PDF.</p>',
                     index_html(v, ns), '</body></html>']
                h = f'/tmp/{name}-names-{i + 1:02d}.html'; open(h, 'w').write('\n'.join(H))
                subprocess.run(['node', js, b, h, f'{ed_dir}/{files["vols"][i]}', f'name index, volume {i + 1} of {len(vols)}'], check=True)
                os.remove(h); print(files['vols'][i], os.path.getsize(f'{ed_dir}/{files["vols"][i]}'), flush=True)
    for kind in ('public', 'admin'):
        h = f'/tmp/{name}-{kind}.html'; open(h, 'w').write(render(ed_dir, kind, ents, vols, files))
        subprocess.run(['node', js, b, h, f'{ed_dir}/{name}-{kind}.pdf', kind + ' edition'], check=True)
        print(kind, os.path.getsize(f'{ed_dir}/{name}-{kind}.pdf'))

if __name__ == '__main__':
    main(sys.argv[1])
