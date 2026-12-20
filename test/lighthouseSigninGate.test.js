import assert from 'node:assert/strict';
import test from 'node:test';
import express from 'express';
import { atlas_signin_middleware, is_atlas_people_surface } from '../src/atlas-signin-gate.js';

// Lighthouse's real Supabase project; the cookie name follows from it.
const ENV_ON = {
  ATLAS_REQUIRE_LIGHTHOUSE_SIGNIN: 'true',
  LIGHTHOUSE_SUPABASE_URL: 'https://wepxlinwbjrkqdzkqpar.supabase.co',
  LIGHTHOUSE_SUPABASE_ANON_KEY: 'anon-key-for-test'
};
const COOKIE = 'sb-wepxlinwbjrkqdzkqpar-auth-token';
const session_cookie = (token) => `${COOKIE}.0=${encodeURIComponent(JSON.stringify({ access_token: token }))}`;

// Stands in for Supabase /auth/v1/user: only "good-token" is a live session.
async function fake_supabase(url, init) {
  const ok = String(url).endsWith('/auth/v1/user') && init.headers.authorization === 'Bearer good-token';
  return { ok, json: async () => (ok ? { id: 'user-1' } : {}) };
}

async function serve(env) {
  const app = express();
  app.use(atlas_signin_middleware(env, fake_supabase));
  app.get('/health', (_req, res) => res.json({ ok: true }));
  app.get('/ui-api/overview', (_req, res) => res.json({ overview: true }));
  app.get('/', (_req, res) => res.send('atlas'));
  app.post('/v1/ingest/signals', (_req, res) => res.status(401).json({ error: 'token checked by route' }));
  app.get('/reservoir-api/streams', (_req, res) => res.status(401).json({ error: 'control token checked by route' }));
  const server = await new Promise((resolve) => { const s = app.listen(0, '127.0.0.1', () => resolve(s)); });
  return { base: `http://127.0.0.1:${server.address().port}`, close: () => new Promise((r) => server.close(r)) };
}

test('off by default: the UI and its reads stay as before', async () => {
  const { base, close } = await serve({});
  try {
    assert.equal((await fetch(`${base}/ui-api/overview`)).status, 200);
  } finally { await close(); }
});

test('on: signed-out UI goes to Lighthouse sign-in; /ui-api gets 401; machine routes keep their own tokens', async () => {
  const { base, close } = await serve(ENV_ON);
  try {
    const page = await fetch(`${base}/`, { headers: { accept: 'text/html' }, redirect: 'manual' });
    assert.equal(page.status, 302);
    assert.equal(new URL(page.headers.get('location')).searchParams.get('return_to'), 'https://atlas.columbiacitycustomllc.com/');
    assert.equal((await fetch(`${base}/ui-api/overview`)).status, 401);
    assert.equal((await fetch(`${base}/health`)).status, 200);
    const ingest = await fetch(`${base}/v1/ingest/signals`, { method: 'POST' });
    assert.equal((await ingest.json()).error, 'token checked by route');
    const reservoir = await fetch(`${base}/reservoir-api/streams`);
    assert.equal((await reservoir.json()).error, 'control token checked by route');
  } finally { await close(); }
});

test('on: a live Lighthouse session opens the UI; a dead one does not', async () => {
  const { base, close } = await serve(ENV_ON);
  try {
    assert.equal((await fetch(`${base}/ui-api/overview`, { headers: { cookie: session_cookie('good-token') } })).status, 200);
    assert.equal((await fetch(`${base}/ui-api/overview`, { headers: { cookie: session_cookie('expired') } })).status, 401);
  } finally { await close(); }
});

test('people surfaces are the UI pages, public files and /ui-api only', () => {
  assert.equal(is_atlas_people_surface('GET', '/'), true);
  assert.equal(is_atlas_people_surface('GET', '/reservoir.html'), true);
  assert.equal(is_atlas_people_surface('GET', '/atlas-app.js'), true);
  assert.equal(is_atlas_people_surface('POST', '/ui-api/overview'), true);
  assert.equal(is_atlas_people_surface('GET', '/health'), false);
  assert.equal(is_atlas_people_surface('POST', '/v1/civic-genome/snapshots'), false);
  assert.equal(is_atlas_people_surface('POST', '/scheduler/bridge-drain'), false);
  assert.equal(is_atlas_people_surface('GET', '/operator-api/status'), false);
});

// Login plan step 5: the admin's own Lighthouse sign-in opens the control routes.
import { create_lighthouse_admin_check, require_control_or_lighthouse_admin } from '../src/atlas-signin-gate.js';

async function serve_control(env) {
  const app = express();
  const token_check = (req, res, next) => (req.get('authorization') === 'Bearer machine-key' ? next() : res.status(401).json({ error: 'Unauthorized' }));
  app.use(require_control_or_lighthouse_admin(token_check, create_lighthouse_admin_check(env, fake_supabase)));
  app.get('/reservoir-api/streams', (_req, res) => res.json({ streams: [] }));
  const server = await new Promise((resolve) => { const s = app.listen(0, '127.0.0.1', () => resolve(s)); });
  return { base: `http://127.0.0.1:${server.address().port}`, close: () => new Promise((r) => server.close(r)) };
}

test('control routes: the admin session opens them, other accounts and no session do not, machines keep the key', async () => {
  const { base, close } = await serve_control({ ...ENV_ON, LIGHTHOUSE_ADMIN_USER_IDS: 'user-1' });
  try {
    const url = `${base}/reservoir-api/streams`;
    assert.equal((await fetch(url, { headers: { cookie: session_cookie('good-token') } })).status, 200);
    assert.equal((await fetch(url)).status, 401);
    assert.equal((await fetch(url, { headers: { cookie: session_cookie('expired') } })).status, 401);
    assert.equal((await fetch(url, { headers: { authorization: 'Bearer machine-key' } })).status, 200);
    assert.equal((await fetch(url, { headers: { authorization: 'Bearer wrong', cookie: session_cookie('good-token') } })).status, 401);
  } finally { await close(); }
});

test('control routes: a signed-in account that is not on the admin list is refused; unset list = key only', async () => {
  let served = await serve_control({ ...ENV_ON, LIGHTHOUSE_ADMIN_USER_IDS: 'someone-else' });
  try {
    assert.equal((await fetch(`${served.base}/reservoir-api/streams`, { headers: { cookie: session_cookie('good-token') } })).status, 401);
  } finally { await served.close(); }
  served = await serve_control(ENV_ON);
  try {
    assert.equal((await fetch(`${served.base}/reservoir-api/streams`, { headers: { cookie: session_cookie('good-token') } })).status, 401);
  } finally { await served.close(); }
});

test('on: other spellings of a people surface are still behind the sign-in', async () => {
  const app = express();
  app.use(atlas_signin_middleware(ENV_ON, fake_supabase));
  app.get('/ui-api/contracts', (_req, res) => res.json({ contracts: true }));
  app.use(express.static('public'));
  const server = await new Promise((resolve) => { const s = app.listen(0, '127.0.0.1', () => resolve(s)); });
  const base = `http://127.0.0.1:${server.address().port}`;
  try {
    for (const path of ['/UI-API/contracts', '/Ui-Api/contracts', '/%75i-api/contracts', '/%69ndex.html', '/INDEX.HTML', '/%E0%A4%A']) {
      const res = await fetch(`${base}${path}`, { headers: { accept: 'application/json' } });
      assert.equal(res.status, 401, `${path} should need the sign-in`);
    }
    assert.equal((await fetch(`${base}/%69ndex.html`, { headers: { cookie: session_cookie('good-token') } })).status, 200);
  } finally { await new Promise((r) => server.close(r)); }
});

test('people-surface check covers case, escapes and dot segments', () => {
  assert.equal(is_atlas_people_surface('GET', '/UI-API/contracts'), true);
  assert.equal(is_atlas_people_surface('POST', '/Ui-Api/x'), true);
  assert.equal(is_atlas_people_surface('GET', '/%69ndex.html'), true);
  assert.equal(is_atlas_people_surface('GET', '//reservoir.html'), true);
  assert.equal(is_atlas_people_surface('GET', '/%zz'), true);
  assert.equal(is_atlas_people_surface('GET', '/health'), false);
  assert.equal(is_atlas_people_surface('POST', '/v1/ingest/signals'), false);
  assert.equal(is_atlas_people_surface('GET', '/reservoir-api/streams'), false);
});
