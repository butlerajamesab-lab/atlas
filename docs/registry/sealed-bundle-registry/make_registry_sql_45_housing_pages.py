#!/usr/bin/env python3
"""Registry file 45: file counts, sizes and read-back time of the 52 housing packets whose readable PDFs were replaced on 2026-12-23. No seal, status, note or other row changes.
Usage: python3 -I make_registry_sql_45_housing_pages.py <earlier placement record> <new placement record> <read_back_at> <out_dir> [<fingerprint from the dry run>]"""
import collections, json, os, sys
OLD, NEW, AT, OUT = sys.argv[1:5]; FP = sys.argv[5] if len(sys.argv) > 5 else None
BEFORE, AT0 = 'a9a68b896acb5ec86d853b14ce1cb0ba', '2026-12-23T07:53:09Z'
def folders(p):
    d = collections.defaultdict(lambda: [0, 0])
    for f in json.load(open(p))['files']:
        k = f['path'].split('export-format/bundles/')[1].split('/')[0]; d[k][0] += 1; d[k][1] += f['bytes']
    return d
o, n = folders(OLD), folders(NEW); ch = sorted(k for k in n if n[k] != o[k]); assert len(ch) == 52 and set(o) == set(n) and all(n[k][0] == o[k][0] + 1 for k in ch)
T, H = 'atlas.sealed_bundle_registry', "lane='housing'"
fpx = "md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name))"
guard = lambda fp: f"do $$ begin if (select {fpx} from {T} where {H}) <> '{fp}' then raise exception 'the housing rows are not the expected rows'; end if; end $$;\n"
rest = f"(select md5(string_agg((to_jsonb(t) - 'file_count' - 'total_bytes' - 'read_back_at')::text || case when bundle_name in (select n from _v) then '' else concat_ws('|', file_count, total_bytes, read_back_at) end, ',' order by lane, bundle_name)) from {T} t)"
def sql(a, b, ta, tb, start, end):
    vals = ',\n'.join(f"('{k}',{a[k][0]},{a[k][1]},{b[k][0]},{b[k][1]})" for k in ch)
    return f"""begin;
{guard(start)}create temp table _v(n,f0,b0,f1,b1) on commit drop as values
{vals};
create temp table _rest on commit drop as select {rest} h;
do $$ declare k int; begin
  update {T} r set file_count=v.f1, total_bytes=v.b1, read_back_at='{tb}'::timestamptz from _v v where r.bundle_name=v.n and r.{H} and r.status='current' and r.file_count=v.f0 and r.total_bytes=v.b0 and r.read_back_at='{ta}'::timestamptz;
  get diagnostics k = row_count;
  if k <> 52 then raise exception '% rows, not 52', k; end if;
  if (select h from _rest) is distinct from {rest} then raise exception 'something else changed'; end if;
end $$;
""" + (guard(end) + 'commit;\n' if end else f"select count(*) n, count(*) filter (where status='current') cur, sum(file_count) filter (where status='current') files, sum(total_bytes) filter (where status='current') bytes, {fpx} fp from {T} where {H};\nrollback;\n")
w = lambda f, s: open(os.path.join(OUT, f), 'w', encoding='utf-8').write(s)
w('dryrun-45-housing-pages.sql', sql(o, n, AT0, AT, BEFORE, None))
if FP:
    w('45-housing-pages-rows.sql', sql(o, n, AT0, AT, BEFORE, FP)); w('UNDO-45-housing-pages-rows.sql', sql(n, o, AT, AT0, FP, BEFORE))
print(len(ch), 'rows change;', sum(v[0] for v in n.values()), 'files', sum(v[1] for v in n.values()), 'bytes')
