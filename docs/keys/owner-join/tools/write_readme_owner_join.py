"""Writes README.md for a rendered owner join edition. Usage: python3 -I write_readme_owner_join.py <edition_dir>"""
import hashlib, json, os, sys
ED = sys.argv[1].rstrip('/'); name = os.path.basename(ED); B = ED + '/bundle'
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
seal = sha(B + '/SHA256SUMS'); T = json.load(open(B + '/data/totals.json')); m = json.load(open(B + '/manifest.json'))
files = sorted(f for f in os.listdir(ED) if f.endswith(('.pdf', '.csv')))
L = [f'# {name}', '', 'Washington owner join: the parties that government records list as owners, managers or operators, joined across elder care, mental health, housing and pharmacy. It is a draft and names no one as having done wrong.', '',
     f"- 110,074 party rows from four sealed Washington slices: {', '.join(s['folder'] for s in m['inputs'])}." if T['rows'] == 110074 else f"- {T['rows']} party rows.",
     f"- Public (official ID, public): {T['l1_links']} official IDs at two or more places; {T['l1_cross_lane']} connect lanes.",
     f"- Admin (name only): {T['name_groups_name_only_admin']} names shared across lanes with no official ID; same name, not shown to be the same person or entity.",
     f"- Name and address matches across lanes: {T['name_groups_public_v02'] + T['name_groups_public_v02b']}.", '',
     '## How to check', '', '```', 'cd bundle && sha256sum -c SHA256SUMS', 'sha256sum SHA256SUMS', '```', '',
     f'The second command prints the seal: `{seal}`.', '', '## Files (sha256)', '']
L += [f'- `{f}` `{sha(f"{ED}/{f}")}`' for f in files]
L += ['', f"Key {m['key_id']} {m['key_version']}; builder {m['builder_version']} `{m['builder_sha256'][:12]}`; field list `{m['field_list_sha256'][:12]}`.", '']
open(f'{ED}/README.md', 'w', encoding='utf-8').write('\n'.join(L))
