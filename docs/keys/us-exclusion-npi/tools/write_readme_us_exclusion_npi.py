"""Writes README.md for a rendered cross-state exclusions edition. Usage: python3 -I write_readme_us_exclusion_npi.py <edition_dir>"""
import hashlib, json, os, sys
ED = sys.argv[1].rstrip('/'); name = os.path.basename(ED); B = ED + '/bundle'
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
seal = sha(B + '/SHA256SUMS'); T = json.load(open(B + '/data/totals.json')); m = json.load(open(B + '/manifest.json'))
files = sorted(f for f in os.listdir(ED) if f.endswith(('.pdf', '.csv', '.zip')))
L = [f'# {name}', '', 'The OIG exclusion list matched by NPI against every NPI held in every mental health and pharmacy slice at once, one row per NPI, with the two states (the state on OIG\'s exclusion record and the state of the slice where the NPI is held) side by side. It is a draft and names no one as having done wrong.', '',
     f"- {T['npis_matched']} of {T['list_npis_not_reinstated']:,} not-reinstated NPIs on the list are held in a slice ({T['prescriber_npis_nationally']:,} distinct Part D 2024 prescriber NPIs read); {T['npis_second_state']} of {T['npis_matched']} name two states, {T['npis_matched'] - T['npis_second_state']} name one.",
     '- Public only: every row rests on two official records joined by the NPI. A name is shown and never used to match. Pairings with NPPES are not in this version.', '',
     '## How to check', '', '```', 'cd bundle && sha256sum -c SHA256SUMS', 'sha256sum SHA256SUMS', '```', '', f'The second command prints the seal: `{seal}`.', '', '## Files (sha256)', '']
L += [f'- `{f}` `{sha(f"{ED}/{f}")}`' for f in files]
L += ['', f"Key {m['key_id']} {m['key_version']}; builder {m['builder_version']} `{m['builder_sha256'][:12]}`; slice list `{m['slice_list_sha256'][:12]}`; OIG list (gz) `{m['oig_list_gz_sha256'][:12]}`.", '']
open(f'{ED}/README.md', 'w', encoding='utf-8').write('\n'.join(L))
