"""HUD's last three multifamily inspections per property (housing builder 0.12.0; key export.key.us-housing-inspection-history-2026-12 v0.2, committed before this file).

Alexander, 2026-12-23 07:00 UTC, chose "Build it for every state" on the card "Add each property's last three HUD inspection scores to every state's housing packet?"
The layer is on only when the inputs manifest holds both editions of HUD's file dated December 1, 2026; without them a bundle is built exactly as before.

HUD publishes the file as an Excel and as a PDF of the same day, and each lists properties the other lacks. Both are read here, and a property is joined by HUD's own property ID only.
 - A property in either edition gets one record naming the edition. Where the two print different inspections, each edition's row is a record and the property is in no count.
 - Inspections are put in order by the date HUD prints. An inspection without a score is carried with the score left blank: never 0.
 - Two scores are successive only when no inspection without a score is listed between them. Where one is, the pair is "not known".
 - A letter or asterisk is HUD's own (77 FR 47708). A score with no letter does not say whether hazards were found.
The April 8, 2026 file, its counts (T07 to T13) and its findings are not touched. Its counts and these are never added.
"""
import collections, datetime, hashlib, os, re, subprocess

from bundle_core import BuildError, norm

KEY_ID = 'export.key.us-housing-inspection-history-2026-12 v0.2'
XLS, PDF, FR = 'MF-Inspection-Report.xls', 'MF-Inspection-Report.pdf', 'law/FR-2012-08-09_77FR47708.pdf'
STREAM = 'hud_mf_inspection_history'
REL = 'HUD multifamily physical inspection scores, file dated December 1, 2026 (up to three inspections per property)'
P_ = 'export.housing.'
TWO, LOW, LTH = (P_ + x for x in ('two_successive_scores_under_60', 'latest_december_score_30_or_less', 'life_threatening_letter_on_two_or_more_inspections'))
UNIT = 'properties (HUD property_id)'
BOTH, XONLY, PONLY, XDIFF, PDIFF = ('Excel and PDF editions', 'Excel edition only', 'PDF edition only', 'Excel edition (the PDF edition prints other inspections)',
                                    'PDF edition (the Excel edition prints other inspections)')
STATES = {'ALABAMA': 'AL', 'ALASKA': 'AK', 'ARIZONA': 'AZ', 'ARKANSAS': 'AR', 'CALIFORNIA': 'CA', 'COLORADO': 'CO', 'CONNECTICUT': 'CT', 'DELAWARE': 'DE', 'DISTRICT OF COLUMBIA': 'DC',
          'FLORIDA': 'FL', 'GEORGIA': 'GA', 'GUAM': 'GU', 'HAWAII': 'HI', 'IDAHO': 'ID', 'ILLINOIS': 'IL', 'INDIANA': 'IN', 'IOWA': 'IA', 'KANSAS': 'KS', 'KENTUCKY': 'KY',
          'LOUISIANA': 'LA', 'MAINE': 'ME', 'MARYLAND': 'MD', 'MASSACHUSETTS': 'MA', 'MICHIGAN': 'MI', 'MINNESOTA': 'MN', 'MISSISSIPPI': 'MS', 'MISSOURI': 'MO', 'MONTANA': 'MT',
          'NEBRASKA': 'NE', 'NEVADA': 'NV', 'NEW HAMPSHIRE': 'NH', 'NEW JERSEY': 'NJ', 'NEW MEXICO': 'NM', 'NEW YORK': 'NY', 'NORTH CAROLINA': 'NC', 'NORTH DAKOTA': 'ND',
          'N MARIANAS': 'MP', 'N MARIANAS ISLANDS': 'MP', 'NORTHERN MARIANAS ISLANDS': 'MP', 'MARIANAS ISLANDS': 'MP', 'OHIO': 'OH', 'OKLAHOMA': 'OK', 'OREGON': 'OR', 'PENNSYLVANIA': 'PA', 'PUERTO RICO': 'PR',
          'RHODE ISLAND': 'RI', 'SOUTH CAROLINA': 'SC', 'SOUTH DAKOTA': 'SD', 'TENNESSEE': 'TN', 'TEXAS': 'TX', 'UTAH': 'UT', 'VERMONT': 'VT', 'VIRGIN ISLANDS': 'VI', 'VIRGINIA': 'VA',
          'WASHINGTON': 'WA', 'WEST VIRGINIA': 'WV', 'WISCONSIN': 'WI', 'WYOMING': 'WY'}
PRINTED = re.compile(r'\d{1,3}[abc]?\*?')
_squash = lambda v: re.sub(r'\s+', ' ', str(v)).strip()
points = lambda s: int(re.match(r'\d+', s)[0])
lettered = lambda s: bool(re.search('[abc]', s))


def on(M):
    held = [f in M for f in (XLS, PDF, FR)]
    if any(held) and not all(held):
        raise BuildError("HUD's December 1, 2026 inspection file needs its Excel edition, its PDF edition and the notice that explains the letters: one is missing from the inputs")
    return all(held)


DOCS = [('histx', XLS, 'hud_release_file', 'hud'), ('histp', PDF, 'hud_release_file', 'hud'), ('fr47708', FR, 'federal_register_notice_pdf', 'govinfo')]
HELD = ["HUD's multifamily inspection file dated December 1, 2026, Excel and PDF editions: up to three inspections per property, with HUD's published score and its letters as printed"]


def wording(w):
    """The files of this layer were read on 2026-12-23, so the report says when the reading ended."""
    line = w.get('read_line', 'all read 2026-12-20')
    if '2026-12-23' in line:
        return w
    if line == 'all read 2026-12-20':
        return {**w, 'read_line': 'read 2026-12-20 to 2026-12-23'}
    m = re.fullmatch(r'(read 2026-12-\d\d to )2026-12-2[12]', line)
    if not m:
        raise BuildError('the line on when files were read has a wording this layer does not know: ' + line)
    return {**w, 'read_line': m[1] + '2026-12-23'}


# ── reading the two editions ─────────────────────────────────────────────
def _day(v):
    if v in ('', None):
        return ''
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.strftime('%Y-%m-%d')
    if isinstance(v, (int, float)):
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v))).isoformat()
    raise BuildError(f'a release date of a kind not seen before: {type(v).__name__}')


def _order(rows):
    """Newest first by HUD's printed date; a row without a date comes last."""
    return sorted(rows, key=lambda x: x[1], reverse=True)


def read_excel(path):
    from python_calamine import CalamineWorkbook
    rows = CalamineWorkbook.from_path(path).get_sheet_by_index(0).to_python()
    col = {_squash(h): i for i, h in enumerate(rows[0])}
    out = {}
    for r in rows[1:]:
        g = lambda name: r[col[name]]
        whole = lambda v: str(int(v)) if isinstance(v, float) else _squash(v)
        pid, got = whole(g('REMS Property Id')), []
        for n in (1, 2, 3):
            iid, pts, day = whole(g(f'Inspection Id {n}')), whole(g(f'Inspection Score{n}')), _day(g(f'Release Date {n}'))
            if pts and not PRINTED.fullmatch(pts):
                raise BuildError(f'property {pid}: a printed score of a form not seen before')
            if iid or pts or day:
                got.append((pts, day, iid))
        if pid in out:
            raise BuildError(f'property {pid} is on two rows of the Excel edition')
        out[pid] = {'st': _squash(g('state_code')), 'name': _squash(g('Property Name')), 'city': _squash(g('City')), 'rows': _order(got),
                    'flags': {'has_active_financing_ind': _squash(g('has_active_financing_ind')), 'has_active_assistance_ind': _squash(g('has_active_assistance_ind'))}}
    return out


def read_pdf(path):
    """The PDF's text, cut at each property ID. A block runs: 'City' + name, then score and date pairs, then the city and the column heads; a state heading, if one
    follows, stands at the end of the block of the property before it."""
    text = subprocess.run(['pdftotext', '-raw', path, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    parts = re.split(r'(?m)^(80\d{7})\b', text)
    state, out = None, {}

    def heading(tail):
        for size in (3, 2, 1):   # a heading can be broken over lines ("N / MARIANAS", "Puerto / Rico")
            for i in range(len(tail) - size + 1):
                if ' '.join(tail[i:i + size]).upper() in STATES:
                    return STATES[' '.join(tail[i:i + size]).upper()]
        return None

    state = heading([_squash(l) for l in parts[0].splitlines()])
    for pid, block in zip(parts[1::2], parts[2::2]):
        ls = [_squash(l) for l in block.splitlines()]
        end = next((i for i, l in enumerate(ls) if 'REMS Prop Inspection' in l), len(ls))
        body = ' '.join(ls[:end]).split('state_name_text')[0].strip()
        got = [(m[1] or '', datetime.datetime.strptime(m[2], '%m/%d/%Y').strftime('%Y-%m-%d'), '')
               for m in re.finditer(r'(?:(?<!\S)(\d{1,3}[abc]?\*?) )?(?<!\S)(\d{1,2}/\d{1,2}/\d{4})(?!\S)', body)]
        first = re.search(r'(?:(?<!\S)\d{1,3}[abc]?\*? )?(?<!\S)\d{1,2}/\d{1,2}/\d{4}', body)
        if pid in out:
            raise BuildError(f'property {pid} is printed twice in the PDF edition')
        city = ls[end].split(' Property Name')[0] if end < len(ls) and ' Property Name' in ls[end] else ''
        out[pid] = {'st': state, 'name': re.sub(r'^City ', '', body[:first.start()] if first else body).strip(), 'city': city, 'rows': _order(got), 'flags': {}}
        state = heading(ls[end + 1:]) or state
    return out


scored = lambda rows: [x for x in rows if x[0] and x[1]]
pair = lambda rows: [(x[1], x[0]) for x in scored(rows)]


class Layer:
    def __init__(self, ST, STNAME):
        self.ST, self.STNAME = ST, STNAME

    # records -------------------------------------------------------------
    def load(self, b, sec8, april):
        """sec8: every property ID on HUD's Section 8 property file; april: this state's rows of the April file {property_id: (score, date)}."""
        X, F = read_excel(b.doc_paths['histx']), read_pdf(b.doc_paths['histp'])
        self.b, self.sec8, self.april, self.anywhere = b, sec8, april, set(X) | set(F)
        ids = sorted({p for p in X if X[p]['st'] == self.ST} | {p for p in F if p not in X and F[p]['st'] == self.ST}, key=int)
        self.rec, self.rows, self.differ, self.where, self.name, self.city = {}, {}, [], collections.Counter(), {}, {}
        for p in ids:
            x, f = X.get(p), F.get(p)
            if x and f and pair(x['rows']) != pair(f['rows']):
                self.differ.append(p)
                self.rec[p] = [self._put(p, x, XDIFF, 'histx'), self._put(p, f, PDIFF, 'histp', like=x)]
            else:
                w = BOTH if x and f else XONLY if x else PONLY
                self.where[w] += 1
                self.rec[p], self.rows[p] = [self._put(p, x or f, w, 'histx' if x else 'histp')], (x or f)['rows']
            self.name[p], self.city[p] = (x or f)['name'], (x or f)['city']
        self.ids = ids
        b.columns_kept[STREAM] = (
            f"one record per property HUD's file of December 1, 2026 lists in {self.STNAME} (two where its Excel and PDF editions print different inspections): property ID, name, city, the "
            "edition, HUD's financing and assistance flags (Excel edition only), and up to three inspections with HUD's inspection ID (Excel edition only), the score as HUD prints it with its "
            "letter and asterisk, and HUD's Release Date. The inspections are put newest first by that date. A blank score is a listed inspection without one, never a 0. It is HUD's published "
            "score: never used to order, rank or color properties.")

    def _put(self, p, e, where, doc, like=None):
        f = {'property_id': p, 'PROPERTY_NAME': (like or e)['name'], 'CITY': (like or e)['city'], 'listed_in': where, **e['flags'],
             'inspections': [{'INSPECTION_ID': i, 'HUD_PUBLISHED_POINTS': s, 'RELEASE_DATE': d} for s, d, i in e['rows']]}
        return self.b.record(STREAM, REL, 'hud_property:' + p, 'hud_property_id', f['PROPERTY_NAME'], f, doc)

    # counts --------------------------------------------------------------
    def count(self):
        S = {p: scored(r) for p, r in self.rows.items()}
        self.S = S
        self.two, self.open = [], []
        for p in sorted(S, key=int):
            s = S[p]
            if len(s) < 2 or points(s[0][0]) >= 60 or points(s[1][0]) >= 60:
                continue
            between = [x for x in self.rows[p] if not x[0] and (not x[1] or s[1][1] <= x[1] <= s[0][1])] + [x for x in self.rows[p] if x[0] and not x[1]]
            (self.open if between else self.two).append(p)
        self.low = [p for p in sorted(S, key=int) if S[p] and points(S[p][0][0]) <= 30]
        self.u60 = [p for p in sorted(S, key=int) if S[p] and points(S[p][0][0]) < 60]
        self.unscored_newest = [p for p in S if S[p] and any(x[1] > S[p][0][1] for x in self.rows[p] if not x[0] and x[1])]
        self.c1 = [p for p in sorted(S, key=int) if sum('c' in x[0] for x in S[p]) >= 1]
        self.c2 = [p for p in self.c1 if sum('c' in x[0] for x in S[p]) >= 2]
        self.star = [p for p in S if any('*' in x[0] for x in S[p])]
        self.plain = [p for p in S if S[p] and not any(lettered(x[0]) for x in S[p])]

    def law(self, LQ, GQ, R_):
        t = norm(subprocess.run(['pdftotext', self.b.doc_paths['fr47708'], '-'], capture_output=True, check=True).stdout.decode('utf-8'))
        LQ['77 FR 47708'] = self.b.law_row('77 FR 47708', 'fr47708', 'the scoring section, on letters added to a score',
                                           'To record a health or safety problem, a letter is added to the project score (a, b, or c) and to note that one or more smoke detectors is inoperable or missing '
                                           'an asterisk (*) is added to the project score. The project score for properties with LT deficiencies will have a ‘‘c’’ whether or not there also are NLT deficiencies.',
                                           t, 'notice dated August 9, 2012, read 2026-12-23', R_)
        GQ['fr_lt'] = self.b.quote('fr47708', 'the notes under the item weight tables', 'NLT is non-life threatening H&S and LT (life threatening) is exigent/fire safety (calling for immediate attention or remedy).',
                                   'law_text', t, R_)

    def totals(self, total):
        self.count()
        S, n8 = self.S, lambda ps: len(set(ps) & self.sec8)
        docs, ST, D = ['histx', 'histp'], self.ST, "HUD's file dated December 1, 2026"
        unscored = sum(1 for p in self.rows for x in self.rows[p] if not (x[0] and x[1]))
        kinds = collections.Counter('both with letters' if lettered(S[p][0][0]) and lettered(S[p][1][0]) else 'one of each' if lettered(S[p][0][0]) or lettered(S[p][1][0]) else 'neither with letters'
                                    for p in self.two)
        total('T101', f'{ST} multifamily properties on {D}, in its Excel or its PDF edition', len(self.ids), UNIT,
              "the state is the Excel edition's state code, or the PDF edition's own state heading for a property only the PDF lists; joined by HUD property ID only. A property whose two editions print "
              'different inspections is shown with both and is in no other count', docs + ['mfprops'],
              split={'in_both_and_equal': self.where[BOTH], 'excel_only': self.where[XONLY], 'pdf_only': self.where[PONLY], 'editions_differ': self.differ or 0, 'on_section_8_file': n8(self.ids),
                     'inspections_counted': sum(map(len, S.values())), 'entries_without_points_or_date': unscored})
        total('T102', f'{ST} properties on {D}, leaving out those whose editions differ; with two or more scores; with three', [len(S), sum(len(v) > 1 for v in S.values()), sum(len(v) > 2 for v in S.values())],
              [UNIT, UNIT, UNIT], 'an inspection counts when HUD prints both its score and its date', docs)
        total('T103', f"{ST} properties whose two latest scores on {D} are both under 60 (24 CFR 5.711(i): may be referred)", len(self.two), UNIT,
              "HUD's published score, the two newest inspections by HUD's Release Date. Where an inspection without a score is listed between them the pair is not known, and is not counted. Whether HUD "
              'referred any of them is not in the file', docs + ['mfprops'], property_ids=self.two,
              split={'on_section_8_file': n8(self.two), 'not_known_inspection_without_points_between': self.open or 0, 'letters': dict(sorted(kinds.items())) or 0,
                     'year_of_latest': '; '.join(f'{y}: {c}' for y, c in sorted(collections.Counter(S[p][0][1][:4] for p in self.two).items())) or 0})
        total('T104', f"{ST} properties whose latest score on {D} is under 60; 30 or less (24 CFR 5.711(i): shall be referred)", [len(self.u60), len(self.low)], [UNIT, UNIT],
              "HUD's published score at the newest inspection that has a score and a date; the date can be many years old", docs + ['mfprops'], property_ids=self.low,
              split={'at_or_below_30_on_section_8_file': n8(self.low), 'newest_listed_inspection_has_no_points': len(self.unscored_newest)})
        total('T105', f"{ST} properties on {D} with HUD's letter c, at least one life-threatening deficiency, on one or more of their listed scores; on two or more", [len(self.c1), len(self.c2)], [UNIT, UNIT],
              'the letter and asterisk HUD adds to a score (77 FR 47708). A score with no letter does not say whether hazards were found, so these are the known ones only', docs + ['fr47708'],
              split={'smoke_detector_mark_at_least_once': len(self.star), 'no_letter_on_any_inspection': len(self.plain)})
        ap, new = self.april, {}
        for p in ap:
            if S.get(p) and S[p][0][1] > ap[p][1]:
                new[p] = points(S[p][0][0])
        same = sorted((p for p in ap if any(d == ap[p][1] and points(s) != ap[p][0] for s, d, _ in S.get(p, []))), key=int)
        self.april_low = {p: (f'{S[p][0][0]} on {S[p][0][1]}' if S.get(p) else 'editions differ' if p in self.differ else 'listed under another state' if p in self.anywhere else 'not listed in December') for p in sorted(ap, key=int) if ap[p][0] <= 30}
        total('T106', f"{ST} properties on HUD's file dated 04/08/2026, against {D}: all; not listed in December; with a newer inspection listed", [len(ap), sum(p not in self.anywhere for p in ap), len(new)],
              [UNIT, UNIT, UNIT], 'the same HUD property ID in both files, whichever state the December file puts it in for the second count; the counts of the two files stand side by side and are never added', ['mfinsp'] + docs,
              split={'was_60_or_more_now_under_60': sum(ap[p][0] >= 60 and v < 60 for p, v in new.items()), 'was_under_60_now_60_or_more': sum(ap[p][0] < 60 and v >= 60 for p, v in new.items()),
                     'same_date_other_points': same or 0, 'at_30_or_less_in_april_and_latest_in_december': self.april_low or 0})
        self.newer = new

    # findings ------------------------------------------------------------
    def line(self, p, k=2):
        s = self.S[p][:k]
        return f"{p} {self.name[p]}, " + ' and '.join(f"{x[0]} on {x[1]}" for x in s)

    def findings(self, F, LQ, con_rows):
        """con_rows: {property_id: record ids of its Section 8 contracts}."""
        b, st = self.b, self.STNAME
        rows = lambda ps, con: [r for p in ps for r in self.rec[p]] + ([r for p in ps for r in con_rows.get(p, [])] if con else [])
        many = lambda k: 'property' if k == 1 else 'properties'
        ref = lambda k: f"Whether HUD referred {'it' if k == 1 else 'any of them'} to its Departmental Enforcement Center is not in the file"
        old = "The scores are the ones HUD's file of December 1, 2026 lists; each carries its date, and some are many years old"
        if self.two:
            k = len(self.two)
            F['h1'] = b.finding(TWO, '1', 'found', ['documented_anomaly'], ['law', 'record'],
                                f"{k} {st} {many(k)} {'has' if k == 1 else 'have'} HUD's published score under 60 on both of {'its' if k == 1 else 'their'} two latest inspections in HUD's file dated December 1, 2026 ("
                                + '; '.join(self.line(p) for p in self.two) + "). HUD's rule says a property with two successive scores under 60 may be referred to its Departmental Enforcement Center (24 CFR 5.711(i)). "
                                f"Whether HUD referred {'it' if k == 1 else 'any of them'} is not in the file.",
                                [LQ['24 CFR 5.711(i)']], rows(self.two, True), k, UNIT,
                                [ref(k), 'The rule says may, so a property here that was not referred breaks no rule', old,
                                 'The two scores can come from two inspection standards: a letter marks the older one (UPCS), no letter the newer one (NSPIRE)'])
        if self.low:
            k = len(self.low)
            F['h2'] = b.finding(LOW, '1', 'found', ['documented_anomaly'], ['law', 'record'],
                                f"{k} {st} {many(k)} {'has' if k == 1 else 'have'} a latest HUD published score of 30 or less in HUD's file dated December 1, 2026 (" + '; '.join(self.line(p, 1) for p in self.low)
                                + f"). HUD's rule says such a property shall be automatically referred to its Departmental Enforcement Center (24 CFR 5.711(i)). Whether HUD referred {'it' if k == 1 else 'any of them'} is not in the file.",
                                [LQ['24 CFR 5.711(i)'], LQ['24 CFR 5.711(i)(3)']], rows(self.low, True), k, UNIT,
                                [ref(k), "24 CFR 5.711(i)(3) keeps HUD's program offices on routine business during the evaluation, so a contract that goes on is record, not a finding of breach", old])
        if self.c2:
            k = len(self.c2)
            F['h3'] = b.finding(LTH, '1', 'found', ['documented_anomaly'], ['law', 'record'],
                                f"{k} {st} {many(k)} {'has' if k == 1 else 'have'} HUD's letter c, at least one life-threatening deficiency, on two or more of the inspections HUD's file dated December 1, 2026 lists. "
                                'HUD adds the letter to the score (77 FR 47708). Each property and its scores are in the records.',
                                [LQ['77 FR 47708'], LQ['24 CFR 5.711(c)(1)']], rows(self.c2, False), k, UNIT,
                                ['What each deficiency was, and whether it was corrected in time, is not in the file', 'A score with no letter does not say whether hazards were found, so other properties are not shown to be free of them',
                                 "24 CFR 5.711(c)(1) is today's rule on correcting life-threatening items; the lettered inspections are older, and the rule in force then is not quoted here", old])

    def gaps(self, gap, F, G):
        gap('histref', 'not_published', "Whether HUD referred any property on its December 1, 2026 inspection file to its Departmental Enforcement Center",
            '24 CFR 5.711(i) says two successive scores under 60 may be referred and 30 or less shall be; the file does not show it', [F[k] for k in ('h1', 'h2') if k in F] or ['T103', 'T104'],
            "HUD's Departmental Enforcement Center")
        if self.differ:
            gap('histdiff', 'source_conflict', f"{len(self.differ)} {'property' if len(self.differ) == 1 else 'properties'} on which the Excel and PDF editions of HUD's December 1, 2026 file print different inspections: " + ', '.join(self.differ),
                'which edition is right is not known, so both rows are shown and neither is counted', ['T102', 'T103', 'T104', 'T105'], 'HUD Office of Multifamily Housing Programs')

    # reports -------------------------------------------------------------
    def show(self, x):
        return f"{x[0] or 'no score printed'} ({x[1] or 'no date printed'})"

    def r01(self, G, F, DI, RI, S_):
        d = f"{DI('histx')} {DI('histp')}"
        out = ['', "## HUD's file dated December 1, 2026: up to three inspections per property", '',
               f"- HUD publishes this file as an Excel and as a PDF of the same day, and each lists properties the other lacks. A property in either is carried, with the edition named (T101). {d}",
               f"- Each score carries the date HUD prints beside it, headed Release Date, so which dates are old can be seen: some latest scores are many years old. {d}",
               f"- A letter after a score is HUD's: a, no health and safety deficiency; b, none that is life-threatening; c, at least one life-threatening; an asterisk, a smoke detector not working or missing. "
               f"The letters belong to the older inspection standard (UPCS): a score with no letter does not say whether hazards were found. [Q:{S_(self.lq)}] [L:77 FR 47708]",
               f"- This file is multifamily only. Public housing is not in it. [G:{S_(G['twosucc'])}]",
               f"- Whether HUD referred any of them is not in the file. [G:{S_(G['histref'])}]", '',
               f"## {self.ST} multifamily properties whose latest score in the December 1, 2026 file is under 60, in property ID order", '']
        if self.u60:
            out += [f"| Property ID | Name as listed | City | HUD's published scores, newest first (Release Date) | On the Section 8 file | Listed in | Record ({d}) |", '|---|---|---|---|---|---|---|']
            for p in self.u60:
                out.append(f"| {p} | {self.name[p]} | {self.city[p] or 'not printed'} | {'; '.join(map(self.show, self.rows[p]))} | {'yes' if p in self.sec8 else 'no'} | {self.b.rec_by_id[self.rec[p][0]]['fields']['listed_in']} | {' '.join(map(RI, self.rec[p]))} |")
        else:
            out.append(f"- None: a counted 0 of {len(self.S)} properties. {d}")
        if self.differ:
            out += ['', "## Properties whose two December 1, 2026 editions print different inspections", '', f"| Property ID | Name as listed | Edition | HUD's published scores, newest first (Release Date) | Record ({d}) |", '|---|---|---|---|---|']
            for p in self.differ:
                for r in self.rec[p]:
                    f = self.b.rec_by_id[r]['fields']
                    out.append(f"| {p} | {self.name[p]} | {f['listed_in']} | {'; '.join(self.show((x['HUD_PUBLISHED_POINTS'], x['RELEASE_DATE'])) for x in f['inspections'])} | {RI(r)} |")
        return out

    def synopsis(self, F, DI, FI, GI, n, single):
        """The lines of the synopsis section on inspections. Public in both editions: a finding resting on one record is admin only, so its line is left out."""
        d, st = f"{DI('histx')} {DI('histp')}", self.STNAME
        many = lambda k: 'property' if k == 1 else 'properties'
        out = [f"- HUD's newer file, dated December 1, 2026, lists up to three inspections for each of {n(len(self.ids))} {st} multifamily properties, {n(len(set(self.ids) & self.sec8))} of them with a rent assistance "
               f"contract. Each score carries its date, and some are many years old. Public housing is not in it. {d}"]
        if not self.two:
            out.append(f"- In that file no {st} property is shown with HUD's published score under 60 on its two latest inspections"
                       + (f", and for {n(len(self.open))} it is not known, because an inspection without a score stands between the two" if self.open else '') + f". {d}")
        elif not single('h1'):
            k, k8 = len(self.two), len(set(self.two) & self.sec8)
            out.append(f"- {n(k)} {many(k)} {'has' if k == 1 else 'have'} HUD's published score under 60 on the two latest inspections in that file, {n(k8)} of them with a rent assistance contract. HUD's rule says such a "
                       f"property may be referred to its enforcement center; whether HUD referred {'it' if k == 1 else 'any of them'} is not in the file. {FI('h1')} {GI('histref')}")
        if not self.low:
            out.append(f"- In that file no {st} property's latest score is 30 or less, the line where HUD's rule says it shall be referred. {d}")
        elif not single('h2'):
            k = len(self.low)
            out.append(f"- {n(k)} {many(k)} {'has' if k == 1 else 'have'} a latest score of 30 or less in that file, the line where HUD's rule says a property shall be referred; whether HUD referred {'it' if k == 1 else 'any of them'} is not in the "
                       f"file. {FI('h2')} {GI('histref')}")
        if self.c2 and not single('h3'):
            out.append(f"- HUD marks {n(len(self.c1))} of the properties with at least one life-threatening deficiency on one or more of the inspections listed, and {n(len(self.c2))} on two or more. Newer scores carry no such mark, "
                       f"and a score with no letter does not say whether hazards were found. {FI('h3')}")
        return out

    def cell(self, pid, cv_cell):
        rs = self.rec.get(pid, [])
        val = ' | '.join((f"{self.b.rec_by_id[r]['fields']['listed_in']}: " if len(rs) > 1 else '')
                         + ('; '.join(self.show((x['HUD_PUBLISHED_POINTS'], x['RELEASE_DATE'])) for x in self.b.rec_by_id[r]['fields']['inspections']) or 'listed with no inspection') for r in rs)
        return cv_cell('inspection', "HUD's published scores for up to three inspections, newest first, each with HUD's Release Date (HUD file dated December 1, 2026)", val, rs,
                       "not listed in either edition of HUD's file dated December 1, 2026")

    def manifest(self):
        return {'inspection_history_layer': {
            'answer_key': KEY_ID, 'module': {'file': os.path.basename(__file__), 'sha256': hashlib.sha256(open(__file__, 'rb').read()).hexdigest()}, 'stream': STREAM, 'totals': [f'T{i}' for i in range(101, 107)],
            'finding_ids': [TWO, LOW, LTH], 'file_date': '2026-12-01',
            'successive_rule': "the two newest inspections by HUD's Release Date, both scored under 60, with no inspection without a score listed between them",
            'editions_rule': 'a property in the Excel or the PDF edition is carried once; where the two print different inspections, both rows are carried and the property is in no count but T101',
            'letter_rule': '77 FR 47708: a, no health and safety deficiency; b, non-life-threatening only; c, at least one life-threatening; asterisk, smoke detector inoperable or missing. No letter: not known'}}
