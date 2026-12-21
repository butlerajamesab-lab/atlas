#!/usr/bin/env python3
"""Independent recount of the IHS facility files for WA_TRIBAL_HEALTH_ICWA_KEY v0.3.

Run:  python3 -I tribal_icwa_key_recount_v3_ihs.py <ihs_inputs_dir> out.json

Reads the GeoJSON copy of IHS's facility layer and the 2023 Excel file through its raw XML (no spreadsheet library),
so it shares neither code nor file format with any builder or with the script that wrote the key (that one reads the
Esri JSON copy). It lists every active Washington row as IHS prints it, with the contact IHS prints for the row, and
no row or contact from any other state.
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
FIELDS = ('ASUFAC FACILITY_NAME FACILITY_ALIAS FHC_Facility_Type SERVICE_TYPE PHYSICAL_STREET CITY ZIP COUNTY SERVICE_UNIT TRIBAL_ENTITY '
          'ITU_CODE OPERATED_BY LOCATION_TYPE PHONE FAX HOURS POC_NAME POC_EMAIL WEBSITE_URL').split()


def printed(v):
    """A value as IHS prints it: outer spaces and inner line breaks removed, nothing else touched."""
    return re.sub(r'\s+', ' ', v).strip() if isinstance(v, str) else ('' if v is None else str(v))


wa_sorted = sorted(wa, key=lambda r: (r['ASUFAC'], r['OBJECTID_1']))
listed = [{'objectid': r['OBJECTID_1'], 'asufac': r['ASUFAC'], 'name_as_ihs_prints': printed(r['FACILITY_NAME']), 'alias_as_ihs_prints': printed(r['FACILITY_ALIAS']),
           'facility_type': printed(r['FHC_Facility_Type']), 'city': printed(r['CITY']), 'itu_code': r['ITU_CODE'], 'operated_by': printed(r['OPERATED_BY']),
           'governance_type': r['LOCATION_TYPE'], 'run_by': agreed(r) or 'fields disagree', 'tribal_entity_as_ihs_prints': printed(r['TRIBAL_ENTITY']),
           'contact_name_as_ihs_prints': printed(r['POC_NAME']), 'contact_email_field_as_ihs_prints': printed(r['POC_EMAIL'])} for r in wa_sorted]
full_rows = [dict({f: printed(r[f]) for f in FIELDS}, OBJECTID_1=r['OBJECTID_1']) for r in wa_sorted]
fingerprint = hashlib.sha256(json.dumps(full_rows, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
emails = [x['contact_email_field_as_ihs_prints'] for x in listed if x['contact_email_field_as_ihs_prints']]
names = [x['contact_name_as_ihs_prints'] for x in listed if x['contact_name_as_ihs_prints']]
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
        'T15_ihs_wa': dict(shape(wa), ihs_area=sorted({r['IHS_AREA'] for r in wa}), oregon_rows=len(st('OR')), idaho_rows=len(st('ID')), listed_rows=listed, rows_fingerprint_sha256=fingerprint,
                           run_by=dict(sorted(collections.Counter(x['run_by'] for x in listed).items())),
                           field_fill={f: sum(1 for fr in full_rows if fr[f]) for f in FIELDS},
                           rows_where_fields_disagree=[{k: x[k] for k in ('objectid', 'asufac', 'itu_code', 'operated_by', 'governance_type')} for x in listed if x['run_by'] == 'fields disagree'],
                           contact={'rows_with_a_contact_name': len(names), 'distinct_contact_names': len(set(names)), 'rows_with_a_value_in_the_email_field': len(emails),
                                    'email_field_values_that_are_not_an_email_address': sum(1 for e in emails if '@' not in e)},
                           urban_indian_organizations=sorted({x['tribal_entity_as_ihs_prints'] for x in listed if x['run_by'] == 'Urban'}),
                           urban_rows=sum(1 for x in listed if x['run_by'] == 'Urban')),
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
        'listed_rows_have_distinct_row_numbers': len({x['objectid'] for x in listed}) == len(listed),
        'every_listed_row_is_washington_and_active': all((r['STATE'] or '').strip() == 'WA' and r['STATUS'] == 'Active' for r in wa_sorted),
        'receipt_hashes_match': None,
    },
}
import csv
rec = list(csv.reader(open(P('RECEIPT.tsv'), encoding='utf-8-sig', newline=''), delimiter='\t'))
out['checks']['receipt_hashes_match'] = all(out['inputs'][r[0]]['sha256'] == r[8].lower() for r in rec[1:] if r)
out['values']['receipt_rows'] = len([r for r in rec[1:] if r])
json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, sort_keys=True, ensure_ascii=False)
print(json.dumps({'checks': out['checks'], 'listed_rows': len(listed), 'rows_fingerprint_sha256': fingerprint}, indent=1, ensure_ascii=False))
