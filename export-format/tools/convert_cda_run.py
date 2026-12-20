#!/usr/bin/env python3
"""Convert a CDA v1.0-PATCH3 run export (zip) into a sealed export bundle (format spec v0.1 DRAFT).

Usage: python3 -I convert_cda_run.py <cda_run.zip> <out_dir>

Carries every CDA value as it was produced, labelled with where it came from and how
CDA made it. Repairs nothing silently: each defect found in the run becomes a flag and
a gap. Drops only CDA's per-quote "confidence" field (exports carry facts, not scores),
and records the drop in the manifest. Never reads the clock. Writes no database.
"""
import hashlib, json, os, re, sys, zipfile

FORMAT_VERSION = '0.1-DRAFT'
ZIP, OUT = sys.argv[1], sys.argv[2]
sha_b = lambda b: hashlib.sha256(b).hexdigest()
sha_s = lambda s: sha_b(s.encode('utf-8'))
BUILDER = {'builder_id': 'export.bundle_builder.cda_run_converter', 'builder_version': '0.1.0',
           'builder_sha256': sha_b(open(os.path.abspath(__file__), 'rb').read())}

zb = open(ZIP, 'rb').read()
ZIP_ID = sha_b(zb)
z = zipfile.ZipFile(ZIP)
J = lambda n: json.loads(z.read(n).decode('utf-8'))
man = J('manifest.json')
S = {k: J(f'data/{n}.json') for k, n in [('S1', 'S1_document_index'), ('S2', 'S2_quote_ledger'), ('S3', 'S3_claim_ledger'),
     ('S4', 'S4_denial_reason_ledger'), ('S5', 'S5_policy_clause_ledger'), ('S6', 'S6_comparison_matrix'),
     ('S7', 'S7_evidence_gap_register'), ('S8', 'S8_contradiction_register')]}
t7 = z.read('t7/t7_transcripts.jsonl')
RUN = man['run_id']
flags = []

# ── documents ────────────────────────────────────────────────────────────
documents = [{'doc_id': ZIP_ID, 'doc_type': 'cda_run_export', 'file_name': os.path.basename(ZIP), 'bytes_present': True,
              'source_party': 'CDA engine ' + man['engine_version'], 'run_id': RUN, 'page_count': None, 'layer': 'L1',
              'note': 'The run as CDA exported it. Every value below is read from this file.'}]
doc_by_sha = {}
for d in S['S1']:
    documents.append({'doc_id': d['sha256'], 'doc_type': d['doc_type'], 'file_name': d['file_name'], 'bytes_present': False,
                      'source_party': d['source'], 'page_count': d['page_count'], 'layer': 'L1',
                      'note': "Listed by CDA's own sha256. The bytes are not in the run export."})
    doc_by_sha[d['sha256']] = d
flags.append('source_bytes_absent')

# ── quotes ───────────────────────────────────────────────────────────────
quotes, qid_by_cda = [], {}
bad_hash = 0
for q in S['S2']:
    if sha_s(q['quote_text']) != q['quote_hash']: bad_hash += 1
    loc = f"page {q['page']}, {q['location_hint']}"
    qid = sha_s(q['doc_sha256'] + '|' + loc + '|' + q['quote_text'])
    qid_by_cda[q['quote_hash']] = qid
    quotes.append({'quote_id': qid, 'doc_id': q['doc_sha256'], 'location': loc, 'quote_text': q['quote_text'],
                   'cda_quote_hash': q['quote_hash'], 'cda_category_tag': q['category_tag'],
                   'extraction_method': q['extraction_method'], 'layer': 'L1',
                   'verified_against_source': False, 'carried_from': ZIP_ID + ':data/S2_quote_ledger.json'})
if bad_hash: flags.append('cda_quote_hash_mismatch')
dropped_confidence = sorted({q.get('confidence') for q in S['S2'] if 'confidence' in q})
Q = lambda hs: sorted(qid_by_cda[h] for h in (hs or []))
unresolved = [h for st in ('S3', 'S4', 'S5', 'S6') for r in S[st]
              for h in (r.get('source_quote_hashes') or []) + (r.get('supporting_quote_hashes') or []) if h not in qid_by_cda]
if unresolved: flags.append('cda_quote_reference_unresolved')
quotes_per_doc = {sh: sum(1 for q in S['S2'] if q['doc_sha256'] == sh) for sh in doc_by_sha}

# ── records (what CDA produced, verbatim) ────────────────────────────────
records = []
def rec(stream, key, fields, qids, layer, method):
    r = {'record_id': sha_s(stream + '|' + RUN + '|' + key), 'stream': stream, 'entity_id': None, 'fields': fields,
         'quote_ids': qids, 'layer': layer, 'method': method, 'carried_from': ZIP_ID}
    records.append(r); return r['record_id']
claim = S['S3'][0]
claim_rid = rec('cda_claim', 'S3', {k: v for k, v in claim.items() if k != 'source_quote_hashes'},
                Q(claim['source_quote_hashes']), 'L2', 'cda_T3')
reason_rid = {}
for r in S['S4']:
    h = r['source_quote_hashes'][0]
    reason_rid[h] = rec('cda_denial_reason', h, {k: v for k, v in r.items() if k != 'source_quote_hashes'},
                        Q(r['source_quote_hashes']), 'L2', 'cda_T4')
clause_rid = {}
for c in S['S5']:
    clause_rid[c['clause_identifier']] = rec('cda_policy_clause', c['clause_identifier'],
                                             {k: v for k, v in c.items() if k != 'source_quote_hashes'},
                                             Q(c['source_quote_hashes']), 'L2', 'cda_T5')
row_rid = {}
for i, s in enumerate(S['S6']):
    row_rid[i] = rec('cda_comparison_row', s['reason_identifier'] + '|' + str(s['clause_identifier']),
                     {k: v for k, v in s.items() if k != 'supporting_quote_hashes'},
                     Q(s['supporting_quote_hashes']), 'L3', 'cda_T6_' + s['resolution_method'])

# ── defects in the run, each checked against the run's own files ─────────
llm_rows = [i for i, s in enumerate(S['S6']) if s['resolution_method'] != 'deterministic']
if llm_rows: flags.append('cda_llm_assisted_rows')
admin = re.search(r'Plan Administrator: ([^\n]+)', ' '.join(q['quote_text'] for q in S['S2']))
if admin and claim.get('insurer_name') and claim['insurer_name'] != admin.group(1).strip():
    flags.append('cda_insurer_name_not_a_name')
sig = [h for h, rid in reason_rid.items()
       if re.search(r'\bMD\b|Medical Director', next(r for r in S['S4'] if r['source_quote_hashes'][0] == h)['cited_facts_verbatim'] or '')]
if sig: flags.append('cda_cited_facts_is_signature_block')
sup_missing = [i for i, s in enumerate(S['S6']) if s['match_type'] == 'supported' and s.get('missing_evidence')]
if sup_missing: flags.append('cda_supported_with_missing_evidence')
dup_terms = [c['clause_identifier'] for c in S['S5'] if c.get('defined_terms') and len(c['defined_terms']) != len(set(c['defined_terms']))]
if dup_terms: flags.append('cda_defined_terms_duplicated')
if any('failure_flag' not in g for g in S['S7']) and man.get('failure_flags'):
    flags.append('cda_s7_failure_flag_dropped')
if 'F3' in man.get('failure_flags', []): flags.append('cda_F3_no_clause_link')
if not man.get('run_complete'): flags.append('cda_run_incomplete')

# ── findings: only what can be read off the quotes ───────────────────────
REF = re.compile(r'\bSection\b|§|\bCPB\b|Policy Bulletin|Certificate of Coverage', re.I)
defined = sorted({t.lower() for c in S['S5'] for t in (c.get('defined_terms') or [])})
no_ref = []
for r in S['S4']:
    t = r['reason_text_verbatim']
    if not REF.search(t) and not any(d in t.lower() for d in defined):
        no_ref.append(r['source_quote_hashes'][0])
findings = []
DEF = 'export.cda.denial_reason_names_no_policy_provision'
if no_ref:
    fid = sha_s(DEF + '|0.1.0|' + RUN)
    findings.append({'finding_id': fid, 'definition_id': DEF, 'definition_version': '0.1.0', 'status': 'found',
                     'kinds': ['documented_anomaly'], 'domains': ['case_documents'], 'layer': 'L3',
                     'statement': f'{len(no_ref)} of {len(S["S4"])} denial reasons, as quoted, name no section, bulletin or certificate and use none of the terms the policy defines',
                     'rule': 'reason text has no match for Section, §, CPB, Policy Bulletin or Certificate of Coverage, and contains none of the defined terms in the policy clauses (' + ', '.join(defined) + ')',
                     'law_quote_ids': [], 'record_ids': sorted(reason_rid[h] for h in no_ref),
                     'evidence_quote_ids': Q(no_ref), 'count': len(no_ref), 'count_unit': 'denial reasons',
                     'not_shown': ['Whether these criteria come from CPB-2024-SPINE-003, which another reason in the same letter cites; the bulletin is not among the documents',
                                   "Whether the letter's wording matches the quote: the letter's bytes are not in the run export, so no quote here is checked against its source"]})
F_ID = findings[0]['finding_id'] if findings else None

# ── gaps ─────────────────────────────────────────────────────────────────
def gap(gtype, item, why, blocks, where, flag=None, carried=None):
    g = {'gap_id': sha_s(gtype + '|' + item), 'gap_type': gtype, 'required_item': item, 'why_required': why,
         'blocks': blocks, 'where_it_usually_comes_from': where, 'failure_flag': flag, 'layer': 'L4'}
    if carried: g['carried_from_cda'] = carried
    return g
absent = [d['file_name'] for d in S['S1']]
gaps = [
 gap('document_not_held', 'The bytes of ' + ', '.join(absent),
     'End check 1 compares each document with its bytes, and no quote can be checked against its source without them',
     ['end check 1', 'every quote'], 'the person who ran the case (CDA input upload)', 'source_bytes_absent'),
 gap('document_not_held', 'BlueCrest Clinical Policy Bulletin CPB-2024-SPINE-003',
     'A denial reason cites it, and the policy says bulletins are available upon request; without it no reason can be checked against the criteria it names',
     [F_ID] + [row_rid[i] for i, s in enumerate(S['S6']) if 'CPB-2024-SPINE-003' in (s.get('missing_evidence') or '')],
     'the insurer, on request (policy section 4.2)'),
 gap('coverage', f"Quotes from claim-summary.txt (CDA end condition 2): {quotes_per_doc.get(next(d['sha256'] for d in S['S1'] if d['doc_type'] == 'claim_summary'), 0)} quotes",
     "CDA requires at least one quote from every input document; the insured's own account is unquoted",
     [claim_rid], 'a rerun with the claim summary text', 'cda_run_incomplete'),
 gap('field_not_extracted', 'Claim fields left empty and not flagged (CDA end condition 3): ' +
     ', '.join(k for k in ('claim_id', 'loss_date', 'claimed_items', 'claimed_amount', 'paid_amount') if claim.get(k) is None),
     'CDA requires each empty claim field to be flagged as a gap; only coverage type was',
     [claim_rid], 'the claim summary and the denial letter'),
 gap('process_record_missing', 'T7 transcripts (t7_transcripts.jsonl is ' + str(len(t7)) + ' bytes)',
     'Two comparison rows say they were made with model assistance; nothing records what was asked or answered',
     [row_rid[i] for i in llm_rows], 'the CDA run log', 'cda_llm_assisted_rows'),
]
for g in S['S7']:
    links = [reason_rid[h] for h in g['linked_reason_identifiers'] if h in reason_rid]
    gaps.append(gap('cda_' + g['gap_type'], g['required_item'], g['why_required'], links or [claim_rid],
                    g['how_to_obtain'], 'cda_F3_no_clause_link' if g['linked_transformation'] == 'T6' else None, carried=g))
FLAG_WHY = {
 'cda_insurer_name_not_a_name': f"CDA's claim ledger names the insurer as \"{claim.get('insurer_name')}\", a sentence fragment; the policy quote names the plan administrator as {admin.group(1).strip() if admin else ''}",
 'cda_cited_facts_is_signature_block': "One reason's cited facts field holds the letter's signature block, not facts",
 'cda_supported_with_missing_evidence': 'A comparison row is marked supported while its own missing evidence field names the bulletin it depends on',
 'cda_defined_terms_duplicated': 'A policy clause lists each defined term twice',
 'cda_s7_failure_flag_dropped': "CDA's export leaves the failure flag off its gap rows (BundleS7Row has no failure_flag field), though the run raised F3",
 'cda_llm_assisted_rows': 'Two of three comparison rows were resolved with model assistance; under the Luminari rules they are kept only as a record of what CDA produced, never as findings',
 'cda_F3_no_clause_link': 'CDA flag F3: a denial reason could not be linked to any policy clause',
 'cda_run_incomplete': 'CDA marked the run incomplete: unmet end conditions ' + ', '.join(map(str, man.get('unmet_end_conditions', []))),
 'source_bytes_absent': 'The three source documents are listed by hash only',
 'cda_quote_hash_mismatch': 'A CDA quote hash does not equal sha256 of its text',
 'cda_quote_reference_unresolved': 'A CDA row points to a quote hash that is not in its quote ledger'}
have = {g['failure_flag'] for g in gaps}
for fl in sorted(set(flags)):
    if fl not in have:
        gaps.append(gap('failure_flag', fl, FLAG_WHY[fl], ['CDA engine defect list'], 'CDA engine (Lighthouse lane)', fl))

# ── canonical writing ────────────────────────────────────────────────────
def canon(obj): return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1) + '\n'
ID = {'documents': 'doc_id', 'quotes': 'quote_id', 'entities': 'entity_id', 'law': 'quote_id', 'records': 'record_id',
      'findings': 'finding_id', 'gaps': 'gap_id', 'contradictions': 'contradiction_id', 'routing': 'route_id'}
data = {'documents': documents, 'quotes': quotes, 'entities': [], 'law': [], 'records': records, 'findings': findings,
        'gaps': gaps, 'contradictions': [], 'routing': []}
for k in data: data[k] = sorted(data[k], key=lambda r: r[ID[k]])

P = lambda x: x[:12]
qt = {q['quote_id']: q for q in quotes}
recs = {r['record_id']: r for r in records}
one = lambda s: re.sub(r'\s+', ' ', s).strip()
def r01():
    L = ['# 01. The record', '', f'_CDA run {RUN} (engine {man["engine_version"]}), a synthetic test case, converted as produced._', '',
         '## Documents', '']
    for d in data['documents']:
        L.append(f"- {d['file_name']} ({d['doc_type']}, from {d['source_party']}): " +
                 ('bytes present' if d['bytes_present'] else f"bytes not in the run; {quotes_per_doc.get(d['doc_id'], 0)} quotes") + f". [D:{P(d['doc_id'])}]")
    L += ['', '## Claim, as CDA extracted it', '']
    for k in sorted(claim):
        if k == 'source_quote_hashes': continue
        note = ' (as CDA extracted it; not a name: see flag cda_insurer_name_not_a_name in report 03)' \
            if k == 'insurer_name' and 'cda_insurer_name_not_a_name' in flags else ''
        L.append(f"- {k}: {json.dumps(claim[k], ensure_ascii=False)}{note} [R:{P(claim_rid)}]")
    L += ['', '## Denial reasons, quoted', '']
    for h, rid in sorted(reason_rid.items(), key=lambda x: x[1]):
        L.append(f"- \"{one(qt[qid_by_cda[h]]['quote_text'])}\" [Q:{P(qid_by_cda[h])}] [R:{P(rid)}]")
    L += ['', '## Policy clauses, by heading', '']
    for cid, rid in sorted(clause_rid.items(), key=lambda x: x[1]):
        L.append(f"- {cid.split('::')[0]} [R:{P(rid)}]")
    L += ['', '## Comparison rows (what CDA concluded, and how)', '']
    for i, rid in sorted(row_rid.items(), key=lambda x: x[1]):
        s = S['S6'][i]
        L.append(f"- Reason {P(qid_by_cda[s['reason_identifier']])} against {str(s['clause_identifier']).split('::')[0]}: {s['match_type']}"
                 f" ({s['resolution_method']}{'; kept as a record only' if s['resolution_method'] != 'deterministic' else ''}). [R:{P(rid)}]")
    return L
def r02():
    L = ['# 02. Findings', '', '_Only what can be read off the quotes. Rows CDA resolved with model assistance stay in report 01 as records._', '']
    for f in data['findings']:
        L += [f"## {f['definition_id']} (v{f['definition_version']})", '',
              f"- Status: {f['status']}. Kind: {', '.join(f['kinds'])}. Domains: {', '.join(f['domains'])}. [F:{P(f['finding_id'])}]",
              f"- {f['statement']}. [F:{P(f['finding_id'])}]", f"- Rule: {f['rule']}. [F:{P(f['finding_id'])}]"]
        for q in f['evidence_quote_ids']:
            L.append(f"- Quoted: \"{one(qt[q]['quote_text'])}\" [Q:{P(q)}]")
        L.append(f"- Law quoted: none. This finding reads a letter against its own policy; it states no rule of law. [F:{P(f['finding_id'])}]")
        for n in f['not_shown']:
            L.append(f"- Not shown by these files: {n}. [F:{P(f['finding_id'])}]")
    return L
def r03():
    L = ['# 03. Gaps and conflicts', '', '## Gaps', '']
    for g in data['gaps']:
        L.append(f"- {g['required_item'].rstrip('.')}. Why: {g['why_required'].rstrip('.')}. Blocks: {', '.join(P(b) if re.fullmatch('[0-9a-f]{64}', b or '') else str(b) for b in g['blocks'])}."
                 + (f" Failure flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" [G:{P(g['gap_id'])}]")
    L += ['', '## Failure flags raised in this conversion', '']
    gid = {g['failure_flag']: g['gap_id'] for g in gaps if g['failure_flag']}
    L += [f"- {fl} [G:{P(gid[fl])}]" for fl in sorted(set(flags))]
    L += ['', '## Contradictions', '', '_None. CDA recorded no contradiction rows, and none were added._', '']
    return L
def r04():
    L = ['# 04. Findings packet', '', '## 1. Record summary', '',
         f"- {len(quotes)} quotes, {len(records)} records, {len(findings)} finding, {len(gaps)} gaps. [D:{P(ZIP_ID)}]", '',
         '## 2. Findings', '']
    for f in data['findings']:
        L.append(f"- ({f['status']}; {', '.join(f['kinds'])}) {f['statement']}. [F:{P(f['finding_id'])}]")
    L += ['', '## 3. Gaps', '', f"- {len(gaps)} gaps are listed in report 03. [G:{P(data['gaps'][0]['gap_id'])}]", '', '## 4. Document index', '']
    for d in data['documents']:
        L.append(f"- {d['file_name']}, sha256 {d['doc_id']}. [D:{P(d['doc_id'])}]")
    return L
reports = {'report/01-record.md': r01(), 'report/02-findings.md': r02(), 'report/03-gaps-and-conflicts.md': r03(),
           'report/04-findings-packet.md': r04()}

manifest = {'bundle': f'CDA run {RUN}, converted (synthetic test case)', 'format_version': FORMAT_VERSION, 'builder': BUILDER,
            'source_run': {'run_id': RUN, 'engine_version': man['engine_version'], 'created_at': man['created_at'],
                           'run_complete': man['run_complete'], 'unmet_end_conditions': man['unmet_end_conditions'],
                           'failure_flags': man['failure_flags'], 'row_counts': man['row_counts'], 'zip_sha256': ZIP_ID},
            'mapping': {'S1': 'documents', 'S2': 'quotes', 'S3': 'records cda_claim', 'S4': 'records cda_denial_reason',
                        'S5': 'records cda_policy_clause', 'S6': 'records cda_comparison_row', 'S7': 'gaps', 'S8': 'contradictions',
                        'O1-O4': 'report 01-04 (rebuilt from data, every line cited)'},
            'fields_dropped': [{'cda_field': 'S2.confidence', 'values_seen': dropped_confidence, 'why': 'exports carry facts, not scores'}],
            'flags_raised': sorted(set(flags)),
            'seal_rule': 'seal = sha256 of SHA256SUMS bytes; SHA256SUMS lists manifest.json, data/*, report/*; the seal lives in export_meta.json',
            'status_note': 'DRAFT bundle under a DRAFT format, from a synthetic test run. Not a notice. Nothing has been sent.'}
files = {'manifest.json': canon(manifest)}
for k, rows in data.items(): files[f'data/{k}.json'] = canon(rows)
for p, lines in reports.items(): files[p] = '\n'.join(lines).rstrip() + '\n'
sums = ''.join(f'{sha_s(files[p])}  {p}\n' for p in sorted(files))
files['SHA256SUMS'] = sums
seal = sha_s(sums)
os.makedirs(OUT, exist_ok=True)
for p, txt in files.items():
    os.makedirs(os.path.dirname(os.path.join(OUT, p)) or OUT, exist_ok=True)
    open(os.path.join(OUT, p), 'w', encoding='utf-8', newline='\n').write(txt)
open(os.path.join(OUT, 'export_meta.json'), 'w').write(canon({'seal': seal, 'note': 'Outside the seal. Nothing here is evidence.',
                                                              'built_by': 'Claude (export-format thread)'}))
zp = OUT.rstrip('/') + '.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zo:
    for p in sorted(files):
        zi = zipfile.ZipInfo(p, date_time=(1980, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16; zi.create_system = 3
        zo.writestr(zi, files[p], compresslevel=9)
print(json.dumps({'seal': seal, 'zip_sha256': sha_b(open(zp, 'rb').read()), 'quotes': len(quotes), 'records': len(records),
                  'findings': len(findings), 'gaps': len(gaps), 'flags': sorted(set(flags))}, indent=1))
