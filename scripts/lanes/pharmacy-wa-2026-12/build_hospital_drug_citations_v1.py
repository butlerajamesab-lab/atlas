#!/usr/bin/env python3
"""Pharmacy lane, hospital drug citations v1: every WA hospital citation in CMS's QCOR hospital CMS-2567 file
(2010 to 2026 YTD) under the drug provisions fixed in HOSPITAL_DRUG_CITATIONS_KEY_v0.1, with the inspectors' full
statement text.

Written after the key was committed (atlas 7776161), as step 7 of the pharmacy lane plan Alexander gave the go on
(card, 2026-12-18 19:49 UTC: "Go, hold every raw file").

How this differs from the key's recount, on purpose:
  - it reads the full QCOR xlsx with openpyxl (read-only), not the WA extract the recount reads;
  - it checks each citation against its provision a different way: the citation's own "CFR(s):" line must name the
    provision, and where that line carries no section number, its opening words must appear in the provision's
    eCFR section text (title 42 as of 2026-12-07);
  - it grades the CSV it wrote, read back from disk, against the key.
What it carries: facility, survey and citation fields as CMS prints them, the provision, and the statement text.
Patients are never named: CMS's statements use the report's own labels. A statement that trips the nursing-home
release's name screen is held (row kept and counted, text blank). No rank, score, ratio or verdict word.
Usage: python3 -I build_hospital_drug_citations_v1.py <key_v0.1> <Hospital_2567s_2010_to_2026YTD.xlsx> <ecfr_dir> <out_dir>
"""
import collections, csv, datetime, hashlib, json, os, re, shutil, sys
import xml.etree.ElementTree as ET

import openpyxl

KEY, XLSX, ECFR, OUT = sys.argv[1:5]
K = json.load(open(KEY, encoding='utf-8'))
E = K['expected']
PROV = K['definitions']['drug_provisions']
TAG2P = {t: p for p, v in PROV.items() for t in v['tags']}
CONTEXT = ['C0202', 'C0884']
HELD = 'held: possible personal name in the text (screen hit), not published'
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')  # the nursing-home release's screen, unchanged
COLS = ['ccn', 'facility_name', 'hospital_subtype', 'city', 'survey_event_id', 'survey_date', 'survey_type',
        'deficiency_tag', 'cms_deficiency_description', 'deficiency_tag_type', 'provision', 'statement_text', 'status']
PARTS = [f'Statement of Deficiency Text (Part {k})' for k in range(1, 5)]
os.makedirs(OUT, exist_ok=True)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def cell(v):
    if v is None:
        return ''
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    return str(v)


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()


# 0. inputs match the key's fingerprints
want = K['inputs']
if sha(XLSX) != want['qcor_xlsx'].split('sha256 ')[1].split()[0]:
    raise SystemExit('xlsx fingerprint differs from the key')
ecfr_text = {}
for sec in ('482.23', '482.25', '485.618', '485.635'):
    p = os.path.join(ECFR, f'{sec}.xml')
    if sha(p) != want['regulation_text'][f'42 CFR {sec}'].split('sha256 ')[1]:
        raise SystemExit(f'{sec}.xml fingerprint differs from the key')
    ecfr_text[sec] = norm(' '.join(ET.parse(p).getroot().itertext()))

# 1. read the xlsx, keep WA (CCN starts 50)
wb = openpyxl.load_workbook(XLSX, read_only=True)
ws = wb[wb.sheetnames[0]]
it = ws.iter_rows(values_only=True)
head = [cell(h) for h in next(it)]
I = {h: i for i, h in enumerate(head)}
wa = []
for row in it:
    r = [cell(v) for v in row] + [''] * max(0, len(head) - len(row))
    if r[I['CCN']].startswith('50'):
        wa.append(r)
wb.close()
g = lambda r, c: r[I[c]]
text = lambda r: ''.join(g(r, c) for c in PARTS)

# 2. select the drug provisions; check each citation against its provision (CFR line, else eCFR wording)
sel = [r for r in wa if g(r, 'Deficiency Tag') in TAG2P]
mismatch = []
for r in sel:
    prov = TAG2P[g(r, 'Deficiency Tag')].replace('42 CFR ', '')
    m = re.search(r'CFR\(s\):\s*([^\n]*)', g(r, PARTS[0]))
    line = (m.group(1) if m else '').replace('§', '').strip()
    if re.match(r'\d{3}\.\d+', line):
        ok = line.replace(' ', '').startswith(prov)
    else:
        words = norm(line)[:40] if line else norm(g(r, PARTS[0]))[:40]
        ok = bool(words) and words in ecfr_text[prov.split('(')[0]]
    if not ok:
        mismatch.append([g(r, 'CCN'), g(r, 'Survey Date'), g(r, 'Deficiency Tag')])

# 3. rows, name screen, sort, write
out = []
for r in sel:
    t = text(r)
    held = bool(HON.search(t))
    out.append([g(r, 'CCN'), g(r, 'Facility Name'), g(r, 'Hospital Subtype'), g(r, 'City'), g(r, 'Survey Event ID'),
                g(r, 'Survey Date'), g(r, 'Survey Type'), g(r, 'Deficiency Tag'), g(r, 'Deficiency Description'),
                g(r, 'Deficiency Tag Type'), TAG2P[g(r, 'Deficiency Tag')], '' if held else t, HELD if held else 'published'])
out.sort(key=lambda x: (x[0], x[5], x[4], x[7]))
CSV = os.path.join(OUT, 'wa-hospital-drug-citations.csv')
with open(CSV, 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(COLS)
    w.writerows(out)

# 4. grade the file as written, read back from disk
csv.field_size_limit(1 << 30)
with open(CSV, newline='', encoding='utf-8') as fh:
    rd = csv.reader(fh)
    hdr = next(rd)
    back = [dict(zip(hdr, x)) for x in rd]
src = {(g(r, 'CCN'), g(r, 'Survey Event ID'), g(r, 'Deficiency Tag')): text(r) for r in sel}
key3 = lambda b: (b['ccn'], b['survey_event_id'], b['deficiency_tag'])
count = lambda f: dict(sorted(collections.Counter(f(b) for b in back).items()))
psych = [b for b in back if b['ccn'].startswith('504')]
measured = {
    'H01_wa_rows_in_file': len(wa),
    'H02_citations_hospitals_survey_events': [len(back), len({b['ccn'] for b in back}),
                                              len({(b['ccn'], b['survey_event_id']) for b in back})],
    'H03_first_and_last_survey_date': [min(b['survey_date'] for b in back), max(b['survey_date'] for b in back)],
    'H04_duplicate_ccn_event_tag': sum(1 for v in collections.Counter(key3(b) for b in back).values() if v > 1),
    'H05_by_provision': {p: sum(1 for b in back if b['provision'] == p) for p in PROV},
    'H06_by_tag': count(lambda b: b['deficiency_tag']),
    'H07_by_tag_type': count(lambda b: b['deficiency_tag_type']),
    'H08_by_subtype': count(lambda b: b['hospital_subtype']),
    'H09_by_year': count(lambda b: b['survey_date'][:4]),
    'H10_by_survey_type': count(lambda b: b['survey_type']),
    'H11_psychiatric_ccns_504': {'citations': len(psych), 'hospitals': len({b['ccn'] for b in psych})},
    'H12_by_ccn': count(lambda b: b['ccn']),
    'H13_text_chars_and_empty_rows': [sum(len(src[key3(b)]) for b in back), sum(1 for b in back if not src[key3(b)].strip())],
    'H14_spot_rows_text_sha256': {k: hashlib.sha256(next(b['statement_text'] for b in back if '|'.join(key3(b)) == k).encode('utf-8')).hexdigest()
                                  for k in E['H14_spot_rows_text_sha256']},
    'H15_name_screen_rows_held': sorted([b['ccn'], b['survey_event_id'], b['deficiency_tag']] for b in back if b['status'] == HELD),
    'H16_quote_check_mismatches': mismatch,
    'H17_context_not_in_set': {t: sum(1 for r in wa if g(r, 'Deficiency Tag') == t) for t in CONTEXT},
}
grade = {k: measured[k] == E[k] for k in E}
FLAG = re.compile(r'outlier|abnormal|excessive|worst|\btop\b|bad.actor|suspicious|risk|rank|score|percentile|ratio', re.I)
held = [b for b in back if b['status'] == HELD]
traps = {
    'every tag in the set; provision matches the tag': all(b['deficiency_tag'] in TAG2P and b['provision'] == TAG2P[b['deficiency_tag']] for b in back),
    'every CCN starts 50 (WA)': all(b['ccn'].startswith('50') for b in back),
    'no C0202, C0884 or C0278 row': not any(b['deficiency_tag'] in ('C0202', 'C0884', 'C0278') for b in back),
    'statement text equals CMS Parts 1-4 byte for byte, held rows blank': all(b['statement_text'] == src[key3(b)] for b in back if b['status'] == 'published')
                                                                          and all(b['statement_text'] == '' for b in held)
                                                                          and {b['status'] for b in back} <= {'published', HELD},
    'no patient column; no column beyond the definition': hdr == COLS and not any(re.search(r'patient|resident|bene', c, re.I) for c in hdr),
    'no rank, score, ratio column; no flag or verdict word in a column name': not any(FLAG.search(c) for c in hdr),
    'rows sorted as defined': [(b['ccn'], b['survey_date'], b['survey_event_id'], b['deficiency_tag']) for b in back]
                              == sorted((b['ccn'], b['survey_date'], b['survey_event_id'], b['deficiency_tag']) for b in back),
}
result = {'key': os.path.basename(KEY), 'key_version': K['key_version'], 'graded': grade,
          'passed': sum(grade.values()), 'of': len(grade), 'traps_checked': traps, 'measured': measured,
          'inputs_sha256': {os.path.basename(XLSX): sha(XLSX),
                            **{f: sha(os.path.join(ECFR, f)) for f in sorted(os.listdir(ECFR))}}}
json.dump(result, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1, sort_keys=True, ensure_ascii=False)

# 5. tools and reference
os.makedirs(os.path.join(OUT, 'tools'), exist_ok=True)
for p in (os.path.abspath(__file__), os.path.join(os.path.dirname(KEY), 'hospital_drug_citations_recount_v1.py')):
    shutil.copyfile(p, os.path.join(OUT, 'tools', os.path.basename(p)))
os.makedirs(os.path.join(OUT, 'reference'), exist_ok=True)
shutil.copyfile(KEY, os.path.join(OUT, 'reference', os.path.basename(KEY)))
for f in sorted(os.listdir(ECFR)):
    shutil.copyfile(os.path.join(ECFR, f), os.path.join(OUT, 'reference', f'ecfr-title-42-2026-12-07-{f}'))
print(json.dumps({k: result[k] for k in ('passed', 'of', 'graded', 'traps_checked')}, indent=1, sort_keys=True))
if result['passed'] != result['of'] or not all(traps.values()):
    raise SystemExit('key or trap check failed')
