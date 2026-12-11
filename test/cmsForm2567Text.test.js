// Document lane: CMS Form 2567 text, bound to the CMS rows.
//
// Fixed test set (not held out: both seats read them, 2026-12-10):
// the four Washington complaint reports Alexander downloaded from
// Care Compare on 2026-12-10, kept byte for byte in
// test/fixtures/cms-2567/. Rows come from the frozen CMS Health
// Deficiencies release 2026-11-01 (docs/lanes/wa-2567-targets-2026-11.json).
// Residents and staff are already de-identified by CMS in the reports.
//
// pdfjs-dist needs Node >= 20; on older Node the PDF-reading tests are
// skipped with that reason. The binding and batch tests always run.

import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { bindForm2567Citations, readForm2567Text, FORM_2567_TEXT_EXTRACTOR } from '../src/adapters/cmsForm2567Text.js';
import { runForm2567Batch, selectTargets } from '../scripts/fetchCms2567.mjs';
import { buildForm2567Targets } from '../scripts/build-2567-targets.mjs';

const NODE_MAJOR = Number(process.versions.node.split('.')[0]);
const pdfSkip = NODE_MAJOR < 20 ? 'pdfjs-dist requires Node >= 20' : false;

const FIX = 'test/fixtures/cms-2567';
const SET = [
  { ccn: '505341', date: '2026-09-23', sha: 'e5ab15496876', name: 'Bridge Crest Post Acute', tags: ['F0600', 'F0761'] },
  { ccn: '505326', date: '2026-09-21', sha: 'ecb2a45362f9', name: 'Heartwood Extended Healthcare', tags: ['F0600', 'F0761'] },
  { ccn: '505436', date: '2026-09-24', sha: 'e79a59e57d83', name: 'Gig Harbor Health and Rehabilitation', tags: ['F0600'] },
  { ccn: '505123', date: '2026-09-24', sha: 'b9a4c2a3837a', name: 'Bremerton Trails Post Acute', tags: ['F0677', 'F0600', 'F0609', 'F0921'] },
];
const pdf = (s) => readFileSync(`${FIX}/${s.ccn}-health-complaint-inspection-${s.date}.pdf`);
const targetsFile = JSON.parse(readFileSync('docs/lanes/wa-2567-targets-2026-11.json', 'utf8'));
const targetFor = (s) => targetsFile.targets.find((t) => t.ccn === s.ccn && t.survey_date === s.date);
const rowsFor = (t) => t.rows.map(([tag, grade]) => ({ ccn: t.ccn, survey_date: t.survey_date, tag, scope_severity: grade }));

test('fixtures are the reports as downloaded (sha256 prefixes recorded 2026-12-10)', () => {
  for (const s of SET) assert.equal(createHash('sha256').update(pdf(s)).digest('hex').slice(0, 12), s.sha, s.ccn);
});

test('targets file: built from the frozen Nov 2026 release, every WA health row, nothing held', () => {
  assert.equal(targetsFile.built_from.release, '2026-11-01');
  assert.equal(targetsFile.built_from.file_sha256.slice(0, 16), '3453fd86feb6dd01');
  assert.equal(targetsFile.target_count, 1710);
  assert.equal(targetsFile.row_count, 9565);
  assert.equal(targetsFile.held_count, 0);
  for (const s of SET) assert.deepEqual(targetFor(s).kinds, ['complaint-inspection'], s.ccn);
});

test('report header reads as printed', { skip: pdfSkip }, async () => {
  for (const s of SET) {
    const t = await readForm2567Text(pdf(s));
    assert.equal(t.header.ccn, s.ccn);
    assert.equal(t.header.survey_date, s.date);
    assert.equal(t.header.provider_name, s.name);
    assert.deepEqual(t.unread, []);
    assert.deepEqual(t.extractor, FORM_2567_TEXT_EXTRACTOR);
  }
});

test('each citation is its own block, in report order', { skip: pdfSkip }, async () => {
  for (const s of SET) {
    const t = await readForm2567Text(pdf(s));
    assert.deepEqual(t.citations.map((c) => c.tag), s.tags, s.ccn);
  }
});

test('pass condition: the Bridge Crest D-grade face hit is surveyor text, not the regulation title', { skip: pdfSkip }, async () => {
  const t = await readForm2567Text(pdf(SET[0]));
  const abuse = t.citations.find((c) => c.tag === 'F0600');
  assert.ok(abuse.statement.startsWith('Protect each resident from all types of abuse'));
  assert.ok(abuse.statement.includes('grabbed his arm tightly and hit him in the face'));
  assert.ok(abuse.statement.includes("the facility can't handcuff residents"));
  assert.ok(abuse.statement.includes('Reference WAC 388-97-0640(1)'));
  assert.ok(!abuse.statement.includes('Ensure drugs and biologicals'), 'the next citation does not bleed in');
});

test('surveyor sentences survive from every report, including a citation that crosses pages', { skip: pdfSkip }, async () => {
  const want = {
    '505326': ['F0600', 'pulled them down into their lap for approximately 10 seconds'],
    '505436': ['F0600', 'Staff A said their expectation was staff would not call a resident a jerk'],
    '505123': ['F0609', 'the facility staff should have notified the state agency of the allegation of abuse'],
  };
  for (const s of SET.slice(1)) {
    const t = await readForm2567Text(pdf(s));
    const [tag, phrase] = want[s.ccn];
    assert.ok(t.citations.find((c) => c.tag === tag).statement.includes(phrase), `${s.ccn} ${tag}`);
  }
  const gig = await readForm2567Text(pdf(SET[2]));
  assert.deepEqual(gig.citations[0].pages, [1, 2]);
  assert.ok(!gig.citations[0].statement.includes('(continued on next page)'));
});

test('every citation binds to its CMS row and agrees with the row grade', { skip: pdfSkip }, async () => {
  for (const s of SET) {
    const t = await readForm2567Text(pdf(s));
    const b = bindForm2567Citations(t, rowsFor(targetFor(s)));
    assert.deepEqual(b.rows_without_text, [], s.ccn);
    for (const bound of b.bound) {
      for (const c of bound.checks) assert.equal(c.pass, true, `${s.ccn} ${bound.tag} ${c.check}`);
    }
  }
  const brem = bindForm2567Citations(await readForm2567Text(pdf(SET[3])), rowsFor(targetFor(SET[3])));
  assert.equal(brem.bound.find((x) => x.tag === 'F0677').row.scope_severity, 'E', 'Some = pattern = E');
});

test('binding labels, never hides: a grade the report contradicts fails its check', () => {
  const parsed = {
    header: { ccn: '505341', survey_date: '2026-09-23' },
    citations: [{ tag: 'F0600', tag_number: '0600', level_of_harm: 'Minimal harm or potential for actual harm', residents_affected: 'Few', statement: 'x' }],
  };
  const b = bindForm2567Citations(parsed, [
    { ccn: '505341', survey_date: '2026-09-23', tag: '0600', scope_severity: 'G' },
    { ccn: '505341', survey_date: '2026-09-23', tag: '0761', scope_severity: 'D' },
  ]);
  assert.equal(b.bound[0].checks.find((c) => c.check === 'level_of_harm_matches_grade').pass, false);
  assert.deepEqual(b.rows_without_text.map((r) => r.tag), ['0761']);
  const unmapped = bindForm2567Citations({ ...parsed, citations: [{ ...parsed.citations[0], level_of_harm: 'Actual harm' }] }, [{ ccn: '505341', survey_date: '2026-09-23', tag: '0600', scope_severity: 'G' }]);
  assert.equal(unmapped.bound[0].checks.find((c) => c.check === 'level_of_harm_matches_grade').pass, null);
});

test('targets builder: one target per survey, kinds from CMS flags, other releases held', () => {
  const row = (o) => ({ state: 'WA', survey_type: 'Health', processing_date: '2026-11-01', standard: 'N', complaint: 'N', ...o });
  const { targets, held } = buildForm2567Targets([
    row({ ccn: '505123', survey_date: '2026-09-24', tag: '0600', scope_severity: 'D', complaint: 'Y' }),
    row({ ccn: '505123', survey_date: '2026-09-24', tag: '0609', scope_severity: 'D', complaint: 'Y' }),
    row({ ccn: '505123', survey_date: '2026-01-10', tag: '0880', scope_severity: 'E', standard: 'Y', complaint: 'Y' }),
    row({ ccn: '505123', survey_date: '2026-01-10', tag: '0880', scope_severity: 'E', processing_date: '2026-10-01' }),
    row({ ccn: '015433', state: 'AL', survey_date: '2026-01-10', tag: '0880', scope_severity: 'E' }),
  ], { state: 'WA', release: '2026-11-01' });
  assert.equal(targets.length, 2);
  assert.deepEqual(targets[0].kinds, ['standard-inspection', 'complaint-inspection']);
  assert.deepEqual(targets[1].rows, [['0600', 'D'], ['0609', 'D']]);
  assert.equal(held.length, 1);
  assert.equal(held[0].reason, 'other_release');
});

test('batch: fetch, read, bind, post one signal per report; a dead link is a labeled failure', { skip: pdfSkip }, async () => {
  const bytesByUrl = new Map(SET.map((s) => [`https://www.medicare.gov/care-compare/inspections/pdf/nursing-home/${s.ccn}/health/complaint-inspection?date=${s.date}`, pdf(s)]));
  const httpGetBytes = async (url) => (bytesByUrl.has(url) ? { status: 200, bytes: bytesByUrl.get(url) } : { status: 404, bytes: Buffer.from('not found') });
  const posted = [];
  const targets = [...SET.map(targetFor), { ccn: '505009', survey_date: '2026-01-01', kinds: ['standard-inspection'], rows: [['0880', 'E']] }];
  const summary = await runForm2567Batch({
    targets, delayMs: 0, httpGetBytes, log: () => {},
    post: async (signals) => { posted.push(...signals); return { ingested_count: signals.length }; },
    retrievedAt: () => '2026-12-11T00:00:00.000Z',
  });
  assert.equal(summary.documents, 4);
  assert.equal(summary.citations_read, 9);
  assert.equal(summary.citations_bound, 9);
  assert.equal(summary.documents_with_failed_checks, 0);
  assert.equal(summary.targets_failed, 1);
  assert.equal(summary.results[4].failure, 'no kind answered with a PDF');
  assert.equal(posted.length, 4);
  const bc = posted.find((p) => p.payload.cms_certification_number_ccn === '505341');
  assert.equal(bc.payload.external_id, 'cms_2567_505341_health_complaint-inspection_2026-09-23');
  assert.ok(bc.payload.text_layer.citations[0].statement.includes('hit him in the face'));
  assert.equal(bc.payload.binding.bound.length, 2);
});

test('batch dry run posts nothing; selection by CCN:date', { skip: pdfSkip }, async () => {
  const picked = selectTargets(targetsFile.targets, { only: ['505436:2026-09-24'] });
  assert.equal(picked.length, 1);
  let calls = 0;
  const summary = await runForm2567Batch({
    targets: picked, dryRun: true, delayMs: 0, log: () => {},
    httpGetBytes: async () => ({ status: 200, bytes: pdf(SET[2]) }),
    post: async () => { calls += 1; return {}; },
  });
  assert.equal(calls, 0);
  assert.equal(summary.documents, 1);
  assert.equal(summary.results[0].documents[0].header_matches_target, true);
});

test('same bytes, same text: two reads are identical', { skip: pdfSkip }, async () => {
  const a = JSON.stringify(await readForm2567Text(pdf(SET[3])));
  const b = JSON.stringify(await readForm2567Text(pdf(SET[3])));
  assert.equal(a, b);
});

test('batch: a report naming another home is held, not posted under this target', { skip: pdfSkip }, async () => {
  let calls = 0;
  const summary = await runForm2567Batch({
    targets: [targetFor(SET[0])], delayMs: 0, log: () => {},
    httpGetBytes: async () => ({ status: 200, bytes: pdf(SET[3]) }),
    post: async () => { calls += 1; return {}; },
  });
  assert.equal(calls, 0);
  assert.equal(summary.documents, 0);
  assert.equal(summary.documents_quarantined, 1);
  assert.equal(summary.targets_failed, 1);
  assert.equal(summary.results[0].failure, 'report header did not match the target');
  assert.equal(summary.results[0].quarantined[0].header.ccn, '505123');
});

test('batch: an unreadable PDF is a failed target, not a document', async () => {
  const summary = await runForm2567Batch({
    targets: [targetFor(SET[0])], delayMs: 0, log: () => {},
    httpGetBytes: async () => ({ status: 200, bytes: Buffer.from('%PDF-1.7 broken') }),
    readText: async () => { throw new Error('bad xref'); },
    post: async () => { throw new Error('must not post'); },
  });
  assert.equal(summary.documents, 0);
  assert.equal(summary.targets_with_document, 0);
  assert.equal(summary.targets_failed, 1);
  assert.equal(summary.text_errors, 1);
  assert.equal(summary.results[0].failure, 'PDF arrived but its text could not be read');
});
