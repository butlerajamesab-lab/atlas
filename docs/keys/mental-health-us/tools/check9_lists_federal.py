# Per-slice owner-name screen for shared check 9 (private; never published).
# Same method as WA v6-v10: the screen minus the names found inside names the slice carries on purpose
# (Part D prescribers, CMS owner individuals). Usage: check9_lists.py <bundle_dir> <out_txt>
import json, sys
B, OUT = sys.argv[1], sys.argv[2]
recs = json.load(open(B + '/data/records.json'))
forms = set()
for r in recs:
    f = r['fields']
    if r['stream'] == 'partd_prescriber_2024':
        a, l = f.get('Prscrbr_First_Name', ''), f.get('Prscrbr_Last_Org_Name', '')
        forms.add((a + ' ' + l).lower()); forms.add((l + ' ' + a).lower())
    elif r['stream'] == 'cms_hospital_owner_individual':
        fi, mi, la = f.get('FIRST NAME - OWNER', ''), f.get('MIDDLE NAME - OWNER', ''), f.get('LAST NAME - OWNER', '')
        forms.add(' '.join((fi + ' ' + la).split()).lower()); forms.add(' '.join((fi + ' ' + mi + ' ' + la).split()).lower())
blob = '\n'.join(sorted(forms))
names = [l.strip() for l in open('/tmp/mh/private/blocked_names_v3.txt', encoding='utf-8') if l.strip() and not l.startswith('#')]
drop = {n for n in names if n.lower() in blob}
keep = [n for n in names if n not in drop]
hdr = ['# Owner-name screen for shared check 9 of one federal slice (private; never published).',
       f'# blocked_names_v3.txt minus the {len(drop)} names found inside names this slice carries on purpose (Part D prescribers; CMS owner individuals).']
open(OUT, 'w', encoding='utf-8').write('\n'.join(hdr + keep) + '\n')
print(json.dumps({'kept': len(keep), 'dropped': len(drop)}))
