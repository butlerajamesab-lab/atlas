#!/usr/bin/env python3
"""Registry file 36 (housing, the 51 fourth-version state slices), in a compact form that is short enough to run by hand.
Reads the intended rows made by make_registry_sql_housing_names.py --only states, so the values have one source. The same guards hold, stated by pattern:
the SQL raises (and rolls back) unless the housing rows before it are the rows read just before; the 51 rows it adds and the 51 it supersedes equal
two checksums computed here, outside the database; every other row of the table is unchanged; and the live file ends on the dry run's fingerprint.
Usage: python3 -I make_registry_sql_36_housing_states.py <intended-rows json> <out_dir> [<fingerprint from the dry run>]"""
import hashlib, json, sys
J = json.load(open(sys.argv[1])); OUT = sys.argv[2]; FP = sys.argv[3] if len(sys.argv) > 3 else None
R = sorted(J['rows'], key=lambda r: r['name']); B = J['before']; T = J['text']['sl']
assert len(R) == 51 and all(r['kind'] == 'sl' and r['files'] == 7 and r['ver'] == 'v4' and r['st'] == 'current' and r['name'] == r['name'][:2] + '-housing-federal-2026-12-v4'
                            and r['sup'] == r['name'][:-1] + '3' for r in R) and not any(r['name'].startswith('us-') for r in R)
q = lambda s: "'" + s.replace("'", "''") + "'"
md = lambda L: hashlib.md5(','.join(L).encode()).hexdigest()
NEW = md([f"{r['name']}|{r['seal']}|{r['sup']}|{r['sups']}|{r['files']}|{r['bytes']}|current" for r in R])
OLD = md([f"{r['sup']}|{r['sups']}|superseded" for r in R])
T_, H = 'atlas.sealed_bundle_registry', "lane='housing'"
n4, n3 = ("(lane='housing' and bundle_name ~ '^[a-z]{2}-housing-federal-2026-12-v%d$' and bundle_name !~ '^us-')" % v for v in (4, 3))
fpx = "md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name))"
rest = f"select md5(string_agg(t::text, ',' order by lane, bundle_name)) from {T_} t where not {n4} and not {n3}"
vals = ',\n'.join(f"('{r['name'][:2]}','{r['seal']}',{r['bytes']})" for r in R)
def sql(fp):
    return f"""begin;
do $$ begin
  if (select {fpx} from {T_} where {H}) <> '{B['fingerprint']}' or (select count(*) from {T_} where {H}) <> {B['rows']}
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
create temp table _rest on commit drop as {rest.replace('select md5', 'select md5', 1).replace(' from ', ' as h from ', 1)};
insert into {T_} (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
select v.st||'-housing-federal-2026-12-v4','housing',upper(v.st),'v4',v.seal,o.bundle_name,o.seal_sha256,'current',{q(T['ak'])},{q(T['b'])},'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.st||'-housing-federal-2026-12-v4/',7,v.bytes,{q(J['read_back_at'])}::timestamptz,{q(J['read_back_note'])},{q(T['notes'])}
from (values
{vals}) v(st,seal,bytes) join {T_} o on o.bundle_name=v.st||'-housing-federal-2026-12-v3' and o.{H} and o.status='current';
update {T_} set status='superseded' where {n3} and status='current';
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||supersedes_bundle||'|'||supersedes_seal||'|'||file_count||'|'||total_bytes||'|'||status, ',' order by bundle_name)) from {T_} where {n4}) is distinct from '{NEW}'
     or (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by bundle_name)) from {T_} where {n3}) is distinct from '{OLD}'
     or (select h from _rest) is distinct from ({rest})
     or (select count(*) from {T_} where {H}) <> {J['housing_rows_after']} or (select count(*) from {T_} where {H} and status='current') <> {J['current_after']}
""" + (f"     or (select {fpx} from {T_} where {H}) <> '{fp}'\n" if fp else '') + "  then raise exception 'housing registry rows do not match the intended rows'; end if;\nend $$;\n" \
        + ('commit;\n' if fp else f"select count(*) n, count(*) filter (where status='current') cur, {fpx} fp from {T_} where {H};\nrollback;\n")
open(f'{OUT}/dryrun-36-housing-names-states.sql', 'w').write(sql(None))
if FP: open(f'{OUT}/36-housing-names-states-rows.sql', 'w').write(sql(FP))
print('new', NEW, 'old', OLD)
