#!/usr/bin/env python3
"""Rule down, in SQL. Writes named rows and by-year tables, never the inspectors' narrative. Usage: ... <h.csv without narrative> <key> <out folder>"""
import duckdb, json, os, sys
H, K, O = sys.argv[1:4]; os.makedirs(O, exist_ok=True); q = duckdb.connect()
tags = "','".join(json.load(open(K))['drug_tags'])
q.sql(f"create table h as select * from read_csv('{H}', all_varchar=true, header=true)")
for m, w, n in (('R023', f"\"Deficiency Tag\" in ('{tags}')", 'hospitals-cited-under-drug-rules'), ('R029', "contains(\"Hospital Subtype\",'Psychiatric') and \"Deficiency Tag\" between 'A0154' and 'A0214'", 'psychiatric-hospitals-cited-over-restraint-or-seclusion')):
    q.sql(f"""create table {m} as select '{m}' measure, left("Survey Date",4) as "year", "State/Territory" "state", 'cms_ccn' number_type, CCN number, "Facility Name" "name", "Hospital Subtype" kind, "Street Address" address, City city, ZIP zip, "Survey Date" event, "Survey Type" survey_type, "Survey Event ID" survey_id, "Deficiency Tag" tag, "Deficiency Tag Type" tag_type, "Deficiency Description" source_text, 'Hospital 2567 workbook, built 2026-12-30' source_file, source_row from h where {w}""")
    print(m, q.sql(f"select count(distinct number), count(*), count(distinct number) filter (\"state\"='WA'), count(*) filter (\"state\"='WA') from {m}").fetchall())
    q.sql(f"copy (select * from {m} order by \"state\", \"name\", event) to '{O}/{m}-{n}.csv' (header)")
    q.sql(f"""copy (select y as "year", (select count(distinct CCN) from h where left("Survey Date",4)=y) hospitals_with_any_report, count(distinct number) hospitals_cited, count(number) citations from (select distinct left("Survey Date",4) y from h) left join {m} on "year"=y group by 1 order by 1) to '{O}/{m}-by-year.csv' (header)""")
    q.sql(f"copy (select \"year\", \"state\", count(distinct number) hospitals_cited, count(*) citations from {m} group by 1,2 order by 2,1) to '{O}/{m}-by-year-and-state.csv' (header)")
