import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import {
  REFERENCE_TABLES, referenceTable, loadReferenceRows, referencesForCcn, parseCsvText,
} from '../src/reference/referenceTables.js';

// Fixtures are rows cut, unchanged, from the filed project files
// (coverage: CCNs 505004 and 505311; SFF: 145419, 505093, 505254;
// A-8-1 Part B: 505463; verbatim: all 9 rows of 505386). Each test
// entry is the real registry entry re-pinned to the fixture's sha256,
// so the loader's checks run exactly as on the full file.
const bytes = (name) => readFileSync(new URL(`./fixtures/reference/${name}`, import.meta.url));
const sha = (b) => createHash('sha256').update(b).digest('hex');
const pinned = (id, name) => {
  const b = bytes(name);
  return { table: { ...referenceTable(id), sha256: sha(b) }, b };
};

test('every table is pinned by a full sha256 and joins on the CCN, or is a declared state-level table', () => {
  assert.equal(REFERENCE_TABLES.length, 12);
  for (const t of REFERENCE_TABLES) {
    assert.match(t.sha256, /^[0-9a-f]{64}$/, t.table_id);
    if (t.ccn_field === null) assert.equal(t.join_field, 'state', t.table_id); // state-level context only
    else assert.ok(t.columns.includes(t.ccn_field), t.table_id);
    assert.ok(t.key_fields.every((k) => t.columns.includes(k)), t.table_id);
  }
});

test('coverage: 505311 2023-06-02 is held as not found, with its reason', () => {
  const { table, b } = pinned('cms_2567_coverage_wa', 'coverage.csv');
  const t = loadReferenceRows(table, b);
  const row = t.by_ccn.get('505311').find((r) => r.survey_date === '2023-06-02');
  assert.equal(row.covered_any, 'no');
  assert.equal(row.not_found_reason, 'before the earliest DSHS report posted for this home');
  assert.equal(t.by_ccn.get('505004').length > 0, true);
});

test('verbatim rows keep their checkable / OCR label', () => {
  const { table, b } = pinned('cms_2567_verbatim_wa', 'verbatim.jsonl');
  const t = loadReferenceRows(table, b);
  assert.equal(t.rows.length, 9);
  assert.deepEqual([...new Set(t.rows.map((r) => r.text_from))].sort(), ['mixed (text layer + OCR)', 'text layer']);
  assert.ok(t.rows.every((r) => r.deficiency_text.length > 0));
});

test('SFF: 145419 appears on CMS\'s list as the claim CMS makes, kept with its table', () => {
  const { table, b } = pinned('cms_sff_nov2026', 'sff.csv');
  const t = loadReferenceRows(table, b);
  assert.deepEqual(t.by_ccn.get('145419').map((r) => r.table), ['D: SFF Candidate List']);
  assert.equal(t.by_ccn.get('505254')[0].table, 'A: Current SFF Facilities');
});

test('A-8-1 Part B keeps organization names and withholds possible personal names', () => {
  const { table, b } = pinned('hcris_a81_part_b_wa', 'a81b.csv');
  const t = loadReferenceRows(table, b);
  for (const r of t.rows) if (r.related_org_name_status !== 'kept') assert.equal(r.related_org_name, '');
});

test('a changed byte, a missing column or a duplicated key is refused', () => {
  const { table, b } = pinned('cms_sff_nov2026', 'sff.csv');
  assert.throws(() => loadReferenceRows(table, Buffer.concat([b, Buffer.from('\n')])), /sha256_mismatch/);
  const lines = b.toString('utf8').trim().split('\n');
  const dup = Buffer.from(`${[...lines, lines[1]].join('\n')}\n`);
  assert.throws(() => loadReferenceRows({ ...table, sha256: sha(dup) }, dup), /duplicate_key/);
  const noCol = Buffer.from(`${lines.map((l) => l.split(',').slice(0, 2).join(',')).join('\n')}\n`);
  assert.throws(() => loadReferenceRows({ ...table, sha256: sha(noCol) }, noCol), /column_missing/);
});

test('referencesForCcn: loaded-but-empty is kept apart from not loaded', () => {
  const { table, b } = pinned('cms_sff_nov2026', 'sff.csv');
  const sff = loadReferenceRows(table, b);
  const r = referencesForCcn('505004', [sff]);
  assert.deepEqual(r.tables.cms_sff_nov2026, []);
  assert.ok(r.not_loaded.includes('cms_2567_coverage_wa'));
  assert.ok(!r.not_loaded.includes('cms_sff_nov2026'));
});

test('CSV reader handles quoted commas and doubled quotes', () => {
  assert.deepEqual(parseCsvText('a,b\r\n"x, y","say ""hi"""\r\n'), [{ a: 'x, y', b: 'say "hi"' }]);
});

test('LEIE matches: business names only, all labeled shared detail, no NPI ties a row to a home', () => {
  const { table, b } = pinned('oig_leie_exact_name_matches', 'leie.csv');
  const t = loadReferenceRows(table, b);
  assert.equal(t.rows.length, 6);
  assert.ok(t.rows.every((r) => r.label === 'shared_detail_not_identity' && r.match_basis === 'exact_business_name'));
  assert.ok(t.rows.every((r) => /^0+$/.test(r.leie_npi)));
});

test('NORS table is state-level: keyed by fiscal year, no CCN index, no rate column', () => {
  const { table, b } = pinned('acl_nors_wa_context_by_ffy', 'nors.csv');
  const t = loadReferenceRows(table, b);
  assert.equal(t.by_ccn.size, 0);
  assert.ok(t.rows.some((r) => r.federal_fiscal_year === '2027'));
  assert.ok(!Object.keys(t.rows[0]).some((c) => /rate|ratio|per_/i.test(c)));
});
