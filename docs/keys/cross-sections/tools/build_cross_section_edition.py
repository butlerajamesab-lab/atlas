"""Builds one sealed cross-section (spine) edition from current sealed slices.

Carries every spine row exactly as its slice sealed it (row object unchanged), adds where it came
from (slice folder, seal, lane, jurisdiction, the entity's name as the slice lists it), and lists
official IDs that appear in more than one lane or more than one jurisdiction (same key system only;
name-only rows never join). No spine rule is made here: the Prism lane's keys own them.

From builder 0.2.0 an edition also carries: the reading each slice declares for the spine (word for word),
what it supersedes, and a carry-forward count against the sealed earlier edition.

Usage: python3 -I build_cross_section_edition.py <spine_id> <slices.json> <key.json> <law-quotes.json> <law_dir> <out_dir> [<earlier editions parent dir>]
"""
import collections, gzip, hashlib, io, json, os, re, html, sys, zipfile
BUILDER_VERSION = '0.2.0'
B = '/mnt/project-files/export-format/bundles'
sha_b = lambda b: hashlib.sha256(b).hexdigest()
LANE = {'ec': 'Elder care (nursing homes)', 'mh': 'Mental health (psychiatric hospitals and listings)', 'ho': 'Housing (HUD Section 8 properties)'}
TITLE = {'ownership': 'Ownership', 'exclusions': 'Exclusions', 'prescriber': 'Prescribers', 'money': 'Public money',
         'real_estate': 'Real estate', 'provider_number': 'Provider numbers', 'directory': 'Directory listings',
         'residential_support': 'Residential support settings', 'management_agent': 'Management agents',
         'shared_address': 'Shared addresses', 'regulator_deadlines': 'Regulator deadlines', 'money_influence': 'Money and influence'}

def canon(o): return json.dumps(o, sort_keys=True, ensure_ascii=False, indent=1) + '\n'
def gz(b):
    bio = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=bio, mtime=0, compresslevel=9) as g: g.write(b)
    return bio.getvalue()

class Slice:
    def __init__(self, s):
        self.s = s; d = f"{B}/{s['folder']}"
        self.zip = None if os.path.isdir(d + '/bundle/data') else zipfile.ZipFile(d + '/bundle.zip')
        self.dir = d + '/bundle'
        sums = self.read('SHA256SUMS', None)
        if sha_b(sums) != s['seal']: raise SystemExit(f"seal mismatch: {s['folder']}")
        self.sums = {l.split('  ', 1)[1]: l.split('  ', 1)[0] for l in sums.decode().splitlines() if l.strip()}
    def read(self, name, want=''):
        b = self.zip.read(name) if self.zip else open(f'{self.dir}/{name}', 'rb').read()
        if want is not None and sha_b(b) != self.sums[name]: raise SystemExit(f"{self.s['folder']}: {name} != SHA256SUMS")
        return b
    def js(self, name): return json.loads(self.read(name))

def main(spine, slices_path, key_path, lawq_path, law_dir, out, prev_root=None):
    SL = json.load(open(slices_path)); key = json.load(open(key_path)); LQ = json.load(open(lawq_path)); lawq = LQ.get(spine, [])
    not_quoted = LQ.get('_not_quoted', {}).get(spine)
    sup = key.get('supersedes_editions', {}).get(spine)
    if spine not in key['editions']: raise SystemExit('spine not in key')
    edition = key['editions'][spine]
    rows_out, slices_out, pops = [], [], []
    readings = collections.defaultdict(list)
    ids = collections.defaultdict(list)
    for s in SL['slices']:
        sl = Slice(s); si = sl.js('data/slim_index.json'); decl = si.get('spines', {}).get(spine)
        rows = [r for r in sl.js('data/spine.json') if r['spine_id'] == spine]
        if decl is None and not rows:
            slices_out.append({**s, 'declared': False}); continue
        names = {e['entity_id']: e.get('name_as_listed') for e in si.get('entities', [])}
        blk = {**s, 'declared': decl is not None, 'declaration': {k: v for k, v in (decl or {}).items() if not isinstance(v, list)},
               'rows': len(rows), 'facility_total': si.get('facility_total'), 'facility_unit': si.get('facility_unit')}
        if decl and decl.get('rows') != len(rows): raise SystemExit(f"{s['folder']}: declared {decl.get('rows')} rows, found {len(rows)}")
        slices_out.append(blk)
        if decl and isinstance(decl.get('reading'), str): readings[decl['reading']].append(s['folder'])
        lists = {k: v for k, v in (decl or {}).items() if isinstance(v, list)}
        if lists: pops.append({'folder': s['folder'], 'lane': s['lane'], 'jurisdiction': s['jurisdiction'], 'seal': s['seal'], 'lists': lists})
        for r in sorted(rows, key=lambda r: r['spine_row_id']):
            rows_out.append({'folder': s['folder'], 'seal': s['seal'], 'lane': s['lane'], 'jurisdiction': s['jurisdiction'],
                             'role': s['role'], 'entity_name_as_listed': names.get(r['entity_id']), 'row': r})
            if r['label'] == 'official_id':
                ids[(r['key_system'], r['key_value'])].append(rows_out[-1])
    def group(pred):
        g = []
        for (ks, kv), rr in sorted(ids.items()):
            if not pred(rr): continue
            app = sorted({(x['lane'], x['jurisdiction'], x['row']['entity_id'], x['entity_name_as_listed'] or '', x['folder']) for x in rr})
            g.append({'key_system': ks, 'key_value': kv, 'names_as_listed': sorted({x['row']['name_as_listed'] for x in rr if x['row'].get('name_as_listed')}),
                      'lanes': sorted({x['lane'] for x in rr}), 'jurisdictions': sorted({x['jurisdiction'] for x in rr}),
                      'appearances': [dict(zip(('lane', 'jurisdiction', 'entity_id', 'entity_name_as_listed', 'folder'), a)) for a in app]})
        return g
    cross_lane = group(lambda rr: len({x['lane'] for x in rr}) > 1)
    cross_state = group(lambda rr: len({x['jurisdiction'] for x in rr}) > 1)
    law = []
    for q in lawq:
        p = f"{law_dir}/{q['file']}"; raw = open(p, 'rb').read()
        t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', raw.decode('utf-8'))).split())
        if ' '.join(q['quote'].split()) not in t: raise SystemExit(f"law quote not in {q['file']}")
        law.append({**q, 'file_sha256': sha_b(raw), 'source': 'eCFR versioner API, point in time 2026-12-01 (www.ecfr.gov/api/versioner/v1/full/2026-12-01/...)', 'check_rule': 'quote found word for word in the file, tags removed, whitespace collapsed'})
    vis = collections.Counter(x['row']['visibility'] for x in rows_out); lab = collections.Counter(x['row']['label'] for x in rows_out)
    declaring = [b for b in slices_out if b.get('declared')]
    totals = {'rows': len(rows_out), 'public_rows': vis['public'], 'admin_rows': vis['admin'], 'official_id_rows': lab['official_id'],
              'name_only_rows': lab['shared_detail_not_identity'], 'distinct_official_ids': len(ids),
              'slices_read': len(SL['slices']), 'slices_declaring': len(declaring),
              'jurisdictions_declaring': sorted({b['jurisdiction'] for b in declaring}),
              'lanes_declaring': sorted({b['lane'] for b in declaring}),
              'lanes_not_declaring': sorted({s['lane'] for s in SL['slices']} - {b['lane'] for b in declaring}),
              'cross_lane_ids': len(cross_lane), 'cross_state_ids': len(cross_state),
              'cross_lane_sha256': sha_b('\n'.join(f"{g['key_system']}:{g['key_value']}" for g in cross_lane).encode()),
              'cross_state_sha256': sha_b('\n'.join(f"{g['key_system']}:{g['key_value']}" for g in cross_state).encode())}
    wa = {}
    for b in declaring:
        if b['role'] != 'wa_proof': continue
        rr = [x for x in rows_out if x['folder'] == b['folder']]
        wa[b['lane']] = {'folder': b['folder'], 'rows': len(rr), 'entities': len({x['row']['entity_id'] for x in rr}),
                         'official_ids': len({(x['row']['key_system'], x['row']['key_value']) for x in rr if x['row']['label'] == 'official_id'}),
                         'population_total': b['declaration'].get('population_total'), 'population_unit': b['declaration'].get('population_unit')}
    files = {
        'data/slices.json': canon(slices_out).encode(),
        'data/rows.jsonl.gz': gz(''.join(json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n' for x in rows_out).encode()),
        'data/cross_lane.json': canon(cross_lane).encode(),
        'data/cross_state.json': canon(cross_state).encode(),
        'data/populations.json': canon(pops).encode(),
        'data/law.json': canon(law).encode(),
        'data/totals.json': canon({**totals, 'wa_proof': wa}).encode(),
        'data/readings.json': canon([{'sha256': sha_b(t.encode()), 'text': t, 'declared_by_slices': len(f), 'first_slice': sorted(f)[0]} for t, f in sorted(readings.items(), key=lambda kv: sha_b(kv[0].encode()))]).encode(),
    }
    carry = None
    if sup:
        if not prev_root: raise SystemExit('this edition supersedes one: name the earlier editions parent dir')
        pd = f"{prev_root}/{sup['edition']}/bundle"; psums = open(pd + '/SHA256SUMS', 'rb').read()
        if sha_b(psums) != sup['seal']: raise SystemExit('earlier edition seal mismatch')
        if dict((l.split('  ', 1)[1], l.split('  ', 1)[0]) for l in psums.decode().splitlines())['data/rows.jsonl.gz'] != sha_b(open(pd + '/data/rows.jsonl.gz', 'rb').read()): raise SystemExit('earlier rows file mismatch')
        old = {}
        for l in gzip.open(pd + '/data/rows.jsonl.gz', 'rt', encoding='utf-8'):
            x = json.loads(l); old[(x['lane'], x['jurisdiction'], x['role'], x['row']['spine_row_id'])] = x['row']
        new = {(x['lane'], x['jurisdiction'], x['role'], x['row']['spine_row_id']): x['row'] for x in rows_out}
        gone = sorted(k for k in old if k not in new); added = [k for k in new if k not in old]
        where = collections.defaultdict(set)
        for k in added: where[(k[0], k[1], k[2], new[k]['record_id'], new[k]['key_system'], new[k]['key_value'])].add(new[k]['entity_id'])
        rk = [(k, old[k]['entity_id'], sorted(where.get((k[0], k[1], k[2], old[k]['record_id'], old[k]['key_system'], old[k]['key_value']), ()))) for k in gone]
        carry = {'previous_edition': sup['edition'], 'previous_seal': sup['seal'], 'previous_rows': len(old), 'new_rows': len(new),
                 'kept_identical': sum(1 for k, r in old.items() if new.get(k) == r), 'kept_changed': sum(1 for k, r in old.items() if k in new and new[k] != r),
                 'gone': len(gone), 'added': len(added), 'gone_re_keyed_by_slice': sum(1 for _, _, b in rk if b),
                 'gone_re_keyed_entities': sorted({f"{k[0]}:{k[1]} {a} -> {','.join(b)}" for k, a, b in rk if b}),
                 'gone_rows': [{'lane': k[0], 'jurisdiction': k[1], 'role': k[2], 'row': old[k], 'now_under_entities': b} for k, a, b in rk]}
    files['data/carry_forward.json'] = canon(carry).encode()
    ec = [s for s in SL['slices'] if s['lane'] == 'ec']; ru = next((r for r in SL.get('rollups_not_read_for_rows', []) if 'elder-care' in r['folder']), None)
    wa_deep = next((s['folder'] for s in ec if s['role'] == 'wa_proof'), None)
    cover_note = f"Elder care is read from the {len(ec)} slices that the national roll-up {ru['folder']} (seal {ru['seal']}) pins" + (f", Washington's deep slice {wa_deep} among them." if wa_deep else '.')
    syn = synopsis(spine, edition, totals, wa, key, law, sup, carry, readings, not_quoted)
    files['report/00-synopsis.md'] = syn.encode()
    builder_sha = sha_b(open(__file__, 'rb').read())
    manifest = {'edition': edition, 'spine_id': spine, 'title': f'Cross-section: {TITLE[spine]}', 'format_version': '0.1-DRAFT',
                'builder': {'file': 'cross-sections/tools/build_cross_section_edition.py', 'version': BUILDER_VERSION, 'sha256': builder_sha},
                'answer_key': {'id': key['key_id'], 'version': key['version'], 'sha256': sha_b(open(key_path, 'rb').read())},
                'slice_list': {'file': 'cross-sections/' + os.path.basename(slices_path), 'sha256': sha_b(open(slices_path, 'rb').read())},
                'law_pins': [{'cite': l['cite'], 'file': l['file'], 'sha256': l['file_sha256']} for l in law],
                'supersedes': sup, 'cover_note': cover_note, 'law_not_quoted': not_quoted, 'spine_rules_owned_by': 'Prism lane (prism docs/keys/explorer-*.key.json)',
                'seal_rule': 'seal = sha256 of SHA256SUMS; PDFs and README sit outside the bundle and outside the seal',
                'files': {k: sha_b(v) for k, v in sorted(files.items())}}
    files['manifest.json'] = canon(manifest).encode()
    bd = f'{out}/{edition}/bundle'
    for k, v in files.items():
        os.makedirs(os.path.dirname(f'{bd}/{k}'), exist_ok=True); open(f'{bd}/{k}', 'wb').write(v)
    sums = ''.join(f'{sha_b(files[k])}  {k}\n' for k in sorted(files))
    open(f'{bd}/SHA256SUMS', 'w').write(sums)
    print(edition, 'seal', sha_b(sums.encode()), totals['rows'], 'rows')

def synopsis(spine, edition, t, wa, key, law, sup, carry, readings, not_quoted):
    n = lambda v: f'{v:,}'
    L = [f'# Cross-section: {TITLE[spine]}', '', f'Edition `{edition}`. Every line below names the file inside this sealed bundle that it comes from.', '']
    L.append(f"- Read {n(t['slices_read'])} current sealed slices; {n(t['slices_declaring'])} of them carr{'ies' if t['slices_declaring'] == 1 else 'y'} this cross-section, in {n(len(t['jurisdictions_declaring']))} jurisdiction{'' if len(t['jurisdictions_declaring']) == 1 else 's'}. [data/slices.json]")
    L.append(f"- Lanes that carry it: {', '.join(LANE[l] for l in t['lanes_declaring'])}. [data/slices.json]")
    if t['lanes_not_declaring']:
        L.append(f"- Not in this source (the lane's slices do not declare it, so it reads 'not in this source', never 0): {', '.join(LANE[l] for l in t['lanes_not_declaring'])}. [data/slices.json]")
    L.append(f"- Rows carried exactly as sealed: {n(t['rows'])} ({n(t['official_id_rows'])} joined by an official ID, {n(t['name_only_rows'])} labeled shared detail, not identity). [data/rows.jsonl.gz]")
    L.append(f"- Public rows {n(t['public_rows'])}; rows behind the admin gate {n(t['admin_rows'])} (the public edition shows them as this count only). [data/rows.jsonl.gz]")
    L.append(f"- Distinct official IDs: {n(t['distinct_official_ids'])}. [data/rows.jsonl.gz]")
    L.append(f"- The same official ID in more than one lane: {n(t['cross_lane_ids'])}. [data/cross_lane.json]")
    L.append(f"- The same official ID in more than one jurisdiction: {n(t['cross_state_ids'])}. [data/cross_state.json]")
    for l, w in sorted(wa.items()):
        L.append(f"- WA proof set, {LANE[l]}: {n(w['rows'])} rows at {n(w['entities'])} entities, {n(w['official_ids'])} official IDs; population {n(w['population_total']) if isinstance(w['population_total'], int) else w['population_total']} {w['population_unit']}. [data/totals.json]")
    if law:
        L.append(f"- Law quoted word for word from eCFR (point in time 2026-12-01): {', '.join(l['cite'] for l in law)}. [data/law.json]")
    else:
        L.append('- No rule is claimed for this cross-section: it sets records side by side. [data/law.json]')
    if not_quoted: L.append(f"- {not_quoted} [manifest.json]")
    if readings: L.append(f"- What a row means is printed under Finding 1 in the slices' own words ({n(len(readings))} reading, declared by {n(sum(len(f) for f in readings.values()))} slice{'' if sum(len(f) for f in readings.values()) == 1 else 's'}). [data/readings.json]")
    if sup:
        L.append(f"- Supersedes edition `{sup['edition']}`, seal {sup['seal']}. [manifest.json]")
        g = f"; {n(carry['gone'])} are no longer in any slice" + (f" ({n(carry['gone_re_keyed_by_slice'])} of them re-keyed by the slice itself, {'; '.join(carry['gone_re_keyed_entities'])}: the same record now sits under the home's own entity)" if carry['gone_re_keyed_by_slice'] else '') if carry['gone'] else '; none was dropped'
        L.append(f"- Carried forward: of the {n(carry['previous_rows'])} rows in that edition, {n(carry['kept_identical'])} are here with an identical row object{g}; {n(carry['added'])} rows are new. [data/carry_forward.json]")
    else:
        L.append('- First edition of this cross-section: nothing earlier to carry forward. [manifest.json]')
    L.append('- Nothing is added up and nothing is put in order of size: lists are ordered by ID. [data/cross_state.json]')
    return '\n'.join(L) + '\n'

if __name__ == '__main__':
    main(*sys.argv[1:])
