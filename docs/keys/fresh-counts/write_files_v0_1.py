#!/usr/bin/env python3
"""Writes the finished counts as small files. Usage: write_files_v0_1.py <down folder> <guide.json> <findings.json> <folder of old lists> <out folder>"""
import duckdb, json, sys, os, csv
DN, G, FN, OLD, OUT = sys.argv[1:6]; q = duckdb.connect(); g = json.load(open(G)); L = g['laws']; RUN = '2027-01-02'
q.sql(f"create table n as select * from read_csv('{DN}/items_newest_files.csv', all_varchar=true, header=true)")
q.sql(f"create table y as select * from read_csv('{DN}/items_by_year.csv', all_varchar=true, header=true)")
for t, sub in (('n', 'now'), ('y', 'by-year')):
    for (m, yr) in q.sql(f"select distinct measure, {'year' if t == 'y' else 'null'} from {t} order by 1,2").fetchall():
        w = f"measure='{m}'" + (f" and year='{yr}'" if yr else '')
        q.sql(f"copy (select * from {t} where {w} order by state,\"name\",event) to '{OUT}/{sub}/{m}{'-' + yr if yr else ''}.csv' (header)")
q.sql(f"copy (select measure, year, state, count(distinct number) homes, count(*) rows from y group by all order by 1,2,3) to '{OUT}/counts-by-year-and-state.csv' (header)")
q.sql(f"copy (select measure, state, count(distinct number) homes, count(*) rows from n group by all order by 1,2) to '{OUT}/counts-now-by-state.csv' (header)")
up_down = 'two runs that share no code gave the same homes'
M = [('R000', 'Cited for abuse or neglect, and for not reporting, on the same inspection', ['free', 'report2h']), ('R001', 'Abuse or neglect citations listed below actual harm', ['free', 'cat2']), ('R002', 'Cited for actual harm or immediate jeopardy', ['free', 'cat2', 'cat3', 'ij23']), ('R003', 'No plan to fix it on file', ['poc']), ('R004', 'Actual harm or immediate jeopardy, and no federal penalty shown', ['cat2', 'cat3']), ('R005', 'Same kind of problem at the next inspection, and a smaller fine (nearest fines compared)', ['higher', 'repeat']), ('R005t', 'Same kind of problem at the next inspection, and smaller fines in total', ['higher', 'repeat']), ('R006', 'More than 15 months between the last two full inspections', ['m15']), ('R007', "The 15-month date has passed with no newer full inspection in Medicare's file", ['m15']), ('R011', 'Fire safety citations for actual harm or immediate jeopardy', ['fire']), ('R013', 'Cited for immediate jeopardy', ['ij23']), ('R017', 'Homes that belong to a chain', []), ('R020a', "On Medicare's Special Focus Facility list", []), ('R020b', 'Candidates for the Special Focus Facility list', []),
     ('Y000', 'By year: cited for abuse or neglect, and for not reporting, on the same inspection', ['free', 'report2h']), ('Y002', 'By year: cited for actual harm or immediate jeopardy', ['free', 'cat2', 'cat3', 'ij23']), ('Y004', 'By year: fines', []), ('Y006', "By year: full inspections more than 15 months after that home's previous one", ['m15']), ('Y013', 'By year: cited for immediate jeopardy', ['ij23'])]
n = {m: (h, r) for m, h, r in q.sql("select measure,count(distinct number),count(*) from (select measure, number from n union all select measure, number from y) group by 1").fetchall()}
with open(f'{OUT}/measures.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow('measure question homes rows law_or_limit law_links run_date files_dated years_full years_partly years_not_covered check'.split())
    for m, t, ls in M:
        yr = m[0] == 'Y'
        full, part, no = ('2019 to 2025' if m != 'Y000' else '2019 to 2025', '2018 (homes closed before January 2019 are missing); 2026 (still being inspected and posted)' if m == 'Y000' else '2016 to 2018 (homes closed before January 2019 are missing); 2026 (still being inspected and posted)', 'before 2018 (these tags began 2017-11-28)' if m == 'Y000' else '2015 and earlier') if yr else ('', "about the last three years: each home's latest inspections only", 'earlier years')
        w.writerow([m, t, *n[m], '; '.join(('more than 15 months, ' if l == 'm15' else '') + L[l]['c'] for l in ls) or 'no law cited; this is a listing', '; '.join(L[l]['u'] for l in ls), RUN, 'Medicare monthly copies, January 2019 to December 2026' if yr else 'November 2026, released 2026-12-02', full, part, no, up_down])
F = json.load(open(FN))
WHY = {'R001': 'The old list left out one citation Medicare prints: level F, 2025-09-09. Why it was left out is not known.', 'R005': 'The old count skipped an inspection that had no citations, so it compared inspections that were not back to back.', 'R007': "The old count used the state's newest citation date. Its own wording says newest inspection of any kind, which is later.", 'R020': 'One candidate on Medicare\'s list was left out of the old count.'}
with open(f'{OUT}/old-and-new.csv', 'w', newline='') as f, open(f'{OUT}/old-and-new-homes-that-changed.csv', 'w', newline='') as f2:
    w = csv.writer(f); w.writerow('measure question old_homes new_homes change reason'.split()); w2 = csv.writer(f2); w2.writerow('measure change state number name reason'.split())
    for m, t, _ in M:
        if m[0] == 'Y' or m in ('R005t', 'R020b'): continue
        mm = 'R020' if m == 'R020a' else m; i = int(mm[1:]); sel = "measure in ('R020a','R020b')" if mm == 'R020' else f"measure='{m}'"
        new = {a: (b, c) for a, b, c in q.sql(f"select distinct number,state,\"name\" from n where {sel}").fetchall()}
        old, oldn = {}, {}
        for r in F:
            if r[1] == i and r[0] != 'us':
                oldn[r[0]] = r[3] or 0
                for x in json.load(open(f'{OLD}/{r[0]}.json'))[0].get(r[4], []): old[x[2]] = (r[0].upper(), x[0])
        us = [r[3] for r in F if r[1] == i and r[0] == 'us']; tot = us[0] if us and us[0] else sum(oldn.values())
        t = "Homes on Medicare's special watch list (on the list, or candidates)" if mm == 'R020' else t
        w.writerow([mm, t, tot, len(new), len(new) - tot, WHY.get(mm, '') if len(new) != tot or mm in WHY else 'no change'])
        print(mm, 'place sum', sum(oldn.values()), 'us', us, 'old named', len(old), 'used', tot, 'new', len(new), 'in', sorted(set(new) - set(old))[:5] if old else '', 'out', sorted(set(old) - set(new))[:9])
        if old and len(new) != tot:
            for k in sorted(set(new) - set(old)): w2.writerow([mm, 'added', *(new[k][0], k, new[k][1]), 'not named in the old list' if mm == 'R020' and k != '105762' else WHY[mm]])
            for k in sorted(set(old) - set(new)): w2.writerow([mm, 'removed', old[k][0], k, old[k][1], WHY[mm]])
