"""Explorer pieces shared by every slice builder (WA elder care, WA mental health, later slices).

One body of code so the Prism explorer reads every slice one way. Call slice_parts() on a builder's
finished records, findings, quotes and entities, then write each returned file into the bundle and list it
in SHA256SUMS. Records are not changed.

Files written (paths inside the bundle; schema agreed with the Prism lane 2026-12-19):
  data/slim_index.json    {bundle, facility_total, facility_unit, entities:[{entity_id, id_system, name_as_listed}],
                           findings:[{finding_id, definition_id, status, kinds, count, count_unit, statement, not_shown,
                           record_count, visibility, visibility_reason}], spines, visibility, ...extra}
                          spines = {spine_id: {spine_id, file, rows, population_total, population_unit, [population_ids],
                                    visibility, ...}}: each spine declares its own population (the denominator its rows
                                    count against); ownership's is the facility roster unless a builder says otherwise
  data/spine.json         [{spine_id, key_system, key_value, entity_id, doc_id, record_id, name_as_listed, label,
                           visibility, visibility_reason, spine_row_id}]  sorted by (spine_id, key_value, entity_id, record_id);
                           spines: ownership (owner streams + name_only), then any extra_spines a builder passes
  data/records_spine.json [{record_id, doc_id, entity_id, stream, release, fields, visibility, visibility_reason}]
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
    person = ' '.join(t.strip() for t in (fields.get('FIRST NAME - OWNER', ''), fields.get('MIDDLE NAME - OWNER', ''), fields.get('LAST NAME - OWNER', '')) if t and t.strip())
    # 2026-12-21: where CMS leaves the organization and person names blank but gives a doing-business-as name, that name is used (it is the only name CMS lists for the row)
    return person or (fields.get('DOING BUSINESS AS NAME - OWNER') or '').strip()


def slice_parts(bundle, facility_total, facility_unit, records, findings, quotes, entities, owner_streams,
                name_only=None, extra_index=None, extra_spines=None, populations=None, domain=None, jurisdiction=None,
                owner_links=None):
    """Set visibility on findings and quotes (in place) and return {path: object} for the three explorer files.

    owner_streams: streams whose records carry 'ASSOCIATE ID - OWNER' (official ID; one public spine row per record).
    name_only: function(record) -> list of (key_system, key_value, entity_id, name_as_listed) for links made by name
               alone; each becomes an admin spine row labeled shared_detail_not_identity, and its record is admin.
               A link may instead be (key_system, key_value, entity_id, name_as_listed, label, reason), reason None = public.
    extra_spines: list of {'spine_id', 'links': function(record) -> list of (key_system, key_value, entity_id,
               name_as_listed, label, reason)}; reason None = public (official ID), 'name_only' = admin.
    populations: {spine_id: {'population_total', 'population_unit', optional 'population_ids'}}; ownership defaults to
               the facility roster (facility_total, facility_unit).
    owner_links: for slices whose owners carry an official ID other than CMS's (added 2026-12-20 for the housing slice,
               HUD owner participant IDs): function(record) -> list of (key_system, key_value, entity_id, name_as_listed).
               Each link becomes a public ownership row labeled official_id; entity_id is the place owned (it need not be
               the record's own entity). Left out (None), nothing below runs differently from the version before it.
    """
    for f in findings:
        f.update(vis('single_record' if len(f['record_ids']) == 1 else None))
    for q in quotes:
        q.update(vis('ocr_only' if q.get('text_from') == 'OCR' else None))

    spine, rec_vis = [], {}

    def add(ks, kv, ent, r, name, label, reason, sid='ownership'):
        row = {'spine_id': sid, 'key_system': ks, 'key_value': kv, 'entity_id': ent, 'doc_id': r['doc_id'],
               'record_id': r['record_id'], 'name_as_listed': name, 'label': label}
        row.update(vis(reason))
        row['spine_row_id'] = _sha('spine|' + json.dumps(row, sort_keys=True, ensure_ascii=False))
        spine.append(row)

    for r in records:
        olinks = owner_links(r) if owner_links else []
        if olinks:
            for ks, kv, ent, name in olinks:
                add(ks, kv, ent, r, name, 'official_id', None)
            rec_vis.setdefault(r['record_id'], None)
        elif r['stream'] in owner_streams:
            add(OWNER_KEY_SYSTEM, r['fields']['ASSOCIATE ID - OWNER'], r['entity_id'], r, owner_name(r['fields']), 'official_id', None)
            rec_vis.setdefault(r['record_id'], None)
        elif name_only:
            links = name_only(r)
            for link in links:
                # 2026-12-22: a link may carry its own label and reason (ks, kv, ent, name, label, reason), for name links that an equal address makes public;
                # a 4-item link is a name-only link, as before. A record is admin only if every link to it is admin.
                ks, kv, ent, name, label, reason = link if len(link) == 6 else (*link, NAME_ONLY_LABEL, 'name_only')
                add(ks, kv, ent, r, name, label, reason)
                prev = rec_vis.get(r['record_id'], 'unset')
                rec_vis[r['record_id']] = None if (prev is None or reason is None) else reason
    for xs in extra_spines or []:
        for r in records:
            for ks, kv, ent, name, label, reason in xs['links'](r):
                add(ks, kv, ent, r, name, label, reason, xs['spine_id'])
                # a record is admin in records_spine only if every link to it is admin
                prev = rec_vis.get(r['record_id'], 'unset')
                rec_vis[r['record_id']] = None if (prev is None or reason is None) else reason
    if len({x['spine_row_id'] for x in spine}) != len(spine):
        raise ValueError('duplicate spine rows')
    _order = ['ownership'] + [xs['spine_id'] for xs in extra_spines or []]
    spine.sort(key=lambda x: (_order.index(x['spine_id']), x['key_value'], x['entity_id'], x['record_id']))

    by_id = {r['record_id']: r for r in records}
    records_spine = []
    for rid in sorted(rec_vis):
        r = by_id[rid]
        row = {'record_id': rid, 'doc_id': r['doc_id'], 'entity_id': r['entity_id'], 'stream': r['stream'], 'release': r.get('release'), 'fields': r['fields']}
        row.update(vis(rec_vis[rid]))
        records_spine.append(row)

    cnt = lambda rows: {'public': sum(1 for x in rows if x['visibility'] == 'public'), 'admin': sum(1 for x in rows if x['visibility'] == 'admin')}
    osp = [x for x in spine if x['spine_id'] == 'ownership']
    own = [x for x in osp if x['label'] == 'official_id'] if owner_links else [x for x in spine if x['key_system'] == OWNER_KEY_SYSTEM]
    pops = {'ownership': {'population_total': facility_total, 'population_unit': facility_unit}}
    pops.update(populations or {})
    spines_ix = {'ownership': {'spine_id': 'ownership', 'file': 'data/spine.json', 'rows': len(osp), 'owner_ids': len({x['key_value'] for x in own}),
                               'entities_with_owner_rows': len({x['entity_id'] for x in own}),
                               'name_only_rows': sum(1 for x in osp if x['label'] == NAME_ONLY_LABEL), 'visibility': cnt(osp)} | pops['ownership']}
    for xs in extra_spines or []:
        sid = xs['spine_id']; xr = [x for x in spine if x['spine_id'] == sid]
        spines_ix[sid] = {'spine_id': sid, 'file': 'data/spine.json', 'rows': len(xr),
                          'official_id_rows': sum(1 for x in xr if x['visibility_reason'] is None),
                          'name_only_rows': sum(1 for x in xr if x['label'] == NAME_ONLY_LABEL), 'visibility': cnt(xr)} | pops[sid]
    index = {'bundle': bundle, 'facility_total': facility_total, 'facility_unit': facility_unit,
             'note': 'The bundle without its full records file, for viewers. Every value is copied from this same sealed bundle; '
                     'records the spine points to are in data/records_spine.json; any other record is fetched by doc_id + record_id from data/records.json.',
             'entities': [{k: e.get(k) for k in ('entity_id', 'id_system', 'name_as_listed')} for e in sorted(entities, key=lambda e: e['entity_id'])],
             'findings': [{k: f.get(k) for k in ('finding_id', 'definition_id', 'status', 'kinds', 'count', 'count_unit', 'statement', 'not_shown', 'visibility', 'visibility_reason')}
                          | {'record_count': len(f['record_ids'])} for f in sorted(findings, key=lambda f: f['finding_id'])],
             'spines': spines_ix,
             'records_spine': {'file': 'data/records_spine.json', 'rows': len(records_spine), 'visibility': cnt(records_spine)},
             'visibility': {'findings': cnt(findings), 'quotes': cnt(quotes),
                            'rule': "public unless the item rests on a single piece of evidence (Alexander's call); admin reasons: single_record, name_only, ocr_only; "
                                    "official records shown as published stay public. No build or decision date is written here: sealed files carry none."}}
    # domain (e.g. elder_care, mental_health) and jurisdiction (USPS code) let the explorer group slices; left out when not given, so older slices read the same
    if domain is not None: index['domain'] = domain
    if jurisdiction is not None: index['jurisdiction'] = jurisdiction
    if extra_index:
        index.update(extra_index)
    return {'data/slim_index.json': index, 'data/spine.json': spine, 'data/records_spine.json': records_spine}
