"""R058 and R047. Up: csv row by row. Down: DuckDB. Args: work dir, output dir."""
import csv, sys, re, json, subprocess, collections, datetime as D, duckdb
W, O = sys.argv[1:3]; q = duckdb.connect(); R = lambda p: csv.DictReader(open(p, encoding='utf-8', errors='replace', newline=''))
C = lambda p: f"read_csv('{p}',header=true,all_varchar=true,quote='\"',escape='\"',ignore_errors=true)"
con = {r['contract_number'].strip(): r['property_id'] for r in R(W + '/hud2/con.csv')}; pr = {r['property_id']: (r['state_code'], r['property_name_text'], r['city_name_text']) for r in R(W + '/hud2/props.csv')}
L = collections.Counter(map(len, con)); print('contract lengths', L)
aw = collections.defaultdict(set)
for r in R(W + '/usa/f26.csv'):
    p = pr.get(con.get(r['award_id_fain'][:11]))
    if p: aw[r['award_id_fain'], p[0]].add(r['primary_place_of_performance_code'][:2])
tot = collections.Counter(s for _, s in aw); up = {k for k, v in aw.items() if v - {k[1]}}; us = collections.Counter(s for _, s in up)
q.sql(f"""create table a as select f.award_id_fain n, p.state_code ps, left(f.primary_place_of_performance_code,2) pop, p.property_name_text, p.city_name_text, p.property_id, f.recipient_name, f.recipient_uei, f.primary_place_of_performance_city_name pc, f.primary_place_of_performance_state_name pn, f.federal_action_obligation amt, f.action_date d
 from {C(W+'/usa/f26.csv')} f join {C(W+'/hud2/con.csv')} c on trim(c.contract_number)=left(f.award_id_fain,11) join {C(W+'/hud2/props.csv')} p using(property_id)""")
dn = {tuple(x) for x in q.sql("select distinct n, ps from a where coalesce(pop,'')<>ps").fetchall()}
print('R058', len(up), len(dn), 'AGREE' if up == dn else 'DIFFER', 'awards', len(aw), 'WA', us['WA'], 'of', tot['WA'], collections.Counter(x for k in up if k[1] == 'WA' for x in aw[k]))
q.sql(f"copy (select 'R058' measure, 2026 \"year\", ps state, 'federal award number' number_type, n \"number\", any_value(property_name_text) \"name\", any_value(city_name_text) city, any_value(property_id) hud_property_id, any_value(recipient_name) recipient, any_value(recipient_uei) uei, string_agg(distinct pn||' ('||coalesce(pc,'')||')', '; ') place_printed_on_award, round(sum(amt::double),2) obligated_fy2026, 'FY2026_086_Assistance_Full_20261211' source_file from a where coalesce(pop,'')<>ps group by ps,n order by 3,5) to '{O}/housing-other/R058-awards-listed-in-another-state.csv' (header)")
# R047
def pdf(p):
    t = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True).stdout
    return {m[1]: (int(m[2].replace(',', '')), int(m[3].replace(',', ''))) for m in re.finditer(r'^\s*\d+\s+([A-Z]{2})\s+([\d,]+)\s+([\d,]+)\s+[\d.]+%', t, re.M)}
ref = {'state': pdf(W + '/bk/npdes-state-individual-permit-backlog_0.pdf'), 'EPA': pdf(W + '/bk/npdes-epa-existing-individual-permit-backlog.pdf')}
F = D.date(2026, 12, 20); n, b = collections.Counter(), collections.Counter()
for r in R(W + '/epa/ICIS_PERMITS.csv'):
    if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0' and r['PERMIT_STATUS_CODE'] in ('EFF', 'ADC', 'EXP'):
        k = (r['EXTERNAL_PERMIT_NMBR'][:2], {'EP6': 'EPA', 'ST6': 'state'}.get(r['AGENCY_TYPE_CODE'], 'another body')); n[k] += 1
        if r['PERMIT_STATUS_CODE'] != 'EFF' and r['EXPIRATION_DATE']:
            m, d, y = r['EXPIRATION_DATE'].split('/'); b[k] += (F - D.date(int(y), int(m), int(d))).days > 180
dn = {(s, i): (x, y) for s, i, x, y in q.sql(f"""select left(EXTERNAL_PERMIT_NMBR,2), case AGENCY_TYPE_CODE when 'EP6' then 'EPA' when 'ST6' then 'state' else 'another body' end, count(*), count(*) filter (where PERMIT_STATUS_CODE<>'EFF' and strptime(nullif(EXPIRATION_DATE,''),'%m/%d/%Y')::date < date '2026-12-20' - 180)
 from {C(W+'/epa/ICIS_PERMITS.csv')} where PERMIT_TYPE_CODE='NPD' and VERSION_NMBR='0' and PERMIT_STATUS_CODE in ('EFF','ADC','EXP') group by 1,2""").fetchall()}
print('R047', 'AGREE' if {k: (n[k], b[k]) for k in n} == dn else 'DIFFER', len(dn)); far = []
with open(O + '/water/R047-EPA-backlog-report-beside-its-file.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow('measure,state,issued_by,epa_report_permits_2025_10_01,epa_report_backlogged,file_permits_2026_12_20,file_past_180_days'.split(','))
    for i in [*ref, 'another body']:
        for s in sorted(set(ref.get(i, {})) | {k[0] for k in n if k[1] == i}):
            e, c = ref.get(i, {}).get(s, ('', '')), (n[s, i], b[s, i]); w.writerow(['R047', s, i, *e, *c])
            if i == 'state' and e[0] and abs(c[0] - e[0]) >= 10 and abs(c[0] - e[0]) > .1 * e[0]: far.append((s, e, c))
print('WA', ref['state']['WA'], n['WA', 'state'], b['WA', 'state'], ref['EPA'].get('WA'), n['WA', 'EPA'], b['WA', 'EPA']); print('far', len(far), far, 'US report', [tuple(map(sum, zip(*v.values()))) for v in ref.values()], 'file', sum(v for k, v in n.items() if k[1] == 'state'), sum(v for k, v in b.items() if k[1] == 'state'))
json.dump({k: v for k, v in us.items()}, open(W + '/r058.json', 'w'))
F0 = json.load(open(W + '/reader/findings.json')); old = {r[0].upper(): r[3] for r in F0 if r[1] == 58 and r[0] != 'us'}; print('old sum', sum(old.values()), {s: (old.get(s), us[s]) for s in set(old) | set(us) if old.get(s, 0) != us[s]})
