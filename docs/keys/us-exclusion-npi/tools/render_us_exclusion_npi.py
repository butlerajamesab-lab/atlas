"""Renders the public edition of one sealed cross-state exclusions bundle (HTML, PDF via pdf_owner_join.js), the spreadsheet and nothing else.
There is no admin edition (key item EX-10). Reads only the sealed bundle. Usage: python3 -I render_us_exclusion_npi.py <edition_dir>"""
import collections, csv, gzip, hashlib, html, json, os, subprocess, sys
ED = sys.argv[1].rstrip('/'); B = ED + '/bundle'; name = os.path.basename(ED)
E = lambda s: html.escape(str(s) if s is not None else ''); N = lambda v: f'{v:,}'
J = lambda p: json.load(open(f'{B}/data/{p}')); JL = lambda p: [json.loads(l) for l in gzip.open(f'{B}/data/{p}', 'rt', encoding='utf-8')]
T = J('totals.json'); law = J('law.json'); gaps = J('gaps.json'); slices = J('slices.json'); man = json.load(open(f'{B}/manifest.json')); rows = JL('rows.jsonl.gz')
LANE = {'mh': 'mental health', 'ph': 'pharmacy'}
seal = hashlib.sha256(open(f'{B}/SHA256SUMS', 'rb').read()).hexdigest()
D = lambda d: f'{d[:4]}-{d[4:6]}-{d[6:]}' if len(d) == 8 and d.isdigit() else d
CSS = """body{font-family:Georgia,serif;font-size:9.6pt;color:#1d2329;line-height:1.32} h1{font-size:19pt;margin:0 0 6pt} h2{font-size:13pt;border-bottom:1px solid #9aa5b1;padding-bottom:2pt;margin:12pt 0 5pt}
.page{page-break-before:always} table{border-collapse:collapse;width:100%;font-size:8pt;margin:3pt 0 7pt} th,td{border:1px solid #c6ced6;padding:2pt 4pt;text-align:left;vertical-align:top} th{background:#eef2f5}
.law{border-left:3px solid #44617b;background:#f4f7fa;padding:5pt 8pt;margin:6pt 0;font-size:9.2pt} .note{color:#4a5560;font-size:8.6pt} code{font-size:7.6pt}
.cover{padding-top:30pt} .edition{font-family:sans-serif;font-size:10pt;color:#44617b;text-transform:uppercase;letter-spacing:1px}
.en{break-inside:avoid;margin:0 0 5pt;font-size:8.2pt;line-height:1.25;border-top:1px solid #e1e6eb;padding-top:2pt} .en b{font-family:monospace;font-size:8pt} .st{font-family:monospace;font-size:7pt;color:#33414e}"""
def names_of(r): return sorted({x['name'] for x in r['exclusion_records']})
def entry(r):
    ex = '; '.join(f"{E(x['excltype'])} dated {D(x['excldate'])}, state on OIG's exclusion record: {E(x['state'] or 'none given')}" + (f", waiver state field: {E(x['wvrstate'])}" if x['wvrstate'] else '') for x in r['exclusion_records'])
    hh = ' &middot; '.join(f"state of the slice where this NPI is held: <b>{E(h['state'])}</b> ({' and '.join(LANE[l] for l in h['lanes'])}); Part D row {' '.join(i[:8] for i in h['part_d_record_ids'])}; exclusion row {' '.join(i[:8] for i in h['exclusion_record_ids']) or 'not in the slice'}" for h in r['held_in'])
    two = 'two states are named on these records' if r['second_state'] else 'one state is named on these records'
    return f"<div class='en'><b>NPI {E(r['npi'])}</b> &middot; {E('; '.join(names_of(r)))}<br>{ex}<br><span class='st'>{hh} &middot; {two}</span></div>"
def page():
    t = T; late = t['npis_dated_2024_or_later']
    H = [f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>',
         f'<div class="cover"><div class="edition">public edition</div><h1>The OIG exclusion list matched by NPI across every state we hold</h1>'
         f'<p>Edition <code>{E(name)}</code>. Seal <code>{seal[:12]}</code>. Draft, not a notice. It names no one as having done wrong.</p>'
         f'<p class="note">Every name here is printed as OIG\'s list prints it. The NPI is the only join; a name is shown and never used to match anyone. Two states side by side are two records, not a conclusion about anyone.</p></div>',
         '<div class="page"><h2>Synopsis</h2><ol>',
         f"<li>The OIG list (current, {N(t['list_rows'])} rows) holds {N(t['list_person_rows'])} person rows; {N(t['list_person_rows'] - t['list_person_rows_no_npi'])} carry an NPI and {N(t['list_npis_not_reinstated'])} distinct NPIs are not reinstated. [data/totals.json]</li>",
         f"<li>{N(t['npis_matched'])} of those {N(t['list_npis_not_reinstated'])} NPIs are held in a slice we hold, one row each, matched against every NPI in every mental health and pharmacy slice at once ({N(t['prescriber_npis_nationally'])} distinct Part D 2024 prescriber NPIs). A scan of all 210 slices (elder care, mental health, housing, pharmacy) found 0 of the list's NPIs in elder care or housing. [results/leie-npi-scan-v1.json]</li>",
         f"<li>{N(t['npis_second_state'])} of {N(t['npis_matched'])} rows name two states: the state on OIG's exclusion record differs from the state of the slice where the NPI is held. {N(t['npis_matched'] - t['npis_second_state'])} name one state on both. [Findings]</li>",
         f"<li>{N(t['records'])} exclusion records for these {N(t['npis_matched'])} NPIs ({t['npis_with_two_exclusion_records']} NPIs have two records); {late} of {N(t['npis_matched'])} NPIs carry an exclusion dated 2024 or later. [data/rows.jsonl.gz]</li>",
         f"<li>{N(t['list_person_rows_no_npi'])} person rows on the list have no NPI. They are counted and matched to no one. Pairings with NPPES are not in this version. [Gaps]</li>",
         "<li>There is no admin edition: every row rests on two official records, an exclusion list row and a Part D row in a slice, joined by the NPI.</li></ol>",
         '<h2>The law behind the list</h2>']
    for q in law: H.append(f"<div class='law'>&ldquo;{E(q['quote'])}&rdquo; &mdash; {E(q['cite'])} (eCFR, point in time {q['point_in_time']}). It is the reason the list exists; nothing more is claimed from it.</div>")
    H.append("<h2>How to read these pages</h2><ul>"
             "<li>An exclusion applies to federal health programs in every state. The state on OIG's exclusion record is where OIG lists the party; a second state beside it is not a gap in the exclusion.</li>"
             "<li>This is the current list. A party not on it is not currently excluded; that is not the same as never excluded. Reinstated parties are not counted, and a waiver state is shown only as its own field, never as a place the NPI is held.</li>"
             "<li>Part D 2024 is a yearly total for 2024. It says nothing about the time before or after an exclusion date, and these pages make no such statement.</li>"
             "<li>A state here is the state of the slice holding the record, or the state on OIG's exclusion record. Neither is where anyone lives or works.</li></ul>")
    H.append(f"<h2>Counts</h2><table><tr><th>Exclusion type</th>{''.join(f'<th>{E(k)}</th>' for k in t['types'])}</tr><tr><td>records</td>{''.join(f'<td>{N(v)}</td>' for v in t['types'].values())}</tr></table>"
             f"<table><tr><th>Year of exclusion date</th>{''.join(f'<th>{E(k)}</th>' for k in t['years'])}</tr><tr><td>records</td>{''.join(f'<td>{N(v)}</td>' for v in t['years'].values())}</tr></table>"
             f"<table><tr><th>Slice state</th>{''.join(f'<th>{E(k)}</th>' for k in t['by_slice_state'])}</tr><tr><td>NPIs of {N(t['npis_matched'])}</td>{''.join(f'<td>{N(v)}</td>' for v in t['by_slice_state'].values())}</tr></table>")
    by = collections.defaultdict(list)
    for r in rows:
        for h in r['held_in']: by[h['state']].append(r)
    H.append(f"<div class='page'><h2>Findings: every row, grouped by the state of the slice where the NPI is held ({N(t['npis_matched'])} of {N(t['list_npis_not_reinstated'])} NPIs on the list)</h2><p class='note'>Visibility public. Each entry: the NPI, the name as OIG prints it, each exclusion record (type, date, state on the record), then the state of the slice, the lane, and the first 8 characters of the record ids.</p>")
    for st in sorted(by): H.append(f"<h2>{E(st)}: {len(by[st])} of {N(t['npis_matched'])}</h2>" + ''.join(entry(r) for r in sorted(by[st], key=lambda r: r['npi'])))
    H.append('</div><div class="page"><h2>Gaps</h2><ol>' + ''.join(f"<li>{E(g['text'])}</li>" for g in gaps) + '</ol>'
             "<h2>How to check</h2><ol><li>In the bundle folder run <code>sha256sum -c SHA256SUMS</code>; then <code>sha256sum SHA256SUMS</code> prints the seal named below.</li>"
             "<li>Each printed record id begins the <code>record_id</code> of a row in the slice named in <code>data/slices.json</code>; the NPI is the field Prscrbr_NPI (Part D) or NPI (exclusion row).</li>"
             "<li>Names and dates are as the OIG list prints them; the list file's fingerprint is below.</li></ol>"
             f'<h2>Fingerprints</h2><p>Bundle seal <code>{seal}</code>. Key <code>{E(man["key_id"])} {E(man["key_version"])}</code>. Builder {man["builder_version"]} <code>{man["builder_sha256"][:12]}</code>. Slice list <code>{man["slice_list_sha256"][:12]}</code>. OIG list file (gz) <code>{man["oig_list_gz_sha256"][:12]}</code>.</p></div></body></html>')
    return ''.join(H)
out_rows = []
for r in rows:
    for h in r['held_in']:
        for x in r['exclusion_records']:
            out_rows.append([r['npi'], x['name'], x['excltype'], x['excldate'], x['state'], x['wvrstate'], h['state'], '+'.join(h['lanes']), ' '.join(h['part_d_record_ids']), ' '.join(h['exclusion_record_ids']), ' '.join(h['slices']), 'two states' if r['second_state'] else 'one state'])
out_rows.sort(key=lambda x: (x[6], x[0], x[3]))
os.makedirs(f'{ED}/render', exist_ok=True)
open(f'{ED}/render/public.html', 'w', encoding='utf-8').write(page())
csvp = f'{ED}/{name}-public.csv'
with open(csvp, 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh); w.writerow(['npi', 'name_as_oig_lists', 'exclusion_type', 'exclusion_date', 'state_on_exclusion_record', 'waiver_state_field', 'state_of_slice_where_held', 'lanes', 'part_d_record_ids', 'exclusion_record_ids', 'slices', 'states_named']); w.writerows(out_rows)
subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pdf_owner_join.js'), B, f'{ED}/render/public.html', f'{ED}/{name}-public.pdf', 'public edition'], check=True,
               env=dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip()))
print(json.dumps({'csv_lines': len(out_rows), 'csv_bytes': os.path.getsize(csvp)}))
