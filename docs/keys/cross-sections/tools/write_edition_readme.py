"""README (outside the seal) for one cross-section edition. Usage: python3 -I write_edition_readme.py <edition_dir> <grade.json>"""
import glob, hashlib, json, os, sys
d = sys.argv[1]; g = json.load(open(sys.argv[2])); name = os.path.basename(d.rstrip('/'))
man = json.load(open(f'{d}/bundle/manifest.json')); t = json.load(open(f'{d}/bundle/data/totals.json'))
seal = hashlib.sha256(open(f'{d}/bundle/SHA256SUMS', 'rb').read()).hexdigest()
gr = g[name]; n = lambda v: f'{v:,}'
sup = man.get('supersedes'); cf = json.load(open(f'{d}/bundle/data/carry_forward.json')) if os.path.exists(f'{d}/bundle/data/carry_forward.json') else None
sup_line = (f"Supersedes `{sup['edition']}` (seal {sup['seal']}). Carried forward: {n(cf['kept_identical'])} of its {n(cf['previous_rows'])} rows identical; {n(cf['gone'])} no longer in any slice ({n(cf['gone_re_keyed_by_slice'])} re-keyed by the slice itself); {n(cf['added'])} new." if sup else 'First edition of this cross-section.')
pdf = {k: hashlib.sha256(open(f'{d}/{name}-{k}.pdf', 'rb').read()).hexdigest() for k in ('public', 'admin')}
nsp = f'{d}/bundle/data/name_index_summary.json'; ns = json.load(open(nsp)) if os.path.exists(nsp) else None
h = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
extra = sorted(glob.glob(f'{d}/{name}-names-*'))
vols = [p for p in extra if p.endswith('.pdf')]; sheets = [p for p in extra if not p.endswith('.pdf')]
if ns is None: names_line = ''
elif ns['party_rows']:
    names_line = (f"- Name index: {n(ns['party_rows'])} public rows name a party, each printed with the role and title in the source's own words. "
                  f"Section A {n(ns['section_A_ids'])} official IDs with a name; Section B {n(ns['section_B_rows'])} names printed in a facility's own record; Section C {n(ns['section_C_ids'])} official IDs whose rows list no name. "
                  + (f"Printed in {len(vols)} name volume{'' if len(vols) == 1 else 's'} beside the PDFs." if vols else 'Printed inside both PDFs.') + " No row's visibility is changed: admin rows are not in it.\n")
else:
    names_line = f"- Name index: no public row of this cross-section names a party ({n(ns['non_party_rows'])} public rows are keyed by the facility's own number with no name). This does not mean no one is involved.\n"
files_extra = ''.join(f"- `{os.path.basename(p)}` (sha256 {h(p)}): name index volume, public rows only\n" for p in vols) + \
              ''.join(f"- `{os.path.basename(p)}` (sha256 {h(p)}): the name index as a spreadsheet ({'adds the admin rows, each marked admin' if '-names-admin' in p else 'public rows only'}){'; unzip, then open the CSV' if p.endswith('.zip') else ''}\n" for p in sheets)
txt = f"""# {man['title']}

Edition `{name}`, sealed. Seal (sha256 of bundle/SHA256SUMS): `{seal}`

What it is: one horizontal cross-section (spine) of the Luminari explorer, taken from every current sealed
slice that carries it ({n(t['slices_declaring'])} of the {n(t['slices_read'])} slices read). Rows are carried exactly as the slices sealed them.
The spine's rules belong to the Prism lane; nothing here redefines them.

- Rows: {n(t['rows'])} ({n(t['public_rows'])} public, {n(t['admin_rows'])} admin-only rows labeled shared detail, not identity)
- Same official ID in more than one lane: {n(t['cross_lane_ids'])}; in more than one jurisdiction: {n(t['cross_state_ids'])}
{names_line}- Answer key: {man['answer_key']['id']} v{man['answer_key']['version']} (atlas docs/keys/cross-sections/, written and committed before the builder). Grade: {'every item passes' if gr['pass'] else 'FAILED'} ({sum(gr['checks'].values())}/{len(gr['checks'])} checks)
- Builder {man['builder']['version']} sha256 {man['builder']['sha256']}
- {sup_line}

Files:
- `{name}-public.pdf` (sha256 {pdf['public']}): public edition; admin rows shown as counts only
- `{name}-admin.pdf` (sha256 {pdf['admin']}): admin edition; lists every admin row
{files_extra}- `bundle/`: the sealed data (rows.jsonl.gz, name_index.jsonl.gz, name_index_summary.json, cross_lane.json, cross_state.json, slices.json, populations.json, law.json, totals.json, readings.json, carry_forward.json, report/00-synopsis.md)

How to check: in `bundle/` run `sha256sum -c SHA256SUMS`, then `sha256sum SHA256SUMS` must print the seal above.
Each row names its slice folder and seal; the row object equals the row with the same spine_row_id in that slice's data/spine.json.
Each name index line names its slice and spine_row_id; every printed role, title and value equals the field in that slice's data/records_spine.json.
PDFs, spreadsheets and this README sit outside the seal. Being named in the index is not a finding against anyone. Draft, not a notice.
"""
open(f'{d}/README.md', 'w').write(txt)
json.dump(gr, open(f'{d}/key-grade-result.json', 'w'), indent=1, sort_keys=True)
