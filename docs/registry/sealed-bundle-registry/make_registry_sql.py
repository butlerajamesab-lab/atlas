"""Make dry-run, live and undo SQL for new sealed-bundle registry rows that supersede current rows.
Usage: python3 -I make_registry_sql.py <cfg.json> <out_dir> <nn> <slug>
cfg: {"rows": [[name, seal, sup, sup_seal, files, bytes], ...], "version_label": "v5", "answer_key": "...", "builder_slice": "...",
      "builder_rollup": "...", "read_back_at": "ISO", "read_back_note": "..."}
"""
import json, sys, hashlib, os
cfg = json.load(open(sys.argv[1])); OUT = sys.argv[2]; NN = sys.argv[3]; SLUG = sys.argv[4]
rows = sorted(cfg['rows'])
q = lambda v: "'" + str(v).replace("'", "''") + "'"
vals = ',\n'.join(f"({q(n)},{q(s)},{q(p)},{q(ps)},{f},{b})" for n, s, p, ps, f, b in rows)
names = ','.join(q(r[0]) for r in rows); sups = ','.join(q(r[2]) for r in rows)
fp_src = ','.join(f"{n}|{s}|{ps}|{f}|{b}" for n, s, p, ps, f, b in rows)
fp = hashlib.md5(fp_src.encode()).hexdigest()
dry = (f"with v(name,seal,sup,sup_seal,files,bytes) as (values\n{vals})\n"
       "select count(*) n, count(p.bundle_name) matched_prev, count(*) filter (where p.status='current') prev_current,\n"
       " (select count(*) from atlas.sealed_bundle_registry r where r.bundle_name in (select name from v)) already_there,\n"
       " md5(string_agg(v.name||'|'||v.seal||'|'||v.sup_seal||'|'||v.files||'|'||v.bytes, ',' order by v.name)) fp\n"
       "from v left join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;")
bld = (f"case when v.name like 'us-%' then {q(cfg['builder_rollup'])} else {q(cfg['builder_slice'])} end" if cfg.get('builder_rollup') else q(cfg['builder_slice']))
live = ("begin;\n"
        "do $$ begin\n"
        f"  if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({names})) <> 0\n"
        f"     or (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({sups}) and status='current') <> {len(rows)}\n"
        "  then raise exception 'registry is not in the state the dry run saw (new rows already there, or a predecessor not current); nothing written'; end if;\nend $$;\n"
        f"update atlas.sealed_bundle_registry set status='superseded' where bundle_name in ({sups}) and status='current';\n"
        "insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note)\n"
        f"with v(name,seal,sup,sup_seal,files,bytes) as (values\n{vals})\n"
        f"select v.name,'mental_health',upper(left(v.name,2)),{q(cfg['version_label'])},v.seal,v.sup,v.sup_seal,'current',{q(cfg['answer_key'])},{bld},"
        f"'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,{q(cfg['read_back_at'])}::timestamptz,{q(cfg['read_back_note'])}\n"
        "from v join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;\n"
        "do $$ begin\n"
        f"  if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({names})) <> {len(rows)}\n"
        f"     or (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||supersedes_seal||'|'||file_count||'|'||total_bytes, ',' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in ({names})) <> '{fp}'\n"
        f"     or (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({sups}) and status='superseded') <> {len(rows)}\n"
        "  then raise exception 'registry rows do not match the dry run'; end if;\nend $$;\ncommit;\n")
undo = ("begin;\n"
        f"delete from atlas.sealed_bundle_registry where bundle_name in ({names});\n"
        f"update atlas.sealed_bundle_registry set status='current' where bundle_name in ({sups}) and status='superseded';\n"
        "commit;\n")
open(os.path.join(OUT, f'dryrun-{NN}-{SLUG}.sql'), 'w').write(dry)
open(os.path.join(OUT, f'{NN}-insert-{SLUG}-rows.sql'), 'w').write(live)
open(os.path.join(OUT, f'UNDO-{NN}-{SLUG}-rows.sql'), 'w').write(undo)
print(json.dumps({'rows': len(rows), 'fp': fp, 'live_bytes': len(live)}))
