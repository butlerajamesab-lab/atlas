# For each property on HUD's Section 8 file with a published score of 30 or less: every USAspending award on its
# contract numbers (all years, award ID beginning with the contract number + '-') and each award's transactions.
# Same reads as the Washington file usa_WA19Q001002_all_years.json.
import json, os, sys, time, urllib.request
from python_calamine import CalamineWorkbook
IN, OUT, WORKER, NW = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
def sheet(p):
    rows = CalamineWorkbook.from_path(os.path.join(IN, p)).get_sheet_by_index(0).to_python(); h = [str(x).strip() for x in rows[0]]
    return [dict(zip(h, r)) for r in rows[1:]]
def ident(v):
    if v is None or v == '': return ''
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    return str(v).strip()
props = {ident(p['property_id']) for p in sheet('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx')}
low = {ident(r['PROPERTY_ID']) for r in sheet('multifamily_physical_inspection_scores_04082026.xlsx') if float(r['INSPECTION_SCORE']) <= 30}
cons = sorted({str(c['contract_number']).strip() for c in sheet('MF-Assistance-Sec8-Contracts1.xlsx') if ident(c['property_id']) in (low & props)})
mine = [c for i, c in enumerate(cons) if i % NW == WORKER]
print('contracts', len(cons), 'mine', len(mine), flush=True)
def post(url, body):
    for t in range(6):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=180))
        except Exception as e:
            err = e; time.sleep(4 * (t + 1))
    raise SystemExit(f'FAILED {url} {body}: {err}')
F = ["Award ID", "Recipient Name", "Recipient UEI", "Award Amount", "Total Outlays"]
for c in mine:
    f = os.path.join(OUT, f'usa_{c}_all_years.json')
    if os.path.exists(f): continue
    awards, page = [], 1
    while True:
        d = post("https://api.usaspending.gov/api/v2/search/spending_by_award/",
                 {"filters": {"keywords": [c], "award_type_codes": ["06", "10"], "time_period": [{"start_date": "2007-10-01", "end_date": "2026-12-20"}]},
                  "fields": F, "sort": "Award ID", "order": "asc", "limit": 100, "page": page})
        rs = d.get('results', [])
        awards += [x for x in rs if str(x.get('Award ID', '')).startswith(c + '-')]
        if len(rs) < 100: break
        page += 1
    awards.sort(key=lambda x: x['Award ID'])
    tx = []
    for a in awards:
        pg = 1
        while True:
            d = post("https://api.usaspending.gov/api/v2/transactions/", {"award_id": a['generated_internal_id'], "limit": 100, "page": pg, "sort": "action_date", "order": "asc"})
            for t in d.get('results', []):
                tx.append({"award_id": a['Award ID'], "action_date": t.get('action_date'), "federal_action_obligation": t.get('federal_action_obligation'),
                           "action_type_description": t.get('action_type_description')})
            if not d.get('page_metadata', {}).get('hasNext'): break
            pg += 1
    json.dump({"awards": awards, "transactions": tx}, open(f + '.part', 'w'), indent=1); os.replace(f + '.part', f)
    print(c, len(awards), len(tx), flush=True)
print('ALL DONE', flush=True)
