// Pharmacy lane, nursing-home side: inspectors' words for every WA CMS citation row with tag
// F605, F756, F757 or F758 (CMS NH_HealthCitations_Nov2026), read from the WA DSHS copies of the
// CMS-2567 already held (atlas-dshs-reports/pdfs). Reuses the verbatim lane's state-copy reader
// (state.mjs -> Atlas src/adapters/cmsForm2567Text.js, summary-statement column only).
// Residents appear only under the reports' own de-identified labels; no other identifying step is added.
// Usage: node run_pharm_tags.mjs <targets.json> <local_pdf_root> <out.jsonl>
import { readFileSync, writeFileSync } from 'fs';
import { readStateCopy } from './state.mjs';

const [, , TARGETS, ROOT, OUT] = process.argv;
const T = JSON.parse(readFileSync(TARGETS, 'utf8'));
const iso = d => { const [m, dd, y] = d.split('/'); return `${y}-${m}-${dd}`; };
const out = []; const cache = new Map();
for (const key of Object.keys(T.events).sort()) {
  const [ccn, date] = key.split('|');
  const rows = T.events[key];
  const files = T.files[key] || [];
  for (const [tag, grade] of rows) {
    let hit = null;
    for (const f of files) {
      if (!cache.has(f)) cache.set(f, await readStateCopy(ROOT + '/' + f));
      const r = cache.get(f);
      const c = r.citations.find(c => c.tag === tag && c.form_ccn === ccn && c.form_dates.map(iso).includes(date));
      if (c) { hit = { f, r, c }; break; }
    }
    const base = { ccn, survey_date: date, tag: 'F' + tag.slice(1), cms_tag: tag, cms_scope_severity: grade };
    if (!hit) {
      out.push({ ...base, status: files.length ? 'held: tag block not found in the text layer of the copies held (scanned pages cannot be read on this machine)' : 'held: no copy of this inspection report is held',
                 pdf_paths: files.map(f => 'atlas-dshs-reports/pdfs/' + f) });
      continue;
    }
    const segs = hit.c.segments;
    const textSegs = segs.filter(s => s.from === 'text layer' && s.text);
    const ocrPages = segs.filter(s => s.from === 'OCR').map(s => s.page);
    const printed = (textSegs[0]?.text.match(/SS\s?=\s?([A-L])/) || [])[1] || null;
    out.push({ ...base, status: ocrPages.length ? 'text layer, with scanned pages not read' : 'text layer',
               source: 'WA DSHS RCS locator copy of the CMS-2567', pdf_path: 'atlas-dshs-reports/pdfs/' + hit.f, pdf_sha256: hit.r.sha256,
               pages: hit.c.pages, scanned_pages_not_read: ocrPages, printed_scope_severity: printed,
               printed_grade_matches_cms: printed ? printed === grade : null,
               segments: textSegs.map(s => ({ page: s.page, from: 'text layer', text: s.text })),
               deficiency_text: textSegs.map(s => s.text).join(' '), extractor: hit.r.extractor });
  }
}
writeFileSync(OUT, out.map(x => JSON.stringify(x)).join('\n') + '\n');
const n = s => out.filter(o => o.status === s).length;
console.log(JSON.stringify({ rows: out.length, text_layer: n('text layer'), partial: n('text layer, with scanned pages not read'),
  held: out.filter(o => o.status.startsWith('held')).length, grade_compared: out.filter(o => o.printed_grade_matches_cms !== null && o.printed_grade_matches_cms !== undefined).length,
  grade_differ: out.filter(o => o.printed_grade_matches_cms === false).length }));
