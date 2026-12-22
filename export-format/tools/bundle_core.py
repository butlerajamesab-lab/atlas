"""Shared core for sealed export bundles (format spec v0.1 DRAFT).

One core, many domains: a domain builder (mental health, and later education, housing ...)
registers its documents, quotes, law, records, findings and gaps here, then writes the bundle.
The core owns what must be the same for every domain:

  * ids: doc_id = sha256(bytes); quote_id = sha256(doc_id|location|quote_text);
    record_id = sha256(stream|canonical fields); finding_id / gap_id from their definition text
  * quote checking: a quote must be found in the source text the domain hands over
  * count-unit check: a finding's stated count equals the distinct entities in its own records
  * no score-like field names anywhere (same list as the shared checker, check 8)
  * canonical JSON, SHA256SUMS, seal = sha256(SHA256SUMS), zip entries dated 1980-01-01

Nothing that varies between runs goes inside the seal. The elder-care builder
(build_wa_bundle.py) predates this core and is left as it is.
"""
import hashlib, json, os, re, zipfile, html

FORMAT_VERSION = '0.1-DRAFT'
sha_b = lambda b: hashlib.sha256(b).hexdigest()
sha_f = lambda p: sha_b(open(p, 'rb').read())
sha_s = lambda s: sha_b(s.encode('utf-8'))
S = lambda x: x[:12]
BAN = re.compile(r'score|confidence|grade|rank|risk|likelihood|probability|strength|weight', re.I)
KINDS = {'documented_contradiction', 'accountability_gap', 'legislative_gap', 'documented_anomaly'}
KIND_RULE = {
    'accountability_gap': 'a rule or process names a step (a remedy, a plan, a fine level) and the files show no sign of it',
    'documented_anomaly': 'two or more records set side by side; no rule is claimed to be broken',
    'documented_contradiction': 'the record conflicts with a rule whose text is quoted in the bundle',
    'legislative_gap': 'the law itself leaves the matter open, or closes it to the public'}
STATUS_RULE = {
    'candidate': 'computed from the files, but a stand-in or a missing field is involved',
    'found': 'every field the definition needs is in the files, and the count was recomputed from the records'}


def norm(s):
    return ' '.join(s.split())


def markup_text(path):
    """Text of an XML/HTML file: tags removed, entities unescaped, whitespace collapsed."""
    s = open(path, encoding='utf-8', errors='replace').read()
    return norm(html.unescape(re.sub(r'<[^>]+>', ' ', s)))


def canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1) + '\n'


def fmtv(v):
    if isinstance(v, list):
        return ' / '.join(fmtv(x) for x in v)
    if isinstance(v, int):
        return f'{v:,}'
    return str(v)


class BuildError(Exception):
    pass


class Bundle:
    def __init__(self, name, builder_path, builder_id, builder_version, scope):
        self.name, self.scope = name, scope
        self.builder = {'builder_id': builder_id, 'builder_version': builder_version,
                        'builder_sha256': sha_f(builder_path),
                        'core_sha256': sha_f(os.path.abspath(__file__))}
        self.documents, self.doc_by_key, self.doc_paths = [], {}, {}
        self.quotes, self.law, self.records, self.findings, self.gaps = [], [], [], [], []
        self.contradictions, self.routing, self.totals, self.flags = [], [], [], []
        self.entities = {}
        self.rec_by_id = {}
        self.columns_kept = {}

    # documents -----------------------------------------------------------
    def doc(self, key, path, doc_type, source_party, source_url, release, read_at_date, expect_sha=None, page_count=None):
        h = sha_f(path)
        if expect_sha and h != expect_sha:
            raise BuildError(f'input hash mismatch: {path}')
        if key in self.doc_by_key:
            raise BuildError('duplicate document key ' + key)
        self.documents.append({'doc_id': h, 'doc_type': doc_type, 'file_name': os.path.basename(path),
                               'source_party': source_party, 'source_url': source_url, 'release': release,
                               'read_at_date': read_at_date, 'page_count': page_count, 'layer': 'L1'})
        self.doc_by_key[key], self.doc_paths[key] = h, path
        return h

    # quotes and law ------------------------------------------------------
    def quote(self, doc_key, location, text, quote_kind, source_text, check_rule):
        if norm(text) not in source_text:
            raise BuildError(f'quote not found in its source ({doc_key} {location}): {text[:80]}')
        d = self.doc_by_key[doc_key]
        qid = sha_s(d + '|' + location + '|' + text)
        if qid not in {q['quote_id'] for q in self.quotes}:
            self.quotes.append({'quote_id': qid, 'doc_id': d, 'location': location, 'quote_text': text,
                                'quote_kind': quote_kind, 'checked_against_source': True,
                                'check_rule': check_rule, 'layer': 'L1'})
        return qid

    def law_row(self, cite, doc_key, location, text, source_text, read_on, check_rule):
        qid = self.quote(doc_key, location, text, 'law_text', source_text, check_rule)
        self.law.append({'cite': cite, 'quote_id': qid, 'read_on': read_on, 'source': 'verified_by_hand',
                         'rosetta_status': 'not_yet_read', 'layer': 'L1'})
        return qid

    def law_qid(self, cite):
        m = [x['quote_id'] for x in self.law if x['cite'] == cite]
        if len(m) != 1:
            raise BuildError('law cite not registered once: ' + cite)
        return m[0]

    # records -------------------------------------------------------------
    def record(self, stream, release, entity_id, id_system, name_as_listed, fields, doc_key, extra=None, layer='L1'):
        for k in fields:
            if BAN.search(k):
                raise BuildError(f'score-like field name in {stream}: {k}')
        rid = sha_s(stream + '|' + json.dumps(fields, sort_keys=True, ensure_ascii=False))
        if rid in self.rec_by_id:
            self.flag('duplicate_source_row:' + stream)
            return rid
        rec = {'record_id': rid, 'stream': stream, 'release': release, 'entity_id': entity_id,
               'fields': fields, 'doc_id': self.doc_by_key[doc_key], 'layer': layer}
        if extra:
            rec.update(extra)
        self.records.append(rec)
        self.rec_by_id[rid] = rec
        if entity_id not in self.entities:
            self.entities[entity_id] = {'entity_id': entity_id, 'id_system': id_system,
                                        'name_as_listed': name_as_listed, 'quote_ids': [], 'layer': 'L1'}
        return rid

    # findings, gaps, totals ---------------------------------------------
    def finding(self, definition_id, version, status, kinds, domains, statement, law_qids, record_ids,
                count, count_unit, not_shown, extra=None):
        if status not in STATUS_RULE or not kinds or not set(kinds) <= KINDS or not domains or not not_shown:
            raise BuildError('incomplete labels on ' + definition_id)
        ents = {self.rec_by_id[r]['entity_id'] for r in record_ids}
        if count != len(ents):
            raise BuildError(f'count-unit check: {definition_id} states {count} {count_unit} but its records hold {len(ents)} entities')
        fid = sha_s(definition_id + '|' + version + '|' + statement)
        f = {'finding_id': fid, 'definition_id': definition_id, 'definition_version': version, 'status': status,
             'kinds': sorted(kinds), 'domains': sorted(domains), 'layer': 'L3', 'statement': statement,
             'law_quote_ids': law_qids, 'record_ids': sorted(set(record_ids)), 'not_shown': not_shown,
             'count': count, 'count_unit': count_unit,
             'label_rule': {'kind': '; '.join(KIND_RULE[k] for k in sorted(kinds)), 'status': STATUS_RULE[status]}}
        if extra:
            f.update(extra)
        self.findings.append(f)
        return fid

    def gap(self, gap_type, item, why, blocks, where, flag=None):
        gid = sha_s(gap_type + '|' + item)
        self.gaps.append({'gap_id': gid, 'gap_type': gap_type, 'required_item': item, 'why_required': why,
                          'blocks': blocks, 'where_it_usually_comes_from': where, 'failure_flag': flag, 'layer': 'L4'})
        if flag:
            self.flag(flag)
        return gid

    def flag(self, name):
        if name not in self.flags:
            self.flags.append(name)

    def total(self, tid, what, value, count_unit, rule, doc_keys):
        self.totals.append({'id': tid, 'what': what, 'value': value, 'count_unit': count_unit, 'rule': rule,
                            'doc_ids': [self.doc_by_key[k] for k in doc_keys]})

    # write ---------------------------------------------------------------
    def write(self, out_dir, reports, manifest_extra, extra_files=None):
        data = {'documents': sorted(self.documents, key=lambda x: x['doc_id']),
                'quotes': sorted(self.quotes, key=lambda x: x['quote_id']),
                'entities': sorted(self.entities.values(), key=lambda x: x['entity_id']),
                'law': sorted(self.law, key=lambda x: x['cite']),
                'records': sorted(self.records, key=lambda x: x['record_id']),
                'findings': sorted(self.findings, key=lambda x: x['finding_id']),
                'gaps': sorted(self.gaps, key=lambda x: x['gap_id']),
                'contradictions': self.contradictions, 'routing': self.routing}
        for fl in self.flags:
            if fl not in {g['failure_flag'] for g in self.gaps}:
                raise BuildError('flag raised without a gap row: ' + fl)
        manifest = {'bundle': self.name, 'format_version': FORMAT_VERSION, 'builder': self.builder,
                    'scope': self.scope, 'totals': self.totals, 'flags_raised': sorted(self.flags),
                    'record_columns_kept': self.columns_kept,
                    'build_engine': {'definitions': sorted({f['definition_id'] + ' ' + f['definition_version'] for f in self.findings}),
                                     'label_rules': {'kind': KIND_RULE, 'status': STATUS_RULE}},
                    'seal_rule': 'seal = sha256 of SHA256SUMS bytes; SHA256SUMS lists manifest.json, data/*, report/*; the seal lives in export_meta.json',
                    'status_note': 'DRAFT bundle under a DRAFT format. Not a notice. Nothing has been sent.'}
        manifest.update(manifest_extra)
        files = {'manifest.json': canon(manifest)}
        for k, rows in data.items():
            files[f'data/{k}.json'] = canon(rows)
        for p, lines in reports.items():
            files[p] = '\n'.join(lines).rstrip() + '\n'
        for p, obj in (extra_files or {}).items():
            files[p] = obj if isinstance(obj, bytes) else canon(obj)   # bytes: a file the builder has already packed (.gz)
        sums = ''.join(f'{hashlib.sha256(files[p]).hexdigest() if isinstance(files[p], bytes) else sha_s(files[p])}  {p}\n' for p in sorted(files))
        files['SHA256SUMS'] = sums
        seal = sha_s(sums)
        os.makedirs(out_dir, exist_ok=True)
        for p, txt in files.items():
            fp = os.path.join(out_dir, p)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'wb').write(txt if isinstance(txt, bytes) else txt.encode('utf-8'))
        meta = {'seal': seal, 'note': 'Outside the seal. Holds what differs between runs; nothing here is evidence.',
                'built_by': 'Claude (mental health facilities lane)', 'run_label': os.environ.get('RUN_LABEL', '')}
        open(os.path.join(out_dir, 'export_meta.json'), 'w').write(canon(meta))
        zp = out_dir.rstrip('/') + '.zip'
        with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p in sorted(files):
                zi = zipfile.ZipInfo(p, date_time=(1980, 1, 1, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                zi.create_system = 3
                z.writestr(zi, files[p], compresslevel=9)
        return {'seal': seal, 'zip_sha256': sha_f(zp), 'files': len(files), 'records': len(self.records),
                'quotes': len(self.quotes), 'findings': len(self.findings), 'gaps': len(self.gaps),
                'flags': sorted(self.flags)}
