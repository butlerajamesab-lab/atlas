"""Shared pieces of the Washington owner join: reading the four sealed slices, turning records into party rows
by the field list, and the name and address normalizing taken from the Prism lane's link key
(explorer-link-visibility v0.5: V01, V02, V02b, V04). The link logic itself is NOT here: the builder and the
recount each have their own. Read-only. No network."""
import json, os, re, hashlib

BUNDLES = '/mnt/project-files/export-format/bundles'
TOOLS = '/mnt/project-files/export-format/tools'

def load_fields(path):
    return json.load(open(path))

def seal_of(folder):
    return hashlib.sha256(open(f'{BUNDLES}/{folder}/bundle/SHA256SUMS', 'rb').read()).hexdigest()

def read_records(folder):
    return json.load(open(f'{BUNDLES}/{folder}/bundle/data/records.json'))

# ---- normalizing (V02): uppercase, punctuation to spaces, runs of spaces to one. '#' is kept as its own token
# so that V02b can see it as a unit designator.
def norm(s):
    s = (s or '').upper().replace('#', ' # ')
    return re.sub(r'\s+', ' ', re.sub(r'[^\w#]+|_', ' ', s)).strip()

def name_key(s):
    k = norm(s).replace('#', '').strip()
    k = re.sub(r'\s+', ' ', k)
    return k if len(k) >= 4 and not k.replace(' ', '').isdigit() else ''

def zip5(z):
    d = re.sub(r'\D', '', z or '')
    return d[:5] if len(d) >= 5 else ''

_PO = re.compile(r'^(?:P O BOX|PO BOX|POST OFFICE BOX|P O BOX)\s+(\d+)\b')
def po_box(street):
    m = _PO.match(norm(street)); return m.group(1) if m else ''

def street_v02(street):
    return norm(street).replace(' # ', ' # ')

_UNITS = {'SUITE', 'STE', 'APT', 'UNIT', 'BLDG', 'FL', 'FLOOR', 'RM', 'ROOM', 'DEPT', '#'}
_DIR = {'NORTH': 'N', 'SOUTH': 'S', 'EAST': 'E', 'WEST': 'W', 'NORTHEAST': 'NE', 'NORTHWEST': 'NW', 'SOUTHEAST': 'SE', 'SOUTHWEST': 'SW',
        'N': 'N', 'S': 'S', 'E': 'E', 'W': 'W', 'NE': 'NE', 'NW': 'NW', 'SE': 'SE', 'SW': 'SW'}
_ORD = {'FIRST': '1ST', 'SECOND': '2ND', 'THIRD': '3RD', 'FOURTH': '4TH', 'FIFTH': '5TH', 'SIXTH': '6TH', 'SEVENTH': '7TH', 'EIGHTH': '8TH', 'NINTH': '9TH', 'TENTH': '10TH'}
_SUFFIX = None
def suffixes():
    global _SUFFIX
    if _SUFFIX is None:
        t = json.load(open(f'{TOOLS}/usps_pub28_c1_suffixes.json'))['suffixes']
        _SUFFIX = {k.upper(): v.upper() for k, v in t.items()} if isinstance(t, dict) else {x[0].upper(): x[1].upper() for x in t}
    return _SUFFIX

def street_v02b(street):
    """Prism link key v0.5, V02b. Returns '' when the line cannot pass (no leading street number)."""
    t = norm(street).split()
    if not t or not re.match(r'^\d', t[0]): return ''
    # drop a unit designator and the token after it, only after the street has begun (index 2 or later)
    i = 2
    while i < len(t):
        if t[i] in _UNITS and i + 1 < len(t):
            del t[i:i + 2]
        else:
            i += 1
    t = [_ORD.get(x, x) if k else x for k, x in enumerate(t)]
    t = [(_DIR[x] if k > 0 and x in _DIR else x) for k, x in enumerate(t)]
    sf = suffixes()
    j = len(t) - 1
    if j > 1 and t[j] in ('N', 'S', 'E', 'W', 'NE', 'NW', 'SE', 'SW'): j -= 1      # suffix sits before a trailing directional
    if j >= 1 and t[j] in sf: t[j] = sf[t[j]]
    return ' '.join(t)

# ---- party rows
def _get(rec, ref):
    if ref == 'entity_id': return rec['entity_id']
    if ref.startswith('fields.'): return rec['fields'].get(ref[7:], '')
    return rec['fields'].get(ref, '')

def _clean(v):
    return re.sub(r'\s+', ' ', str(v)).strip() if v is not None else ''

def _names(spec, f):
    if 'join' in spec: return [_clean(' '.join(x for x in (_clean(f.get(k, '')) for k in spec['join']) if x))]
    if 'first_nonblank' in spec:
        for k in spec['first_nonblank']:
            if _clean(f.get(k, '')): return [_clean(f[k])]
        return ['']
    if 'field' in spec: return [_clean(f.get(spec['field'], ''))]
    if 'list' in spec:
        v = f.get(spec['list']) or []
        return [_clean(x) for x in (v if isinstance(v, list) else [v])]
    raise ValueError(spec)

def party_rows(lane, records, fields):
    return _party_rows(lane, records, fields)

def keep_filter(rows, fields):
    """Applies each party type's keep_only_if after every lane's rows exist: keeps a row only when one of its ID values of the named system
    also sits on a row of the named other party type."""
    out = []; cache = {}
    for pt in fields['party_types']:
        k = pt.get('keep_only_if')
        if k: cache[pt['type']] = {v for r in rows if r['party_type'] == k['also_in_type'] for s, v in r['ids'] if s == k['id_system']}
    rule = {pt['type']: pt['keep_only_if'] for pt in fields['party_types'] if pt.get('keep_only_if')}
    for r in rows:
        k = rule.get(r['party_type'])
        if k and not any(s == k['id_system'] and v in cache[r['party_type']] for s, v in r['ids']): continue
        out.append(r)
    return out

def _party_rows(lane, records, fields):
    """Yields one dict per party row, in a fixed order: field-list order of party types, then record order, then list order."""
    ignore = set(fields['ignore_id_values'])
    types = [pt for pt in fields['party_types'] if pt['lane'] == lane]
    out = []
    for pt in types:
        streams = pt['stream'] if isinstance(pt['stream'], list) else [pt['stream']]
        for rec in records:
            if rec['stream'] not in streams: continue
            f = rec['fields']
            ids = []
            for idspec in pt['ids']:
                v = _clean(f.get(idspec['field'], ''))
                if not v or v in ignore: continue
                system = idspec['system'] if 'system' in idspec else idspec['system_by_side'].get(f.get(idspec['side_field']), '')
                if system: ids.append((system, v))
            if 'from_list' in pt['facility']:
                facs = [pt['facility']['prefix'] + _clean(x) for x in (f.get(pt['facility']['from_list']) or [])]
            elif 'join_fields' in pt['facility']:
                facs = [pt['facility']['prefix'] + ':'.join(_clean(f.get(k, '')) for k in pt['facility']['join_fields'])]
            else:
                facs = [pt['facility']['prefix'] + _clean(_get(rec, pt['facility']['from']))]
            role = _clean(f.get(pt['role']['field'], '')) if 'field' in pt['role'] else pt['role']['text']
            if 'prefix' in pt['role'] and role: role = pt['role']['prefix'] + role
            adr = None
            if 'address' in pt:
                a = pt['address']; g = lambda k: _clean(f.get(a[k], '')) if a.get(k) else ''
                adr = {'street': g('street'), 'city': g('city'), 'state': g('state'), 'zip': g('zip')}
                if not any(adr.values()): adr = None
            for k, nm in enumerate(_names(pt['name'], f)):
                if not nm and not ids: continue          # no name and no usable ID: not a party row
                out.append({'party_type': pt['type'], 'lane': lane, 'stream': rec['stream'], 'record_id': rec['record_id'], 'doc_id': rec.get('doc_id'),
                            'entity_id': rec['entity_id'], 'list_position': k, 'kind': pt['kind'], 'name_as_listed': nm, 'role_as_listed': role,
                            'ids': ids, 'address': adr, 'facilities': facs if 'from_list' in pt['facility'] else facs})
    return out
