"""National roll-up of the elder-care slices: pins every sealed slice, one per jurisdiction, and carries the national sums.

usage: build_rollup.py BUNDLES_DIR OUT_DIR SLICE_FOLDER...
  each SLICE_FOLDER is a folder under BUNDLES_DIR holding bundle/ (a sealed slice)
The roll-up has no home rows. Its records are one pin per slice (jurisdiction, folder, seal, the slice's core totals);
each pin's source document is that slice's SHA256SUMS, whose sha256 is the slice seal. Pins also sit in manifest.json
under "pins" (the same shape as the mental health roll-up). Deterministic: same slices in, same seal out.
"""
import hashlib, json, os, sys, zipfile

BD, OUT, SLICES = sys.argv[1], sys.argv[2], sys.argv[3:]
sha_b = lambda b: hashlib.sha256(b).hexdigest()
sha_s = lambda s: sha_b(s.encode('utf-8'))
CORE = ['T01', 'T02', 'T03', 'T04', 'T05', 'T06', 'T07', 'T08', 'T09', 'T10', 'T11', 'T12', 'T13', 'T15', 'T16']
docs, recs, ents, pins = [], [], [], []
for folder in sorted(SLICES):
    b = os.path.join(BD, folder, 'bundle')
    sums = open(os.path.join(b, 'SHA256SUMS'), 'rb').read(); seal = sha_b(sums)
    meta = json.load(open(os.path.join(b, 'export_meta.json')))
    if meta.get('seal') != seal: raise SystemExit(f'{folder}: seal in export_meta does not equal sha256(SHA256SUMS)')
    ix = json.load(open(os.path.join(b, 'data', 'slim_index.json'), encoding='utf-8'))
    st = ix['jurisdiction']; tot = {t['id']: t for t in ix['totals']}
    docs.append({'doc_id': seal, 'doc_type': 'sealed_slice_sums', 'file_name': 'SHA256SUMS', 'source_party': f'Luminari export, sealed elder-care slice {folder} (its SHA256SUMS; sha256 of this file is the slice seal)',
                 'source_url': None, 'release': 'CMS 2026-11-01', 'read_at_date': None, 'page_count': None, 'layer': 'L3'})
    fields = {'jurisdiction': st, 'bundle': folder, 'seal': seal, 'homes': tot['T01']['value']}
    fields.update({t: tot[t]['value'] for t in CORE if t in tot})
    fields['core_total_meanings'] = {t: tot[t]['what'] for t in CORE if t in tot}
    recs.append({'record_id': sha_s('slice_pin|' + st + '|' + seal), 'stream': 'elder_care_slice_pin', 'release': 'CMS 2026-11-01', 'entity_id': st,
                 'fields': fields, 'doc_id': seal, 'layer': 'L3'})
    ents.append({'entity_id': st, 'id_system': 'jurisdiction', 'name_as_listed': st})
    pins.append({'jurisdiction': st, 'bundle': folder, 'seal': seal})
if len({p['jurisdiction'] for p in pins}) != len(pins): raise SystemExit('two slices for one jurisdiction')
nat = {t: sum(r['fields'].get(t) or 0 for r in recs) for t in CORE}
gaps = [{'gap_id': sha_s('gap|state_only_sources'), 'gap_type': 'not_pulled_for_this_state',
         'required_item': 'State-only sources outside Washington: Medicaid daily rates, inspection report copies and the inspectors\' words, state campaign money and lobbying, FEC / Regulations.gov / IRS 990 name searches, statewide ombudsman figures',
         'blocks': 'national build: those lanes were built for Washington only; each other slice names them as its own gaps, never as zero',
         'how_to_obtain': 'per state, the same lanes the Washington bundle used'}]
data = {'documents': sorted(docs, key=lambda x: x['doc_id']), 'quotes': [], 'entities': ents, 'law': [], 'records': sorted(recs, key=lambda x: x['record_id']),
        'findings': [], 'gaps': gaps, 'contradictions': [], 'routing': []}
R = {r['entity_id']: r for r in recs}
c = lambda st: f"[R:{R[st]['record_id'][:12]}] [D:{R[st]['doc_id'][:12]}]"
rep = {}
rep['01-record.md'] = ('# Elder care, United States: roll-up of the sealed state slices\n\n'
    f'{len(pins)} slices, one per jurisdiction on the CMS provider list; each line gives the slice, its seal and its homes. ' + ' '.join(f"[D:{p['seal'][:12]}]" for p in pins[:1]) + '\n\n' +
    ''.join(f"- {p['jurisdiction']}: {p['bundle']}, seal {p['seal'][:16]}…, {R[p['jurisdiction']]['fields']['homes']:,} homes {c(p['jurisdiction'])}\n" for p in sorted(pins, key=lambda p: p['jurisdiction'])) +
    '\n## National sums (each the sum of the same total over every slice)\n\n' +
    ''.join(f"- {t} ({R[pins[0]['jurisdiction']]['fields']['core_total_meanings'][t].replace(pins[0]['jurisdiction'] + ' ', '')}): {nat[t]:,} " + ' '.join(f"[R:{r['record_id'][:12]}]" for r in recs[:1]) + '\n' for t in CORE))
rep['02-findings.md'] = '# Findings\n\n_The roll-up raises no finding of its own; every finding sits in its state slice._\n'
rep['03-gaps-and-conflicts.md'] = '# Gaps and conflicts\n\n' + ''.join(f"- {g['required_item']}: {g['blocks']} [G:{g['gap_id'][:12]}]\n" for g in gaps) + '\n_No failure flags raised._\n'
rep['04-findings-packet.md'] = '# Findings packet\n\n_None: the roll-up pins slices; packets sit in each slice._\n'
manifest = {'bundle': 'Elder care, United States roll-up of the federal slices, CMS release 2026-11-01', 'format_version': '0.1-DRAFT',
            'scope': {'release': '2026-11-01', 'jurisdictions': len(pins), 'domain': 'elder_care'},
            'rollup_note': 'Pins one sealed slice per jurisdiction (seal = sha256 of the slice SHA256SUMS), listed under pins in this manifest and as one record per slice. Carries national sums of the core totals; no home rows.',
            'pins': sorted(pins, key=lambda p: p['jurisdiction']), 'national_core_totals': nat, 'flags_raised': [],
            'builder': {'file': 'export-format/national/build_rollup.py', 'builder_sha256': sha_b(open(os.path.abspath(__file__), 'rb').read())},
            'seal_rule': 'seal = sha256 of SHA256SUMS bytes; SHA256SUMS lists manifest.json, data/*, report/*; the seal lives in export_meta.json',
            'status_note': 'DRAFT bundle under a DRAFT format. Not a notice. Nothing has been sent.'}
os.makedirs(os.path.join(OUT, 'data'), exist_ok=True); os.makedirs(os.path.join(OUT, 'report'), exist_ok=True)
files = {'manifest.json': json.dumps(manifest, indent=1, ensure_ascii=False, sort_keys=True) + '\n'}
files.update({f'data/{k}.json': json.dumps(v, indent=1, ensure_ascii=False, sort_keys=True) + '\n' for k, v in data.items()})
files.update({f'report/{k}': v for k, v in rep.items()})
for p, t in files.items(): open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='\n').write(t)
sums = ''.join(f"{sha_s(files[p])}  {p}\n" for p in sorted(files))
open(os.path.join(OUT, 'SHA256SUMS'), 'w', newline='\n').write(sums)
seal = sha_s(sums)
open(os.path.join(OUT, 'export_meta.json'), 'w').write(json.dumps({'seal': seal, 'pins': len(pins)}, indent=1) + '\n')
print(json.dumps({'seal': seal, 'pins': len(pins), 'national_core_totals': nat}, indent=1))
