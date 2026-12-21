// Builds src/reference/regsDocketCommentIndex.json: every public comment id on
// each listed docket, read from the Regulations.gov v4 /comments list. Only for
// dockets whose comment period has closed, so the list is fixed. The list API
// returns at most 5,000 results per query, so each docket is read in
// posted-date windows that are split until each holds 5,000 or fewer.
//   node scripts/build-regs-comment-index.mjs CMS-2023-0144 [more dockets...]
import axios from 'axios';
import { writeFileSync, readFileSync, existsSync } from 'node:fs';
import crypto from 'node:crypto';

const BASE = 'https://api.regulations.gov/v4/comments';
const KEY = process.env.REGULATIONS_GOV_API_KEY || '';
const headers = KEY ? { 'X-Api-Key': KEY, Accept: 'application/json' } : { Accept: 'application/json' };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let requests = 0;

async function get(params) {
  for (let t = 0; t < 6; t += 1) {
    try {
      requests += 1;
      const { data } = await axios.get(BASE, { params, headers, timeout: 60000 });
      await sleep(1200);
      return data;
    } catch (err) {
      const s = err?.response?.status;
      if (s && s < 500 && s !== 429) throw err;
      await sleep(s === 429 ? 60000 : 10000 * (t + 1));
    }
  }
  throw new Error('regulations.gov list request kept failing');
}

const day = (d) => d.toISOString().slice(0, 10);
async function windowIds(docket, a, b, out) {
  const base = { 'filter[docketId]': docket, 'filter[postedDate][ge]': a, 'filter[postedDate][le]': b, 'page[size]': 250, sort: 'postedDate,documentId' };
  const first = await get({ ...base, 'page[number]': 1 });
  const total = first.meta.totalElements;
  if (total > 5000) {
    const d0 = new Date(`${a}T00:00:00Z`); const d1 = new Date(`${b}T00:00:00Z`);
    if (d0.getTime() === d1.getTime()) {
      // One day over the 5,000 cap: read it from both ends of the document-id order.
      if (total > 10000) throw new Error(`more than 10,000 comments posted on ${a} for ${docket}`);
      for (const sort of ['documentId', '-documentId']) {
        for (let p = 1; p <= 20; p += 1) {
          const d = await get({ ...base, sort, 'page[number]': p });
          for (const x of d.data) out.add(x.id);
          if (d.data.length < 250) break;
        }
      }
      return;
    }
    const mid = new Date(d0.getTime() + Math.floor((d1 - d0) / 86400000 / 2) * 86400000);
    await windowIds(docket, a, day(mid), out);
    await windowIds(docket, day(new Date(mid.getTime() + 86400000)), b, out);
    return;
  }
  for (let p = 1; p <= first.meta.totalPages; p += 1) {
    const d = p === 1 ? first : await get({ ...base, 'page[number]': p });
    for (const x of d.data) out.add(x.id);
  }
}

const dockets = process.argv.slice(2);
if (!dockets.length) throw new Error('name at least one docket id');
const outPath = new URL('../src/reference/regsDocketCommentIndex.json', import.meta.url);
const prior = existsSync(outPath) ? JSON.parse(readFileSync(outPath, 'utf8')).dockets : [];
const result = [];
for (const docket of dockets) {
  const meta = await get({ 'filter[docketId]': docket, 'page[size]': 5 });
  const ids = new Set();
  await windowIds(docket, '1990-01-01', day(new Date()), ids);
  const prefix = `${docket}-`;
  const suffixes = [...ids].filter((i) => i.startsWith(prefix)).map((i) => i.slice(prefix.length));
  const width = Math.min(...suffixes.map((s) => s.length));
  const nums = suffixes.map(Number).sort((x, y) => x - y);
  const rebuilt = new Set(nums.map((n) => `${prefix}${String(n).padStart(width, '0')}`));
  if (rebuilt.size !== ids.size || [...ids].some((i) => !rebuilt.has(i))) throw new Error(`${docket}: ids do not rebuild from suffix + padding ${width}`);
  if (nums.length !== meta.meta.totalElements) throw new Error(`${docket}: read ${nums.length} ids, list says ${meta.meta.totalElements}`);
  result.push({
    docket_id: docket,
    listed_at: new Date().toISOString(),
    list_total_elements: meta.meta.totalElements,
    suffix_width: width,
    id_set_sha256: crypto.createHash('sha256').update([...ids].sort().join('\n')).digest('hex'),
    comment_number_suffixes: nums,
  });
}
const keep = prior.filter((d) => !dockets.includes(d.docket_id));
writeFileSync(outPath, `${JSON.stringify({
  note: 'Every public comment id on each docket, from the Regulations.gov v4 comments list (closed comment periods only). Built by scripts/build-regs-comment-index.mjs. id = docket_id + "-" + suffix zero-padded to at least suffix_width digits.',
  dockets: [...keep, ...result],
})}\n`);
console.log(JSON.stringify({ requests, dockets: result.map(({ comment_number_suffixes, ...r }) => ({ ...r, comments: comment_number_suffixes.length })) }, null, 2));
