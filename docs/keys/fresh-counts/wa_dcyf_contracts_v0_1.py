"""Args: dir holding fy2023.csv to fy2026.csv. Row by row, then SQL. Prints counts only, never a contractor name."""
import sys, csv, re, decimal, duckdb
D = sys.argv[1]; csv.field_size_limit(10**9); bad = {}
def cents(x, y):
    t = re.sub(r'[$,\s]', '', x or ''); n = t.startswith('('); t = t.strip('()')
    if t in ('', '-', '-0'): return 0
    if not re.fullmatch(r'-?\d*\.?\d+(E\+?\d+)?|\d+\.', t): bad.setdefault(y, []).append(x); return 0
    c = int((decimal.Decimal(t) * 100).to_integral_value(decimal.ROUND_HALF_UP)); return -c if n else c
for y in (2023, 2024, 2025, 2026):
    R = [r for r in csv.DictReader(open(f'{D}/fy{y}.csv', encoding='utf-8')) if r['agency_number_agency_name'].startswith('307')]; N = [r for r in R if r['purpose_of_the_contract'].startswith('NB ')]
    up = (len(R), sum(bool(r['purpose_of_the_contract_1'].strip()) for r in R), sum(bool(r['statewide_vendor_number'].strip()) for r in R), len(N), sum(cents(r['cost_of_contract'], y) for r in N))
    c = "regexp_replace(coalesce(cost_of_contract,''),'[$, ]','','g')"
    dn = tuple(duckdb.sql(f"""with t as (select *, {c} c from read_csv('{D}/fy{y}.csv', all_varchar=true) where starts_with(agency_number_agency_name,'307')), v as (select *, case when c like '(%' then -1 else 1 end * coalesce(try_cast(replace(replace(c,'(',''),')','') as double),0) m from t)
      select count(*), count(*) filter (trim(purpose_of_the_contract_1)<>''), count(*) filter (trim(statewide_vendor_number)<>''), count(*) filter (starts_with(purpose_of_the_contract,'NB ')), cast(round(100*coalesce(sum(m) filter (starts_with(purpose_of_the_contract,'NB ')),0)) as bigint) from v""").fetchall()[0])
    print(y, dict(rows=up[0], with_description=up[1], with_vendor_number=up[2], provider_rows=up[3], provider_net=up[4] / 100), 'AGREE' if up == dn else ('DIFFER', dn), 'unread', len(bad.get(y, [])))
