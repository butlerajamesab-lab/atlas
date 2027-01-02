"""Args: results folder, output csv. Year and state counts of lists already counted, two ways."""
import csv, gzip, re, sys, collections, duckdb
D, O = sys.argv[1:3]; csv.field_size_limit(10**9); M = 'medicines-and-psychiatric/'
L = [('R028', M + 'R028-psychiatric-hospitals-ended-over-health-and-safety.csv', 'source_text', 'state', r'TRMNTN_EXPRTN_DT: (\d{4})'), ('R034', M + 'R034-excluded-and-in-2024-drug-data.csv', 'exclusion_date', 'state', r'^(\d{4})'), ('R093', 'prescribers/R093-excluded-in-one-state-on-file-in-another.csv', 'exclusion_date', 'list_state', r'^(\d{4})'),
 ('R040', 'water/R040-federal-orders-at-systems-with-open-violations.csv', 'final_order_issued', 'state_program', r'(\d{4})'), ('R044', 'water/R044-permits-marked-expired.csv', 'end_date_printed', 'state', r'(\d{4})$'), ('R048', 'housing-scores/R048-scored-30-or-less.csv', 'newest_date', 'state', r'^(\d{4})'), ('R049', 'housing-scores/R049-two-failing-scores-in-a-row.csv', 'newest_date', 'state', r'^(\d{4})'), ('R051 multifamily', 'housing-scores/R051-exactly-59.csv', 'newest_date', 'state', r'^(\d{4})'),
 ('R052', 'courts/R052-R053-federal-accommodation-cases.csv.gz', 'filed', 'state', r'(\d{4})$'), ('R053', 'courts/R052-R053-federal-accommodation-cases.csv.gz', 'filed', 'state', r'(\d{4})$'), ('R054', 'housing-other/R054-firms-HUD-has-barred.csv', 'Active Date', 'State / Province', r'^(\d{4})'),
 ('R057 CFPB complaints', 'housing-other/R057-mortgage-complaints.csv.gz', 'received', 'state', r'^(\d{4})'), ('R057 WA Attorney General', 'housing-other/R057-WA-attorney-general-mortgage-complaints.csv', 'openedyear', None, r'^(\d{4})')]
w = csv.writer(open(O, 'w', newline='')); w.writerow(['question', 'state', 'year_printed_on_the_record', 'records'])
for q, f, c, s, rx in L:
    rows = csv.DictReader(gzip.open(D + '/' + f, 'rt', encoding='utf-8-sig') if f.endswith('gz') else open(D + '/' + f, encoding='utf-8-sig')); up = collections.Counter()
    for r in rows:
        if q == 'R053' and r['measure'] != 'R053' and 'R053' not in r['measure'] and r['jurisdiction_code'] != '1': continue
        m = re.search(rx, r[c] or ''); up[((r[s] or '') if s else 'WA', m[1] if m else 'not printed')] += 1
    wh = "where jurisdiction_code='1'" if q == 'R053' else ''; st = f'coalesce("{s}",\'\')' if s else "'WA'"
    dn = {(a, b): n for a, b, n in duckdb.sql(f"select {st}, coalesce(nullif(regexp_extract(coalesce(\"{c}\",''), '{rx}', 1),''),'not printed'), count(*) from read_csv('{D}/{f}', all_varchar=true, header=true, quote='\"', escape='\"', strict_mode=false) {wh} group by 1,2").fetchall()}
    y = collections.Counter(); [y.update({b: n}) for (a, b), n in up.items()]; print(q, sum(up.values()), 'AGREE' if dict(up) == dn else ('DIFFER', sum(dn.values()))); print('   ', ' '.join(f'{k}:{v}' for k, v in sorted(y.items())[-26:])); w.writerows([q, a, b, n] for (a, b), n in sorted(up.items()))
