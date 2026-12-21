"""README (outside the seal) for one cross-section edition. Usage: python3 -I write_edition_readme.py <edition_dir> <grade.json>"""
import hashlib, json, os, sys
d = sys.argv[1]; g = json.load(open(sys.argv[2])); name = os.path.basename(d.rstrip('/'))
man = json.load(open(f'{d}/bundle/manifest.json')); t = json.load(open(f'{d}/bundle/data/totals.json'))
seal = hashlib.sha256(open(f'{d}/bundle/SHA256SUMS', 'rb').read()).hexdigest()
gr = g[name]; n = lambda v: f'{v:,}'
sup = man.get('supersedes'); cf = json.load(open(f'{d}/bundle/data/carry_forward.json')) if os.path.exists(f'{d}/bundle/data/carry_forward.json') else None
sup_line = (f"Supersedes `{sup['edition']}` (seal {sup['seal']}). Carried forward: {n(cf['kept_identical'])} of its {n(cf['previous_rows'])} rows identical; {n(cf['gone'])} no longer in any slice ({n(cf['gone_re_keyed_by_slice'])} re-keyed by the slice itself); {n(cf['added'])} new." if sup else 'First edition of this cross-section.')
pdf = {k: hashlib.sha256(open(f'{d}/{name}-{k}.pdf', 'rb').read()).hexdigest() for k in ('public', 'admin')}
txt = f"""# {man['title']}

Edition `{name}`, sealed. Seal (sha256 of bundle/SHA256SUMS): `{seal}`

What it is: one horizontal cross-section (spine) of the Luminari explorer, taken from every current sealed
slice that carries it ({n(t['slices_declaring'])} of the {n(t['slices_read'])} slices read). Rows are carried exactly as the slices sealed them.
The spine's rules belong to the Prism lane; nothing here redefines them.

- Rows: {n(t['rows'])} ({n(t['public_rows'])} public, {n(t['admin_rows'])} admin-only rows labeled shared detail, not identity)
- Same official ID in more than one lane: {n(t['cross_lane_ids'])}; in more than one jurisdiction: {n(t['cross_state_ids'])}
- Answer key: {man['answer_key']['id']} v{man['answer_key']['version']} (atlas docs/keys/cross-sections/, written and committed before the builder). Grade: {'every item passes' if gr['pass'] else 'FAILED'} ({sum(gr['checks'].values())}/{len(gr['checks'])} checks)
- Builder {man['builder']['version']} sha256 {man['builder']['sha256']}
- {sup_line}

Files:
- `{name}-public.pdf` (sha256 {pdf['public']}): public edition; admin rows shown as counts only
- `{name}-admin.pdf` (sha256 {pdf['admin']}): admin edition; lists every admin row
- `bundle/`: the sealed data (rows.jsonl.gz, cross_lane.json, cross_state.json, slices.json, populations.json, law.json, totals.json, readings.json, carry_forward.json, report/00-synopsis.md)

How to check: in `bundle/` run `sha256sum -c SHA256SUMS`, then `sha256sum SHA256SUMS` must print the seal above.
Each row names its slice folder and seal; the row object equals the row with the same spine_row_id in that slice's data/spine.json.
PDFs and this README sit outside the seal. Draft, not a notice.
"""
open(f'{d}/README.md', 'w').write(txt)
json.dump(gr, open(f'{d}/key-grade-result.json', 'w'), indent=1, sort_keys=True)
