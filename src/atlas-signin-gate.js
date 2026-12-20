// Atlas's use of the shared Lighthouse sign-in gate (login plan step 4).
// Off unless ATLAS_REQUIRE_LIGHTHOUSE_SIGNIN is exactly "true".
import {
  create_lighthouse_signin_gate,
  create_session_verifier,
  lighthouse_signin_gate_config,
  lighthouse_signin_middleware
} from './lighthouse-signin-gate.js';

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

export function is_atlas_people_surface(method, pathname) {
  if (pathname.startsWith('/ui-api/') || pathname === '/ui-api') return true;
  if (method !== 'GET' && method !== 'HEAD') return false;
  if (pathname === '/health' || pathname === '/favicon.ico') return false;
  return pathname === '/' || PUBLIC_FILE.test(pathname);
}

export function atlas_signin_middleware(env = process.env, fetch_impl = globalThis.fetch) {
  const config = lighthouse_signin_gate_config(ATLAS_SIGNIN_SITE, env);
  const gate = create_lighthouse_signin_gate({
    config,
    is_exempt: (method, pathname) => !is_atlas_people_surface(method, pathname),
    verify: config.enabled ? create_session_verifier(config, fetch_impl) : async () => null
  });
  return lighthouse_signin_middleware(gate);
}
