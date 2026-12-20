"""Explorer pieces shared by every slice builder (WA elder care, WA mental health, later slices).

One body of code so the Prism explorer reads every slice one way. Call slice_parts() on a builder's
finished records, findings, quotes and entities, then write each returned file into the bundle and list it
in SHA256SUMS. Records are not changed.

Files written (paths inside the bundle; schema agreed with the Prism lane 2026-12-19):
  data/slim_index.json    {bundle, facility_total, facility_unit, entities:[{entity_id, id_system, name_as_listed}],
                           findings:[{finding_id, definition_id, status, kinds, count, count_unit, statement, not_shown,
                           record_count, visibility, visibility_reason}], spines, visibility, ...extra}
  data/spine.json         [{spine_id, key_system, key_value, entity_id, doc_id, record_id, name_as_listed, label,
                           visibility, visibility_reason, spine_row_id}]  sorted by (key_value, entity_id, record_id)
  data/records_spine.json [{record_id, doc_id, entity_id, stream, fields, visibility, visibility_reason}]
                           only the records the spine points to, copied unchanged

Visibility (Alexander 2026-12-19 09:21 UTC: everything public; admin only where there is a single piece of evidence):
  public  - official records shown as published (they are the evidence), law text, text-layer quotes,
            findings resting on more than one record
  admin   - visibility_reason single_record (a finding resting on one record),
            name_only (a link made by name alone; label shared_detail_not_identity),
            ocr_only (a quote read only by OCR)
"""
import hashlib, json

OWNER_KEY_SYSTEM = 'cms_pecos_associate_id_owner'
NAME_ONLY_LABEL = 'shared_detail_not_identity'


def _sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def vis(reason=None):
    return {'visibility': 'admin', 'visibility_reason': reason} if reason else {'visibility': 'public', 'visibility_reason': None}


def owner_name(fields):
    """The owner's name exactly as CMS lists it: organization name, or first/middle/last for a person ('' when CMS gives none)."""
    org = (fields.get('ORGANIZATION NAME - OWNER') or '').strip()
    if org:
        return org
    return ' '.join(t.strip() for t in (fields.get('FIRST NAME - OWNER', ''), fields.get('MIDDLE NAME - OWNER', ''), fields.get('LAST NAME - OWNER', '')) if t and t.strip())


def slice_parts(bundle, facility_total, facility_unit, records, findings, quotes, entities, owner_streams,
                name_only=None, extra_index=None):
    """Set visibility on findings and quotes (in place) and return {path: object} for the three explorer files.

    owner_streams: streams whose records carry 'ASSOCIATE ID - OWNER' (official ID; one public spine row per record).
    name_only: function(record) -> list of (key_system, key_value, entity_id, name_as_listed) for links made by name
               alone; each becomes an admin spine row labeled shared_detail_not_identity, and its record is admin.
    """
    for f in findings:
        f.update(vis('single_record' if len(f['record_ids']) == 1 else None))
    for q in quotes:
        q.update(vis('ocr_only' if q.get('text_from') == 'OCR' else None))

    spine, rec_vis = [], {}

    def add(ks, kv, ent, r, name, label, reason):
        row = {'spine_id': 'ownership', 'key_system': ks, 'key_value': kv, 'entity_id': ent, 'doc_id': r['doc_id'],
               'record_id': r['record_id'], 'name_as_listed': name, 'label': label}
        row.update(vis(reason))
        row['spine_row_id'] = _sha('spine|' + json.dumps(row, sort_keys=True, ensure_ascii=False))
        spine.append(row)

    for r in records:
        if r['stream'] in owner_streams:
            add(OWNER_KEY_SYSTEM, r['fields']['ASSOCIATE ID - OWNER'], r['entity_id'], r, owner_name(r['fields']), 'official_id', None)
            rec_vis.setdefault(r['record_id'], None)
        elif name_only:
            links = name_only(r)
            for ks, kv, ent, name in links:
                add(ks, kv, ent, r, name, NAME_ONLY_LABEL, 'name_only')
            if links:
                rec_vis[r['record_id']] = 'name_only'
    if len({x['spine_row_id'] for x in spine}) != len(spine):
        raise ValueError('duplicate spine rows')
    spine.sort(key=lambda x: (x['key_value'], x['entity_id'], x['record_id']))

    by_id = {r['record_id']: r for r in records}
    records_spine = []
    for rid in sorted(rec_vis):
        r = by_id[rid]
        row = {'record_id': rid, 'doc_id': r['doc_id'], 'entity_id': r['entity_id'], 'stream': r['stream'], 'fields': r['fields']}
        row.update(vis(rec_vis[rid]))
        records_spine.append(row)

    cnt = lambda rows: {'public': sum(1 for x in rows if x['visibility'] == 'public'), 'admin': sum(1 for x in rows if x['visibility'] == 'admin')}
    own = [x for x in spine if x['key_system'] == OWNER_KEY_SYSTEM]
    index = {'bundle': bundle, 'facility_total': facility_total, 'facility_unit': facility_unit,
             'note': 'The bundle without its full records file, for viewers. Every value is copied from this same sealed bundle; '
                     'records the spine points to are in data/records_spine.json; any other record is fetched by doc_id + record_id from data/records.json.',
             'entities': [{k: e.get(k) for k in ('entity_id', 'id_system', 'name_as_listed')} for e in sorted(entities, key=lambda e: e['entity_id'])],
             'findings': [{k: f.get(k) for k in ('finding_id', 'definition_id', 'status', 'kinds', 'count', 'count_unit', 'statement', 'not_shown', 'visibility', 'visibility_reason')}
                          | {'record_count': len(f['record_ids'])} for f in sorted(findings, key=lambda f: f['finding_id'])],
             'spines': {'ownership': {'file': 'data/spine.json', 'rows': len(spine), 'owner_ids': len({x['key_value'] for x in own}),
                                      'entities_with_owner_rows': len({x['entity_id'] for x in own}),
                                      'name_only_rows': sum(1 for x in spine if x['label'] == NAME_ONLY_LABEL), 'visibility': cnt(spine)}},
             'records_spine': {'file': 'data/records_spine.json', 'rows': len(records_spine), 'visibility': cnt(records_spine)},
             'visibility': {'findings': cnt(findings), 'quotes': cnt(quotes),
                            'rule': "public unless the item rests on a single piece of evidence (Alexander's call); admin reasons: single_record, name_only, ocr_only; "
                                    "official records shown as published stay public. No build or decision date is written here: sealed files carry none."}}
    if extra_index:
        index.update(extra_index)
    return {'data/slim_index.json': index, 'data/spine.json': spine, 'data/records_spine.json': records_spine}
