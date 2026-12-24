// Lighthouse sign-in gate (login plan step 4, decided by Alexander 2026-12-07
// and 2026-12-08: Lighthouse is the one front door; a shared sign-in cookie
// carries the session to the other sites).
//
// Ported from Kaleidoscope src/lighthouse-signin-gate.mjs (live since
// 2026-12-08, confirmed by Alexander) with the switch name, public origin and
// exempt routes passed in per site. When the site's switch is exactly "true",
// every request except the site's exempt routes must carry the shared
// Lighthouse sign-in cookie, and that sign-in is checked with Lighthouse's
// Supabase, the same check the Lighthouse server makes. Without it, a page
// request is sent to the Lighthouse sign-in and back; anything else gets 401.
//
// Unset (the default) = no gate, exactly the behaviour before this change.
// If the gate is on but not configured, it refuses everything (503) rather
// than letting people through unchecked.

import { createHash } from 'node:crypto';

const DEFAULT_LOGIN_URL = 'https://lighthouse.columbiacitycustomllc.com/login';
const MAX_CHUNKS = 10;
const CACHE_TTL_MS = 60_000;
const CACHE_MAX_ENTRIES = 1000;
const VERIFY_TIMEOUT_MS = 5000;

/**
 * site = { switch_env, public_origin_env, default_public_origin }
 */
export function lighthouse_signin_gate_config(site, env = process.env) {
  if (env[site.switch_env] !== 'true') return { enabled: false };
  const supabase_url = env.LIGHTHOUSE_SUPABASE_URL?.trim().replace(/\/+$/, '') ?? '';
  const anon_key = env.LIGHTHOUSE_SUPABASE_ANON_KEY?.trim() ?? '';
  let project_ref = '';
  try {
    project_ref = new URL(supabase_url).hostname.split('.')[0];
  } catch {
    project_ref = '';
  }
  return {
    enabled: true,
    configured: Boolean(supabase_url && anon_key && project_ref),
    supabase_url,
    anon_key,
    cookie_name: project_ref ? `sb-${project_ref}-auth-token` : '',
    login_url: env.LIGHTHOUSE_LOGIN_URL?.trim() || DEFAULT_LOGIN_URL,
    public_origin: (env[site.public_origin_env]?.trim() || site.default_public_origin).replace(/\/+$/, '')
  };
}

export function parse_cookie_header(header) {
  const cookies = new Map();
  if (!header) return cookies;
  for (const part of String(header).split(';')) {
    const separator = part.indexOf('=');
    if (separator <= 0) continue;
    const name = part.slice(0, separator).trim();
    try {
      cookies.set(name, decodeURIComponent(part.slice(separator + 1).trim()));
    } catch {
      // A malformed cookie is ignored, never trusted.
    }
  }
  return cookies;
}

// Rebuilds the session Lighthouse stored (see Lighthouse
// client/src/lib/shared-session-storage.ts) and returns its access token.
export function access_token_from_cookies(cookie_header, cookie_name) {
  if (!cookie_name) return null;
  const cookies = parse_cookie_header(cookie_header);
  if (!cookies.has(`${cookie_name}.0`)) return null;
  let value = '';
  for (let index = 0; index < MAX_CHUNKS; index += 1) {
    const chunk = cookies.get(`${cookie_name}.${index}`);
    if (chunk === undefined) break;
    value += chunk;
  }
  try {
    const session = JSON.parse(value);
    const token = typeof session?.access_token === 'string' ? session.access_token.trim() : '';
    return token || null;
  } catch {
    return null;
  }
}

export function create_session_verifier(config, fetch_impl = globalThis.fetch, now = () => Date.now()) {
  const cache = new Map();
  return async function verify(token) {
    const key = createHash('sha256').update(token).digest('hex');
    const cached = cache.get(key);
    if (cached && cached.expires_at > now()) return cached.user;

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), VERIFY_TIMEOUT_MS);
    let user = null;
    try {
      const response = await fetch_impl(`${config.supabase_url}/auth/v1/user`, {
        headers: { apikey: config.anon_key, authorization: `Bearer ${token}` },
        signal: controller.signal
      });
      if (response.ok) {
        const body = await response.json();
        if (typeof body?.id === 'string' && body.id) user = { id: body.id };
      }
    } catch {
      user = null; // Unreachable or timed out = not signed in, never let through.
    } finally {
      clearTimeout(timer);
    }

    if (user) {
      if (cache.size >= CACHE_MAX_ENTRIES) cache.delete(cache.keys().next().value);
      cache.set(key, { user, expires_at: now() + CACHE_TTL_MS });
    }
    return user;
  };
}

export function signin_redirect_url(config, request_url) {
  const back = new URL(request_url ?? '/', `${config.public_origin}/`);
  const target = new URL(config.login_url);
  target.searchParams.set('interactive', '1');
  target.searchParams.set('return_to', `${config.public_origin}${back.pathname}${back.search}`);
  return target.href;
}

/**
 * Returns null when the request may continue, or the response to send:
 * { status, headers, body }. is_exempt(method, pathname) names the routes
 * machines call; each of those keeps its own token or signature check.
 * is_allowed(user) decides whether a signed-in account may open this site; one
 * that may not is told so, and is not sent back to the sign-in it already has.
 */
export function create_lighthouse_signin_gate({ config, is_exempt, verify, is_allowed = () => true, not_allowed_message = "This account can't open this site." }) {
  return async function gate(req) {
    if (!config.enabled) return null;
    const pathname = new URL(req.url ?? '/', 'http://localhost').pathname;
    if (is_exempt(req.method, pathname)) return null;

    if (!config.configured) {
      return {
        status: 503,
        headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
        body: JSON.stringify({ error: 'lighthouse_signin_gate_not_configured' })
      };
    }

    const token = access_token_from_cookies(req.headers?.cookie, config.cookie_name);
    const user = token ? await verify(token) : null;
    if (user && is_allowed(user)) return null;

    const accepts_html = String(req.headers?.accept ?? '').includes('text/html');
    if (user) {
      return {
        status: 403,
        headers: { 'content-type': `${accepts_html ? 'text/plain' : 'application/json'}; charset=utf-8`, 'cache-control': 'no-store' },
        body: accepts_html ? not_allowed_message : JSON.stringify({ error: 'account_not_allowed' })
      };
    }
    if (req.method === 'GET' && accepts_html) {
      return {
        status: 302,
        headers: { location: signin_redirect_url(config, req.url), 'cache-control': 'no-store' },
        body: ''
      };
    }
    return {
      status: 401,
      headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
      body: JSON.stringify({ error: 'lighthouse_signin_required' })
    };
  };
}

/** Express middleware around the gate. */
export function lighthouse_signin_middleware(gate) {
  return async function lighthouse_signin(req, res, next) {
    try {
      const refusal = await gate({ method: req.method, url: req.originalUrl, headers: req.headers });
      if (!refusal) return next();
      res.status(refusal.status);
      for (const [name, value] of Object.entries(refusal.headers)) res.setHeader(name, value);
      return res.end(refusal.body);
    } catch {
      res.status(503).setHeader('cache-control', 'no-store');
      return res.json({ error: 'lighthouse_signin_gate_failed' });
    }
  };
}
