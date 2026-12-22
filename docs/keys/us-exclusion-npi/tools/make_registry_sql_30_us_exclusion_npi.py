"""Registry file 30: the national owner join edition (lane 'other', jurisdiction US, status current). One new row, nothing superseded.
Writes 30-us-exclusion-npi-rows.sql, dryrun-30-us-exclusion-npi.sql (same statements, rolled back through an exception), UNDO-30-us-exclusion-npi-rows.sql
and intended-rows-30-us-exclusion-npi.json. Usage: python3 -I make_registry_sql_30_owner_join.py '<read-back time UTC>' '<read-back note>' [<dry-run fingerprint>]"""
import hashlib, json, os, sys
R = '/mnt/project-files/export-format/registry'; B = '/mnt/project-files/export-format/bundles'; name = 'us-exclusion-npi-2026-12-v1'
at, note = sys.argv[1], sys.argv[2]; FP = sys.argv[3] if len(sys.argv) > 3 else '__FP__'
for f in os.listdir(R):
    assert not f.startswith(('30-', 'UNDO-30', 'dryrun-30')) or f.endswith(tuple(['us-exclusion-npi-rows.sql', 'us-exclusion-npi.sql', 'us-exclusion-npi.json'])), f
d = f'{B}/{name}'; seal = hashlib.sha256(open(f'{d}/bundle/SHA256SUMS', 'rb').read()).hexdigest()
files = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs]; nb = sum(os.path.getsize(f) for f in files)
man = json.load(open(f'{d}/bundle/manifest.json')); q = lambda s: "'" + s.replace("'", "''") + "'"
row = (f"({q(name)},'other','US','v1',{q(seal)},null,null,'current',"
       + q(f"US_EXCLUSION_NPI_KEY v{man['key_version']} (atlas 914f394), written and committed before the builder; 26 of 26 checks pass on the placed copy with a full rebuild; 16 of 16 altered copies caught") + ","
       + q(f"us-exclusion-npi/tools/build_us_exclusion_npi.py {man['builder_version']} {man['builder_sha256'][:8]}") + f",'wepxlinwbjrkqdzkqpar','luminari-project-archive',{q('files/export-format/bundles/' + name + '/')},{len(files)},{nb},{q(at)}::timestamptz,{q(note)},"
       + q('Cross-state exclusions: the OIG exclusion list (current, not reinstated) matched by NPI against every NPI held in every mental health and pharmacy slice at once (Prism exclusions key v0.5 X09-X14): 332 NPIs, 76 naming two states, one row per NPI, counted against 1,416,202 Part D 2024 prescriber NPIs. Every row rests on two official records, so public only; no admin edition. NPPES pairings not in this version. Draft; names no one as having done wrong.') + ')')
cols = "bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes"
fp = "md5(bundle_name||'|'||seal_sha256||'|'||file_count||'|'||total_bytes||'|'||status)"
stmts = f"""do $g$ begin
 if (select count(*) from atlas.sealed_bundle_registry where bundle_name = {q(name)}) <> 0 then raise exception 'registry 30: row already present, nothing written'; end if;
end $g$;
insert into atlas.sealed_bundle_registry ({cols}) values
{row};
"""
after = f"select count(*) n, {fp} fp from atlas.sealed_bundle_registry where bundle_name = {q(name)} group by bundle_name,seal_sha256,file_count,total_bytes,status"
dry = "begin;\n" + stmts + f"do $g$ declare r record; begin select * into r from ({after}) z; raise exception 'DRY RUN 30 (rolled back): rows=% fp=%', r.n, r.fp; end $g$;\nrollback;\n"
undo = f"begin;\nupdate atlas.sealed_bundle_registry set status='withdrawn', notes=coalesce(notes,'')||' | withdrawn by UNDO-30' where bundle_name = {q(name)} and status='current';\nselect bundle_name, status from atlas.sealed_bundle_registry where bundle_name = {q(name)};\ncommit;\n"
live = "begin;\n" + stmts + f"do $g$ declare f text; begin select {fp} into f from atlas.sealed_bundle_registry where bundle_name = {q(name)}; if f <> '{FP}' then raise exception 'registry 30: row does not match the dry run (%)', f; end if; end $g$;\n{after};\ncommit;\n"
json.dump({'row': name, 'seal': seal, 'file_count': len(files), 'total_bytes': nb, 'read_back_at': at, 'read_back_note': note}, open(f'{R}/intended-rows-30-us-exclusion-npi.json', 'w'), indent=1)
open(f'{R}/dryrun-30-us-exclusion-npi.sql', 'w').write(dry); open(f'{R}/UNDO-30-us-exclusion-npi-rows.sql', 'w').write(undo); open(f'{R}/30-us-exclusion-npi-rows.sql', 'w').write(live)
print(name, seal[:12], len(files), nb)
