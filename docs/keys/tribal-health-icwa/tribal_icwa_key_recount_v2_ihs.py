#!/usr/bin/env python3
"""Independent recount of the IHS facility files for WA_TRIBAL_HEALTH_ICWA_KEY v0.2.

Run:  python3 -I tribal_icwa_key_recount_v2_ihs.py <ihs_inputs_dir> out.json

Reads the GeoJSON copy of IHS's facility layer and the 2023 Excel file through its raw XML (no spreadsheet library),
so it shares neither code nor file format with any builder. It carries no facility row for a site that any of the
three operator fields marks as tribal, and no contact name, e-mail or phone from any row.
"""
import collections
import hashlib
import json
import os
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

IN, OUT = sys.argv[1], sys.argv[2]
P = lambda n: os.path.join(IN, n)
sha = lambda n: hashlib.sha256(open(P(n), 'rb').read()).hexdigest()

# ---- the live layer (GeoJSON copy)
g = json.load(open(P('ITU_Health_Facilities_View_layer0_all.geojson'), encoding='utf-8'))
rows = [f['properties'] for f in g['features']]
ITU = {'I': 'IHS', 'T': 'Tribal', 'U': 'Urban', 'N': 'Non-IHS'}
GOV = {'IHS': 'IHS', 'Title 5 Tribal 638': 'Tribal', 'Title 1 Tribal': 'Tribal', 'Self-Governance': 'Tribal', 'Urban': 'Urban', 'Non-IHS': 'Non-IHS'}


def three(r):
    return (ITU.get(r['ITU_CODE']), (r['OPERATED_BY'] or '').strip() or None, GOV.get(r['LOCATION_TYPE']))


def agreed(r):
    a, b, c = three(r)
    return a if a == b == c else None


def shape(sel):
    by_agree = collections.Counter(agreed(r) for r in sel)
    return {'rows': len(sel), 'distinct_asufac': len({r['ASUFAC'] for r in sel}),
            'by_itu_code': dict(sorted(collections.Counter(r['ITU_CODE'] for r in sel).items())),
            'three_fields_agree': {k: by_agree.get(k, 0) for k in ('IHS', 'Tribal', 'Urban', 'Non-IHS')},
            'three_fields_disagree': by_agree.get(None, 0),
            'any_field_tribal': sum(1 for r in sel if 'Tribal' in three(r)),
            'hospitals_by_itu_code': dict(sorted(collections.Counter(r['ITU_CODE'] for r in sel if r['FHC_Facility_Type'] == 'Hospital').items()))}


st = lambda code: [r for r in rows if (r['STATE'] or '').strip() == code]
wa = st('WA')
listed = sorted(({'asufac': r['ASUFAC'], 'name_as_ihs_prints': r['FACILITY_NAME'].strip(), 'facility_type': r['FHC_Facility_Type'], 'city': r['CITY'].strip(),
                  'operator': agreed(r)} for r in wa if agreed(r) in ('IHS', 'Urban')), key=lambda x: x['asufac'])
info = json.load(open(P('arcgis_layer0_info.json'), encoding='utf-8'))
item = json.load(open(P('arcgis_experience_item.json'), encoding='utf-8'))
page = open(P('findhealthcaremap.html'), encoding='utf-8').read()
exp_id = re.search(r'experience\.arcgis\.com/experience/([0-9a-f]{32})', page).group(1)
cfg, wm = open(P('arcgis_experience_config.json'), encoding='utf-8').read(), open(P('arcgis_webmap_config.json'), encoding='utf-8').read()
item_ids = sorted(set(re.findall(r'"itemId":\s*"([0-9a-f]{32})"', cfg)))
rec_rows = list(__import__('csv').reader(open(P('RECEIPT.tsv'), encoding='utf-8-sig', newline=''), delimiter='\t'))
webmap_id = re.search(r'/items/([0-9a-f]{32})/data', next(r[1] for r in rec_rows if r and r[0] == 'arcgis_webmap_config.json')).group(1)
layer_urls = sorted(set(re.findall(r'https://services2\.arcgis\.com/([A-Za-z0-9]+)/arcgis/rest/services/([A-Za-z0-9_]+)/FeatureServer', wm)))
import datetime
edited = datetime.datetime.fromtimestamp(info['editingInfo']['dataLastEditDate'] / 1000, datetime.timezone.utc).strftime('%Y-%m-%d')

# ---- the 2023 Excel file, read as raw XML
z = zipfile.ZipFile(P('ihs_facilities.xlsx'))
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
shared = [''.join(t.text or '' for t in si.iter('{%s}t' % NS['m'])) for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', NS)]
sheet_name = ET.fromstring(z.read('xl/workbook.xml')).find('m:sheets', NS)[0].get('name')
col = lambda ref: re.match(r'[A-Z]+', ref).group(0)
table = {}
for row in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).iter('{%s}row' % NS['m']):
    cells = {}
    for c in row.findall('m:c', NS):
        v = c.find('m:v', NS)
        if v is None:
            continue
        cells[col(c.get('r'))] = shared[int(v.text)] if c.get('t') == 's' else v.text
    if cells:
        table[int(row.get('r'))] = cells
hdr = {k: v.strip() for k, v in table[3].items()}
H = {v: k for k, v in hdr.items()}
xr = [c for n, c in sorted(table.items()) if n > 3 and c.get(H['ASUFAC'])]
xwa = [c for c in xr if (c.get(H['STATE']) or '').strip() == 'WA']
xcount = lambda sel, name: dict(sorted(collections.Counter((c.get(H[name]) or '').strip() for c in sel).items()))
is_hosp = lambda c: 'hospital' in (c.get(H['FACILITY TYPE']) or '').lower()

out = {
    'inputs': {n: {'bytes': os.path.getsize(P(n)), 'sha256': sha(n)} for n in sorted(os.listdir(IN))},
    'values': {
        'T14_ihs_layer': dict(shape(rows), status_filter=info.get('viewDefinitionQuery'), data_last_edited=edited, layer_name=info['name'],
                              states_and_territories=len({r['STATE'] for r in rows}), rows_with_a_contact_name=sum(1 for r in rows if r.get('POC_NAME'))),
        'T15_ihs_wa': dict(shape(wa), ihs_area=sorted({r['IHS_AREA'] for r in wa}), oregon_rows=len(st('OR')), idaho_rows=len(st('ID')), listed_rows=listed),
        'T16_ihs_2023_file': {'sheet': sheet_name, 'title_cell': table[1][min(table[1])].strip(), 'rows': len(xr), 'distinct_asufac': len({c[H['ASUFAC']] for c in xr}),
                              'status': xcount(xr, 'STATUS'), 'by_itu_code': xcount(xr, 'ITU CODE'), 'wa_rows': len(xwa), 'wa_by_itu_code': xcount(xwa, 'ITU CODE'),
                              'hospitals_by_itu_code': xcount([c for c in xr if is_hosp(c)], 'ITU CODE'), 'wa_hospitals': sum(1 for c in xwa if is_hosp(c))},
        'T17_provenance': {'ihs_page_embeds_experience': exp_id, 'experience_owner': item['owner'], 'experience_title': item['title'], 'experience_org': item['orgId'],
                           'experience_access': item['access'], 'web_map_fetched': webmap_id, 'web_map_is_named_in_experience': webmap_id in item_ids, 'layer_named_in_web_map': [list(x) for x in layer_urls]},
    },
    'checks': {
        'layer_json_and_geojson_same_row_count': len(json.load(open(P('ITU_Health_Facilities_View_layer0_all.json'), encoding='utf-8'))['features']) == len(rows),
        'count_endpoint_equals_rows': json.load(open(P('arcgis_layer0_count.json')))['count'] == len(rows),
        'layer_org_equals_experience_org': all(org == item['orgId'] for org, _ in layer_urls) and bool(layer_urls),
        'page_experience_equals_item': exp_id == item['id'],
        'no_transfer_limit_flag': not g.get('exceededTransferLimit') and not g.get('properties', {}).get('exceededTransferLimit'),
        'listed_rows_have_distinct_asufac': len({x['asufac'] for x in listed}) == len(listed),
        'receipt_hashes_match': None,
    },
}
import csv
rec = list(csv.reader(open(P('RECEIPT.tsv'), encoding='utf-8-sig', newline=''), delimiter='\t'))
out['checks']['receipt_hashes_match'] = all(out['inputs'][r[0]]['sha256'] == r[8].lower() for r in rec[1:] if r)
out['values']['receipt_rows'] = len([r for r in rec[1:] if r])
json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, sort_keys=True, ensure_ascii=False)
print(json.dumps({'values': {k: v for k, v in out['values'].items()}, 'checks': out['checks']}, indent=1, ensure_ascii=False)[:6000])
