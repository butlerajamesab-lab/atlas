import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  normalizeRegsComment, regsCommentSkipReason, regsCommentDateHold, readRegsCommentIndex,
  regsCommentSlice, ingestRegulationsDocketComments, REGS_COMMENTS_SOURCE_ID,
} from '../src/adapters/regulationsGovAdapter.js';

// Real Regulations.gov responses (2026-12-21), trimmed of comment text and personal fields.
const fx = JSON.parse(readFileSync(new URL('./fixtures/regs-gov-comments-cms-2023-0144.json', import.meta.url), 'utf8'));
const byId = Object.fromEntries(fx.responses.map((r) => [r.data.id, r.data]));
const ENSIGN = byId['CMS-2023-0144-3732'];
const NO_ORG = byId['CMS-2023-0144-0424'];
const NOW = new Date('2026-12-21T00:00:00Z');

test('organization filing becomes a record with the docket, document id and posted date', () => {
  assert.equal(regsCommentSkipReason(ENSIGN.attributes), null);
  const s = normalizeRegsComment(ENSIGN);
  assert.equal(s.signal_type, 'regulations_gov_comment');
  assert.equal(s.payload.external_id, 'regsgov_comment_CMS-2023-0144-3732');
  assert.equal(s.payload.document_id, 'CMS-2023-0144-3732');
  assert.equal(s.payload.docket_id, 'CMS-2023-0144');
  assert.equal(s.payload.organization, 'Ensign Services, Inc.');
  assert.equal(s.payload.event_date, '2023-09-29');
  assert.equal(s.payload.comment_on_document_id, 'CMS-2023-0144-0001');
  assert.equal(s.provenance.source_url, 'https://www.regulations.gov/comment/CMS-2023-0144-3732');
});

test('no comment text or personal field reaches the record', () => {
  const withPerson = { ...ENSIGN, attributes: { ...ENSIGN.attributes, comment: 'text', firstName: 'A', lastName: 'B', email: 'x@y', phone: '1', address1: 'z', submitterRep: 'r' } };
  const keys = Object.keys(normalizeRegsComment(withPerson).payload);
  for (const k of ['comment', 'firstName', 'lastName', 'email', 'phone', 'address1', 'submitterRep', 'title']) {
    assert.ok(!keys.includes(k), k);
  }
});

test('comments without a typed organization, or typed as none or as the filer, are not stored', () => {
  assert.equal(regsCommentSkipReason(NO_ORG.attributes), 'no_organization_typed');
  assert.equal(regsCommentSkipReason({ organization: 'N/A' }), 'organization_field_says_none');
  assert.equal(regsCommentSkipReason({ organization: 'Self' }), 'organization_field_says_none');
  assert.equal(regsCommentSkipReason({ organization: 'Some Org', category: 'Individual' }), 'filed_as_individual');
  assert.equal(regsCommentSkipReason({ organization: 'Jane Roe', firstName: 'Jane', lastName: 'Roe' }), 'organization_is_filer_name');
});

test('missing, unreadable or future posted dates are held', () => {
  assert.equal(regsCommentDateHold({}, { now: NOW }), 'source_date_missing');
  assert.equal(regsCommentDateHold({ postedDate: 'soon' }, { now: NOW }), 'source_date_invalid');
  assert.equal(regsCommentDateHold({ postedDate: '3023-01-01T00:00:00Z' }, { now: NOW }), 'source_date_after_fetch');
  assert.equal(regsCommentDateHold(ENSIGN.attributes, { now: NOW }), null);
});

test('the docket index rebuilds every comment id and slices it by day', () => {
  const { ids, source } = readRegsCommentIndex();
  assert.equal(ids.length, 46720);
  assert.equal(new Set(ids).size, 46720);
  assert.ok(ids.includes('CMS-2023-0144-0002'));
  assert.ok(ids.includes('CMS-2023-0144-3732'));
  assert.ok(ids.includes('CMS-2023-0144-23453'));
  assert.equal(source.dockets[0].docket_id, 'CMS-2023-0144');
  const a = regsCommentSlice(ids, { sliceSize: 500, now: NOW });
  assert.equal(a.ids.length, 500);
  const seen = new Set();
  for (let d = 0; d < Math.ceil(ids.length / 500); d += 1) {
    for (const id of regsCommentSlice(ids, { sliceSize: 500, now: new Date(NOW.getTime() + d * 86400000) }).ids) seen.add(id);
  }
  assert.equal(seen.size, ids.length);
});

test('a run stores only organization filings and returns an accepted receipt', async () => {
  const posted = [];
  const r = await ingestRegulationsDocketComments({
    ids: ['CMS-2023-0144-3732', 'CMS-2023-0144-0424', 'CMS-2023-0144-99999'],
    now: NOW,
    pauseMs: 0,
    fetchComment: async (id) => byId[id] || null,
    post: async (signals) => { posted.push(...signals); return { accepted: true, status: 'completed', ingested_count: signals.length, run_id: 'r1' }; },
  });
  assert.equal(r.accepted, true);
  assert.equal(posted.length, 1);
  assert.equal(posted[0].payload.organization, 'Ensign Services, Inc.');
  assert.deepEqual(r.not_stored_counts, { no_organization_typed: 1 });
  assert.deepEqual(r.not_found, ['CMS-2023-0144-99999']);
  assert.equal(REGS_COMMENTS_SOURCE_ID, 'regulations_gov_comments');
});

test('a run with no organization filings is source_empty and accepted', async () => {
  const r = await ingestRegulationsDocketComments({ ids: ['CMS-2023-0144-0424'], now: NOW, pauseMs: 0, fetchComment: async (id) => byId[id], post: async () => { throw new Error('should not post'); } });
  assert.equal(r.accepted, true);
  assert.equal(r.status, 'source_empty');
});

test('a refused batch makes the run not accepted', async () => {
  const r = await ingestRegulationsDocketComments({ ids: ['CMS-2023-0144-3732'], now: NOW, pauseMs: 0, fetchComment: async (id) => byId[id], post: async () => ({ accepted: false, status: 'failed', run_id: 'r2' }) });
  assert.equal(r.accepted, false);
});
