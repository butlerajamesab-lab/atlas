import express from 'express';
import { REFERENCE_TABLES, REFERENCE_ENGINE, verifyReferenceTableInStorage } from '../reference/referenceTables.js';

// Reference tables read back from Atlas's own storage (Alexander's
// choice, 2026-12-20 09:02 UTC: "New private bucket in Atlas"). Each
// table's file is fetched from the private bucket by the path the
// registry pins and hashed as it streams; the receipt says whether the
// bytes match the pin. Receipts only, never rows. Mounted after
// requireControl: an operator surface. Read-only.
export const REFERENCE_STORAGE_CACHE_TTL_MS = 10 * 60 * 1000;

export function referenceStorageConfig(env = process.env) {
  return {
    supabaseUrl: env.REFERENCE_STORAGE_URL || env.SUPABASE_URL,
    key: env.REFERENCE_STORAGE_KEY || env.SUPABASE_SERVICE_ROLE_KEY,
    bucket: env.REFERENCE_STORAGE_BUCKET || 'atlas-reference',
    prefix: env.REFERENCE_STORAGE_PREFIX || '',
  };
}

export async function readBackReferenceTables(cfg, tables = REFERENCE_TABLES) {
  const receipts = [];
  for (const t of tables) {
    try {
      receipts.push(await verifyReferenceTableInStorage(t, cfg));
    } catch (error) {
      receipts.push({ table_id: t.table_id, object: `${cfg.prefix}${t.project_file}`, matches: false, error: error instanceof Error ? error.message : String(error) });
    }
  }
  return { engine: REFERENCE_ENGINE, bucket: cfg.bucket, read_at: new Date().toISOString(),
    matched: receipts.filter((r) => r.matches).length, of: receipts.length, receipts };
}

export function referenceTablesRouter({ apiError }, env = process.env) {
  const router = express.Router();
  let cached = null;
  let cachedAt = 0;
  router.get('/reference-api/storage-receipts', async (req, res) => {
    const now = Date.now();
    if (cached && req.query.refresh !== '1' && now - cachedAt <= REFERENCE_STORAGE_CACHE_TTL_MS) return res.json({ ...cached, cached: true });
    const cfg = referenceStorageConfig(env);
    if (!cfg.supabaseUrl || !cfg.key) return apiError(res, 503, 'reference storage is not configured');
    try {
      cached = await readBackReferenceTables(cfg);
      cachedAt = Date.now();
      return res.json({ ...cached, cached: false });
    } catch (error) {
      return apiError(res, 500, error instanceof Error ? error.message : String(error));
    }
  });
  return router;
}
