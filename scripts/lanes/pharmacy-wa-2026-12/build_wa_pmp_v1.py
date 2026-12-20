#!/usr/bin/env python3
"""Pharmacy lane, WA PMP dispensing v1: WA DOH's Prescription Monitoring Program public use data (data.wa.gov
8y5c-ekcc), human dispensations summed by quarter, NDC, DOH drug class and schedule, with MME sums, and each NDC's
FDA record and lane drug group.

Written after WA_PMP_DISPENSING_KEY_v0.1 was committed (atlas e1a001a), on Alexander's card "Add it, held as state
totals" (2026-12-20 03:16 UTC): "Key first, then WA dispensing by quarter, DOH drug class, schedule and NDC (human
only), with MME sums. Totals and query receipts held; not the ~150M raw rows."

DOH removed patient, prescriber, dispenser and requestor before publishing (RCW 70.225.040(5)(a), WAC 246-470-080),
and the dataset has no place. These files add none back. DOH's drugclass and schedule are shown as printed; the lane
group comes from FDA's class on the NDC's record (same rule as MEDICAID_SDUD_KEY_v0.1), never from a drug name.
No rank, ratio, per-capita or per-day figure and no verdict word.

How this differs from the key's recount, on purpose: the recount asked DOH's server for totals by quarter, by
quarter/class/schedule and by quarter/flags. This builder asks for NDC-level groups one year at a time (and the flags
with DOH's species code added), computes the class file itself from the NDC rows, and takes every graded value from
the files it wrote, read back from disk.

Two steps, so a second build can replay from the held responses with no network:
  python3 -I build_wa_pmp_v1.py fetch <raw_dir>
  python3 -I build_wa_pmp_v1.py build <key_v0.1> <ndctext.zip> <ndc_excluded.zip> <wa_sdud_2024_csv> <raw_dir> <out_dir>
Credentials come from the environment (SOCRATA_KEY_ID, SOCRATA_KEY_SECRET) and are never written; the site also
answers without them.
"""
import base64, collections, csv, datetime, hashlib, http.client, json, os, re, shutil, sys, urllib.error, urllib.parse, urllib.request, zipfile
from decimal import Decimal

DOMAIN, DS = 'https://data.wa.gov', '8y5c-ekcc'
YEARS = [str(y) for y in range(2012, 2027)]
GCOLS = ['yearqtr', 'ndc', 'drug', 'genericdrugname', 'drugclass', 'schedule', 'longshortacting']
NUMS = ['quantity', 'dayssupply', 'totalmme']
# aliases differ from column names: an alias named like a column shadows it (count(totalmme) became count(sum(...)))
SEL = ','.join(GCOLS) + ',count(*) as records,count(totalmme) as n_totalmme,' + ','.join(f'sum({c}) as sum_{c}' for c in NUMS)
PAGE = 50000
NDC_FILE, CLASS_FILE, FLAG_FILE = 'wa-pmp-dispensations-by-ndc-quarter.csv', 'wa-pmp-dispensations-by-class-quarter.csv', 'wa-pmp-records-by-quarter-and-flag.csv'
FDA_COLS = ['fda_record', 'fda_pharm_classes', 'lane_groups']
NDC_HEAD = GCOLS + ['records', 'records_with_totalmme'] + NUMS + FDA_COLS
CLASS_HEAD = ['yearqtr', 'drugclass', 'schedule', 'records', 'records_with_totalmme'] + NUMS
FLAG_HEAD = ['yearqtr', 'human', 'animal', 'records']


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(path):
    with open(path, 'rb') as fh:
        return sha_bytes(fh.read())


def num(x):
    return '' if x in (None, '') else format(Decimal(x).normalize(), 'f')


def fetch(raw, workers=4):
    """Resumable: every response is written with its receipt line as it lands (build-receipts-progress.jsonl), and a
    rerun skips a query whose file still matches its receipt. The years run a few at a time because DOH's server takes
    about seven minutes per year. The metadata is read once before any query and once after the last."""
    import concurrent.futures, threading
    os.makedirs(raw, exist_ok=True)
    prog = os.path.join(raw, 'build-receipts-progress.jsonl')
    done = {}
    if os.path.exists(prog):
        for ln in open(prog):
            r = json.loads(ln)
            if os.path.exists(os.path.join(raw, r['file'])) and sha_file(os.path.join(raw, r['file'])) == r['sha256']:
                done[r['file']] = r
    lock = threading.Lock()

    def get(url, name, force=False):
        if name in done and not force:
            with open(os.path.join(raw, name), 'rb') as fh:
                return json.loads(fh.read())
        req = urllib.request.Request(url, headers={'User-Agent': 'public-data-fetch/1.0'})
        if os.environ.get('SOCRATA_KEY_ID'):
            tok = base64.b64encode(f"{os.environ['SOCRATA_KEY_ID']}:{os.environ['SOCRATA_KEY_SECRET']}".encode()).decode()
            req.add_header('Authorization', 'Basic ' + tok)
        for attempt in range(4):  # a dropped connection (IncompleteRead, reset) is retried; an HTTP error is not
            try:
                with urllib.request.urlopen(req, timeout=1800) as r:
                    body, status = r.read(), r.status
                break
            except urllib.error.HTTPError:
                raise
            except (http.client.IncompleteRead, ConnectionError, urllib.error.URLError, TimeoutError) as e:
                print(name, 'retry after', type(e).__name__, flush=True)
                if attempt == 3:
                    raise
        with open(os.path.join(raw, name), 'wb') as fh:
            fh.write(body)
        rc = {'file': name, 'url': url, 'http_status': status, 'bytes': len(body), 'sha256': sha_bytes(body),
              'read_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
        with lock:
            done[name] = rc
            with open(prog, 'a') as fh:
                fh.write(json.dumps(rc, sort_keys=True) + '\n')
        print(name, len(body), rc['read_at'], flush=True)
        return json.loads(body)

    def soql(name, **p):
        return get(f'{DOMAIN}/resource/{DS}.json?' + urllib.parse.urlencode({'$' + k: v for k, v in p.items()}), name)

    def year(y):
        page = 0
        while True:
            rows = soql(f'build-human-{y}-by-ndc-quarter-p{page}.json', select=SEL, where=f"human='y' AND year='{y}'",
                        group=','.join(GCOLS), order=','.join(GCOLS), limit=str(PAGE), offset=str(page * PAGE))
            if len(rows) < PAGE:
                return
            page += 1

    get(f'{DOMAIN}/api/views/{DS}.json', 'build-dataset-metadata-before.json')
    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        jobs = [ex.submit(soql, 'build-records-by-quarter-flag-species.json', select='yearqtr,human,animal,species,count(*) as records',
                          group='yearqtr,human,animal,species', order='yearqtr,human,animal,species', limit=str(PAGE))]
        jobs += [ex.submit(year, y) for y in YEARS]
        for j in jobs:
            j.result()
    get(f'{DOMAIN}/api/views/{DS}.json', 'build-dataset-metadata-after.json', force=True)
    with open(os.path.join(raw, 'build-receipts.json'), 'w') as fh:
        json.dump(sorted(done.values(), key=lambda r: r['file']), fh, indent=1, sort_keys=True)


def lines(z, member, enc):
    with zipfile.ZipFile(z) as zz:
        text = zz.read(member).decode(enc)
    rows = [ln.split('\t') for ln in text.split('\r\n') if ln != '']
    return [dict(zip(rows[0], r)) for r in rows[1:]]


def fda_map(ndcz, excz, groups):
    names, fda, f01 = list(groups), {}, collections.Counter()
    for z, pkg, prd, tag in ((ndcz, 'package.txt', 'product.txt', 'listed'), (excz, 'Packages_excluded.txt', 'Products_excluded.txt', 'excluded')):
        prods = {p['PRODUCTID']: p for p in lines(z, prd, 'latin-1')}
        for r in lines(z, pkg, 'utf-8'):
            parts = r['NDCPACKAGECODE'].split('-')
            if len(parts) != 3 or not all(x.isdigit() for x in parts) or [len(x) for x in parts] not in ([4, 4, 2], [5, 3, 2], [5, 4, 1]):
                f01[f'{tag}_package_code_not_10_digit_ndc'] += 1
                continue
            ndc = parts[0].rjust(5, '0') + parts[1].rjust(4, '0') + parts[2].rjust(2, '0')
            if ndc in fda:
                f01[f'{tag}_ndc_already_mapped'] += 1
                continue
            p = prods.get(r['PRODUCTID'], {})
            pc = p.get('PHARM_CLASSES', '')
            terms = {t.strip() for t in pc.split(',')}
            fda[ndc] = {'fda_record': tag, 'fda_pharm_classes': pc, 'fda_dea_schedule': p.get('DEASCHEDULE', ''),
                        'lane_groups': '|'.join(g for g in names if terms & set(groups[g]))}
            f01[f'{tag}_ndc_mapped'] += 1
    return fda, f01


def write(path, head, rows):
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(head)
        w.writerows(rows)


def back(path):
    with open(path, newline='', encoding='utf-8') as fh:
        rd = csv.DictReader(fh)
        return rd.fieldnames, list(rd)


def dsum(vals):
    vals = [v for v in vals if v != '']
    return format(sum((Decimal(v) for v in vals), Decimal(0)).normalize(), 'f') if vals else ''


def canon(rows):
    return sha_bytes('\n'.join(sorted('\t'.join(r) for r in rows)).encode())


def build(key, ndcz, excz, sdud_csv, raw, out):
    K = json.load(open(key, encoding='utf-8'))
    E, GROUPS = K['expected'], K['definitions']['groups']
    GNAMES = list(GROUPS)
    os.makedirs(out, exist_ok=True)

    # 0. inputs: held responses match their receipts; FDA files match the key; dataset pin before and after
    receipts = json.load(open(os.path.join(raw, 'build-receipts.json')))
    for r in receipts:
        if sha_file(os.path.join(raw, r['file'])) != r['sha256'] or r['http_status'] != 200:
            raise SystemExit(f"{r['file']}: held response differs from its receipt")
    for z, want in ((ndcz, 'a5e2de6ae618118d0cb6a2a27f5886a99abb48b31d950c5aab5202ff905219f1'),
                    (excz, '9eca8bc2d7e0f956c94cefb97142f6d9e7ce043b6da0ca5b2e2629c1db10ae58')):
        if sha_file(z) != want:
            raise SystemExit(f'{z}: fingerprint differs from the key')
    if sha_file(sdud_csv) != K['inputs']['sdud_wa_2024_for_reference_only'].split('sha256 ')[1]:
        raise SystemExit('SDUD WA file differs from the key')
    pin = K['inputs']['metadata_pin']['rowsUpdatedAt']
    meta_b = json.load(open(os.path.join(raw, 'build-dataset-metadata-before.json')))
    meta_a = json.load(open(os.path.join(raw, 'build-dataset-metadata-after.json')))
    pin_held = meta_b.get('rowsUpdatedAt') == pin and meta_a.get('rowsUpdatedAt') == pin

    fda, f01 = fda_map(ndcz, excz, GROUPS)
    NONE = {'fda_record': 'none', 'fda_pharm_classes': '', 'fda_dea_schedule': '', 'lane_groups': ''}

    # 1. NDC file from the per-year responses
    ndc_rows = []
    for r in receipts:
        if re.fullmatch(r'build-human-\d{4}-by-ndc-quarter-p\d+\.json', r['file']):
            for x in json.load(open(os.path.join(raw, r['file']))):
                f = fda.get(x.get('ndc') or '', NONE)
                ndc_rows.append([x.get(c) or '' for c in GCOLS] + [str(int(x['records'])), str(int(x.get('n_totalmme') or 0))]
                                + [num(x.get('sum_' + c)) for c in NUMS] + [f[c] for c in FDA_COLS])
    ndc_rows.sort(key=lambda r: r[:7])

    # 2. class file computed from the NDC rows
    acc = collections.defaultdict(list)
    for r in ndc_rows:
        acc[(r[0], r[4], r[5])].append(r)
    class_rows = [list(k) + [str(sum(int(r[7]) for r in v)), str(sum(int(r[8]) for r in v))] + [dsum([r[9 + i] for r in v]) for i in range(3)]
                  for k, v in sorted(acc.items())]

    # 3. flag file: DOH's species code summed away
    fl = collections.Counter()
    for x in json.load(open(os.path.join(raw, 'build-records-by-quarter-flag-species.json'))):
        fl[(x.get('yearqtr') or '', x.get('human') or '', x.get('animal') or '')] += int(x['records'])
    flag_rows = [list(k) + [str(v)] for k, v in sorted(fl.items())]

    write(os.path.join(out, NDC_FILE), NDC_HEAD, ndc_rows)
    write(os.path.join(out, CLASS_FILE), CLASS_HEAD, class_rows)
    write(os.path.join(out, FLAG_FILE), FLAG_HEAD, flag_rows)

    # 4. read back and grade
    nh, N = back(os.path.join(out, NDC_FILE))
    ch, C = back(os.path.join(out, CLASS_FILE))
    fh_, F = back(os.path.join(out, FLAG_FILE))
    rec = lambda r: int(r['records'])
    per_q = collections.defaultdict(lambda: [0, [], [], []])
    for r in N:
        a = per_q[r['yearqtr']]
        a[0] += rec(r)
        for i, c in enumerate(NUMS, 1):
            a[i].append(r[c])
    have_q = sorted(per_q)
    want_q = [f'{y}Q{q}' for y in YEARS for q in range(1, 5)]
    Frows = [[r[c] for c in FLAG_HEAD] for r in F]
    measured = {
        'M01_dataset_pin': {'id': DS, 'rows_updated_at': meta_b.get('rowsUpdatedAt'), 'unchanged_during_build': meta_b.get('rowsUpdatedAt') == meta_a.get('rowsUpdatedAt')},
        'P01_records_by_flag': {'human_y': sum(rec(r) for r in F if r['human'] == 'y'), 'animal_y': sum(rec(r) for r in F if r['animal'] == 'y'),
                                'neither': sum(rec(r) for r in F if r['human'] != 'y' and r['animal'] != 'y'),
                                'both': sum(rec(r) for r in F if r['human'] == 'y' and r['animal'] == 'y'), 'all': sum(rec(r) for r in F),
                                'rows': len(F), 'canonical_sha256': canon(Frows)},
        'P02_quarters': {'present': len(have_q), 'first': have_q[0], 'last': have_q[-1],
                         'missing_between_first_and_last': [q for q in want_q if have_q[0] <= q <= have_q[-1] and q not in per_q]},
        'P03_human_by_quarter_records_quantity_dayssupply_totalmme': {q: [str(a[0])] + [dsum(a[i]) for i in (1, 2, 3)] for q, a in sorted(per_q.items())},
        'P04_human_by_quarter_class_schedule': {'rows': len(C), 'canonical_sha256': canon([[r[c] for c in ('yearqtr', 'drugclass', 'schedule', 'records', *NUMS)] for r in C]),
                                                'drug_classes': sorted({r['drugclass'] for r in C}), 'schedules': sorted({r['schedule'] for r in C})},
        'P05_human_by_year_records': {y: sum(rec(r) for r in N if r['yearqtr'][:4] == y) for y in sorted({r['yearqtr'][:4] for r in N})},
        'P06_human_by_class_records': {c: sum(rec(r) for r in N if r['drugclass'] == c) for c in sorted({r['drugclass'] for r in N})},
        'P07_human_distinct_ndc_values': {'values': len({r['ndc'] for r in N}), 'blank': int(any(r['ndc'] == '' for r in N)), 'records': sum(rec(r) for r in N)},
    }
    grade = {k: measured[k] == E[k] for k in E}

    # 5. traps
    heads = nh + ch + fh_
    WHO = re.compile(r'patient|prescriber|dispenser|pharmacy|requestor|npi|\bdea\b|zip|county|city|address|recordnumber|facility', re.I)
    FLAG = re.compile(r'rank|score|percent|ratio|per_capita|per_day|daily|outlier|excess|abnormal|suspicious|worst|\btop\b|flag', re.I)
    re_class = collections.defaultdict(lambda: [0, 0, [], [], []])
    for r in N:
        a = re_class[(r['yearqtr'], r['drugclass'], r['schedule'])]
        a[0] += rec(r); a[1] += int(r['records_with_totalmme'])
        for i, c in enumerate(NUMS):
            a[2 + i].append(r[c])
    keys_n = [tuple(r[c] for c in GCOLS) for r in N]
    keys_c = [(r['yearqtr'], r['drugclass'], r['schedule']) for r in C]
    keys_f = [(r['yearqtr'], r['human'], r['animal']) for r in F]
    traps = {
        'no column naming a patient, prescriber, dispenser, pharmacy, requestor, place or record number': not any(WHO.search(c) for c in heads),
        'no rank, score, ratio, per-capita or per-day column; no flag or verdict word in a column name': not any(FLAG.search(c) for c in heads),
        'no group from a drug name: lane_groups follows from fda_pharm_classes': all(
            r['lane_groups'] == '|'.join(g for g in GNAMES if {t.strip() for t in r['fda_pharm_classes'].split(',')} & set(GROUPS[g])) for r in N),
        'NDC file records total equals the flag file human_y': sum(rec(r) for r in N) == measured['P01_records_by_flag']['human_y'],
        'class file equals the NDC file summed': [[*k, str(a[0]), str(a[1])] + [dsum(a[2 + i]) for i in range(3)] for k, a in sorted(re_class.items())]
                                                 == [[r[c] for c in CLASS_HEAD] for r in C],
        'files sorted as defined; no duplicate key rows': keys_n == sorted(set(keys_n)) and keys_c == sorted(set(keys_c)) and keys_f == sorted(set(keys_f)),
        'dataset rowsUpdatedAt equals the pin before and after the queries': pin_held,
    }

    # 6. reference measures, not graded
    by_q = {q: per_q[q][0] for q in ('2025Q1', '2025Q2', '2025Q3', '2025Q4', '2026Q1', '2026Q2')}
    r03 = collections.defaultdict(lambda: [set(), 0])
    r04 = collections.Counter()
    r06 = collections.defaultdict(lambda: [0, 0])
    for r in N:
        cov = 'none' if r['fda_record'] == 'none' else r['fda_record'] + (', class printed' if r['fda_pharm_classes'] else ', no class')
        r03[cov][0].add(r['ndc']); r03[cov][1] += rec(r)
        r04[f"{r['drugclass']}|{r['lane_groups']}"] += rec(r)
        r06[r['drugclass']][0] += rec(r); r06[r['drugclass']][1] += int(r['records_with_totalmme'])
    pmp = collections.Counter()
    for r in N:
        if r['yearqtr'].startswith('2024'):
            pmp[(r['ndc'], r['yearqtr'])] += rec(r)
    sd = collections.Counter()
    sd_seen = set()
    with open(sdud_csv, newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            k = (r['NDC'], f"2024Q{r['Quarter']}")
            sd_seen.add(k)
            if r['Suppression Used'] != 'true' and r['Number of Prescriptions']:
                sd[k] += int(r['Number of Prescriptions'])
    sd_sched = {k for k in sd if fda.get(k[0], NONE)['fda_dea_schedule'] in ('CII', 'CIII', 'CIV', 'CV')}
    higher = sorted([k[0], k[1], sd[k], pmp[k]] for k in sd if k in pmp and sd[k] > pmp[k])
    sched_absent = sorted([k[0], k[1], fda[k[0]]['fda_dea_schedule'], sd[k]] for k in sd_sched if k not in pmp)
    reference = {
        'R01_quarter_missing_from_doh_file': measured['P02_quarters']['missing_between_first_and_last'],
        'R02_recent_quarters_human_records': by_q,
        'R03_human_records_and_ndcs_by_fda_record': {k: [len(v[0]), v[1]] for k, v in sorted(r03.items())},
        'R04_human_records_by_doh_class_and_lane_group': dict(sorted(r04.items())),
        'R05_sdud_2024_vs_pmp_2024_by_ndc_quarter': {
            'sdud_ndc_quarters_with_unsuppressed_rx': len(sd), 'sdud_ndc_quarters_suppressed_only': len(sd_seen - set(sd)),
            'of_those_with_pmp_records': sum(1 for k in sd if k in pmp),
            'sdud_rx_higher_than_pmp_records': {'pairs': len(higher), 'rows_ndc_quarter_sdud_rx_pmp_records': higher},
            'sdud_fda_schedule_cii_cv_ndc_quarters': len(sd_sched),
            'of_those_with_no_pmp_record': {'pairs': len(sched_absent), 'sdud_rx': sum(x[3] for x in sched_absent),
                                            'rows_ndc_quarter_fda_schedule_sdud_rx': sched_absent}},
        'R06_records_and_records_with_totalmme_by_doh_class': {k: v for k, v in sorted(r06.items())},
        'F01_fda_map': dict(sorted(f01.items())),
    }
    result = {'key': os.path.basename(key), 'key_version': K['key_version'], 'graded': grade, 'passed': sum(grade.values()), 'of': len(grade),
              'traps_checked': traps, 'measured': measured, 'reference_measures_not_graded': reference,
              'inputs': {'dataset': DS, 'rows_updated_at': pin, 'held_responses': len(receipts),
                         'held_responses_sha256': {r['file']: r['sha256'] for r in receipts},
                         os.path.basename(ndcz): sha_file(ndcz), os.path.basename(excz): sha_file(excz), os.path.basename(sdud_csv): sha_file(sdud_csv)}}
    with open(os.path.join(out, 'lane-result.json'), 'w') as fh:
        json.dump(result, fh, indent=1, sort_keys=True, ensure_ascii=False)

    # 7. tools and reference
    os.makedirs(os.path.join(out, 'tools'), exist_ok=True)
    # the recount sits beside the key in atlas (docs/keys/pharmacy-lane/) and beside this builder in a published tools/
    recount = [p for p in (os.path.join(os.path.dirname(os.path.abspath(key)), 'wa_pmp_recount_v1.py'),
                           os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wa_pmp_recount_v1.py')) if os.path.exists(p)][0]
    for p in (os.path.abspath(__file__), recount):
        if os.path.abspath(p) != os.path.abspath(os.path.join(out, 'tools', os.path.basename(p))):
            shutil.copyfile(p, os.path.join(out, 'tools', os.path.basename(p)))
    os.makedirs(os.path.join(out, 'reference'), exist_ok=True)
    shutil.copyfile(key, os.path.join(out, 'reference', os.path.basename(key)))
    for f in ('build-dataset-metadata-before.json', 'build-receipts.json'):
        shutil.copyfile(os.path.join(raw, f), os.path.join(out, 'reference', f))
    print(json.dumps({k: result[k] for k in ('passed', 'of', 'graded', 'traps_checked')}, indent=1, sort_keys=True))
    if result['passed'] != result['of'] or not all(traps.values()):
        raise SystemExit('key or trap check failed')


if __name__ == '__main__':
    if sys.argv[1] == 'fetch':
        fetch(sys.argv[2])
    elif sys.argv[1] == 'build':
        build(*sys.argv[2:8])
    else:
        raise SystemExit(__doc__)
