#!/usr/bin/env python3
"""Registry file 45: say in the read-back note of the 52 housing packets where their corrected readable pages stand. The bucket never overwrites: the first copies stay at the row's prefix, so file_count and
total_bytes stay true and are not changed. Only read_back_note changes; no seal, status, size or other row.
Usage: python3 -I make_registry_sql_45_housing_pages.py <new placement record> <out_dir> [<fingerprint from the dry run>]"""
import json, os, sys
REC, OUT = sys.argv[1:3]; FP = sys.argv[3] if len(sys.argv) > 3 else None
BEFORE = 'a9a68b896acb5ec86d853b14ce1cb0ba'
folders = sorted({p.split('/')[2] for p in json.load(open(REC))['changed_or_new']}); assert len(folders) == 52
# the archive thread's stamps, read from storage.objects: 20 folders, 20 folders, 12 folders, in name order
stamp = {f: ('20261223T0810Z', '20261223T0811Z', '20261223T0812Z')[min(i // 20, 2)] for i, f in enumerate(folders)}
T, H = 'atlas.sealed_bundle_registry', "lane='housing'"
OLDN = 'Archive thread stored and downloaded again every file; all sha256 equal and seals recomputed. Housing lane rechecked names and sizes in the bucket listing.'
A = " The readable pages were corrected the same day: the current two PDFs, README.md and readable-check.json are under updates/"
Z = "/ (read back 2026-12-23 08:13 UTC, sha256 equal). The bucket never overwrites, so the PDFs and README at this row's prefix are the first copies, and file_count and total_bytes count what is at the prefix. The seal is unchanged."
q = lambda s: "'" + s.replace("'", "''") + "'"
fpx = "md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name))"
notes = f"(select md5(string_agg(bundle_name||'|'||coalesce(read_back_note,''), E'\\n' order by bundle_name)) from {T} where {H})"
rest = f"(select md5(string_agg(case when bundle_name in (select n from _v) then (to_jsonb(t) - 'read_back_note')::text else t::text end, ',' order by lane, bundle_name)) from {T} t)"
def sql(undo, end):
    vals = ',\n'.join(f"('{f}','{stamp[f]}')" for f in folders)
    new = f"{q(OLDN)}||{q(A)}||v.s||'/files/export-format/bundles/'||v.n||{q(Z)}"; a, b = (new, q(OLDN)) if undo else (q(OLDN), new)
    start = f"if {notes} <> '{FP}' then raise exception 'the notes are not the ones file 45 wrote'; end if;" if undo else ''
    return f"""begin;
create temp table _v(n,s) on commit drop as values
{vals};
create temp table _rest on commit drop as select {rest} h;
do $$ declare k int; begin
  if (select {fpx} from {T} where {H}) <> '{BEFORE}' then raise exception 'the housing rows are not the expected rows'; end if; {start}
  update {T} r set read_back_note={b} from _v v where r.bundle_name=v.n and r.{H} and r.status='current' and r.read_back_note={a};
  get diagnostics k = row_count;
  if k <> 52 then raise exception '% rows, not 52', k; end if;
  if (select h from _rest) is distinct from {rest} then raise exception 'something else changed'; end if;
""" + (f"  if {notes} <> '{end}' then raise exception 'the notes are not the intended ones'; end if;\n" if end else '') + "end $$;\n" \
        + ('commit;\n' if end or undo else f"select count(*) n, count(*) filter (where status='current') cur, {fpx} fp, {notes} notes_fp, (select read_back_note from {T} where bundle_name='wa-housing-2026-12-v8') wa from {T} where {H};\nrollback;\n")
w = lambda f, s: open(os.path.join(OUT, f), 'w', encoding='utf-8').write(s)
w('dryrun-45-housing-pages.sql', sql(False, None))
if FP: w('45-housing-pages-rows.sql', sql(False, FP)); w('UNDO-45-housing-pages-rows.sql', sql(True, None))
print(len(folders), 'rows', {s: sum(v == s for v in stamp.values()) for s in sorted(set(stamp.values()))}, folders[19], folders[39], folders[40])
