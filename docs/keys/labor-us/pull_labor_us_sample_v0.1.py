#!/usr/bin/env python3
"""Pull the rows behind US_LABOR_SAMPLE_KEY_v0.1 from the DOL Open Data API. Writes files only; touches no database.

  DOL_API_KEY=... python3 pull_labor_us_sample_v0.1.py OUT_DIR

whd2024.json  every WHD_enforcement row whose findings_end_date falls in calendar 2024, all states
insp.json     OSHA_inspection rows: insp_type M, opened 2024-01-01 to 2024-03-31, in the 23 states listed in FED
viol.json     every OSHA_violation row for those inspections
The key is read from the environment, sent as the X-API-KEY query parameter, and never printed.
DOL reloads these files, so a later pull can differ from the sha256 values pinned in the key.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

WHD_FIELDS = ('case_id,trade_nm,legal_name,street_addr_1_txt,cty_nm,st_cd,zip_cd,naic_cd,naics_code_description,cmp_assd,'
              'bw_atp_amt,ee_atp_cnt,findings_start_date,findings_end_date,flsa_repeat_violator,flsa_bw_atp_amt,'
              'flsa_ee_atp_cnt,flsa_mw_bw_atp_amt,flsa_ot_bw_atp_amt,flsa_cmp_assd_amt,flsa_cl_violtn_cnt,'
              'flsa_cl_minor_cnt,flsa_cl_cmp_assd_amt,load_dt')
FED = 'AL AR CO DE FL GA ID KS LA MS MO MT NE NH ND OH OK PA RI SD TX WV WI'.split()


def get(agency, endpoint, tries=6, **params):
    key = os.environ['DOL_API_KEY']
    url = f'https://apiprod.dol.gov/v4/get/{agency}/{endpoint}/json?' + urllib.parse.urlencode({**params, 'X-API-KEY': key})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                if r.status == 204:
                    return []
                body = json.loads(r.read())
                return body if isinstance(body, list) else body['data']
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                time.sleep(3 * 2 ** attempt)
                continue
            raise SystemExit(f'{agency}/{endpoint} answered HTTP {e.code}') from None


def pull_all(agency, endpoint, sort_by, where, **extra):
    rows = []
    while True:
        page = get(agency, endpoint, limit=5000, offset=len(rows), sort='asc', sort_by=sort_by,
                   filter_object=json.dumps(where), **extra)
        if not page:
            return rows
        rows += page


def cond(field, operator, value):
    return {'field': field, 'operator': operator, 'value': value}


def main(out):
    os.makedirs(out, exist_ok=True)
    whd = pull_all('WHD', 'enforcement', 'case_id', {'and': [
        cond('findings_end_date', 'gt', '2023-12-31'), cond('findings_end_date', 'lt', '2025-01-01')]}, fields=WHD_FIELDS)
    insp = pull_all('OSHA', 'inspection', 'activity_nr', {'and': [
        cond('insp_type', 'eq', 'M'), cond('open_date', 'gt', '2023-12-31'), cond('open_date', 'lt', '2024-04-01'),
        cond('site_state', 'in', FED)]})
    ids = [r['activity_nr'] for r in insp]
    viol = []
    for i in range(0, len(ids), 100):
        viol += pull_all('OSHA', 'violation', 'activity_nr', cond('activity_nr', 'in', ids[i:i + 100]))
    for name, rows in (('whd2024', whd), ('insp', insp), ('viol', viol)):
        with open(os.path.join(out, name + '.json'), 'w') as f:
            json.dump(rows, f)
        print(name, len(rows))


if __name__ == '__main__':
    main(sys.argv[1])
