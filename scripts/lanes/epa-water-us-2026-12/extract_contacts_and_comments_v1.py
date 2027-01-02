#!/usr/bin/env python3
"""Second cut of EPA's files: what extract_us_inputs_v1.py did not cut, and key v0.9 asks for.

Run: python3 -I extract_contacts_and_comments_v1.py <dir with EPA's CSV files> <national_csv_sha256.txt> <dir of the first cut> <key folder> <out_dir>

For each place, in <out_dir>/<PLACE>/: the contact columns of every water system in the first cut, the street address of every facility in the first cut, and every
complete sanitary survey (VISIT_REASON_CODE SNSV) at those systems that holds a comment, with CONTACTS_MANIFEST.json. Nothing is changed inside a field but two things:
the address at a permit for one home, and the name at each place the list of comment names gives, are replaced by a marker. Never reads the clock.
"""
import collections, csv, hashlib, json, os, sys

csv.field_size_limit(1 << 30)
SRC, SHAS, CUTS, KD, OUT = sys.argv[1:6]
NAME, ADDRESS = '[name left out]', '[address left out]'
HOMES, INSIDE = 'US_EPA_WATER_annex_home_permits_v0.9.tsv', 'US_EPA_WATER_annex_comment_names_left_out_v0.9.tsv'
FILES = {'SDWA_PUB_WATER_SYSTEMS.csv': ('PWSID', ['PWSID', 'EMAIL_ADDR', 'PHONE_NUMBER', 'PHONE_EXT_NUMBER', 'ALT_PHONE_NUMBER', 'FAX_NUMBER', 'ADDRESS_LINE1', 'ADDRESS_LINE2', 'CITY_NAME', 'STATE_CODE', 'ZIP_CODE', 'COUNTRY_CODE'], 'every water system in the first cut, its contact columns'),
         'ICIS_FACILITIES.csv': ('NPDES_ID', ['NPDES_ID', 'LOCATION_ADDRESS', 'SUPPLEMENTAL_ADDRESS_TEXT', 'ZIP'], f'every facility in the first cut, its address columns; at a permit for one home the address is replaced by {ADDRESS}'),
         'SDWA_SITE_VISITS.csv': ('PWSID', ['PWSID', 'VISIT_ID', 'VISIT_DATE', 'VISIT_COMMENTS'], f'VISIT_REASON_CODE SNSV with a comment, at a water system in the first cut; the name of a private person in a comment is replaced by {NAME}')}
pinned = dict(reversed(l.split()) for l in open(SHAS))
tsv = lambda f: list(csv.DictReader(open(os.path.join(KD, f), encoding='utf-8'), delimiter='\t'))
homes, inside = {r['permit'] for r in tsv(HOMES)}, collections.defaultdict(list)
for r in tsv(INSIDE):
    inside[(r['system'], r['visit'])].append((int(r['start']), int(r['end'])))


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for x in iter(lambda: fh.read(1 << 20), b''):
            h.update(x)
    return h.hexdigest()


def changed(name, r):
    """How many fields of a row get a marker."""
    k = 0
    if name == 'ICIS_FACILITIES.csv' and r['NPDES_ID'] in homes:
        for c in ('LOCATION_ADDRESS', 'SUPPLEMENTAL_ADDRESS_TEXT'):
            if r[c].strip():
                r[c] = ADDRESS; k += 1
    if name == 'SDWA_SITE_VISITS.csv':
        for a, b in sorted(inside.get((r['PWSID'], r['VISIT_ID']), ()), reverse=True):
            r['VISIT_COMMENTS'] = r['VISIT_COMMENTS'][:a] + NAME + r['VISIT_COMMENTS'][b:]; k += 1
    return k


places = sorted(p for p in os.listdir(CUTS) if os.path.exists(os.path.join(CUTS, p, 'EXTRACT_MANIFEST.json')) and p != 'US')
man = {p: {} for p in places}
for name, (key, cols, rule) in FILES.items():
    if sha(os.path.join(SRC, name)) != pinned[name]:
        raise SystemExit('not the pinned EPA file: ' + name)
    where = collections.defaultdict(list)
    for p in places:
        base = 'ICIS_FACILITIES' if key == 'NPDES_ID' else 'SDWA_PUB_WATER_SYSTEMS'
        for r in csv.DictReader(open(os.path.join(CUTS, p, f'{base}_{p}.csv'), newline='', encoding='utf-8')):
            where[r[key]].append(p)
    got, read, marks = collections.defaultdict(list), 0, collections.Counter()
    for r in csv.DictReader(open(os.path.join(SRC, name), newline='', encoding='utf-8', errors='replace')):
        read += 1
        if r[key] in where and (name != 'SDWA_SITE_VISITS.csv' or (r['VISIT_REASON_CODE'] == 'SNSV' and r['VISIT_COMMENTS'].strip())):
            k = changed(name, r)
            for p in where[r[key]]:
                got[p].append([r[c] for c in cols]); marks[p] += k
    for p in places:
        os.makedirs(os.path.join(OUT, p), exist_ok=True)
        fn = f"{name[:-4]}_{'COMMENTS' if 'VISITS' in name else 'ADDRESSES' if key == 'NPDES_ID' else 'CONTACTS'}_{p}.csv"
        with open(os.path.join(OUT, p, fn), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh, quoting=csv.QUOTE_ALL, lineterminator='\n'); w.writerow(cols); w.writerows(got[p])
        man[p][fn] = {'from': name, 'from_sha256': pinned[name], 'rule': rule, 'rows_read': read, 'rows_kept': len(got[p]), 'fields_or_names_replaced_by_a_marker': marks[p], 'sha256': sha(os.path.join(OUT, p, fn))}
    print(name, 'rows kept', sum(map(len, got.values())), 'markers', sum(marks.values()))
for p in places:
    with open(os.path.join(OUT, p, 'CONTACTS_MANIFEST.json'), 'w') as fh:
        fh.write(json.dumps({'place': p, 'made_by': 'extract_contacts_and_comments_v1.py', 'files': man[p], 'lists': {f: sha(os.path.join(KD, f)) for f in (HOMES, INSIDE)}}, indent=1, sort_keys=True) + '\n')
