// Real documents only: the three fixtures are the Federal Register API's own JSON for regulations that
// already happened, saved 2026-12-10. The feed must flag each on its own or it is not working.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { indexWatchlist, matchFederalRegisterDocument, runFederalRegisterMatch, matchEcfrVersions, renderWeeklyList, FLAG_STATUS } from '../src/feeds/guideRegulationWatch.js';

const load = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), 'utf8'));
const watchlist = load('../docs/feeds/guide-cfr-watchlist.json');
const index = indexWatchlist(watchlist);
const fr = (n) => load(`./fixtures/guide-regulation-watch/fr-${n}.json`);

test('BIA appeal regulation 2026-23320 flags 8 CFR 1003 and the immigration guides', () => {
  const m = matchFederalRegisterDocument(fr('2026-23320'), index);
  const hit = m.find((x) => x.cite === '8 CFR 1003');
  assert.ok(hit, 'must flag 8 CFR 1003');
  assert.ok(hit.sections_cited_in_guides.includes('1003.38'));
  assert.ok(hit.guides.some((g) => g.includes('SAIS-DOC23-IMMIGRATION')));
});

test('Medicaid community engagement regulation 2026-11094 flags the Medicaid appeal parts', () => {
  const cites = matchFederalRegisterDocument(fr('2026-11094'), index).map((x) => x.cite);
  assert.ok(cites.includes('42 CFR 431'));
  assert.ok(cites.includes('42 CFR 438'));
});

test('Nursing-home staffing repeal 2025-21792 flags 42 CFR 483 and EC-001', () => {
  const hit = matchFederalRegisterDocument(fr('2025-21792'), index).find((x) => x.cite === '42 CFR 483');
  assert.ok(hit);
  assert.ok(hit.guides.some((g) => g.includes('EC-001-NURSING-HOME')));
});

test('flags carry no score or confidence, keep the source link, and say NOT VERIFIED', () => {
  const flags = runFederalRegisterMatch(['2026-23320', '2026-11094', '2025-21792'].map(fr), watchlist, '2026-12-10T00:00:00Z');
  assert.equal(flags.length, 3);
  for (const f of flags) {
    const text = JSON.stringify(f).toLowerCase();
    assert.ok(!text.includes('confidence') && !text.includes('score'));
    assert.equal(f.status, FLAG_STATUS);
    assert.match(f.source_url, /^https:\/\/www\.federalregister\.gov\//);
  }
});

test('a document touching no cited part is not flagged', () => {
  const doc = { ...fr('2025-21792'), cfr_references: [{ title: 50, part: '17' }] };
  assert.equal(matchFederalRegisterDocument(doc, index).length, 0);
});

test('eCFR versions for title 8 since 2026-11-01 map to 8 CFR 1003', () => {
  const m = matchEcfrVersions(load('./fixtures/guide-regulation-watch/ecfr-title-8-since-2026-11-01.json'), index);
  const hit = m.find((x) => x.cite === '8 CFR 1003');
  assert.ok(hit);
  assert.ok(hit.sections_changed.every((s) => s.amendment_date >= '2026-11-01'));
});

test('weekly list is deterministic for the same input', () => {
  const frFlags = runFederalRegisterMatch([fr('2026-23320')], watchlist, 'T');
  const a = renderWeeklyList({ from: 'a', to: 'b', frFlags, ecfrMatches: [], pulledAt: 'T' });
  const b = renderWeeklyList({ from: 'a', to: 'b', frFlags, ecfrMatches: [], pulledAt: 'T' });
  assert.equal(a, b);
  assert.match(a, /2026-23320/);
});

test('eCFR rows issued after the report end date are left out', () => {
  const versions = load('./fixtures/guide-regulation-watch/ecfr-title-8-since-2026-11-01.json');
  const index = indexWatchlist(load('../docs/feeds/guide-cfr-watchlist.json'));
  assert.equal(matchEcfrVersions(versions, index, { to: '2026-11-10' }).find((m) => m.cite === '8 CFR 1003'), undefined);
  assert.ok(matchEcfrVersions(versions, index, { to: '2026-11-17' }).find((m) => m.cite === '8 CFR 1003'));
});

test('hyphenated OFCCP part 41 CFR 60-741 is kept whole and matches', () => {
  const index = indexWatchlist(load('../docs/feeds/guide-cfr-watchlist.json'));
  assert.ok(index.has('41 CFR 60-741'));
  assert.equal(index.has('41 CFR 60'), false);
  const doc = { document_number: 'shape-only', cfr_references: [{ title: 41, part: '60-741' }] };
  assert.deepEqual(matchFederalRegisterDocument(doc, index).map((m) => m.cite), ['41 CFR 60-741']);
});
