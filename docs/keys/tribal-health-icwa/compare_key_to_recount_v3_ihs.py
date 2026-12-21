#!/usr/bin/env python3
"""Compare the IHS items of WA_TRIBAL_HEALTH_ICWA_KEY v0.3 (T14-T17) with the independent recount, item by item.

Run:  python3 -I compare_key_to_recount_v3_ihs.py <key_v0.3.json> <recount_v3_ihs_output.json>
Exits 1 if any item differs. The v0.1 items are compared by compare_key_to_recount_v1.py, which reads either key.
"""
import json
import sys

K = json.load(open(sys.argv[1], encoding='utf-8'))['expected_totals']
R = json.load(open(sys.argv[2], encoding='utf-8'))
V, C = R['values'], R['checks']
rows = []


def eq(item, key_val, recount_val):
    rows.append((item, key_val == recount_val, key_val, recount_val))


k, v = K['T14_ihs_layer'], V['T14_ihs_layer']
for f in ('rows', 'distinct_asufac', 'states_and_territories', 'by_itu_code', 'three_fields_agree', 'three_fields_disagree', 'any_field_tribal', 'hospitals_by_itu_code',
          'rows_with_a_contact_name', 'status_filter', 'data_last_edited'):
    eq(f'T14 {f}', k[f], v[f])
k, v = K['T15_ihs_wa'], V['T15_ihs_wa']
for f in ('rows', 'distinct_asufac', 'ihs_area', 'by_itu_code', 'three_fields_agree', 'three_fields_disagree', 'any_field_tribal', 'oregon_rows', 'idaho_rows', 'run_by', 'field_fill',
          'rows_where_fields_disagree', 'urban_indian_organizations', 'urban_rows', 'rows_fingerprint_sha256'):
    eq(f'T15 {f}', k[f], v[f])
for f in ('rows_with_a_contact_name', 'distinct_contact_names', 'rows_with_a_value_in_the_email_field', 'email_field_values_that_are_not_an_email_address'):
    eq(f'T15 contact {f}', k['contact'][f], v['contact'][f])
eq('T15 listed rows: how many', len(k['listed_rows']), len(v['listed_rows']))
rec_by_row = {x['objectid']: x for x in v['listed_rows']}
for x in k['listed_rows']:
    eq(f"T15 row {x['asufac']} / {x['objectid']}", x, rec_by_row.get(x['objectid']))
eq('T15 hospitals', k['hospitals'], sum(v['hospitals_by_itu_code'].values()))
eq('T15 listed rows are 68 distinct row numbers, all Washington and active', True, C['listed_rows_have_distinct_row_numbers'] and C['every_listed_row_is_washington_and_active'] and len(v['listed_rows']) == 68)
k, v = K['T16_ihs_2023_file'], V['T16_ihs_2023_file']
for f in ('sheet', 'title_cell', 'rows', 'distinct_asufac', 'status', 'by_itu_code', 'wa_rows', 'wa_by_itu_code', 'hospitals_by_itu_code', 'wa_hospitals'):
    eq(f'T16 {f}', k[f], v[f])
k, v = K['T17_provenance'], V['T17_provenance']
for f in ('ihs_page_embeds_experience', 'experience_owner', 'experience_title', 'experience_org', 'experience_access', 'web_map_fetched', 'web_map_is_named_in_experience', 'layer_named_in_web_map'):
    eq(f'T17 {f}', k[f], v[f])
eq('T17 receipt rows', k['receipt_rows'], V['receipt_rows'])
for c in ('page_experience_equals_item', 'layer_org_equals_experience_org', 'count_endpoint_equals_rows', 'layer_json_and_geojson_same_row_count', 'no_transfer_limit_flag', 'receipt_hashes_match'):
    eq(f'T17 check {c}', True, C[c])

bad = [r for r in rows if not r[1]]
for item, ok, a, b in rows:
    print(('MATCH ' if ok else 'DIFF  ') + item + ('' if ok else f'\n      key {a!r}\n      recount {b!r}'))
print(f'{len(rows) - len(bad)} of {len(rows)} items match')
sys.exit(1 if bad else 0)
