// CMS Form 2567 text layer: the surveyors' own words, read from the
// report PDF and kept as plain text, one block per citation.
//
// Why: the CMS Health Deficiencies rows carry the tag, the grade and
// the regulation's title, never what happened. The narrative lives
// only in the 2567 (document lane brief, 2026-12-10). The November
// pilot (cmsForm2567Adapter.js) kept only a fingerprint of each PDF;
// this module adds the text.
//
// Determinism: the same PDF bytes and the same pdfjs-dist version
// give the same text. The extractor name and version ride with every
// text layer. No model, no scoring, no guessing: a field that cannot
// be read is left null and said so in `unread`.
//
// Layout facts this parser relies on, measured on the four Washington
// complaint reports Alexander downloaded on 2026-12-10 (the lane's
// fixed test set):
//   - the body sits below the column header "(X4) ID PREFIX TAG"
//     (y ~ 543) and above the footer disclaimer on page 1
//     ("Any deficiency statement ending with an asterisk...") or the
//     form footer "FORM CMS-2567" on continuation pages;
//   - the left column (x < 175) holds the tag ("F 0600"), the
//     "Level of Harm - ..." text and "Residents Affected - ...";
//   - the right column holds the regulation title and the narrative;
//   - a citation that runs onto the next page repeats its tag there.

export const FORM_2567_TEXT_EXTRACTOR = Object.freeze({ name: 'pdfjs-dist', version: '5.4.296', parser: 'atlas.cms_2567_text.v1' });

const LEFT_COLUMN_MAX_X = 175;
const TAG_LINE = /^([A-Z]) ?(\d{4})$/;
const DATE_MDY = /^(\d{2})\/(\d{2})\/(\d{4})$/;

function squash(value) {
  return String(value ?? '').replace(/\s+/g, ' ').trim();
}

// PDF bytes -> pages of positioned text items. pdfjs-dist needs
// Node >= 20, so it loads only when a PDF is actually read.
export async function extractForm2567Pages(bytes) {
  const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs');
  const data = new Uint8Array(bytes);
  const doc = await pdfjs.getDocument({ data, isEvalSupported: false, disableFontFace: true, verbosity: 0 }).promise;
  const pages = [];
  for (let number = 1; number <= doc.numPages; number += 1) {
    const page = await doc.getPage(number);
    const content = await page.getTextContent();
    pages.push({
      number,
      items: content.items
        .filter((item) => typeof item.str === 'string' && item.str.trim() !== '')
        .map((item) => ({ x: Math.round(item.transform[4]), y: Math.round(item.transform[5]), str: item.str })),
    });
  }
  await doc.destroy();
  return pages;
}

// Group items into visual lines (same y, within 2 points), top to
// bottom, each line's items left to right.
function lines(items) {
  const sorted = [...items].sort((a, b) => (b.y - a.y) || (a.x - b.x));
  const out = [];
  for (const item of sorted) {
    const last = out[out.length - 1];
    if (last && Math.abs(last.y - item.y) <= 2) last.items.push(item);
    else out.push({ y: item.y, items: [item] });
  }
  for (const line of out) {
    line.items.sort((a, b) => a.x - b.x);
    line.text = squash(line.items.map((i) => i.str).join(''));
  }
  return out;
}

function columnText(items) {
  return lines(items).map((l) => l.text).filter(Boolean);
}

function readHeader(page) {
  const header = { ccn: null, survey_date: null, provider_name: null, street: null, city_state_zip: null };
  const top = page.items.filter((i) => i.y > 560);
  const ccnItem = top.find((i) => i.x > 175 && i.x < 310 && /^[0-9A-Z]{6}$/.test(i.str.trim()));
  if (ccnItem) header.ccn = ccnItem.str.trim();
  const dateItem = top.find((i) => i.x > 440 && i.y < 700 && DATE_MDY.test(i.str.trim()));
  if (dateItem) {
    const [, m, d, y] = dateItem.str.trim().match(DATE_MDY);
    header.survey_date = `${y}-${m}-${d}`;
  }
  const nameLine = lines(top.filter((i) => i.x < 175 && i.y < 610 && i.y > 570))[0];
  if (nameLine) header.provider_name = nameLine.text;
  const addr = lines(top.filter((i) => i.x > 310 && i.y < 610 && i.y > 570));
  if (addr[0]) header.street = addr[0].text;
  if (addr[1]) header.city_state_zip = addr[1].text;
  return header;
}

function bodyBounds(page) {
  const columnHeader = page.items.find((i) => i.str.startsWith('(X4) ID PREFIX TAG'));
  const top = columnHeader ? columnHeader.y - 12 : 530;
  const disclaimer = page.items.find((i) => i.str.startsWith('Any deficiency statement ending with an asterisk'));
  const formFooter = page.items.find((i) => i.str.startsWith('FORM CMS-2567'));
  const bottom = disclaimer ? disclaimer.y + 4 : (formFooter ? formFooter.y + 4 : 40);
  return { top, bottom };
}

// Pages of positioned items -> { header, citations, unread }.
export function parseForm2567Pages(pages) {
  const unread = [];
  const header = pages.length ? readHeader(pages[0]) : {};
  for (const [field, value] of Object.entries(header)) if (value === null) unread.push(`header.${field}`);

  const citations = [];
  let current = null;
  for (const page of pages) {
    const { top, bottom } = bodyBounds(page);
    const body = page.items.filter((i) => i.y < top && i.y > bottom);
    const bodyLines = lines(body);
    for (const line of bodyLines) {
      const left = squash(line.items.filter((i) => i.x < LEFT_COLUMN_MAX_X).map((i) => i.str).join(''));
      const right = squash(line.items.filter((i) => i.x >= LEFT_COLUMN_MAX_X).map((i) => i.str).join(' '));
      const tag = left.match(TAG_LINE);
      if (tag) {
        const key = `${tag[1]}${tag[2]}`;
        if (current && current.tag === key) {
          if (!current.pages.includes(page.number)) current.pages.push(page.number);
          current._continuing = true;
        } else {
          current = { tag: key, prefix: tag[1], tag_number: tag[2], level_of_harm_lines: [], residents_affected: null, statement_lines: [], pages: [page.number], _continuing: false };
          citations.push(current);
        }
      } else if (current && left) {
        if (left.startsWith('Residents Affected - ')) {
          if (!current._continuing) current.residents_affected = left.slice('Residents Affected - '.length);
        } else if (!current._continuing) {
          current.level_of_harm_lines.push(left);
        }
      }
      if (current && right && right !== '(continued on next page)') current.statement_lines.push(right);
    }
  }

  return {
    header,
    citations: citations.map((c) => {
      const harm = squash(c.level_of_harm_lines.join(' '));
      return {
        tag: c.tag,
        prefix: c.prefix,
        tag_number: c.tag_number,
        level_of_harm: harm.startsWith('Level of Harm - ') ? harm.slice('Level of Harm - '.length) : (harm || null),
        residents_affected: c.residents_affected,
        statement: squash(c.statement_lines.join(' ')),
        pages: c.pages,
      };
    }),
    unread,
  };
}

// CMS's grid: severity level from the letter, and the scope words
// Care Compare prints for isolated / pattern / widespread.
// Source: CMS SOM Appendix P, Deficiency Categorization, and the
// Scope and Severity Grid (VDH reprint, Dec 2018), uploaded 2026-12-10.
const GRADE = Object.freeze({
  A: [1, 'isolated'], B: [1, 'pattern'], C: [1, 'widespread'],
  D: [2, 'isolated'], E: [2, 'pattern'], F: [2, 'widespread'],
  G: [3, 'isolated'], H: [3, 'pattern'], I: [3, 'widespread'],
  J: [4, 'isolated'], K: [4, 'pattern'], L: [4, 'widespread'],
});
// Only wording seen on real reports is mapped. Anything else is
// reported as unmapped, never guessed.
const LEVEL_WORDS = Object.freeze({ 'Minimal harm or potential for actual harm': 2 });
const SCOPE_WORDS = Object.freeze({ Few: 'isolated', Some: 'pattern' });

function tagNumber(value) {
  const digits = String(value ?? '').replace(/\D/g, '');
  return digits ? digits.padStart(4, '0') : '';
}

// Bind each citation in a report to its CMS deficiency row on
// CCN + survey date + tag, and check the report against the row.
// Every check is labeled; nothing is hidden or dropped.
export function bindForm2567Citations(parsed, rows) {
  const ccn = parsed.header?.ccn;
  const date = parsed.header?.survey_date;
  const candidates = rows.filter((r) => String(r.ccn) === String(ccn) && r.survey_date === date);
  const used = new Set();
  const bound = parsed.citations.map((citation) => {
    const row = candidates.find((r) => tagNumber(r.tag) === citation.tag_number);
    if (!row) return { tag: citation.tag, row: null, checks: [{ check: 'row_found', pass: false }] };
    used.add(row);
    const grade = String(row.scope_severity ?? '').toUpperCase();
    const [level, scope] = GRADE[grade] ?? [null, null];
    const levelWords = LEVEL_WORDS[citation.level_of_harm] ?? null;
    const scopeWords = SCOPE_WORDS[citation.residents_affected] ?? null;
    return {
      tag: citation.tag,
      row: { ccn: row.ccn, survey_date: row.survey_date, tag: row.tag, scope_severity: grade },
      checks: [
        { check: 'row_found', pass: true },
        levelWords === null
          ? { check: 'level_of_harm_matches_grade', pass: null, note: `report wording not mapped: ${citation.level_of_harm}` }
          : { check: 'level_of_harm_matches_grade', pass: levelWords === level, report: citation.level_of_harm, grade },
        scopeWords === null
          ? { check: 'residents_affected_matches_grade', pass: null, note: `report wording not mapped: ${citation.residents_affected}` }
          : { check: 'residents_affected_matches_grade', pass: scopeWords === scope, report: citation.residents_affected, grade },
      ],
    };
  });
  const rowsWithoutText = candidates.filter((r) => !used.has(r)).map((r) => ({ ccn: r.ccn, survey_date: r.survey_date, tag: r.tag, scope_severity: r.scope_severity }));
  return { ccn, survey_date: date, bound, rows_without_text: rowsWithoutText };
}

export async function readForm2567Text(bytes) {
  const pages = await extractForm2567Pages(bytes);
  return { extractor: FORM_2567_TEXT_EXTRACTOR, page_count: pages.length, ...parseForm2567Pages(pages) };
}
