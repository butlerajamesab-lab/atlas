// Wider ownership: ties from outside the CMS facility owner files (SEC Exhibit 21
// subsidiary lists; CMS Medicare Advantage / Part D parent organizations) to the
// organizations those owner files list.
//
// Every tie here is a name tie, labeled shared_detail_not_identity: neither the
// SEC list nor the MA contract file carries a CMS associate ID. Names are matched
// exactly after one declared normalization (upper case; '.' and ',' removed;
// whitespace collapsed). No substrings, no abbreviation expansion, no fuzzy match.
// Individuals are never matched: only TYPE - OWNER = O rows are read.

import { cmsRoleGroup } from './cmsOwnershipSource.js';

export const WIDER_OWNERSHIP_VERSION = '1.0.0';
export const NAME_TIE_LABEL = 'shared_detail_not_identity';

export function normalizeOrgName(name) {
  return String(name ?? '').toUpperCase().replace(/[.,]/g, ' ').replace(/\s+/g, ' ').trim();
}

const decode = (s) => s.replace(/&nbsp;|&#160;/g, ' ').replace(/&amp;/g, '&').replace(/&#8217;|&rsquo;/g, '’')
  .replace(/&#8220;|&ldquo;/g, '“').replace(/&#8221;|&rdquo;/g, '”').replace(/&#8211;|&ndash;/g, '–')
  .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)));

// Exhibit 21 as CVS files it: a bullet glyph per level (• ◦ ▪ o), then "Name (Jurisdiction)".
// The glyph can sit in its own element, share the name's line ("◦Noah HoldCo II, Inc."),
// or be an empty element, so a row is read without depending on it:
//   - a line ending "(Jurisdiction)" (optional trailing *) is a row, unless it is a
//     "(continued)" page heading;
//   - a line right after a standalone glyph, or led by a glyph, is a row even with no
//     jurisdiction (the filing has two such rows).
// level comes from the glyph when there is one, else null.
const LEVEL = { '•': 1, '◦': 2, '▪': 3, o: 4 };
const GLYPHS = new Set(['•', '◦', '▪', 'o', '§']);
export function parseExhibit21(html) {
  const lines = decode(String(html).replace(/<[^>]+>/g, '\n')).split('\n').map((l) => l.trim()).filter(Boolean);
  const items = [];
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    if (GLYPHS.has(line)) continue;
    const lead = /^([•◦▪§])\s*(.+)$/.exec(line);
    const body = lead ? lead[2] : line;
    const prevGlyph = i > 0 && GLYPHS.has(lines[i - 1]) ? lines[i - 1] : null;
    const m = /^(.+?)\s*\(([^()]+)\)\s*\*?$/.exec(body);
    if (m && /continued/i.test(m[2])) continue;
    if (!m && !lead && !prevGlyph) continue;
    const glyph = lead ? lead[1] : prevGlyph;
    items.push({ name: (m ? m[1] : body).trim(), jurisdiction: m ? m[2] : '', level: glyph ? LEVEL[glyph] ?? null : null });
  }
  return items;
}

// listings: [{ owner_associate_id, owner_name, owner_type, role_code, kind, enrollment_state, ccn, association_date }]
// returns name ties for each outside name that equals an owner name.
export function nameTies(outsideNames, listings, { source }) {
  const wanted = new Map();
  for (const n of outsideNames) {
    const key = normalizeOrgName(n);
    if (key) wanted.set(key, n);
  }
  const ties = new Map();
  for (const l of listings) {
    if (l.owner_type !== 'O') continue;
    const key = normalizeOrgName(l.owner_name);
    if (!wanted.has(key)) continue;
    const id = `${key}|${l.owner_associate_id}`;
    if (!ties.has(id)) ties.set(id, { outside_name: wanted.get(key), owner_associate_id: l.owner_associate_id, owner_name_as_published: l.owner_name, source, label: NAME_TIE_LABEL, by_role_group: {}, by_kind: {}, by_kind_in_state: {}, listings_by_state: {} });
    const t = ties.get(id);
    const group = cmsRoleGroup(l.role_code);
    if (l.enrollment_state) (t.listings_by_state[l.enrollment_state] ||= []).push({ kind: l.kind, ccn: l.ccn, role_code: l.role_code, association_date: l.association_date });
    t.by_role_group[group] = (t.by_role_group[group] || 0) + 1;
    if (group === 'ownership' || group === 'control') {
      t.by_kind[l.kind] = (t.by_kind[l.kind] || 0) + 1;
      if (l.enrollment_state) t.by_kind_in_state[l.enrollment_state] = { ...(t.by_kind_in_state[l.enrollment_state] || {}), [l.kind]: ((t.by_kind_in_state[l.enrollment_state] || {})[l.kind] || 0) + 1 };
    }
  }
  return [...ties.values()].sort((a, b) => a.outside_name.localeCompare(b.outside_name) || a.owner_associate_id.localeCompare(b.owner_associate_id));
}

// Grades a run against docs/keys/wa-wider-ownership.key.json.
export function checkWiderOwnershipKey(run, key) {
  const f = [];
  const e = key.expected;
  if (run.ex21_items !== e.cvs_ex21.subsidiaries_listed) f.push(`ex21 items ${run.ex21_items} != ${e.cvs_ex21.subsidiaries_listed}`);
  if (e.cvs_ex21.distinct_names !== undefined && run.ex21_distinct_names !== e.cvs_ex21.distinct_names) f.push(`ex21 distinct names ${run.ex21_distinct_names} != ${e.cvs_ex21.distinct_names}`);
  if (e.cvs_ex21.distinct_name_jurisdiction_pairs !== undefined && run.ex21_distinct_pairs !== e.cvs_ex21.distinct_name_jurisdiction_pairs) f.push(`ex21 distinct pairs ${run.ex21_distinct_pairs} != ${e.cvs_ex21.distinct_name_jurisdiction_pairs}`);
  for (const n of e.cvs_ex21.must_include || []) if (!run.ex21_names.includes(n)) f.push(`ex21 lacks ${n}`);
  for (const n of e.cvs_ex21.must_not_include || []) if (run.ex21_names.includes(n)) f.push(`ex21 holds ${n}`);
  const exNames = [...new Set(run.ex21_ties.map((t) => t.outside_name))].sort();
  if (exNames.join('|') !== e.cvs_ex21.names_meeting_cms_facility_files.join('|')) f.push(`ex21 names ${exNames.join('|')}`);
  const om = run.ex21_ties.find((t) => t.owner_associate_id === e.omnicare_in_cms_snf_owners.owner_associate_id);
  if (!om) f.push('omnicare tie missing');
  else {
    const wa = (om.listings_by_state[key.state] || []);
    const ccns = [...new Set(wa.map((x) => x.ccn))].sort();
    if (ccns.join(',') !== e.omnicare_in_cms_snf_owners.wa_ccns.join(',')) f.push(`omnicare wa ccns ${ccns}`);
    if (wa.some((x) => x.role_code !== e.omnicare_in_cms_snf_owners.role_code)) f.push('omnicare wa role not 72 only');
    if ((om.by_kind_in_state[key.state] || null) !== null) f.push('omnicare counted as ownership/control in state');
  }
  const ma = run.ma_ties.filter((t) => Object.keys(t.by_kind).length);
  if (new Set(ma.map((t) => t.outside_name)).size !== e.ma_parent_matches.parents_matching) f.push(`ma parents ${new Set(ma.map((t) => t.outside_name)).size}`);
  if (ma.length !== e.ma_parent_matches.owner_ids_matching) f.push(`ma owner ids ${ma.length}`);
  const waIds = ma.filter((t) => t.by_kind_in_state[key.state]).map((t) => t.owner_associate_id).sort();
  if (waIds.join(',') !== e.ma_parent_matches.wa_owner_ids.join(',')) f.push(`ma wa ids ${waIds}`);
  if ([...run.ex21_ties, ...run.ma_ties].some((t) => t.label !== NAME_TIE_LABEL)) f.push('a name tie lacks the shared_detail label');
  return { pass: f.length === 0, failures: f };
}
