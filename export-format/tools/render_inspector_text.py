#!/usr/bin/env python3
"""Readable companion to a sealed WA bundle: the inspectors' own words for the
F600 (abuse) and F609 (reporting) citations, beside the law CMS cites.

Usage: python3 -I render_inspector_text.py <bundle_dir> <out.html>
Built only from the bundle's data files. Not part of the seal.
"""
import html, json, os, sys
B, OUT = sys.argv[1], sys.argv[2]
D = lambda k: json.load(open(os.path.join(B, 'data', k + '.json'), encoding='utf-8'))
recs = D('records'); Q = {q['quote_id']: q for q in D('quotes')}; docs = {d['doc_id']: d for d in D('documents')}
F = {f['definition_id']: f for f in D('findings')}
seal = json.load(open(os.path.join(B, 'export_meta.json')))['seal']
e = html.escape
names = {r['entity_id']: r['fields']['Provider Name'] for r in recs if r['stream'] == 'cms_provider_info'}
vb = sorted((r for r in recs if r['stream'] == 'atlas_2567_verbatim' and r['fields']['tag'] in ('0600', '0609')),
            key=lambda r: (r['entity_id'], r['fields']['survey_date'], r['fields']['tag']))
_txt = {(r['entity_id'], r['fields']['survey_date']) for r in recs if r['stream'] == 'atlas_2567_verbatim'}
missing = [r for r in recs if r['stream'] == 'atlas_2567_copies' and (r['entity_id'], r['fields']['survey_date']) not in _txt]
css = """body{font-family:Georgia,serif;max-width:46em;margin:auto;color:#1d2733;line-height:1.5;font-size:11pt}
h1{font-size:20pt;margin-bottom:.2em}h2{font-size:14pt;margin-top:1.6em;border-bottom:1px solid #c9d1da;padding-bottom:.2em;page-break-after:avoid}
h3{font-size:11.5pt;margin:1.2em 0 .2em;font-family:sans-serif;page-break-after:avoid}
.meta{font-family:sans-serif;font-size:8.5pt;color:#59636e}.box{border:1px solid #c9d1da;background:#f6f8fa;padding:.6em .9em;font-family:sans-serif;font-size:9.5pt}
blockquote{margin:.4em 0 .8em 0;padding:.3em .8em;border-left:3px solid #8a9bb0;background:#fbfcfd}
blockquote.ocr{border-left:3px dashed #b0884a;background:#fdfaf4}.lab{font-family:sans-serif;font-size:8pt;color:#59636e;display:block;margin-bottom:.2em}
.law{border-left:3px solid #2f5d8a}"""
H = [f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>Inspectors\' words: abuse and reporting citations, WA</title><style>{css}</style></head><body>']
H.append("<h1>The inspectors' own words: abuse and failure-to-report citations, Washington</h1>")
H.append(f'<p class="meta">Companion to sealed bundle {seal}. Built from the bundle\'s data only; not part of the seal.</p>')
H.append('<div class="box"><b>Draft. Not a notice.</b> Nothing has been sent. These are the surveys where CMS cited both F600 (abuse) and F609 (reporting) at the same inspection. '
         'Each passage is printed as it appears on the inspection report (CMS-2567), with spacing collapsed. '
         '<b>Solid bar</b> = read from the PDF\'s text layer and checked word for word, in order, against the PDF. '
         '<b>Dashed bar</b> = read by OCR from a scanned page: it can hold recognition errors and the form\'s header lines, and it is not checked. '
         'Residents and staff appear only under the labels CMS uses (Resident 22, Staff A). The grade shown is CMS\'s; the files do not show when a suspicion arose or when a report was made.</div>')
H.append('<h2>The law CMS cites for these two tags</h2>')
for q in sorted(F['atlas.first_count.abuse_and_failure_to_report_same_survey']['law_quote_ids'], key=lambda q: (not Q[q]['location'].startswith('42 CFR'), Q[q]['location'])):
    H.append(f'<blockquote class="law"><span class="lab">{e(Q[q]["location"])}</span>{e(Q[q]["quote_text"])}</blockquote>')
H.append(f'<h2>The citations ({len(vb)} with text)</h2>')
if missing:
    H.append('<p class="meta">No inspector text is held for: ' + ', '.join(f"{e(names.get(r['entity_id'], ''))} ({r['entity_id']}) survey {r['fields']['survey_date']}" for r in missing) + '.</p>')
for r in vb:
    f = r['fields']; d = docs[f['pdf_sha256']]
    H.append(f"<h3>{e(names.get(r['entity_id'], ''))} ({r['entity_id']}), survey {f['survey_date']}, F{f['tag']}, CMS grade {f['cms_scope_severity']}</h3>")
    H.append(f"<p class=\"meta\">{e(d['source_party'])}. File fingerprint {d['doc_id'][:16]}…, pages {', '.join(map(str, f['pages']))}. Text: {e(f['text_from'])}.</p>")
    for qid in r['quote_ids']:
        q = Q[qid]; ocr = q['text_from'] != 'text layer'
        lab = ('OCR, not checked' if ocr else 'text layer, checked against the PDF') + ', ' + q['location'].split(' (')[0]
        H.append(f'<blockquote class="{"ocr" if ocr else ""}"><span class="lab">{e(lab)}</span>{e(q["quote_text"])}</blockquote>')
H.append('</body></html>')
open(OUT, 'w', encoding='utf-8').write('\n'.join(H))
print(OUT, len(vb), 'citations')
