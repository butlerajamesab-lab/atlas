#!/usr/bin/env python3
"""Second reading of BIA's own listing of designated ICWA agents, for answer key v0.5.

The key reads the layer's Esri JSON copy. This script reads the GeoJSON copy of the same layer and BIA's companion table,
with its own code, and shares nothing with the key maker.

Run:  python3 -I tribal_icwa_key_recount_v5_bia_agents.py <bia_download_dir> > recount_v5_bia_agents_output.json
<bia_download_dir> is the whole download (the 15 files of RECEIPT.tsv).
"""
import hashlib
import json
import os
import re
import sys
import time

D = sys.argv[1]
rd = lambda n: open(os.path.join(D, n), encoding='utf-8', errors='replace').read()
clean = lambda v: re.sub(r'\s+', ' ', v).strip() if isinstance(v, str) else ('' if v is None else str(v))

geo = json.loads(rd('agents_layer0_all.geojson'))
props = [f['properties'] for f in geo['features']]
table = [f['attributes'] for f in json.loads(rd('agents_table0_all.json'))['features']]
meta = json.loads(rd('agents_layer0_meta.json'))
SHOWN = ('Name', 'ICWA_Designated_Agent', 'ICWA_Contact_Title', 'ICWA_Phone_1', 'ICWA_Phone_2', 'ICWA_Fax', 'ICWA_Email_1', 'ICWA_Email_2',
         'ICWA_Street_1', 'ICWA_Street_2', 'ICWA_City', 'ICWA_State', 'ICWA_Zip_Code', 'Tribe_Affiliations')

in_wa = [p for p in props if clean(p.get('ICWA_State')) == 'WA']
in_wa.sort(key=lambda p: p['OBJECTID'])
rows = []
for p in in_wa:
    r = {'objectid': p['OBJECTID']}
    for f in SHOWN:
        r[f] = clean(p.get(f))
    rows.append(r)
canon = json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')

# BIA's companion table: the same listing published a second time. Its rows have their own row numbers, so a table row is found by its whole content.
tkey = lambda a: tuple(clean(a.get(f)) for f in SHOWN)
table_wa = sorted(tkey(a) for a in table if clean(a.get('ICWA_State')) == 'WA')
layer_wa = sorted(tuple(r[f] for f in SHOWN) for r in rows)

receipt = [ln.split('\t') for ln in rd('RECEIPT.tsv').splitlines()[1:]]
sha = lambda n: hashlib.sha256(open(os.path.join(D, n), 'rb').read()).hexdigest()
exp_item, layer_item = json.loads(rd('exp_item.json')), json.loads(rd('layer_item.json'))
app = re.search(r'experience\.arcgis\.com/experience/([0-9a-f]{32})', rd('bia_icwa_page.html')).group(1)
maps = sorted(set(re.findall(r'"itemId":"([0-9a-f]{32})"', rd('exp_data.json'))))
layer_urls = sorted(set(re.findall(r'services1\.arcgis\.com/([A-Za-z0-9]+)/arcgis/rest/services/(ICWA_Designated_Agents)/FeatureServer/0', rd('webmap_data.json'))))

out = {
    'values': {
        'rows': len(props),
        'northwest_region_rows': sum(1 for p in props if clean(p.get('Primary_Region')) == 'Northwest'),
        'washington_rows': len(rows),
        'data_last_edited': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime(meta['editingInfo']['dataLastEditDate'] // 1000)),
        'field_fill': {f: sum(1 for r in rows if r[f]) for f in SHOWN},
        'listed_rows': rows,
        'rows_fingerprint_sha256': hashlib.sha256(canon).hexdigest(),
        'bia_page_links_application': app,
        'application_title': exp_item['title'], 'application_owner': exp_item['owner'], 'application_access': exp_item['access'],
        'application_names_web_map': maps,
        'web_map_names_layer': [list(u) for u in layer_urls],
        'layer_owner': layer_item['owner'], 'layer_access': layer_item['access'],
        'receipt_rows': len(receipt),
    },
    'checks': {
        'state_full_says_washington_on_the_same_rows_only': sorted(p['OBJECTID'] for p in props if clean(p.get('State_Full')) == 'Washington') == [r['objectid'] for r in rows],
        'row_numbers_distinct': len({p['OBJECTID'] for p in props}) == len(props),
        'count_endpoint_equals_rows': json.loads(rd('agents_layer0_count.json'))['count'] == len(props),
        'json_and_geojson_same_row_count': len(json.loads(rd('agents_layer0_all.json'))['features']) == len(props),
        'companion_table_same_row_count': len(table) == len(props),
        'companion_table_holds_the_same_washington_rows_field_for_field': table_wa == layer_wa,
        'layer_org_equals_application_org': exp_item['orgId'] == layer_item['orgId'] == (layer_urls[0][0] if layer_urls else None),
        'receipt_hashes_match': all(c[2] == '200' and sha(c[0]) == c[4] for c in receipt),
    },
}
json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
print()
