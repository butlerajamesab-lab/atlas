// DOL labor records lane (key docs/keys/wa-dol-labor-records.key.json).
// Real data only: WHD rows come from the key itself (Atlas's stored copy of
// DOL's WHD_enforcement rows), CMS rows from NH_ProviderInfo_Nov2026.csv,
// stack names from the WA ownership-stack run 300ef42b (organization rows
// only), and the OSHA rows from DOL's own catalog previews and the stored
// OSHA stream. No network; the DOL transport is stubbed.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import {
  boundaryValues, dolFilter, fetchAllDolPages, fetchKeyedSet, fetchKeysWhole, readDolV4Response, withDolRetries,
} from '../src/adapters/dolV4Paging.js';
import { buildWhdQueryParams, fetchWhdFilteredRecords } from '../src/adapters/dolWhdAdapter.js';
import { buildOshaQueryParams, fetchOshaFilteredRecords } from '../src/adapters/oshaInspectionsAdapter.js';
import {
  addressForm, buildCmsIndex, checkDolKey, countUnitChecks, dedupeRows, hasOrganizationWord, inOshaNursingSet, orgNameForm,
  inWhdNursingSet, isWhdNearScope, oshaNameParts, oshaRecord, oshaStateCareFilter, stackOrgNames, summarize,
  whdIndustryBasis, whdRecord, DOL_TIE_LABEL,
} from '../src/lanes/dolLaborRecords.js';
import { parseCsvRows } from '../scripts/loadCmsNationalBulk.mjs';

const key = JSON.parse(readFileSync(new URL('../docs/keys/wa-dol-labor-records.key.json', import.meta.url), 'utf8'));
const fixture = (name) => new URL(`./fixtures/dol-labor/${name}`, import.meta.url);

async function cmsRows() {
  const rows = [];
  let header = null;
  for await (const cells of parseCsvRows([readFileSync(fixture('cms-wa-provider-sample.csv'), 'utf8')])) {
    if (!header) { header = cells; continue; }
    if (cells.length > 1) rows.push(Object.fromEntries(header.map((h, i) => [h, cells[i]])));
  }
  return rows;
}
const stack = stackOrgNames(readFileSync(fixture('wa-stack-links-org-sample.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l)));

// The key's expected cases in DOL's own field names (the stored copy's values).
const whdRow = (caseId) => {
  const e = key.expected_whd_cases.find((c) => c.case_id === caseId);
  return {
    case_id: Number(e.case_id), legal_name: e.legal_name, trade_nm: e.trade_nm, street_addr_1_txt: e.street_addr_1_txt,
    cty_nm: e.cty_nm, st_cd: 'WA', zip_cd: e.zip_cd, naic_cd: e.naic_cd, naics_code_description: e.naics_code_description,
    case_violtn_cnt: e.case_violtn_cnt, bw_atp_amt: e.bw_atp_amt, ee_atp_cnt: e.ee_atp_cnt, cmp_assd: e.cmp_assd,
    findings_start_date: `${e.findings_start_date}T00:00:00`, findings_end_date: `${e.findings_end_date}T00:00:00`,
    flsa_repeat_violator: e.flsa_repeat_violator,
  };
};

// DOL catalog previews (apiprod.dol.gov/v4/datasets/10334 and /10338, read 2026-12-19).
const OSHA_INSPECTION_PREVIEW = {
  activity_nr: 306953084, reporting_id: '0111700', state_flag: null, estab_name: 'CHRISTMAS TREE SHOPS',
  site_address: '92 CLUFF CROSSING ROAD', site_city: 'SALEM', site_state: 'NH', site_zip: '03079', owner_type: 'A',
  owner_code: '0000', safety_hlth: 'H', sic_code: '5399', naics_code: '452990', insp_type: 'F', insp_scope: 'B',
  union_status: 'N', nr_in_estab: '120', open_date: '2005-12-20T00:00:00', close_conf_date: '2005-12-20T00:00:00',
  close_case_date: '2006-01-03T00:00:00', load_dt: '2011-10-14T16:38:47',
};
const OSHA_VIOLATION_PREVIEW = {
  activity_nr: 304010994, citation_id: '01006D', delete_flag: null, standard: '19101030 G02   IIA', viol_type: 'O',
  issuance_date: '2002-03-08T00:00:00', abate_date: '2002-04-10T00:00:00', current_penalty: null, initial_penalty: null,
  contest_date: '2002-03-25T00:00:00', final_order_date: '2003-06-10T00:00:00', nr_instances: 1, nr_exposed: 70, gravity: '03',
};
// A stored WA state-plan row (Atlas osha_inspections stream, activity 346950645).
const OSHA_WA_STORED = {
  activity_nr: 346950645, estab_name: 'WA317975521 - ALDERCREST HEALTH EDMONDS LLC', site_city: 'EDMONDS',
  site_state: 'WA', site_zip: '98026', naics_code: '623110', insp_type: 'B', open_date: '2023-08-29T00:00:00',
};

async function withDolKey(value, fn) {
  const had = Object.prototype.hasOwnProperty.call(process.env, 'DOL_API_KEY');
  const prev = process.env.DOL_API_KEY;
  if (value === undefined) delete process.env.DOL_API_KEY; else process.env.DOL_API_KEY = value;
  try { return await fn(); } finally { if (had) process.env.DOL_API_KEY = prev; else delete process.env.DOL_API_KEY; }
}
const SENTINEL = 'test-sentinel-key-not-a-real-credential';

test('paging advances by rows returned and ends only on an empty page', async () => {
  const data = Array.from({ length: 12 }, (_, i) => ({ case_id: i + 1 }));
  const calls = [];
  // The server caps the second page short (as the 5 MB cap can), mid-set.
  const fetchPage = async ({ limit, offset }) => {
    calls.push({ limit, offset });
    const cap = offset === 5 ? 3 : limit;
    return data.slice(offset, offset + Math.min(limit, cap));
  };
  const res = await fetchAllDolPages(fetchPage, { pageSize: 5 });
  assert.deepEqual(res.records.map((r) => r.case_id), data.map((r) => r.case_id));
  assert.deepEqual(calls.map((c) => c.offset), [0, 5, 8, 12]);
  assert.deepEqual(res.pages.map((p) => p.count), [5, 3, 4]);
});

test('paging can stream rows without keeping them, and refuses to truncate at maxPages', async () => {
  const seen = [];
  const res = await fetchAllDolPages(async ({ offset }) => (offset < 4 ? [{ case_id: offset }, { case_id: offset + 1 }] : []), {
    pageSize: 2, onRows: (rows) => { seen.push(...rows); },
  });
  assert.equal(res.records, null);
  assert.equal(seen.length, 4);
  assert.equal(res.total, 4);
  await assert.rejects(fetchAllDolPages(async () => [{ case_id: 1 }], { pageSize: 1, maxPages: 3 }), /dol_v4_max_pages_reached/);
});

test('a page refused as over DOL\'s size cap (413) is asked again at half the size', async () => {
  // Live answer 2026-12-19: a 10,000-row OSHA inspection page -> 413 "Your request
  // exceeds the current maximum payload size of 6 MB". Pages over 4 rows are refused here.
  const data = Array.from({ length: 9 }, (_, i) => ({ activity_nr: i + 1 }));
  const calls = [];
  const shrunk = [];
  const res = await fetchAllDolPages(async ({ limit, offset }) => {
    calls.push(`${offset}:${limit}`);
    if (limit > 4) { const e = new Error('Your request exceeds the current maximum payload size of 6 MB.'); e.status = 413; throw e; }
    return data.slice(offset, offset + limit);
  }, { pageSize: 10, onShrink: (s) => shrunk.push(s) });
  assert.equal(res.total, 9);
  assert.deepEqual(res.records.map((r) => r.activity_nr), data.map((r) => r.activity_nr));
  assert.deepEqual(calls, ['0:10', '0:5', '0:3', '3:3', '6:3', '9:3']);
  assert.deepEqual(shrunk, [{ offset: 0, from: 10, to: 5 }, { offset: 0, from: 5, to: 3 }]);
  assert.equal(res.page_size_final, 3);
  // Any other refusal is thrown at once, and a 413 at one row is thrown.
  await assert.rejects(fetchAllDolPages(async () => { const e = new Error('bad'); e.status = 400; throw e; }), /bad/);
  await assert.rejects(fetchAllDolPages(async () => { const e = new Error('too big'); e.status = 413; throw e; }, { pageSize: 2 }), /too big/);
});

test('boundary values name the sort keys on both sides of each page break', () => {
  const pages = [
    { count: 2, first: { case_id: 1 }, last: { case_id: 2 } },
    { count: 2, first: { case_id: 2 }, last: { case_id: 3 } },
    { count: 1, first: { case_id: 4 }, last: { case_id: 4 } },
  ];
  assert.deepEqual(boundaryValues(pages, 'case_id'), ['2', '3', '4']);
});

test('keyed set pages past a short page and draws a boundary key again whole', async () => {
  // Citation rows sorted by activity_nr (three rows share inspection 2). The
  // server orders rows WITHIN one inspection differently from request to
  // request and caps the second page short, as the 5 MB cap can. The paged
  // pass alone would hold row 0 of inspection 2 twice and miss row 2.
  const rows = (order) => [[1, 0], [1, 1], ...order.map((n) => [2, n]), [3, 0], [3, 1]]
    .map(([activity_nr, n]) => ({ activity_nr, n }));
  let setCalls = 0;
  const fetchPage = async ({ limit, offset }) => {
    setCalls += 1;
    const all = rows(setCalls === 1 ? [0, 1, 2] : [2, 0, 1]);
    return all.slice(offset, offset + (offset === 3 ? 2 : limit));
  };
  const keyCalls = [];
  const fetchKeysPage = async (values, { offset }) => {
    keyCalls.push({ values, offset });
    return offset === 0 ? rows([0, 1, 2]).filter((r) => values.includes(String(r.activity_nr))) : [];
  };
  const res = await fetchKeyedSet(fetchPage, fetchKeysPage, { field: 'activity_nr', pageSize: 3 });
  assert.deepEqual(res.pages.map((p) => p.count), [3, 2, 2]);
  assert.deepEqual(res.boundary, ['2', '3']);
  assert.deepEqual(res.byKey.get('2').map((r) => r.n), [0, 1, 2]);
  assert.deepEqual(res.byKey.get('1').map((r) => r.n), [0, 1]);
  assert.deepEqual(res.byKey.get('3').map((r) => r.n), [0, 1]);
  // The boundary keys are drawn again in ONE request list, paged to an empty page.
  assert.deepEqual(keyCalls, [{ values: ['2', '3'], offset: 0 }, { values: ['2', '3'], offset: 5 }]);
});

test('a boundary list that fills more than one page is split; one key that does is refused', async () => {
  // Two keys whose rows come back over two pages (as the 5 MB cap can):
  // the list is halved and each key drawn on its own.
  const data = { 7: [{ activity_nr: 7 }, { activity_nr: 7 }], 8: [{ activity_nr: 8 }] };
  const calls = [];
  const page = async (values, { offset }) => {
    calls.push(values.join(','));
    const all = values.flatMap((v) => data[v] || []);
    if (values.length > 1) return offset === 0 ? all.slice(0, 2) : offset === 2 ? all.slice(2) : [];
    return offset === 0 ? all : [];
  };
  const byKey = await fetchKeysWhole(page, ['7', '8'], { field: 'activity_nr' });
  assert.equal(byKey.get('7').length, 2);
  assert.equal(byKey.get('8').length, 1);
  assert.deepEqual(calls, ['7,8', '7,8', '7,8', '7', '7', '8', '8']);
  // One key over two pages cannot be made whole: refused.
  const one = async (values, { offset }) => [[{ activity_nr: 7 }, { activity_nr: 7 }], [{ activity_nr: 7 }], []][offset === 0 ? 0 : offset === 2 ? 1 : 2];
  await assert.rejects(fetchKeysWhole(one, ['7'], { field: 'activity_nr' }), /dol_v4_key_spans_pages: activity_nr 7 returned 3 rows over 2 pages/);
  assert.equal((await fetchKeysWhole(async () => [], [], { field: 'activity_nr' })).size, 0);
});

test('DOL\'s HTTP 204 past the last row is an empty page; any other empty body is still refused', async () => {
  // Live answer 2026-12-19: WHD offset 370,964 (of 370,964 rows) -> 204, content-type
  // application/json, zero-byte body. Offset 500,000 -> 500 (thrown by axios, never a page).
  assert.deepEqual(readDolV4Response({ status: 204, data: '' }), { data: [] });
  assert.equal(readDolV4Response({ status: 200, data: '' }), '');
  assert.equal(readDolV4Response({ status: 204, data: 'There was a server error' }), 'There was a server error');
  assert.deepEqual(readDolV4Response({ status: 200, data: { data: [{ case_id: 15780481 }, { case_id: 1081028538 }] } }).data.length, 2);
  await withDolKey(SENTINEL, async () => {
    const empty = await fetchWhdFilteredRecords({ httpGet: async () => readDolV4Response({ status: 204, data: '' }) });
    assert.deepEqual(empty, []);
    const none = await fetchOshaFilteredRecords({ dataset: 'violation', httpGet: async () => readDolV4Response({ status: 204, data: '' }) });
    assert.deepEqual(none, []);
    await assert.rejects(fetchWhdFilteredRecords({ httpGet: async () => readDolV4Response({ status: 200, data: '' }) }), /dol_whd_unexpected_payload/);
  });
});

test('retries the gateway 502 and the one-off 500 seen on 2026-12-19, never a 401', async () => {
  let n = 0;
  const sleeps = [];
  const ok = await withDolRetries(async () => {
    n += 1;
    if (n < 3) { const e = new Error('Internal server error'); e.status = 502; throw e; }
    return ['row'];
  }, { sleep: async (ms) => { sleeps.push(ms); } });
  assert.deepEqual(ok, ['row']);
  assert.deepEqual(sleeps, [2000, 4000]);
  let m = 0;
  await assert.rejects(withDolRetries(async () => { m += 1; const e = new Error('key missing'); e.status = 401; throw e; }, { sleep: async () => {} }), /key missing/);
  assert.equal(m, 1);
  // The one-off 500 at WHD offset 320,000 (2026-12-19) is retried; a 500 that
  // never clears is still thrown after the last retry.
  let k = 0;
  const after500 = await withDolRetries(async () => {
    k += 1;
    if (k < 2) { const e = new Error('There was a server error querying the dataset.'); e.status = 500; throw e; }
    return ['row'];
  }, { sleep: async () => {} });
  assert.deepEqual(after500, ['row']);
  let j = 0;
  await assert.rejects(withDolRetries(async () => { j += 1; const e = new Error('server error'); e.status = 500; throw e; }, { retries: 3, sleep: async () => {} }), /server error/);
  assert.equal(j, 4);
});

test('filtered draws put the key in the query only and never in an error', async () => {
  const filter = dolFilter([{ field: 'st_cd', operator: 'eq', value: 'WA' }, { field: 'naic_cd', operator: 'eq', value: '623110' }]);
  const p = buildWhdQueryParams({ filter, fields: ['case_id', 'legal_name'], apiKey: SENTINEL });
  assert.equal(p.filter_object, JSON.stringify({ and: [{ field: 'st_cd', operator: 'eq', value: 'WA' }, { field: 'naic_cd', operator: 'eq', value: '623110' }] }));
  assert.equal(p.fields, 'case_id,legal_name');
  assert.equal(p['X-API-KEY'], SENTINEL);
  assert.equal(p.sort_by, 'case_id');
  const o = buildOshaQueryParams({ filter: oshaStateCareFilter('WA'), apiKey: SENTINEL });
  assert.equal(o.sort_by, 'activity_nr');
  assert.match(o.filter_object, /"operator":"in"/);

  await withDolKey(undefined, async () => {
    await assert.rejects(fetchWhdFilteredRecords({ httpGet: async () => [] }), /DOL_API_KEY is not set/);
    await assert.rejects(fetchOshaFilteredRecords({ httpGet: async () => [] }), /DOL_API_KEY is not set/);
  });
  await withDolKey(SENTINEL, async () => {
    const calls = [];
    const rows = await fetchOshaFilteredRecords({ dataset: 'violation', httpGet: async (url, opts) => { calls.push({ url, opts }); return { data: [OSHA_VIOLATION_PREVIEW] }; } });
    assert.equal(rows.length, 1);
    assert.equal(calls[0].url, 'https://apiprod.dol.gov/v4/get/OSHA/violation/json');
    assert.equal(calls[0].opts.params['X-API-KEY'], SENTINEL);
    const failing = async () => { const e = new Error(`GET failed ?X-API-KEY=${SENTINEL}`); e.response = { status: 401, data: 'The API key is either incorrect or missing from your query.' }; throw e; };
    await assert.rejects(fetchWhdFilteredRecords({ httpGet: failing }), (e) => !e.message.includes(SENTINEL) && /status=401/.test(e.message));
    await assert.rejects(fetchOshaFilteredRecords({ httpGet: failing }), (e) => !e.message.includes(SENTINEL) && /status=401/.test(e.message));
    await assert.rejects(fetchOshaFilteredRecords({ httpGet: async () => ({ message: 'Internal server error' }) }), /unexpected_payload/);
  });
});

test('nursing set follows DOL\'s own industry fields, wider than 623110', () => {
  assert.equal(whdIndustryBasis(whdRow('1395914')), 'naics_623110');
  assert.equal(whdIndustryBasis(whdRow('1322621')), 'naics_62311');
  assert.equal(whdIndustryBasis(whdRow('1395912')), 'naics_6231');
  assert.equal(whdIndustryBasis(whdRow('1395900')), 'dol_legacy_code_09670');
  assert.equal(whdIndustryBasis(whdRow('1422542')), 'dol_legacy_code_09170');
  assert.ok(inWhdNursingSet(whdRow('1395914'), 'WA'));
  assert.ok(!inWhdNursingSet({ ...whdRow('1395914'), st_cd: 'OR' }, 'WA'));
  // DOL's subsector label holds the word NURSING but is not the nursing set: listed, not hidden.
  const subsector = { ...whdRow('1395914'), naic_cd: '623', naics_code_description: 'Nursing and Residential Care Facilities' };
  assert.ok(!inWhdNursingSet(subsector, 'WA'));
  assert.ok(isWhdNearScope(subsector, 'WA'));
  assert.ok(inOshaNursingSet(OSHA_WA_STORED, 'WA'));
  assert.ok(!inOshaNursingSet(OSHA_INSPECTION_PREVIEW, 'NH'));
});

test('address form maps whole words only and never reorders them', () => {
  assert.equal(addressForm('1250 Northeast 145th St'), '1250 NE 145TH ST');
  assert.equal(addressForm('1250 NE 145th Street'), '1250 NE 145TH ST');
  assert.equal(addressForm('511 10th Ave South East'), '511 10TH AVE SE');
  assert.equal(addressForm('9116 Gravelly Lake Dr. SW, Ste. B1'), '9116 GRAVELLY LAKE DR SW');
  assert.equal(addressForm('32300 First Avenue South'), '32300 1ST AVE S');
  assert.equal(addressForm('South 414 University Road'), 'S 414 UNIVERSITY RD');
  assert.notEqual(addressForm('South 414 University Road'), addressForm('414 S University Road'));
});

test('CMS ties are shared detail by name or street + ZIP, as the key expects', async () => {
  const index = buildCmsIndex(await cmsRows());
  const tie = (id) => whdRecord(whdRow(id), { state: 'WA', cmsIndex: index, stack }).cms_shared_detail;
  assert.deepEqual(tie('1395914'), { label: DOL_TIE_LABEL, status: 'tied', ccns: ['505202'], basis: ['address'] });
  assert.deepEqual(tie('1395910'), { label: DOL_TIE_LABEL, status: 'tied', ccns: ['505313'], basis: ['name', 'address'] });
  assert.deepEqual(tie('1411424'), { label: DOL_TIE_LABEL, status: 'tied', ccns: ['505346'], basis: ['name'] });
  assert.deepEqual(tie('1741921').ccns, ['505009']);
  assert.deepEqual(tie('1481397').ccns, ['505114']);
  assert.equal(tie('1395908'), null, 'leading directional: words are never reordered');
  assert.equal(tie('1952405'), null, 'adult family home ties to no CMS home');
  // An out-of-state row never ties to a WA home.
  assert.equal(whdRecord({ ...whdRow('1395914'), st_cd: 'OR' }, { state: 'WA', cmsIndex: index, stack }).cms_shared_detail, null);
});

test('two CMS homes for one row are held, never assigned', async () => {
  const rows = await cmsRows();
  const twin = { ...rows.find((r) => r['CMS Certification Number (CCN)'] === '505202'), 'CMS Certification Number (CCN)': '505202-copy' };
  const index = buildCmsIndex([...rows, twin]);
  const t = whdRecord(whdRow('1395914'), { state: 'WA', cmsIndex: index, stack }).cms_shared_detail;
  assert.equal(t.status, 'ambiguous_held');
  assert.deepEqual(t.ccns, ['505202', '505202-copy']);
});

test('stack ties are exact names only, with no suffix swapping', async () => {
  const index = buildCmsIndex(await cmsRows());
  assert.ok(stack.has('LIFE CARE CENTERS OF AMERICA'));
  assert.ok(stack.has('LIFE CARE CENTERS OF AMERICA INC'));
  assert.deepEqual(whdRecord(whdRow('1419279'), { state: 'WA', cmsIndex: index, stack }).stack_name_ties, ['LIFE CARE CENTERS OF AMERICA']);
  assert.deepEqual(whdRecord(whdRow('1395910'), { state: 'WA', cmsIndex: index, stack }).stack_name_ties, ['HALLMARK MANOR']);
  // 'Kindred Nursing Centers West, L.L.C.' is not a name in this stack sample.
  assert.deepEqual(whdRecord(whdRow('1395913'), { state: 'WA', cmsIndex: index, stack }).stack_name_ties, ['QUEEN ANNE HEALTHCARE']);
});

test('organizations only: names with no organization word are withheld, with the street address', async () => {
  const index = buildCmsIndex(await cmsRows());
  const r1 = whdRecord(whdRow('1411429'), { state: 'WA', cmsIndex: index, stack });
  assert.equal(r1.employer_legal_name, null);
  assert.equal(r1.employer_legal_name_withheld, 'no_organization_word_may_be_a_person');
  assert.equal(r1.employer_trade_name, 'Legacy House');
  assert.equal(r1.street_address, null);
  // A shown name that contains the withheld one would reveal it.
  const r2 = whdRecord(whdRow('1960447'), { state: 'WA', cmsIndex: index, stack });
  assert.equal(r2.employer_legal_name, null);
  assert.equal(r2.employer_trade_name, null);
  assert.equal(r2.employer_trade_name_withheld, 'contains_withheld_name');
  // A row tied to one CMS home shows its names.
  const r3 = whdRecord(whdRow('1419279'), { state: 'WA', cmsIndex: index, stack });
  assert.equal(r3.employer_trade_name, 'Garden Terrace at Federal Way');
  assert.ok(hasOrganizationWord('Cheney Care Center Association'));
  assert.ok(!hasOrganizationWord('SCIDPDA'));
});

test('OSHA: state-plan prefix kept verbatim, penalties come from citation rows', async () => {
  assert.deepEqual(oshaNameParts(OSHA_WA_STORED.estab_name), { record_prefix: 'WA317975521', name: 'ALDERCREST HEALTH EDMONDS LLC' });
  assert.deepEqual(oshaNameParts('CHRISTMAS TREE SHOPS'), { record_prefix: null, name: 'CHRISTMAS TREE SHOPS' });
  const index = buildCmsIndex(await cmsRows());
  const deleted = { ...OSHA_VIOLATION_PREVIEW, citation_id: '01007', delete_flag: 'X', current_penalty: '5000', initial_penalty: '5000' };
  const r = oshaRecord(OSHA_WA_STORED, [OSHA_VIOLATION_PREVIEW, deleted], { state: 'WA', cmsIndex: index, stack });
  assert.equal(r.establishment_name, OSHA_WA_STORED.estab_name);
  assert.equal(r.state_record_prefix, 'WA317975521');
  assert.equal(r.citations_count, 1);
  assert.equal(r.citations_deleted, 1);
  assert.equal(r.current_penalty_total, 0, 'the deleted citation is not counted');
  assert.equal(r.citations_without_penalty_value, 1);
  assert.deepEqual(r.citations_by_type, { O: 1 });
  assert.ok(r.in_state_nursing_set);
  const nh = oshaRecord(OSHA_INSPECTION_PREVIEW, [], { state: 'WA', cmsIndex: index, stack });
  assert.equal(nh.in_state_nursing_set, false);
  assert.equal(nh.cms_shared_detail, null);
  assert.equal(nh.reporting_id, '0111700');
});

test('exact duplicate rows are dropped and counted; different rows of one case are kept', () => {
  const a = whdRow('1500126');
  const b = { ...whdRow('1500126'), street_addr_1_txt: '1250 Northeast 145th St' };
  const res = dedupeRows([a, b, { ...a }], 'case_id');
  assert.equal(res.dropped, 1);
  assert.equal(res.rows.length, 2);
});

test('a declared organization\'s name is never withheld, nor hidden by a shorter withheld name (key T13)', async () => {
  // DOL's live row for case 1699283 (2026-12-19). The legal name matches the WA stack
  // organization WELLS FARGO BANK NATIONAL ASSOCIATION (CMS disclosed party, mortgage
  // interest); the trade name "Wells Fargo" has no organization word.
  const row = {
    case_id: 1699283, legal_name: 'Wells Fargo Bank, National Association', trade_nm: 'Wells Fargo',
    street_addr_1_txt: '2501 Seaport Drive Suite BH300', cty_nm: 'Chester', st_cd: 'PA', zip_cd: '19013', naic_cd: '522110',
    findings_start_date: '2012-01-16T00:00:00', findings_end_date: '2013-06-16T00:00:00', case_violtn_cnt: 0, bw_atp_amt: 0,
  };
  const index = buildCmsIndex(await cmsRows());
  assert.ok(stack.has('WELLS FARGO BANK NATIONAL ASSOCIATION'));
  const rec = whdRecord(row, { state: 'WA', cmsIndex: index, stack });
  assert.deepEqual(rec.stack_name_ties, ['WELLS FARGO BANK NATIONAL ASSOCIATION']);
  assert.equal(rec.employer_legal_name, 'Wells Fargo Bank, National Association');
  assert.equal(rec.employer_trade_name, 'Wells Fargo', 'part of the declared name, shown with it');
  assert.equal(rec.employer_legal_name_withheld, null);
  assert.equal(rec.employer_trade_name_withheld, null);
  assert.equal(rec.street_address, '2501 Seaport Drive Suite BH300');
  // With no declared match, the old rule still holds: the shorter name is withheld
  // and hides the longer name that contains it.
  const noBank = new Set([...stack].filter((n) => !n.startsWith('WELLS FARGO')));
  const undeclared = whdRecord(row, { state: 'WA', cmsIndex: index, stack: noBank });
  assert.equal(undeclared.employer_trade_name_withheld, 'no_organization_word_may_be_a_person');
  assert.equal(undeclared.employer_legal_name_withheld, 'contains_withheld_name');
  assert.equal(undeclared.street_address, null);
});

test('summary counts state their units and match their own record sets; key check runs', async () => {
  const index = buildCmsIndex(await cmsRows());
  const ids = ['1395914', '1395910', '1411429', '1500126', '1741921'];
  const whd = ids.map((id) => whdRecord(whdRow(id), { state: 'WA', cmsIndex: index, stack }));
  const osha = [oshaRecord(OSHA_WA_STORED, [], { state: 'WA', cmsIndex: index, stack })];
  const summary = summarize({ whd, osha, nearScope: [], cmsHomes: index.homes.size, stackNames: stack.size, whdPulled: 5, whdDuplicatesDropped: 0, national623110: { rows: 5, cases: 5 } });
  assert.equal(summary.whd.state_nursing.cases, 5);
  assert.equal(summary.whd.state_nursing.cms_homes_tied, 3, '1500126 and 1741921 share 505009');
  assert.ok(countUnitChecks(summary, { whd, osha }).every((c) => c.pass));
  const raw = new Map(ids.map((id) => [id, [whdRow(id)]]));
  const nameChecks = ids.map((id, i) => {
    const r = whdRow(id);
    const rec = whd[i];
    return {
      source: 'dol_whd', id,
      names: [[r.legal_name, rec.employer_legal_name, rec.employer_legal_name_withheld], [r.trade_nm, rec.employer_trade_name, rec.employer_trade_name_withheld]]
        .filter(([n]) => n).map(([n, shown, why]) => ({ raw: n, shown, withheld: why, declared: rec.cms_shared_detail?.status === 'tied' || stack.has(orgNameForm(n)) })),
    };
  });
  const res = checkDolKey({ summary, whd, osha, whdRawByCase: raw, withheldNames: ['SCIDPDA'], nameChecks, outputsText: JSON.stringify(whd), keyValue: SENTINEL }, key);
  const item = (id) => res.items.find((i) => i.id === id);
  assert.equal(item('K6 case 1395914 fields').pass, true);
  assert.equal(item('K7 case 1395914 cms tie').pass, true);
  assert.equal(item('T1 no withheld name is shown as a name in any output record').pass, true);
  assert.equal(item('T1 no shown name contains a withheld name in the same record').pass, true);
  assert.equal(item('T13 a declared organization\'s name is never withheld').pass, true);
  assert.equal(item('T10 key value absent from outputs').pass, true);
  assert.equal(item('K1 cms_wa_homes').pass, false, 'the 8-home sample is not the 193-home file');
  assert.equal(res.pass, false);
});
