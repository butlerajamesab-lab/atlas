// National place registry for the foundation gate.
//
// Places are two-letter USPS codes: the 50 states, the District of
// Columbia and the five inhabited territories. The list is the same
// one Luminari's jurisdiction substrate carries
// (luminari shared/jurisdiction-substrate.ts: US_STATES,
// DISTRICT_OF_COLUMBIA, US_TERRITORIES), which follows USPS
// Publication 28, Appendix B.
//
// Anything else a source writes in a state field (military mail codes
// AA/AE/AP, the freely associated states FM/MH/PW, blanks, typos) is
// not guessed into a place. The gate holds it with a reason.

export const PLACE_REGISTRY = Object.freeze({
  registry_id: 'atlas.places.usps_states_dc_territories',
  registry_version: '1.0.0',
  basis: 'USPS Publication 28 Appendix B; same list as luminari shared/jurisdiction-substrate.ts',
  places: Object.freeze({
    AL: 'Alabama', AK: 'Alaska', AZ: 'Arizona', AR: 'Arkansas', CA: 'California',
    CO: 'Colorado', CT: 'Connecticut', DE: 'Delaware', FL: 'Florida', GA: 'Georgia',
    HI: 'Hawaii', ID: 'Idaho', IL: 'Illinois', IN: 'Indiana', IA: 'Iowa',
    KS: 'Kansas', KY: 'Kentucky', LA: 'Louisiana', ME: 'Maine', MD: 'Maryland',
    MA: 'Massachusetts', MI: 'Michigan', MN: 'Minnesota', MS: 'Mississippi', MO: 'Missouri',
    MT: 'Montana', NE: 'Nebraska', NV: 'Nevada', NH: 'New Hampshire', NJ: 'New Jersey',
    NM: 'New Mexico', NY: 'New York', NC: 'North Carolina', ND: 'North Dakota', OH: 'Ohio',
    OK: 'Oklahoma', OR: 'Oregon', PA: 'Pennsylvania', RI: 'Rhode Island', SC: 'South Carolina',
    SD: 'South Dakota', TN: 'Tennessee', TX: 'Texas', UT: 'Utah', VT: 'Vermont',
    VA: 'Virginia', WA: 'Washington', WV: 'West Virginia', WI: 'Wisconsin', WY: 'Wyoming',
    DC: 'District of Columbia',
    PR: 'Puerto Rico', GU: 'Guam', VI: 'U.S. Virgin Islands', AS: 'American Samoa',
    MP: 'Northern Mariana Islands',
  }),
});

// Atlas streams write the same state three ways: "WA", "us_state_wa",
// "us_state_WA". All three name the same place; this is the only
// rewriting the gate does, and it is exact (no fuzzy matching).
export function normalizePlace(value) {
  if (value === null || value === undefined) return { place: null, reason: 'no_place' };
  const text = String(value).trim();
  if (!text) return { place: null, reason: 'no_place' };
  const match = /^(?:us_state_)?([A-Za-z]{2})$/.exec(text);
  if (!match) return { place: null, reason: 'place_not_in_registry', as_written: text };
  const code = match[1].toUpperCase();
  if (!Object.prototype.hasOwnProperty.call(PLACE_REGISTRY.places, code)) {
    return { place: null, reason: 'place_not_in_registry', as_written: text };
  }
  return { place: code, reason: null };
}
