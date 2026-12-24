/**
 * What a pull stores when its source doesn't answer.
 *
 * A blank stays blank: missing, empty and spaces-only values become null,
 * never 0, false or an invented label such as "Unknown". A real 0 stays 0.
 *
 * The names of the fields a source left blank travel with the record as
 * `not_stated_by_source`. Ingest keeps that list in
 * payload.provenance_tracking, which is not part of a record's identity, so
 * adding a name to the list never stores a record a second time.
 */

export function isBlank(value) {
  return value === undefined || value === null || (typeof value === 'string' && value.trim() === '');
}

// The first value the source stated, exactly as printed, or null.
export function stated(...values) {
  const value = values.find((candidate) => !isBlank(candidate));
  return value === undefined ? null : value;
}

// The first number the source stated, or null. Text that isn't a number is
// not a stated number.
export function statedNumber(...values) {
  const value = stated(...values);
  if (value === null) return null;
  const parsed = typeof value === 'number' ? value : parseFloat(value);
  return Number.isFinite(parsed) ? parsed : null;
}

// Names of the fields left blank, in the order given.
export function notStated(fields) {
  return Object.keys(fields).filter((name) => isBlank(fields[name]));
}
