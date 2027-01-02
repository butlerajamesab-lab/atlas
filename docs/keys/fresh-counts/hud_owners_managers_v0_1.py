#!/usr/bin/env python3
"""Two counts of owners and managers of subsidized housing, and the named rows. Usage: ... <props.csv> <out folder>"""
import csv, collections, duckdb, os, sys
P, O = sys.argv[1:3]; os.makedirs(O, exist_ok=True); q = duckdb.connect()
q.sql(f"create table t as select row_number() over ()+1 r, * from read_csv('{P}', all_varchar=true, header=true, parallel=false)")
R = list(csv.DictReader(open(P, newline='')))
for m, n, pre, org, per, w in (('R055', 'owner_participant_id', 'owner', 'owner_organization_name', 'owner_individual_full_name', 'owners'), ('R056', 'mgmt_agent_participant_id', 'mgmt_agent', 'mgmt_agent_org_name', 'mgmt_agent_full_name', 'managers')):
    d = collections.defaultdict(set); s = collections.defaultdict(set)
    for r in R:
        if r[n] not in ('', '0'): d[r['state_code'], r[n]].add(r['property_id']); s[r[n]].add(r['state_code'])
    up = {k for k, v in d.items() if len(v) > 1}; upx = {k for k, v in s.items() if len(v) > 1}
    q.sql(f"create or replace table g as select state_code st, {n} id from t where {n}<>'0' group by 1,2 having count(distinct property_id)>1")
    q.sql(f"create or replace table x as select {n} id, count(distinct state_code) states, string_agg(distinct state_code, ' ' order by state_code) which from t where {n}<>'0' group by 1 having count(distinct state_code)>1")
    print(m, 'up', len(up), 'down same', up == set(q.sql('select st,id from g').fetchall()), 'in two or more states', len(upx), upx == {a[0] for a in q.sql('select id from x').fetchall()})
    cols = f"t.{n} {w[:-1]}_number, coalesce(nullif(trim(t.{org}),''), t.{per}) {w[:-1]}_name, t.{pre}_address_line1 {w[:-1]}_address, t.{pre}_city_name {w[:-1]}_city, t.{pre}_state_code {w[:-1]}_state, t.state_code property_state, t.property_id, t.property_name_text property_name, t.address_line1_text property_address, t.city_name_text property_city, t.zip_code property_zip, t.property_total_unit_count units, 'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx' source_file, t.r source_row"
    q.sql(f"copy (select '{m}' measure, {cols} from t join g on g.st=t.state_code and g.id=t.{n} order by t.state_code, 3, t.property_name_text) to '{O}/{m}-{w}-with-two-or-more-in-a-state.csv' (header)")
    q.sql(f"copy (select 'R092' measure, x.states states, x.which which_states, {cols} from t join x on x.id=t.{n} order by x.states desc, 5, t.state_code) to '{O}/R092-{w}-in-two-or-more-states.csv' (header)")
