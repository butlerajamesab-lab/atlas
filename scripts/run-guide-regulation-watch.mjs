// Usage: node scripts/run-guide-regulation-watch.mjs --from 2026-12-03 --to 2026-12-10 [--out report.md] [--json flags.json]
// Reads docs/feeds/guide-cfr-watchlist.json. Writes nothing anywhere except the files you name.
import { readFileSync, writeFileSync } from 'node:fs';
import { fetchFederalRegister, fetchEcfrVersions, runFederalRegisterMatch, indexWatchlist, matchEcfrVersions, renderWeeklyList } from '../src/feeds/guideRegulationWatch.js';

const arg = (name) => { const i = process.argv.indexOf(`--${name}`); return i > 0 ? process.argv[i + 1] : null; };
const from = arg('from'); const to = arg('to');
if (!from || !to) { console.error('need --from YYYY-MM-DD --to YYYY-MM-DD'); process.exit(2); }
const watchlist = JSON.parse(readFileSync(new URL('../docs/feeds/guide-cfr-watchlist.json', import.meta.url), 'utf8'));
const pulledAt = new Date().toISOString();
const docs = await fetchFederalRegister({ from, to });
const frFlags = runFederalRegisterMatch(docs, watchlist, pulledAt);
const index = indexWatchlist(watchlist);
const titles = [...new Set((watchlist.entries || []).map((e) => e.title))].sort((a, b) => a - b);
const ecfrMatches = [];
for (const t of titles) ecfrMatches.push(...matchEcfrVersions(await fetchEcfrVersions({ title: t, since: from, until: to }), index, { to }));
const md = renderWeeklyList({ from, to, frFlags, ecfrMatches, pulledAt });
if (arg('out')) writeFileSync(arg('out'), md); else process.stdout.write(md);
if (arg('json')) writeFileSync(arg('json'), JSON.stringify({ from, to, pulled_at: pulledAt, fr_documents_read: docs.length, fr_flags: frFlags, ecfr_matches: ecfrMatches }, null, 2));
console.error(`read ${docs.length} Federal Register documents; ${frFlags.length} flags; ${ecfrMatches.length} eCFR part matches`);
