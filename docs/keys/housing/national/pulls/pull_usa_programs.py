# USAspending FY2025 direct payments for HUD's project-based rental assistance programs, nationwide.
# Joined to contracts later by award-ID prefix (contract number + '-'), never by place of performance.
import json, sys, time, urllib.request
OUT = sys.argv[1]
F = ["Award ID", "Recipient Name", "Recipient UEI", "Award Amount", "Total Outlays", "Place of Performance State Code", "Awarding Agency", "generated_internal_id"]
PROGS = ['14.195', '14.157', '14.181', '14.856']
TP = [{"start_date": "2024-10-01", "end_date": "2025-09-30"}]
def post(url, body):
    for t in range(6):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=180))
        except Exception as e:
            err = e; time.sleep(4 * (t + 1))
    raise SystemExit(f'FAILED {body}: {err}')
out = open(OUT, 'w'); meta = {}
for p in PROGS:
    flt = {"program_numbers": [p], "award_type_codes": ["06", "10"], "time_period": TP}
    n = post("https://api.usaspending.gov/api/v2/search/spending_by_award_count/", {"filters": flt})['results']['direct_payments']
    got, page = 0, 1
    while got < n:
        d = post("https://api.usaspending.gov/api/v2/search/spending_by_award/",
                 {"filters": flt, "fields": F, "sort": "Award ID", "order": "asc", "limit": 100, "page": page})
        rs = d.get('results', [])
        if not rs: break
        for x in rs: out.write(json.dumps({"program": p, **{k: x.get(k) for k in F}}) + "\n")
        got += len(rs); page += 1
        if page % 25 == 0: print(p, got, n, flush=True)
    meta[p] = {'count_at_start': n, 'rows_read': got}
    print(p, 'done', got, n, flush=True)
out.close()
json.dump({'programs': meta, 'filters': {'award_type_codes': ['06', '10'], 'time_period': TP}, 'fields': F,
           'retrieved': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}, open(OUT + '.meta.json', 'w'), indent=1)
print('ALL DONE', flush=True)
