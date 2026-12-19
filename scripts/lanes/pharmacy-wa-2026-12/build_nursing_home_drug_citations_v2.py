#!/usr/bin/env python3
"""Pharmacy lane, nursing-home side v2 (WA): the inspectors' words for every WA citation under F605, F755, F756,
F757, F758, F759, F760 and F761 in CMS's Nov 2026 citations file, graded against PHARMACY_LANE_KEY_v0.2.

Written after the key was committed (c26c41a, amended 4905125 before this file existed). Step 6 of the lane plan
Alexander gave the go on (card "Go, hold every raw file", 2026-12-18 19:49 UTC).

What it does
- Carries v1's 286 finished rows (90 text layer, 143 mixed, 53 no copy) as the identical bytes of their v1 lines.
- Takes run_pharm_tags.mjs's text-layer pass for the 82 v1 rows that waited on OCR and the 569 new-tag rows.
- Scanned pages inside a citation begun on a text page: v1's rule, unchanged (left-column OCR, header and footer
  dropped, stop at the first line that opens a different tag). Binding path (b) "continuation".
- Citations that start on scanned pages: finds the tag in the tag-column OCR (strip) of pages bound to the survey by
  (a) the DSHS header index or (c) the exact CMS tag set of a run of pages, then reads the words-column OCR (left)
  from that tag's line to the next tag.
- Holds, with a named reason, anything it cannot tie to the survey or read. Screens for personal names (v1's rule).
- Carries v1's SNF HCRIS FY2024 pharmacy-lines CSV byte-identical.
- Recounts the CMS figures with its own code and grades every expected value in the key.
Patients are never named or identified; residents appear only by the reports' own labels. The OCR engine's
per-line scores are never kept. No ranks, scores or rates.

Usage
  python3 -I build_nursing_home_drug_citations_v2.py plan  <args...> <left_jobs_out.json>
  python3 -I build_nursing_home_drug_citations_v2.py build <args...> <out_dir> [<replay_of_dir>]
  <args...> = <key.json> <cms_nh_dir> <coverage.csv> <header_index.jsonl> <v1_dir> <textlayer_v2.jsonl>
              <strip_cache> <left_cache> <pdf_root>
"""
import collections, csv, hashlib, json, os, re, shutil, subprocess, sys

MODE = sys.argv[1]
KEY, CMS, COV, HDR, V1, TEXTL, STRIP, LEFT, PDFROOT = sys.argv[2:11]
DEST = sys.argv[11]
REPLAY_OF = sys.argv[12] if len(sys.argv) > 12 else None
K = json.load(open(KEY))
C = 'CMS Certification Number (CCN)'
TAGS = tuple('0' + t[1:] for t in K['tags'])
V1_TAGS = ('0605', '0756', '0757', '0758')
NEW_TAGS = tuple(t for t in TAGS if t not in V1_TAGS)
ALLOWED = K['definitions']['G05_allowed_statuses']
S_NOCOPY, S_BROWSER, S_NOTFOUND, S_UNTIED, S_NOSTART, S_TWO, S_NAME = ALLOWED[3:10]
V1_JSONL = 'wa-f605-f756-f757-f758-citations-verbatim.jsonl'
OUT_JSONL = 'wa-nursing-home-pharmacy-tags-citations-verbatim.jsonl'
SNF_CSV = 'wa-snf-hcris-fy2024-pharmacy-lines.csv'
OCR_NOTE = 'rapidocr-onnxruntime, 200 dpi gray, left 286/612 of the page; form header and footer lines dropped'
rel = lambda p: p.replace('atlas-dshs-reports/pdfs/', '')

# ---------- inputs ----------
cms_wa, wa_tagsets = {}, collections.defaultdict(set)
with open(os.path.join(CMS, 'NH_HealthCitations_Nov2026.csv'), encoding='utf-8-sig', newline='') as fh:
    all_cit = [r for r in csv.DictReader(fh)]
for r in all_cit:
    if r['State'] != 'WA':
        continue
    wa_tagsets[(r[C], r['Survey Date'])].add(r['Deficiency Tag Number'][1:])
    if r['Deficiency Tag Number'] in TAGS:
        cms_wa[(r[C], r['Survey Date'], r['Deficiency Tag Number'])] = r['Scope Severity Code']
with open(COV, encoding='utf-8', newline='') as fh:
    cov = {(r['ccn'], r['survey_date']): r for r in csv.DictReader(fh)}
H = {}
for ln in open(HDR, encoding='utf-8'):
    r = json.loads(ln)
    H[r['file']] = r
v1_lines = open(os.path.join(V1, V1_JSONL), encoding='utf-8').read().splitlines()
v1_rows = [json.loads(l) for l in v1_lines]
WAITING = 'held: tag block not found in the text layer; the scanned pages of this copy have not been read by OCR yet'
carried = {(r['ccn'], r['survey_date'], r['cms_tag']): l for r, l in zip(v1_rows, v1_lines) if r['status'] != WAITING}
waiting82 = {(r['ccn'], r['survey_date'], r['cms_tag']) for r in v1_rows if r['status'] == WAITING}
textl = {(r['ccn'], r['survey_date'], r['cms_tag']): r for r in (json.loads(l) for l in open(TEXTL, encoding='utf-8'))}
textl_scanned = {k: list(r.get('scanned_pages_not_read', [])) for k, r in textl.items()}

# per-home tag sets, for the uniqueness test of path (c)
home_sets = collections.defaultdict(list)
for (ccn, date), s in wa_tagsets.items():
    home_sets[ccn].append(frozenset(s))

# ---------- OCR caches ----------
def cache_path(root, f, p, mode):
    return os.path.join(root, f.replace('/', '__') + f'__{p}__{mode}.txt')


def cached_lines(root, f, p, mode):
    cp = cache_path(root, f, p, mode)
    return open(cp, encoding='utf-8').read().splitlines() if os.path.exists(cp) else None


STRIP_TAG = re.compile(r'^\(?\s*(F\s*)?[O0]?(\d{3})(?=$|[\s)\]:;,.])')


def strip_tags(f, p, event_tags):
    """Tag lines in the tag-column OCR, in order: (line index, tag). A line without the F counts only when its tag
    is one of CMS's tags for the survey, or 000 (key: tag_column_reading)."""
    L = cached_lines(STRIP, f, p, 'strip')
    if L is None:
        return None
    out = []
    for i, ln in enumerate(L):
        m = STRIP_TAG.match(ln.strip())
        if m and (m.group(1) or m.group(2) in event_tags or m.group(2) == '000'):
            out.append((i, m.group(2)))
    return out


# ---------- binding of scanned pages ----------
def bound_header(f, ccn, date):
    """Key G07 path (a). Pages of the copy (listed in the header index or not) bound to the survey by its header: a listed
    page with a date read carries the survey date and the row's CCN (or no number read); a listed page with no date read,
    or a page the index does not list, sits between the nearest dated pages before and after it, both bound this way."""
    seq = H[f]['header_pages']
    listed = {p: (how, c, d) for p, how, c, d in seq}
    dated_ok = [(p, bool(d) and date in d and (not c or ccn in c)) for p, how, c, d in seq if d]
    out = set()
    for p in range(1, H[f]['pages'] + 1):
        how, c, d = listed.get(p, (None, [], []))
        if c and ccn not in c:
            continue
        if d:
            ok = date in d
        else:
            b = [k for pp, k in dated_ok if pp < p]
            a = [k for pp, k in dated_ok if pp > p]
            ok = bool(b) and bool(a) and b[-1] and a[0]
        if ok:
            out.add(p)
    return out


def ocr_candidates(f, bound):
    """Pages read by OCR: scanned pages (header index 'ocr') and bound pages the index does not list."""
    listed = {p: how for p, how, c, d in H[f]['header_pages']}
    return [p for p in range(1, H[f]['pages'] + 1) if listed.get(p) == 'ocr' or (p not in listed and p in bound)]


def runs_of(f, event_tags):
    """Runs of the copy's scanned pages (key G07 path c): a run starts at a page whose tag column opens with 000, at a
    new header date, or after a gap in page numbers; pages with no date read stay in the run."""
    runs, cur, cur_date, last = [], None, None, None
    for p, how, c, d in H[f]['header_pages']:
        if how != 'ocr':
            cur, last = None, p
            continue
        t = strip_tags(f, p, event_tags)
        opens000 = bool(t) and t[0][1] == '000'
        newdate = bool(d) and cur_date is not None and d[0] != cur_date
        if cur is None or last is None or p != last + 1 or opens000 or newdate:
            cur = {'pages': [], 'ccns': set(), 'tags': set(), 'complete': True}
            runs.append(cur)
            cur_date = None
        cur['pages'].append(p)
        cur['ccns'].update(c)
        if d:
            cur_date = d[0]
        if t is None:
            cur['complete'] = False
        else:
            cur['tags'].update(x for _, x in t)
        last = p
    return runs


def bound_tagset(f, ccn, date):
    want = frozenset(wa_tagsets[(ccn, date)])
    if sum(1 for s in home_sets[ccn] if s == want) != 1:
        return set()
    out = set()
    for r in runs_of(f, want):
        if r['complete'] and r['ccns'] <= {ccn} and frozenset(r['tags'] - {'000'}) == want:
            out.update(r['pages'])
    return out


# ---------- citations that start on scanned pages ----------
MISSING_STRIP = set()


def find_block(row):
    """Returns (status_or_None, block) where block = {'file','pages','binding','strip_start'}"""
    ccn, date, tag = row['ccn'], row['survey_date'], row['cms_tag'][1:]
    ev_tags = wa_tagsets[(ccn, date)]
    seen_untied, blocks = [], []
    for f in map(rel, row['pdf_paths']):
        ba, bc = bound_header(f, ccn, date), bound_tagset(f, ccn, date)
        bound = ba | bc
        scanned = ocr_candidates(f, bound)
        tags_on = {p: strip_tags(f, p, ev_tags) for p in scanned}
        MISSING_STRIP.update((f, p) for p, t in tags_on.items() if t is None)
        hits = [p for p in scanned if tags_on[p] and any(x == tag for _, x in tags_on[p])]
        seen_untied += [[f, p] for p in hits if p not in bound]
        hits = [p for p in hits if p in bound]
        i = 0
        while i < len(hits):
            start = hits[i]
            pages = [start]
            while True:
                n = pages[-1] + 1
                if n in bound and tags_on.get(n) and tags_on[n][0][1] == tag:
                    pages.append(n)
                else:
                    break
            blocks.append({'file': f, 'pages': pages,
                           'binding': {str(p): ('header' if p in ba else 'tag set') for p in pages},
                           'strip_start': tags_on[start]})
            while i < len(hits) and hits[i] <= pages[-1]:
                i += 1
    if len(blocks) > 1:
        return S_TWO, {'places': [[b['file'], b['pages']] for b in blocks]}
    if not blocks:
        return (S_UNTIED, {'tag_seen_on_untied_pages': seen_untied}) if seen_untied else (S_NOTFOUND, {})
    return None, blocks[0]


HDRL = re.compile(r'IDENTIFYING\s*INFORMATION', re.I)
FTRL = re.compile(r'FORM\s*CMS\s*-?\s*2567', re.I)
TAGLINE = re.compile(r'^\s*F\s?[O0]?\s?(\d{3,4})\b')


def body_of(L):
    hs = [i for i, ln in enumerate(L[:40]) if HDRL.search(ln)]
    fs = [i for i, ln in enumerate(L) if FTRL.search(ln)]
    return L[(hs[-1] + 1 if hs else 0):(fs[0] if fs else len(L))]


CONT = re.compile(r'^\s*Continued\s+From\s+page\b', re.I)
CONT_OCR = re.compile(r'^\s*F\s?[O0]?\s?\d{3,4}\s*Continued\s*from\s*page', re.I)  # OCR rows: the tag, then a continuation line
MISSING_LEFT = set()


def start_page_of(r):
    """Key G07 path (d): the bound scanned page directly before a citation whose words begin 'Continued from page'."""
    if not CONT.match(r.get('deficiency_text') or ''):
        return None
    f, prev = rel(r['pdf_path']), r['pages'][0] - 1
    listed = {p: how for p, how, c, d in H[f]['header_pages']}
    if prev < 1 or prev not in bound_header(f, r['ccn'], r['survey_date']) or listed.get(prev, 'unlisted') not in ('ocr', 'unlisted'):
        return None
    return f, prev


def read_start_page(r):
    if not CONT.match(r.get('deficiency_text') or ''):
        return
    sp = start_page_of(r)
    if sp is None:
        r['begins_mid_citation'] = True
        return
    f, prev = sp
    L = cached_lines(LEFT, f, prev, 'left')
    if L is None:
        MISSING_LEFT.add((f, prev))
        return
    want = r['cms_tag'].lstrip('0')
    keep, started = [], False
    for ln in body_of(L):
        m = TAGLINE.match(ln)
        if not started:
            if m and m.group(1).lstrip('0') == want:
                started = True
                keep.append(ln)
            continue
        if m and m.group(1).lstrip('0') != want:
            break
        keep.append(ln)
    text = ' '.join(' '.join(keep).split())
    if not started or not text:
        r['begins_mid_citation'] = True
        return
    r['segments'].insert(0, {'page': prev, 'from': 'OCR', 'ocr_engine': OCR_NOTE, 'text': text})
    r['pages'] = [prev] + r['pages']
    r['scanned_page_binding'] = {str(prev): 'start page', **r.get('scanned_page_binding', {})}
    r['deficiency_text'] = ' '.join(s['text'] for s in r['segments'] if s['text'])
    if r['status'] == 'text layer':
        r['status'] = 'mixed (text layer + OCR)'


# ---------- plan mode: words-column OCR jobs ----------
rows_textl_ocr = [r for k, r in sorted(textl.items()) if r['status'].startswith('held: tag block not found')]
if MODE == 'plan':
    jobs, missing_strip = [], 0
    for r in sorted(textl.values(), key=lambda r: (r['ccn'], r['survey_date'], r['cms_tag'])):
        if r['status'].startswith('text layer'):
            jobs += [[rel(r['pdf_path']), p] for p in r.get('scanned_pages_not_read', [])]
            sp = start_page_of(r)
            if sp:
                jobs.append(list(sp))
        elif r['status'].startswith('held: tag block not found'):
            st, b = find_block(r)
            if st is None:
                jobs += [[b['file'], p] for p in b['pages']]
    seen, out = set(), []
    for j in jobs:
        if tuple(j) not in seen and not os.path.exists(cache_path(LEFT, j[0], j[1], 'left')):
            seen.add(tuple(j)); out.append(j)
    json.dump(out, open(DEST, 'w'))
    print(json.dumps({'left_jobs_not_cached': len(out), 'left_jobs_all': len({tuple(j) for j in jobs}), 'strip_pages_missing': len(MISSING_STRIP)}))
    sys.exit(0)

# ---------- build mode ----------
OUT = DEST
if os.path.exists(OUT):
    sys.exit(f'{OUT} exists; published folders are never written over')
os.makedirs(OUT)
SSL = re.compile(r'^\s*SS\s*=\s*([A-L])\b')
SSANY = re.compile(r'SS\s*=\s*([A-L])\b')
SSSTRIP = re.compile(r'^S?S\s*=\s*([A-L])\b')
_pdftext = {}


def pdftext_page(f, p):
    if (f, p) not in _pdftext:
        _pdftext[(f, p)] = subprocess.run(['pdftotext', '-f', str(p), '-l', str(p), '-layout', os.path.join(PDFROOT, f), '-'],
                                          capture_output=True, text=True).stdout.splitlines()
    return _pdftext[(f, p)]


def printed_grade_textrow(r):
    """v1's rule (assemble_pharm.py step 1b), unchanged."""
    f = rel(r['pdf_path'])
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
        L = pdftext_page(f, p)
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
    return found, how


new_rows = {}
for key, grade in sorted(cms_wa.items()):
    if key in carried:
        continue
    ccn, date, t = key
    base = {'ccn': ccn, 'survey_date': date, 'tag': 'F' + t[1:], 'cms_tag': t, 'cms_scope_severity': grade}
    c = cov.get((ccn, date))
    files = [x.strip() for x in c['files'].split('|') if x.strip()] if c else []
    if not files:
        st = S_BROWSER if (c and c['covered_any'] == 'yes') else S_NOCOPY
        new_rows[key] = {**base, 'status': st, 'pdf_paths': []}
        continue
    r = textl[key]
    if r['status'] == 'text layer':
        read_start_page(r)
        new_rows[key] = r
    elif r['status'].startswith('text layer, with'):
        # v1's rule for scanned pages inside a citation begun on a text page (path b, continuation)
        f = rel(r['pdf_path'])
        want = r['cms_tag'].lstrip('0')
        stopped_at, after_next_tag, read = None, [], set()
        for p in sorted(r['scanned_pages_not_read']):
            if stopped_at is not None and p > stopped_at:
                after_next_tag.append(p); read.add(p)
                continue
            L = cached_lines(LEFT, f, p, 'left')
            if L is None:
                MISSING_LEFT.add((f, p))
                continue
            keep = []
            for ln in body_of(L):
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
        r['scanned_page_binding'] = {str(p): 'continuation' for p in sorted(read) if p not in after_next_tag}
        r['deficiency_text'] = ' '.join(s['text'] for s in r['segments'] if s['text'])
        if r['status'] == 'mixed (text layer + OCR)':
            read_start_page(r)
        new_rows[key] = r
    else:
        st, b = find_block(r)
        if st is not None:
            new_rows[key] = {**base, 'status': st, 'pdf_paths': r['pdf_paths'], **b}
            continue
        f = b['file']
        want = r['cms_tag'].lstrip('0')
        segs, started, stopped, missing = [], False, False, []
        for p in b['pages']:
            L = cached_lines(LEFT, f, p, 'left')
            if L is None:
                missing.append(p)
                break
            keep = []
            for ln in body_of(L):
                m = TAGLINE.match(ln)
                if not started:
                    if m and m.group(1).lstrip('0') == want:
                        started = True
                        keep.append(ln)
                    continue
                if m and m.group(1).lstrip('0') != want:
                    stopped = True
                    break
                keep.append(ln)
            if not started:
                break
            text = ' '.join(' '.join(keep).split())
            if text:
                segs.append({'page': p, 'from': 'OCR', 'ocr_engine': OCR_NOTE, 'text': text})
            if stopped:
                break
        if missing:
            sys.exit(f'words-column OCR missing for {f} page {missing}: run plan mode and ocr_run.py left first')
        if not started:
            new_rows[key] = {**base, 'status': S_NOSTART, 'pdf_paths': r['pdf_paths'], 'pdf_path': 'atlas-dshs-reports/pdfs/' + f,
                             'pages': b['pages'], 'scanned_page_binding': b['binding']}
            continue
        pages = [s['page'] for s in segs]
        # printed scope/severity from the tag column of the start page (key: printed_grade)
        sl = cached_lines(STRIP, f, b['pages'][0], 'strip')
        tl = [i for i, x in b['strip_start'] if x == r['cms_tag'][1:]][0]
        printed = None
        for ln in sl[tl + 1:tl + 4]:
            m = SSSTRIP.match(ln.strip())
            if m:
                printed = m.group(1)
                break
        sha = hashlib.sha256(open(os.path.join(PDFROOT, f), 'rb').read()).hexdigest()
        new_rows[key] = {**base, 'status': 'OCR (scanned pages)', 'source': 'WA DSHS RCS locator copy of the CMS-2567',
                         'pdf_path': 'atlas-dshs-reports/pdfs/' + f, 'pdf_sha256': sha, 'pages': pages,
                         'scanned_page_binding': {str(p): b['binding'][str(p)] for p in pages},
                         'printed_scope_severity': printed or '',
                         'printed_grade_source': f'tag column OCR, page {b["pages"][0]}' if printed else '',
                         'printed_grade_matches_cms': (printed == grade) if printed else None,
                         'segments': segs, 'deficiency_text': ' '.join(s['text'] for s in segs)}
        if CONT_OCR.match(new_rows[key]['deficiency_text']):
            new_rows[key]['begins_mid_citation'] = True

if MISSING_LEFT:
    sys.exit(f'words-column OCR missing for {len(MISSING_LEFT)} pages, e.g. {sorted(MISSING_LEFT)[:3]}: run plan mode and ocr_run.py left first')
if MISSING_STRIP:
    sys.exit(f'tag-column OCR missing for {len(MISSING_STRIP)} pages, e.g. {sorted(MISSING_STRIP)[:3]}: run ocr_run.py strip first')

# printed grade for the text-layer and mixed rows (v1's rule)
for r in new_rows.values():
    if r['status'] in ('text layer', 'mixed (text layer + OCR)', 'text layer, with scanned pages not read') and r.get('deficiency_text'):
        found, how = printed_grade_textrow(r)
        r['printed_scope_severity'] = found or ''
        r['printed_grade_source'] = how or ''
        r['printed_grade_matches_cms'] = (found == r['cms_scope_severity']) if found else None

# name screen (v1's rule)
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')
hon_hits = []
for key, r in new_rows.items():
    ms = list(HON.finditer(r.get('deficiency_text', '')))
    if ms:
        hon_hits.append(list(key))
        new_rows[key] = {k: v for k, v in r.items() if k not in ('deficiency_text', 'segments')}
        new_rows[key].update({'status': S_NAME, 'segments': []})

# write the rows: v1 lines as their own bytes, new rows as JSON, in ccn | survey_date | tag order
lines = []
for key in sorted(cms_wa):
    lines.append(carried[key] if key in carried else json.dumps(new_rows[key], ensure_ascii=False))
with open(os.path.join(OUT, OUT_JSONL), 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(lines) + '\n')
shutil.copyfile(os.path.join(V1, SNF_CSV), os.path.join(OUT, SNF_CSV))

# ---------- recount (own code) and grade ----------
written = open(os.path.join(OUT, OUT_JSONL), encoding='utf-8').read().splitlines()
W = [json.loads(l) for l in written]
with open(os.path.join(CMS, 'NH_ProviderInfo_Nov2026.csv'), encoding='utf-8-sig', newline='') as fh:
    homes = {r[C] for r in csv.DictReader(fh) if r['State'] == 'WA'}
sel = [r for r in all_cit if r['Deficiency Tag Number'] in TAGS]


def tally(rs):
    by = collections.defaultdict(list)
    for r in rs:
        by[r['Deficiency Tag Number']].append(r[C])
    yr = collections.Counter(f"{r['Deficiency Tag Number']}:{r['Survey Date'][:4]}" for r in rs)
    return {'citations': len(rs), 'homes': len({r[C] for r in rs}), 'by_tag': {t: [len(v), len(set(v))] for t, v in sorted(by.items())},
            'by_tag_year': dict(sorted(yr.items())), 'harm_or_worse_G_to_L': sum(1 for r in rs if r['Scope Severity Code'] in tuple('GHIJKL'))}


wa = [r for r in sel if r['State'] == 'WA']


def copy_of(r):
    c = cov.get((r[C], r['Survey Date']))
    if c is None:
        return 'not in coverage file'
    if c['files'].strip():
        return 'DSHS copy held'
    return 'only a medicare.gov browser copy held' if c['covered_any'] == 'yes' else 'no copy held'


got = {'P01_wa_homes': len(homes), 'P02_wa_all_eight_tags': tally(wa), 'P03_national_all_eight_tags': tally(sel),
       'P05_wa_v1_tags_unchanged': tally([r for r in wa if r['Deficiency Tag Number'] in V1_TAGS]),
       'P06_wa_new_tags': tally([r for r in wa if r['Deficiency Tag Number'] in NEW_TAGS]),
       'P09_wa_citations_not_in_provider_file': sorted({r[C] for r in wa} - homes),
       'P10_wa_citations_by_copy': {g: dict(sorted(collections.Counter(copy_of(r) for r in wa if r['Deficiency Tag Number'] in ts).items()))
                                    for g, ts in (('v1_tags', V1_TAGS), ('new_tags', NEW_TAGS))}}
wkeys = [(r['ccn'], r['survey_date'], r['cms_tag']) for r in W]
got['G01_rows'] = len(W)
got['G01_row_keys_equal_cms_wa_set'] = len(set(wkeys)) == len(wkeys) and set(wkeys) == set(cms_wa)
pos = {k: i for i, k in enumerate(wkeys)}
carried_out = [written[pos[(r['ccn'], r['survey_date'], r['cms_tag'])]] for r in v1_rows if r['status'] != WAITING]
got['G03_v1_rows_carried_byte_identical'] = {'rows': len(carried_out), 'sha256_of_lines': hashlib.sha256('\n'.join(carried_out).encode('utf-8')).hexdigest()}
got['G04_rows_still_waiting_on_ocr'] = sum(1 for r in W if 'not been read' in r['status'] or 'with scanned pages not read' in r['status'])
got['G05_every_status_in_allowed_list'] = all(r['status'] in ALLOWED for r in W)
got['G06_held_no_copy'] = sum(1 for r in W if r['status'] == S_NOCOPY)
got['G06_held_browser_copy_only'] = sum(1 for r in W if r['status'] == S_BROWSER)

# G07: every row with words names its copy and pages; scanned pages carry a valid binding
_sha = {}


def file_sha(f):
    if f not in _sha:
        _sha[f] = hashlib.sha256(open(os.path.join(PDFROOT, f), 'rb').read()).hexdigest()
    return _sha[f]


g07_fail = []
for r in W:
    if not r.get('deficiency_text'):
        continue
    key = (r['ccn'], r['survey_date'], r['cms_tag'])
    f = rel(r.get('pdf_path', ''))
    ok = bool(f) and bool(r.get('pages')) and r.get('pdf_sha256') == file_sha(f)
    if ok and key not in carried:
        ocr_pages = [s['page'] for s in r['segments'] if s['from'] == 'OCR']
        bind = r.get('scanned_page_binding', {})
        for p in ocr_pages:
            how = bind.get(str(p))
            if how == 'header':
                ok &= p in bound_header(f, r['ccn'], r['survey_date'])
            elif how == 'tag set':
                ok &= p in bound_tagset(f, r['ccn'], r['survey_date'])
            elif how == 'start page':
                ok &= p == r['pages'][0] and p in bound_header(f, r['ccn'], r['survey_date'])
            elif how == 'continuation':
                ok &= p in textl_scanned.get(key, []) and r['status'] == 'mixed (text layer + OCR)'
            else:
                ok = False
    if not ok:
        g07_fail.append(list(key))
got['G07_every_published_row_bound'] = not g07_fail
got['G08_published_rows_with_honorific_name'] = sum(1 for r in W if HON.search(r.get('deficiency_text', '')))
got['G09_snf_hcris_csv_sha256'] = hashlib.sha256(open(os.path.join(OUT, SNF_CSV), 'rb').read()).hexdigest()
replay = None
if REPLAY_OF:
    replay = all(open(os.path.join(OUT, n), 'rb').read() == open(os.path.join(REPLAY_OF, n), 'rb').read() for n in (OUT_JSONL, SNF_CSV))
got['G10_replay_identical'] = replay

graded = {k: got.get(k) == v for k, v in K['expected'].items()}
st = collections.Counter(r['status'] for r in W)
pg = [r for r in W if r.get('printed_grade_matches_cms') is not None and (r['ccn'], r['survey_date'], r['cms_tag']) not in carried]
summary = {
    'key': K['key_id'], 'key_version': K['key_version'], 'graded': graded, 'passed': sum(graded.values()), 'of': len(graded),
    'replay_compared_with': os.path.basename(REPLAY_OF.rstrip('/')) if REPLAY_OF else None,
    'rows': len(W), 'by_status': dict(sorted(st.items())),
    'by_status_v1_waiting_82': dict(sorted(collections.Counter(r['status'] for r in W if (r['ccn'], r['survey_date'], r['cms_tag']) in waiting82).items())),
    'by_status_new_tags': dict(sorted(collections.Counter(r['status'] for r in W if r['cms_tag'] in NEW_TAGS).items())),
    'scanned_page_binding_new_rows': dict(sorted(collections.Counter(v for r in W if (r['ccn'], r['survey_date'], r['cms_tag']) not in carried
                                                                       for v in r.get('scanned_page_binding', {}).values()).items())),
    'begins_mid_citation_new_rows': [[r['ccn'], r['survey_date'], r['tag']] for r in W if r.get('begins_mid_citation')],
    'v1_rows_carried_that_begin_mid_citation': [[r['ccn'], r['survey_date'], r['tag']] for r in v1_rows if r['status'] != WAITING and CONT.match(r.get('deficiency_text') or '')],
    'honorific_screen_hits': hon_hits,
    'g07_failures': g07_fail,
    'printed_grade_check_new_rows': {'compared': len(pg), 'same_as_cms': sum(1 for r in pg if r['printed_grade_matches_cms']),
                                     'differs_from_cms': [{'ccn': r['ccn'], 'tag': r['tag'], 'survey_date': r['survey_date'], 'cms_file': r['cms_scope_severity'],
                                                           'printed_on_form': r['printed_scope_severity'], 'where': r['printed_grade_source'],
                                                           'report_copy': r['pdf_path'].split('/')[-1]} for r in pg if not r['printed_grade_matches_cms']],
                                     'not_found_on_form': sum(1 for r in W if r.get('deficiency_text') and r.get('printed_grade_matches_cms') is None
                                                              and (r['ccn'], r['survey_date'], r['cms_tag']) not in carried)},
    'got': {k: got[k] for k in K['expected'] if not graded[k]},
}
json.dump(summary, open(os.path.join(OUT, 'lane-result.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in summary.items() if k not in ('honorific_screen_hits',)}, indent=1, ensure_ascii=False)[:6000])
