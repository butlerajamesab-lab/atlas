// Atlas's use of the shared Lighthouse sign-in gate (login plan step 4).
// Off unless ATLAS_REQUIRE_LIGHTHOUSE_SIGNIN is exactly "true".
//
// Who may open Atlas, Alexander 2026-12-24: "Atlas will be accessible through
// admin and professional." Lighthouse doesn't grant a professional level yet,
// so for now the pages open to the accounts in LIGHTHOUSE_ADMIN_USER_IDS.
import {
  access_token_from_cookies,
  create_lighthouse_signin_gate,
  create_session_verifier,
  lighthouse_signin_gate_config,
  lighthouse_signin_middleware
} from './lighthouse-signin-gate.js';
import { posix } from 'node:path';

export const ATLAS_SIGNIN_SITE = {
  switch_env: 'ATLAS_REQUIRE_LIGHTHOUSE_SIGNIN',
  public_origin_env: 'ATLAS_PUBLIC_ORIGIN',
  default_public_origin: 'https://atlas.columbiacitycustomllc.com'
};

// The people-facing surfaces in src/server.js are the open ones: the UI pages
// and files served from public/, and the /ui-api/ reads behind them. Every
// other route already needs its own machine credential (ATLAS_INGEST_TOKEN on
// /v1/ingest, the signed Civic Genome delivery, ATLAS_CONTROL_TOKEN on
// /scheduler and everything mounted after requireControl), so this gate leaves
// those to their tokens and puts only the people-facing surfaces behind the
// Lighthouse sign-in.
const PUBLIC_FILE = /^\/[A-Za-z0-9._-]+\.(html|js|css|map|svg|png|ico|json|txt|woff2?)$/;

function is_people_surface_spelling(method, pathname) {
  if (pathname.startsWith('/ui-api/') || pathname === '/ui-api') return true;
  if (method !== 'GET' && method !== 'HEAD') return false;
  if (pathname === '/health' || pathname === '/favicon.ico') return false;
  return pathname === '/' || PUBLIC_FILE.test(pathname);
}

// The handlers behind this gate read a path more loosely than a plain string
// match: Express routes ignore letter case ("/UI-API/contracts" reaches the
// /ui-api handler), and express.static decodes percent escapes and resolves
// "." and ".." before it looks for a file ("/%69ndex.html" serves index.html).
// So every spelling those handlers could accept is checked, and a path that
// cannot be decoded is treated as a people surface (closed, not open).
function path_spellings(pathname) {
  const spellings = [pathname, pathname.toLowerCase()];
  let decoded;
  try {
    decoded = decodeURIComponent(pathname);
  } catch {
    return null;
  }
  const resolved = posix.normalize(decoded.replace(/\\/g, '/')).replace(/\/{2,}/g, '/');
  spellings.push(decoded, decoded.toLowerCase(), resolved, resolved.toLowerCase());
  return spellings;
}

export function is_atlas_people_surface(method, pathname) {
  const spellings = path_spellings(String(pathname ?? ''));
  if (spellings === null) return true;
  return spellings.some((spelling) => is_people_surface_spelling(method, spelling));
}

export function atlas_signin_required(env = process.env) {
  return lighthouse_signin_gate_config(ATLAS_SIGNIN_SITE, env).enabled;
}

export function atlas_signin_middleware(env = process.env, fetch_impl = globalThis.fetch) {
  const config = lighthouse_signin_gate_config(ATLAS_SIGNIN_SITE, env);
  const admins = lighthouse_admin_user_ids(env);
  const gate = create_lighthouse_signin_gate({
    // On with nobody on the admin list is a setup mistake: refuse and say so.
    config: { ...config, configured: Boolean(config.configured && admins.size > 0) },
    is_exempt: (method, pathname) => !is_atlas_people_surface(method, pathname),
    verify: config.enabled ? create_session_verifier(config, fetch_impl) : async () => null,
    is_allowed: (user) => admins.has(user.id),
    not_allowed_message: 'You are signed in, but Atlas is open only to admin accounts for now.'
  });
  return lighthouse_signin_middleware(gate);
}

// Login plan step 5: the admin areas (everything behind ATLAS_CONTROL_TOKEN)
// also open for Alexander's own Lighthouse sign-in, so he no longer pastes the
// key. Off unless the sign-in switch is on AND LIGHTHOUSE_ADMIN_USER_IDS names
// at least one Lighthouse account id. Machines keep using the bearer token.
export function lighthouse_admin_user_ids(env = process.env) {
  return new Set(String(env.LIGHTHOUSE_ADMIN_USER_IDS ?? '')
    .split(',').map((id) => id.trim()).filter(Boolean));
}

export function create_lighthouse_admin_check(env = process.env, fetch_impl = globalThis.fetch) {
  const config = lighthouse_signin_gate_config(ATLAS_SIGNIN_SITE, env);
  const admins = lighthouse_admin_user_ids(env);
  if (!config.enabled || !config.configured || admins.size === 0) return async () => false;
  const verify = create_session_verifier(config, fetch_impl);
  return async function is_lighthouse_admin(req) {
    const token = access_token_from_cookies(req.headers?.cookie, config.cookie_name);
    if (!token) return false;
    const user = await verify(token);
    return Boolean(user && admins.has(user.id));
  };
}

/** Bearer token for machines, or Alexander's Lighthouse sign-in, else the token check's own answer. */
export function require_control_or_lighthouse_admin(require_token, is_lighthouse_admin) {
  return async function control_or_admin(req, res, next) {
    const authorization = req.get?.('authorization') ?? req.headers?.authorization;
    if (!authorization) {
      try {
        if (await is_lighthouse_admin(req)) return next();
      } catch {
        // Fall through to the token check, which refuses.
      }
    }
    return require_token(req, res, next);
  };
}
