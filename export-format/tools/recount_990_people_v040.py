#!/usr/bin/env python3
"""Recount for WA elder care key v0.40: the people each Form 990 names (Part VII Section A; Part IV on a 990-EZ).

Reads the IRS e-file XML first-hand (atlas-nonprofit-990/part-vii-v2/xml) with its own parser, compares every row with the Atlas lane's
CSV, and joins EINs to homes through the sealed v29 bundle. Shares no code with the Atlas lane's parse.py or with the bundle builder.
Usage: python3 -I recount_990_people_v040.py <out.json>
"""
import csv, collections, hashlib, json, os, sys
import xml.etree.ElementTree as ET
PF = '/mnt/project-files'
D = f'{PF}/atlas-nonprofit-990/part-vii-v2'
B = f'{PF}/export-format/bundles/wa-elder-care-cms-2026-11-v29/bundle/data'
NS = '{http://www.irs.gov/efile}'
def t(el, *path):
    for p in path:
        el = el.find(NS + p) if el is not None else None
    return (el.text or '').strip() if el is not None and el.text else ''
rows = []; returns = {}
for fn in sorted(os.listdir(f'{D}/xml')):
    raw = open(f'{D}/xml/{fn}', 'rb').read(); root = ET.fromstring(raw)
    h = root.find(NS + 'ReturnHeader'); ein = t(h, 'Filer', 'EIN'); form = t(h, 'ReturnTypeCd'); end = t(h, 'TaxPeriodEndDt')
    returns[ein] = {'file': fn, 'form': form, 'tax_period_end': end, 'xml_sha256': hashlib.sha256(raw).hexdigest(), 'filer_name': t(h, 'Filer', 'BusinessName', 'BusinessNameLine1Txt')}
    n = 0
    for g in root.iter(NS + ('Form990PartVIISectionAGrp' if form == '990' else 'OfficerDirectorTrusteeEmplGrp')):
        n += 1
        name = t(g, 'PersonNm') or ' '.join(x for x in (t(g, 'BusinessName', 'BusinessNameLine1Txt'), t(g, 'BusinessName', 'BusinessNameLine2Txt')) if x)
        if form == '990':
            d, e, f = t(g, 'ReportableCompFromOrgAmt'), t(g, 'ReportableCompFromRltdOrgAmt'), t(g, 'OtherCompensationAmt')
        else:
            d, e, f = t(g, 'CompensationAmt'), t(g, 'EmployeeBenefitProgramAmt'), t(g, 'ExpenseAccountOtherAllwncAmt')
        rows.append({'ein': ein, 'line': str(n), 'name': name, 'title': t(g, 'TitleTxt'), 'D': d or '0', 'E': e or '0', 'F': f or '0'})
    returns[ein]['people_rows'] = n
C = list(csv.DictReader(open(f'{D}/wa-nonprofit-990-officers-directors.csv', newline='', encoding='utf-8')))
num = lambda x: int(float(x or 0))
mine = collections.Counter((r['ein'], r['name'], r['title'], num(r['D']), num(r['E']), num(r['F'])) for r in rows)
theirs = collections.Counter((r['ein'], r['name_as_filed'], r['title_as_filed'], num(r['D_reportable_comp_org']), num(r['E_reportable_comp_related']), num(r['F_other_comp'])) for r in C)
out = {'xml_returns': len(returns), 'xml_people_rows': len(rows), 'csv_rows': len(C), 'csv_sha256': hashlib.sha256(open(f'{D}/wa-nonprofit-990-officers-directors.csv', 'rb').read()).hexdigest(),
       'rows_equal_name_title_pay': mine == theirs, 'only_in_xml': sorted(map(list, (mine - theirs)))[:10], 'only_in_csv': sorted(map(list, (theirs - mine)))[:10],
       'xml_sha_equal_csv': all(returns[r['ein']]['xml_sha256'] == r['xml_sha256'] for r in C), 'tax_period_equal_csv': all(returns[r['ein']]['tax_period_end'] == r['tax_period_end'] for r in C),
       'forms': dict(collections.Counter(v['form'] for v in returns.values())), 'rows_by_form': dict(collections.Counter(r['form'] for r in C)),
       'rows_with_no_name': sum(1 for r in C if not r['name_as_filed'].strip()), 'rows_with_any_pay': sum(1 for r in C if num(r['D_reportable_comp_org']) or num(r['E_reportable_comp_related']) or num(r['F_other_comp'])),
       'distinct_names_within_ein': len({(r['ein'], ' '.join(r['name_as_filed'].upper().split())) for r in C})}
# join to homes through the sealed v29 bundle
R = json.load(open(f'{B}/records.json'))
a9 = [r for r in R if r['stream'] == 'atlas_990']
ein_homes, ein_held = collections.defaultdict(set), collections.defaultdict(set)
for r in a9:
    f = r['fields']
    if f.get('held_off_wa_homes'): ein_held[f['ein']].add(f['held_off_wa_homes'])
    else: ein_homes[f['ein']] |= {c.strip()[:6] for c in f['wa_ccns'].replace(',', ';').split(';') if c.strip()}   # roster entity = first 6 characters (505453A is a unit of 505453)
pub = collections.defaultdict(set)
for r in R:
    if r['stream'] == 'name_address_link_match' and r['fields']['key_system'] == 'ein' and r['fields']['visibility'] == 'public': pub[r['fields']['key_value']].add(r['entity_id'])
eins = sorted(returns)
per = {}
for e in eins:
    n = sum(1 for r in C if r['ein'] == e)
    per[e] = {'filer': returns[e]['filer_name'], 'form': returns[e]['form'], 'tax_period_end': returns[e]['tax_period_end'], 'people_rows': n, 'in_bundle_as_atlas_990': any(r['fields']['ein'] == e for r in a9),
              'homes': sorted(ein_homes.get(e, ())), 'homes_public_by_name_and_address': sorted(pub.get(e, set()) & ein_homes.get(e, set())), 'held_off_wa_homes': sorted(ein_held.get(e, ()))}
out['per_ein'] = per
out['eins_in_bundle'] = sum(1 for e in eins if per[e]['in_bundle_as_atlas_990']); out['eins_held_off_wa_homes'] = sorted(e for e in eins if per[e]['held_off_wa_homes'] and not per[e]['homes'])
out['eins_with_a_wa_home'] = sum(1 for e in eins if per[e]['homes']); out['people_rows_at_eins_with_a_wa_home'] = sum(per[e]['people_rows'] for e in eins if per[e]['homes'])
out['people_rows_at_held_off_eins'] = sum(per[e]['people_rows'] for e in eins if not per[e]['homes'])
link = [(e, c) for e in eins for c in per[e]['homes']]
out['person_home_links'] = sum(per[e]['people_rows'] for e, c in link); out['person_home_links_public'] = sum(per[e]['people_rows'] for e, c in link if c in per[e]['homes_public_by_name_and_address'])
out['person_home_links_admin_name_only'] = out['person_home_links'] - out['person_home_links_public']
out['homes_reached'] = len({c for e, c in link}); out['homes_reached_public'] = len({c for e, c in link if c in per[e]['homes_public_by_name_and_address']})
out['eins_public_for_at_least_one_home'] = sum(1 for e in eins if per[e]['homes_public_by_name_and_address'])
# a person named by a 990 who is also a person CMS lists at the SAME home (name equal after uppercase/punctuation-to-space; same-home only)
gn = lambda s: ' '.join(''.join(ch if ch.isalnum() else ' ' for ch in (s or '').upper()).split())
cmsp = collections.defaultdict(set)
for r in R:
    if r['stream'] == 'cms_snf_owner_individuals':
        f = r['fields']; cmsp[r['entity_id']].add((gn(f.get('FIRST NAME - OWNER', '') + ' ' + f.get('LAST NAME - OWNER', '')), f['ASSOCIATE ID - OWNER']))
same = set()
for r in C:
    for c in per[r['ein']]['homes']:
        for nm, aid in cmsp.get(c, ()):
            toks = gn(r['name_as_filed']).split(); ct = nm.split()
            if len(ct) >= 2 and ct[0] in toks and ct[-1] in toks: same.add((r['ein'], r['line'], c, aid))
out['same_home_990_person_also_cms_listed_person'] = {'pairs': len(same), 'people_rows': len({(e, l) for e, l, c, a in same}), 'cms_person_ids': len({a for e, l, c, a in same}), 'homes': len({c for e, l, c, a in same}),
                                                       'rule': 'first and last name CMS lists both appear as words in the name the 990 files, at a home tied to that EIN; a lead by name, same home only'}
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'per_ein'}, indent=1))
for e in eins: print(e, per[e]['filer'][:34], per[e]['form'], per[e]['tax_period_end'], per[e]['people_rows'], 'homes', per[e]['homes'], 'public', per[e]['homes_public_by_name_and_address'], 'held', [h[:50] for h in per[e]['held_off_wa_homes']])
