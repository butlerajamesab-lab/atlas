# National per-state pulls for the housing lane: the same CFPB and HMDA reads used for Washington, run for each jurisdiction.
import csv, io, json, os, sys, time, urllib.request
OUT = sys.argv[1]; STS = sys.argv[2].split(',')
AGG = json.load(open(sys.argv[3]))  # CFPB product=Mortgage aggregation (state counts at retrieval)
cnt = {b['key']: b['doc_count'] for b in AGG['aggregations']['state']['state']['buckets']}
UA = {'User-Agent': 'Mozilla/5.0'}
def get(url, tries=6):
    # curl, the client used for the Washington pull (this site answers 403 to Python's own HTTP client)
    import subprocess
    for t in range(tries):
        r = subprocess.run(['curl', '-s', '-f', '-m', '600', '-A', 'Mozilla/5.0', url], capture_output=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout
        err = f'curl exit {r.returncode}'; time.sleep(5 * (t + 1))
    raise SystemExit(f'FAILED {url}: {err}')
base = 'https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/'
log = open(os.path.join(OUT, 'pull_log.jsonl'), 'a')
for st in STS:
    lo = st.lower()
    # CFPB
    f = os.path.join(OUT, f'cfpb_{lo}_mortgage.csv')
    if not os.path.exists(f):
        n = cnt.get(st, 0)
        if n <= 20000:
            urls = [f'{base}?state={st}&product=Mortgage&format=csv&no_aggs=true&size=20000']
        else:
            urls = [f'{base}?state={st}&product=Mortgage&format=csv&no_aggs=true&size=20000&date_received_min={y}-01-01&date_received_max={y + 1}-01-01'
                    for y in range(2011, 2027)]
        header, rows, seen = None, [], set()
        for u in urls:
            txt = get(u).decode('utf-8-sig')
            rd = csv.reader(io.StringIO(txt)); h = next(rd, None)
            if h is None: continue
            header = header or h
            assert h == header, (st, h)
            part = list(rd)
            if len(part) >= 20000: raise SystemExit(f'chunk at cap for {st}: {u}')
            for r in part:
                if r and r[-1] not in seen: seen.add(r[-1]); rows.append(r)
            time.sleep(1)
        buf = io.StringIO(); w = csv.writer(buf, lineterminator='\n'); w.writerow(header); w.writerows(rows)
        open(f + '.part', 'w', encoding='utf-8').write(buf.getvalue()); os.replace(f + '.part', f)
        log.write(json.dumps({'state': st, 'file': os.path.basename(f), 'rows': len(rows), 'agg_count': n, 'urls': urls,
                              'retrieved': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}) + '\n'); log.flush()
    # HMDA
    for yr in ('2024', '2025'):
        for kind, u in (('filers', f'https://ffiec.cfpb.gov/v2/data-browser-api/view/filers?states={st}&years={yr}'),
                        ('agg', f'https://ffiec.cfpb.gov/v2/data-browser-api/view/aggregations?states={st}&years={yr}&actions_taken=1,2,3,4,5,6,7,8')):
            f = os.path.join(OUT, f'hmda_{kind}_{lo}_{yr}.json')
            if os.path.exists(f): continue
            data = get(u); json.loads(data)
            open(f + '.part', 'wb').write(data); os.replace(f + '.part', f)
            log.write(json.dumps({'state': st, 'file': os.path.basename(f), 'url': u, 'bytes': len(data),
                                  'retrieved': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}) + '\n'); log.flush()
            time.sleep(0.5)
    print(st, 'done', flush=True)
print('ALL DONE', flush=True)
