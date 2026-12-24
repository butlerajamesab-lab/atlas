import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import {
  REFERENCE_TABLES, REFERENCE_ENGINE, referenceTable, loadReferenceRows, referencesForCcn, referencesForNpi, parseCsvText,
  referenceStorageUrl, loadReferenceTableFromStorage, verifyReferenceTableInStorage,
} from '../src/reference/referenceTables.js';

// Fixtures are rows cut, unchanged, from the filed project files
// (coverage: CCNs 505004 and 505311; SFF: 145419, 505093, 505254;
// A-8-1 Part B: 505463; verbatim: all 9 rows of 505386; WA PMP: five
// 2024Q1/2026Q2 NDC rows and every 2025Q2 and 2025Q4 class row). Each test
// entry is the real registry entry re-pinned to the fixture's sha256,
// so the loader's checks run exactly as on the full file.
// The one change to those rows: a report is given by its report number
// ("report RENX11 RENX12"), not by its file name.
const bytes = (name) => readFileSync(new URL(`./fixtures/reference/${name}`, import.meta.url));
const sha = (b) => createHash('sha256').update(b).digest('hex');
const pinned = (id, name) => {
  const b = bytes(name);
  return { table: { ...referenceTable(id), sha256: sha(b) }, b };
};

test('every table is pinned by a full sha256 and joins on the CCN or the NPI, or is a declared state-level table', () => {
  assert.equal(REFERENCE_TABLES.length, 31);
  assert.equal(REFERENCE_ENGINE.engine_version, '1.1.0');
  assert.equal(new Set(REFERENCE_TABLES.map((t) => t.table_id)).size, 31);
  for (const t of REFERENCE_TABLES) {
    assert.match(t.sha256, /^[0-9a-f]{64}$/, t.table_id);
    if (t.ccn_field === null && t.npi_field === null) assert.equal(t.join_field, 'state', t.table_id); // state-level context only
    if (t.ccn_field !== null) assert.ok(t.columns.includes(t.ccn_field), t.table_id);
    if (t.npi_field !== null) assert.ok(t.columns.includes(t.npi_field), t.table_id);
    assert.ok(t.key_fields.every((k) => t.columns.includes(k)), t.table_id);
  }
});

test('the 12 tables of engine 1.0.0 keep their entries: same pins, no NPI field', () => {
  const v1 = {
    cms_2567_coverage_wa: 'c8949e28', cms_2567_verbatim_wa: '769215ab', cms_qm_mds_wa: '338446a7', cms_qm_claims_wa: 'f0211d8d',
    cms_sff_nov2026: '30a66cc7', hcris_a81_part_a_wa: 'f48b8d32', hcris_a81_part_b_wa: '16f9656f', hcris_a81_totals_wa: '718193e3',
    money_name_match_fec_wa_stack: 'ff1c4938', money_name_match_pdc_wa_stack: 'fc7b3719', oig_leie_exact_name_matches: 'fcd0ad2c',
    acl_nors_wa_context_by_ffy: 'f853a848',
  };
  for (const [id, pin] of Object.entries(v1)) {
    assert.ok(referenceTable(id).sha256.startsWith(pin), id);
    assert.equal(referenceTable(id).npi_field, null, id);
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

// Shared pharmacy lane tables (engine 1.1.0). Fixtures are rows cut,
// unchanged, from the filed project files under pharmacy-lane/.
test('Part D prescribers join by NPI; a CMS blank stays blank and is never indexed as zero', () => {
  const { table, b } = pinned('pharmacy_prescribers_partd_wa_2024', 'pharmacy-partd.csv');
  const t = loadReferenceRows(table, b);
  assert.equal(t.by_ccn.size, 0);
  assert.deepEqual([...t.by_npi.keys()].sort(), ['1003003153', '1003004573']);
  assert.equal(t.by_npi.get('1003004573')[0].Tot_Benes, '');
  assert.equal(t.receipt.npis, 2);
});

test('facility links index the same row by NPI and by CCN, and keep CMS\'s record type', () => {
  const { table, b } = pinned('pharmacy_prescriber_facility_links_wa', 'pharmacy-facility-links.csv');
  const t = loadReferenceRows(table, b);
  assert.equal(t.by_ccn.get('505412')[0], t.by_npi.get('1639131386')[0]);
  assert.equal(t.by_ccn.get('505412')[0].cms_record_type, 'Reassignment');
  assert.match(t.rows[0].link, /does not show where the prescriber works/);
});

test('address links are all shared detail; a relabeled row is refused', () => {
  const { table, b } = pinned('pharmacy_prescriber_address_links_wa', 'pharmacy-address-links.csv');
  const t = loadReferenceRows(table, b);
  assert.ok(t.rows.every((r) => r.link_basis === 'shared_detail'));
  const relabeled = Buffer.from(b.toString('utf8').replace(',shared_detail,', ',official_id,'));
  assert.throws(() => loadReferenceRows({ ...table, sha256: sha(relabeled) }, relabeled), /required_value/);
});

test('flagged drugs: indexed under each official-ID CCN of the list; shared-address CCNs are not indexed', () => {
  const { table, b } = pinned('pharmacy_prescriber_flagged_drugs_wa_2024', 'pharmacy-flagged-drugs.csv');
  const t = loadReferenceRows(table, b);
  assert.equal(t.by_ccn.get('504002').length, 13);
  assert.equal(t.by_ccn.get('504009').length, 13);
  assert.equal(t.by_ccn.size, 2);
  assert.ok(t.rows.every((r) => r.facility_ccns_by_shared_address === '504009' && r.link_basis === 'official_id | shared_detail'));
  assert.equal(t.by_npi.get('1194061614').length, 13);
});

test('rates and medians: side by side only, no median under 11 values, medians are state-level', () => {
  const r = pinned('pharmacy_prescriber_rates_wa_2024', 'pharmacy-rates.csv');
  const rates = loadReferenceRows(r.table, r.b);
  assert.ok(!Object.keys(rates.rows[0]).some((c) => /rank|percentile|ratio|diff|times/i.test(c)));
  assert.equal(rates.by_npi.get('1003003153')[0].wa_specialty_median_opioid_claims_per_opioid_patient, '1.08');
  const m = pinned('pharmacy_specialty_medians_wa_2024', 'pharmacy-medians.csv');
  const med = loadReferenceRows(m.table, m.b);
  assert.equal(med.by_ccn.size + med.by_npi.size, 0);
  for (const row of med.rows) assert.equal(row.wa_specialty_median === '', Number(row.prescribers_with_a_value) < 11, row.Prscrbr_Type);
});

test('Open Payments summary: no record means 0 records and blank dollars; the totals match the record rows', () => {
  const p = pinned('pharmacy_prescriber_industry_payments_wa_2024', 'pharmacy-payments.csv');
  const pay = loadReferenceRows(p.table, p.b);
  const none = pay.by_npi.get('1003004573')[0];
  assert.deepEqual([none.general_payment_records, none.general_payment_total_usd, none.general_paying_companies], ['0', '', '']);
  const g = pinned('pharmacy_prescriber_general_payments_wa_2024', 'pharmacy-general.csv');
  const gen = loadReferenceRows(g.table, g.b);
  const rows = gen.by_npi.get('1003003153');
  assert.equal(rows.length, Number(pay.by_npi.get('1003003153')[0].general_payment_records));
  const cents = rows.reduce((s, x) => s + Math.round(Number(x.Total_Amount_of_Payment_USDollars) * 100), 0);
  assert.equal((cents / 100).toFixed(2), pay.by_npi.get('1003003153')[0].general_payment_total_usd);
  assert.equal(new Set(rows.map((x) => x.Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID)).size, 5);
  assert.ok(!Object.keys(rows[0]).some((c) => /Street_Address|Zip_Code|Contextual_Information/.test(c)));
});

test('research rows: the teaching hospital is indexed by CCN, a blank CCN is not indexed', () => {
  const { table, b } = pinned('pharmacy_prescriber_research_payments_wa_2024', 'pharmacy-research.csv');
  const t = loadReferenceRows(table, b);
  assert.equal(t.by_npi.get('1033529649').length, 4);
  assert.deepEqual([...t.by_ccn.keys()], ['500008']);
  assert.ok(!t.by_ccn.has(''));
  assert.ok(t.rows.every((r) => r.role === 'principal_investigator_1'));
});

test('ownership rows keep CMS\'s holder wording and never name the family member', () => {
  const { table, b } = pinned('pharmacy_prescriber_ownership_interests_wa_2024', 'pharmacy-ownership.csv');
  const t = loadReferenceRows(table, b);
  assert.deepEqual(t.by_npi.get('1427232925').map((r) => r.Interest_Held_by_Physician_or_an_Immediate_Family_Member).sort(), ['Immediate family member', 'Physician Covered Recipient']);
  assert.ok(!Object.keys(t.rows[0]).some((c) => /family_member_name|First_Name|Last_Name/.test(c)));
});

test('nursing-home drug citations and SNF drug lines join by CCN; a home that filed twice keeps both reports', () => {
  const c = pinned('pharmacy_nh_drug_citations_wa', 'pharmacy-nh-citations.jsonl');
  const cit = loadReferenceRows(c.table, c.b);
  assert.equal(cit.by_ccn.get('505009').length, 3);
  assert.equal(cit.by_npi.size, 0);
  const h = pinned('pharmacy_snf_hcris_drug_lines_wa', 'pharmacy-hcris.csv');
  const hc = loadReferenceRows(h.table, h.b);
  assert.deepEqual(hc.by_ccn.get('505096').map((r) => r.report_record_number), ['1451469', '1451774']);
});

test('nursing-home v2: eight tags by CCN; OCR rows name how each scanned page was tied; held rows carry no words', () => {
  const c = pinned('pharmacy_nh_drug_citations_8tags_wa', 'pharmacy-nh-citations-v2.jsonl');
  const t = loadReferenceRows(c.table, c.b);
  assert.equal(t.by_ccn.get('505236').length, 8);
  assert.equal(t.by_npi.size, 0);
  const ocr = t.rows.filter((r) => r.status === 'OCR (scanned pages)');
  assert.equal(ocr.length, 4);
  assert.ok(ocr.every((r) => r.deficiency_text && Object.keys(r.scanned_page_binding).length === r.pages.length));
  const tagSet = t.rows.filter((r) => r.survey_date === '2024-11-26').map((r) => [r.tag, [...new Set(Object.values(r.scanned_page_binding))]]);
  assert.deepEqual(tagSet, [['F757', ['tag set']], ['F758', ['tag set']], ['F761', ['tag set']]]);
  assert.ok(t.rows.filter((r) => r.status.startsWith('held')).every((r) => !r.deficiency_text));
  assert.ok(!t.rows.some((r) => /score|confidence/i.test(Object.keys(r).join(' '))));
});

test('hospital drug citations join by CCN; the held row keeps its place with blank text', () => {
  const h = pinned('pharmacy_hospital_drug_citations_wa', 'pharmacy-hospital-citations.csv');
  const t = loadReferenceRows(h.table, h.b);
  assert.equal(t.by_ccn.get('504013').length, 8);
  assert.equal(t.by_npi.size, 0);
  const held = t.by_ccn.get('501303').filter((r) => r.status.startsWith('held'));
  assert.equal(held.length, 1);
  assert.equal(held[0].statement_text, '');
  assert.ok(t.by_ccn.get('504013').every((r) => r.provision.startsWith('42 CFR 482.') && r.statement_text.includes('CFR(s):')));
  const out = referencesForCcn('504013', [t]);
  assert.equal(out.tables.pharmacy_hospital_drug_citations_wa.length, 8);
});

test('WA Medicaid drug rows: state-level, no CCN or NPI index, suppressed rows stay blank', () => {
  const m = pinned('pharmacy_medicaid_sdud_wa_2024', 'pharmacy-sdud-wa.csv');
  const t = loadReferenceRows(m.table, m.b);
  assert.equal(m.table.join_field, 'state');
  assert.equal(t.by_ccn.size, 0);
  assert.equal(t.by_npi.size, 0);
  assert.ok(t.rows.filter((r) => r['Suppression Used'] === 'true').every((r) => r['Number of Prescriptions'] === '' && r['Total Amount Reimbursed'] === ''));
  assert.ok(t.rows.some((r) => r.lane_groups === 'fda_epc_opioid_agonist|fda_epc_opioid_antagonist'));
});

test('owner ID bridge: roles join by NPI and facility CCN, every row is an official-ID link, a relabeled row is refused', () => {
  const r = pinned('pharmacy_prescriber_owner_roles_official_id_wa', 'pharmacy-owner-roles.csv');
  const t = loadReferenceRows(r.table, r.b);
  assert.equal(t.by_npi.get('1003130030').length, 10);
  assert.deepEqual([...t.by_ccn.keys()].sort(), ['505455', '505517', '505519', '505520', '505534']);
  assert.ok(t.rows.every((x) => x.link === 'official_id_pac_npi' && x.owner_pac_id === '6305082405'));
  assert.deepEqual([...new Set(t.rows.map((x) => x.role_code))].sort(), ['43', '72']);
  const relabeled = Buffer.from(r.b.toString('utf8').replace(',official_id_pac_npi,', ',shared_detail_not_identity,'));
  assert.throws(() => loadReferenceRows({ ...r.table, sha256: sha(relabeled) }, relabeled), /required_value/);
  const n = pinned('pharmacy_owner_pac_npi_bridge_national', 'pharmacy-owner-pac-npi-bridge.csv');
  const b = loadReferenceRows(n.table, n.b);
  assert.equal(b.by_npi.get('1003130030')[0].owner_pac_id, '6305082405');
  assert.equal(b.by_ccn.size, 0);
  assert.ok(!n.table.columns.some((c) => /name|address|zip/i.test(c)));
});

test('WA PMP dispensing: state-level, groups follow FDA classes, blank MME stays blank, no person or place column, 2025Q3 absent', () => {
  const n = pinned('pharmacy_wa_pmp_dispensing_by_ndc_quarter', 'pharmacy-wa-pmp-ndc.csv');
  const t = loadReferenceRows(n.table, n.b);
  assert.equal(n.table.join_field, 'state');
  assert.equal(t.by_ccn.size, 0);
  assert.equal(t.by_npi.size, 0);
  assert.ok(!n.table.columns.some((c) => /patient|prescriber|dispenser|pharmacy|npi|zip|county|city|address|recordnumber/i.test(c)));
  const groups = { fda_epc_opioid_agonist: ['Opioid Agonist [EPC]', 'Partial Opioid Agonist [EPC]', 'Opioid Agonist/Antagonist [EPC]', 'Partial Opioid Agonist/Antagonist [EPC]', 'mu-Opioid Receptor Agonist [EPC]'],
    fda_epc_opioid_antagonist: ['Opioid Antagonist [EPC]'], fda_epc_antipsychotic: ['Atypical Antipsychotic [EPC]', 'Typical Antipsychotic [EPC]'] };
  for (const r of t.rows) {
    const terms = new Set(r.fda_pharm_classes.split(',').map((x) => x.trim()));
    assert.equal(r.lane_groups, Object.keys(groups).filter((g) => groups[g].some((x) => terms.has(x))).join('|'), r.ndc);
  }
  const clonazepam = t.rows.find((r) => r.ndc === '00004005801');
  assert.equal(clonazepam.totalmme, '');
  assert.equal(clonazepam.records_with_totalmme, '0');
  assert.equal(t.rows.find((r) => r.ndc === '00054018813').lane_groups, 'fda_epc_opioid_agonist|fda_epc_opioid_antagonist');
  const c = pinned('pharmacy_wa_pmp_dispensing_by_class_quarter', 'pharmacy-wa-pmp-class.csv');
  const k = loadReferenceRows(c.table, c.b);
  assert.equal(k.rows.filter((r) => r.yearqtr === '2025Q2').reduce((a, r) => a + Number(r.records), 0), 2523358);
  assert.ok(k.rows.some((r) => r.yearqtr === '2025Q4'));
  assert.ok(!k.rows.some((r) => r.yearqtr === '2025Q3'));
});

test('referencesForNpi: asks only NPI tables, and keeps loaded-but-empty apart from not loaded', () => {
  const r = pinned('pharmacy_prescriber_rates_wa_2024', 'pharmacy-rates.csv');
  const g = pinned('pharmacy_prescriber_general_payments_wa_2024', 'pharmacy-general.csv');
  const s = pinned('cms_sff_nov2026', 'sff.csv');
  const loaded = [loadReferenceRows(r.table, r.b), loadReferenceRows(g.table, g.b), loadReferenceRows(s.table, s.b)];
  const out = referencesForNpi('1003004573', loaded);
  assert.equal(out.tables.pharmacy_prescriber_rates_wa_2024.length, 1);
  assert.deepEqual(out.tables.pharmacy_prescriber_general_payments_wa_2024, []);
  assert.ok(!('cms_sff_nov2026' in out.tables));
  assert.ok(out.not_loaded.includes('pharmacy_prescriber_industry_payments_wa_2024'));
  assert.ok(!out.not_loaded.includes('cms_sff_nov2026'));
});

test('storage read: same path under a prefix, same pin; a changed byte or a missing object is refused', async () => {
  const p = pinned('pharmacy_wa_pmp_dispensing_by_class_quarter', 'pharmacy-wa-pmp-class.csv');
  const cfg = { supabaseUrl: 'https://example.supabase.co/', key: 'test-key', bucket: 'atlas-reference', prefix: 'files/' };
  assert.equal(referenceStorageUrl(p.table, cfg),
    'https://example.supabase.co/storage/v1/object/authenticated/atlas-reference/files/pharmacy-lane/wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-class-quarter.csv');
  const asked = [];
  const serve = (body, status = 200) => async (url, init) => {
    asked.push([url, init.headers.Authorization]);
    return { ok: status === 200, status, arrayBuffer: async () => body.buffer.slice(body.byteOffset, body.byteOffset + body.byteLength) };
  };
  const t = await loadReferenceTableFromStorage(p.table, { ...cfg, fetchImpl: serve(p.b) });
  const disk = loadReferenceRows(p.table, p.b);
  assert.deepEqual(t.rows, disk.rows);
  assert.equal(t.receipt.sha256, disk.receipt.sha256);
  assert.deepEqual(t.receipt.read_from, { kind: 'supabase_storage', bucket: 'atlas-reference', object: 'files/pharmacy-lane/wa-2026-12-v1/wa-pmp/wa-pmp-dispensations-by-class-quarter.csv' });
  assert.equal(asked[0][1], 'Bearer test-key');
  const changed = Buffer.from(p.b); changed[changed.length - 2] ^= 1;
  await assert.rejects(loadReferenceTableFromStorage(p.table, { ...cfg, fetchImpl: serve(changed) }), /reference_table_sha256_mismatch/);
  await assert.rejects(loadReferenceTableFromStorage(p.table, { ...cfg, fetchImpl: serve(Buffer.alloc(0), 404) }), /reference_storage_read_failed: .* HTTP 404/);
  await assert.rejects(loadReferenceTableFromStorage(p.table, { ...cfg, key: '' }), /reference_storage_config_missing/);
});

test('storage read-back: hashes the streamed bytes against the pin, never parses, reports a missing object', async () => {
  const { readBackReferenceTables, referenceStorageConfig } = await import('../src/routes/referenceTables.js');
  const p = pinned('pharmacy_wa_pmp_dispensing_by_ndc_quarter', 'pharmacy-wa-pmp-ndc.csv');
  const cfg = { supabaseUrl: 'https://example.supabase.co', key: 'test-key', bucket: 'atlas-reference', prefix: '' };
  const chunks = [p.b.subarray(0, 100), p.b.subarray(100)];
  const streamed = async () => ({ ok: true, status: 200, body: { async *[Symbol.asyncIterator]() { yield* chunks; } } });
  const ok = await verifyReferenceTableInStorage(p.table, { ...cfg, fetchImpl: streamed });
  assert.equal(ok.matches, true);
  assert.equal(ok.bytes, p.b.length);
  const missing = async () => ({ ok: false, status: 404 });
  const out = await readBackReferenceTables({ ...cfg, fetchImpl: missing }, [p.table]);
  assert.equal(out.matched, 0);
  assert.equal(out.receipts[0].error, 'HTTP 404');
  assert.deepEqual(referenceStorageConfig({ SUPABASE_URL: 'u', SUPABASE_SERVICE_ROLE_KEY: 'k' }), { supabaseUrl: 'u', key: 'k', bucket: 'atlas-reference', prefix: '' });
});
