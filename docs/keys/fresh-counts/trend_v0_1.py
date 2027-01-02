#!/usr/bin/env python3
"""National trend table. Usage: trend_v0_1.py <down.json> <parquet folder> <out csv>. Late share uses only inspections whose previous one is known."""
import csv, json, sys, duckdb
d = json.load(open(sys.argv[1])); Y = d['yearly']
base = dict(duckdb.sql(f"select year(d)::varchar, count(*) from (select d, lag(d) over (partition by ccn order by d) p from (select distinct ccn, left(date,10)::date d from read_parquet('{sys.argv[2]}/sum_*.parquet') where date<>'')) where p is not null group by 1").fetchall())
with open(sys.argv[3], 'w', newline='') as f:
    w = csv.writer(f); w.writerow('year full_inspections with_a_known_previous_one more_than_15_months_after_it share_late homes_with_harm_or_jeopardy homes_with_immediate_jeopardy homes_cited_for_abuse_and_not_reporting fines fine_dollars homes_fined coverage'.split())
    for y in map(str, range(2016, 2027)):
        l = len(Y['Y006'][y]); a = d['fines'][y]
        w.writerow([y, d['inspections_by_year'][y], base[y], l, f'{l / base[y]:.0%}', len(Y['Y002'][y]), len(Y['Y013'][y]), len(Y['Y000'].get(y, [])) if int(y) >= 2018 else 'tags began 2017-11-28', a[0], round(a[1]), a[2],
                    'partly: homes closed before January 2019 are missing' if int(y) < 2019 else 'partly: still being inspected and posted' if y == '2026' else 'full; most full inspections were paused from March 2020' if y in ('2020', '2021') else 'full'])
