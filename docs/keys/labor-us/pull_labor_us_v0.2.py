#!/usr/bin/env python3
"""Pull every row behind US_LABOR_KEY_v0.2 from the DOL Open Data API. Writes files only; touches no database.
  DOL_API_KEY=... python3 pull_labor_us_v0.2.py OUT_DIR
whd_all.json   every WHD_enforcement row
insp_all.json  every OSHA_inspection row with insp_type M (fatality or catastrophe)
viol_all.json  every OSHA_violation row of those inspections
meta/          DOL's own description of every field in the three tables
One request at a time, each page starting after the last ID of the one before. Asking for violations by lists of
inspection numbers made DOL answer 502 and then 429 (2027-01-02); reading the table in ID order did not. A page that
fills up may cut an ID in half, so its last ID is dropped and read again on the next page."""
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib
base = importlib.import_module('pull_labor_us_sample_v0.1')
INSP = ('activity_nr,reporting_id,estab_name,site_address,site_city,site_state,site_zip,owner_type,naics_code,sic_code,insp_type,'
        'insp_scope,why_no_insp,nr_in_estab,open_date,close_conf_date,close_case_date,load_dt')
VIOL = ('activity_nr,citation_id,delete_flag,standard,viol_type,issuance_date,abate_date,abate_complete,current_penalty,'
        'initial_penalty,contest_date,final_order_date,gravity,load_dt')


def read_in_order(agency, table, idf, fields, after, until=None, also=None, limit=7000, keep=lambda r: True):
    rows = []
    while until is None or after < until:
        where = base.cond(idf, 'gt', after)
        page = base.get(agency, table, tries=9, limit=limit, sort='asc', sort_by=idf, fields=fields,
                        filter_object=json.dumps({'and': [where, also]} if also else where))
        if not page:
            break
        last = page[-1][idf]
        if len(page) == limit:
            if page[0][idf] == last:
                raise SystemExit(f'{table}: one ID fills a whole page at {last}')
            page = [r for r in page if r[idf] < last]
            after = last - 1
        else:
            after = last
        rows += [r for r in page if keep(r)]
        time.sleep(2)
    return rows


def main(out):
    os.makedirs(out, exist_ok=True)
    def save(name, rows):
        with open(os.path.join(out, name), 'w') as f:
            json.dump(rows, f)
        print(name, len(rows))
    save('whd_all.json', read_in_order('WHD', 'enforcement', 'case_id', base.WHD_FIELDS, 0))
    insp = read_in_order('OSHA', 'inspection', 'activity_nr', INSP, 0, also=base.cond('insp_type', 'eq', 'M'))
    save('insp_all.json', insp)
    want = {r['activity_nr'] for r in insp}
    save('viol_all.json', read_in_order('OSHA', 'violation', 'activity_nr', VIOL, min(want) - 1, until=max(want),
                                        limit=10000, keep=lambda r: r['activity_nr'] in want))

    os.makedirs(os.path.join(out, 'meta'), exist_ok=True)
    for agency, table in (('WHD', 'enforcement'), ('OSHA', 'inspection'), ('OSHA', 'violation')):
        url = f'https://apiprod.dol.gov/v4/get/{agency}/{table}/json/metadata?X-API-KEY=' + os.environ['DOL_API_KEY']
        try:
            body = json.loads(urllib.request.urlopen(url, timeout=60).read())
        except OSError as e:
            raise SystemExit(f'{agency}/{table} metadata failed: {getattr(e, "code", type(e).__name__)}') from None
        with open(os.path.join(out, 'meta', f'meta_{agency}_{table}.json'), 'w') as f:
            json.dump(body, f)


if __name__ == '__main__':
    main(sys.argv[1])
