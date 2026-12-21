#!/usr/bin/env python3
"""Sealed bundle of the tribal health and ICWA lane for one state (export format 0.1-DRAFT), built with the shared bundle core.

Shape: the elder-care v24 packet (Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").
Key: docs/keys/tribal-health-icwa/WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json, merged before this builder was written.
This builder shares no code with the key's recount (tribal_icwa_key_recount_v1.py): it reads the same pinned
public inputs with its own parsers.

Decided by Alexander, 2026-12-21 03:27 UTC: findings about a tribal government or its 638 program are held
admin-only until a council-approval route exists. v1 goes further and lists no tribe-operated clinic at all.

The state is a parameter from the start. Only WA has a source table so far; any other state stops with a plain error.

Usage: python3 -I build_tribal_icwa_bundle.py <STATE> <pinned inputs dir> <export-format tools dir> <out_dir>
Needs poppler (pdftotext, pdfimages, pdfinfo) on PATH.
"""
import csv, json, os, re, subprocess, sys

STATE, IN, TOOLS, OUT = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402

BUILDER_VERSION = '0.2.0'
if STATE != 'WA':
    raise SystemExit(f'no source table for {STATE} yet: only WA is built (each state needs its own ICWA law and review sources)')
NAME = 'wa-tribal-health-icwa-2026-12-v2'
# v1 (builder 0.1.0, seal 2cd8b687809a...) printed two total rows in the public edition that carry the figures of admin-only findings
# (the Lighthouse snapshot counts and the HCA map colour counts). Found by code review on PR 179. v2 ties each of those rows to its
# admin records, so the public edition holds them. Nothing else in the record changed.
SUPERSEDES = {'bundle': 'wa-tribal-health-icwa-2026-12-v1', 'seal': '2cd8b687809ac933366e8ea3f634d87de5a45078e692ec0d7a62db9447c0a501',
              'why': "v1's public edition printed two total rows (T07, T08) that carry the figures of admin-only findings F06A and F05; v2 holds them"}
P = lambda *a: os.path.join(IN, *a)
b = bc.Bundle(NAME, os.path.abspath(__file__), 'tribal.icwa_health_state_bundle', BUILDER_VERSION,
              {'state': 'WA', 'domain': 'tribal_health_icwa',
               'what': "Indian child welfare duties (notice, qualified expert witness, placement preferences, the state's own monitoring) as Washington DCYF's 2025 case review measured them, and the federal record of IHS and tribal hospitals"})
S = bc.S
READ = '2026-12-21'


def pdftext(path):
    return subprocess.run(['pdftotext', '-layout', path, '-'], check=True, capture_output=True, text=True).stdout


# documents ------------------------------------------------------------------
DCYF = 'Washington State Department of Children, Youth, and Families (DCYF), Office of Tribal Relations'
DOCS = [
    ('statewide', 'dcyf/2025-Statewide-ICWCaseReviewReport.pdf', 'c6db666bcf89109ce29a2a537a3cf9ed7bca0aa1c5c3d7048e4e5cd58a2154ae',
     'DCYF Statewide 2025 Indian Child Welfare (ICW) Case Review Report', DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/2025-Statewide-ICWCaseReviewReport.pdf', 'original date 2026-01-16'),
    ('guide', 'dcyf/ICW-CaseReview-Guide.pdf', '61155bb49e237e749291121966477a68f727faf05d40205e73262e04e21a10ca',
     "DCYF ICW Case Review Reviewer's Guide (the 28 review questions and the authority DCYF cites for each)", DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/ICW-CaseReview-Guide.pdf', 'revised 2025-03-12'),
    ('addendum', 'dcyf/2025-otr-icwcasereviewaddendum.pdf', '1cb960f3f0dc3c48f3e07cd675bc394c1915793e5c04c8d6cff4885167673649',
     'DCYF 2025 ICW case review addendum', DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/tribal/2025-otr-icwcasereviewaddendum.pdf', '2025 review'),
    ('evaluation', 'dcyf/ICW-Evaluation.pdf', '8148e1b7931d0a1615cf7438763b483e908a38f3cdbb5b3a82e875599850dd3a',
     'DCYF ICW evaluation report', DCYF, 'https://www.dcyf.wa.gov/sites/default/files/pdf/reports/ICW-Evaluation.pdf', '2025-03-06'),
    ('rcw', 'law/RCW_13.38_combined.pdf', 'f293486d9262a7dc244fae05e69413288caa8a9faa817f93eb362737003543de',
     'Chapter 13.38 RCW, Washington State Indian Child Welfare Act (combined chapter)', 'Washington State Legislature, Office of the Code Reviser',
     'https://lawfilesext.leg.wa.gov/law/RCWArchive/2024/pdf/RCW%20%2013%20%20TITLE/RCW%20%2013%20.%2038%20%20CHAPTER/RCW%20%2013%20.%2038%20%20COMBINEDCHAPTER.pdf', 'certified 2024-07-12'),
    ('title13', 'law/RCW_title13_chapter_list_2026-12-21.html', 'b8dc85488d4dd2a9e0931db628a07e6b1ace9977d3474e544c0636f43b17d435',
     'Title 13 RCW chapter list', 'Washington State Legislature', 'https://app.leg.wa.gov/RCW/default.aspx?cite=13', 'read 2026-12-21'),
    ('cfr', 'law/25CFR23.xml', '71da5e3b15876b3a9ffa44d809692de0068169ac61f74aebd48ef2166225d505',
     '25 CFR part 23, Indian Child Welfare Act (eCFR versioner API, point in time 2026-12-01)', 'Office of the Federal Register (eCFR)',
     'https://www.ecfr.gov/api/versioner/v1/full/2026-12-01/title-25.xml?part=23', '2026-12-01'),
    ('usc', 'law/USCODE-25-chap21.htm', '40461d40ad5f9f112262459137f13f605e28799722cc9e5c89d5572a23772ee2',
     '25 U.S.C. chapter 21, Indian Child Welfare (United States Code, 2023 edition)', 'U.S. Government Publishing Office',
     'https://www.govinfo.gov/content/pkg/USCODE-2023-title25/html/USCODE-2023-title25-chap21.htm', '2023 edition'),
    ('fr_agents', 'fr/fr_2026-10420.pdf', '309b1ad92814123ffed5410c6136e74e1a14bd8a08628f7f38753cfae27c925a',
     'Indian Child Welfare Act; Designated Tribal Agents for Service of Notice, 91 FR 30665', 'Bureau of Indian Affairs, in the Federal Register',
     'https://www.govinfo.gov/content/pkg/FR-2026-05-26/pdf/2026-10420.pdf', '2026-05-26'),
    ('fr_agents_meta', 'fr/fr_2026-10420.json', '86830c9976051a2b56f4e9a34250848c66423f238408435c290b462f1ac0f8b7',
     'Federal Register API record for document 2026-10420 (as fetched; the API adds fields that change between reads)', 'Office of the Federal Register',
     'https://www.federalregister.gov/api/v1/documents/2026-10420.json', '2026-05-26'),
    ('fr_agents_2025', 'fr/fr_2025-13018.htm', '1708167c165607f8ea7f405125ca89f2b796dff292cee4a08f2a31ff96107e22',
     'Indian Child Welfare Act; Designated Tribal Agents for Service of Notice, 90 FR 30950 (text; as fetched, the page obscures e-mail addresses differently on each read)', 'Bureau of Indian Affairs, in the Federal Register',
     'https://www.govinfo.gov/content/pkg/FR-2025-07-11/html/2025-13018.htm', '2025-07-11'),
    ('fr_tribes', 'fr/fr_2026-01899.pdf', '088059e414371ea9443c0350d6efad06db43d44d44d50e382f70014cdfc66911',
     'Indian Entities Recognized by and Eligible To Receive Services From the United States Bureau of Indian Affairs, 91 FR 4102', 'Bureau of Indian Affairs, in the Federal Register',
     'https://www.govinfo.gov/content/pkg/FR-2026-01-30/pdf/2026-01899.pdf', '2026-01-30'),
    ('hgi', 'cms/hospital_general_information_xubh-q36u_2026-10-26.csv', 'ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559',
     'CMS Hospital General Information', 'Centers for Medicare & Medicaid Services (CMS)', 'https://data.cms.gov/provider-data/dataset/xubh-q36u', '2026-10-26'),
    ('pos', 'cms/pos_qies_hospital_and_other_Q3_2026.csv', '8c83318826efc7de996811c22b67f5422ad639581e94830817645d5c0585bf7c',
     'CMS Provider of Services file, hospital and non-hospital facilities', 'Centers for Medicare & Medicaid Services (CMS)',
     'https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/provider-of-services-file-quality-improvement-and-evaluation-system', 'Q3 2026'),
    ('hca', 'hca/wa-tribes-and-tribal-clinics_82-329_2025-09.pdf', '8231601537eb088efa871117acc0ae50a41b17124a49383eae5eac0be187c40f',
     'Tribes and Tribal Health Clinics in Washington State (map), HCA 82-329 (9/25)', 'Washington State Health Care Authority (HCA)',
     'https://www.hca.wa.gov/assets/program/wa-tribes-and-tribal-clinics.pdf', '2025-09'),
    ('lighthouse', 'lighthouse/icwa_contact_points_snapshot_2026-12-21.json', '65ea4792c1eed1ce3dd378d3595228dd79791d50c974d5fda6553eec8ee117f0',
     "read-only count of the ICWA contact points Luminari's Lighthouse directory serves, by state, with the SQL used", 'Luminari (Lighthouse resource directory)',
     'Lighthouse Supabase, view v_luminari_resource_contact_points_current_v3_13', 'read 2026-12-21 03:44 UTC'),
]
for i, pin in enumerate(['fe13f86bb72cea00aab87b23a75c89c93e12629c4ae55aa9e1877c563bea95de', 'a691b7a925eaec470c0120a930b0f3ff8e699b5511a8072aac515fd7339d80de',
                         '593528193c50881c69e6cfc120f44d26bc6a4988b15fe6f7472dacc424461091', '917e44930b024878f3fa1115f54a04b2f92d9aad63055bb01c22cd7c949fb2be',
                         'c7c19f266295dd3facd43b1e835ffc6df09398ddfb01013e9b56acdaf3ebe560', '4db294c2fd32f4addf6876cc5e8a959507ade10c3a3329953d87a5eb2ce90f9f'], 1):
    DOCS.append((f'region{i}', f'dcyf/2025-Region{i}-ICWCaseReviewReport.pdf', pin, f'DCYF Region {i} 2025 ICW Case Review Report (narrative; not parsed in v1)', DCYF,
                 f'https://www.dcyf.wa.gov/sites/default/files/pdf/2025-Region{i}-ICWCaseReviewReport.pdf', '2025 review'))
for key, rel, pin, dtype, party, url, release in DOCS:
    b.doc(key, P(rel), dtype, party, url, release, READ, expect_sha=pin)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'

# source texts -----------------------------------------------------------------
ST_RAW = pdftext(P('dcyf/2025-Statewide-ICWCaseReviewReport.pdf'))
FURNITURE = ('Original Date', 'Office of Tribal Relations |', 'STATEWIDE 2025 ICW CASE REVIEW REPORT')
st_lines = [l for l in ST_RAW.split('\n') if not any(f in l for f in FURNITURE) and not re.fullmatch(r'\s*\d{1,3}\s*', l)]
ST_FLAT = bc.norm(' '.join(st_lines))
GD_RAW = pdftext(P('dcyf/ICW-CaseReview-Guide.pdf'))
gd_lines = [l for l in GD_RAW.split('\n') if not any(f in l for f in ('Original Date', 'Office of Tribal Relations |', 'REVIEWER’S GUIDE', "REVIEWER'S GUIDE"))]
RCW_FLAT = bc.norm(' '.join(l for l in pdftext(P('law/RCW_13.38_combined.pdf')).split('\n') if 'Certified on' not in l))
CFR_FLAT = bc.markup_text(P('law/25CFR23.xml'))
USC_FLAT = bc.markup_text(P('law/USCODE-25-chap21.htm'))
TXT = {'rcw': RCW_FLAT, 'cfr': CFR_FLAT, 'usc': USC_FLAT}
RULES = {'rcw': "text of the Code Reviser's combined-chapter PDF (pdftotext -layout, page footers dropped, whitespace collapsed) must contain the quote exactly",
         'cfr': 'whitespace-collapsed text of the eCFR XML with tags removed must contain the quote exactly',
         'usc': 'whitespace-collapsed text of the govinfo HTML with tags removed must contain the quote exactly'}

# law ----------------------------------------------------------------------------
LAW = {
    'RCW 13.38.070(1)': ('rcw', 'subsection (1), first sentence',
        "the petitioning party shall notify the parent or Indian custodian and the Indian child's tribe or tribes, by certified mail, return receipt requested, and by use of a mandatory Indian child welfare act notice addressed to the tribal agent designated by the Indian child's tribe or tribes for receipt of Indian child welfare act notice, as published by the bureau of Indian affairs in the federal register."),
    'RCW 13.38.070(1), ten days': ('rcw', 'subsection (1), fourth sentence',
        'No foster care placement or termination of parental rights proceeding shall be held until at least ten days after receipt of notice by the parent or Indian custodian and the tribe.'),
    'RCW 13.38.130(2)': ('rcw', 'subsection (2), first sentence',
        'No involuntary foster care placement may be ordered in a child custody proceeding in the absence of a determination, supported by clear and convincing evidence, including testimony of qualified expert witnesses, that the continued custody of the child by the parent or Indian custodian is likely to result in serious emotional or physical damage to the child.'),
    'RCW 13.38.130(4)(a)': ('rcw', 'subsection (4)(a), third sentence',
        'at least twenty days prior to any evidentiary hearing in which the testimony of the witness will be required.'),
    'RCW 13.38.180(2)': ('rcw', 'subsection (2), introductory text',
        "In any foster care or preadoptive placement, a preference shall be given, in absence of good cause to the contrary, to the child's placement with one of the following:"),
    'RCW 13.38.180(4)': ('rcw', 'subsection (4)',
        "if a different order of placement preference is established by the child's tribe, the court or agency effecting the placement shall follow the order of preference established by the tribe so long as the placement is in the least restrictive setting appropriate to the particular needs of the child."),
    'RCW 13.38.190(1)': ('rcw', 'subsection (1), first sentence',
        "The department, in consultation with Indian tribes, shall establish standards and procedures for the department's review of cases subject to this chapter and methods for monitoring the department's compliance with provisions of the federal Indian child welfare act and this chapter."),
    '25 U.S.C. 1912(a)': ('usc', 'section 1912(a), first sentence',
        "the party seeking the foster care placement of, or termination of parental rights to, an Indian child shall notify the parent or Indian custodian and the Indian child's tribe, by registered mail with return receipt requested, of the pending proceedings and of their right of intervention."),
    '25 U.S.C. 1912(e)': ('usc', 'section 1912(e)',
        'No foster care placement may be ordered in such proceeding in the absence of a determination, supported by clear and convincing evidence, including testimony of qualified expert witnesses, that the continued custody of the child by the parent or Indian custodian is likely to result in serious emotional or physical damage to the child.'),
    '25 U.S.C. 1915(c)': ('usc', 'section 1915(c), first sentence',
        "if the Indian child's tribe shall establish a different order of preference by resolution, the agency or court effecting the placement shall follow such order so long as the placement is the least restrictive setting appropriate to the particular needs of the child, as provided in subsection (b) of this section."),
    '25 CFR 23.11(a)': ('cfr', 'section 23.11(a), third sentence',
        'Copies of these notices must be sent to the appropriate Regional Director listed in paragraphs (b)(1) through (12) of this section by registered or certified mail with return receipt requested'),
    '25 CFR 23.11(b)(11)': ('cfr', 'section 23.11(b)(11), first sentence',
        '(11) For child-custody proceedings in Idaho, Oregon, or Washington, notices must be sent to the following address: Portland Regional Director, Bureau of Indian Affairs, 911 NE 11th Avenue, Portland, Oregon 97232.'),
    '25 CFR 23.122(a)': ('cfr', 'section 23.122(a), first sentence',
        "(a) A qualified expert witness must be qualified to testify regarding whether the child's continued custody by the parent or Indian custodian is likely to result in serious emotional or physical damage to the child and should be qualified to testify as to the prevailing social and cultural standards of the Indian child's Tribe."),
}
for cite, (dk, loc, text) in LAW.items():
    b.law_row(cite, dk, loc, text, TXT[dk], READ, RULES[dk])
Q = lambda cite: f'[Q:{S(b.law_qid(cite))}]'
HAS_24H = {k: bool(re.search(r'24 hours|twenty-four hours|24-hour', TXT[k])) for k in ('rcw', 'cfr')}
t13 = open(P('law/RCW_title13_chapter_list_2026-12-21.html'), encoding='utf-8', errors='replace').read()
T13_CHAPTERS = sorted(set(re.findall(r"cite=(13\.\d+[A-Z]?)'", t13)))

# DCYF statewide review: sample, review years, question tables ---------------------
def cells(tokens, spill):
    """'X of Y' cells from a row of word tokens. A cell whose second number wrapped to the next line takes it from there, in order."""
    out, i = [], 0
    while i < len(tokens):
        t = tokens[i]
        if t in ('--', 'N/A'):
            out.append(None); i += 1
        elif t.isdigit() and i + 1 < len(tokens) and tokens[i + 1] == 'of':
            nxt = tokens[i + 2] if i + 2 < len(tokens) else None
            after = tokens[i + 3] if i + 3 < len(tokens) else None
            if nxt is not None and nxt.isdigit() and after != 'of':
                out.append([int(t), int(nxt)]); i += 3
            else:
                if not spill:
                    raise bc.BuildError('a wrapped cell has no number on the next line')
                out.append([int(t), int(spill.pop(0))]); i += 2
        else:
            i += 1
    return out


# The question tables sit between the body's 'Statewide Results' text and its 'Summary of Statewide Results' heading
# (the same headings also appear once in the contents page, as dotted lines, which this skips).
body_end = next(i for i, l in enumerate(st_lines) if l.strip() == 'Summary of Statewide Results')
body_start = min(i for i, l in enumerate(st_lines[:body_end]) if re.match(r'Question \d+:', l))
QS, cur = {}, None
i = body_start
while i < body_end:
    l = st_lines[i]
    m = re.match(r'Question (\d+):\s*(.*)', l)
    if m:
        cur = int(m.group(1))
        if cur in QS:
            raise bc.BuildError(f'question {cur} appears twice in the statewide tables')
        QS[cur] = {'text': [m.group(2)], 'in_text': True, 'cells': None, 'pct': None}
    elif cur is not None:
        q = QS[cur]
        if l.strip().startswith('Case Type'):
            q['in_text'] = False
        elif q['in_text'] and l.strip():
            q['text'].append(l.strip())
        elif '% Fully' in l and q['pct'] is None:
            mm = re.search(r'% Fully\s*(?:Achieved)?\s+([\d.]+%|N/A)', l)
            q['pct'] = mm.group(1) if mm else None
        elif 'Count of Fully' in l and q['cells'] is None:
            row = l.split('Count of Fully', 1)[1].replace('Achieved', ' ')
            spill = re.findall(r'\d+', st_lines[i + 1]) if i + 1 < body_end else []
            q['cells'] = cells(row.split(), spill)
    i += 1
if sorted(QS) != list(range(1, 29)):
    raise bc.BuildError('the statewide report does not give questions 1 to 28 once each')
for n, q in QS.items():
    q['text'] = bc.norm(' '.join(q['text']))
    if q['cells'] is None or len(q['cells']) != 7:
        raise bc.BuildError(f'question {n}: expected a statewide cell and six regional cells')
    q['statewide'], q['regions'] = q['cells'][0], q['cells'][1:]

m = re.search(r'Region 1\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 2\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 3\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 4\s+(\d+)\s+(\d+)\s+(\d+)\s+'
              r'Region 5\s+(\d+)\s+(\d+)\s+(\d+)\s+Region 6\s+(\d+)\s+(\d+)\s+(\d+)\s+Statewide\s+(\d+)\s+(\d+)\s+(\d+)', ST_FLAT)
if not m:
    raise bc.BuildError('sample table not found')
sv = [int(x) for x in m.groups()]
SAMPLE = {f'Region {k + 1}': sv[k * 3:k * 3 + 3] for k in range(6)}
SAMPLE['Statewide'] = sv[18:21]
if [sum(SAMPLE[f'Region {k}'][j] for k in range(1, 7)) for j in range(3)] != SAMPLE['Statewide']:
    raise bc.BuildError('regional samples do not add up to the statewide sample')
ym = re.search(r'The first review occurred in (\d{4}), followed by subsequent reviews in (\d{4}(?:,? (?:and )?\d{4})*)\.', ST_FLAT)
YEARS = sorted({int(ym.group(1)), *map(int, re.findall(r'\d{4}', ym.group(2))), 2025})
NOT_COMPARABLE = 'results of the current review are not comparable to those of prior reviews'
if NOT_COMPARABLE not in ST_FLAT or 'in accordance with RCW 13.38.190' not in ST_FLAT:
    raise bc.BuildError('the statewide report no longer carries the not-comparable statement or its RCW 13.38.190 reference')
WINDOW = {'practice_from': '2024-07-01' if 'beginning on July 1, 2024' in ST_FLAT else None,
          'reviewed': 'August 2025 to December 2025' if 'began in August 2025 and was completed in December 2025' in ST_FLAT else None,
          'report_original_date': '2026-01-16' if 'Original Date: Jan. 16, 2026' in ST_RAW else None}
if None in WINDOW.values():
    raise bc.BuildError('the statewide report no longer states its review window or original date as pinned')
t1a = next(i for i, l in enumerate(st_lines) if 'Tribe/Nation/Bands' in l)
t1b = next(i for i, l in enumerate(st_lines) if 'Statewide Practice Themes' in l and i > t1a)
T1 = [int(mm.group(1)) for l in st_lines[t1a + 1:t1b] for mm in [re.search(r'[ \t](\d{1,3})[ \t]*$', l)] if mm]   # per-tribe child counts: only how many rows and how many are 1-3 are kept

# Appendix B (questions 1 to 9 by program type): statewide CPS + CFWS, set beside the summary table
ap_a = next(i for i, l in enumerate(st_lines) if l.strip().startswith('Appendix B: Questions 1-9') and i > body_end)
APX, cur, mode = {}, None, None
for l in st_lines[ap_a:]:
    m = re.match(r'Question (\d+):', l)
    if m:
        cur, mode = int(m.group(1)), None
        APX[cur] = {'CPS': [], 'CFWS': []}
        continue
    if cur is None:
        continue
    mm = re.match(r'\s*(CPS|CFWS) (Count of|% Fully)', l)
    if mm:
        mode = mm.group(1) if mm.group(2) == 'Count of' else None
    if mode:
        APX[cur][mode] += [[int(a), int(c)] for a, c in re.findall(r'(\d+) of (\d+)', l)]
APX_CHECK = []
for n in sorted(APX):
    a = APX[n]
    if len(a['CPS']) != 7 or len(a['CFWS']) != 7:
        raise bc.BuildError(f'Appendix B question {n}: expected seven cells for each program type')
    both = [a['CPS'][0][0] + a['CFWS'][0][0], a['CPS'][0][1] + a['CFWS'][0][1]]
    reg = {t: [sum(c[0] for c in a[t][1:]), sum(c[1] for c in a[t][1:])] for t in ('CPS', 'CFWS')}
    APX_CHECK.append({'q': n, 'cps': a['CPS'][0], 'cfws': a['CFWS'][0], 'sum': both, 'summary': QS[n]['statewide'],
                      'agrees_with_summary': both == QS[n]['statewide'],
                      'cps_regions_sum': reg['CPS'], 'cfws_regions_sum': reg['CFWS'],
                      'appendix_self_consistent': reg['CPS'] == a['CPS'][0] and reg['CFWS'] == a['CFWS'][0]})

# reviewer's guide: the authority DCYF cites for each question -------------------
first = lambda s: re.sub(r'[^a-z]', '', s.lower())[:18]
toc_end = max(i for i, l in enumerate(gd_lines[:160]) if re.match(r'\s*28\.\s', l))
blocks, want, cur = {}, 1, None
for l in gd_lines[toc_end + 1:]:
    m = re.match(r'\s{0,8}(\d{1,2})\.\s+(\S.*)', l)
    if m and int(m.group(1)) == want and want <= 28 and first(m.group(2)) == first(QS[want]['text'])[:len(first(m.group(2)))]:
        cur = want; blocks[cur] = []; want += 1
    if cur is not None:
        blocks[cur].append(l)
if sorted(blocks) != list(range(1, 29)):
    raise bc.BuildError("the guide's 28 questions were not all found in order, each opening like the report's question")
AUTH = {}
for n, ls in blocks.items():
    t = ' '.join(ls)
    AUTH[n] = {'rcw': sorted(set(re.findall(r'RCW (13\.3\d\.\d{3})', t))),
               'cfr': sorted(set(re.findall(r'25 C\.?F\.?R\.? ?§? ?(23\.\d+)', t))),
               'usc': sorted(set(re.findall(r'25 U\.?S\.?C\.? ?§? ?(\d{4})', t))),
               'policy': sorted(set(re.findall(r'Policies (?:and|&) Procedures (2\.\d+\.\d+)', t)))}
    AUTH[n]['law'] = bool(AUTH[n]['rcw'] or AUTH[n]['cfr'] or AUTH[n]['usc'])
N_1339 = len(re.findall(r'RCW 13\.39\.130', ' '.join(gd_lines)))
LAWQ = sorted(n for n in AUTH if AUTH[n]['law'])

# records ------------------------------------------------------------------------
REL = 'DCYF 2025 ICW case review (practice from 2024-07-01; reviewed August to December 2025)'
ID_Q = 'dcyf_icw_review_question'
qid = lambda n: f'dcyf-icw-2025:Q{n}'
cell_txt = lambda c: 'not applicable (DCYF prints N/A or --)' if c is None else f'{c[0]} of {c[1]}'
SINGLE = {(n, k) for n, q in QS.items() for k, c in enumerate(q['regions'], 1) if c and c[1] == 1}
SINGLE_SW = {n for n, q in QS.items() if q['statewide'] and q['statewide'][1] == 1}
HELD_REGIONS = sorted({n for n, _ in SINGLE} | SINGLE_SW)     # questions whose regional row is held from the public edition
QREC, RREC, spine = {}, {}, []


def spine_row(rid, admin_reason=None):
    r = b.rec_by_id[rid]
    row = {'record_id': rid, 'doc_id': r['doc_id'], 'entity_id': r['entity_id'], 'stream': r['stream'], 'release': r['release'], 'fields': r['fields'],
           'visibility': 'admin' if admin_reason else 'public'}
    if admin_reason:
        row['visibility_reason'] = admin_reason
    spine.append(row)


for n in sorted(QS):
    q, a = QS[n], AUTH[n]
    f = {'Question': str(n), 'Question Text (as DCYF prints it)': q['text'], 'Area': 'Statewide',
         'Cases Marked Fully Achieved': '' if q['statewide'] is None else str(q['statewide'][0]),
         'Applicable Cases': '' if q['statewide'] is None else str(q['statewide'][1]),
         'DCYF Printed Percent': q['pct'] or '',
         'Authority DCYF Cites': 'law cited by DCYF' if a['law'] else 'DCYF policy only',
         'RCW Cited (as printed in the guide)': ', '.join(a['rcw']), 'DCYF Policies Cited': ', '.join(a['policy'])}
    QREC[n] = b.record('dcyf_icw_2025_question_statewide', REL, qid(n), ID_Q, f'Question {n}', f, 'statewide')
    spine_row(QREC[n], 'single_record' if n in SINGLE_SW else None)
    for k, c in enumerate(q['regions'], 1):
        f = {'Question': str(n), 'Area': f'Region {k}', 'Cases Marked Fully Achieved': '' if c is None else str(c[0]), 'Applicable Cases': '' if c is None else str(c[1])}
        RREC[(n, k)] = b.record('dcyf_icw_2025_question_region', REL, qid(n), ID_Q, f'Question {n}', f, 'statewide')
        spine_row(RREC[(n, k)], 'single_record' if (n, k) in SINGLE else None)
SREC = {}
for area in ['Statewide'] + [f'Region {k}' for k in range(1, 7)]:
    cps, cfws, tot = SAMPLE[area]
    SREC[area] = b.record('dcyf_icw_2025_sample', REL, 'dcyf-icw-2025:sample:' + area.lower().replace(' ', '-'), 'dcyf_icw_review_area', area,
                          {'Area': area, 'CPS and CPS/FAR Cases': str(cps), 'CFWS Cases': str(cfws), 'Cases Reviewed': str(tot)}, 'statewide')
YREC = {y: b.record('dcyf_icw_review_year', 'DCYF Statewide 2025 ICW Case Review Report', f'dcyf-icw-review:{y}', 'dcyf_icw_review_year', str(y),
                    {'Review Year': str(y), 'Stated In': 'this report' if y == 2025 else "the 2025 report's history of earlier reviews"}, 'statewide') for y in YEARS}

rows = lambda k, enc: list(csv.DictReader(open(b.doc_paths[k], encoding=enc, newline='')))
HGI_COLS = ['Facility ID', 'Facility Name', 'City/Town', 'State', 'Hospital Type', 'Hospital Ownership']
POS_COLS = ['PRVDR_NUM', 'FAC_NAME', 'CITY_NAME', 'STATE_CD', 'PRVDR_CTGRY_CD', 'GNRL_CNTL_TYPE_CD', 'PGM_TRMNTN_CD']
b.columns_kept = {'cms_hgi_tribal_hospital': HGI_COLS, 'cms_pos_tribal_control_hospital': POS_COLS}
hgi, pos = rows('hgi', 'utf-8-sig'), rows('pos', 'latin-1')
hgi_t = [r for r in hgi if r['Hospital Ownership'] == 'Tribal']
pos_t = [r for r in pos if r['GNRL_CNTL_TYPE_CD'] == '10' and r['PGM_TRMNTN_CD'] == '00']
HREC = {r['Facility ID']: b.record('cms_hgi_tribal_hospital', 'CMS Hospital General Information 2026-10-26', r['Facility ID'], 'ccn', r['Facility Name'].strip(),
                                   {c: r[c].strip() for c in HGI_COLS}, 'hgi') for r in hgi_t}
PREC = {r['PRVDR_NUM']: b.record('cms_pos_tribal_control_hospital', 'CMS Provider of Services Q3 2026', r['PRVDR_NUM'], 'ccn', r['FAC_NAME'].strip(),
                                 {c: r[c].strip() for c in POS_COLS}, 'pos') for r in pos_t}
WA_HGI_TRIBAL = sum(1 for r in hgi_t if r['State'] == 'WA')
WA_HGI_FED = sum(1 for r in hgi if r['State'] == 'WA' and r['Hospital Ownership'] == 'Government - Federal')
WA_POS = sum(1 for r in pos if r['STATE_CD'] == 'WA' and r['GNRL_CNTL_TYPE_CD'] in ('05', '10') and r['PGM_TRMNTN_CD'] == '00')
POS_ONLY, HGI_ONLY = sorted(set(PREC) - set(HREC)), sorted(set(HREC) - set(PREC))
POS_BY = {r['PRVDR_NUM']: r for r in pos_t}

lh = json.load(open(b.doc_paths['lighthouse'], encoding='utf-8'))
LREC = {}
for r in lh['rules']:
    nm = r['rule'].split(':')[0]
    if sum(r['by_state'].values()) != r['icwa_contact_points']:
        raise bc.BuildError('Lighthouse snapshot: the by-state counts do not add up to the total')
    LREC[nm] = b.record('lighthouse_icwa_contact_points_snapshot', lh['read_at_utc'], 'lighthouse:icwa-contact-points:' + nm, 'lighthouse_matching_rule', nm + ' rule',
                        {'Matching Rule': r['rule'], 'ICWA Contact Points': str(r['icwa_contact_points']), 'In Washington, Oregon or Idaho': str(r['in_wa_or_id']),
                         'Naming Portland': str(r['mention_portland']), 'States With A Contact Point': ', '.join(k for k in sorted(r['by_state']) if k != 'none')}, 'lighthouse')
    spine_row(LREC[nm], 'single_record')
LH = {r['rule'].split(':')[0]: r for r in lh['rules']}

# HCA map: the operator type is a colour, read by eye from the legend on 2026-12-21. The text layer confirms only that each label exists.
HCA_TXT = bc.norm(pdftext(b.doc_paths['hca']))
HCA_READ = [('Colville Service Unit-Omak', 'Colville Service', 'IHS-operated'), ('Colville Service Unit-Nespelem', 'Unit-Nespelem', 'IHS-operated'),
            ('Wellpinit Service Unit', 'Wellpinit', 'IHS-operated'), ('Yakama Service Unit', 'Yakama', 'IHS-operated'),
            ('SIHB', 'SIHB', 'urban Indian health program'), ('NATIVE Project', 'NATIVE', 'urban Indian health program'),
            ('Samish', 'Samish', 'no clinic, Purchased and Referred Care only'), ('Hoh', 'Hoh', 'no clinic, Purchased and Referred Care only')]
for legend in ('Tribal Clinic - Indian Health Service', 'Urban Indian Health Programs', 'No Clinic - Purchased and Referred Care Only', '82-329 (9/25)'):
    if legend not in HCA_TXT:
        raise bc.BuildError('HCA map: legend entry or form number not found: ' + legend)
MREC = {}
for label, probe, kind in HCA_READ:
    if probe not in HCA_TXT:
        raise bc.BuildError('HCA map: label not found in the text layer: ' + label)
    MREC[label] = b.record('hca_map_label_visual_read', 'HCA 82-329 (9/25)', 'hca-82-329:' + label.lower().replace(' ', '-'), 'hca_map_label (not an official ID)', label,
                           {'Map Label': label, 'Operator Type By Colour': kind, 'How Read': "colour compared with the map's legend by eye; not in the text layer"}, 'hca')
    spine_row(MREC[label], 'single_record')
HCA_N = {k: sum(1 for _, _, x in HCA_READ if x == k) for k in ('IHS-operated', 'urban Indian health program', 'no clinic, Purchased and Referred Care only')}

frj = json.load(open(b.doc_paths['fr_agents_meta'], encoding='utf-8'))
img = subprocess.run(['pdfimages', '-list', b.doc_paths['fr_agents']], check=True, capture_output=True, text=True).stdout
FR_IMG_PAGES = len({int(l.split()[0]) for l in img.splitlines()[2:] if l.strip()})
FR_PAGES = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', b.doc_paths['fr_agents']], check=True, capture_output=True, text=True).stdout).group(1))
FR_CITE = f"{frj['citation']} ({frj['publication_date']}, pp. {frj['start_page']}-{frj['end_page']})"
FR25_IS_TEXT = 'Designated Tribal Agents for Service' in bc.markup_text(b.doc_paths['fr_agents_2025']) and '[Pages 30950-30975]' in open(b.doc_paths['fr_agents_2025'], encoding='utf-8', errors='replace').read()
fr_tribes_head = bc.norm(pdftext(b.doc_paths['fr_tribes'])[:4000])
FR_TRIBES_CITE = '91 FR 4102' if re.search(r'4102\s+Federal Register\s*/\s*Vol\. 91', fr_tribes_head) or re.search(r'Federal Register\s*/\s*Vol\. 91, No\. \d+\s*/[^/]+/\s*Notices\s+4102', fr_tribes_head) else None
GUIDE_REVISED = '2025-03-12' if 'Revised Date: March 12, 2025' in GD_RAW else None

# totals ---------------------------------------------------------------------------
MISMATCH = []
for n, q in sorted(QS.items()):
    if q['statewide']:
        rs = [sum(c[0] for c in q['regions'] if c), sum(c[1] for c in q['regions'] if c)]
        if rs != q['statewide']:
            MISMATCH.append({'q': n, 'printed': q['statewide'], 'regions': rs, 'pct': q['pct'],
                             'pct_follows_regions': q['pct'] == f'{round(100 * rs[0] / rs[1])}%',
                             'pct_follows_printed': q['pct'] == f"{round(100 * q['statewide'][0] / q['statewide'][1])}%"})
SINGLE_LIST = sorted([f'Q{n} R{k}' for n, k in SINGLE] + [f'Q{n} statewide' for n in SINGLE_SW])
gaps_y = [y2 - y1 for y1, y2 in zip(YEARS, YEARS[1:])]
T = {}
def total(tid, what, value, unit, rule, keys):
    b.total(tid, what, value, unit, rule, keys); T[tid] = value
total('T01', 'Cases DCYF reviewed in 2025', [SAMPLE['Statewide'][2], SAMPLE['Statewide'][0], SAMPLE['Statewide'][1]], 'cases / CPS and CPS/FAR / CFWS', "the report's sample table, statewide row", ['statewide'])
total('T01W', 'What the review covered', [WINDOW['practice_from'], WINDOW['reviewed'], WINDOW['report_original_date']], 'practice from / cases reviewed / report original date', "the report's own words and its page footer", ['statewide'])
total('T01R', 'Cases reviewed by region', [SAMPLE[f'Region {k}'][2] for k in range(1, 7)], 'cases, Region 1 to Region 6', "the report's sample table; the six regions add up to the statewide row", ['statewide'])
total('T01T', "Rows in the report's table of children by tribe", [len(T1), sum(1 for c in T1 if 1 <= c <= 3)], 'rows / rows holding 1 to 3 children', 'row counts only; no figure from that table is carried anywhere in this bundle', ['statewide'])
total('T02', 'Review questions', [len(QS), sum(1 for q in QS.values() if q['statewide']), len(SINGLE_LIST), len(MISMATCH)], 'questions / with a statewide figure / single-case cells / questions whose regions do not add up to the statewide cell', "the report's question tables", ['statewide'])
total('T03', 'Questions by the authority DCYF cites', [len(LAWQ), 28 - len(LAWQ)], 'a statute cited / DCYF policy only', "citations printed under each question in the reviewer's guide", ['guide'])
total('T04', 'Years DCYF names a statewide ICW case review', YEARS, 'review years', "the report's history sentence, plus 2025", ['statewide'])
total('T04G', 'Longest gap between named reviews', [max(gaps_y), YEARS[gaps_y.index(max(gaps_y))], YEARS[gaps_y.index(max(gaps_y)) + 1]], 'years / from / to', 'difference between consecutive review years', ['statewide'])
total('T05', 'Hospitals CMS lists under tribal ownership or control', [len(hgi), len(HREC), len(PREC), WA_HGI_TRIBAL, WA_HGI_FED, WA_POS],
      'rows in Hospital General Information / tribal there / active tribal-control hospitals in Provider of Services / Washington tribal (HGI) / Washington federal (HGI) / Washington federal or tribal control, active (POS)',
      "HGI 'Hospital Ownership' = Tribal; POS GNRL_CNTL_TYPE_CD 10 with PGM_TRMNTN_CD 00; Washington rows counted the same way", ['hgi', 'pos'])
total('T06', 'BIA office that must get a copy of ICWA notices in Washington cases', 'Portland Regional Director, Bureau of Indian Affairs, 911 NE 11th Avenue, Portland, Oregon 97232', 'office and address', '25 CFR 23.11(b)(11), quoted in full in the law rows', ['cfr'])
total('T07', "Sites on HCA's map by operator type, read from its colours", [HCA_N['IHS-operated'], HCA_N['urban Indian health program'], HCA_N['no clinic, Purchased and Referred Care only']],
      'IHS-operated / urban Indian health programs / tribes with no clinic (Purchased and Referred Care only)', 'visual read against the legend (admin: one source, read by eye); tribe-operated clinics are not listed in this bundle', ['hca'])
total('T08', 'ICWA contact points Lighthouse serves', [LH['narrow']['icwa_contact_points'], LH['wide']['icwa_contact_points'], max(r['in_wa_or_id'] for r in lh['rules']), max(r['mention_portland'] for r in lh['rules'])],
      'narrow rule / wide rule / in Washington, Oregon or Idaho under any rule / naming Portland under any rule', 'read-only snapshot with its SQL', ['lighthouse'])
total('T09', "Pages of the 2026 designated-agent list", [FR_PAGES, FR_IMG_PAGES], 'PDF pages / pages that are images', 'pdfinfo page count; pages with an image in pdfimages -list', ['fr_agents'])
total('T09C', 'Federal Register lists this lane uses', [FR_CITE, '90 FR 30950 is text' if FR25_IS_TEXT else '90 FR 30950 text not confirmed', FR_TRIBES_CITE or 'citation not confirmed'],
      "2026 designated-agent list / 2025 designated-agent list / 2026 list of recognized tribes", "the Federal Register API record; the 2025 page's own header; the 2026 notice's page header", ['fr_agents_meta', 'fr_agents_2025', 'fr_tribes'])
total('T11', "The phrase '24 hours' in the law texts (the 24-hour tribal contact is DCYF policy)", ['absent' if not HAS_24H['rcw'] else 'present', 'absent' if not HAS_24H['cfr'] else 'present'], 'chapter 13.38 RCW / 25 CFR part 23', "search for '24 hours', 'twenty-four hours' or '24-hour'", ['rcw', 'cfr'])
total('T12', "Times the reviewer's guide cites 'RCW 13.39.130'", [N_1339, 'chapter 13.39 is listed in Title 13' if '13.39' in T13_CHAPTERS else 'no chapter 13.39 is listed in Title 13', GUIDE_REVISED or 'revision date not found'], 'times / chapter check / guide revised', 'count in the guide text; chapter list read from the Legislature', ['guide', 'title13'])
apx_bad = [x['q'] for x in APX_CHECK if not x['agrees_with_summary']]
apx_self = [x['q'] for x in APX_CHECK if not x['appendix_self_consistent']]
total('T13', "Appendix B set beside the summary tables (questions 1 to 9)", [len(APX_CHECK), apx_bad, apx_self], 'questions checked / questions where CPS + CFWS differs from the summary cell / questions where an Appendix B statewide cell differs from its own regions',
      "builder's own check, not in key v0.1: Appendix B statewide CPS + CFWS against the summary statewide cell, and each Appendix B statewide cell against its six regions", ['statewide'])

# findings -------------------------------------------------------------------------
FID = {}
X = lambda n: QS[n]['statewide']
xy = lambda n: f'{X(n)[0]} of {X(n)[1]}'
RATING_NOTE = "'Fully Achieved' is DCYF's own mark on its own case file; it is not a court ruling that the law was broken in any case"
WHO_NOTE = 'which cases, children, families and tribes: the report names none, and none is named here'
CH = ['child_welfare', 'tribal']
FID['F01'] = b.finding('tribal.icwa_notice_to_tribe', '1', 'found', ['documented_contradiction'], CH,
    f"DCYF's 2025 review marked 'Fully Achieved' in {xy(21)} cases for giving the child's tribe ICWA notice before the dependency fact-finding, guardianship or termination hearing (Question 21), "
    f"in {xy(19)} for sending the ICWA notice referral within 4 calendar days (Question 19) and in {xy(20)} for sending it within 14 days of a guardianship or termination referral (Question 20), "
    f"each measured against RCW 13.38.070; and in {xy(22)} for telling the tribe of every review hearing (Question 22), which DCYF measures against its own policy.",
    [b.law_qid('RCW 13.38.070(1)'), b.law_qid('RCW 13.38.070(1), ten days'), b.law_qid('25 U.S.C. 1912(a)'), b.law_qid('25 CFR 23.11(a)')],
    [QREC[n] for n in (19, 20, 21, 22)], 4, 'review questions (3 measured against RCW 13.38.070, 1 against DCYF policy)',
    [RATING_NOTE, WHO_NOTE, f'Question 20 rests on {X(20)[1]} cases in one region', 'whether notice reached a tribe by certified mail, and when, is in case files and court records, which are not public'])
FID['F02'] = b.finding('tribal.icwa_qualified_expert_witness', '1', 'found', ['documented_contradiction'], CH,
    f"DCYF's 2025 review marked 'Fully Achieved' in {xy(23)} cases for telling the tribe of the need for a qualified expert witness before the 30-day shelter care hearing (Question 23) "
    f"and in {xy(24)} for having one appointed for that hearing (Question 24), each measured against 'RCW 13.39.130' as printed in DCYF's guide (Title 13 RCW has no chapter 13.39; the qualified expert witness section is RCW 13.38.130); "
    f"and in {xy(25)} for telling the tribe at least 20 days before a guardianship or termination hearing (Question 25), which DCYF measures against its own policy.",
    [b.law_qid('RCW 13.38.130(2)'), b.law_qid('RCW 13.38.130(4)(a)'), b.law_qid('25 U.S.C. 1912(e)'), b.law_qid('25 CFR 23.122(a)')],
    [QREC[n] for n in (23, 24, 25)], 3, 'review questions (2 measured against the statute, 1 against DCYF policy)',
    [RATING_NOTE, WHO_NOTE, "25 U.S.C. 1912(e) and 25 CFR 23.122 are this bundle's own references for a reader to check against; DCYF's guide cites only the RCW",
     'whether a court heard a qualified expert witness in any case is in court records, which are not public'])
FID['F02A'] = b.finding('tribal.icwa_qualified_expert_witness_single_case', '1', 'found', ['documented_contradiction'], CH,
    f"For having a qualified expert witness appointed for the guardianship or termination hearing (Question 26), DCYF's 2025 review marked 'Fully Achieved' in {xy(26)} case.",
    [b.law_qid('RCW 13.38.130(2)')], [QREC[26]], 1, 'review question',
    [RATING_NOTE, 'the figure rests on a single case, so it is held from the public edition'], extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
FID['F03'] = b.finding('tribal.icwa_placement_preferences', '1', 'found', ['documented_contradiction'], CH,
    f"DCYF's 2025 review marked 'Fully Achieved' in {xy(28)} cases for following Washington's ICWA placement preferences where the tribe was not involved (Question 28, measured against RCW 13.38.180) "
    f"and in {xy(27)} for following the tribe's own placement preference (Question 27, for which DCYF's guide cites only its policy).",
    [b.law_qid('RCW 13.38.180(2)'), b.law_qid('RCW 13.38.180(4)'), b.law_qid('25 U.S.C. 1915(c)')],
    [QREC[27], QREC[28]], 2, 'review questions (1 measured against RCW 13.38.180, 1 against DCYF policy)',
    [RATING_NOTE, WHO_NOTE, "RCW 13.38.180(4) and 25 U.S.C. 1915(c) are this bundle's own references for Question 27; DCYF's guide cites only its policy there",
     'where any child was placed, and whether a court found good cause to depart from the preferences, is not public'])
FID['F04'] = b.finding('tribal.icwa_state_monitoring_record', '1', 'found', ['documented_anomaly'], CH,
    f"DCYF names {len(YEARS)} statewide ICW case reviews ({', '.join(map(str, YEARS))}); the longest gap is the {max(gaps_y)} years from {YEARS[gaps_y.index(max(gaps_y))]} to {YEARS[gaps_y.index(max(gaps_y)) + 1]}, "
    "and DCYF states that the 2025 results are not comparable to those of prior reviews.",
    [b.law_qid('RCW 13.38.190(1)')], [YREC[y] for y in YEARS], len(YEARS), 'review years',
    ['RCW 13.38.190 sets the duty to establish review standards and monitor compliance; it sets no review frequency, so the gap is a fact about the record, not a missed deadline',
     'the reports of the earlier reviews are not held in this bundle', 'what DCYF did to monitor compliance between reviews is not in these files'])
mm_q = [x['q'] for x in MISMATCH]
FID['F04B'] = b.finding('tribal.icwa_review_table_mismatch', '1', 'found', ['documented_anomaly'], CH,
    'In ' + bc.fmtv(len(MISMATCH)) + " questions of DCYF's 2025 report the six regional cells do not add up to the statewide cell DCYF prints: " +
    '; '.join(f"Question {x['q']} prints {x['printed'][0]} of {x['printed'][1]} statewide while its regions add to {x['regions'][0]} of {x['regions'][1]} (printed percentage {x['pct']})" for x in MISMATCH) + '.',
    [], [QREC[n] for n in mm_q] + [RREC[(n, k)] for n in mm_q for k in range(1, 7)], len(MISMATCH), 'review questions',
    ["which figure DCYF meant is not stated in the report; this bundle prints DCYF's numbers as printed and corrects none", 'the regional reports are narrative and are not parsed in this version'])
FID['F05'] = b.finding('tribal.lighthouse_icwa_routing_for_state', '1', 'found', ['accountability_gap'], ['tribal', 'platform'],
    f"Luminari's own Lighthouse directory serves {LH['narrow']['icwa_contact_points']} ICWA contact points under a narrow matching rule and {LH['wide']['icwa_contact_points']} under a wide one; under both, "
    f"{max(r['in_wa_or_id'] for r in lh['rules'])} are located in Washington, Oregon or Idaho and {max(r['mention_portland'] for r in lh['rules'])} name the Portland office that 25 CFR 23.11(b)(11) names for those states.",
    [b.law_qid('25 CFR 23.11(b)(11)'), b.law_qid('25 CFR 23.11(a)')], list(LREC.values()), len(LREC), 'matching rules',
    ["this is a finding about Luminari's own directory, not about any agency; adding the Portland copy office to the live directory is new content and is Alexander's call",
     'the totals depend on the matching rule; the zero for Washington, Oregon and Idaho does not', 'the snapshot is one read on one day'],
    extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
all_ccn = sorted(set(HREC) | set(PREC))
FID['F06'] = b.finding('tribal.state_has_no_cms_tribal_or_ihs_hospital', '1', 'found', ['documented_anomaly'], ['tribal_health', 'hospitals'],
    f"CMS lists {len(all_ccn)} hospitals under tribal ownership or control nationwide ({len(HREC)} in Hospital General Information, {len(PREC)} active in the Provider of Services file) and none is in Washington; "
    f"Hospital General Information also lists {WA_HGI_FED} federally owned hospitals in Washington.",
    [], list(HREC.values()) + list(PREC.values()), len(all_ccn), 'hospitals (CCN), none in Washington',
    ["Washington's IHS, tribal and urban Indian health sites are clinics, which have no CMS Certification Number, so a CCN join covers none of them",
     f"{len(HREC)} against {len(PREC)} is a seam between two CMS files ({', '.join('CCN ' + c for c in POS_ONLY)} is in Provider of Services only), not a count error",
     'the IHS facility list, which would give official IDs for clinics, could not be fetched for this version'])
FID['F06A'] = b.finding('tribal.hca_map_operator_types_visual_read', '1', 'candidate', ['documented_anomaly'], ['tribal_health'],
    f"HCA's map (82-329, 9/25) colours {HCA_N['IHS-operated']} sites as IHS-operated, {HCA_N['urban Indian health program']} as urban Indian health programs and {HCA_N['no clinic, Purchased and Referred Care only']} tribes as having no clinic (Purchased and Referred Care only) "
    "(candidate: the operator type is a colour read by eye from one map, with no official ID).",
    [], list(MREC.values()), len(MREC), 'map labels',
    ['the operator type is read by eye from the map colours and waits on the IHS facility list to confirm it', 'tribe-operated clinics on the same map are not listed in this bundle (held by decision, 2026-12-21)'],
    extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
F = lambda k: f'[F:{S(FID[k])}]'
R = lambda rid: f'[R:{S(rid)}]'

# gaps -------------------------------------------------------------------------------
G = {}
G['G01'] = b.gap('not_in_files', 'the IHS facility list (IHS, tribal and urban Indian health sites with their official IDs)', 'it is the roster every health join in this lane starts from',
    "any roster of Washington's IHS, tribal and urban Indian health sites by official ID, and the exclusions check (the key's F07), which is not built",
    "ihs.gov, which sends its certificate without the intermediate, so a verified download fails from here; Alexander's browser can download it", flag='ihs_facility_list_not_fetched')
G['G02'] = b.gap('not_in_files', 'HRSA health center data for urban Indian health programs', 'it gives official IDs and reported figures for the urban programs', 'any record of the urban Indian health programs beyond their map labels', 'data.hrsa.gov (not pulled for this version)')
G['G03'] = b.gap('not_public', 'national ICWA case data (AFCARS)', 'it would let any state be compared on notice, expert witness and placement',
    'any state-by-state ICWA comparison; the new data elements start with children entering care on or after 2028-10-01 and the first files are due 2029-05-15 (89 FR 96569), and case-level data is licensed, not open', 'HHS Children\'s Bureau')
G['G04'] = b.gap('not_public', 'court records of dependency, guardianship and termination cases', 'they hold what notice was sent, who testified and what the court found', 'any case-level check of what the review marked; these records are never pulled by this lane', 'state courts; not public')
G['G05'] = b.gap('not_in_files', f"DCYF's reports of the {len(YEARS) - 1} earlier reviews ({', '.join(map(str, YEARS[:-1]))})", "they are the state's own earlier record of the same duties",
    'any reading of change over time; DCYF also states that the 2025 results are not comparable to earlier reviews', "DCYF (the 2019 link on DCYF's page points to a test host and returns not found); a records request can be drafted")
G['G06'] = b.gap('not_checkable', f"the 2026 list of each tribe's designated ICWA agent ({FR_CITE}): {FR_IMG_PAGES} of its {FR_PAGES} pages are images", 'it is where RCW 13.38.070 says notice must be addressed',
    "checking any tribe's notice address against the 2026 list by text; entries read by OCR would stay in the admin edition", 'the Federal Register PDF; the BIA also posts the list online')
G['G07'] = b.gap('held', "findings about a tribal government or its 638 program, and the tribe-operated clinics on HCA's map", "Alexander's decision of 2026-12-21: these are held until a council-approval route exists",
    'any listing of tribe-operated clinics or finding about a tribally run program, in either edition of this version', 'a council-approval route, as with Recognition Atlas', flag='tribal_run_items_held')
Gt = lambda k: f'[G:{S(G[k])}]'

# reports ----------------------------------------------------------------------------
auth_lbl = lambda n: ('RCW ' + ', '.join(AUTH[n]['rcw']) + ' (as printed)') if AUTH[n]['law'] else 'DCYF policy only'
pct = lambda n: QS[n]['pct'] or ''
synopsis = [
    '# Washington: tribal health and ICWA duties, what public records show', '',
    f"Scope: what federal and Washington law require when a Native child is in a custody case (notice to the tribe, a qualified expert witness, placement preferences, the state's own monitoring), what Washington's child welfare agency (DCYF) found when it reviewed its own cases in 2025, and what CMS records show about IHS and tribal hospitals. {D('statewide')} {D('rcw')} {D('hgi')}",
    f"Sources: DCYF's 2025 Indian Child Welfare case review and reviewer's guide, chapter 13.38 RCW, 25 U.S.C. chapter 21, 25 CFR part 23, the Federal Register lists, two CMS hospital files and HCA's tribal clinic map, each fingerprinted in report 01. {D('guide')} {D('cfr')} {D('usc')}",
    f"Method: public federal and state records only, never tribal-internal data; each DCYF measure is labeled law or DCYF policy; counts are printed as DCYF prints them; no child, parent, family or tribe is named. {D('statewide')}", '',
    '## At a glance', '',
    f"- DCYF reviewed {T['T01'][0]} randomly chosen cases ({T['T01'][1]} CPS and CPS/FAR, {T['T01'][2]} CFWS) for practice from July 1, 2024. {R(SREC['Statewide'])}",
    f"- Notice: the child's tribe was given ICWA notice before the fact-finding, guardianship or termination hearing in {xy(21)} cases. {F('F01')}",
    f"- Qualified expert witness: one was appointed for the 30-day shelter care hearing in {xy(24)} cases. {F('F02')}",
    f"- Placement: Washington's placement preferences were followed in {xy(28)} cases where the tribe was not involved, and the tribe's own preference in {xy(27)}. {F('F03')}",
    f"- Monitoring: DCYF names reviews in {', '.join(map(str, YEARS))}, and says the 2025 results are not comparable to earlier ones. {F('F04')}",
    f"- Washington has no IHS or tribal hospital certified by CMS; its IHS, tribal and urban Indian health sites are clinics. {F('F06')}", '',
    '## 1. What is law and what is DCYF policy', '',
    f"- DCYF's reviewer's guide cites a statute for {len(LAWQ)} of the 28 questions (Questions {', '.join(map(str, LAWQ))}) and only its own policies for the other {28 - len(LAWQ)}. {D('guide')}",
    f"- The 24-hour tribal contact measure (Questions 3 and 4: {xy(3)} and {xy(4)}) is DCYF policy; the phrase is in neither chapter 13.38 RCW nor 25 CFR part 23. {R(QREC[3])} {R(QREC[4])}",
    f"- The statute's notice rule is certified mail, return receipt requested, to the tribe's designated agent, and no hearing until at least ten days after the tribe receives it. {Q('RCW 13.38.070(1)')} {Q('RCW 13.38.070(1), ten days')}", '',
    "## 2. Where DCYF's own documents disagree with themselves", '',
    f"- In {len(MISMATCH)} questions ({', '.join('Question ' + str(x['q']) for x in MISMATCH)}) the regional figures do not add up to the statewide figure DCYF prints; the numbers are shown here as printed, not corrected. {F('F04B')}",
    f"- The guide cites 'RCW 13.39.130' {N_1339} times; Title 13 RCW has no chapter 13.39, and the qualified expert witness section is RCW 13.38.130. {D('guide')} {D('title13')}", '',
    '## 3. Held for the admin edition', '',
    f"- One qualified expert witness figure rests on a single case. {F('F02A')}",
    f"- Luminari's own directory and the Portland BIA copy office for Washington cases. {F('F05')}",
    f"- The operator types on HCA's clinic map, read by eye. {F('F06A')}", '',
    "## What public files can't show", '',
    f"- The IHS facility list could not be fetched, so no roster of Washington's clinics by official ID is in this version. {Gt('G01')}",
    f"- Court records hold what notice was sent and what each court found; they are not public and are never pulled. {Gt('G04')}",
    f"- National ICWA case data starts with children entering care on or after October 1, 2028. {Gt('G03')}",
    f"- DCYF's earlier review reports are not held. {Gt('G05')}",
    f"- The 2026 list of tribes' designated agents is mostly page images. {Gt('G06')}",
    f"- Findings about a tribal government or its 638 program, and the tribe-operated clinics on HCA's map, are held by decision until a council-approval route exists. {Gt('G07')}",
    f"- HRSA data on urban Indian health programs was not pulled. {Gt('G02')}", '',
    '_This synopsis is sealed inside the bundle, ahead of the reports._']

rec = ['# Report 01: the record', '', '## The record in numbers', '', f"| What | Value | Unit | How counted | Source {D('statewide')} |", '|---|---|---|---|---|']
for t in b.totals:
    # a total drawn from admin-only records cites those records, so the public edition holds the row with them
    held_recs = ' '.join(R(x) for x in sorted({'T07': list(MREC.values()), 'T08': list(LREC.values())}.get(t['id'], [])))
    rec.append(f"| {t['what']} | {bc.fmtv(t['value']) if not (isinstance(t['value'], list) and any(isinstance(v, list) for v in t['value'])) else ' / '.join(', '.join(map(str, v)) or 'none' if isinstance(v, list) else str(v) for v in t['value'])} | {t['count_unit']} | {t['rule']} | {' '.join(f'[D:{S(x)}]' for x in t['doc_ids'])}{' ' + held_recs if held_recs else ''} |")
rec += ['', "## DCYF's 28 review questions, statewide", '',
        f"_'Fully achieved' is DCYF's mark on its own case file. The percentage is the one DCYF prints. 'Authority' is what DCYF's reviewer's guide cites under the question. {D('statewide')} {D('guide')}_", '',
        f"| Question | DCYF's question | Cases marked fully achieved | DCYF's printed percentage | Authority DCYF cites | Record {D('statewide')} |", '|---|---|---|---|---|---|']
for n in sorted(QS):
    if n in SINGLE_SW:
        rec.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} (a single case) | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} {F('F02A')} |")
    else:
        rec.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} |")
rec += ['', '## The same questions by DCYF region', '',
        f"_Regions are DCYF's six administrative regions. A question's regional row is held from the public edition when one of its regions rests on a single case ({len(HELD_REGIONS)} questions), so that the single case cannot be worked out from the others. {D('statewide')}_", '',
        f"| Question | Region 1 | Region 2 | Region 3 | Region 4 | Region 5 | Region 6 | Records {D('statewide')} |", '|---|---|---|---|---|---|---|---|']
for n in sorted(QS):
    if QS[n]['statewide'] is None:
        continue
    cellsx = ' | '.join(cell_txt(c) if c else '--' for c in QS[n]['regions'])
    toks = ' '.join(R(RREC[(n, k)]) for k in range(1, 7) if (n, k) in SINGLE) or R(RREC[(n, 1)])
    rec.append(f"| {n} | {cellsx} | {toks} |")
rec += ['', '## The sample', '', f"| Area | CPS and CPS/FAR cases | CFWS cases | Cases reviewed | Record {D('statewide')} |", '|---|---|---|---|---|']
for area in ['Statewide'] + [f'Region {k}' for k in range(1, 7)]:
    rec.append(f"| {area} | {SAMPLE[area][0]} | {SAMPLE[area][1]} | {SAMPLE[area][2]} | {R(SREC[area])} |")
rec += ['', '## Appendix B beside the summary tables', '',
        f"_Builder's own check, not in key v0.1. DCYF's Appendix B splits Questions 1 to 9 by program type; its statewide CPS and CFWS cells are added here and set beside the summary cell. {D('statewide')}_", '',
        f"| Question | Appendix B: CPS | Appendix B: CFWS | CPS + CFWS | Summary table | Same | Appendix B statewide cells equal their own regions | Record {D('statewide')} |", '|---|---|---|---|---|---|---|---|']
for x in APX_CHECK:
    rec.append(f"| {x['q']} | {x['cps'][0]} of {x['cps'][1]} | {x['cfws'][0]} of {x['cfws'][1]} | {x['sum'][0]} of {x['sum'][1]} | {x['summary'][0]} of {x['summary'][1]} | {'yes' if x['agrees_with_summary'] else 'no'} | "
               f"{'yes' if x['appendix_self_consistent'] else 'no: CPS regions add to ' + str(x['cps_regions_sum'][0]) + ' of ' + str(x['cps_regions_sum'][1]) + ', CFWS regions to ' + str(x['cfws_regions_sum'][0]) + ' of ' + str(x['cfws_regions_sum'][1])} | {R(QREC[x['q']])} |")
rec += ['', '## Hospitals CMS lists under tribal ownership or control, by state', '',
        f"_Counts only. The hospitals are named in the bundle's records as CMS names them; none is in Washington. {D('hgi')} {D('pos')}_", '',
        f"| State | Hospital General Information | Provider of Services (active, control type 10) | Source {D('hgi')} {D('pos')} |", '|---|---|---|---|']
by_state = sorted({r['State'] for r in hgi_t} | {r['STATE_CD'] for r in pos_t})
for stt in by_state:
    rec.append(f"| {stt} | {sum(1 for r in hgi_t if r['State'] == stt)} | {sum(1 for r in pos_t if r['STATE_CD'] == stt)} | {D('hgi')} {D('pos')} |")
rec.append(f"| WA | {WA_HGI_TRIBAL} | {sum(1 for r in pos_t if r['STATE_CD'] == 'WA')} | {D('hgi')} {D('pos')} |")
rec += ['', '## Which edition prints what', '',
        f"- Public by default. An item is admin when it rests on a single piece of evidence: a single case ({', '.join(SINGLE_LIST)}), one read-only snapshot of Luminari's own directory, or a map colour read by eye. {F('F02A')} {F('F05')} {F('F06A')}",
        f"- Findings about a tribal government or its 638 program are held by Alexander's decision of 2026-12-21; this version lists no tribe-operated clinic in either edition. {Gt('G07')}",
        f"- No figure from DCYF's table of children by tribe is carried in any file of this bundle ({T['T01T'][1]} of its {T['T01T'][0]} rows hold 1 to 3 children). {D('statewide')}",
        '', '## Sources', '']
for d_ in sorted(b.documents, key=lambda x: x['file_name']):
    size = os.path.getsize(next(pth for k_, pth in b.doc_paths.items() if b.doc_by_key[k_] == d_['doc_id']))
    rec.append(f"- {d_['file_name']}: {d_['doc_type']}; {d_['source_party']}; {d_['release']}; {d_['source_url']}; {size:,} bytes; sha256 {d_['doc_id']} [D:{S(d_['doc_id'])}]")

FT = [('F01', "Notice to the child's tribe"), ('F02', 'Qualified expert witness'), ('F02A', 'Qualified expert witness for guardianship and termination hearings (admin: a single case)'),
      ('F03', 'Placement preferences'), ('F04', "DCYF's own duty to review and monitor"), ('F04B', "Where DCYF's 2025 tables do not add up"),
      ('F05', "Luminari's own ICWA routing for Washington (admin: platform correction)"), ('F06', 'Washington has no CMS-certified IHS or tribal hospital'),
      ('F06A', "Operator types on HCA's clinic map (admin: read by eye)")]
fx = {f['finding_id']: f for f in b.findings}
KN = {'documented_anomaly': 'Documented anomaly', 'documented_contradiction': 'Record set against a stated rule', 'accountability_gap': 'A rule names a step and the files show no sign of it'}
DUTY = {'F01': 'Washington State Department of Children, Youth, and Families (DCYF)', 'F02': 'DCYF', 'F02A': 'DCYF', 'F03': 'DCYF', 'F04': 'DCYF', 'F04B': 'DCYF (as author of the report)',
        'F05': 'Luminari (Lighthouse resource directory)', 'F06': 'none: a fact about the record', 'F06A': 'none: a fact about the record'}
fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Duty-holder | Source {D('statewide')} |", '|---|---|---|---|---|---|']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"| {title} | {f['count']} {f['count_unit']} | {f['status']} | {', '.join(KN[x] for x in f['kinds'])} | {DUTY[k]} | {F(k)} |")
fin += ['', '## How each label is given', '']
for k, title in FT:
    f = fx[FID[k]]
    fin.append(f"- {title}: kind, {f['label_rule']['kind']}; status {f['status']}, {f['label_rule']['status']}. {F(k)}")
LAWS = {'F01': ['RCW 13.38.070(1)', 'RCW 13.38.070(1), ten days', '25 U.S.C. 1912(a)', '25 CFR 23.11(a)'], 'F02': ['RCW 13.38.130(2)', 'RCW 13.38.130(4)(a)', '25 U.S.C. 1912(e)', '25 CFR 23.122(a)'],
        'F02A': ['RCW 13.38.130(2)'], 'F03': ['RCW 13.38.180(2)', 'RCW 13.38.180(4)', '25 U.S.C. 1915(c)'], 'F04': ['RCW 13.38.190(1)'], 'F05': ['25 CFR 23.11(a)', '25 CFR 23.11(b)(11)']}
SRC_NOTE = {'rcw': 'chapter 13.38 RCW, certified 2024-07-12', 'usc': 'United States Code, 2023 edition', 'cfr': 'eCFR point in time 2026-12-01'}


def head(k, title):
    f = fx[FID[k]]
    out = ['', f'## {title}', '',
           f"{'Present in the bundle: computed from the files and checked' if f['status'] == 'found' else 'Candidate: computed, but a piece the comparison needs is not in the files'}; {', '.join(KN[x] for x in f['kinds'])}. Duty-holder: {DUTY[k]}. {F(k)}",
           '', f"{f['statement']} {F(k)}"]
    if k in LAWS:
        out += ['', '### What the law says', '']
        for c in LAWS[k]:
            out.append(f"- \"{LAW[c][2]}\" {c.split(', ten days')[0]}, {LAW[c][1]}; {SRC_NOTE[LAW[c][0]]}, read {READ} {Q(c)} [L:{c}] {F(k)}")
    return out


def tail(k):
    return ['', "### What these files can't show", ''] + [f'- {x} {F(k)}' for x in fx[FID[k]]['not_shown']]


def qtable(k, nums, note=None):
    out = ['', "### What DCYF's review shows", '']
    if note:
        out += [note, '']
    out += [f"| Question | DCYF's question | Cases marked fully achieved | DCYF's printed percentage | Authority DCYF cites | Record {F(k)} |", '|---|---|---|---|---|---|']
    for n in nums:
        out.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} {F(k)} |")
    return out


TYPO = f"- DCYF's guide prints the statute for Questions 23, 24 and 26 as 'RCW 13.39.130' ({N_1339} times). Title 13 RCW has no chapter 13.39; the section on qualified expert witnesses is RCW 13.38.130. It is shown here as DCYF printed it. {D('guide')} {D('title13')}"
fin += head('F01', FT[0][1]) + qtable('F01', (19, 20, 21, 22))
fin += ['', '### Related measures DCYF holds itself to by policy', '',
        f"_These five questions cite DCYF policy only. The 24-hour contact in Questions 3 and 4 is DCYF's own rule: the phrase is in neither chapter 13.38 RCW nor 25 CFR part 23. {D('guide')} {D('rcw')} {D('cfr')}_", '',
        f"| Question | DCYF's question | Cases marked fully achieved | DCYF's printed percentage | Authority DCYF cites | Record {D('statewide')} |", '|---|---|---|---|---|---|']
for n in (1, 2, 3, 4, 5):
    fin.append(f"| {n} | {QS[n]['text']} | {cell_txt(X(n))} | {pct(n)} | {auth_lbl(n)} | {R(QREC[n])} |")
fin += tail('F01')
fin += head('F02', FT[1][1]) + qtable('F02', (23, 24, 25)) + ['', '### How DCYF cites the statute', '', TYPO + ' ' + F('F02')] + tail('F02')
fin += head('F02A', FT[2][1]) + qtable('F02A', (26,)) + tail('F02A')
fin += head('F03', FT[3][1]) + qtable('F03', (27, 28)) + tail('F03')
fin += head('F04', FT[4][1])
fin += ['', '### What the record shows', '', f"| Review year | Where it is stated | Record {F('F04')} |", '|---|---|---|']
for y in YEARS:
    fin.append(f"| {y} | {b.rec_by_id[YREC[y]]['fields']['Stated In']} | {R(YREC[y])} {F('F04')} |")
fin += ['', f"- DCYF's words: \"{NOT_COMPARABLE}\". {D('statewide')} {F('F04')}",
        f"- The 2025 report says the review was done in accordance with RCW 13.38.190. {D('statewide')} {F('F04')}"] + tail('F04')
fin += head('F04B', FT[5][1])
fin += ['', '### The questions, as DCYF prints them', '',
        f"| Question | Statewide cell | Region 1 | Region 2 | Region 3 | Region 4 | Region 5 | Region 6 | Regions add to | DCYF's printed percentage | The percentage matches | Record {F('F04B')} |", '|---|---|---|---|---|---|---|---|---|---|---|---|']
for x in MISMATCH:
    n = x['q']
    match = 'the regional total' if x['pct_follows_regions'] and not x['pct_follows_printed'] else ('the statewide cell' if x['pct_follows_printed'] and not x['pct_follows_regions'] else 'both or neither')
    fin.append(f"| {n} | {cell_txt(X(n))} | " + ' | '.join(cell_txt(c) for c in QS[n]['regions']) + f" | {x['regions'][0]} of {x['regions'][1]} | {x['pct']} | {match} | {R(QREC[n])} {F('F04B')} |")
for x in APX_CHECK:
    if x['q'] in mm_q:
        fin.append(f"- Question {x['q']}: DCYF's Appendix B gives {x['cps'][0]} of {x['cps'][1]} for CPS and {x['cfws'][0]} of {x['cfws'][1]} for CFWS, which add to {x['sum'][0]} of {x['sum'][1]}. {R(QREC[x['q']])} {F('F04B')}")
for x in APX_CHECK:
    if not x['appendix_self_consistent']:
        fin.append(f"- Appendix B, Question {x['q']}: the statewide CPS cell is {x['cps'][0]} of {x['cps'][1]} while its six regions add to {x['cps_regions_sum'][0]} of {x['cps_regions_sum'][1]}; the CFWS cell is {x['cfws'][0]} of {x['cfws'][1]} and its regions add to {x['cfws_regions_sum'][0]} of {x['cfws_regions_sum'][1]}. {R(QREC[x['q']])} {F('F04B')}")
fin += tail('F04B')
fin += head('F05', FT[6][1])
fin += ['', '### What the snapshot shows', '', f"| Matching rule | ICWA contact points | In Washington, Oregon or Idaho | Naming Portland | Record {F('F05')} |", '|---|---|---|---|---|']
for nm in sorted(LREC):
    f_ = b.rec_by_id[LREC[nm]]['fields']
    fin.append(f"| {f_['Matching Rule']} | {f_['ICWA Contact Points']} | {f_['In Washington, Oregon or Idaho']} | {f_['Naming Portland']} | {R(LREC[nm])} {F('F05')} |")
fin += tail('F05')
fin += head('F06', FT[7][1])
fin += ['', '### What the CMS files show', '',
        f"- Hospital General Information ({T['T05'][0]:,} hospitals) lists {T['T05'][1]} under 'Tribal' ownership, {WA_HGI_TRIBAL} of them in Washington, and {WA_HGI_FED} 'Government - Federal' hospitals in Washington. {D('hgi')} {F('F06')}",
        f"- The Provider of Services file lists {T['T05'][2]} active hospitals under tribal control (type 10), and {WA_POS} active Washington hospitals under federal or tribal control (types 05 and 10). {D('pos')} {F('F06')}"]
for c in POS_ONLY:
    fin.append(f"- CCN {c}, a hospital in {POS_BY[c]['STATE_CD']}, is in the Provider of Services file and not in Hospital General Information: a seam between two CMS files, not a missing hospital. {R(PREC[c])} {F('F06')}")
for c in HGI_ONLY:
    fin.append(f"- CCN {c} is in Hospital General Information and not in the Provider of Services file. {R(HREC[c])} {F('F06')}")
fin += tail('F06')
fin += head('F06A', FT[8][1])
fin += ['', '### The map labels', '', f"| Map label | Operator type by colour | How read | Record {F('F06A')} |", '|---|---|---|---|']
for label, _, kind in HCA_READ:
    fin.append(f"| {label} | {kind} | by eye against the legend | {R(MREC[label])} {F('F06A')} |")
fin += tail('F06A')

gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', '']
for gk in sorted(G):
    g = next(x for x in b.gaps if x['gap_id'] == G[gk])
    gap.append(f"- {g['required_item']}: {g['why_required']}. Holds back: {g['blocks']}. Usually from: {g['where_it_usually_comes_from']}." + (f" Flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" {Gt(gk)}")
gap += ['', '## Conflicts between documents', '',
        f"- None recorded between two documents. The mismatches inside DCYF's own report are a finding, not a conflict between documents. {F('F04B')}"]

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address and sha256; the same 22 files are fingerprinted in the key folder's pinned_inputs_sha256.txt. {D('statewide')}",
      f"- The answer key (WA_TRIBAL_HEALTH_ICWA_KEY v0.1) and a separate recount were committed before this builder was written; the recount reads the same files with its own code. {D('statewide')}",
      f"- Each law quote names its section and sentence and was found word for word in the pinned text of chapter 13.38 RCW, 25 U.S.C. chapter 21 or 25 CFR part 23. {D('rcw')} {D('usc')} {D('cfr')}",
      f"- DCYF's figures are in the statewide report's question tables; the authority under each question is in the reviewer's guide. {D('statewide')} {D('guide')}",
      f"- The CMS counts come from the 'Hospital Ownership' column and from GNRL_CNTL_TYPE_CD and PGM_TRMNTN_CD. {D('hgi')} {D('pos')}",
      f"- The Lighthouse snapshot carries the SQL that produced it. {D('lighthouse')}",
      '', '## Each finding and its records', '']
for k, title in FT:
    f = fx[FID[k]]
    pk.append(f"- {title}: {f['count']} {f['count_unit']}, {len(f['record_ids'])} record{'' if len(f['record_ids']) == 1 else 's'}. {F(k)}")

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec, 'report/02-findings.md': fin,
           'report/03-gaps-and-conflicts.md': gap, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {
    'key': 'WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json',
    'finding_key_map': {'F01': 'F01', 'F02': 'F02', 'F02A': 'F02 (admin part: Question 26)', 'F03': 'F03', 'F04': 'F04', 'F04B': 'F04 (table mismatches)', 'F05': 'F05', 'F06': 'F06', 'F06A': 'F06 (admin part: HCA map colours)'},
    'finding_ids': FID,
    'decided': "Alexander, 2026-12-21 03:27 UTC (decision card): scope approved; findings about a tribal government or its 638 program are held admin-only until a council-approval route exists; federal and state duty-holders are public.",
    'visibility_rule': "public by default; admin where an item rests on a single piece of evidence (here: single-case cells, one snapshot of Luminari's own directory, map colours read by eye), reason single_record (Alexander, 2026-12-19 09:21 UTC). A question's regional row is held from the public edition when one of its regions is a single case. Tribe-operated clinics are not listed in either edition.",
    'table_mismatches': MISMATCH, 'appendix_b_check': APX_CHECK, 'single_case_cells': SINGLE_LIST,
    'supersedes': SUPERSEDES,
    'beyond_key': ['T13: Appendix B set beside the summary tables (a check the key does not hold)'],
}, extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (tribal health and ICWA lane)'
meta['pdftotext'] = subprocess.run(['pdftotext', '-v'], capture_output=True, text=True).stderr.split('\n')[0]
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
