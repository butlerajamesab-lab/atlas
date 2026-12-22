"""Writes README.md for a rendered national owner join edition. Usage: python3 -I write_readme_us_owner_join.py <edition_dir>"""
import hashlib, json, os, sys
ED = sys.argv[1].rstrip('/'); name = os.path.basename(ED); B = ED + '/bundle'
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
seal = sha(B + '/SHA256SUMS'); T = json.load(open(B + '/data/totals.json')); m = json.load(open(B + '/manifest.json'))
files = sorted(f for f in os.listdir(ED) if f.endswith(('.pdf', '.csv', '.zip')))
k = T['ids_in_two_or_more_states_by_kind']
L = [f'# {name}', '', 'National owner join: the official IDs that sit on government records of two or more states, across elder care, mental health, housing and pharmacy, each marked person, company or unknown from the source file itself. It is a draft and names no one as having done wrong.', '',
     f"- {T['rows']:,} party rows from {T['slices']} sealed slices in {T['jurisdictions']} jurisdictions; {T['ids_in_two_or_more_states']:,} official IDs are held in two or more states ({k.get('individual', 0):,} persons, {k.get('organization', 0):,} companies, {k.get('unknown', 0):,} HUD participants the file does not classify), {T['member_rows_of_cross_state_ids']:,} member rows.",
     '- Every link is an official ID link (Prism link key V01, public). There is no admin edition: a shared name across states is the admin kind and is not built in this version.',
     '- The spreadsheet is zipped because it is over 20 MB; it holds one line per member row.', '', '## How to check', '', '```', 'cd bundle && sha256sum -c SHA256SUMS', 'sha256sum SHA256SUMS', '```', '',
     f'The second command prints the seal: `{seal}`.', '', '## Files (sha256)', '']
L += [f'- `{f}` `{sha(f"{ED}/{f}")}`' for f in files]
L += ['', f"Key {m['key_id']} {m['key_version']}; builder {m['builder_version']} `{m['builder_sha256'][:12]}`; field list `{m['field_list_sha256'][:12]}`; slice list `{m['slice_list_sha256'][:12]}`.", '']
open(f'{ED}/README.md', 'w', encoding='utf-8').write('\n'.join(L))
