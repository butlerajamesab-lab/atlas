import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';

const migration = readFileSync(new URL('../src/schema/20261210_company_stack_and_linked_pairs.sql', import.meta.url), 'utf8');
const rollback = readFileSync(new URL('../src/schema/rollback/20261210_company_stack_and_linked_pairs.sql', import.meta.url), 'utf8');
const TABLES = ['company_stack_run', 'company_stack_link', 'company_stack_link_retirement', 'linked_pair', 'linked_pair_hold'];

test('every table is immutable, forced through RLS and closed to anon and authenticated', () => {
  for (const table of TABLES) {
    assert.match(migration, new RegExp(`create trigger ${table}_immutable before update or delete on atlas\\.${table}`));
    assert.match(migration, new RegExp(`alter table atlas\\.${table} force row level security`));
    assert.match(migration, new RegExp(`revoke all privileges on table atlas\\.${table} from public, anon, authenticated`));
  }
});

test('no score, confidence or severity column exists', () => {
  assert.doesNotMatch(migration, /\b(score|confidence|severity)\b\s+(numeric|real|double|integer|smallint|text)/i);
});

test('shared detail can never be stored as a declared link', () => {
  assert.match(migration, /check \(\(link_type = 'listed_at_address'\) = \(basis = 'shared_detail'\)\)/);
});

test('migration is marked not applied and the rollback refuses to drop stored results', () => {
  assert.match(migration, /NOT APPLIED/);
  assert.match(rollback, /company_stack_rollback_refused/);
});

const disclosureMigration = readFileSync(new URL('../src/schema/20261224_company_stack_enrollment_disclosure.sql', import.meta.url), 'utf8');
const disclosureRollback = readFileSync(new URL('../src/schema/rollback/20261224_company_stack_enrollment_disclosure.sql', import.meta.url), 'utf8');

test('enrollment disclosure table is immutable, closed, scoreless, not applied, and its undo refuses stored rows', () => {
  const table = 'company_stack_enrollment_disclosure';
  assert.match(disclosureMigration, new RegExp(`create trigger ${table}_immutable before update or delete on atlas\\.${table}`));
  assert.match(disclosureMigration, new RegExp(`alter table atlas\\.${table} force row level security`));
  assert.match(disclosureMigration, new RegExp(`revoke all privileges on table atlas\\.${table} from public, anon, authenticated`));
  assert.doesNotMatch(disclosureMigration, /\b(score|confidence|severity)\b\s+(numeric|real|double|integer|smallint|text)/i);
  assert.match(disclosureMigration, /NOT APPLIED/);
  assert.match(disclosureRollback, /company_stack_rollback_refused/);
});
