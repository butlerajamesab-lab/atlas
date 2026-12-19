// Who stands behind a state's pharmacies: each pharmacy organization's NPI legal name,
// other names and NPI parent name, compared by exact name with SEC Exhibit 21 lists
// (and each filer's own registrant name). A tie is shared detail, never identity.
// Organizations only: authorized officials are never read.
import { normalizeOrgName, NAME_TIE_LABEL } from './widerOwnership.js';

export const PHARMACY_OWNERSHIP_VERSION = '0.1.0';
export const PHARMACY_TAXONOMY_PREFIX = '3336';

// Listed name form (key wa-pharmacy-ownership name_form). Dotted abbreviations of two or
// more letters lose their dots; Exhibit 21 lines also lose a trailing [State] and a
// trailing "and its subsidiary/subsidiaries:". Nothing fuzzy.
export function pharmacyNameForm(name, { exhibit21 = false } = {}) {
  let s = String(name ?? '').replace(/\b(?:[A-Za-z]\.){2,}/g, (m) => m.replace(/\./g, ''));
  if (exhibit21) {
    s = s.replace(/\s*\[[^\]]*\]\s*$/, '').replace(/\s+and its subsidiar(?:y|ies):?\s*$/i, '').replace(/:\s*$/, '');
  }
  return normalizeOrgName(s);
}

// NPPES writes <UNAVAIL> where a value was not collected; it is not a name.
const value = (s) => (s && s !== '<UNAVAIL>' ? s : null);

const parseDate = (s) => {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(String(s || '').trim());
  return m ? `${m[3]}-${m[1]}-${m[2]}` : null;
};

// row: object keyed by NPPES header names. Returns a pharmacy record or null.
export function pharmacyFromNppesRow(row, { state }) {
  if (row['Entity Type Code'] !== '2') return null;
  if (row['Provider Business Practice Location Address State Name'] !== state) return null;
  const taxonomies = [];
  for (let k = 1; k <= 15; k += 1) {
    const code = row[`Healthcare Provider Taxonomy Code_${k}`];
    if (code) taxonomies.push({ code, primary: row[`Healthcare Provider Primary Taxonomy Switch_${k}`] === 'Y' });
  }
  if (!taxonomies.some((t) => t.code.startsWith(PHARMACY_TAXONOMY_PREFIX))) return null;
  const deactivated = parseDate(row['NPI Deactivation Date']);
  const reactivated = parseDate(row['NPI Reactivation Date']);
  return {
    npi: row.NPI,
    legal_name: row['Provider Organization Name (Legal Business Name)'],
    other_names: value(row['Provider Other Organization Name']) ? [row['Provider Other Organization Name']] : [],
    parent_name: row['Is Organization Subpart'] === 'Y' ? value(row['Parent Organization LBN']) : null,
    city: row['Provider Business Practice Location Address City Name'],
    postal_code: (row['Provider Business Practice Location Address Postal Code'] || '').slice(0, 5),
    taxonomies,
    active: !deactivated || Boolean(reactivated && reactivated > deactivated),
  };
}

// filers: [{ ticker, file, registrant_name, lines: [Exhibit 21 lines] }]
// Returns Map(name form -> [{ ticker, sec_line, source }]).
export function filerNameIndex(filers) {
  const idx = new Map();
  const add = (form, hit) => {
    if (!form) return;
    if (!idx.has(form)) idx.set(form, []);
    const list = idx.get(form);
    if (!list.some((h) => h.ticker === hit.ticker && h.sec_line === hit.sec_line)) list.push(hit);
  };
  for (const f of filers) {
    for (const line of f.lines) add(pharmacyNameForm(line, { exhibit21: true }), { ticker: f.ticker, sec_line: line, source: 'exhibit21' });
    if (f.registrant_name) add(pharmacyNameForm(f.registrant_name), { ticker: f.ticker, sec_line: `registrant name: ${f.registrant_name}`, source: 'registrant_name' });
  }
  return idx;
}

export function pharmacyTies(pharmacies, filers) {
  const idx = filerNameIndex(filers);
  const records = [];
  for (const p of pharmacies) {
    if (!p.active) continue;
    const ties = [];
    const tryName = (via, name) => {
      for (const hit of idx.get(pharmacyNameForm(name)) || []) ties.push({ via, npi_name: name, ...hit, label: NAME_TIE_LABEL });
    };
    tryName('legal_name', p.legal_name);
    for (const o of [...new Set(p.other_names)]) tryName('other_name', o);
    if (p.parent_name) tryName('parent_name', p.parent_name);
    records.push({ ...p, ties });
  }
  records.sort((a, b) => a.npi.localeCompare(b.npi));
  const byLegal = {};
  for (const r of records) {
    const e = (byLegal[r.legal_name] ||= { active_npis: 0, tickers: new Set() });
    e.active_npis += 1;
    for (const t of r.ties) if (t.via === 'legal_name') e.tickers.add(t.ticker);
  }
  const summary = Object.fromEntries(Object.entries(byLegal).map(([k, v]) => [k, { active_npis: v.active_npis, legal_name_tickers: [...v.tickers].sort() }]));
  return {
    version: PHARMACY_OWNERSHIP_VERSION,
    label: NAME_TIE_LABEL,
    active_pharmacies: records.length,
    with_any_tie: records.filter((r) => r.ties.length).length,
    by_legal_name: summary,
    records,
  };
}

// The key quotes Exhibit 21 lines as printed; exhibit21Lines drops the trailing
// (jurisdiction), so the key's line is compared the same way.
const asListed = (line) => String(line).replace(/\s*\([^()]*\)\s*\*?$/, '').trim();

export function checkPharmacyKey(result, key) {
  const failures = [];
  const recs = result.records;
  for (const e of key.expected_ties) {
    const got = recs.filter((r) => r.legal_name === e.npi_legal_name);
    if (got.length !== e.active_wa_pharmacy_npis) failures.push(`${e.npi_legal_name}: ${got.length} active NPIs, key ${e.active_wa_pharmacy_npis}`);
    if (e.npis && JSON.stringify(got.map((r) => r.npi).sort()) !== JSON.stringify([...e.npis].sort())) failures.push(`${e.npi_legal_name}: NPI set differs`);
    const tied = got.filter((r) => r.ties.some((t) => t.via === 'legal_name' && t.ticker === e.ticker && t.sec_line === asListed(e.sec_line)));
    if (tied.length !== got.length) failures.push(`${e.npi_legal_name}: ${tied.length} of ${got.length} tie to ${e.ticker} '${e.sec_line}'`);
  }
  for (const e of key.expected_parent_name_ties) {
    const r = recs.find((x) => x.npi === e.npi);
    if (!r || r.parent_name !== e.npi_parent_name || !r.ties.some((t) => t.via === 'parent_name' && t.ticker === e.ticker && t.sec_line === asListed(e.sec_line))) failures.push(`parent tie missing for ${e.npi}`);
  }
  for (const e of key.must_not_tie) {
    const via = e.as === 'npi_parent_name' ? 'parent_name' : 'legal_name';
    const field = via === 'parent_name' ? 'parent_name' : 'legal_name';
    const bad = recs.filter((r) => r[field] === e.npi_legal_name && r.ties.some((t) => t.via === via));
    if (bad.length) failures.push(`must not tie: ${e.npi_legal_name} (${bad.length})`);
    if (!recs.some((r) => r[field] === e.npi_legal_name)) failures.push(`trap not present in data: ${e.npi_legal_name}`);
  }
  if (recs.some((r) => r.ties.some((t) => t.label !== key.label))) failures.push('a tie lacks the shared-detail label');
  return { pass: failures.length === 0, failures };
}
