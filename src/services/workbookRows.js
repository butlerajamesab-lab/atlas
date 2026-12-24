/**
 * Reads the first sheet of an .xlsx workbook as rows of text, with Node's own
 * unzip. Only what Atlas needs: no styles, no formulas, no other sheets.
 */
import { inflateRawSync } from 'node:zlib';

const MAX_PART_BYTES = 50 * 1024 * 1024;

// Node 18 has no zlib.crc32.
const CRC_TABLE = Uint32Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c;
});
export function crc32(bytes) {
  let crc = 0xffffffff;
  for (const byte of bytes) crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function unpack(method, packed) {
  if (method === 0) return packed;
  if (method === 8) return inflateRawSync(packed, { maxOutputLength: MAX_PART_BYTES });
  throw new Error('workbook_zip_method_unknown');
}

function readPart(bytes, wanted) {
  let end = bytes.length - 22;
  while (end >= 0 && bytes.readUInt32LE(end) !== 0x06054b50) end -= 1;
  if (end < 0) throw new Error('workbook_not_a_complete_zip');
  const parts = bytes.readUInt16LE(end + 10);
  let at = bytes.readUInt32LE(end + 16);
  for (let i = 0; i < parts; i += 1) {
    if (bytes.readUInt32LE(at) !== 0x02014b50) throw new Error('workbook_zip_directory_broken');
    const method = bytes.readUInt16LE(at + 10);
    const size = bytes.readUInt32LE(at + 20);
    const nameLength = bytes.readUInt16LE(at + 28);
    const name = bytes.toString('utf8', at + 46, at + 46 + nameLength);
    if (name === wanted) {
      const local = bytes.readUInt32LE(at + 42);
      const start = local + 30 + bytes.readUInt16LE(local + 26) + bytes.readUInt16LE(local + 28);
      const part = unpack(method, bytes.subarray(start, start + size));
      // The zip's own checksum and size: a damaged part can still unpack.
      if (part.length !== bytes.readUInt32LE(at + 24) || crc32(part) !== bytes.readUInt32LE(at + 16)) throw new Error('workbook_zip_part_damaged');
      return part.toString('utf8');
    }
    at += 46 + nameLength + bytes.readUInt16LE(at + 30) + bytes.readUInt16LE(at + 32);
  }
  return null;
}

const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };
const plain = (xml) => xml
  .replace(/&#x([0-9a-f]+);/gi, (_, code) => String.fromCodePoint(parseInt(code, 16)))
  .replace(/&#(\d+);/g, (_, code) => String.fromCodePoint(Number(code)))
  .replace(/&(amp|lt|gt|quot|apos);/g, (_, name) => ENTITIES[name]);
const textOf = (xml) => plain([...xml.matchAll(/<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g)].map((match) => match[1]).join(''));

/** Returns one array of cell text per row. A cell with no value is ''. */
export function readWorkbookRows(bytes) {
  const sheet = readPart(bytes, 'xl/worksheets/sheet1.xml');
  if (sheet === null) throw new Error('workbook_has_no_first_sheet');
  const shared = [...(readPart(bytes, 'xl/sharedStrings.xml') ?? '').matchAll(/<si>([\s\S]*?)<\/si>/g)]
    .map((match) => textOf(match[1]));
  return [...sheet.matchAll(/<row(?:\s[^>]*?)?(?:\/>|>([\s\S]*?)<\/row>)/g)].map(([, row = '']) => {
    const cells = [];
    for (const [, attributes, body = ''] of row.matchAll(/<c(\s[^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)) {
      const letters = /\sr="([A-Z]+)\d+"/.exec(attributes)?.[1] ?? '';
      const column = [...letters].reduce((sum, letter) => sum * 26 + letter.charCodeAt(0) - 64, 0) - 1;
      const value = /<v>([\s\S]*?)<\/v>/.exec(body)?.[1];
      const type = /\st="(\w+)"/.exec(attributes)?.[1];
      if (column < 0) throw new Error('workbook_cell_without_a_column');
      if (type === 's') cells[column] = shared[Number(value)] ?? '';
      else if (type === 'inlineStr') cells[column] = textOf(body);
      else cells[column] = value === undefined ? '' : plain(value);
    }
    return Array.from(cells, (cell) => cell ?? '');
  });
}
