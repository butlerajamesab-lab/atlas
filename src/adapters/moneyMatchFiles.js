// Money lanes from the Atlas money-and-influence files (FEC Schedule A,
// WA PDC contributions). Each file row is one source record plus the
// CMS side of a name match. This adapter splits them: the event record
// keeps only what the source filed (date, amount, recipient, place,
// the source's own record id), and the name match stays in the
// reference tables money_name_match_* (label shared_detail_not_identity).
// So a lane count can never carry a CMS owner by name, and a CMS owner
// can reach the money only through the labeled match table.
//
// No individual's name is read or written here: the filed rows hold
// organization contributors only.

const text = (v) => (v === null || v === undefined ? '' : String(v).trim());
const amount = (v) => {
  const t = text(v);
  if (!t) return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : null;
};

// "IRVINE CA" -> "CA"; "Federal Way, WA" -> "WA"; anything else -> ''.
export function stateFromCityState(value) {
  const m = /(?:^|[\s,])([A-Z]{2})$/.exec(text(value));
  return m ? m[1] : '';
}

// "NAIOP-PAC (C00233304)" -> "C00233304"
export function committeeIdFromRecipient(value) {
  const m = /\((C\d{8})\)\s*$/.exec(text(value));
  return m ? m[1] : '';
}

// The v3 variant rows write the report line as "line 11AI: <label>" in
// recipient_office_or_type instead of fec_line / fec_line_label.
export function fecLine(row) {
  if (text(row.fec_line)) return { code: text(row.fec_line), label: text(row.fec_line_label) };
  const m = /^line\s+([0-9A-Z]+):\s*(.*)$/i.exec(text(row.recipient_office_or_type));
  return m ? { code: m[1].toUpperCase(), label: m[2].trim() } : { code: '', label: '' };
}

export function fecRecordFromMatchRow(row, { offset, sourceSha256 }) {
  const line = fecLine(row);
  return {
    stream_id: 'fec_schedule_a_receipts_wa_stack_names',
    offset,
    signal_type: 'fec_schedule_a_receipt',
    payload: {
      record_id: text(row.record_id),
      record_url: text(row.record_url),
      event_date: text(row.event_date),
      amount: amount(row.amount),
      recipient: text(row.recipient),
      committee_id: committeeIdFromRecipient(row.recipient),
      fec_line: line.code,
      fec_line_label: line.label,
      report: text(row.report),
      entity_type: text(row.entity_type),
      contributor_state: stateFromCityState(row.contributor_city_state),
      source_file_sha256: sourceSha256,
    },
  };
}

export function pdcRecordFromMatchRow(row, { offset, sourceSha256 }) {
  return {
    stream_id: 'wa_pdc_contributions_wa_stack_names',
    offset,
    signal_type: 'wa_pdc_contribution',
    payload: {
      record_id: text(row.record_id),
      record_url: text(row.record_url),
      event_date: text(row.event_date),
      amount: amount(row.amount),
      recipient: text(row.recipient),
      recipient_office_or_type: text(row.recipient_office_or_type),
      party: text(row.party),
      jurisdiction: text(row.jurisdiction),
      cash_or_in_kind: text(row.cash_or_in_kind),
      contributor_state: stateFromCityState(row.contributor_city_state),
      source_file_sha256: sourceSha256,
    },
  };
}

// rows: the parsed v2 FEC file and v3 PDC/variant file. Lobbying rows
// (annual totals, no event date) are not lane records.
export function moneyRecords({ fecRows = [], fecSha = '', pdcRows = [], pdcSha = '' }) {
  const records = [];
  fecRows.forEach((row, i) => records.push(fecRecordFromMatchRow(row, { offset: i, sourceSha256: fecSha })));
  pdcRows.forEach((row, i) => {
    if (row.dataset === 'contributions') records.push(pdcRecordFromMatchRow(row, { offset: i, sourceSha256: pdcSha }));
    else if (row.dataset === 'schedule_a') records.push(fecRecordFromMatchRow(row, { offset: 100000 + i, sourceSha256: pdcSha }));
  });
  return records;
}
