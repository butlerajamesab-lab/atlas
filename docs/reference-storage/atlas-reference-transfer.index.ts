// atlas-reference-transfer: issues signed upload and download links for ONE private Atlas bucket,
// atlas-reference, which holds the files Atlas's reference tables are pinned to (same relative paths
// as the registry in atlas src/reference/referenceTables.js). It never receives file bytes and cannot
// delete or overwrite (signed upload links refuse an existing object). Access needs a token whose sha256
// is pinned below (the token itself is not stored here), and the function refuses all requests after
// OPEN_UNTIL. Made 2026-12-20 for Alexander's choice "New private bucket in Atlas" (card, 09:02 UTC).
import { createClient } from "jsr:@supabase/supabase-js@2";

const TOKEN_SHA256 = "c25feb9d2d315fe06b19cad9ec4ceec717b688aa67dd9e4983eb59b302b13da0";
const BUCKET = "atlas-reference";
const OPEN_UNTIL = Date.parse("2026-12-23T00:00:00Z");
const MAX_DOWNLOAD_SECONDS = 3600;
const SAFE_PATH = /^[A-Za-z0-9._=\/-]{1,900}$/;

async function sha256hex(s: string): Promise<string> {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function json(o: unknown, status = 200): Response {
  return new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
}

Deno.serve(async (req: Request) => {
  if (Date.now() > OPEN_UNTIL) return json({ error: "closed" }, 410);
  const tok = req.headers.get("x-transfer-token") ?? "";
  if (tok.length < 32 || (await sha256hex(tok)) !== TOKEN_SHA256) return json({ error: "forbidden" }, 403);
  if (req.method !== "POST") return json({ error: "method not allowed" }, 405);
  const body = await req.json().catch(() => null);
  if (!body || typeof body.action !== "string") return json({ error: "bad request" }, 400);

  const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, {
    auth: { persistSession: false },
  });

  if (body.action === "init") {
    const existing = await sb.storage.getBucket(BUCKET);
    if (existing.data) return json({ bucket: existing.data.id, public: existing.data.public, created: false });
    const made = await sb.storage.createBucket(BUCKET, { public: false });
    if (made.error) return json({ error: made.error.message }, 500);
    return json({ bucket: BUCKET, public: false, created: true });
  }

  const raw = Array.isArray(body.paths) ? body.paths : [];
  const paths = raw.filter((p: unknown) => typeof p === "string" && SAFE_PATH.test(p) && !p.includes("..") && !p.startsWith("/"));
  if (paths.length === 0 || paths.length > 100 || paths.length !== raw.length) return json({ error: "paths" }, 400);

  if (body.action === "sign_upload") {
    const items = [];
    for (const p of paths) {
      const r = await sb.storage.from(BUCKET).createSignedUploadUrl(p);
      items.push(r.error ? { path: p, error: r.error.message } : { path: p, signedUrl: r.data.signedUrl });
    }
    return json({ items });
  }

  if (body.action === "sign_download") {
    const secs = Math.min(Math.max(Number(body.expiresIn) || 600, 60), MAX_DOWNLOAD_SECONDS);
    const r = await sb.storage.from(BUCKET).createSignedUrls(paths, secs);
    if (r.error) return json({ error: r.error.message }, 500);
    return json({ items: r.data });
  }

  return json({ error: "unknown action" }, 400);
});
