"""Registry file 29: the national owner join edition (lane 'other', jurisdiction US, status current). One new row, nothing superseded.
Writes 29-us-owner-join-rows.sql, dryrun-29-us-owner-join.sql (same statements, rolled back through an exception), UNDO-29-us-owner-join-rows.sql
and intended-rows-29-us-owner-join.json. Usage: python3 -I make_registry_sql_29_owner_join.py '<read-back time UTC>' '<read-back note>' [<dry-run fingerprint>]"""
import hashlib, json, os, sys
R = '/mnt/project-files/export-format/registry'; B = '/mnt/project-files/export-format/bundles'; name = 'us-owner-join-2026-12-v1'
at, note = sys.argv[1], sys.argv[2]; FP = sys.argv[3] if len(sys.argv) > 3 else '__FP__'
for f in os.listdir(R):
    assert not f.startswith(('29-', 'UNDO-29', 'dryrun-29')) or f.endswith(tuple(['us-owner-join-rows.sql', 'us-owner-join.sql', 'us-owner-join.json'])), f
d = f'{B}/{name}'; seal = hashlib.sha256(open(f'{d}/bundle/SHA256SUMS', 'rb').read()).hexdigest()
files = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs]; nb = sum(os.path.getsize(f) for f in files)
man = json.load(open(f'{d}/bundle/manifest.json')); q = lambda s: "'" + s.replace("'", "''") + "'"
row = (f"({q(name)},'other','US','v1',{q(seal)},null,null,'current',"
       + q(f"US_OWNER_JOIN_KEY v{man['key_version']} (atlas c0bf974 v0.1, a03b0b7 v0.2), written and committed before the builder; 27 of 27 checks pass on the placed copy with a full rebuild; 14 of 14 altered copies caught") + ","
       + q(f"us-owner-join/tools/build_us_owner_join.py {man['builder_version']} {man['builder_sha256'][:8]}") + f",'wepxlinwbjrkqdzkqpar','luminari-project-archive',{q('files/export-format/bundles/' + name + '/')},{len(files)},{nb},{q(at)}::timestamptz,{q(note)},"
       + q('National owner join: official IDs held on records of two or more states across elder care v7, mental health v10 and WA v20, housing v3 and WA v6 and pharmacy v1 and WA v3 (210 slices, 53 jurisdictions); each ID marked person, company or unknown from the source file. Every link is an official ID link, so public only; no admin edition. HUD ID 0 never counted. Draft; names no one as having done wrong.') + ')')
cols = "bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes"
fp = "md5(bundle_name||'|'||seal_sha256||'|'||file_count||'|'||total_bytes||'|'||status)"
stmts = f"""do $g$ begin
 if (select count(*) from atlas.sealed_bundle_registry where bundle_name = {q(name)}) <> 0 then raise exception 'registry 29: row already present, nothing written'; end if;
end $g$;
insert into atlas.sealed_bundle_registry ({cols}) values
{row};
"""
after = f"select count(*) n, {fp} fp from atlas.sealed_bundle_registry where bundle_name = {q(name)} group by bundle_name,seal_sha256,file_count,total_bytes,status"
dry = "begin;\n" + stmts + f"do $g$ declare r record; begin select * into r from ({after}) z; raise exception 'DRY RUN 29 (rolled back): rows=% fp=%', r.n, r.fp; end $g$;\nrollback;\n"
undo = f"begin;\nupdate atlas.sealed_bundle_registry set status='withdrawn', notes=coalesce(notes,'')||' | withdrawn by UNDO-29' where bundle_name = {q(name)} and status='current';\nselect bundle_name, status from atlas.sealed_bundle_registry where bundle_name = {q(name)};\ncommit;\n"
live = "begin;\n" + stmts + f"do $g$ declare f text; begin select {fp} into f from atlas.sealed_bundle_registry where bundle_name = {q(name)}; if f <> '{FP}' then raise exception 'registry 29: row does not match the dry run (%)', f; end if; end $g$;\n{after};\ncommit;\n"
json.dump({'row': name, 'seal': seal, 'file_count': len(files), 'total_bytes': nb, 'read_back_at': at, 'read_back_note': note}, open(f'{R}/intended-rows-29-us-owner-join.json', 'w'), indent=1)
open(f'{R}/dryrun-29-us-owner-join.sql', 'w').write(dry); open(f'{R}/UNDO-29-us-owner-join-rows.sql', 'w').write(undo); open(f'{R}/29-us-owner-join-rows.sql', 'w').write(live)
print(name, seal[:12], len(files), nb)
