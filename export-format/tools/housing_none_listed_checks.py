"""Key v0.9 checks (Washington X57 to X59; national NX43 to NX45), shared by both graders. The copy in docs/keys/housing/national must stay
identical to the one in export-format/tools. Written after the keys (atlas 9b4963c) and before any rebuild.

run() returns [(ok, detail)] for: participant ID 0; the compact explorer files; the address-only label."""
import gzip, hashlib, json, os


def run(B, d, totals, none, rows_expected):
    """none: {'owner': n, 'management_agent': n} from the key; rows_expected: official-ID explorer rows per spine, from the key."""
    out, bad = [], []
    sides = (('owner', 'hud_owner_participant', 'owner_participant_id', 'hud_owner:', 'T04', 'ownership'),
             ('management_agent', 'hud_mgmt_agent_participant', 'mgmt_agent_participant_id', 'hud_mgmt_agent:', 'T05', 'management_agent'))
    props = [r for r in d['records'] if r['stream'] == 'hud_mf_property']
    cv = json.load(open(os.path.join(B, 'data', 'cross_vector.json'), encoding='utf-8'))
    for side, stream, col, prefix, tid, spine in sides:
        zero = {r['fields']['property_id'] for r in props if r['fields'].get(col) == '0'}
        if len(zero) != none[side]: bad.append(f'{side}: {len(zero)} property records carry ID 0, key {none[side]}')
        recs = [r for r in d['records'] if r['stream'] == stream]
        if any(r['fields'][col] in ('0', '', None) for r in recs): bad.append(f'{side} record with ID 0')
        if any(r['stream'] != 'hud_mf_property' and r['fields'].get(col) == '0' for r in d['records']): bad.append(f'{side} ID 0 on another stream')
        if {r['fields']['property_id'] for r in recs} & zero: bad.append(f'{side} record on a property HUD lists none for')
        if any(e['entity_id'] == prefix + '0' for e in d['entities']) or any(e['entity_id'] == prefix + '0' for e in d['slim_index']['entities']): bad.append(prefix + '0 entity')
        for r in d['records']:
            for k, v in r['fields'].items():
                if k.endswith(('owner_participant_ids', 'agent_participant_ids')) and isinstance(v, list) and '0' in v: bad.append(f'ID 0 in {r["stream"]}.{k}')
        sp = [x for x in d['spine'] if x['spine_id'] == spine and x['label'] == 'official_id']
        if any(x['key_value'] == '0' for x in sp): bad.append(f'{spine} explorer row with ID 0')
        if len(sp) != rows_expected[spine]: bad.append(f'{spine}: {len(sp)} official-ID explorer rows, key {rows_expected[spine]}')
        if totals[tid].get('properties_none_listed') != none[side]: bad.append(f"{tid} properties_none_listed {totals[tid].get('properties_none_listed')}, key {none[side]}")
        want = 'HUD lists no ' + side.replace('_', ' ')
        seen = {x['property_id'] for x in cv if x.get('view') == 'property' and want in json.dumps(x, ensure_ascii=False)}
        if seen != zero: bad.append(f'{side}: {len(seen)} property views say HUD lists none, {len(zero)} should')
    out.append((not bad, '; '.join(bad[:6]) or f"HUD lists no owner for {none['owner']} and no management agent for {none['management_agent']} properties; ID 0 is only on those property records"))

    bad = []
    sums = dict(reversed(l.split('  ', 1)) for l in open(os.path.join(B, 'SHA256SUMS'), encoding='utf-8').read().splitlines())
    raw = {}
    for f in ('data/explorer_index.json.gz', 'data/records_spine.json.gz'):
        p = os.path.join(B, f)
        if not os.path.exists(p): bad.append(f + ' missing'); continue
        b_ = open(p, 'rb').read()
        if sums.get(f) != hashlib.sha256(b_).hexdigest(): bad.append(f + ' not under the seal')
        try: raw[f] = gzip.decompress(b_)
        except Exception as e: bad.append(f'{f} does not unpack ({type(e).__name__})')
    if 'data/records_spine.json.gz' in raw and raw['data/records_spine.json.gz'] != open(os.path.join(B, 'data', 'records_spine.json'), 'rb').read(): bad.append('records_spine differs')
    if 'data/explorer_index.json.gz' in raw:
        x, s = json.loads(raw['data/explorer_index.json.gz']), d['slim_index']
        cols = ('spine_id', 'key_system', 'key_value', 'entity_id', 'visibility', 'label', 'name_as_listed', 'record_id')
        if x['rows'] != [[r[c] for c in cols] for r in d['spine']]: bad.append('rows differ from spine.json')
        if x['entities'] != [[e['entity_id'], e['name_as_listed']] for e in s['entities']]: bad.append('entities differ')
        bad += [k + ' differs' for k in ('facility_total', 'facility_unit', 'facility_entity_ids', 'spines', 'domain', 'jurisdiction') if x.get(k) != s.get(k)]
    out.append((not bad, '; '.join(bad[:6]) or f"both compact files are sealed and equal the plain files ({len(d['spine'])} rows, {len(d['records_spine'])} records)"))

    bad = []
    sa = [x for x in d['spine'] if x['spine_id'] == 'shared_address']
    behind = {x['record_id'] for x in sa}
    if any((x['visibility'], x['visibility_reason']) != ('admin', 'address_only') for x in sa): bad.append('shared_address row without address_only')
    if any(x['key_system'] == 'exact_name_text' and x['visibility_reason'] != 'name_only' for x in d['spine']): bad.append('exact-name row not name_only')
    if any(x['visibility_reason'] == 'address_only' and x['spine_id'] != 'shared_address' for x in d['spine']): bad.append('address_only outside shared_address')
    for where in ('records', 'records_spine'):
        if any(r['record_id'] in behind and (r.get('visibility'), r.get('visibility_reason')) != ('admin', 'address_only') for r in d[where]): bad.append(f'match record in {where} without address_only')
    out.append((not bad, '; '.join(bad[:6]) or f'{len(sa)} shared_address rows and their {len(behind)} match records say address_only'))
    return out
