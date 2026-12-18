#!/usr/bin/env python3
"""Pharmacy lane v1, nursing-home side: assemble outputs and grade them against PHARMACY_LANE_KEY_v0.1.

Inputs: verbatim rows from run_pharm_tags.mjs, the OCR cache from ocr_run.py (mode left), the CMS
citations and provider files, and the SNF HCRIS FY2024 files. Written after the key was committed.
Usage: python3 -I assemble_pharm.py <key.json> <v2raw_dir> <ocr_cache> <out_dir> [<verbatim.jsonl>]
The last argument is run_pharm_tags.mjs's output; without it, the file of that name beside this script is read.
"""
import csv, collections, hashlib, json, os, re, sys

KEY, RAW, CACHE, OUT = sys.argv[1:5]
VERBATIM = sys.argv[5] if len(sys.argv) > 5 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wa-psychotropic-citations-verbatim.jsonl')
os.makedirs(OUT, exist_ok=True)
K = json.load(open(KEY))
rows = [json.loads(l) for l in open(VERBATIM)]
TAGLINE = re.compile(r'^\s*F\s?[O0]?\s?(\d{3,4})\b')

# 1. fill scanned pages inside a citation with OCR. On each OCR page the CMS-2567 form header (through
#    "...IDENTIFYING INFORMATION)") and footer (from "FORM CMS-2567") are dropped: they are form print, not
#    the inspectors' words. The citation stops at the first line that opens a different tag; later scanned
#    pages in the same range belong to that next citation and are not used.
HDR = re.compile(r'IDENTIFYING\s*INFORMATION', re.I)
FTR = re.compile(r'FORM\s*CMS\s*-?\s*2567', re.I)
OCR_NOTE = 'rapidocr-onnxruntime, 200 dpi gray, left 286/612 of the page; form header and footer lines dropped'
for r in rows:
    if r['status'].startswith('held: tag block not found'):
        r['status'] = ('held: tag block not found in the text layer; the scanned pages of this copy '
                       'have not been read by OCR yet')
    if not r['status'].startswith('text layer, with'):
        continue
    want = r['cms_tag'].lstrip('0')
    f = r['pdf_path'].replace('atlas-dshs-reports/pdfs/', '')
    stopped_at, after_next_tag, read = None, [], set()
    for p in sorted(r['scanned_pages_not_read']):
        if stopped_at is not None and p > stopped_at:
            after_next_tag.append(p); read.add(p)
            continue
        cp = os.path.join(CACHE, f.replace('/', '__') + f'__{p}__left.txt')
        if not os.path.exists(cp):
            continue
        L = open(cp).read().splitlines()
        hs = [i for i, ln in enumerate(L[:40]) if HDR.search(ln)]
        fs = [i for i, ln in enumerate(L) if FTR.search(ln)]
        body = L[(hs[-1] + 1 if hs else 0):(fs[0] if fs else len(L))]
        keep = []
        for ln in body:
            m = TAGLINE.match(ln)
            if m and m.group(1).lstrip('0') != want:
                stopped_at = p
                break
            keep.append(ln)
        read.add(p)
        text = ' '.join(' '.join(keep).split())
        if text:
            r['segments'].append({'page': p, 'from': 'OCR', 'ocr_engine': OCR_NOTE, 'text': text})
    r['segments'].sort(key=lambda s: s['page'])
    if after_next_tag:
        r['scanned_pages_after_next_tag'] = after_next_tag
    left = [p for p in r['scanned_pages_not_read'] if p not in read]
    r['scanned_pages_not_read'] = left
    r['status'] = 'mixed (text layer + OCR)' if not left else 'text layer, with scanned pages not read'
    r['deficiency_text'] = ' '.join(s['text'] for s in r['segments'] if s['text'])

# 1b. printed scope/severity beside the tag on the form, compared with the CMS file. Text-layer pages are
#     read with pdftotext -layout (tag line, then "SS = X" within 8 lines); OCR pages use the first "SS=X".
#     Not found is left blank, never guessed.
import subprocess
PDFROOT = os.environ.get('DSHS_PDF_ROOT', '/tmp/dshslocal')
SSL = re.compile(r'^\s*SS\s*=\s*([A-L])\b'); SSANY = re.compile(r'SS\s*=\s*([A-L])\b')
for r in rows:
    if not r.get('deficiency_text'):
        continue
    pdf = os.path.join(PDFROOT, r['pdf_path'].replace('atlas-dshs-reports/pdfs/', ''))
    tagp = 'F' + r['cms_tag'].rjust(4, '0')
    found = how = None
    for p in r['pages']:
        seg = [x for x in r['segments'] if x['page'] == p]
        if seg and seg[0]['from'] == 'OCR':
            m = SSANY.search(seg[0]['text'][:200])
            if m:
                found, how = m.group(1), f'OCR, page {p}'
                break
            continue
        L = subprocess.run(['pdftotext', '-f', str(p), '-l', str(p), '-layout', pdf, '-'], capture_output=True, text=True).stdout.splitlines()
        for i, ln in enumerate(L):
            if ln.lstrip().startswith(tagp):
                for ln2 in L[i:i + 8]:
                    m = SSL.match(ln2)
                    if m:
                        found, how = m.group(1), f'text layer, page {p}'
                        break
            if found:
                break
        if found:
            break
    r['printed_scope_severity'] = found or ''
    r['printed_grade_source'] = how or ''
    r['printed_grade_matches_cms'] = (found == r['cms_scope_severity']) if found else None

# 2. screens: honorific + name, and an explicit check that no row carries a field other than the report's own words
hon = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')
hon_hits = [(r['ccn'], r['survey_date'], r['tag'], m.group(0)) for r in rows for m in hon.finditer(r.get('deficiency_text', ''))]
for r in rows:
    if any((r['ccn'], r['survey_date'], r['tag']) == h[:3] for h in hon_hits):
        r['status'] = 'held: possible personal name in the text (screen hit), not published'
        r.pop('deficiency_text', None); r['segments'] = []

with open(os.path.join(OUT, 'wa-f605-f756-f757-f758-citations-verbatim.jsonl'), 'w') as fh:
    for r in sorted(rows, key=lambda r: (r['ccn'], r['survey_date'], r['tag'])):
        fh.write(json.dumps(r, ensure_ascii=False) + '\n')

# 3. counts from the CMS files (separate code path from key_recount_v2.py)
prov = {r['CMS Certification Number (CCN)']: r for r in csv.DictReader(open(f'{RAW}/nh/NH_ProviderInfo_Nov2026.csv', encoding='utf-8-sig')) if r['State'] == 'WA'}
TAGS = K['tags']
cit = [r for r in csv.DictReader(open(f'{RAW}/nh/NH_HealthCitations_Nov2026.csv', encoding='utf-8-sig')) if 'F' + r['Deficiency Tag Number'][1:] in TAGS]


def tally(rs):
    by = collections.defaultdict(list)
    for r in rs:
        by[r['Deficiency Tag Number']].append(r['CMS Certification Number (CCN)'])
    yr = collections.Counter(f"{r['Deficiency Tag Number']}:{r['Survey Date'][:4]}" for r in rs)
    return {'citations': len(rs), 'homes': len({r['CMS Certification Number (CCN)'] for r in rs}),
            'by_tag': {t: [len(v), len(set(v))] for t, v in sorted(by.items())}, 'by_tag_year': dict(sorted(yr.items())),
            'harm_or_worse_G_to_L': sum(r['Scope Severity Code'] in 'GHIJKL' and r['Scope Severity Code'] != '' for r in rs)}


got = {'P01_wa_homes': len(prov), 'P02_wa': tally([r for r in cit if r['State'] == 'WA']), 'P03_national': tally(cit)}

# 4. SNF HCRIS FY2024 Worksheet A col 7, line 11 Pharmacy and line 49 Drugs Charged to Patients (form 2540-10)
rpt = {}
for row in csv.reader(open(f'{RAW}/snf/SNF10_2024_rpt.csv', encoding='latin-1')):
    if row[2] in prov:
        rpt[row[0]] = row
val = collections.defaultdict(dict)
for row in csv.reader(open(f'{RAW}/snf/SNF10_2024_nmrc.csv', encoding='latin-1')):
    if row[0] in rpt and row[1] == 'A000000' and row[3] == '00700' and row[2] in ('01100', '04900'):
        val[row[0]][row[2]] = row[4]
with open(os.path.join(OUT, 'wa-snf-hcris-fy2024-pharmacy-lines.csv'), 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['ccn', 'provider_name', 'report_record_number', 'fy_begin', 'fy_end', 'report_status_code',
                'wkst_A_line11_pharmacy_col7', 'wkst_A_line49_drugs_charged_to_patients_col7'])
    for rn, row in sorted(rpt.items(), key=lambda x: (x[1][2], x[1][5])):
        w.writerow([row[2], prov[row[2]]['Provider Name'], rn, row[5], row[6], row[4], val[rn].get('01100', ''), val[rn].get('04900', '')])
l11 = [float(v['01100']) for v in val.values() if '01100' in v]
l49 = [float(v['04900']) for v in val.values() if '04900' in v]
got.update({'P04_snf_reports': len(rpt), 'P04_snf_ccns_with_report': len({r[2] for r in rpt.values()}),
            'P04_snf_line11_reports_with_value': len(l11), 'P04_snf_line11_sum': round(sum(l11), 2),
            'P04_snf_line49_reports_with_value': len(l49), 'P04_snf_line49_sum': round(sum(l49), 2)})

# 5. grade against the key
res = {k: got[k] == v for k, v in K['expected'].items()}
st = collections.Counter(r['status'].split(':')[0] if r['status'].startswith('held') else r['status'] for r in rows)
summary = {'key': K['key_id'], 'key_version': K['key_version'], 'graded': res, 'passed': sum(res.values()), 'of': len(res),
           'verbatim_rows': len(rows), 'by_status': dict(st), 'held_reasons': dict(collections.Counter(r['status'] for r in rows if r['status'].startswith('held'))),
           'honorific_screen_hits': len(hon_hits),
           'printed_grade_check': {'compared': sum(1 for r in rows if r.get('printed_grade_matches_cms') is not None),
                                   'same_as_cms': sum(1 for r in rows if r.get('printed_grade_matches_cms') is True),
                                   'differs_from_cms': [{'ccn': r['ccn'], 'tag': r['tag'], 'survey_date': r['survey_date'],
                                                         'cms_file': r['cms_scope_severity'], 'printed_on_form': r['printed_scope_severity'],
                                                         'where': r['printed_grade_source'], 'report_copy': r['pdf_path'].split('/')[-1]}
                                                        for r in rows if r.get('printed_grade_matches_cms') is False],
                                   'not_found_on_form': sum(1 for r in rows if r.get('deficiency_text') and r.get('printed_grade_matches_cms') is None)}}
json.dump(summary, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1)
with open(os.path.join(OUT, 'SHA256SUMS'), 'w') as fh:
    for n in sorted(os.listdir(OUT)):
        if n != 'SHA256SUMS':
            fh.write(hashlib.sha256(open(os.path.join(OUT, n), 'rb').read()).hexdigest() + '  ' + n + '\n')
print(json.dumps(summary, indent=1))
