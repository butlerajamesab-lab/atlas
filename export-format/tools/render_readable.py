#!/usr/bin/env python3
"""Render a human-readable HTML view of a sealed bundle, from its data files only.

Usage: python3 -I render_readable.py <bundle_dir> <out.html> [public|admin]
The view is not part of the seal; it names the seal it was made from.
Edition (Alexander's call): "public" leaves out every quote the bundle marks visibility=admin
(OCR-only inspector passages) and says, in place, how many were held back and why; "admin"
(the admin and agency edition, the default) keeps them, labeled "OCR, not checkable".
"""
import collections, hashlib, html, json, os, re, sys

B, OUT = sys.argv[1], sys.argv[2]
EDITION = sys.argv[3] if len(sys.argv) > 3 else 'admin'
assert EDITION in ('public', 'admin'), EDITION
HELD = []
_rs = os.path.join(B, 'data', 'records_spine.json')
ADM_REC = {r['record_id'] for r in json.load(open(_rs, encoding='utf-8')) if r.get('visibility') == 'admin'} if os.path.exists(_rs) else set()
HELD_REC = []
HELD_NM = []
HELD_PP = []   # v30: Form 990 people rows whose organization is tied to a home by a name alone, or held off
HELD_LD = []   # v29: personal-donation leads that rest on a name alone
PUB_REC = {r['record_id'] for r in json.load(open(_rs, encoding='utf-8')) if r.get('visibility') == 'public'} if os.path.exists(_rs) else set()
SHOWN_ADMIN = set()
J = lambda n: json.load(open(os.path.join(B, 'data', n + '.json'), encoding='utf-8'))
man = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
seal = hashlib.sha256(open(os.path.join(B, 'SHA256SUMS'), 'rb').read()).hexdigest()
ST = man['scope']['state']; WAB = ST == 'WA'   # national round: one renderer for every state; Washington-only sections need Washington-only data
SN = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DC': 'the District of Columbia',
      'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'GU': 'Guam', 'HI': 'Hawaii', 'IA': 'Iowa', 'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas',
      'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts', 'MD': 'Maryland', 'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi',
      'MT': 'Montana', 'NC': 'North Carolina', 'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NV': 'Nevada',
      'NY': 'New York', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island', 'SC': 'South Carolina',
      'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia', 'VI': 'the U.S. Virgin Islands', 'VT': 'Vermont', 'WA': 'Washington',
      'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}[ST]
SNc = SN[0].upper() + SN[1:]
F, R, Q, G, D = J('findings'), {r['record_id']: r for r in J('records')}, {q['quote_id']: q for q in J('quotes')}, J('gaps'), J('documents')
E = {e['entity_id']: e['name_as_listed'] for e in J('entities')}
LAWREAD = {x['quote_id']: x['read_on'] for x in J('law')}
e = html.escape
S = lambda x: x[:12]

TITLE = {
 'atlas.first_count.abuse_graded_no_actual_harm': 'Abuse citations graded "no actual harm"',
 'atlas.first_count.abuse_and_failure_to_report_same_survey': 'Abuse (F600) and failure to report (F609) cited on the same survey',
 'atlas.inversion.immediate_jeopardy_still_certified': 'Immediate jeopardy cited; CMS provider file shows the home certified (Nov 2026 release)',
 'atlas.inversion.harm_without_penalty_in_window': 'Harm cited (G or worse); no fine or payment denial in the federal penalty file',
 'atlas.inversion.repeat_grouping_then_lower_fine': 'Same deficiency category cited again, then a lower total fine',
 'atlas.inversion.citation_without_plan_of_correction': 'Citation with no plan of correction',
 'atlas.inversion.high_performing_icon_with_harm': 'CMS\'s own "High Performing" icon on a home with a harm citation',
 'atlas.inversion.standard_survey_overdue': 'Standard inspection overdue (more than 15 months), as of the Nov 2026 release',
 'atlas.inversion.standard_survey_gap_over_15_months': 'More than 15 months between the last two standard inspections',
 'atlas.inversion.state_average_interval_over_12_months': 'Average time between standard inspections, by state (Atlas stand-in, not the 488.308(d) computation)',
 'export.staffing.rn_under_8_hours_with_residents': 'Days with residents present and under 8 registered nurse hours',
 'export.staffing.below_case_mix_expected': "Nurse hours below CMS's own expected hours for the residents",
 'export.staffing.weekend_hours_lower': 'Fewer nurse hours on weekends',
 'export.ownership.nonprofit_home_control_org_not_declared_nonprofit': "Nonprofit homes whose control organization leaves CMS's nonprofit box blank",
}
ORDER = list(TITLE)
KIND = {'documented_contradiction': 'Record contradicts a stated rule', 'accountability_gap': 'Accountability gap',
        'legislative_gap': 'Gap in the law', 'documented_anomaly': 'Documented anomaly'}
STATUS = {'found': 'Present in the bundle: computed from the files and checked',
          'candidate': 'Candidate: computed, but a stand-in or a missing field is involved'}

def rec_line(r):
    f = r['fields']
    if r['stream'] == 'cms_health_citations':
        return f"{f['Survey Date']}: F{f['Deficiency Tag Number'].lstrip('0')} grade {f['Scope Severity Code']}"
    if r['stream'] == 'cms_penalties':
        if f['Penalty Type'] == 'Fine':
            return f"{f['Penalty Date']}: fine ${int(float(f['Fine Amount'] or 0)):,}"
        return f"{f['Penalty Date']}: payment denial ({f['Payment Denial Length in Days']} days)"
    return None

import datetime
RNK = ('Hrs_RNDON', 'Hrs_RNadmin', 'Hrs_RN'); ALLK = RNK + ('Hrs_LPNadmin', 'Hrs_LPN', 'Hrs_CNA', 'Hrs_NAtrn', 'Hrs_MedAide')
num = lambda x: float(x or 0)
def wkday(dstr): return datetime.date(int(dstr[:4]), int(dstr[4:6]), int(dstr[6:])).weekday()
def summarize(rs, d):
    if d.endswith('weekend_hours_lower'):
        acc = {True: [0, 0], False: [0, 0]}
        for r in rs:
            x = r['fields']; w = wkday(x['WorkDate']) >= 5
            acc[w][0] += sum(num(x[k]) for k in ALLK); acc[w][1] += num(x['MDScensus'])
        return [f"weekdays {acc[False][0] / acc[False][1]:.2f}, weekends {acc[True][0] / acc[True][1]:.2f} nurse hours per resident day ({len(rs)} days)"]
    if d.endswith('below_case_mix_expected'):
        x = rs[0]['fields']
        return [f"reported {num(x['Reported Total Nurse Staffing Hours per Resident per Day']):.2f}, CMS expected {num(x['Case-Mix Total Nurse Staffing Hours per Resident per Day']):.2f} hours per resident day"]
    if d.endswith('rn_under_8_hours_with_residents'):
        out = []
        for r in sorted(rs, key=lambda r: r['fields']['WorkDate']):
            x = r['fields']; dd = x['WorkDate']
            out.append(f"{dd[:4]}-{dd[4:6]}-{dd[6:]} ({['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][wkday(dd)]}): {sum(num(x[k]) for k in RNK):.2f} RN hours, {int(num(x['MDScensus']))} residents")
        return out
    if d.startswith('export.ownership.'):
        return sorted({f"control: {r['fields']['ORGANIZATION NAME - OWNER']} (nonprofit box: {'yes' if r['fields']['NON PROFIT - OWNER'] == 'Y' else 'blank'})"
                       for r in rs if r['stream'] == 'cms_snf_owners'})
    by = collections.defaultdict(list); pens = []
    for r in rs:
        f = r['fields']
        if r['stream'] == 'cms_health_citations': by[f['Survey Date']].append(f)
        elif r['stream'] == 'cms_penalties': pens.append(rec_line(r))
    out = []
    for date in sorted(by):
        fs = by[date]
        if len(fs) <= 3:
            out += [f"{date}: F{x['Deficiency Tag Number'].lstrip('0')} grade {x['Scope Severity Code']}" for x in fs]
        else:
            gr = collections.Counter(x['Scope Severity Code'] for x in fs)
            out.append(f"{date}: {len(fs)} citations (grades " + ', '.join(f'{g} {n}' for g, n in sorted(gr.items())) + ')')
    return sorted(set(out)) + sorted(pens)

VB_BY_CMS = {r['cms_record_id']: r for r in R.values() if r['stream'] == 'atlas_2567_verbatim' and r.get('cms_record_id')}
SAME_SURVEY = {(R[x]['entity_id'], R[x]['fields']['Survey Date']) for f0 in F if f0['definition_id'].endswith('abuse_and_failure_to_report_same_survey') for x in f0['record_ids']}
def words_section(f, d):
    rows = [R[x] for x in f['record_ids'] if R[x]['stream'] == 'cms_health_citations' and R[x]['fields']['Deficiency Tag Number'] in ('0600', '0609')]
    if d.endswith('abuse_graded_no_actual_harm'):
        rows = [r for r in rows if (r['entity_id'], r['fields']['Survey Date']) in SAME_SURVEY]
    if not rows: return []
    if not WAB:
        return ["<h3>The inspectors' own words</h3>",
                f"<p class='note'>Not shown here: the inspection report text (CMS-2567) has not been pulled for {SN} in this round, so no report copy is held for these citations. The rows above are CMS's own citation rows; the missing text is listed with the other gaps.</p>"]
    out = ["<h3>The inspectors' own words</h3>",
           "<p class='note'>The text the inspectors wrote for each citation, from the inspection report copy held in the bundle (a WA DSHS state copy or a medicare.gov copy), bound to the CMS row by home, survey date and tag. "
           "People are named only by the labels the report uses (for example Resident 1, Staff E). A solid bar means the words were found, in order, in the PDF's own text layer. "
           + ("A dashed bar means OCR, not checkable: the words were read from a scanned image and may hold recognition errors. " if EDITION == 'admin' else
              "Passages read only by OCR from a scanned image are left out of this public edition, because they can't be checked word for word; where one was left out, the count is printed in its place. ")
           + ("Shown here only for surveys that also carried F609, where the report text is held." if d.endswith('abuse_graded_no_actual_harm') else '') + "</p>"]
    byh = collections.defaultdict(list)
    for r in rows: byh[r['entity_id']].append(r)
    for c in sorted(byh, key=lambda c: E.get(c, '').lower()):
        out.append(f"<h4>{e(c)} {e(E.get(c, ''))}</h4>")
        for r in sorted(byh[c], key=lambda r: (r['fields']['Survey Date'], r['fields']['Deficiency Tag Number'])):
            fx = r['fields']; v = VB_BY_CMS.get(r['record_id'])
            head = f"Survey {fx['Survey Date']}, F{fx['Deficiency Tag Number'].lstrip('0')} {'abuse' if fx['Deficiency Tag Number'] == '0600' else 'failure to report'}, CMS grade {fx['Scope Severity Code']}"
            if not v:
                out.append(f"<p class='wordshead'>{e(head)} <span class='cite'>R:{S(r['record_id'])}</span></p><p class='nocopy'>No copy of this inspection report is held anywhere the lanes looked (WA DSHS locator, medicare.gov). The inspectors' words for this citation are not in the bundle.</p>")
                continue
            vf = v['fields']
            out.append(f"<p class='wordshead'>{e(head)}. From: {e(vf['source'])}, pages {e(','.join(map(str, vf['pages'])))}; text {e(vf['text_from'])} <span class='cite'>R:{S(r['record_id'])} D:{S(vf['pdf_sha256'])}</span></p>")
            held = [qid for qid in v['quote_ids'] if EDITION == 'public' and Q[qid].get('visibility') == 'admin']
            HELD.extend(held)
            if held:
                out.append(f"<p class='nocopy'>{len(held)} passage{'s' if len(held) != 1 else ''} for this citation {'were' if len(held) != 1 else 'was'} read only by OCR from a scanned copy and {'are' if len(held) != 1 else 'is'} held back from this public edition, because OCR text can't be checked word for word. {'They are' if len(held) != 1 else 'It is'} kept, labeled, in the admin and agency edition, and move{'' if len(held) != 1 else 's'} here once read from a checkable copy.</p>")
            for qid in v['quote_ids']:
                if qid in held: continue
                if Q[qid].get('visibility') == 'admin': SHOWN_ADMIN.add(qid)
                q = Q[qid]; ocr = q['text_from'] != 'text layer'
                lab = 'OCR, not checkable' if ocr else ('text layer, checked against the PDF' if str(q['checked_against_source']) == 'True' else 'text layer, NOT found in the PDF')
                out.append(f"<div class='words {'ocr' if ocr else 'tl'}'><span class='wlab'>{e(lab)} · {e(q['location'])}</span><br>{e(q['quote_text'])} <span class='cite'>Q:{S(qid)}</span></div>")
    return out

css = """
.cover { page-break-after: always; padding-top: 4pt; } .cover h1 { font-size: 22pt; margin: 4pt 0; } .cover h2 { margin: 10pt 0 4pt; } .synopsis { font-size: 10.5pt; line-height: 1.45; margin: 0 0 4pt; } .cover .edition { font-size: 8.5pt; line-height: 1.35; } .cover .note { font-size: 8.5pt; } .cover ul { margin: 2pt 0; } .kicker { color: #5b6773; font-size: 10pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.sub { font-size: 13pt; color: #9a6b1f; margin: 0 0 16pt; font-weight: 600; } .covermeta th { width: 22%; background: #f6f8fa; } .covermeta td, .covermeta th { font-size: 10pt; padding: 5pt 7pt; }
.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 6pt 8pt; font-size: 9.5pt; }
.wordshead { font-weight: 600; margin: 8pt 0 2pt; font-size: 9.5pt; page-break-after: avoid; }
.words { font-size: 8.5pt; line-height: 1.35; padding: 3pt 8pt; margin: 2pt 0 6pt; white-space: pre-wrap; }
.words.tl { border-left: 3px solid #3d5a80; } .words.ocr { border-left: 3px dashed #9a6b1f; background: #fbf8f2; }
.wlab { font-size: 7.5pt; color: #5b6773; font-style: italic; }
.nocopy { border: 1px dashed #b04a4a; padding: 3pt 8pt; font-size: 9pt; color: #7a2f2f; }
table.grid th.vh { writing-mode: vertical-rl; transform: rotate(180deg); font-size: 8pt; font-weight: 600; padding: 4px 2px; }
table.grid td { text-align: center; font-size: 9pt; } td.diag { background: #eef1f4; font-weight: 600; }
table.small td, table.small th { font-size: 7pt; padding: 2px 3px; } table.homes { table-layout: fixed; width: 100%; } table.homes td { word-wrap: break-word; }
h4 { margin: 14px 0 4px; font-size: 10.5pt; }
@page { size: Letter; margin: 0.7in 0.7in 0.8in 0.7in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1d232b; }
h1 { font-size: 22pt; margin: 0 0 6pt; } h2 { font-size: 15pt; margin: 22pt 0 6pt; border-bottom: 1px solid #c9d1da; padding-bottom: 3pt; page-break-after: avoid; }
h3 { font-size: 12pt; margin: 16pt 0 4pt; page-break-after: avoid; }
.lead { font-size: 12pt; color: #33404d; } .note { color: #5b6773; font-size: 9.5pt; }
.box { border: 1px solid #c9d1da; border-radius: 4px; padding: 8pt 10pt; margin: 8pt 0; background: #f6f8fa; }
.law { border-left: 3px solid #5b6773; padding: 4pt 10pt; margin: 6pt 0; background: #f6f8fa; font-style: italic; }
.tag { display: inline-block; border: 1px solid #9aa6b2; border-radius: 3px; padding: 0 5pt; font-size: 9pt; margin-right: 4pt; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9pt; }
th, td { border: 1px solid #d6dce2; padding: 3pt 5pt; text-align: left; vertical-align: top; }
th { background: #eef1f4; } tr { page-break-inside: avoid; }
.cite { color: #7a8591; font-size: 7.5pt; font-family: 'DejaVu Sans Mono', monospace; word-break: break-all; }
.rec { white-space: nowrap; } .num { text-align: right; white-space: nowrap; }
.finding { page-break-before: always; } .mono { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.5pt; word-break: break-all; }
"""
def _ocr_only_note():
    # citations (F600/F609) whose every held passage is OCR-only: printed only in the admin and agency edition
    vb = [r for r in R.values() if r['stream'] == 'atlas_2567_verbatim' and r.get('cms_record_id') in R
          and R[r['cms_record_id']]['fields'].get('Deficiency Tag Number') in ('0600', '0609')]
    n = sum(1 for r in vb if r['quote_ids'] and all(Q[q].get('visibility') == 'admin' for q in r['quote_ids']))
    if EDITION != 'public' or not n: return ''
    return f" (printed here for {len(vb) - n}; for the other {n}, every passage was read only by OCR, so they print in the admin and agency edition)"

H = [f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{e(man["bundle"])}</title><style>{css}</style></head><body>']
H.append('@@COVER@@')
streams = sorted({r['stream'] for r in R.values()})
SNAME = {'cms_provider_info': 'the CMS provider list', 'cms_health_citations': 'health inspections', 'cms_fire_safety_citations': 'fire-safety inspections',
         'cms_penalties': 'fines and payment denials', 'cms_pbj_daily': 'daily payroll staffing (PBJ, April to June 2026)',
         'cms_snf_enrollments': 'Medicare enrollments', 'cms_qm_mds': 'MDS care-outcome measures', 'cms_qm_claims': 'Medicare claims care-outcome measures', 'cms_snf_owners': 'declared owner and control organizations', 'cms_snf_owner_individuals': 'the people CMS lists as owners, officers and controllers', 'acl_nors_state': 'national ombudsman program statistics (state level)', 'cms_sff_posting': "CMS's Special Focus Facility posting",
         'dshs_nf_rates': "Washington's Medicaid daily rates", 'dshs_nf_facilities': "Washington's nursing facility directory", 'pharmacy_prescriber_facility_link': 'prescriber links to homes by official ID'}
pub = [x for x in streams if not x.startswith('atlas_')]
extra = ', plus copies of inspection reports (state and medicare.gov) that the Atlas lane matched to the abuse-and-reporting surveys' if 'atlas_2567_copies' in streams else ''
H.append(f'<p class="lead">{len(E)} homes, {len(F)} findings, drawn from {len(pub)} separate ' + ('federal and state' if WAB else 'federal') + ' record streams: ' + ', '.join(SNAME.get(x, x) for x in pub) +
         extra + '. Every number is traced to a published record or the text of federal regulation.</p>')
H.append('<div class="box"><b>Draft. Not a notice.</b> Nothing has been sent to anyone. This is a readable view of a sealed export bundle; '
         'the sealed files are the evidence, and this view is made from them alone.'
         f'<br><span class="note">Seal: <span class="mono">{seal}</span> · Format {e(man["format_version"])}</span></div>')

# --- Summary (Alexander 2026-12-19: a cover summary that pulls forward what is shown, in plain words). Built only from sealed totals and findings: every number below is a T-id or finding count, printed with its id.
_T = {t['id']: t['value'] for t in man['totals']}
_FV = {f['definition_id']: f for f in F}
def _c(*ids): return "<span class='cite'>" + ' '.join(ids) + "</span>"
def _fv(d): return _FV[d].get('count') if d in _FV else None
def _den(d, rx):
    m = re.search(rx, _FV[d]['statement']) if d in _FV else None
    return m.group(1) if m else 'none'
def _st(d): return 'present in the bundle' if _FV.get(d, {}).get('status') == 'found' else 'candidate'
_sum = []
def _wk():
    n, d = _fv('export.staffing.weekend_hours_lower'), _den('export.staffing.weekend_hours_lower', r' of (\d+) homes that filed')
    return f'All {n}' if str(n) == str(d) else f'{n} of {d}'
if all(k in _T for k in ('T01', 'T05', 'T06', 'T07', 'T08', 'T09', 'T53')):
    _sum.append(f"<li><b>Harm.</b> CMS graded {_T['T05']:,} health citations as actual harm or worse, at {_T['T06']} of the {_T['T01']} homes. {_T['T07']} citations were immediate jeopardy. {_c('T05', 'T06', 'T07')}</li>")
    _sum.append(f"<li><b>What followed.</b> ${_T['T08']:,} in fines are on record for the last three years, and {_T['T09']} payment denials. Of the {_T['T53'][0]} homes with a harm-level citation, {_T['T53'][1]} have no fine or payment denial on record at all; {_T['T53'][2]} of those had their harm citation inside the window the penalty file covers. "
                + (f"The median fined home's fines equal {_T['T26'][0]} days of one resident's Medicaid payment; the highest, {_T['T26'][1]} days. " if 'T26' in _T else '')
                + _c('T08', 'T09', 'T53', 'T26') + "</li>")
if 'T10' in _T and 'atlas.first_count.abuse_graded_no_actual_harm' in _FV:
    _sum.append(f"<li><b>Abuse.</b> {_T['T10']} abuse citations (F600). CMS graded {_T['T11']} of them \"no actual harm\", at {_fv('atlas.first_count.abuse_graded_no_actual_harm')} homes. At {_fv('atlas.first_count.abuse_and_failure_to_report_same_survey')} homes, the same survey also cited the home for failing to report (F609); {(f"the inspectors' own words are held for {_T.get('T35', 0)} of the F600 and F609 citations at those surveys{_ocr_only_note()}" if WAB else f"the inspection report text has not been pulled for {SN}, so the inspectors' own words are not printed")}. {_c('T10', 'T11', 'T35')}</li>")
if 'T13' in _T:
    _sum.append(f"<li><b>Staffing.</b> {_wk()} homes that filed payroll hours staffed fewer nurse hours per resident on weekends. {_fv('export.staffing.below_case_mix_expected')} of {_den('export.staffing.below_case_mix_expected', r' of (\d+) homes report')} report fewer nurse hours than CMS's own figure for their residents' needs. On {_den('export.staffing.rn_under_8_hours_with_residents', r'PBJ shows (\d+) days')} days, at {_fv('export.staffing.rn_under_8_hours_with_residents')} homes, residents were present with under 8 registered-nurse hours (candidate: waivers are not in the files). {_c('T13')} (findings: weekend hours, below expected hours, RN under 8 hours)</li>")
if all(k in _T for k in ('T52', 'T65')):
    _sum.append(f"<li><b>Who owns them.</b> {_T['T52'][0]} of {_T['T52'][1]} homes belong to a CMS-listed chain; those homes hold {_T['T52'][2]} of the {_T['T52'][3]} harm-level citations and ${_T['T52'][4]:,} of the ${_T['T52'][5]:,} in fines. CMS names {_T['T65'][1]:,} people as owners, officers or controllers of {_T['T65'][2]} homes; {_T['T65'][4]} of them hold an ownership stake. They are named, as CMS lists them, near the end. "
                + (f"Owners declared as private equity: {_T['T57'][0]} homes; as a REIT: {_T['T57'][2]}. " if 'T57' in _T else '') + _c('T52', 'T65', 'T57') + "</li>")
if 'T55' in _T:
    _sum.append((f"<li><b>Money to related companies.</b> The homes' own Medicare cost reports list ${_T['T55'][5]:,} paid to related organizations and home offices, in {_T['T55'][4]} reports (self-reported, allowed at cost). {_c('T55')}</li>") if _T['T55'][4] else
                (f"<li><b>Money to related companies.</b> None of the {_T['T55'][0]} fiscal-year 2024 Medicare cost reports held for these homes lists an allowable amount paid to related organizations above zero. {_c('T55')}</li>"))
_ov = [d for d in ('atlas.inversion.immediate_jeopardy_still_certified', 'atlas.inversion.standard_survey_gap_over_15_months', 'atlas.inversion.standard_survey_overdue', 'atlas.inversion.high_performing_icon_with_harm') if d in _FV]
if _ov:
    _sum.append("<li><b>Oversight.</b> " + ' '.join([
        f"{_fv('atlas.inversion.immediate_jeopardy_still_certified')} homes were cited for immediate jeopardy and are still certified ({_st('atlas.inversion.immediate_jeopardy_still_certified')}: no public field shows a temporary manager).",
        f"{_fv('atlas.inversion.standard_survey_gap_over_15_months')} homes went more than 15 months between their last two standard inspections; {_fv('atlas.inversion.standard_survey_overdue')} are overdue now.",
        f"CMS shows its \"High Performing\" icon on {_fv('atlas.inversion.high_performing_icon_with_harm')} homes that have a harm-level citation."]) + "</li>")
if 'T63' in _T:
    _sum.append(f"<li><b>Checked and not found.</b> None of the {_T['T63'][0]:,} nursing-home enrollments in the country is on the federal exclusion list (current exclusions only)." + (" The witness check of every inspector passage found no one identifiable." if WAB else '') + f" {_c('T63')}</li>")

# --- Synopsis (Alexander 2026-12-20: every vertical lane carries a plain, easily readable synopsis at the front). Sealed totals and findings only; candidates carry their missing piece on the same line.
_MISS = {'atlas.inversion.immediate_jeopardy_still_certified': 'no public field shows a temporary manager, or a termination imposed and later lifted',
         'atlas.inversion.repeat_grouping_then_lower_fine': "the file gives total fines, not per-day amounts, and CMS's deficiency category only stands in for the law's grouping",
         'atlas.inversion.standard_survey_gap_over_15_months': "CMS gives one date per survey, while the law counts from the survey's last day",
         'atlas.inversion.standard_survey_overdue': "CMS gives one date per survey, and a later survey may not be in this release",
         'export.staffing.rn_under_8_hours_with_residents': 'RN waivers are not in public files, and 8 hours in total may not be 8 in a row'}
def _lab(d):
    if d not in _FV: return ''
    return '' if _FV[d]['status'] == 'found' else f" <i>(candidate: {_MISS.get(d, 'a field the law needs is not in public files')})</i>"
def _pc(a, b): return f'{round(100 * a / b)}%' if b else ''
_syn = []
_HOMES = _T.get('T01', len(E))
_glance = []
if all(k in _T for k in ('T05', 'T06', 'T07')):
    _glance.append(f"<li><b>{_pc(_T['T06'], _HOMES)} of homes</b> ({_T['T06']} of {_HOMES}) were cited for actual harm to a resident or worse: {_T['T05']:,} citations, {_T['T07']} of them immediate jeopardy, where a resident's life or safety was in immediate danger. {_c('T05', 'T06', 'T07')}</li>")
if 'atlas.first_count.abuse_and_failure_to_report_same_survey' in _FV:
    _glance.append(f"<li><b>{_fv('atlas.first_count.abuse_and_failure_to_report_same_survey')} homes</b> were cited for abuse and for failing to report it, on the same inspection.</li>")
if 'T13' in _T and 'export.staffing.weekend_hours_lower' in _FV:
    _glance.append(f"<li><b>{_wk()} homes</b> that filed payroll hours staffed fewer nurse hours per resident on weekends than on weekdays. {_c('T13')}</li>")
if 'T08' in _T:
    _glance.append(f"<li><b>${_T['T08']:,}</b> in federal fines over about three years" + (f", beside <b>${_T['T55'][5]:,}</b> the homes reported to CMS as paid to their own related companies and home offices in one year" if _T.get('T55') and _T['T55'][4] else '') + f". {_c('T08', 'T55')}</li>")
_syn.append("<h3>At a glance</h3><ul>" + ''.join(_glance) + "</ul>")
_s1 = []
if 'T53' in _T:
    _s1.append(f"<li><b>Harm with no penalty on record.</b> Of the {_T['T53'][0]} homes cited for harm, {_T['T53'][1]} have no federal fine or payment denial on record at all; for {_T['T53'][2]} of them, the harm citation falls inside the years the penalty file covers. {_c('T53')}</li>")
if 'T11' in _T:
    _s1.append(f"<li><b>Abuse graded \"no actual harm\".</b> Of {_T['T10']} abuse citations, CMS graded {_T['T11']} ({_pc(_T['T11'], _T['T10'])}) as no actual harm, at {_fv('atlas.first_count.abuse_graded_no_actual_harm')} homes. {_c('T10', 'T11')}</li>")
if 'atlas.first_count.abuse_and_failure_to_report_same_survey' in _FV and 'T27' in _T:
    _s1.append(f"<li><b>Abuse and failure to report, together.</b> {_T['T27']} inspections at {_fv('atlas.first_count.abuse_and_failure_to_report_same_survey')} homes cited both. The citation shows that reporting was cited; when the suspicion arose is not in the file, so the reporting clock itself can't be measured. {_c('T27')}</li>")
if _s1: _syn.append("<h3>1. Harm and abuse</h3><ul>" + ''.join(_s1) + "</ul>")
_s2 = []
if 'export.staffing.weekend_hours_lower' in _FV:
    _s2.append(f"<li><b>Weekends.</b> {_wk()} homes that filed daily payroll hours (April to June 2026) had fewer nurse hours per resident on weekends.</li>")
if 'export.staffing.rn_under_8_hours_with_residents' in _FV:
    _s2.append(f"<li><b>Days under 8 registered-nurse hours.</b> Federal rules call for a registered nurse on duty 8 hours a day. On {_den('export.staffing.rn_under_8_hours_with_residents', r'PBJ shows (\d+) days')} days at {_fv('export.staffing.rn_under_8_hours_with_residents')} homes, residents were present with fewer.{_lab('export.staffing.rn_under_8_hours_with_residents')}</li>")
if 'export.staffing.below_case_mix_expected' in _FV:
    _s2.append(f"<li><b>Below CMS's own expected hours.</b> {_fv('export.staffing.below_case_mix_expected')} of {_den('export.staffing.below_case_mix_expected', r' of (\d+) homes report')} homes reported fewer nurse hours than CMS's figure for their residents' needs.</li>")
if _s2: _syn.append("<h3>2. Staffing</h3><ul>" + ''.join(_s2) + "</ul>")
_s3 = []
for d, txt in (('atlas.inversion.immediate_jeopardy_still_certified', "homes cited for immediate jeopardy are still certified. The rule is termination within 23 days or a temporary manager."),
               ('atlas.inversion.high_performing_icon_with_harm', "homes carry CMS's \"High Performing\" icon while a harm-level citation is on file."),
               ('atlas.inversion.repeat_grouping_then_lower_fine', "homes were cited in the same category on two standard surveys in a row and fined less the second time."),
               ('atlas.inversion.standard_survey_gap_over_15_months', "homes went more than 15 months between their last two standard inspections."),
               ('atlas.inversion.standard_survey_overdue', "homes are overdue for a standard inspection as of this release."),
               ('atlas.inversion.citation_without_plan_of_correction', "homes have a citation CMS lists as having no plan of correction.")):
    if d in _FV: _s3.append(f"<li><b>{_fv(d)}</b> {txt}{_lab(d)}</li>")
if _s3: _syn.append("<h3>3. Enforcement and oversight</h3><ul>" + ''.join(_s3) + "</ul>")
_s4 = []
if 'T52' in _T:
    v = _T['T52']; _s4.append(f"<li><b>Chains.</b> {v[0]} of {v[1]} homes ({_pc(v[0], v[1])}) belong to a CMS-listed chain. They hold {v[2]} of {v[3]} harm-level citations ({_pc(v[2], v[3])}) and ${v[4]:,} of ${v[5]:,} in fines ({_pc(v[4], v[5])}), roughly in proportion. {_c('T52')}</li>")
if 'T65' in _T:
    _s4.append(f"<li><b>Who owns them.</b> CMS names {_T['T65'][1]:,} people as owners, officers or controllers of {_T['T65'][2]} homes. They are named later in this packet as CMS lists them. {_c('T65')}</li>")
if _T.get('T55') and _T['T55'][4]:
    _s4.append(f"<li><b>Related companies.</b> {_T['T55'][4]} cost reports list ${_T['T55'][5]:,} paid to related organizations and home offices (reported by the homes, allowed at cost; median ${_T['T55'][6]:,.0f}). {_c('T55')}</li>")
if 'T57' in _T:
    _s4.append(f"<li><b>Private equity and REITs, as owners declare them.</b> {_T['T57'][0]} homes declare a private-equity owner ({_T['T57'][1]} of them have a harm-level citation); {_T['T57'][2]} declare a REIT owner ({_T['T57'][3]} with harm). Owners may under-report these boxes. {_c('T57')}</li>")
if 'export.ownership.nonprofit_home_control_org_not_declared_nonprofit' in _FV:
    _s4.append(f"<li><b>Nonprofit homes.</b> {_FV['export.ownership.nonprofit_home_control_org_not_declared_nonprofit']['statement']} A blank box does not prove for-profit.</li>")
if 'T58' in _T:
    _s4.append(f"<li><b>Special Focus Facilities.</b> {_T['T58'][0]} home in the program and {_T['T58'][1]} candidates, as CMS posts them. {_c('T58')}</li>")
if _s4: _syn.append("<h3>4. Ownership and money</h3><ul>" + ''.join(_s4) + "</ul>")
_da, _db = 'atlas.first_count.abuse_and_failure_to_report_same_survey', 'atlas.inversion.immediate_jeopardy_still_certified'
if _da in _FV and _db in _FV:
    _sa = {R[r]['entity_id'] for r in _FV[_da]['record_ids']}; _sb = {R[r]['entity_id'] for r in _FV[_db]['record_ids']}
    _both = sorted(_sa & _sb, key=lambda c: E.get(c, '').lower())
    if _both:
        _g = collections.Counter(); _j = collections.Counter(); _fn = collections.Counter(); _own = {}; _city = {}
        for r in R.values():
            c = r['entity_id']
            if c not in _both: continue
            fd = r['fields']
            if r['stream'] == 'cms_health_citations' and fd.get('Scope Severity Code', '') in tuple('GHIJKL'):
                _g[c] += 1; _j[c] += fd['Scope Severity Code'] in ('J', 'K', 'L')
            elif r['stream'] == 'cms_penalties':
                try: _fn[c] += int(float(fd.get('Fine Amount') or 0))
                except ValueError: pass
            elif r['stream'] == 'cms_provider_info':
                _own[c] = fd.get('Ownership Type', ''); _city[c] = fd.get('City/Town', '')
        rows = ''.join(f"<li><b>{e(E.get(c, c))}</b> ({e(_city.get(c, '').title())}{', ' + e(_own[c]) if _own.get(c, '').lower().startswith('government') else ''}): {_g[c]} harm-level citation{'' if _g[c] == 1 else 's'} ({_j[c]} immediate jeopardy), ${_fn[c]:,} in fines on record <span class='cite'>{c}</span></li>" for c in _both)
        _syn.append(f"<h3>Homes in more than one finding</h3><p>{len(_both)} homes are in both \"abuse and failure to report on the same inspection\" and \"immediate jeopardy, still certified\". Their names follow as CMS lists them; being in both is a fact about the record, not a judgment of the home. {_c('T45')}</p><ul>{rows}</ul>")
_syn.append("<h3>What public files can't show</h3><ul><li>A missing fine or correction date may reflect an appeal, a survey still being processed, or a state action that federal tables don't hold.</li>"
            "<li>Ombudsman complaints about individual homes are confidential under federal law.</li>"
            "<li>Records tied to a home or owner only by a shared name, not an official ID, are kept out of the public totals" + (" and printed only in the admin and agency edition." if EDITION == 'public' else ", and are labeled where they appear in this edition.") + "</li></ul>")
_srcn = len([x for x in streams if not x.startswith('atlas_')])
_synp = os.path.join(B, 'report', '00-synopsis.md')
if os.path.exists(_synp):   # sealed synopsis (bundle v24 / slice v3 on): printed as sealed, citation tokens shown as small codes
    _h = []; _ul = False
    _ci = lambda t: re.sub(r'\s*\[([QRLFDGC]):([0-9A-Za-z_.\-]+)\]', lambda m: f" <span class='cite'>{m.group(1)}:{m.group(2)}</span>", e(t))
    for _ln in open(_synp, encoding='utf-8').read().splitlines():
        if _ln.startswith('- '):
            if not _ul: _h.append('<ul>'); _ul = True
            _h.append(f"<li>{_ci(_ln[2:])}</li>"); continue
        if _ul: _h.append('</ul>'); _ul = False
        if _ln.startswith('## '): _h.append(f"<h3>{e(_ln[3:])}</h3>")
        elif _ln.startswith('# '): _h.append(f"<h2>{e(re.sub(r'^00\. Synopsis: ', '', _ln[2:]))}</h2>")
        elif _ln.startswith('_') and _ln.endswith('_'): _h.append(f"<p class='lead'>{e(_ln[1:-1])}</p>")
    if _ul: _h.append('</ul>')
    H.append("<div class='finding synopsis' style='page-break-before:avoid'>" + '\n'.join(_h) + "<p class='note'>This synopsis is sealed in the bundle as report/00-synopsis.md.</p></div>")
else:
  H.append(f"<div class='finding' style='page-break-before:always'><h2>{e(SN[0].upper() + SN[1:])} nursing homes: what public records show</h2>"
           f"<p><b>Scope:</b> all {_HOMES} federally certified nursing homes in {e(SN)}. <b>Sources:</b> {_srcn} public " + ('federal and Washington state' if WAB else 'federal') + " record streams (as of November 2026). "
           "<b>Method:</b> official records laid side by side on official IDs. No rankings, scores or guesses.</p>" + '\n'.join(_syn) + "</div>")
H.append("<div class='finding' style='page-break-before:avoid'><h2>Summary: what this record shows</h2>"
         + (f"<p class='lead'>This is the public record on Washington's {_T.get('T01', len(E))} federally certified nursing homes, from CMS, Washington DSHS, the homes' own cost reports and filings, and the inspectors' reports, laid side by side. " if WAB else
          f"<p class='lead'>This is the federal public record on {SN}'s {_T.get('T01', len(E))} federally certified nursing homes, from CMS and the homes' own cost reports, laid side by side. ")
         + "Nothing here is an opinion, a score or a ranking: each line is a count from the sealed files, and the small code after it names the total it comes from. "
         "\"Candidate\" means a field the law needs is not in public files, so it is a lead, not a conclusion.</p><ul>\n" + '\n'.join(_sum) + "\n</ul>"
         f"<p><b>What it can't show.</b> {len(G)} gaps are listed at the end, each with what it holds back. The largest: per-day fine amounts, RN staffing waivers and temporary-manager appointments are not published; ombudsman records about individual homes are confidential by law; " + ("one survey (Seattle Medical, June 2023) has no report copy anywhere the lanes looked." if WAB else f"for {SN}, the inspection-report text, Medicaid rates and state money records have not been pulled yet.") + "</p>"
         "<p><b>Where to look.</b> The findings follow one per page, each with the law it is measured against, the homes, and the source rows. Then: the vectors side by side, home by home; the people CMS lists as owners; what is missing; the sources with their fingerprints; and how to check every number yourself.</p></div>")

H.append('<h2>How to read this</h2><ul>'
         '<li><b>Present in the bundle</b> (status "found") means every field the definition needs is in the files and the count was recomputed from the records. It does not mean anything was proven about a home. <b>Candidate</b> means computed, but a stand-in or a missing field is involved, so it is a lead, not a finding to send. The rule that gave each finding its label is printed in "How each label is given".</li>'
         '<li>Each finding also carries a <b>kind</b>: a record that contradicts a stated rule, an accountability gap, or a documented anomaly. The kind sits beside the status; it never replaces it.</li>'
         '<li><b>What these files can\'t show</b> is listed under every finding. Nothing here says why something happened, or that anyone broke the law.</li>'
         '<li>Grades are CMS\'s own letters. A through F mean "no actual harm"; G through I mean actual harm; J, K and L mean immediate jeopardy.</li>'
         '<li>The small grey codes are the source links: each one points to an exact row in the CMS files or an exact passage of regulation inside the sealed bundle.</li>'
         '<li>No score, rating, rank or confidence number appears anywhere. CMS\'s star ratings were left out of the records on purpose.</li></ul>')

H.append('<h2>The record in numbers</h2><table><tr><th>What</th><th class="num">Count</th><th>Unit</th><th>Source</th></tr>')
for t in man['totals']:
    vv = t['value'] if isinstance(t['value'], list) else [t['value']]
    fx = lambda x: x if isinstance(x, str) else ('(' + ' / '.join(fx(y) for y in x) + ')' if isinstance(x, list) else ('none' if x is None else (f"${x:,}" if t['count_unit'].startswith('dollars') else f"{x:,}")))
    v = ' / '.join(fx(x) for x in vv)
    H.append(f"<tr><td>{e(t['what'])}</td><td class='num'{' style=\"white-space:normal;max-width:2.4in\"' if len(v) > 40 else ''}>{v}</td><td>{e(t['count_unit'])}</td><td class='cite'>D:{S(t['doc_id'])}</td></tr>")
H.append('</table>')

H.append('<h2>The findings at a glance</h2><table><tr><th>Finding</th><th class="num">How many</th><th>Status</th><th>Kind</th></tr>')
byd = {f['definition_id']: f for f in F}
for d in ORDER:
    if d in byd:
        f = byd[d]
        H.append(f"<tr><td>{e(TITLE[d])}</td><td class='num'>{f['count']} {e(f['count_unit'])}</td><td>{e(f['status'])}</td><td>{e(', '.join(KIND[k] for k in f['kinds']))}</td></tr>")
H.append('</table>')
H.append('<h3>How each label is given</h3><table><tr><th>Finding</th><th>Kind, and the rule for it</th><th>Status, and the rule for it</th></tr>')
for d in ORDER:
    if d in byd and byd[d].get('label_rule'):
        f = byd[d]
        H.append(f"<tr><td>{e(TITLE[d])}</td><td><b>{e(', '.join(KIND[k] for k in f['kinds']))}</b>: {e(f['label_rule']['kind'])}</td><td><b>{e(f['status'])}</b>: {e(f['label_rule']['status'])}</td></tr>")
H.append('</table>')
_tt = {t['id']: t['value'] for t in man['totals']}
if 'T52' in _tt:
    v = _tt['T52']; pc = lambda a, b: f'{100 * a / b:.1f}%'
    H.append(f"<p>Chain homes are {v[0]} of {v[1]} {ST} homes ({pc(v[0], v[1])}). They hold {v[2]} of {v[3]} G-to-L citations ({pc(v[2], v[3])}) and ${v[4]:,} of ${v[5]:,} in fines ({pc(v[4], v[5])}). The shares are given side by side; no comparison is drawn.</p>")

for d in ORDER:
    if d not in byd: continue
    f = byd[d]
    H.append(f'<div class="finding"><h2>{e(TITLE[d])}</h2>')
    H.append(f"<p><span class='tag'>{e(STATUS[f['status']])}</span><span class='tag'>{e(', '.join(KIND[k] for k in f['kinds']))}</span></p>")
    H.append(f"<p class='lead'>{e(f['statement'])} <span class='cite'>F:{S(f['finding_id'])}</span></p>")
    if f['law_quote_ids']:
        H.append('<h3>What the regulation says</h3>')
        for q in f['law_quote_ids']:
            H.append(f"<div class='law'>“{e(Q[q]['quote_text'])}”<br><span class='note'>{e(Q[q]['location'])}, {e(LAWREAD.get(q, ''))}</span> <span class='cite'>Q:{S(q)}</span></div>")
    elif any(f['finding_id'] in g['blocks'] and g['gap_type'] == 'law_text_not_read' for g in G):
        H.append("<p class='note'>No regulation text is quoted for this finding yet; the gap is listed at the end.</p>")
    else:
        H.append("<p class='note'>This finding sets records side by side. It states no rule and quotes none.</p>")
    H.append("<h3>What these files can't show</h3><ul>" + ''.join(f'<li>{e(n)}</li>' for n in f['not_shown']) + '</ul>')
    if d.endswith('state_average_interval_over_12_months'):
        H.append(f"<p>Computed over all {len(E)} {SN} homes in the provider file.</p></div>")
        continue
    homes = collections.defaultdict(list)
    for rid in f['record_ids']:
        homes[R[rid]['entity_id']].append(R[rid])
    H.append(f'<h3>Homes ({len(homes)})</h3><table><tr><th>CCN</th><th>Home, as CMS lists it</th><th>What the record shows</th><th>Source rows</th></tr>')
    for c in sorted(homes, key=lambda c: E.get(c, '').lower()):
        rs = sorted(homes[c], key=lambda r: (r['stream'], r['fields'].get('Survey Date') or r['fields'].get('Penalty Date') or r['fields'].get('WorkDate') or '', r['record_id']))
        if d.endswith('below_case_mix_expected') or d.startswith('export.ownership.'):
            pass
        lines = summarize(rs, d)
        cites = ' '.join(S(r['record_id']) for r in rs[:6]) + (f' +{len(rs) - 6} more rows' if len(rs) > 6 else '')
        H.append(f"<tr><td>{e(c)}</td><td>{e(E.get(c, ''))}</td><td class='rec'>{'<br>'.join(e(l) for l in lines) or 'provider record only'}</td><td class='cite'>{cites}</td></tr>")
    H.append('</table>')
    if d.endswith('abuse_and_failure_to_report_same_survey') or d.endswith('abuse_graded_no_actual_harm'):
        H += words_section(f, d)
    H.append('</div>')

_cvp = os.path.join(B, 'data', 'cross_vector.json')
CV = json.load(open(_cvp, encoding='utf-8')) if os.path.exists(_cvp) else []
SHORT = {d: t for d, t in [
 ('atlas.first_count.abuse_graded_no_actual_harm', 'Abuse graded no harm'), ('atlas.first_count.abuse_and_failure_to_report_same_survey', 'Abuse + not reported'),
 ('atlas.inversion.immediate_jeopardy_still_certified', 'IJ, still certified'), ('atlas.inversion.harm_without_penalty_in_window', 'Harm, no penalty'),
 ('atlas.inversion.repeat_grouping_then_lower_fine', 'Repeat, lower fine'), ('atlas.inversion.citation_without_plan_of_correction', 'No plan of correction'),
 ('atlas.inversion.high_performing_icon_with_harm', 'High Performing + harm'), ('atlas.inversion.standard_survey_overdue', 'Inspection overdue'),
 ('atlas.inversion.standard_survey_gap_over_15_months', '15+ month gap'), ('export.staffing.rn_under_8_hours_with_residents', 'RN under 8 h'),
 ('export.staffing.below_case_mix_expected', 'Below expected hours'), ('export.staffing.weekend_hours_lower', 'Fewer weekend hours'),
 ('export.ownership.nonprofit_home_control_org_not_declared_nonprofit', 'Nonprofit, control org not')]}
if CV:
    H.append('<div class="finding"><h2>The vectors side by side</h2>')
    H.append(f"<p class='lead'>Each {SN} home, with what every source says about it, set next to each other: inspections and citations, nurse staffing, who owns and runs it, the money (fines and the Medicaid daily rate), and CMS's care-outcome measures. "
             "Nothing is added up into a rating. No coefficient, rank or tally is computed, because those would be scores. Where two findings share homes, the number of shared homes is given. Where a measure sits beside a finding, the middle value (median) inside and outside the finding's homes is given, as two plain numbers.</p>")
    ns = next(x for x in CV if x['view'] == 'not_shown')
    H.append("<h3>What this view can't show</h3><ul>" + ''.join(f'<li>{e(n)}</li>' for n in ns['not_shown']) + '</ul>')
    t44 = next(t for t in man['totals'] if t['id'] == 'T44')['value']
    labs = ['inspection citations', 'PBJ staffing (April to June 2026)', 'a named owner or control organization', 'a CMS chain', ('a DSHS Medicaid daily rate' if WAB else 'a state Medicaid daily rate'), 'MDS care-outcome values', 'Medicare claims outcome values', 'long-term care ombudsman data']
    H.append('<h3>How many of the ' + str(t44[0]) + ' homes each source covers</h3><table><tr><th>Source</th><th class="num">Homes</th></tr>' + ''.join(f"<tr><td>{e(l)}</td><td class='num'>{v}</td></tr>" for l, v in zip(labs[:-1], t44[1:-1])) +
         "<tr><td>long-term care ombudsman data</td><td>not held at the home level: ombudsman records are confidential by law (45 CFR 1324.11(e)); the statewide figures are in the table below</td></tr></table>")
    og = next((g for g in G if 'ombudsman' in g['required_item'].lower()), None)
    if og: H.append(f"<p class='note'>Ombudsman: not held at the home level. {e(og['why_required'].split(' [Q:')[0])}. A records request is drafted and has not been sent. The other sources are filled without it.</p>")
    ov = [x for x in CV if x['view'] == 'finding_overlap']
    fl = sorted({d for x in ov for d in x['findings']}, key=lambda d: ORDER.index(d) if d in ORDER else 99)
    size = {f['definition_id']: f['count'] for f in F}
    cnt = {tuple(sorted(x['findings'])): x['homes_in_both'] for x in ov}
    H.append('<h3>Homes that sit in two findings at once</h3><p class="note">Each box is the number of homes in both the row finding and the column finding. The shaded diagonal is the finding\'s own number of homes.</p><table class="grid"><tr><th></th>' + ''.join(f'<th class="vh">{e(SHORT.get(d, d))}</th>' for d in fl) + '</tr>')
    for a in fl:
        H.append(f'<tr><th>{e(SHORT.get(a, a))}</th>' + ''.join(f"<td class='num diag'>{size[a]}</td>" if a == b else f"<td class='num'>{cnt[tuple(sorted((a, b)))]}</td>" for b in fl) + '</tr>')
    H.append('</table>')
    mb = [x for x in CV if x['view'] == 'measure_beside_finding']
    H.append(f'<h3>Care-outcome measures beside each finding</h3><p class="note">For each finding: among its homes that have a value, how many and the median; then the same for every other {SN} home. Blanks (too few residents, or not submitted) are left out, never counted as zero. Long-stay MDS values are reported by the home; claims values marked "adjusted" come from a CMS model.</p>')
    for d in fl:
        rows = sorted((x for x in mb if x['finding'] == d), key=lambda x: (x['measure_stream'], x['measure_code']))
        H.append(f"<h4>{e(TITLE.get(d, d))}</h4><table><tr><th>Measure</th><th class='num'>Homes in the finding with a value</th><th class='num'>Median</th><th class='num'>Other homes with a value</th><th class='num'>Median</th></tr>")
        for x in rows:
            fm = lambda v: '-' if v is None else f'{v:g}'
            H.append(f"<tr><td>{e(x['measure_code'])} {e(x['measure'])}{' (CMS-adjusted)' if x['measure_stream'] == 'cms_qm_claims' else ''}</td><td class='num'>{x['homes_in_set_with_value']}</td><td class='num'>{fm(x['median_in_set'])}</td><td class='num'>{x['other_homes_with_value']}</td><td class='num'>{fm(x['median_other_homes'])}</td></tr>")
        H.append('</table>')
    MI = sorted((r for r in R.values() if r['stream'] == 'atlas_org_name_match'), key=lambda r: (r['fields']['source'], r['fields']['name_as_cms_lists'], r['fields']['event_date']))
    _mih3 = False
    if MI and EDITION == 'public':
        # v29: a record whose name and address both equal what CMS lists is shown; the rest rest on a name alone and are held back
        _LINKED = any(x['stream'] == 'name_address_link_match' for x in R.values())
        _mhb = [r for r in MI if not (_LINKED and r['record_id'] in PUB_REC)]
        HELD_NM.extend(r['record_id'] for r in _mhb)
        H.append('<h3>Public filings under the same organization names</h3>'); _mih3 = True
        H.append(f"<p class='nocopy'>{len(_mhb):,} federal records (Regulations.gov comments and FEC Schedule A rows) match an organization in these homes' ownership chains by exact name only; no official ID and no equal address ties the two records, so they are held back from this public edition. They are kept in the admin and agency edition, and move here once an official ID or an equal address ties them.</p>")
        MI = [r for r in MI if _LINKED and r['record_id'] in PUB_REC]
        if MI: H.append(f"<p class='note'>Shown below: the {len(MI):,} FEC records whose contributor name and whose street and ZIP both equal what CMS lists for the organization. That is a name and address match, not an official ID. The FEC street is not held in this bundle; the Atlas lane compared it when it read the record.</p>")
    if MI:
        if not _mih3: H.append('<h3>Public filings under the same organization names</h3>')
        H.append("<p class='note'>Organizations in these homes' ownership chains whose exact names also appear as filers in two federal public records: comments on CMS's 2023 minimum-staffing rule (Regulations.gov docket CMS-2023-0144), and FEC Schedule A records. "
                 "A matching name is a shared detail, not proof that the two records are the same organization: no official ID ties them. Each record was re-read on 2026-12-17 from the issuing agency's own API. "
                 "Commenting on a rule and giving to a political committee are lawful. Individuals are not searched or shown.</p>")
        H.append("<table><tr><th>Source</th><th>Name as the source lists it</th><th>Name as CMS lists it</th><th>Date</th><th>What the source lists</th><th class='num'>WA homes in its stack</th><th>Source row</th></tr>")
        BK = ('TRUIST BANK', 'U.S. BANK')
        for r in [r for r in MI if r['fields']['name_as_cms_lists'] not in BK]:
            f = r['fields']
            base = f.get('what_source_lists') or (f"FEC line {f['fec_line']} ({f['fec_line_label'].strip() or 'no label given'})" + (f", {f['receipt_type_desc']}" if f.get('receipt_type_desc') else '') + f", report {f['report']}, contributor {f['contributor_city_state']}")
            what = base + (f"; ${float(f['amount']):,.0f} to {f['recipient']}" if f['amount'] else '') + (f"; also shared: {f['also_shared'].replace('_', ' ')}" if f['also_shared'] else '') + (f"; note: {f['reading_note']}" if f.get('reading_note') else '')
            H.append(f"<tr><td>{e(f['source'])}</td><td>{e(f['name_as_source_lists'])}</td><td>{e(f['name_as_cms_lists'])}</td><td>{e(f['event_date'])}</td><td>{e(what)}</td><td class='num'>{e(f['wa_facilities'])}</td><td class='cite'>{e(f['record_id'])}<br>R:{S(r['record_id'])}</td></tr>")
        H.append('</table>')
        bkr = [r for r in MI if r['fields']['name_as_cms_lists'] in BK]
        if bkr:
            H.append("<p class='note'>Two of the matching names are banks (TRUIST BANK, U.S. BANK). Committees list the banks they use for loans, interest, offsets and refunds, so these rows are shown as counts by FEC's own line label only, with no amounts. Each row, with its filing link, is in the sealed bundle.</p>")
            cnt = collections.Counter((r['fields']['name_as_cms_lists'], r['fields']['fec_line'], (r['fields']['fec_line_label'] or '').strip() or 'no label given') for r in bkr)
            H.append("<table><tr><th>Name</th><th>FEC line</th><th>FEC's line label</th><th class='num'>Records</th></tr>" + ''.join(f"<tr><td>{e(n)}</td><td>{e(l)}</td><td>{e(lb)}</td><td class='num'>{c}</td></tr>" for (n, l, lb), c in sorted(cnt.items())) + '</table>')
    sc = next((x for x in CV if x['view'] == 'state_context'), None)
    if sc:
        H.append('<h3>Ombudsman complaints, statewide</h3>')
        H.append(f"<p class='note'>{e(sc['note'])} Figures by federal fiscal year, as ACL publishes them on AGID.</p>")
        els = sorted({x['element'] for x in sc['rows']}); yrs = sorted({x['federal_fiscal_year'] for x in sc['rows']})
        val = {(x['element'], x['federal_fiscal_year']): x['value'] for x in sc['rows']}
        H.append('<table><tr><th>Washington</th>' + ''.join(f"<th class='num'>{y}</th>" for y in yrs) + '</tr>' +
                 ''.join(f"<tr><td>{e(el)}</td>" + ''.join(f"<td class='num'>{(lambda v: f'{int(v):,}' if v else '-')(val.get((el, y), ''))}</td>" for y in yrs) + '</tr>' for el in els) + '</table>')
    if 'T54' in _tt:
        v = _tt['T54']
        H.append('<h3>Repeated substandard quality of care (42 CFR 488.414, 488.417(b)(2))</h3>')
        H.append(f"<p class='note'>The law requires a denial of payment for new admissions when a home is cited with substandard quality of care (SQC) on its last three consecutive standard surveys. CMS's files carry no SQC flag, so it is computed: a tag CMS marks as SQC on its List of Revised FTags, at scope and severity F, H, I, J, K or L. Status: candidate (citations later removed in dispute may still be in the file). This is a different, much narrower test than the same tag being cited three times.</p>")
        H.append(f"<table><tr><th>What</th><th class='num'>Homes</th></tr><tr><td>{SNc} homes with three standard health surveys in CMS's Inspection Dates file</td><td class='num'>{v[0]}</td></tr><tr><td>With SQC on all three</td><td class='num'>{v[1]}</td></tr><tr><td>With SQC on exactly two consecutive surveys of the three</td><td class='num'>{v[2]}</td></tr><tr><td>Nationally, homes checked / with SQC on all three / of those, with a payment denial starting on or after the third survey</td><td class='num'>{v[3]:,} / {v[4]} / {v[5]}</td></tr></table>")
    if 'T55' in _tt:
        v = _tt['T55']
        H.append('<h3>Money paid to related organizations, as the homes reported it</h3>')
        H.append(f"<p class='note'>From the Medicare cost reports (HCRIS, fiscal year 2024, Worksheet A-8-1), joined to each home by its CMS number, with no name matching. These amounts are self-reported by each home and mostly settled without audit. Medicare rules allow payments to related organizations at the related organization's cost (42 CFR 413.17), so a large amount is a record fact, not a finding of wrongdoing. Names that may be a person are withheld.</p>")
        H.append(f"<table><tr><th>What</th><th class='num'>Value</th></tr><tr><td>{SNc} cost reports / CCNs filing / Nov 2026 homes with a report</td><td class='num'>{v[0]} / {v[1]} / {v[2]}</td></tr><tr><td>Reports with a related-party line / with an allowable amount above zero</td><td class='num'>{v[3]} / {v[4]}</td></tr><tr><td>Allowable related-party cost, all reports above zero</td><td class='num'>${v[5]:,}</td></tr><tr><td>Middle value (median) per report above zero</td><td class='num'>{(f'${v[6]:,.2f}' if not isinstance(v[6], str) else e(v[6]))}</td></tr></table>")
        BT = collections.Counter((r['fields']['type_of_business'] or '(blank in the filing)').strip() for r in R.values() if r['stream'] == 'atlas_hcris_a81_relationship')
        H.append('<p class="note">Most common types of business the homes gave for their related organizations (Part B, as written):</p><table><tr><th>Type of business</th><th class="num">Lines</th></tr>' + ''.join(f"<tr><td>{e(k)}</td><td class='num'>{n}</td></tr>" for k, n in BT.most_common(12)) + '</table>')
    if 'T56' in _tt:
        n = _tt['T56']; w = [_tt['T01'], _tt['T02'], _tt['T03'], _tt['T04'], _tt['T05'], _tt['T06'], _tt['T07'], _tt['T08'], len({r['entity_id'] for r in R.values() if r['stream'] == 'cms_penalties' and r['fields']['Penalty Type'] == 'Fine'}), _tt['T09'], len({r['entity_id'] for r in R.values() if r['stream'] == 'cms_penalties' and r['fields']['Penalty Type'] == 'Payment Denial'}), _tt['T10'], _tt['T15']]
        lab = ['Homes', 'Health citations', 'Fire-safety citations', 'Penalty rows', 'Citations graded G to L', 'Homes with a G-to-L citation', 'Immediate jeopardy citations', 'Fines on record (dollars)', 'Homes fined', 'Payment denials', 'Homes with a denial', 'F600 abuse citations', 'Homes in a CMS chain']
        H.append(f'<h3>{SNc} beside the nation</h3><p class="note">The same counts over every state in the same CMS files ({SN} included). Side by side; no comparison is drawn.</p><table><tr><th>What</th><th class="num">{SNc}</th><th class="num">All states</th></tr>' +
                 ''.join(f"<tr><td>{e(l)}</td><td class='num'>{'' if a is None else (f'${a:,}' if 'dollars' in l else f'{a:,}')}</td><td class='num'>{(f'${b:,}' if 'dollars' in l else f'{b:,}')}</td></tr>" for l, a, b in zip(lab, w, n)) + '</table>')
    if 'T57' in _tt:
        v = _tt['T57']
        H.append("<h3>Owners self-declared as private equity or a REIT</h3><p class='note'>CMS's owner file carries a yes/no flag for each owner: private-equity company, REIT. The flags are self-declared and may be under-reported, and nothing here is inferred from a name. A home can have both. The counts are set side by side with their denominators; no comparison is drawn.</p>"
                 f"<table><tr><th>Owner flag</th><th class='num'>{ST} homes</th><th class='num'>of those, with a G-to-L citation</th><th class='num'>All homes, nationally</th><th class='num'>of those, with a G-to-L citation</th></tr>"
                 f"<tr><td>Private-equity company</td><td class='num'>{v[0]}</td><td class='num'>{v[1]}</td><td class='num'>{v[6]:,}</td><td class='num'>{v[7]:,}</td></tr>"
                 f"<tr><td>REIT</td><td class='num'>{v[2]}</td><td class='num'>{v[3]}</td><td class='num'>{v[8]:,}</td><td class='num'>{v[9]:,}</td></tr>"
                 f"<tr><td>Neither flag</td><td class='num'>{v[4]}</td><td class='num'>{v[5]}</td><td class='num'>{v[10]:,}</td><td class='num'>{v[11]:,}</td></tr></table>")
    if 'T58' in _tt:
        v = _tt['T58']
        H.append(f"<h3>Special Focus Facility program</h3><p class='note'>CMS's selection status, as the provider file lists it; not a finding about any home. Nationally {v[2]} homes are in the program and {v[3]} are candidates waiting for a place. In {SN}, {v[0]} home{"" if v[0] == 1 else "s"} {"is" if v[0] == 1 else "are"} in the program and {v[1]} are candidates.</p>")
    if 'T59' in _tt:
        v = _tt['T59']; CA = [r for r in R.values() if r['stream'] == 'atlas_2567_all']
        yr = collections.defaultdict(lambda: [0, 0])
        for r in CA:
            y = r['fields']['survey_date'][:4]; yr[y][1] += 1; yr[y][0] += r['fields']['covered_any'] == 'yes'
        H.append("<h3>Every inspection report the public record holds</h3><p class='note'>For every CMS health survey event in Washington in this release, whether a copy of the inspection report (CMS-2567) is held: a copy posted by WA DSHS on its public locator, or one Alexander downloaded from medicare.gov in his own browser. "
                 "A copy counts only when the same provider number and the same survey date are printed on a CMS-2567 header. A report dated near the survey, but not on it, is listed and not counted. "
                 f"{v[4]:,} of the DSHS matches were read from the PDF's own text; {v[5]:,} were read by OCR, which is labeled OCR and not checked against text. "
                 "This records which copies are held. The inspectors' words are bound to individual citations only for the 32 abuse-and-reporting surveys.</p>"
                 f"<table><tr><th>What</th><th class='num'>Survey events</th></tr><tr><td>Survey events in the release</td><td class='num'>{v[0]:,}</td></tr><tr><td>With a copy held</td><td class='num'>{v[1]:,}</td></tr><tr><td>&nbsp;&nbsp;a DSHS copy</td><td class='num'>{v[2]:,}</td></tr><tr><td>&nbsp;&nbsp;a browser copy only</td><td class='num'>{v[3]:,}</td></tr><tr><td>No copy held</td><td class='num'>{v[6]:,}</td></tr></table>"
                 "<table><tr><th>Survey year</th><th class='num'>With a copy held</th><th class='num'>Survey events</th></tr>" + ''.join(f"<tr><td>{y}</td><td class='num'>{yr[y][0]:,}</td><td class='num'>{yr[y][1]:,}</td></tr>" for y in sorted(yr)) + "</table>"
                 "<table><tr><th>Why no copy is held</th><th class='num'>Survey events</th></tr>"
                 f"<tr><td>Before the earliest report DSHS posted for that home (DSHS postings start in late 2023)</td><td class='num'>{v[7]}</td></tr>"
                 f"<tr><td>DSHS posted no report with that date for that home</td><td class='num'>{v[8]}</td></tr>"
                 f"<tr><td>After the latest report DSHS posted for that home</td><td class='num'>{v[9]}</td></tr>"
                 f"<tr><td>No report with a readable CMS-2567 header held for that home</td><td class='num'>{v[10]}</td></tr>"
                 f"<tr><td>A DSHS report dated within 10 days, not on the survey date (listed, not counted)</td><td class='num'>{v[11]}</td></tr></table>")
    if 'T60' in _tt:
        v = _tt['T60']; M3 = [r for r in R.values() if r['stream'] == 'atlas_money_v3']
        rc = collections.Counter(r['fields']['recipient_office_or_type'] for r in M3 if r['fields']['dataset'] == 'contributions')
        H.append("<h3>State campaign money and lobbying, by exact name</h3><p class='note'>Washington Public Disclosure Commission records (data.wa.gov) whose contributor or lobbying-employer name is exactly the name of an organization in a Washington home's ownership stack, or a doing-business-as name CMS itself lists for one. Every record is shared detail, not identity: an exact name is not proof that the licensed operator gave, and nothing here is a finding until an official ID ties the two records. Individual contributors, lobbyists' names and free-text memos were not kept. Giving and lobbying are lawful; they are shown as records.</p>"
                 f"<table><tr><th>What</th><th class='num'>Value</th></tr><tr><td>Records (state and federal, by exact name)</td><td class='num'>{v[0]:,}</td></tr><tr><td>State contribution records / dollars</td><td class='num'>{v[1]:,} / ${v[2]:,.2f}</td></tr><tr><td>&nbsp;&nbsp;of those, to the Washington Health Care Association PAC</td><td class='num'>{v[3]:,}</td></tr>"
                 f"<tr><td>State lobbying-employer summary rows / lobbying-firm rows</td><td class='num'>{v[4]} / {v[5]}</td></tr><tr><td>Federal (FEC) records by a CMS-listed name variant</td><td class='num'>{v[6]}</td></tr><tr><td>Stack names / listed variants with a match</td><td class='num'>{v[7]} / {v[8]}</td></tr><tr><td>Washington homes reached through the ownership stack</td><td class='num'>{v[9]}</td></tr></table>"
                 "<table><tr><th>State contributions went to</th><th class='num'>Records</th></tr>" + ''.join(f"<tr><td>{e(k.title() if k.isupper() else k)}</td><td class='num'>{n}</td></tr>" for k, n in rc.most_common()) + "</table>")
    FD = [r for r in R.values() if r['stream'] == 'atlas_fec_direction']
    if FD and EDITION == 'public':
        HELD_NM.extend(r['record_id'] for r in FD)
        H.append("<h3>Which way the federal money went (FEC lines 12 and 17)</h3><p class='note'>How to read these FEC rows, wherever they appear: "
                 "Line 17 rows are receipts: money went from the company to the committee, and in the rows held here every committee is a hybrid PAC and the money went to its non-contribution account. "
                 "Line 12 rows marked memo are a joint-fundraising share: the company gave to a joint fundraiser, which passed this share on. "
                 "Bank rows on line 17 are interest or dividends a bank paid on a committee's account, not political giving.</p>"
                 f"<p class='nocopy'>{len(FD):,} FEC rows, re-read for organizations matched by exact name only, are held back from this public edition with the records above. They are kept in the admin and agency edition.</p>"
                 f"<table><tr><th>Held back in this edition</th><th class='num'>Rows</th></tr><tr><td>FEC rows for organizations matched by exact name</td><td class='num'>{len(FD):,}</td></tr></table>")
        FD = []
    if FD:
        H.append("<h3>Which way the federal money went (FEC lines 12 and 17)</h3><p class='note'>Re-read from the FEC for the rows the outside review asked about. "
                 "Line 17 rows are receipts: money went from the company to the committee, and here every committee is a hybrid PAC and the money went to its non-contribution account. "
                 "Line 12 rows marked memo are a joint-fundraising share: the company gave to a joint fundraiser, which passed this share on. "
                 "Bank rows on line 17 are interest or dividends a bank paid on a committee's account, not political giving.</p>"
                 "<table><tr><th>Organization, as FEC lists it</th><th>Committee</th><th>Line</th><th>Receipt type, as FEC lists it</th><th class='num'>Amount</th><th>Date</th></tr>" +
                 ''.join(f"<tr><td>{e(r['fields'].get('name', ''))}</td><td>{e(r['fields'].get('committee_name', ''))}<br><span class='cite'>{e(r['fields'].get('committee_type_full', ''))}</span></td><td>{e(str(r['fields'].get('line_number', '')))}{' (memo)' if r['fields'].get('memo_code') == 'X' else ''}</td><td>{e(r['fields'].get('receipt_type_full', '') or '')}</td><td class='num'>${float(r['fields'].get('amount') or 0):,.0f}</td><td>{e(str(r['fields'].get('date', '')))}</td></tr>" for r in sorted(FD, key=lambda r: (str(r['fields'].get('line_number')), r['fields'].get('name', '')))) + "</table>")
    if 'T61' in _tt and WAB:
        NV = {(int(r['fields']['federal_fiscal_year']), r['fields']['attribute_name']): str(r['fields']['value']).replace(',', '') for r in R.values() if r['stream'] == 'acl_nors_state' and r['fields']['geography'] == 'Washington'}
        cm = {y: (a, b) for y, a, b in _tt['T61']}
        ys = sorted({y for y, _ in NV} | set(cm))
        fmt = lambda x: f"{int(x):,}" if x not in (None, '') else '–'
        H.append("<h3>Ombudsman complaints beside abuse and reporting citations, by federal fiscal year</h3><p class='note'>Side by side only. The ombudsman program's figures (NORS, Washington, nursing facilities) and CMS's F600 abuse and F609 reporting citations count different things: a complaint is not a citation, and one complaint can involve several people or none. No rate or comparison is drawn. NORS is published through FFY 2024. The CMS file holds each home's recent survey cycles only, so years before 2023 are thin or absent on that side. A dash means the source holds no figure for that year.</p>"
                 "<table><tr><th>Federal fiscal year</th><th style='white-space:normal;text-align:right'>Ombudsman: nursing-facility complaints</th><th style='white-space:normal;text-align:right'>Ombudsman: abuse, gross neglect, exploitation</th><th style='white-space:normal;text-align:right'>Ombudsman: referred to licensing</th><th style='white-space:normal;text-align:right'>CMS: F600 citations</th><th style='white-space:normal;text-align:right'>CMS: F609 citations</th></tr>" +
                 ''.join(f"<tr><td>{y}</td><td class='num'>{fmt(NV.get((y, 'NF_TotalComplaints')))}</td><td class='num'>{fmt(NV.get((y, 'NF_A_Total')))}</td><td class='num'>{fmt(NV.get((y, 'NF_ReferralAgencyType_License_Cnt')))}</td><td class='num'>{fmt(cm[y][0]) if y in cm else '–'}</td><td class='num'>{fmt(cm[y][1]) if y in cm else '–'}</td></tr>" for y in ys) + "</table>")
    if 'T62' in _tt:
        v = _tt['T62']; N9 = [x for x in R.values() if x['stream'] == 'atlas_990']
        if EDITION == 'public':
            # every 990 row rests on an exact-name match (CMS publishes no EIN): spine rows are marked admin/name_only;
            # rows held off WA homes are not in the spine but rest on the same kind of match, so they are held back too.
            _h = [x for x in N9 if x['record_id'] in ADM_REC or x['fields'].get('held_off_wa_homes')]; HELD_REC.extend(x['record_id'] for x in _h)
            N9 = [x for x in N9 if x['record_id'] not in set(HELD_REC)]
        byein = collections.defaultdict(list)
        for x in N9: byein[x['fields']['ein']].append(x['fields'])
        rows = []
        for ein, fs in sorted(byein.items(), key=lambda kv: kv[1][0]['irs_name'].upper()):
            last = max(fs, key=lambda f: f['tax_period'])
            held = last['held_off_wa_homes']
            rows.append(f"<tr><td>{e(last['irs_name'])}<br><span class='cite'>EIN {e(ein)}; IRS address {e(last['irs_city'])}, {e(last['irs_state'])}</span></td><td>{e(held) if held else e(last['wa_facilities']) + ' WA home(s) via the ownership stack'}</td><td class='num'>{min(f['tax_year'] for f in fs)}–{max(f['tax_year'] for f in fs)}</td><td class='num'>{last['tax_year']}</td><td class='num'>${int(last['total_revenue'] or 0):,}</td><td class='num'>${int(last['total_functional_expenses'] or 0):,}</td><td class='num'>${int(last['officer_compensation_total'] or 0):,}</td></tr>")
        H.append("<h3>Nonprofit owners' own IRS filings (Form 990)</h3><p class='note'>For organizations CMS marks nonprofit in a Washington home's ownership stack: the figures each organization reported to the IRS, as ProPublica's Nonprofit Explorer republishes them, matched by exact name. CMS publishes no EIN, so no row is tied by an official ID. " + ("Where the mailing address the IRS master file lists for the EIN also equals an address CMS lists for the organization, the filing is shown as a name and address match, which is still not an official ID; the rest are shared detail, not identity. " if 'T78' in _tt else "Every row is shared detail, not identity. ") +
                 f"{v[0]} filings for {v[1]} EINs, tax years {v[2]}–{v[3]}. {v[5]} filings ({v[6]} EINs) are held off Washington homes: the IRS state differs from the state CMS lists, or CMS lists none and the IRS address is outside Washington; they stay listed below with the reason. "
                 + ("Officer compensation is the single total on the 990; the people each organization's latest filing names are listed in the next section. " if 'T81' in _tt else "Officer compensation is the single total on the 990; no names are kept. ") + "Listed alphabetically; no ranking, and nothing here is a finding.</p>"
                 + (f"<p class='nocopy'>{len(HELD_REC):,} of these filings rest only on a shared name (no official ID and no equal address ties the IRS filer to the CMS-listed organization), or are held off Washington homes, so they are held back from this public edition. They are kept in the admin and agency edition, and move here once an official ID or an equal address ties them.</p>" if EDITION == 'public' and HELD_REC else '') +
                 ("<table class='small'><tr><th>Organization, as the IRS lists it</th><th>Tied to</th><th style='white-space:normal;text-align:right'>Tax years held</th><th style='white-space:normal;text-align:right'>Latest year</th><th style='white-space:normal;text-align:right'>Revenue</th><th style='white-space:normal;text-align:right'>Functional expenses</th><th style='white-space:normal;text-align:right'>Officer compensation total</th></tr>" + ''.join(rows) + "</table>" if rows else
                  f"<table class='small'><tr><th>Held back in this edition</th><th class='num'>Filings</th></tr><tr><td>IRS filings matched to an owner by exact name</td><td class='num'>{len(HELD_REC):,}</td></tr></table>"))
    if 'T81' in _tt:
        v = _tt['T81']; PP = sorted((x for x in R.values() if x['stream'] == 'irs_990_person_as_filed'), key=lambda x: (x['fields']['ein'], x['fields']['part'], int(x['fields']['line'])))
        _sprows = collections.defaultdict(list)
        for x in J('spine'):
            if x['record_id'] in R and R[x['record_id']]['stream'] == 'irs_990_person_as_filed': _sprows[R[x['record_id']]['fields']['ein']].append(x)
        _heldpp = [x for x in PP if x['record_id'] not in PUB_REC] if EDITION == 'public' else []
        HELD_PP.extend(x['record_id'] for x in _heldpp)
        if EDITION == 'public': PP = [x for x in PP if x['record_id'] in PUB_REC]
        byorg = collections.defaultdict(list)
        for x in PP: byorg[x['fields']['ein']].append(x['fields'])
        def _amt(a): return ('$' + format(int(float(a)), ',')) if (a or '').strip() not in ('', '0', '0.0') else '0'
        blocks = []
        for ein, fs in sorted(byorg.items(), key=lambda kv: kv[1][0]['organization'].upper()):
            f0 = fs[0]
            pub_h = sorted({x['entity_id'] for x in _sprows[ein] if x['visibility'] == 'public'}); adm_h = sorted({x['entity_id'] for x in _sprows[ein] if x['visibility'] == 'admin'})
            tie = ('Held off Washington homes: ' + e(f0['held_off_wa_homes'])) if f0['held_off_wa_homes'] else \
                  '; '.join(t_ for t_ in (('By name and address (not an official ID): ' + ', '.join(e(E.get(c, c)) + ' (' + c + ')' for c in pub_h)) if pub_h else '',
                                           ('By name only: ' + ', '.join(e(E.get(c, c)) + ' (' + c + ')' for c in adm_h)) if adm_h and EDITION == 'admin' else '') if t_)
            blocks.append(f"<h4>{e(f0['organization'])}</h4><p class='cite'>EIN {e(ein)}; IRS Form {e(f0['form'])}, {e(f0['part'])}; tax period ending {e(f0['tax_period_end'])}; IRS e-file object {e(f0['irs_object_id'])}. The organization's tie to homes: {tie}.</p>"
                          "<table class='small'><tr><th>Name, as filed</th><th>Title, as filed</th><th style='white-space:normal;text-align:right'>Hours a week</th><th style='white-space:normal;text-align:right'>Pay from the organization</th><th style='white-space:normal;text-align:right'>Pay from related organizations</th><th style='white-space:normal;text-align:right'>Other pay</th></tr>" +
                          ''.join(f"<tr><td>{e(f['name_as_filed'])}</td><td>{e(f['title_as_filed'])}</td><td class='num'>{e(f['hours_per_week'])}</td><td class='num'>{_amt(f['D_reportable_comp_org'])}</td><td class='num'>{_amt(f['E_reportable_comp_related'])}</td><td class='num'>{_amt(f['F_other_comp'])}</td></tr>" for f in fs) + "</table>")
        H.append("<h3>Board members and officers, as each nonprofit owner's Form 990 names them</h3><p class='note'>The officers, directors, trustees and key employees each organization listed on its latest Form 990 (Part VII; Part IV on a 990-EZ), read from the IRS's own electronic filing. "
                 f"{v[0]} people rows at {v[1]} organizations. The filing itself ties each person to the organization. The organization is tied to a home only by its name, or by its name and address, never by an official ID, so a person here is tied to a home no more firmly than the organization is. "
                 f"{v[9]} rows reach {v[13]} homes through a name and address match; {v[10]} rest on a name alone; {v[6]} people at {v[7]} organizations are held off Washington homes. "
                 "Each amount is what the filing reports for that person for that year, as filed; nothing is added up and no one is ranked. People are listed in the order the filing lists them. Being listed is not a finding about anyone. "
                 f"On {v[14]} occasions a name here contains the first and last name of a person CMS lists at the same home; those pairs are counted and not joined, because a shared name is not the same person.</p>"
                 + (f"<p class='nocopy'>{len(_heldpp):,} of these people rows belong to organizations tied to a home only by a shared name, or held off Washington homes, so they are held back from this public edition. They are kept in the admin and agency edition, and move here once an official ID or an equal address ties the organization.</p>" if _heldpp else '')
                 + ''.join(blocks))
    if 'T63' in _tt:
        v = _tt['T63']; LN = sorted({x['fields']['name'] for x in R.values() if x['stream'] == 'atlas_leie_name_match'})
        H.append(f"<h3>Federal exclusion list (HHS OIG)</h3><p class='note'>The HHS Inspector General's list of people and businesses barred from Medicare and Medicaid (LEIE, current exclusions only), checked against every CMS nursing-home enrollment and owner in the country. "
                 f"By NPI: {v[1]} of {v[0]:,} enrollment NPIs are on the list. By exact business name: {v[2]} names are shared by {v[3]} owner rows, all in other states than the excluded party" + (f" ({e('; '.join(LN))})" if EDITION == 'admin' else " (the names are in the admin and agency edition, because a shared name alone is not the same party)") + f"; in {SN}, {v[4]}. "
                 "A shared name is not the same party. People are not name-matched. Reinstated parties and past exclusions are not on the current list, so this says nothing about them."
                 + (f" For the explorer's exclusions spine, the {_tt['T68'][0]} NPIs these {SN} homes hold were checked against the current list by exact NPI: {_tt['T68'][1]} are on it. A 0 means not currently excluded, not never excluded."
                    + (f" The {_tt['T68'][3]} owner rows matched only by business name stay shared detail, not identity" + (" (in the admin and agency edition)." if EDITION == 'public' else ".") if _tt['T68'][3] else '') if 'T68' in _tt else '') + "</p>")
    if 'T64' in _tt:
        v = _tt['T64']; SP = [x['fields'] for x in R.values() if x['stream'] == 'cms_sff_posting' and x['fields']['state'] == ST]
        H.append(f"<h3>Special Focus Facility posting, November 2026</h3><p class='note'>CMS's own posting (the PDF is the record): CMS picks a small number of homes for extra inspections. This is CMS's selection status, not a finding about any home. "
                 f"Nationally: {v[4]} current, {v[5]} graduated, {v[6]} no longer in Medicare or Medicaid, {v[7]} candidates. {SNc}: {v[0]} current, {v[1]} graduated, {v[2]} no longer participating, {v[3]} candidates.</p>"
                 "<table class='small'><tr><th>Table</th><th>CCN</th><th>Home, as CMS lists it</th><th>City</th></tr>" +
                 ''.join(f"<tr><td>{e(f['table'])}</td><td>{e(f['ccn'])}</td><td>{e(f['name'])}</td><td>{e(f['city'])}</td></tr>" for f in sorted(SP, key=lambda f: (f['table'], f['ccn']))) + "</table>")
    _PAY = {x['entity_id']: x['fields']['TOT_MDCR_PYMT_AMT'] for x in R.values() if x['stream'] == 'cms_pac_puf_snf'}
    _HASPAY = any(t['id'] == 'T75' for t in man['totals'])
    _PAYNOTE = (" The column 'Medicare paid FY2024 $' is what CMS's claims file says Medicare paid that home for fiscal year 2024, exactly as filed: Original Medicare only, not Medicare Advantage, not Medicaid, and a different record from the cost report. Nothing in it is added up. 'not in this file' means CMS's file has no row for that home; it does not mean zero." if _HASPAY else '')
    H.append('<h3>Home by home</h3><p class="note">A selection of the cells; the full table, with every measure and the source rows for every cell, is in data/cross_vector.json inside the sealed bundle. A dash means the source holds nothing for that home; the reason is in the bundle.' + _PAYNOTE + '</p>')
    COLS = [('citations', 'citations graded G to L', 'G–L'), ('citations', 'immediate jeopardy', 'IJ'), ('citations', 'F600', 'F600'), ('staffing', 'days with residents and under 8', 'RN <8 h days'),
            ('staffing', 'reported total nurse', 'Nurse h/day'), ('staffing', 'CMS case-mix expected', 'Expected h/day'), ('ownership', 'CMS chain', 'Chain'),
            ('money', 'fines on record', 'Fines $'), ('money', 'DSHS Medicaid daily rate' if WAB else 'state Medicaid daily rate', 'Medicaid $/day'), ('care outcomes', '410 ', 'Falls w/ major injury %'),
            ('care outcomes', '479 ', 'Pressure ulcers %'), ('care outcomes', '551 ', 'Hospitalizations /1000 days')]
    _PI = 9 if _HASPAY else None   # the payment column sits right after 'Medicaid $/day'
    _W = (6, 12, 3.5, 3, 3.5, 4.5, 4.5, 4.5, 10, 6.5, 5.5, 8.5, 4.5, 4.5, 5, 14) if _HASPAY else (6, 13, 3.5, 3, 3.5, 4.5, 4.5, 4.5, 11, 6.5, 5.5, 4.5, 4.5, 5, 20.5)
    _TH = [f'<th>{e(c[2])}</th>' for c in COLS]
    if _HASPAY: _TH.insert(_PI, '<th>Medicare paid FY2024 $</th>')
    H.append('<table class="small homes"><colgroup>' + ''.join(f'<col style="width:{w}%">' for w in _W) + '</colgroup><tr><th>CCN</th><th>Home</th>' + ''.join(_TH) + '<th>In findings</th></tr>')
    for x in sorted((x for x in CV if x['view'] == 'home'), key=lambda x: x['name_as_listed'].lower()):
        tds = []
        for vec, start, _ in COLS:
            c = next((c for c in x['cells'] if c['vector'] == vec and c['field'].startswith(start)), None)
            v = c['value'] if c else None
            if c and not c['record_ids'] and v == 0: v = 0
            elif c and not c['record_ids']: v = None
            def _num(v):
                try: return f'{float(v):,.2f}'
                except (TypeError, ValueError): return e(str(v))
            tds.append('-' if v is None else (f'{v:,}' if isinstance(v, int) else _num(v)))
        if _HASPAY:
            _pv = _PAY.get(x['entity_id'])
            tds.insert(_PI, 'not in this file' if _pv is None else (f'<span style="white-space:nowrap">{int(_pv):,}</span>' if _pv.isdigit() else e(_pv)))
        H.append(f"<tr><td>{e(x['entity_id'])}</td><td>{e(x['name_as_listed'])}</td>" + ''.join(f'<td>{t}</td>' for t in tds) + f"<td>{e('; '.join(SHORT.get(d, d) for d in x['in_findings']))}</td></tr>")
    H.append('</table></div>')

_OI = [x for x in R.values() if x['stream'] == 'cms_snf_owner_individuals']
if _OI:
    v = next(t['value'] for t in man['totals'] if t['id'] == 'T65')
    H.append('<div class="finding"><h2>Who CMS lists as owners, officers and controllers, home by home</h2>'
             f"<p class='note'>The people each home disclosed to Medicare, named exactly as CMS publishes them in its owner file (release 2026-11-12), with CMS's own role wording (ADP is CMS's abbreviation, kept as printed), title, percentage and date. One entry per CMS person ID. "
             f"{v[0]:,} rows name {v[1]:,} people across {v[2]} homes; {v[4]} people hold a direct or indirect ownership interest at {v[5]} homes. In {v[6]} rows CMS gives no name, and those are shown as CMS left them. "
             "Each person is tied to a home only through the home's Medicare enrollment and CMS's own ID for that person, never by name. CMS publishes no address for them. "
             "This is CMS's disclosure list, not a finding about any person. Organizations in the same stacks are in the vectors table and the sealed files.</p>"
             "<table class='small'><tr><th>CCN</th><th>Home, as CMS lists it</th><th>People CMS lists (role, percentage, since)</th></tr>")
    _hn = {x['entity_id']: x['fields']['Provider Name'] for x in R.values() if x['stream'] == 'cms_provider_info'}
    byh = collections.defaultdict(lambda: collections.defaultdict(list))
    for x in _OI:
        f = x['fields']
        nm = ' '.join(t for t in (f['FIRST NAME - OWNER'], f['MIDDLE NAME - OWNER'], f['LAST NAME - OWNER']) if t.strip()) or '(no name given by CMS)'
        pct = f['PERCENTAGE OWNERSHIP']; pct = '' if pct in ('', '0', '0.00', '0.0') else f', {pct}%'
        ttl = f" ({f['TITLE - OWNER'].strip()})" if f['TITLE - OWNER'].strip() else ''
        byh[x['entity_id']][(f['ASSOCIATE ID - OWNER'], nm)].append(f"{f['ROLE TEXT - OWNER']}{ttl}{pct}, since {f['ASSOCIATION DATE - OWNER']}")
    for c in sorted(byh, key=lambda c: _hn.get(c, c).lower()):
        ppl = '; '.join(f"<b>{e(nm)}</b> ({e(' / '.join(sorted(set(rs))))})" for (_a, nm), rs in sorted(byh[c].items(), key=lambda kv: (kv[0][1] == '(no name given by CMS)', kv[0][1], kv[0][0])))
        H.append(f"<tr><td>{e(c)}</td><td>{e(_hn.get(c, ''))}</td><td>{ppl}</td></tr>")
    H.append('</table></div>')

_ROS = {x['entity_id'] for x in R.values() if x['stream'] == 'cms_provider_info'}
_RPF = sorted((x for x in R.values() if x['stream'] == 'hcris_a81_related_party_as_filed' and x['entity_id'] in _ROS), key=lambda x: (x['entity_id'], int(x['fields']['line']) if x['fields']['line'].isdigit() else 0, x['record_id']))
if _RPF:
    v = next(t['value'] for t in man['totals'] if t['id'] == 'T76')
    _hn2 = {x['entity_id']: x['fields']['Provider Name'] for x in R.values() if x['stream'] == 'cms_provider_info'}
    H.append('<div class="finding"><h2>Related parties each home named on its own cost report</h2>'
             f"<p class='note'>Medicare's cost report asks each home to list the organizations it is related to by ownership or control, and who holds the interest (Worksheet A-8-1, fiscal year 2024). These are the names exactly as each home wrote them: {v[0]} rows at {v[1]} homes; {v[3]} name a related organization and {v[2]} name who holds the interest; {v[4]} name neither. "
             "Because the name is in the home's own filing, it is shown here in full. A related party is a disclosure the form asks for, not a finding about anyone. Percentages are as filed.</p>"
             "<table class='small'><tr><th>CCN</th><th>Home, as CMS lists it</th><th>Who holds the interest, as filed</th><th>Related organization, as filed</th><th>Type of business, as filed</th><th>% in home</th><th>% in related org</th></tr>")
    for x in _RPF:
        f = x['fields']
        H.append(f"<tr><td>{e(x['entity_id'])}</td><td>{e(_hn2.get(x['entity_id'], ''))}</td><td>{e(f['interest_holder_as_filed']) or '-'}</td><td>{e(f['related_org_as_filed']) or '-'}</td><td>{e(f['type_of_business_as_filed']) or '-'}</td><td>{e(str(f['pct_ownership_in_provider']))}</td><td>{e(str(f['pct_ownership_in_related_org']))}</td></tr>")
    H.append('</table></div>')
if any(t['id'] == 'T77' for t in man['totals']):
    v = next(t['value'] for t in man['totals'] if t['id'] == 'T77')
    _LL = sorted((x for x in R.values() if x['stream'] == 'leie_person_name_lead'), key=lambda x: (x['fields']['cms_last_name'], x['fields']['cms_first_name'], x['fields']['list_state'], x['record_id']))
    H.append('<div class="finding"><h2>People CMS lists, checked by name against the federal exclusion list</h2>'
             f"<p class='note'>The {v[0]} people CMS lists for these homes were checked against the HHS Inspector General's list of people currently excluded from federal health programs. {v[1]} have a first and last name to check. "
             f"{v[2]} list rows share a first and last name with {v[3]} of them; {v[4]} of those rows are from this state, and a middle name could be compared on {v[5]}. "
             "A shared name is not the same person. CMS publishes no birth date or address for the people it lists, so none of these can be confirmed from these files. Each one is a lead to check, never an exclusion finding. "
             "The check by official provider number, which does prove identity, found none (see the exclusion list section).</p>")
    if EDITION == 'admin' and _LL:
        H.append("<table class='small'><tr><th>Person, as CMS lists</th><th>CMS person ID</th><th>Homes</th><th>Name on the list</th><th>List state</th><th>Exclusion type</th><th>Exclusion date</th><th>Middle name compared</th></tr>")
        for x in _LL:
            f = x['fields']
            H.append(f"<tr><td>{e(' '.join(t for t in (f['cms_first_name'], f['cms_middle_name'], f['cms_last_name']) if t))}</td><td>{e(f['cms_associate_id_owner'])}</td><td>{e(f['cms_homes'].replace(';', ', '))}</td>"
                     f"<td>{e(' '.join(t for t in (f['list_first_name'], f['list_middle_name'], f['list_last_name']) if t))}</td><td>{e(f['list_state'])}</td><td>{e(f['list_exclusion_type'])}</td><td>{e(f['list_exclusion_date'])}</td><td>{'yes' if f['middle_name_compared'] else 'no'}</td></tr>")
        H.append('</table>')
    elif _LL:
        H.append(f"<p class='note'>The {v[2]} rows are in the admin and agency edition, because each rests on a name alone. A link is shown publicly when an official ID, or a name together with an address, ties it.</p>")
    H.append('</div>')
if 'T78' in _tt:
    v = _tt['T78']; w = _tt.get('T79')
    _LMr = [x for x in R.values() if x['stream'] == 'name_address_link_match']
    _hn3 = {x['entity_id']: x['fields']['Provider Name'] for x in R.values() if x['stream'] == 'cms_provider_info'}
    def _kind(m):
        s_ = R[m['fields']['source_record_id']]
        if s_['stream'] == 'atlas_990': return 'IRS Form 990 filing (address from the IRS master file)'
        if s_['stream'] == 'atlas_org_name_match': return 'FEC contribution record (street not held; compared by the Atlas lane)'
        return 'Washington PDC ' + ('lobbying record' if 'lobby' in s_['fields'].get('dataset', '') else 'contribution record')
    H.append('<div class="finding"><h2>Links by the same name and the same address</h2>'
             "<p class='note'>Some records are tied to a home's owners by an official ID. Others share only a name. Between the two sits a third kind: the same name and the same address in both records. "
             "Under the rule set on 2026-12-21, a name and address match is shown publicly and labeled as that; a name alone stays in the admin and agency edition. A name and address match is not an official ID, and it is not proof that the two records are the same organization or person. "
             "An address counts as equal when the street line and 5-digit ZIP are the same as written (or the PO box number and ZIP), or when they are the same after postal standardizing only: a suite or unit dropped, STREET written ST, WEST written W, FIRST written 1ST. "
             "A name is never standardized. A ZIP alone, a city, or an employer's name is not an address.</p>"
             f"<table><tr><th>What was compared</th><th class='num'>Records</th><th class='num'>Equal as written</th><th class='num'>Equal after postal standardizing</th><th class='num'>Name only</th></tr>"
             f"<tr><td>Washington PDC contribution and lobbying records filed under an owner organization's name ({v[4]} more list only the lobbying firm's address, {v[5]} list none)</td><td class='num'>{v[0]:,}</td><td class='num'>{v[1]:,}</td><td class='num'>{v[2]:,}</td><td class='num'>{v[3]:,}</td></tr>"
             f"<tr><td>IRS Form 990 filings under a nonprofit owner's name</td><td class='num'>{v[6]:,}</td><td class='num'>{v[7]:,}</td><td class='num'>{v[8]:,}</td><td class='num'>{v[9]:,}</td></tr></table>"
             f"<p class='note'>One organization can sit in several homes' ownership stacks, so one record can make several links: {v[14]:,} links in all, {v[15]:,} shown publicly ({v[17]:,} of them through a standardized street) and {v[16]:,} name only. "
             "Each link has its own record in the sealed bundle, carrying both names and both addresses exactly as each source lists them, so the comparison can be redone from that record alone.</p>")
    grp = collections.defaultdict(lambda: [set(), set()])
    for m in _LMr:
        f = m['fields']
        if f['visibility'] != 'public': continue
        k = (f['name_as_cms_lists'], _kind(m), f['source_street_as_listed'] or '(not held)', f['source_zip_as_listed'], f['cms_street_as_listed'], f['cms_zip_as_listed'], f['also_shared'])
        grp[k][0].add(f['source_record_id']); grp[k][1].add(m['entity_id'])
    H.append("<table class='small'><tr><th>Organization, as CMS lists it</th><th>Other record</th><th>Address in the other record, as listed</th><th>Address CMS lists</th><th>Equal</th><th class='num'>Records</th><th class='num'>Homes</th></tr>")
    for k in sorted(grp):
        H.append(f"<tr><td>{e(k[0])}</td><td>{e(k[1])}</td><td>{e(k[2])} {e(k[3])}</td><td>{e(k[4])} {e(k[5])}</td><td>{'after postal standardizing' if k[6] == 'street_and_zip_standardized' else 'as written'}</td><td class='num'>{len(grp[k][0])}</td><td class='num'>{len(grp[k][1])}</td></tr>")
    H.append('</table><p class="note">Listed alphabetically. Giving and lobbying are lawful; these are records, not findings.</p></div>')
    if w:
        _LDr = sorted((x for x in R.values() if x['stream'] == 'owner_person_donation_lead'), key=lambda x: (x['fields']['cms_last_name'], x['fields']['cms_first_name'], x['fields']['date'], x['record_id']))
        H.append('<div class="finding"><h2>Political contributions filed under the name of a person CMS lists</h2>'
                 f"<p class='note'>CMS names the people who own, direct or manage these homes. The Atlas lane read Washington PDC contributions and FEC individual contributions (2022 to 2026 cycles) filed under the same first and last name: {w[0]:,} PDC rows and {w[2]:,} FEC rows. "
                 "A shared name is not the same person, and common names match many strangers. So only rows with something more in common are carried here: "
                 f"{w[4]:,} rows ({w[1]:,} PDC, {w[3]:,} FEC) for {w[5]} people at {w[6]} homes, where the contributor's employer, street or ZIP also matches something CMS lists. The other {w[13]:,} rows share a name and nothing else; they are counted and not carried. "
                 f"{w[7]} rows are shown publicly, for {w[9]} people: in each, the contributor's street and ZIP equal an address CMS lists for a home or owner organization that person is listed on ({w[8]} of them after postal standardizing). That is a name and address match, not an official ID; CMS lists no address for the person. "
                 f"The rest are leads by name: {w[10]} tied by an employer equal to a CMS organization name, {w[11]} by an employer that contains one, and the others by ZIP alone. An employer or a ZIP is not an address. "
                 "A lawful contribution is a record, not wrongdoing. Amounts are as filed, one row at a time; nothing is added up per person.</p>")
        def _ldrow(x, adm):
            f = x['fields']
            return (f"<tr><td>{e(f['cms_first_name'] + ' ' + f['cms_last_name'])}<br><span class='cite'>CMS person ID {e(f['cms_associate_id_owner'])}; home {e(f['tie_ccn'][:6])} {e(_hn3.get(f['tie_ccn'][:6], ''))}</span></td><td>{e(f['contributor_name_as_listed'])}"
                    + (f"<br><span class='cite'>{e(f['contributor_street_as_listed'])}, {e(f['contributor_city'])} {e(f['contributor_zip'])}; CMS lists {e(f['cms_street_as_listed'])} {e(f['cms_zip_as_listed'])}</span>" if f['contributor_street_as_listed'] else '') + "</td>"
                    f"<td>{e(f['recipient'])}</td><td>{e(f['date'])}</td><td class='num'>${e(f['amount'])}</td><td>{e('PDC' if f['source'].startswith('pdc') else 'FEC')}</td>"
                    + (f"<td>{e(f['atlas_tie_detail'])}</td>" if adm else f"<td>{'after postal standardizing' if f['also_shared'] == 'street_and_zip_standardized' else 'as written'}</td>") + "</tr>")
        _pubL = [x for x in _LDr if x['fields']['visibility'] == 'public']; _admL = [x for x in _LDr if x['fields']['visibility'] != 'public']
        H.append("<table class='small'><tr><th>Person, as CMS lists</th><th>Contributor, as the filing lists</th><th>Recipient</th><th>Date</th><th class='num'>Amount, as filed</th><th>Source</th><th>Address equal</th></tr>" + ''.join(_ldrow(x, False) for x in _pubL) + '</table>')
        if EDITION == 'admin' and _admL:
            H.append("<h3>Leads by name (admin and agency edition)</h3><p class='note'>Each row shares a name with a person CMS lists, plus the tie shown. None is an identification.</p>"
                     "<table class='small'><tr><th>Person, as CMS lists</th><th>Contributor, as the filing lists</th><th>Recipient</th><th>Date</th><th class='num'>Amount, as filed</th><th>Source</th><th>Tie, as the Atlas lane states it</th></tr>" + ''.join(_ldrow(x, True) for x in _admL) + '</table>')
        elif _admL:
            HELD_LD.extend(x['record_id'] for x in _admL)
            H.append(f"<p class='nocopy'>{len(_admL):,} leads rest on a name plus an employer or ZIP, not an address, so they are held back from this public edition. They are kept in the admin and agency edition.</p>")
        H.append('</div>')
_IQ = [q['quote_text'] for q in Q.values() if q.get('quote_kind') == 'inspection_report_text']
if _IQ:
    _rooms = sum(len(re.findall(r'\b[Rr]oom\s+#?\d+', t)) for t in _IQ)
    H.append("<div class='box'><b>Witness check.</b> Every inspector passage in the bundle (" + f"{len(_IQ):,}" + ") was scanned before sealing for an honorific with a name, a phone number, an email address, a date of birth, and wording that would single out one staff member who reported. None was found. "
             "People appear only under the report's own labels (Resident 1, Staff E). Room numbers appear " + str(_rooms) + " times, exactly as CMS printed them; they are kept because the text is quoted verbatim. "
             "Caregivers who report abuse are protected from retaliation under RCW 74.34.180; the identity of a whistleblower who complains in good faith to DSHS is kept confidential under the same section, and the long-term care ombuds keeps the identities of complainants, witnesses and residents confidential (RCW 43.190.110). Both sections read on app.leg.wa.gov 2026-12-18. This is a pointer, not legal advice.</div>")
H.append('<div class="finding"><h2>What is missing, and what it holds back</h2><ul>')
for g in sorted(G, key=lambda g: g['gap_type']):
    blocks = [TITLE.get(next((f['definition_id'] for f in F if f['finding_id'] == b), ''), b) for b in g['blocks']]
    H.append(f"<li><b>{e(g['required_item'])}.</b> {e(g['why_required'])}. <i>Holds back:</i> {e('; '.join(blocks))}."
             + (f" <i>Usually comes from:</i> {e(g['where_it_usually_comes_from'])}." if g['where_it_usually_comes_from'] else '') + '</li>')
H.append('</ul><p>No contradictions are recorded. A contradiction needs passages from two different documents that conflict; none were found.</p>')
H.append('<h2>Sources</h2><table><tr><th>File</th><th>From</th><th>Release</th><th>Fingerprint (sha256)</th></tr>')
for doc in sorted(D, key=lambda x: x['file_name']):
    H.append(f"<tr><td>{e(doc['file_name'])}</td><td>{e(doc['source_party'])}</td><td>{e(doc['release'])}</td><td class='mono'>{doc['doc_id']}</td></tr>")
H.append('</table>')
H.append('<h2>How to check this yourself</h2><ol>'
         f'<li>Get the {len(D)} source files listed above (each from its address, or from the lane that made it); each must match its fingerprint.</li>'
         '<li>Run the bundle builder on them. It must produce the same seal, byte for byte.</li>'
         '<li>Run the checker. All twelve end checks must pass. The answer-key grade for this bundle is in key-grade-result.txt beside it; this view does not restate it, so it cannot go stale.</li></ol>'
         f'<p class="note">Made from sealed bundle {seal}. This readable view is not part of the seal.</p></div>')
H.append('</body></html>')
_nadm = sum(1 for q in Q.values() if q.get('visibility') == 'admin')
_N_EXCL_NM = sum(1 for x in J('records_spine') if x.get('visibility') == 'admin' and x.get('visibility_reason') == 'name_only' and x.get('stream') == 'atlas_leie_name_match') if os.path.exists(os.path.join(B, 'data', 'records_spine.json')) else 0
if EDITION == 'public' and not HELD and not (HELD_REC or HELD_NM or HELD_LD):
    _ed = ("<p class='edition'><b>Public edition.</b> This edition leaves out anything that rests on a single piece of evidence, and says so where it does. "
           + (f"Left out: the business names on {_N_EXCL_NM} federal exclusion-list rows that match an owner only by exact name (in each, the owner is in a different state from the excluded party), because a shared name alone is not the same party; the names are in the admin and agency edition. " if _N_EXCL_NM else "")
           + "Nothing else in this bundle rests on a single piece of evidence, so everything else prints the same in both editions.</p>")
elif EDITION == 'public':
    _ed = (f"<p class='edition'><b>Public edition.</b> This edition leaves out anything that rests on a single piece of evidence, and marks each place with a count and the reason. "
           f"Left out: {len(set(HELD)):,} inspector passages read only by OCR (machine reading of a scanned image), in {len(HELD):,} places (a passage can sit under two findings), because OCR text can't be checked word for word against its source; "
           f"and {len(HELD_REC) + len(HELD_NM):,} records that match an owner only by exact name ({len(HELD_REC):,} IRS filings, {len(HELD_NM):,} federal filing records), because no official ID ties them" + (f", and {len(HELD_LD):,} contribution leads that share a person's name plus an employer or ZIP, not an address" if HELD_LD else '') + (f", and {len(HELD_PP):,} Form 990 people rows whose organization is tied to a home only by a shared name or is held off Washington homes" if HELD_PP else '') + ". "
           "All of them are kept, labeled, in the admin and agency edition. A passage moves into this edition once its text is read from a checkable copy, and a record once an official ID, or a name together with an address, ties it. Everything else in the record is the same in both editions.</p>")
elif not SHOWN_ADMIN and not _nadm:
    _ed = ("<p class='edition'><b>Admin and agency edition.</b> This edition keeps, labeled, anything that rests on a single piece of evidence. "
           + (f"Here that is the business names on {_N_EXCL_NM} federal exclusion-list rows that match an owner only by exact name; the public edition leaves those names out. " if _N_EXCL_NM else "")
           + "Everything else prints the same in both editions.</p>")
else:
    _ed = (f"<p class='edition'><b>Admin and agency edition.</b> This edition keeps the inspector passages that were read only by OCR (machine reading of a scanned image), each labeled \"OCR, not checkable\" with a dashed bar: {len(SHOWN_ADMIN):,} of them print in this view. The bundle marks {_nadm:,} of its {len(Q):,} quoted passages this way; the rest sit under citations this view does not print. "
           "The public edition leaves them out and marks their places. Everything else in the record is the same in both editions.</p>")
import datetime as _dt
_short = []
if all(k in _T for k in ('T01', 'T05', 'T06', 'T08')):
    _short.append(f"CMS graded {_T['T05']:,} health citations at {_T['T06']} of the {_T['T01']} homes as actual harm or worse; ${_T['T08']:,} in fines are on record for the last three years.")
if 'T10' in _T and 'atlas.first_count.abuse_and_failure_to_report_same_survey' in _FV:
    _short.append(f"{_T['T10']} abuse citations; at {_fv('atlas.first_count.abuse_and_failure_to_report_same_survey')} homes the same survey also cited a failure to report, " + ("and the inspectors' own words are printed inside." if WAB else f"and the inspection report text is not yet pulled for {SN}."))
if 'export.staffing.below_case_mix_expected' in _FV:
    _short.append(f"{_fv('export.staffing.below_case_mix_expected')} homes report fewer nurse hours than CMS's own figure for their residents' needs; " + ("every home that filed staffing hours staffed fewer on weekends." if _wk().startswith('All') else f"{_wk()} homes that filed staffing hours staffed fewer on weekends."))
if 'T52' in _T and 'T65' in _T:
    _short.append(f"{_T['T52'][0]} of {_T['T52'][1]} homes belong to a CMS-listed chain; CMS names {_T['T65'][1]:,} people as owners, officers or controllers, and they are named inside as CMS lists them.")
_edname = 'Public edition' if EDITION == 'public' else 'Admin and agency edition'
# plain-language synopsis (Alexander: a brief synopsis the average person can understand); same four parts in every slice:
# what the record is, what system it looks at, where the facts come from, how to read it
_synopsis = (f"<p class='synopsis'>This is a collection of public records about the {_T.get('T01', len(E))} nursing homes in {SN} that take Medicare or Medicaid. "
             "The federal government (CMS) sets the rules these homes must follow, sends inspectors to check them, fines them when they fall short, and publishes who owns them. "
             + ("This record lays those government files side by side with Washington's own records: what the inspectors found and wrote, fines, the nurse hours each home reports, who owns and runs each home, and the money homes report paying to related companies. " if WAB else
                "This record lays those government files side by side: what the inspectors found, fines, the nurse hours each home reports, who owns and runs each home, and the money homes report paying to related companies. ")
             + "Every fact comes from a government file and points back to it. "
             "Nothing here is an opinion, a score or a ranking. Where a fact needs information the public files don't hold, it is marked “candidate”, and what is missing is said.</p>")
_cover = ("<div class='cover'>"
          "<p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
          f"<h1>{SNc} nursing homes: what the federal record shows</h1>"
          f"<p class='sub'>{_edname}</p>"
          "<table class='covermeta'>"
          f"<tr><th>Scope</th><td>The {_T.get('T01', len(E))} federally certified nursing homes in {e(man['scope']['state'])} (CMS certification numbers)</td></tr>"
          f"<tr><th>Data as of</th><td>CMS release of {e(man['scope']['release'])}, with the other sources listed at the end, each with its fingerprint</td></tr>"
          f"<tr><th>This view made</th><td>{_dt.date.today().isoformat()}</td></tr>"
          f"<tr><th>Edition</th><td>{_edname}</td></tr>"
          f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
          f"<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr>"
          "</table>"
          "<h2>What this is</h2>" + _synopsis +
          "<h2>In short</h2><ul>" + ''.join(f"<li>{x}</li>" for x in _short) + "</ul>"
          "<p class='note'>Facts side by side, from public records. No scores, star ratings or rankings. Residents, families, witnesses and people who reported are never named. "
          "The seal above identifies the exact sealed bundle this view was made from; anyone holding the bundle can rebuild it and must get the same seal.</p>"
          + _ed + "</div>")
H = [x.replace('@@COVER@@', _cover) for x in H]
open(OUT, 'w', encoding='utf-8').write('\n'.join(H))
print(f'edition={EDITION} held_back_places={len(HELD)} distinct={len(set(HELD))} admin_quotes={_nadm}', file=sys.stderr)
print(OUT)
