#!/usr/bin/env python3
"""Independent recount for HOSPITAL_DRUG_CITATIONS_KEY_v0.1 (pharmacy lane, hospital side, WA).

Written before the hospital builder, as step 7 of the pharmacy lane plan (Alexander's go, 2026-12-18 19:49 UTC).
Reads the WA rows of CMS's QCOR hospital CMS-2567 file as the mental health lane extracted them
(wa-hospital-2567-rows.jsonl, sha256 65ef35c3...), by column name from the file's own header row, and counts the
citations under the drug provisions fixed below. The hospital builder reads the full xlsx instead (its own reader),
so the key and the build reach the same rows by two different paths.

The drug provisions, fixed here from the regulation text (eCFR, title 42, as of 2026-12-07):
  42 CFR 482.23(c)            hospitals: preparation and administration of drugs
  42 CFR 482.25               hospitals: pharmaceutical services (condition and every standard)
  42 CFR 485.618(b)(1)        CAHs: drugs and biologicals commonly used in life-saving procedures
  42 CFR 485.635(a)(3)(iv)    CAHs: rules for the storage, handling, dispensation and administration of drugs
  42 CFR 485.635(a)(3)(v)     CAHs: procedures for reporting adverse drug reactions and errors in administration
  42 CFR 485.635(d)(3)        CAHs: all drugs, biologicals and IV medications administered by or under an RN, MD/DO or PA
CMS renumbered the CAH tags, so one provision can appear under an old and a new tag. Each tag below is in the
set only because its citations in this file quote that provision's text (checked in this recount).
Not in the set, counted as context: 42 CFR 485.618(b) at standard level (C0202, C0884), which covers emergency
equipment, supplies and medication together.
Usage: python3 -I hospital_drug_citations_recount_v1.py <wa-hospital-2567-rows.jsonl> <out.json>
"""
import json, re, sys, collections, hashlib

SRC, OUT = sys.argv[1:3]
SET = {
    '482.23(c)': ['A0405', 'A0406', 'A0407', 'A0408', 'A0409', 'A0410', 'A0412'],
    '482.25': ['A0489', 'A0490', 'A0491', 'A0492', 'A0493', 'A0494', 'A0500', 'A0501', 'A0502', 'A0503', 'A0505', 'A0506', 'A0508', 'A0509'],
    '485.618(b)(1)': ['C0203', 'C0886'],
    '485.635(a)(3)(iv)': ['C0276'],
    '485.635(a)(3)(v)': ['C0277'],
    '485.635(d)(3)': ['C0297', 'C1049'],
}
QUOTE = {  # opening words of the regulation text each provision's citations quote
    '482.23(c)': r'drugs?|biologicals|blood transfusions and intravenous medications|orders? for drugs|standing orders|verbal orders|medication',
    '482.25': r'pharmac|drug|biological|controlled|medication|adverse',
    '485.618(b)(1)': r'drugs and biologicals commonly used in life-saving',
    '485.635(a)(3)(iv)': r'rules for the storage, handling, dispensation,? and administration of drugs',
    '485.635(a)(3)(v)': r'procedures for reporting adverse drug reactions',
    '485.635(d)(3)': r'all drugs, biologicals,? and intravenous medications',
}
CONTEXT = ['C0202', 'C0884']
TAG2P = {t: p for p, ts in SET.items() for t in ts}

lines = open(SRC, encoding='utf-8').read().splitlines()
head = json.loads(lines[0])['header']
I = {h: i for i, h in enumerate(head)}
rows = [json.loads(l) for l in lines[1:]]
g = lambda r, c: (r[I[c]] or '') if I[c] < len(r) else ''


def quoted(r):
    t = g(r, 'Statement of Deficiency Text (Part 1)')
    m = re.search(r'CFR\(s\):[^\n]*\n+(.{0,400})', t, re.S)
    body = m.group(1) if m else t[:400]
    return re.sub(r'\s+', ' ', re.sub(r'^\s*(\[[^\]]*\]\s*)?(§\s*485\.635\(d\)\(3\)\s*)?', '', body)).lower()


sel = [r for r in rows if g(r, 'Deficiency Tag') in TAG2P]
text = lambda r: ''.join(g(r, f'Statement of Deficiency Text (Part {k})') for k in range(1, 5))
HON = re.compile(r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]+')  # the nursing-home release's name screen, unchanged
order = sorted(sel, key=lambda r: (g(r, 'Survey Date'), g(r, 'CCN'), g(r, 'Survey Event ID'), g(r, 'Deficiency Tag')))
spot = [order[0], next(r for r in order if g(r, 'CCN').startswith('504')), order[-1]]  # earliest, first psychiatric, latest
mismatch = [(g(r, 'CCN'), g(r, 'Survey Date'), g(r, 'Deficiency Tag')) for r in sel
            if not re.search(QUOTE[TAG2P[g(r, 'Deficiency Tag')]], quoted(r)[:220])]
keys = collections.Counter((g(r, 'CCN'), g(r, 'Survey Event ID'), g(r, 'Deficiency Tag')) for r in sel)
out = {
    'wa_rows_in_file': len(rows),
    'citations': len(sel),
    'distinct_ccn_event_tag': len(keys),
    'duplicate_ccn_event_tag': sum(1 for v in keys.values() if v > 1),
    'hospitals': len({g(r, 'CCN') for r in sel}),
    'survey_events': len({(g(r, 'CCN'), g(r, 'Survey Event ID')) for r in sel}),
    'first_and_last_survey_date': [min(g(r, 'Survey Date') for r in sel), max(g(r, 'Survey Date') for r in sel)],
    'by_provision': {p: sum(1 for r in sel if TAG2P[g(r, 'Deficiency Tag')] == p) for p in SET},
    'by_tag': dict(sorted(collections.Counter(g(r, 'Deficiency Tag') for r in sel).items())),
    'by_tag_type': dict(sorted(collections.Counter(g(r, 'Deficiency Tag Type') for r in sel).items())),
    'by_subtype': dict(sorted(collections.Counter(g(r, 'Hospital Subtype') for r in sel).items())),
    'by_year': dict(sorted(collections.Counter(g(r, 'Survey Date')[:4] for r in sel).items())),
    'by_survey_type': dict(sorted(collections.Counter(g(r, 'Survey Type') for r in sel).items())),
    'psychiatric_ccns_504': {'citations': sum(1 for r in sel if g(r, 'CCN').startswith('504')),
                             'hospitals': len({g(r, 'CCN') for r in sel if g(r, 'CCN').startswith('504')})},
    'quote_check_mismatches': mismatch,
    'context_not_in_set': {t: sum(1 for r in rows if g(r, 'Deficiency Tag') == t) for t in CONTEXT},
    'text_chars_parts_1_to_4': sum(len(text(r)) for r in sel),
    'rows_by_parts_with_text': dict(sorted(collections.Counter(str(sum(1 for k in range(1, 5) if g(r, f'Statement of Deficiency Text (Part {k})').strip())) for r in sel).items())),
    'name_screen_rows': sorted([g(r, 'CCN'), g(r, 'Survey Event ID'), g(r, 'Deficiency Tag')] for r in sel if HON.search(text(r))),
    'by_ccn': dict(sorted(collections.Counter(g(r, 'CCN') for r in sel).items())),
    'spot_rows_text_sha256': {f"{g(r, 'CCN')}|{g(r, 'Survey Event ID')}|{g(r, 'Deficiency Tag')}": hashlib.sha256(text(r).encode('utf-8')).hexdigest()
                              for r in spot},
    'rows_with_empty_text': sum(1 for r in sel if not ''.join(g(r, f'Statement of Deficiency Text (Part {k})') for k in range(1, 5)).strip()),
}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))
