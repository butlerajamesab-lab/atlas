#!/usr/bin/env python3
"""Sealed bundle for the guardian ad litem lane, Washington: the law, one county read closely, and 31 courts' complaint rules.

DRAFT. Built on the shared core (export-format/tools/bundle_core.py). Nothing in the shared tools is changed.

It reads the 72 pinned files (each checked against its sha256) and this folder's words file. It reads nothing from the answer
key: the key is registered as a document and nothing more. Every count below is made here from the pinned files. The wording of
the findings follows the key; each number in it that is a count is filled in from the count made here, and every passage in single
quotes is looked up in its source, so a changed source or a changed word stops the build.

Three values are not counted here because they describe the key's own second count (how many sentences it looked up). They are
carried as such and marked so in the bundle (CARRIED below).

Names: the saved reading of Whatcom County's registry holds names, phone numbers and e-mail addresses. This builder counts its rows
and writes none of those values anywhere. No child, parent, complainant, volunteer or guardian is named. No cause number is carried.

Usage: python3 -I build_guardian_ad_litem_bundle.py WA <pinned_root> <pinned_list.txt> <export-format tools dir> <bundle_dir> <key.json>
  <pinned_root> holds foster-care-lane/ and guardian-ad-litem-lane/ as the pinned list names them.
Needs poppler's pdftotext on PATH and the pypdf package (page counts and file details).
"""
import csv, glob, html, io, json, os, re, subprocess, sys

STATE, ROOT, PINLIST, TOOLS, OUT, KEYP = sys.argv[1:7]
assert STATE == 'WA', 'only Washington has a source table so far'
sys.path.insert(0, TOOLS)
import bundle_core as bc   # noqa: E402
import pypdf               # noqa: E402

BUILDER_VERSION = '0.1.0'
NAME = 'wa-guardian-ad-litem-2026-12-v1'
KEY_NAME = 'WA_GUARDIAN_AD_LITEM_KEY_v0.5.json'
KEY_SHA = '129ebb25a5d92910b98271301564bd641922b5d5e6b21154e63896121e17f496'
PINLIST_SHA = 'aadd48e831bf6f9d6196813a6fd61226101e79ce3b0f7fdcd722c7bc861e3889'
READ = '2026-12-23'
S = bc.S
HERE = os.path.dirname(os.path.abspath(__file__))
WORDSP = os.path.join(HERE, 'guardian_ad_litem_packet_words.json')
WORDS = json.load(open(WORDSP, encoding='utf-8'))


def need(ok, what):
    if not ok:
        raise bc.BuildError('a check in the builder failed: ' + what)


# the pinned files ------------------------------------------------------------------------------------------------------
need(bc.sha_f(PINLIST) == PINLIST_SHA, 'the pinned list is the one the key names')
PINNED = {r['path']: (r['sha256'], int(r['bytes'])) for r in csv.DictReader(open(PINLIST, encoding='utf-8'), delimiter='\t')}
need(len(PINNED) == 72, '72 pinned files')
LAWD, WEBD = 'foster-care-lane/wa-courts-2026-12-v1/inputs/', 'foster-care-lane/wa-whatcom-2026-12-v1/'
GALD, CTYD = 'guardian-ad-litem-lane/wa-2026-12-v1/', 'guardian-ad-litem-lane/wa-counties-2026-12-v1/'
P = lambda rel: os.path.join(ROOT, rel)


def short(rel):
    """A short name for each pinned file."""
    n = os.path.basename(rel)
    if n.startswith('RCW_'): return n[:-4]
    if n.startswith('GALR_'): return n[:-4]
    if '/read-in-browser/' in rel: return 'WEB' + n.split('_')[0]
    if n.startswith('whatcom_33851'): return 'POLICY'
    if n.startswith('whatcom_87342'): return 'RULES'
    if n.startswith('aoc_gal'): return 'AOC_' + re.sub(r'aoc_gal_program_(item_)?|\.html', '', n)
    if n.startswith('OCR_'): return 'OCR_' + n[8:-8]
    if n.startswith('LCR_King_SUP_ER'): return 'King_' + n[13:-4]
    if n.startswith('LCR_'): return re.sub(r'_SUP.*', '', n[4:])
    if n.startswith('page_'): return 'PAGE_' + {'benton': 'Benton_Franklin', 'lewis_': 'Lewis', 'thurst': 'Thurston', 'whitma': 'Whitman'}[n[5:11]]
    return {'localsupbycrt.html': 'LIST', 'localsupbycrt_king.html': 'KINGLIST', 'second-read-2026-12-23.json': 'SECOND', 'structure-read-2026-12-23.json': 'STRUCT',
            'RECEIPT-read-in-browser.tsv': 'RECEIPT_WEB'}.get(n) or 'RECEIPT_' + rel.split('/')[-2]


SHORT = {short(r): r for r in PINNED}
need(len(SHORT) == len(PINNED), 'every pinned file has its own short name')
for rel, (sha, size) in PINNED.items():
    need(bc.sha_f(P(rel)) == sha and os.path.getsize(P(rel)) == size, 'pinned file unchanged: ' + rel)
tsv = lambda path: list(csv.DictReader(open(path, encoding='utf-8', newline=''), delimiter='\t'))
WEBR, COUR, DOCR, AOCR = (tsv(P(SHORT[k])) for k in ('RECEIPT_WEB', 'RECEIPT_county-sites', 'RECEIPT_whatcom-documents', 'RECEIPT_inputs'))
SIDE = {}   # receipts that stand beside the pinned files but are not themselves pinned: used for addresses and fetch times only
for folder in (LAWD, CTYD + 'inputs/state-courts-site/'):
    for r in tsv(P(folder + 'RECEIPT.tsv')):
        SIDE[folder + r['file']] = r
ADDR = {}
for rel, (sha, _) in PINNED.items():
    n, r = os.path.basename(rel), None
    if rel in SIDE: r = SIDE[rel]
    elif rel.startswith(GALD + 'inputs/aoc'): r = next(x for x in AOCR if x['path'].endswith(n))
    elif '/county-sites/' in rel: r = next((x for x in COUR if x['file'] == n), None)
    elif n.startswith('whatcom_'): r = next(x for x in DOCR if x['path'] == n); r = dict(r, url=r['county_url'], fetched_utc=r['received_utc'])
    elif '/read-in-browser/' in rel: r = next(x for x in WEBR if x['saved_reading'].endswith(n)); r = dict(r, fetched_utc=r['read_utc'], sha256=r['saved_reading_sha256'])
    if r: need(r['sha256'] == sha, 'receipt and pinned list agree on ' + rel)
    ADDR[rel] = (r['url'], r['fetched_utc']) if r else ('project files (not a government address)', '')

b = bc.Bundle(NAME, os.path.abspath(__file__), 'guardian_ad_litem_lane_builder', BUILDER_VERSION,
              {'state': STATE, 'lane': 'guardians ad litem', 'part': 'family law and dependency cases; Whatcom County read closely; the complaint rules of 31 superior courts',
               'not_in_this_part': ['guardianship cases under Title 11 RCW', "Spokane's local rules", "five Whatcom County documents not read", 'volunteer advocate programs as organizations', 'every other state'],
               'sources_pinned_on': READ})
LANE = 'Luminari, guardian ad litem lane (not a government file)'


def kind_of(k, rel):
    if k.startswith('RCW'): return 'statute', 'Washington State Legislature, Office of the Code Reviser', 'Revised Code of Washington, as published on the read date'
    if k.startswith('GALR'): return 'court_rule', 'Washington Courts (state court rules)', 'Superior Court Guardian ad Litem and Court Visitor Rules, as published on the read date'
    if k.startswith('AOC'): return 'court_administration_page', 'Washington State Administrative Office of the Courts', 'page as shown on the read date'
    if k.startswith('WEB'): return 'county_court_page_reading', 'Whatcom County Superior Court Administration', 'text of the page as read in a browser on the read date'
    if k == 'POLICY': return 'county_court_policy', 'Whatcom County Superior Court', 'policy WCO 9.00 to 9.07; no adoption date is printed in it'
    if k == 'RULES': return 'local_court_rule', 'Whatcom County Superior Court', 'Local Rules Effective September 1, 2025'
    if k in ('LIST', 'KINGLIST'): return 'court_rule_list_page', 'Washington Courts', 'page as shown on the read date'
    if k.startswith('OCR_'): return 'machine_reading_of_page_pictures', LANE, 'made with tesseract from the rules file of the same name, 2026-12-23'
    if k.startswith('PAGE_'): return 'county_court_page', 'the county superior court', 'page as shown on the read date'
    if k.startswith('RECEIPT') or k in ('SECOND', 'STRUCT'): return 'reading_or_download_record', LANE, 'written on the read date'
    return 'local_court_rule', 'the superior court named in the file, ' + ('from the county site' if '/county-sites/' in rel else 'as hosted on the state courts site'), 'as published on the read date'


NPAGES = {}
for k, rel in sorted(SHORT.items()):
    if rel.endswith('.pdf'):
        NPAGES[k] = len(pypdf.PdfReader(P(rel)).pages)
    typ, party, release = kind_of(k, rel)
    b.doc(k, P(rel), typ, party, ADDR[rel][0], release, READ, expect_sha=PINNED[rel][0], page_count=NPAGES.get(k))
b.doc('pinlist', PINLIST, 'pinned_file_list', LANE, 'Atlas repository, docs/keys/guardian-ad-litem/' + os.path.basename(PINLIST), 'written with answer key v0.5, 2026-12-23', READ, expect_sha=PINLIST_SHA)
b.doc('key', KEYP, 'answer_key', LANE, 'Atlas repository, docs/keys/guardian-ad-litem/' + KEY_NAME, 'answer key v0.5, 2026-12-23', READ, expect_sha=KEY_SHA)
b.doc('words', WORDSP, 'packet_wording', LANE, 'Atlas repository, scripts/lanes/guardian-ad-litem-2026-12/' + os.path.basename(WORDSP), 'the wording of this packet', READ)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'
R = lambda rid: f'[R:{S(rid)}]'


# source texts ----------------------------------------------------------------------------------------------------------
def squash(t):
    for x, y in (('\u2018', "'"), ('\u2019', "'"), ('\u201c', '"'), ('\u201d', '"'), ('\u2013', '-'), ('\u2014', '-'), ('\xa0', ' '), ('\u200b', ''), ('\xad', '')):
        t = t.replace(x, y)
    return re.sub(r'\s+', ' ', t).strip()


PLAIN = 'curly quotes, long dashes and non-breaking spaces made plain, whitespace collapsed; the quote must be in that text, character for character'
TEXT_RULE = {'pdf': 'text of the saved PDF, page by page, from pdftotext -raw, page numbers standing alone at the top or foot of a page left out; ' + PLAIN,
             'htm': 'text of the saved page: script and style blocks dropped, tags replaced by a space, entities unescaped, a space left before a comma, semicolon or period removed; ' + PLAIN,
             'ocr': 'MACHINE READING: the saved file is pictures of pages, and the words are what a text recognition program read from them; ' + PLAIN,
             'web': "text of the county's page as read in a browser; " + PLAIN}
PICTURES = {k[4:] for k in SHORT if k.startswith('OCR_')}
_p = {}


def pages(k):
    """One string for each page. A rules file that is page pictures is read from its saved machine reading."""
    if k not in _p:
        rel = SHORT['OCR_' + k if k in PICTURES else k]
        if rel.endswith('.pdf'):
            out = []
            for pg in subprocess.run(['pdftotext', '-raw', P(rel), '-'], check=True, capture_output=True, text=True).stdout.split('\f')[:NPAGES[k]]:
                ls = [l for l in pg.split('\n') if l.strip('\u200b \t\r')]
                while ls and re.fullmatch(r'[\s\u200b]*\d+[\s\u200b]*', ls[-1]): ls.pop()
                while ls and re.fullmatch(r'[\s\u200b]*\d+[\s\u200b]*', ls[0]): ls.pop(0)
                out.append(squash('\n'.join(ls)))
        elif rel.endswith(('.htm', '.html')):
            t = open(P(rel), encoding='utf-8', errors='replace').read()
            t = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', t, flags=re.S | re.I)
            out = [re.sub(r' ([,;.])', r'\1', squash(html.unescape(re.sub(r'<[^>]+>', ' ', t))))]
        elif k in PICTURES:
            out = [squash(x) for x in open(P(rel), encoding='utf-8', errors='replace').read().split('\f')]
            need(len(out) == NPAGES[k], 'the machine reading has one part for each page: ' + k)
        else:
            out = [squash(open(P(rel), encoding='utf-8').read().split('\n---\n', 1)[1])]
        _p[k] = out
    return _p[k]


text = lambda k: ' '.join(pages(k))
rule_of = lambda k: TEXT_RULE['ocr' if k in PICTURES else 'web' if k.startswith('WEB') else 'pdf' if SHORT[k].endswith('.pdf') else 'htm']
has = lambda k, *ph: all(x in text(k) for x in ph)
n = lambda w, t: len(re.findall(re.escape(w), t, re.I))


def pick(pat, t, flags=0):
    m = re.search(pat, t, flags)
    need(m, 'pattern found: ' + pat)
    return m


NUMW = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
WNUM = {v: k for k, v in NUMW.items()}
num = lambda w: int(w) if w.isdigit() else NUMW[w.lower()]


def between(t, a, z):
    i = t.index(a)
    return t[i:t.index(z, i)]


# counts ----------------------------------------------------------------------------------------------------------------
T = {}
FAM, DEP, REGF, REGD, FEEF, FEED = 'RCW_26.12.175', 'RCW_13.34.100', 'RCW_26.12.177', 'RCW_13.34.102', 'RCW_26.12.183', 'RCW_13.34.108'
VERBS = {'may_appoint_a_guardian_ad_litem': 'may appoint a guardian ad litem', 'shall_appoint_a_guardian_ad_litem': 'shall appoint a guardian ad litem', 'unless_good_cause': 'unless a court for good cause finds',
         'may_appoint_a_suitable_person_to_act_as_guardian_ad_litem': 'appoint a suitable person to act as guardian ad litem', 'requirement_may_be_deemed_satisfied_by_an_independent_attorney': 'deemed satisfied if the child is represented by an independent attorney',
         'shall_immediately_appoint_the_person_recommended_by_the_program': 'shall immediately appoint the person recommended'}
T['T01_two_case_types'] = {lab: {k: text(d).count(w) for k, w in VERBS.items()} for lab, d in (('family_law_RCW_26.12.175', FAM), ('dependency_RCW_13.34.100', DEP))}


def registry(d):
    t = text(d)
    gr = pick(r'the appointed guardian ad litem (.+?), (charges .+?), or (has .+?), the party may, within (\w+) judicial days from the appointment, move', t)
    return {'rotational_registry_system': 'establish a rotational registry system' in t, 'list_of_three_over_100000_population': 'over one hundred thousand, a list of three names' in t,
            'judicial_days_to_strike': num(pick(r'may, within (\w+) judicial days, strike one name', t).group(1)), 'judicial_days_to_move_for_substitution': num(gr.group(4)),
            'rotation_does_not_apply_to_casa_programs': 'registry system shall not apply to court-appointed special advocate programs' in t,
            'shall_remove_for_misrepresented_qualifications': 'shall remove any person from the guardian ad litem registry who' in t and 'his or her qualifications' in t,
            'removal_wording': pick(r'from the guardian ad litem registry who (.+?)\.', t).group(1), 'substitution_grounds': [gr.group(i) for i in (1, 2, 3)],
            'list_of_three_given_with_background_record_and_hourly_rate': bool(re.search(r'given to the parties along with the background information.{0,45}, including their hourly rate for services', t)),
            'child_support_subregistry': 'subregistry' in t}


T['T02_registry_rule'] = {'family_law_RCW_26.12.177': registry(REGF), 'dependency_RCW_13.34.102': registry(REGD)}
DEPS = [DEP, REGD, 'RCW_13.34.105', 'RCW_13.34.107', FEED]
paysub = between(text(FAM), '(d) The court shall enter an order for costs', '(2)(a) If the guardian')
FEES = (FEED, FEEF)
T['T03_who_pays'] = {
    'family_law_RCW_26.12.175': {'parents_according_to_ability_to_pay': 'either or both parents to pay for the costs of the guardian ad litem, according to their ability to pay' in paysub,
                                 'county_if_both_parents_indigent': 'If both parents are indigent, the county shall bear the cost' in paysub, 'subject_to_appropriation': 'subject to appropriation' in paysub,
                                 'monthly_itemized_accounting': 'itemized accounting of their time and billing for services each month' in paysub, 'court_may_order_either_or_both_parents': 'The court may order either or both parents' in paysub,
                                 'word_only_in_subsection_1_d': len(re.findall(r'\bonly\b', paysub, re.I)), 'words_local_court_rule_in_the_section': n('local court rule', text(FAM))},
    'dependency_sections_read': DEPS, 'dependency_word_counts': {w: sum(n(w, text(d)) for d in DEPS) for w in ('indigent', 'ability to pay', 'county shall bear', 'shall pay')},
    'court_sets_hourly_rate_and_maximum': {d: has(d, 'shall specify the hourly rate', 'shall specify the maximum amount') for d in FEES},
    'except_as_provided_by_local_court_rule': {d: has(d, 'shall apply except as provided by local court rule') for d in FEES},
    'maximum_is_the_amount_chargeable_without_additional_court_review_and_approval': {d: has(d, 'may charge without additional court review and approval') for d in FEES},
    'rates_set_in_the_order_of_appointment_or_earliest_date_and_before_billing': {d: has(d, 'in the order of appointment or at the earliest date', 'prior to the guardian ad litem billing') for d in FEES},
    'opens_with_an_exception_for_the_subregistry': {d: bool(re.search(r'Fees\. Except for guardians ad litem appointed by the court from the subregistry', text(d))) for d in FEES},
    'covers_an_investigator': {d: n('investigator', text(d)) > 0 for d in FEES}}
BOTH = (DEP, FAM)


def items_listed(d):
    seg = between(text(d), 'record shall include, but is not limited to', 'The background information record shall be updated')
    got = re.findall(r'\(([a-z])\) [A-Z]', seg)
    need(got == [chr(97 + i) for i in range(len(got))], 'the letters run in order in ' + d)
    return len(got)


def record_of(d):
    return between(text(d), 'shall maintain a background information record', 'as necessary for their safety')


T['T04_background_record'] = {
    'lettered_items': {d: items_listed(d) for d in BOTH},
    'home_address_and_home_telephone_left_out': {d: 'such as home addresses and home telephone numbers' in record_of(d) for d in BOTH},
    'volunteer_may_use_maiden_name_or_pseudonym': {d: 'allow the use of maiden names or pseudonyms' in record_of(d) for d in BOTH},
    'words_for_an_official_number': {d: {w: n(w, text(d)) for w in ('bar number', 'license', 'identification number', 'cause number')} for d in BOTH},
    'item_g_court_and_cause_number_of_a_removal_for_cause': {d: 'the name of the court and the cause number of any case in which the court has removed the person for cause' in between(text(d), '(g) The names', '(h)') for d in BOTH},
    'program_shall_maintain_the_record': {d: 'program shall maintain a background information record' in text(d) for d in BOTH},
    'guardian_outside_a_program_provides_the_record_to_the_court': {d: 'is not a member of a guardian ad litem program' in text(d) and 'shall provide the background information record to the court' in text(d) for d in BOTH},
    'must_list_number_of_appointments_and_counties': {d: '(f) Number of appointments as a guardian ad litem' in text(d) and 'county or counties of appointment' in text(d) for d in BOTH}}
g1, g7 = text('GALR_1'), text('GALR_7')
G7L = re.findall(r'\(([a-z])\) [A-Z]', g7)
need(G7L == [chr(97 + i) for i in range(len(G7L))], 'the paragraphs of GALR 7 run in order')
lim = pick(r'longer than (\d+) days for complaints filed while a case is pending or (\d+) days for complaints filed subsequent', g7)
amended = lambda t: pick(r'Amended effective (\w+ \d+, \d{4})\.\]', t).group(1)
T['T05_statewide_grievance_rule'] = {
    'GALR_1_titles_covered': sorted(int(x) for x in pick(r'pursuant to Title (\d+), (\d+), or (\d+) RCW', g1).groups()), 'GALR_1_defines_registry': 'Registry shall mean the list of people authorized by the court' in g1,
    'GALR_7_lettered_minimums': len(G7L), 'GALR_7_limit_days_case_pending': int(lim.group(1)), 'GALR_7_limit_days_case_concluded': int(lim.group(2)),
    'GALR_7_separate_procedures_pending_and_concluded': 'shall establish separate procedures' in g7, 'GALR_7_confidential_until_merit_found': 'confidentiality of complaints until merit has been found' in g7,
    'GALR_7_record_kept_for_courts_own_reference': 'For its own reference purposes, the court shall maintain a record' in g7, 'GALR_7_removal_notice_to_state_courts_office': 'send notice of such removal to the Office of the Administrator of the Courts' in g7,
    'GALR_7_forwarded_not_less_than': pick(r'not less than (\w+), forward', g7).group(1), 'GALR_7_word_public': len(re.findall(r'\bpublic', g7, re.I)),
    'GALR_7_fair_treatment_appearance_of_fairness_and_conflict': 'appearance-of-fairness and conflict issues' in g7, 'GALR_7_accommodates_volunteer_program_grievance_procedures': 'shall accommodate the grievance procedures of Court Appointed Special Advocate(s)' in g7,
    'GALR_7_guardian_may_respond_to_the_complaint': 'who is the subject of a complaint to respond to the complaint' in g7, 'GALR_7_record_includes_sanctions_issued': 'and of any sanctions issued' in g7,
    'GALR_1_also_reaches_RCW_4.08.050_and_4.08.060': 'shall also apply to guardians ad litem appointed pursuant to RCW 4.08.050 and RCW 4.08.060' in g1,
    'GALR_1_leaves_out_SPR_98.16W_and_chapter_11.96A': bool(re.search(r'shall not be applicable to guardians ad litem appointed pursuant to .{0,40}98\.16W and chapter 11\.96A RCW', g1)),
    'GALR_1_amended_effective': amended(g1), 'GALR_7_amended_effective': amended(g7),
    'statute_note_2000_c_124_s_16_each_superior_court_shall_adopt_grievance_rules': bool(re.search(r'Each superior court shall adopt rules establishing and governing procedures for filing.{0,140}\[ ?2000 c 124 s 16', text(DEP)))}
AOC = sorted(k for k in SHORT if k.startswith('AOC_'))
aoc = ' '.join(text(k) for k in AOC)
T['T06_state_courts_office_pages'] = {
    'pages_pinned': len(AOC), 'each_superior_court_maintains_a_registry': 'Each superior court maintains a list, or registry' in aoc, 'each_superior_court_has_a_grievance_procedure': 'Each superior court has a procedure for filing a grievance' in aoc,
    'application_to_each_superior_court': 'Application must be made to each superior court' in aoc, 'training_does_not_place_a_name_on_a_registry': "does not automatically place your name on a county's" in aoc,
    'grievance_procedures_vary_by_county': 'Grievance procedures vary by county' in aoc, 'words_statewide_registry_or_statewide_list': len(re.findall(r'statewide (?:registry|list)', aoc, re.I)),
    'larger_courts_linked': pick(r'some of the larger courts are provided? below: ((?:[A-Z]\w+ )+?)Governing', aoc).group(1).split(), 'volunteer_program_pointed_to': pick(r'www\.(\w+\.org)', text('AOC_317')).group(1)}
w455, w456, w460 = text('WEB455'), text('WEB456'), text('WEB460')
cur, train = text('RCW_2.56.030'), text('AOC_2622')
T['T07_training'] = {
    'statute_RCW_2.56.030_15_statewide_curriculum': 'a comprehensive statewide curriculum for persons who act as guardians ad litem' in cur, 'statute_names_titles': pick(r'act as guardians ad litem under (Title \d+ or \d+ RCW)', cur).group(1),
    'state_page_names_trainers': {x: x in train for x in ('King County Bar Association', 'Kitsap Legal Aid Services')}, 'state_page_title_11_model_training_by_dshs': 'Department of Social and Health Services is tasked with developing model training' in train,
    'whatcom_page_says_state_does_not_provide_training': 'the state does not provide training' in w456,
    'training_required_prior_to_appointment': {d: bool(re.search(r'must comply with the training requirements.{0,40}, prior to their appointment', text(d))) for d in (REGD, REGF)},
    'volunteers_may_use_alternative_training_approved_by_state_courts_office': {d: has(d, 'may comply with alternative training requirements approved by the administrative office of the courts') for d in (REGD, REGF)},
    'curriculum_shall_be_made_available_date': pick(r'curriculum shall be made available (\w+ \d, \d{4})', cur).group(1),
    'curriculum_shall_be_made_available_to_judges_court_personnel_and_guardians': 'available to all superior court judges, court personnel, and all persons who act as guardians ad litem' in cur,
    'family_law_additional_training_when_it_is_available': bool(re.search(r'additional relevant training.{0,30}when it is available', text(REGF)))}
second, struct = (json.load(open(P(SHORT[k]), encoding='utf-8')) for k in ('SECOND', 'STRUCT'))
webrows, pdfrows = [r for r in WEBR if r['saved_reading']], [r for r in WEBR if not r['saved_reading']]
again = [(second['p' + re.search(r'/(\d+)/', r['url']).group(1)], r) for r in webrows]
T['T08_whatcom_pages'] = {
    'pages_read': len(webrows), 'documents_fingerprinted_not_read': len(pdfrows), 'documents_bytes_together': sum(int(r['page_bytes_at_read']) for r in pdfrows),
    'second_read_sentences_asked': sum(s['asked'] for s, _ in again), 'second_read_sentences_found': sum(s['found'] for s, _ in again),
    'second_read_pages_with_same_sha256_as_first': sum(s['sha256'] == r['page_sha256_at_read'] for s, r in again), 'second_read_pages_with_same_bytes_as_first': sum(s['bytes'] == int(r['page_bytes_at_read']) for s, r in again)}

# The registry page. Its rows hold names, phone numbers and e-mail addresses. Only counts, column names and the two fee columns leave this block.
raw = open(P(SHORT['WEB4432']), encoding='utf-8').read().split('\n---\n', 1)[1]
body, menu = raw.split('\nComplaint Procedure\n', 1)
COLS = [c.strip() for c in re.split(r'\n\s*', body[body.index('\nName'):body.index('Other Information') + 17]) if c.strip()]
rows = re.findall(r'\$([\d,]+)\s+\$([\d,]+)', body)
edu = re.findall(r'(\S+)\s+\$[\d,]+\s+\$[\d,]+', body)
RETAIN, HOURLY = (sorted(int(r[i].replace(',', '')) for r in rows) for i in (0, 1))
tail = body[body.index('Other Information') + 17:]
T['T09_whatcom_family_law_registry'] = {
    'page_marked_updated': pick(r'\(Updated ([\d/]+)\)', body).group(1), 'people_listed': len(rows), 'columns': COLS,
    'columns_holding_an_official_number': sum(bool(re.search(r'number|\bbar\b|licen|\bID\b|\bUBI\b', c, re.I)) for c in COLS),
    'marked_inactive': len(re.findall(r'\bInactive\b', tail)), 'marked_mentor': len(re.findall(r'\bMentor\b', tail)),
    'education': {e: edu.count(e) for e in sorted(set(edu))},
    'posted_retainer_dollars_sorted': RETAIN, 'posted_retainer_min': RETAIN[0], 'posted_retainer_max': RETAIN[-1],
    'posted_hourly_dollars_sorted': HOURLY, 'posted_hourly_min': HOURLY[0], 'posted_hourly_max': HOURLY[-1],
    'other_registries_named_in_the_page_menu': [x.strip() for x in menu.split('\n') if re.match(r'\s*(Title 11|Adoption|Minor Settlement)', x)]}
REGN = len(rows)
del raw, body, tail, rows, edu, menu
need(second['p4432']['data_rows'] == REGN == second['p4432']['has_phone'], "the page's own table and the saved reading hold the same number of rows")
T['T10_whatcom_appointment_and_fees'] = {
    'family_law_from_registry': 'domestic relations, guardians ad litem will be appointed from the registry' in w455, 'parties_may_stipulate': 'the parties may stipulate to the appointment' in w455,
    'strike_list_of_next': num(pick(r'strike list of the next (\w+) eligible', w455).group(1)), 'dependency_rotational_and_caseload_through_juvenile_court': 'on a rotational and caseload basis through Juvenile Court' in w455,
    'dependency_preference_for_volunteers': 'Preference will be given for Volunteer' in w455, 'parties_pay_equal_share_presumed': 'the presumption is that the parties will equally share the cost' in w455,
    'privately_represented_presumed_able_to_pay': 'he or she is presumed to be able to pay' in w455, 'county_pays_only_if_indigent_and_presumption_rebutted': bool(re.search(r'Only if a party is found to be indigent and any presumption .{0,60} is rebutted will the county pay', w455)),
    'named_guardian_may_decline': 'The named GAL may decline to accept a case' in w455}
block = open(P(SHORT['WEB460']), encoding='utf-8').read().split('\n---\n', 1)[1]
block = block[:block.index("following receipt of the Guardian Ad Litem's response.")]
c460 = squash(block)
AUTH = r'authority to issue (.+?) from the registry'
outcomes = lambda t: len(re.findall(r'written admonishment|written reprimand|additional training|suspend or remove', pick(AUTH, t).group(1)))
grounds_web = [l for l in block[block.index('Guardian ad Litem has:'):block.index('Upon receipt of a written response')].split('\n')[1:] if l.strip()]
sub = lambda pat, t: len(re.findall(pat, t, re.I))
T['T11_whatcom_complaint_procedure'] = {
    'goes_to_the_courts_own_advisory_committee': "The Court's Guardian Ad Litem Advisory Committee" in c460 and 'will administer complaints about guardians ad litem' in c460,
    'months_after_discharge': int(pick(r'\((\d+)\) months of the court', c460).group(1)), 'must_bear_signature_name_and_address': 'must bear the signature, name and address of the person' in c460,
    'may_forward_to_assigned_judicial_officer_if_case_ongoing': 'may forward the complaint to an assigned judicial officer' in c460, 'pending_case_complaint_declined': 'a case then pending in the court and decline to review' in c460,
    'trial_judge_remains_uninformed': 'that the trial judge remains uninformed' in c460, 'choices_the_committee_has_on_review': c460.count('Make a finding that'),
    'guardian_response_business_days': int(pick(r'within (\d+) business days', c460).group(1)), 'merit_grounds_listed': len(grounds_web), 'outcomes_listed': outcomes(c460),
    'complainant_and_guardian_notified_in_writing': "shall be notified in writing of the Committee's decision" in c460,
    'main_block_words': {'public': sub(r'\bpublic', c460), 'appeal': sub('appeal', c460), 'anonym': sub('anonym', c460), 'twentyfive': sub(r'\b25\b|twenty-five', c460), 'sixty': sub(r'\b60\b|sixty', c460)},
    'saved_reading_main_block_words': {w: sub(w, c460 + ' response') for w in ('response', 'conflict', 'fairness', 'casa', 'volunteer', 'sanction', 'record')}}
# (the closing word 'response' stands in the sentence the block is cut at, so it is put back before it is counted)

RP = pages('RULES')
rules = text('RULES')
grv = between(rules, 'GUARDIAN AD LITEM GRIEVANCE PROCEDURES (WCGAL)', 'shall advise the Presiding Judge of such removal. [Effective 9/1/00]') + 'shall advise the Presiding Judge of such removal. [Effective 9/1/00]'
parts = re.split(r'(WCGAL 7\.\d) -? ?(?=[A-Z])', grv)
SEC = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}
s2, s3, s4, s5, s6, s7 = (SEC[f'WCGAL 7.{i}'] for i in range(2, 8))
br = lambda t: re.findall(r'\[Effective [^\]]+\]', t)
resc = next(p for p in RP if p.startswith('GUARDIAN AD LITEM RULES (WCGALR'))
f94 = between(rules, 'WCSPR 94.01 - Domestic Relations', 'WCSPR 94.04')
jucr = between(rules, 'WCJuCR 2.4 - ', 'WCJuCR 6.0')
T['T12_whatcom_local_rules'] = {
    'effective': pick(r'Rules Effective (\w+ \d+, \d{4})', RP[0]).group(1), 'pages': NPAGES['RULES'], 'guardian_rules_WCGALR_rescinded': bool(re.search(r'WCGALR . RESCINDED', resc)),
    'rescinded_page_points_to': re.findall(r'See (WC\w+ [\d.]+(?: \(\w\))?(?:\(\d+\))?) for', resc), 'grievance_rules': list(SEC),
    'WCGAL_7.2_months_after_discharge': int(pick(r'\((\d+)\) months', s2).group(1)), 'WCGAL_7.2_must_bear_signature_name_and_address': 'must bear the signature, name and address' in s2,
    'WCGAL_7.3_may_forward_to_assigned_judicial_officer_if_case_ongoing': 'may forward the complaint to an assigned judicial officer' in s3, 'WCGAL_7.3_choices_on_review': len(re.findall(r'[abc]\) Make a finding that', s3)),
    'WCGAL_7.3_pending_case_complaint_declined': 'a case then pending in the court and decline to review' in s3, 'WCGAL_7.3_trial_judge_remains_uninformed': 'that the trial judge remains uninformed' in s3,
    'WCGAL_7.3_guardian_response_business_days': int(pick(r'\((\d+)\) business days', s3).group(1)), 'WCGAL_7.3_merit_grounds_listed': len(re.findall(r'\b\d\) [A-Z]', s3)), 'WCGAL_7.3_bracket': br(s3)[-1],
    'WCGAL_7.4_outcomes_listed': outcomes(s4), 'WCGAL_7.4_recommendation_goes_to_the_presiding_judge': 'recommend to the Presiding Judge that the court suspend or remove' in s4,
    'WCGAL_7.4_complainant_and_guardian_notified_in_writing': 'shall be notified in writing' in s4, 'WCGAL_7.5_confidential_unless_committee_finds_merit': 'confidential for all purposes unless the committee has determined that it has merit' in s5,
    'WCGAL_7.5_no_merit_records_not_disclosed_except_by_court_order': 'shall not be disclosed except by court order' in s5,
    'WCGAL_7.6_days_if_case_pending': int(pick(r'\((\d+)\) days of the date of receipt of the written complaint if a case is pending', s6).group(1)),
    'WCGAL_7.6_days_if_case_concluded': int(pick(r'\((\d+)\) days of the date of receipt of the written complaint if the complaint is filed subsequent', s6).group(1)), 'WCGAL_7.6_bracket': br(s6)[-1],
    'grievance_rule_brackets': {k: br(v)[0] for k, v in SEC.items()}, 'WCGAL_7.7_removal_notice_to_state_courts_office': 'notice of such removal to the Administrative Office of the Courts' in s7,
    'WCGAL_7.7_incoming_removal_notice_goes_to_presiding_judge': 'shall advise the Presiding Judge of such removal' in s7,
    'grievance_section_words': {w: n(w, grv) for w in ('appeal', 'public', 'conflict', 'fairness', 'casa', 'volunteer', 'sanction', 'record')},
    'WCSPR_94.01_appointed_from_registry_under_RCW_26.12.175': 'pursuant to RCW 26.12.175 will be appointed from the registry' in f94, 'WCSPR_94.01_registry_list_on_the_courts_website': "list is available on the court's website" in f94,
    'WCSPR_94.01_parties_encouraged_to_stipulate': 'Parties are encouraged to stipulate' in f94, 'WCSPR_94.01_strike_list_of_next': num(pick(r'names of the next (\w+) eligible', f94).group(1)),
    'WCSPR_94.01_each_party_may_strike': num(pick(r'Each party may strike (\w+) GAL', f94).group(1)), 'WCSPR_94.01_monthly_itemized_accounting': 'itemized accounting of time, billing, and costs for services each month' in f94,
    'WCSPR_94.01_payment_due_days_after_billing': int(pick(r'Payment is due \w+ \((\d+)\) days', f94).group(1)), 'WCSPR_94.01_enforced_by_contempt': 'enforced by contempt proceedings' in f94, 'WCSPR_94.01_words_jail_time': n('jail time', f94),
    'WCSPR_94.01_bracket': br(f94)[-1], 'WCJuCR_2.4_first_seeks_a_volunteer_from_the_courts_casa_program': "first seek a volunteer from the court's CASA program" in jucr,
    'WCJuCR_2.4_casa_program_managed_by_judicial_GR_29_employees': 'managed by judicial (GR 29) employees' in jucr, 'WCJuCR_2.4_otherwise_a_suitable_person_who_may_be_a_judicial_employee': 'appoint a suitable person, who may be a judicial employee' in jucr,
    'WCJuCR_2.4_court_does_not_have_a_guardian_ad_litem_program_as_defined': 'does not have a "Guardian ad litem program" as that term is defined' in jucr, 'WCJuCR_2.4_definition_cited': pick(r'is defined in (RCW [\d.]+ \(\d+\))', jucr).group(1),
    'WCJuCR_2.4_bracket': br(jucr)[-1], 'whole_document_words': {w: n(w, rules) for w in ('equally share', 'presumed to be able to pay', 'indigen')},
    'county_web_summary_saved_reading_words': {w: n(w, c460) for w in ('deemed confidential', 'court order', 'Administrative Office of the Courts')}}
pol = text('POLICY')
parts = re.split(r'POLICY: (WCO 9\.\d\d) ', pol)
PO = {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}
p0, p1, p2, p3, p4, p5, p7 = (PO[f'WCO 9.0{i}'] for i in (0, 1, 2, 3, 4, 5, 7))


def run(t):
    """How far a run (a), (b), (c) ... goes, without the (i), (ii) under one of its items."""
    k = 0
    for x in re.findall(r'\(([a-z])\) ', re.sub(r'\(i\) Discipline|\(ii\)|\(iii\)', '', t)):
        if x == chr(97 + k): k += 1
    return k


mentor = pick(r'\((\d+)\) years experience as a GAL with (\d+) completed cases', p1)
F1, F2 = between(p5, 'following language:', '-or-'), between(p5, '-or-', 'The fees and costs of the guardian ad litem shall be paid as follows')
T['T13_whatcom_guardian_ad_litem_policy'] = {
    'pages': NPAGES['POLICY'], 'policies': list(PO), 'WCO_9.00_committee_composition_items': len(re.findall(r'\b[a-d]\. [A-Z]', between(p0, '1. Composition', 'B. Committee'))),
    'WCO_9.00_guardians_on_committee_at_least': int(pick(r'At least \w+ \((\d+)\) Guardians ad Litem', p0).group(1)), 'WCO_9.00_grievances_resolved_pursuant_to_local_rules': 'investigated and resolved pursuant to Whatcom County Superior Court Local Rules' in p0,
    'WCO_9.01_application_lettered_items': run(between(p1, '(1) Application', '(2) Certification')), 'WCO_9.01_application_asks_license_or_professional_enrollment_number': 'with license or professional enrollment number' in p1,
    'WCO_9.01_application_statement_of_no_criminal_history': '(f) Statement of no criminal history' in p1, 'WCO_9.01_supporting_documentation_lettered_items': run(between(p1, 'C. SUPPORTING DOCUMENTATION', 'D. EDUCATION')),
    'WCO_9.01_state_patrol_forms_including_fingerprinting': 'criminal records checks, including fingerprinting' in p1, 'WCO_9.01_recertification_education_hours_in_prior_12_months': pick(r'minimum of ([\d.]+) related CEs', p1).group(1),
    'WCO_9.01_mentor_years_experience': int(mentor.group(1)), 'WCO_9.01_mentor_completed_cases': int(mentor.group(2)),
    'WCO_9.01_no_one_with_aps_cps_finding_or_criminal_conviction': bool(re.search(r'No Guardian ad Litem is permitted .{0,60}who has a finding .{0,90}or criminal conviction \(including any deferred or no-contest\)', p1)),
    'WCO_9.01_no_license_suspension_or_pending_action_within_years': int(pick(r'within the last \w+ \((\d+)\) years', p1).group(1)), 'WCO_9.01_cites_RCW_11.88.090': n('RCW 11.88.090', p1),
    'WCO_9.02_registry_kept_under': pick(r'Guardians ad Litem under (RCW Chapters .+?98\.16W)', p2).group(1), 'WCO_9.02_registries_shall_not_include_volunteer_or_casa_programs': 'registries shall not include any Voluntary Guardian ad Litem or CASA programs' in p2,
    'WCO_9.02_adoption_and_minor_settlement_registries_informational_only': 'maintained principally for informational purposes' in p2, 'WCO_9.02_annual_update_deadline': pick(r'Court Administrator is (\w+ \d+) of each year', p2).group(1),
    'WCO_9.02_removed_or_suspended_for_cause_after_committee_review': 'may be removed or suspended for cause after a review' in p2, 'WCO_9.02_emergency_suspension_by_court_administrator': 'suspended by the Superior Court Administrator in case of emergency' in p2,
    'WCO_9.02_reapply_no_sooner_than_months': int(pick(r'\((\d+)\) months after removal', p2).group(1)), 'WCO_9.03_title_11_strict_rotation': 'appointed in strict rotation' in p3,
    'WCO_9.03_court_may_but_is_not_obligated_to_appoint_stipulated_person': 'may, but is not obligated to, appoint a person whom all the parties have stipulated' in p3, 'WCO_9.03_court_employees_not_eligible_for_private_pay_cases': 'are not eligible to take private-pay' in p3,
    'WCO_9.04_heading_A': pick(r'A\. ((?:[A-Z]{2,} )+)The', p4).group(1).strip(), 'WCO_9.04_application_cv_and_certificates_available_to_parties_on_request': 'will be made available to parties upon request' in p4,
    'WCO_9.04_separate_file_holds_complaints_and_evaluations': 'any complaints received or performance evaluations' in p4, 'WCO_9.04_that_file_not_available_for_public_review': 'will not be available for public review' in p4,
    'WCO_9.05_no_guardian_required_to_serve_without_payment': 'shall be required to provide services without payment' in p5, 'WCO_9.05_indigency_bench_may_adopt_a_fee_scale': 'Bench may adopt a fee scale' in p5,
    'WCO_9.05_order_maximum_wording': pick(r'guardian ad litem may charge (without .+? review) and approval', F1).group(1), 'WCO_9.05_retainer_replenished_when_balance_falls_to_dollars': int(pick(r'balance falls to \$(\d+)', F2).group(1)),
    'WCO_9.05_work_suspended_if_not_replenished_within_days': int(pick(r'replenished within \w+ \((\d+)\) days', F2).group(1)), 'WCO_9.05_words_jail_time': n('jail time', p5),
    'WCO_9.05_private_pay_governed_by': pick(r'shall be governed by (RCW [\d.]+\(\w\))', p5).group(1), 'WCO_9.07_access_to_sealed_court_files_within_scope': 'files, including any sealed/confidential portions thereof' in p7,
    'whole_document_words': {w: n(w, pol) for w in ('presum', 'equal', 'indigen', 'appeal', 'title 13', '13.34', 'dependency', 'twenty-five', 'sixty')}}
whopays = text(FAM).index('The court may order either or both parents')
headings = {m.group(1): m.group(2) for m in re.finditer(r'(?<![\w(])(\d+)\) ([A-Z][^.]+?)\. ', between(rules, 'd) Minor Guardianships.', 'GUARDIAN AD LITEM RULES (WCGALR'))}
producer = pypdf.PdfReader(P(SHORT['POLICY'])).metadata.producer
T['T14_whatcom_second_reading_additions'] = {
    'policy_first_order_form_word_maximum': n('maximum', F1), 'policy_retainer_order_form_word_maximum': n('maximum', F2), 'policy_total_amount_at_the_discretion_of_the_court': 'total amount awarded shall be at the discretion of the court' in p5,
    'policy_prints_county_shall_bear_the_cost': 'county shall bear the cost' in pol, 'statute_who_pays_sentence_is_in_subsection': re.findall(r'\((\d)\)\(a\)', text(FAM)[:whopays])[-1],
    'local_rule_WCSPR_94.01_words': {w: len(re.findall(r'\b' + w, f94, re.I)) for w in ('maximum', 'per hour', 'hourly', 'rate', 'scale', 'retainer')}, 'local_rules_whole_document_words': {w: n(w, rules) for w in ('agreement by the parties', 'additional court review')},
    'statute_13.34.100_2_another_party_or_employee_shall_not_be_appointed': "Another party to the proceeding or the party's employee or representative shall not be so appointed." in text(DEP),
    'GALR_7_opening_by_or_against_guardians_or_court_visitors_titles_11_13_26': 'made by or against guardians ad litem or court visitors under Titles, 11, 13, and 26 RCW' in g7, 'GALR_7_word_month': n('month', g7),
    'GALR_7_adopted_effective': pick(r'Adopted effective (\w+ \d+, \d{4})', g7).group(1), 'WCGAL_7.1_administers_complaints_about_guardians_ad_litem': 'will administer complaints about Guardians ad Litem' in SEC['WCGAL 7.1'],
    'grievance_section_words': {'court visitor': n('court visitor', grv), 'CV': len(re.findall(r'\bCV\b', grv)), 'made by': n('made by', grv), 'registry': len(re.findall(r'\bregistry\b', grv))},
    'WCGAL_7.3_investigation_begins_when_notice_sent_to_committee': 'investigation begins on the date that the Notice of Complaint is sent' in s3,
    'WCGAL_7.4_removal_may_apply_to_each_registry_at_discretion_of_the_committee': 'may apply to each registry the Guardian ad Litem is listed on, at the discretion of the Committee' in s4,
    'policy_WCO_9.01_registry_within_sole_discretion_of_committee_and_or_bench': 'within the sole discretion of the Guardian ad Litem committee and/or' in p1,
    'policy_WCO_9.02_G_last_sentence_stops_at': pick(r'Superior Court Administrator (after review of a complaint or) H\. RE-APPLICATION', p2).group(1), 'policy_WCO_9.01_shall_not_have_been_convicted_of_a_felony': 'shall not have been convicted of a felony' in p1,
    'policy_word_felony': n('felony', pol), 'statute_26.12.175_3_upon_appointment_shall_provide_the_parties': bool(re.search(r'Upon appointment, .{0,120}shall provide the parties or their attorneys with a copy', text(FAM))),
    'statute_13.34.100_upon_appointment_shall_provide_the_parties': bool(re.search(r'Upon appointment, .{0,120}shall provide the parties or their attorneys with a copy', text(DEP))),
    'local_rule_WCSPR_98.16_d_8_heading': headings['8'], 'local_rule_WCSPR_98.16_d_10_heading': headings['10'], 'policy_pdf_producer': producer}

# The state list of courts, and the same word tests on every rules file ---------------------------------------------------
lst = open(P(SHORT['LIST']), encoding='utf-8', errors='replace').read()
tbl = lst[lst.index('<H2>Superior Court Rules</H2>'):lst.index('About Local Court Rules')]
LISTED = []
for chunk in re.split(r'(?=<a\s+href=)', tbl, flags=re.I)[1:]:
    m = re.match(r'<a\s+href="([^"]+)"[^>]*>(.*?)</a>', chunk, re.S | re.I)
    nm = squash(html.unescape(re.sub('<[^>]+>', ' ', m.group(2))))
    LISTED.append({'name': re.sub(r'\s*(County )?Superior Courts?$', '', nm).strip(), 'href': html.unescape(m.group(1)), 'out': '**Link to Local Court' in chunk})
for c in LISTED:
    c['counties'] = len(re.split(r'[/-]', c['name']))
outs = [c for c in LISTED if c['out']]
href = lambda who: next(c['href'] for c in LISTED if c['name'] == who)
T['T15_state_courts_site_list_of_local_rules'] = {
    'superior_courts_listed': len(LISTED), 'counties_named_in_the_list': sum(c['counties'] for c in LISTED), 'courts_with_rules_hosted_on_the_state_site': len(LISTED) - len(outs), 'courts_marked_link_to_local_court': len(outs),
    'courts_marked_link_to_local_court_names': sorted(c['name'] for c in outs), 'counties_in_the_link_out_courts': sum(c['counties'] for c in outs), 'courts_listed_as_more_than_one_county': sorted(c['name'] for c in LISTED if c['counties'] > 1),
    'king_sub_page_rules_files': len(set(re.findall(r'LCR_King_SUP\w*\.pdf', open(P(SHORT['KINGLIST']), encoding='utf-8', errors='replace').read()))),
    'page_says_questions_go_to_the_local_court': has('LIST', 'complete should be directed to the local court.'), 'page_says_not_always_made_aware_of_local_changes': has('LIST', 'this site is not always made aware of local changes'),
    'whatcom_link_on_the_list_ends': href('Whatcom').split('/')[-1], 'whatcom_link_on_the_list_is_document_number': pick(r'/View/(\d+)/', href('Whatcom')).group(1), 'spokane_link_on_the_list_ends': href('Spokane').split('/')[-1].split('?')[0]}


def dayspots(t, word, figure):
    """Places where the number of days stands within 200 characters of 'complaint' or 'grievance'."""
    hits = 0
    for m in re.finditer(rf'(?:{word}|\b{figure}\b)(?: \((?:25|60)\))?(?: (?:calendar|business|court))? days', t, re.I):
        near = t[max(0, m.start() - 200):m.end() + 200].lower()
        hits += 'complaint' in near or 'grievance' in near
    return hits


def tests(k):
    t = text(k)
    return {'pages': NPAGES[k], 'words_from': 'machine reading of page pictures' if k in PICTURES else 'text layer', 'guardian_ad_litem': len(re.findall(r'guardians? ad litem', t, re.I)), 'grievance': n('grievance', t), 'court_visitor': n('court visitor', t),
            'then_pending_and_decline_to_review': t.count('then pending in the court and decline to review'), 'then_pending_and_either_decline_to_review': t.count('then pending in the court and either decline to review'),
            'case_at_bar': n('case at bar', t), 'judge_remains_uninformed': len(re.findall(r'remains uninformed (?:as to|of) the complaint', t)),
            'days_25_near_complaint_or_grievance': dayspots(t, r'twenty-?\s?five', '25'), 'days_60_near_complaint_or_grievance': dayspots(t, 'sixty', '60')}


FILEOF = lambda c: 'RULES' if c == 'Whatcom' else c
STATEF = sorted(k for k, r in SHORT.items() if '/state-courts-site/LCR_' in r)
CTYF = sorted(k for k, r in SHORT.items() if '/county-sites/LCR_' in r)
T['T16_same_tests_on_every_court_file'] = {k: tests(FILEOF(k)) for k in sorted(STATEF + ['Whatcom'])}
ER = lambda k: k.startswith('King_ER')
MANY = {re.sub('[^a-z]', '', c['name'].lower()): c['counties'] for c in LISTED}
key_ = lambda k: re.sub('[^a-z]', '', k.lower())
ALIAS = {'asotingarfieldcolumbia': 'asotincolumbiagarfield'}
cty = lambda k: MANY[ALIAS.get(key_(k), key_(k))]
SHOW = {k: next(c['name'] for c in LISTED if key_(c['name']) == ALIAS.get(key_(k), key_(k))).replace('-', '/') for k in STATEF + CTYF + ['Whatcom'] if not ER(k)}
CARRIED = {('T17_groups_across_the_courts_read', 'quoted_sentences_checked'): 73, ('T17_groups_across_the_courts_read', 'quoted_sentences_from_machine_reading'): 6,
           ('T20_groups_across_all_courts_read', 'quoted_sentences_checked_for_the_four_courts'): 15}


def groups(tab):
    return lambda f: sorted(k for k, v in tab.items() if f(v))


D25, D60, DEC, UNI, GALW = 'days_25_near_complaint_or_grievance', 'days_60_near_complaint_or_grievance', 'then_pending_and_decline_to_review', 'judge_remains_uninformed', 'guardian_ad_litem'
C27 = {k: v for k, v in T['T16_same_tests_on_every_court_file'].items() if not ER(k)}
g = groups(C27)
T['T17_groups_across_the_courts_read'] = {
    'rules_files_tested': len(T['T16_same_tests_on_every_court_file']), 'courts_tested': len(C27), 'counties_in_the_courts_tested': sum(map(cty, C27)), 'courts_not_read': len(LISTED) - len(C27),
    'counties_in_the_courts_not_read': sum(c['counties'] for c in LISTED) - sum(map(cty, C27)), 'pages_in_the_files_tested': sum(v['pages'] for v in T['T16_same_tests_on_every_court_file'].values()),
    'files_that_are_page_pictures': g(lambda v: v['words_from'] != 'text layer'), 'no_mention_of_guardian_ad_litem': g(lambda v: not v[GALW]), 'guardian_ad_litem_named_but_word_grievance_absent': g(lambda v: v[GALW] and not v['grievance']),
    'prints_then_pending_and_decline_to_review': g(lambda v: v[DEC]), 'prints_then_pending_and_either_decline': g(lambda v: v['then_pending_and_either_decline_to_review']), 'prints_decline_and_a_25_day_sentence': g(lambda v: v[DEC] and v[D25]),
    'prints_decline_and_no_25_day_sentence': g(lambda v: v[DEC] and not v[D25]), 'prints_judge_remains_uninformed': g(lambda v: v[UNI]), 'prints_a_25_day_sentence': g(lambda v: v[D25]), 'prints_a_60_day_sentence': g(lambda v: v[D60]),
    'prints_60_but_no_25': g(lambda v: v[D60] and not v[D25]), 'guardian_named_and_neither_25_nor_60_found': g(lambda v: v[GALW] and not v[D25] and not v[D60])}
rawpage = lambda k: open(P(SHORT[k]), encoding='utf-8', errors='replace').read()
refused = [r for r in COUR if r['file'].startswith('REFUSED_')]
T['T18_county_sites_for_the_link_out_courts'] = {
    'rules_files_saved_from_a_county_site': CTYF, 'every_saved_file_answered_http_200': all(r['http'] == '200' for r in COUR if not r['file'].startswith('REFUSED_')),
    'courts_whose_county_site_refused': sorted(r['file'].split('_')[1].title() for r in refused), 'refusal_http_code': sorted(r['http'] for r in refused),
    'benton_franklin_page_says_complete_set_effective_9_1_2026': has('PAGE_Benton_Franklin', 'Complete Set Effective 9.1.2026'), 'lewis_page_links_file_named_effective_september_1_2026': 'Effective_September_1_2026.pdf' in rawpage('PAGE_Lewis'),
    'thurston_page_names_rules_eff_9_1_2026': has('PAGE_Thurston', 'Local Court Rules eff 9.1.2026'), 'whitman_page_links_local_court_rules_document_number': pick(r'/View/(\d+)/Local-Court-Rules', rawpage('PAGE_Whitman')).group(1),
    'file_prints_effective_date': {k: sorted(set(re.findall(r'effective (september \d+, \d{4})', text(k)[:1500], re.I))) for k in CTYF}}
T['T19_same_tests_on_the_four_county_site_files'] = {k: tests(k) for k in CTYF}
C31 = dict(C27, **T['T19_same_tests_on_the_four_county_site_files'])
need(len(C31) == len(C27) + len(CTYF), 'no court stands in both tables')
g = groups(C31)
T['T20_groups_across_all_courts_read'] = {
    'courts_tested': len(C31), 'counties_in_the_courts_tested': sum(map(cty, C31)), 'courts_not_read': len(LISTED) - len(C31), 'counties_in_the_courts_not_read': sum(c['counties'] for c in LISTED) - sum(map(cty, C31)),
    'rules_files_tested': T['T17_groups_across_the_courts_read']['rules_files_tested'] + len(CTYF), 'pages_in_the_files_tested': T['T17_groups_across_the_courts_read']['pages_in_the_files_tested'] + sum(NPAGES[k] for k in CTYF),
    'prints_then_pending_and_decline_to_review': g(lambda v: v[DEC]), 'prints_decline_and_a_25_day_sentence': g(lambda v: v[DEC] and v[D25]), 'prints_decline_and_no_25_day_sentence': g(lambda v: v[DEC] and not v[D25]),
    'prints_judge_remains_uninformed': g(lambda v: v[UNI]), 'prints_a_25_day_sentence': g(lambda v: v[D25]), 'prints_no_25_day_sentence': g(lambda v: not v[D25]), 'guardian_named_and_neither_25_nor_60_found': g(lambda v: v[GALW] and not v[D25] and not v[D60])}
for (gr_, it), v in CARRIED.items():
    T[gr_][it] = v
T20 = T['T20_groups_across_all_courts_read']
NINE, SEVEN, NO25 = T20['prints_then_pending_and_decline_to_review'], T20['prints_judge_remains_uninformed'], T20['prints_no_25_day_sentence']
OTHER25 = [k for k in T20['prints_a_25_day_sentence'] if k not in NINE]

# sentences the key's second reader added: the page each stands on
ADDED = {
    'Asotin_Garfield_Columbia': ['the grievance resolution procedure set forth by the WACAP association may be substituted by order of the Court'], 'Benton_Franklin': ['Timelines may be modified for good cause by the Administrative Presiding Judge'],
    'Chelan': ['will follow the complaint procedure outlined in LGALR 98.10(F)'], 'Clallam': ['All grievances involving Juvenile Service volunteers shall be handled as set forth by the Juvenile Services'],
    'Cowlitz': ['subject to the disciplinary procedures in CCLGALR 8', 'complaints made regarding the guardian ad litem services provided by CCCA staff/volunteers'],
    'Grant': ['Unless otherwise directed by the Presiding Judge for good cause, investigations under this rule'], 'Island': ['shall be handled as set forth in the Island County VGAL Volunteer Policies and Procedures'],
    'Jefferson': ['Any party can file a complaint against a volunteer Guardian ad Litem', 'either the Judge or Director shall decide any grievance that concerns'], 'King': ['with respect to whom other grievance procedures apply'],
    'Kitsap': ['Grievances determined to have merit may also be forwarded to the Guardian ad Litem'], 'Klickitat_Skamania': ['Complaints involving Title 13 GALs'], 'Mason': ['The Court may also refer the Complaint to the Court Administrator'],
    'Pacific_Wahkiakum': ['the procedures outlined in sections (A) and (B) above'], 'Pierce': ['Administrative Policy 1 re: Guardian ad Litem Registry'], 'Skagit': ['In pending cases where a guardian ad litem is removed by the trial court'],
    'Snohomish': ['that judicial officer shall be deemed recused'], 'Thurston': ['Timelines stated herein can be extended by the Superior Court Administrator', 'At any time, a party may bring a motion in court to address the issues'],
    'Yakima': ['must be brought to the attention of the Court in the form of a motion']}
T['T21_sentences_added_after_the_second_reading'] = {k: sorted({i for s in v for i, p in enumerate(pages(k), 1) if s in p}) for k, v in ADDED.items()}

# the law, in its own words ---------------------------------------------------------------------------------------------
LAW = [   # cite, file, first words, last words (the passage between them is copied from the saved file)
    ('RCW 26.12.175(1)(a)', FAM, 'The court may appoint a guardian ad litem to represent', 'under this chapter.'),
    ('RCW 26.12.175(1)(d)', FAM, 'The court may order either or both parents', 'by the county legislative authority.'),
    ('RCW 26.12.175(1)(d), last sentence', FAM, 'Guardians ad litem who are not volunteers shall provide', 'each month.'),
    ('RCW 26.12.175(3)', FAM, 'Each guardian ad litem program for compensated guardians ad litem and each', 'in the program.'),
    ('RCW 26.12.175(4)', FAM, 'The court shall immediately appoint', 'by the program.'),
    ('RCW 13.34.100(1)', DEP, 'The court shall appoint a guardian ad litem for a child', 'in the proceedings.'),
    ('RCW 13.34.100(2)', DEP, 'If the court does not have available to it', 'shall not be so appointed.'),
    ('RCW 13.34.100(3)', DEP, 'Each guardian ad litem program shall maintain', 'in the program.'),
    ('RCW 13.34.100(3)(g)', DEP, 'The names of any counties in which the person was removed', 'removed the person for cause;'),
    ('RCW 13.34.100(7)', DEP, 'The court shall immediately appoint', 'by the program.'),
    ('2000 c 124 s 16, printed as a note under RCW 13.34.100', DEP, 'Each superior court shall adopt rules', 'under Titles 11, 13, and 26 RCW.'),
    ('RCW 26.12.177(1)', REGF, 'All guardians ad litem appointed under this title must comply', 'statewide requirements.'),
    ('RCW 26.12.177(2)(c)', REGF, 'If a party reasonably believes that the appointed', 'a motion with the court.'),
    ('RCW 26.12.177(2)(e)', REGF, 'The superior court shall remove any person', 'qualifications.'),
    ('RCW 13.34.102(1)', REGD, 'All guardians ad litem must comply', 'statewide requirements.'),
    ('RCW 13.34.102(2)(c)', REGD, 'If a party reasonably believes that the appointed', 'a motion with the court.'),
    ('RCW 13.34.102(2)(d)', REGD, 'The superior court shall remove any person', 'established by the court.'),
    ('RCW 26.12.183', FEEF, 'the court shall specify the hourly rate', 'additional court review and approval.'),
    ('RCW 26.12.183, last sentence', FEEF, 'This section shall apply except', 'local court rule.'),
    ('RCW 13.34.108', FEED, 'The court shall specify the hourly rate', 'additional court review and approval.'),
    ('RCW 13.34.108, last sentence', FEED, 'This section shall apply except', 'local court rule.'),
    ('RCW 2.56.030(15)', 'RCW_2.56.030', 'Develop, in consultation with the entities set forth in RCW 2.56.150 (3), a comprehensive', 'under Title 13 or 26 RCW.'),
    ('GALR 7, opening sentence', 'GALR_7', 'Each court shall promulgate rules', '26 RCW.'),
    ('GALR 7(b)', 'GALR_7', 'The rules shall establish separate procedures', 'conclusion of a case.'),
    ('GALR 7(c)', 'GALR_7', 'The rules shall establish procedures providing for fair', 'conflict issues.'),
    ('GALR 7(d)', 'GALR_7', 'Where applicable, local rules shall', 'volunteer program(s).'),
    ('GALR 7(e)', 'GALR_7', 'The rules shall provide for confidentiality', 'merit has been found.'),
    ('GALR 7(f)', 'GALR_7', 'The rules shall provide a procedure for any guardian', 'respond to the complaint.'),
    ('GALR 7(g)', 'GALR_7', 'The rules shall include a time limit', 'conclusion of a case.'),
    ('GALR 7(h)', 'GALR_7', 'For its own reference purposes', 'grievance procedure.'),
    ('GALR 7(i)', 'GALR_7', 'When a guardian ad litem or court visitor is removed', 'in the state of Washington.'),
]
for cite, k, a, z in LAW:
    t = text(k)
    i = t.index(a)
    b.law_row(cite, k, 'the saved page, ' + cite, t[i:t.index(z, i) + len(z)], t, READ, rule_of(k))
LAWTXT = {x['cite']: next(q['quote_text'] for q in b.quotes if q['quote_id'] == x['quote_id']) for x in b.law}
Lq = lambda c: f'{c}: "{LAWTXT[c]}" [Q:{S(b.law_qid(c))}]'

# the words, with the counted numbers filled in, and every quoted passage looked up --------------------------------------
t4, t5, t6, t8, t9, t10, t11, t15, t17 = (next(v for g_, v in T.items() if g_.startswith(f'T{i:02d}_')) for i in (4, 5, 6, 8, 9, 10, 11, 15, 17))
money = lambda x: f'${x:,}'
both_same = lambda d: (need(len(set(d.values())) == 1, 'the two titles give the same number'), next(iter(d.values())))[1]
cap = lambda x: WNUM[x].capitalize()


def names(ks, last=' and '):
    s = sorted(SHOW.get(k, k) for k in ks)
    return ', '.join(s[:-1]) + last + s[-1]


SEPARATE = ['Asotin_Garfield_Columbia', 'Clallam', 'Cowlitz', 'Island', 'Jefferson', 'King', 'Klickitat_Skamania', 'Snohomish']
DEC25 = T20['prints_decline_and_a_25_day_sentence']
kingfiles = [k for k in STATEF if k.startswith('King')]
need(len(kingfiles) == t15['king_sub_page_rules_files'], "King County's files")
V = dict(w_items=WNUM[both_same(t4['lettered_items'])], amended=t5['GALR_7_amended_effective'], d_pending=t5['GALR_7_limit_days_case_pending'], d_concluded=t5['GALR_7_limit_days_case_concluded'],
         w_aoc=WNUM[t6['pages_pinned']], w_strike=WNUM[t10['strike_list_of_next']], w_webpages=WNUM[t8['pages_read']], reg_date=t9['page_marked_updated'], reg_people=t9['people_listed'],
         W_inactive=cap(t9['marked_inactive']), w_mentor=WNUM[t9['marked_mentor']], ret_min=money(t9['posted_retainer_min']), ret_max=money(t9['posted_retainer_max']), hr_min=money(t9['posted_hourly_min']),
         hr_max=money(t9['posted_hourly_max']), w_months=WNUM[t11['months_after_discharge']], d_answer=t11['guardian_response_business_days'], w_grvrules=WNUM[len(SEC)],
         n_visitor=T['T14_whatcom_second_reading_additions']['grievance_section_words']['court visitor'], listed=len(LISTED), counties=t15['counties_named_in_the_list'], hosted=t15['courts_with_rules_hosted_on_the_state_site'],
         w_kingfiles=WNUM[len(kingfiles)], W_linkout=cap(len(outs)), c_linkout=names(c['name'] for c in outs), courts=T20['courts_tested'], files=T20['rules_files_tested'], pages=f"{T20['pages_in_the_files_tested']:,}",
         counties_read=T20['counties_in_the_courts_tested'], statefiles=len(STATEF), W_pictures=cap(len(t17['files_that_are_page_pictures'])), c_pictures=names(t17['files_that_are_page_pictures'], ', '),
         W_decline=cap(len(NINE)), w_decline=WNUM[len(NINE)], c_decline=names(NINE), W_decline25=cap(len(DEC25)), W_uninformed=cap(len(SEVEN)), w_uninformed=WNUM[len(SEVEN)],
         W_other25=cap(len(OTHER25)), W_no25=cap(len(NO25)), W_separate=cap(len(SEPARATE)))
SEG = re.compile(r"(?:(?<=^)|(?<=[\s(\[]))'(.+?)'(?=[\s.,;:)\]]|$)")
FILL = lambda s: s.format(**V)
W = {k: dict(f, title=FILL(f['title']), says=FILL(f['says'])) for k, f in WORDS['findings'].items()}
need(list(W) == [f'F{i:02d}' for i in range(1, 28)], '27 findings with words')
for k, who in (('F22', NINE), ('F23', SEVEN), ('F24', OTHER25), ('F25', NO25), ('F26', ['Benton_Franklin', 'Thurston']), ('F27', SEPARATE)):
    for c in who:
        need(SHOW[c] in W[k]['says'], f'{k} names {SHOW[c]}')

ALLOW = {   # the files a finding's quoted words may come from; a passage is registered once for each of them that holds it
    'F01': [FAM, DEP], 'F02': [REGF, REGD], 'F03': [FAM, FEEF, FEED], 'F04': [FAM, DEP], 'F05': ['GALR_7', 'GALR_1', DEP], 'F06': AOC, 'F07': ['RCW_2.56.030', REGF, REGD, 'AOC_2622', 'WEB456'],
    'F08': ['WEB455', 'WEB456', 'WEB460'], 'F09': ['WEB455', FAM], 'F10': [], 'F11': ['WEB460', 'GALR_7'], 'F12': AOC + [FAM, DEP], 'F13': ['RULES', 'GALR_7', 'WEB460'], 'F14': ['RULES', 'POLICY', 'GALR_7'],
    'F15': ['RULES', 'POLICY', DEP], 'F16': ['POLICY', FAM], 'F17': ['POLICY'], 'F18': ['POLICY', 'RULES', FEEF, FAM, 'WEB455'], 'F19': ['RULES', 'POLICY'], 'F20': ['LIST', 'KINGLIST'], 'F21': []}
# In the findings that set courts side by side a passage belongs to the court named last before it, except where a sentence speaks for several:
SPOKEN = [('F22', 'Make a finding that the complaint', [c for c in NINE if c not in ('Ferry_Pend_Oreille_Stevens', 'Skagit')]), ('F22', 'concerns a case then pending', ['Ferry_Pend_Oreille_Stevens']), ('F22', 'Making a finding', ['Skagit']),
          ('F22', 'may only be addressed in the context', NINE), ('F22', 'Complaints shall be resolved within twenty-five (25)', [c for c in DEC25 if c not in ('Adams', 'Whitman', 'Lewis')]), ('F22', 'within 25 days', ['Adams', 'Whitman']),
          ('F23', 'in such a manner as to assure that the trial judge', ['Cowlitz', 'Skagit', 'Whatcom']), ('F23', 'assure that the trial judge or court commissioner', ['Ferry_Pend_Oreille_Stevens', 'Lewis']),
          ('F24', 'Grievances determined to have merit', ['Kitsap']), ('F24', 'The Court may also refer the Complaint', ['Mason']),
          ('F24', 'five additional business days', ['Grays_Harbor', 'Pacific_Wahkiakum']), ('F25', 'decline to review', ['Douglas', 'Okanogan'])]
ATPAGE = {('King', 'do not apply to'): 75, ('Yakima', 'must be brought to the attention of the Court'): 43}
ABSENT = {('F25', 'guardian ad litem'): 'Lincoln'}   # words the finding says are not there
COURT_AT = re.compile('|'.join(sorted((re.escape(v) for v in set(SHOW.values())), key=len, reverse=True)))
BYSHOW = {v: k for k, v in SHOW.items()}
WQ, QWHERE = {}, {}


def quoted(fid):
    """Looks up every passage in single quotes. Returns, for each, its place in the text and the quotes registered for it."""
    says, out = W[fid]['says'], []
    for m in SEG.finditer(says):
        q = squash(m.group(1))
        if (fid, q) in ABSENT:
            need(q not in text(ABSENT[(fid, q)]).lower(), 'absent, as the finding says: ' + q)
            continue
        if fid in ALLOW:
            where, every = ALLOW[fid], False
        else:
            sp = [w for f, a, w in SPOKEN if f == fid and q.startswith(a)]
            before = [x.group(0) for x in COURT_AT.finditer(says[:m.start()])]
            need(sp or before, 'a court is named before the passage: ' + q)
            where, every = [FILEOF(c) for c in (sp[0] if sp else [BYSHOW[before[-1]]])], True
        hits = []
        for k in where:
            ps = pages(k)
            at = [i for i, p in enumerate(ps, 1) if q in p or (' ' not in q and q.lower() in p.lower())]   # a single word is looked up in either case
            own = next((v for (kk, a), v in ATPAGE.items() if kk == k and q.startswith(a)), None)
            if own: at = [own] if q in ps[own - 1] else []
            if at:
                hits.append((k, at[0], ps[at[0] - 1], str(at[0])))
            else:
                two = next((i for i in range(1, len(ps)) if q in ps[i - 1] + ' ' + ps[i]), None)
                if two: hits.append((k, two, ps[two - 1] + ' ' + ps[two], f'{two} to {two + 1}'))
                else: need(not every, f'{fid}: the passage stands in {k}: {q}')
        need(hits, f'{fid}: the passage stands in a source: {q}')
        ids = []
        if len(q.split()) >= 3:
            for k, _, src, pg in hits:
                loc = f'PDF page {pg}' if SHORT[k].endswith('.pdf') else 'the saved page'
                if k in PICTURES: loc += ' (machine reading)'
                qid = b.quote('OCR_' + k if k in PICTURES else k, loc, q, 'machine_read_text' if k in PICTURES else 'source_text', src, rule_of(k))
                ids.append(qid)
                QWHERE[qid] = (k, loc, q)
        out.append((m.start(), m.end(), ids, [k for k, *_ in hits]))
    return out


for k in W:
    WQ[k] = quoted(k)
# the passages quoted in the 'not shown' lines and the gaps: each has to stand somewhere in the pinned files
need('Effective-September-2024' in href('Whatcom') and 'Policy update 2019' in re.sub(r'[-_]|%20', ' ', open(P(SHORT['RECEIPT_WEB']), encoding='utf-8').read()), 'two names that stand in a web address and in our receipt')
LOOSE_OK = {'Effective-September-2024', 'Policy update 2019'}
EVERY = [k for k in SHORT if not k.startswith(('OCR_', 'RECEIPT')) and k not in ('SECOND', 'STRUCT', 'WEB4432')]
NOTFOUND = [(k, m.group(1)) for k, s in [(k, f['does_not_show']) for k, f in W.items()] + list(WORDS['gaps'].items()) for m in SEG.finditer(s)
            if m.group(1) not in LOOSE_OK and not any(squash(m.group(1)) in p for x in EVERY for p in pages(x))]
need(not NOTFOUND, f'quoted words in the gaps and the not-shown lines: {NOTFOUND}')

# records ---------------------------------------------------------------------------------------------------------------
REC, spine = {}, []


def rec(tag, stream, entity, system, name, fields, doc):
    fields = {k: str(v) for k, v in fields.items()}
    rid = b.record(stream, READ, entity, system, name, fields, doc, extra={'visibility': 'public'})
    REC[tag] = rid
    spine.append({'record_id': rid, 'stream': stream, 'entity_id': entity, 'fields': fields, 'doc_id': b.doc_by_key[doc], 'release': READ, 'visibility': 'public'})
    return rid


yn = lambda x: 'yes' if x is True else 'no' if x is False else x
NICE = {'POLICY': 'Whatcom County Superior Court, policy WCO 9.00 to 9.07', 'RULES': 'Whatcom County Superior Court, local rules effective September 1, 2025', 'WEB455': 'Whatcom County, Guardian Ad Litem (GAL) page',
        'WEB456': 'Whatcom County, GAL Training page', 'WEB460': 'Whatcom County, Complaint Procedure page', 'WEB4432': 'Whatcom County, Title 26 GAL Registry (Family Law) page', 'LIST': 'State courts site, Superior Court Rules list page',
        'KINGLIST': 'State courts site, King County sub-page', **{k: 'State courts office, program page ' + k[4:] for k in AOC}}
nice = lambda k: NICE.get(k) or (k.replace('_', ' ') if k.startswith(('RCW', 'GALR')) else SHOW.get(k, k.replace('_', ' ')) + ' local rules')
SRC = [FAM, *DEPS, REGF, FEEF, 'RCW_2.56.030', 'GALR_1', 'GALR_7', *AOC, 'WEB455', 'WEB456', 'WEB460', 'WEB4432', 'POLICY', 'RULES']
for k in SRC:
    f = {'Source': nice(k), 'Pages': NPAGES.get(k, 1), 'Words On It': len(text(k).split()), 'Times It Says Guardian Ad Litem': len(re.findall(r'guardians? ad litem', text(k), re.I)), 'Times It Says Grievance': n('grievance', text(k)),
         'Times It Says Public': len(re.findall(r'\bpublic', text(k), re.I))}
    if k == 'WEB4432':
        f.update({'People Listed': REGN, 'Marked Inactive': t9['marked_inactive'], 'Marked Mentor': t9['marked_mentor'], 'Columns Holding An Official Number': t9['columns_holding_an_official_number'], 'Page Marked Updated': t9['page_marked_updated']})
    rec('SRC:' + k, 'gal_source_read', 'source:' + k, 'pinned source file', nice(k), f, k)
CID = lambda c: 'wa-superior-court:' + SHOW[c].replace('/', '-').replace(' ', '-')
LAB = {'pages': 'PDF Pages', 'words_from': 'Words Read From', 'guardian_ad_litem': "Times 'guardian ad litem' Is Printed", 'grievance': "Times 'grievance' Is Printed", 'court_visitor': "Times 'court visitor' Is Printed",
       'then_pending_and_decline_to_review': 'Times It Prints The Decline Sentence', 'then_pending_and_either_decline_to_review': "Times It Prints The Decline Sentence With 'either'", 'case_at_bar': "Times 'case at bar' Is Printed",
       'judge_remains_uninformed': 'Times It Says A Judge Remains Uninformed', D25: 'Places A 25-Day Time Stands Near Complaint Or Grievance', D60: 'Places A 60-Day Time Stands Near Complaint Or Grievance'}
FILES33 = dict(T['T16_same_tests_on_every_court_file'], **T['T19_same_tests_on_the_four_county_site_files'])
ownc = lambda k: 'King' if ER(k) else k
SHOWF = lambda k: 'King, ' + {'King_ER_': 'evidence rules file'}.get(k, k[5:].replace('_', ' ').strip()) if ER(k) else SHOW[k]
for k, v in FILES33.items():
    rec('CT:' + k, 'gal_court_rules_file', CID(ownc(k)), 'Washington superior court as the state list names it', SHOW[ownc(k)] + ' Superior Court',
        {'Court': SHOW[ownc(k)], 'File': os.path.basename(SHORT[FILEOF(k)]), 'Read From': 'the county site' if k in CTYF else 'the county document center' if k == 'Whatcom' else 'the state courts site', **{LAB[a]: x for a, x in v.items()}}, FILEOF(k))
for c in LISTED:
    nm = c['name'].replace('-', '/')
    rec('LI:' + nm, 'gal_state_list_of_courts', 'listed-court:' + nm.replace('/', '-').replace(' ', '-'), 'Washington superior court as the state list names it', nm + ' Superior Court',
        {'Court': nm, 'Counties In Its Name': c['counties'], 'Marked Link To Local Court': yn(c['out'])}, 'LIST')
ct = lambda ks: [REC['CT:' + k] for k in ks]
sr = lambda *ks: [REC['SRC:' + k] for k in ks]

# findings --------------------------------------------------------------------------------------------------------------
NO_NAMES = 'any child, parent, family member, complainant, volunteer or guardian ad litem by name'
AN, LG = 'documented_anomaly', 'legislative_gap'
SPEC = {   # laws quoted beside it, records, unit
    'F01': (['RCW 26.12.175(1)(a)', 'RCW 13.34.100(1)', 'RCW 13.34.100(2)', 'RCW 26.12.175(4)', 'RCW 13.34.100(7)'], sr(FAM, DEP), 'sections of law'),
    'F02': (['RCW 26.12.177(2)(c)', 'RCW 13.34.102(2)(c)', 'RCW 26.12.177(2)(e)', 'RCW 13.34.102(2)(d)'], sr(REGF, REGD), 'sections of law'),
    'F03': (['RCW 26.12.175(1)(d)', 'RCW 26.12.175(1)(d), last sentence', 'RCW 26.12.183', 'RCW 26.12.183, last sentence', 'RCW 13.34.108', 'RCW 13.34.108, last sentence'], sr(FAM, FEEF, *DEPS), 'sections of law'),
    'F04': (['RCW 13.34.100(3)', 'RCW 26.12.175(3)', 'RCW 13.34.100(3)(g)'], sr(FAM, DEP), 'sections of law'),
    'F05': (['2000 c 124 s 16, printed as a note under RCW 13.34.100', 'GALR 7, opening sentence', 'GALR 7(b)', 'GALR 7(c)', 'GALR 7(d)', 'GALR 7(e)', 'GALR 7(f)', 'GALR 7(g)', 'GALR 7(h)', 'GALR 7(i)'], sr('GALR_1', 'GALR_7', DEP), 'rules and sections of law'),
    'F06': ([], sr(*AOC), 'state courts office pages'),
    'F07': (['RCW 2.56.030(15)', 'RCW 26.12.177(1)', 'RCW 13.34.102(1)'], sr('RCW_2.56.030', REGF, REGD, 'AOC_2622', 'WEB456'), 'sections of law and pages'),
    'F08': ([], sr('WEB455', 'WEB456', 'WEB460', 'WEB4432'), 'county pages'),
    'F09': (['RCW 26.12.175(1)(d)'], sr('WEB455', FAM), 'sources set side by side'),
    'F10': ([], sr('WEB4432'), 'registry page'),
    'F11': (['GALR 7(b)', 'GALR 7(c)', 'GALR 7(d)', 'GALR 7(e)', 'GALR 7(f)', 'GALR 7(g)', 'GALR 7(h)'], sr('WEB460', 'GALR_7'), 'sources set side by side'),
    'F12': (['RCW 13.34.100(3)(g)'], sr(FAM, DEP, *AOC, 'WEB4432'), 'sources read'),
    'F13': (['GALR 7(b)', 'GALR 7(e)', 'GALR 7(g)', 'GALR 7(i)'], sr('RULES', 'WEB460', 'GALR_7'), 'sources set side by side'),
    'F14': (['GALR 7, opening sentence', 'GALR 7(c)', 'GALR 7(d)', 'GALR 7(h)'], sr('RULES', 'POLICY', 'GALR_7'), 'sources set side by side'),
    'F15': (['RCW 13.34.100(2)', 'RCW 13.34.100(3)'], sr('RULES', 'POLICY', DEP), 'sources set side by side'),
    'F16': (['RCW 26.12.175(3)'], sr('POLICY', 'WEB4432', FAM), 'sources set side by side'),
    'F17': ([], sr('POLICY'), 'policy document'),
    'F18': (['RCW 26.12.183', 'RCW 26.12.183, last sentence', 'RCW 26.12.175(1)(d)'], sr('POLICY', 'RULES', 'WEB455', FEEF, FAM), 'sources set side by side'),
    'F19': ([], sr('RULES', 'POLICY'), 'county documents'),
    'F20': ([], [v for k, v in REC.items() if k.startswith('LI:')], 'superior courts on the list'),
    'F21': ([], ct(FILES33), 'superior courts read'),
    'F22': (['GALR 7(b)', 'GALR 7(g)'], ct(NINE), 'superior courts'),
    'F23': (['GALR 7(b)', 'GALR 7(e)'], ct(SEVEN), 'superior courts'),
    'F24': (['GALR 7(g)', 'GALR 7(e)'], ct(OTHER25), 'superior courts'),
    'F25': (['GALR 7, opening sentence', 'GALR 7(g)'], ct(NO25), 'superior courts'),
    'F26': (['GALR 7, opening sentence', 'GALR 7(g)'], ct(['Benton_Franklin', 'Thurston']), 'superior courts'),
    'F27': (['GALR 7(d)'], ct(SEPARATE), 'superior courts'),
}
need({x for k in ('F22', 'F23', 'F24', 'F25', 'F26', 'F27') for x in SPEC[k][0]} <= set(LAWTXT), 'the statewide rule stands beside the courts')
DEFID = ['two_case_types', 'registry_rule', 'who_pays_in_the_statutes', 'background_record', 'statewide_grievance_rule', 'state_courts_office_pages', 'training', 'whatcom_appointment', 'whatcom_who_pays', 'whatcom_registry', 'whatcom_complaint_page',
         'no_official_identifier', 'whatcom_grievance_rules', 'whatcom_grievance_words', 'whatcom_dependency', 'whatcom_application_and_page', 'whatcom_screening', 'whatcom_payment', 'whatcom_removal', 'state_list_of_local_rules',
         'courts_tested', 'decline_pending', 'judge_uninformed', 'twenty_five_days', 'no_twenty_five_days', 'benton_franklin_and_thurston', 'separate_for_volunteers']
FID = {}
for (k, w), d in zip(W.items(), DEFID):
    cites, rids, unit = SPEC[k]
    cnt = len({b.rec_by_id[r]['entity_id'] for r in rids})
    FID[k] = b.finding('guardian_ad_litem.' + d, '1', 'found', [AN, LG] if k == 'F03' else [AN], ['courts', 'child_welfare'], w['says'], [b.law_qid(c) for c in cites], rids, cnt, unit, [NO_NAMES, w['does_not_show']],
                       extra={'title': w['title'], 'edition': 'public', 'basis': w['basis'], 'quote_ids': sorted({q for *_, ids, _ in WQ[k] for q in ids}), 'read_by_machine': w.get('machine_read_parts', []), 'see_also': w.get('see_also', '')})
F = lambda k: f'[F:{S(FID[k])}]'
fx = {f['finding_id']: f for f in b.findings}
for k, ks in (('F22', NINE), ('F23', SEVEN), ('F24', OTHER25), ('F25', NO25), ('F21', C31), ('F20', LISTED)):
    need(fx[FID[k]]['count'] == len(ks), 'the count of ' + k)

# gaps ------------------------------------------------------------------------------------------------------------------
CTYW, LOCAL, AOCW = 'Whatcom County Superior Court, by a question or a records request', "each court's own site or clerk", 'the state courts office, by a question or a records request'
GMETA = {   # type, short name for the cover, why it matters, what it blocks, where it usually comes from
    'G01': ('not_read', "five Whatcom County documents: an older policy, two order forms and two registry application forms", 'the packet reads only the county documents that could be saved', 'any statement about what those five say', CTYW),
    'G02': ('not_read', "the other 38 counties' registry and complaint pages", 'one county was read closely', 'any statewide statement about registries', LOCAL),
    'G03': ('not_found', 'a statewide roster of guardians ad litem', 'each court keeps its own list', 'any count of guardians statewide', AOCW),
    'G04': ('not_found', 'a public list of guardians removed from a registry', 'the statewide rule sends removal notices to the state courts office', 'any statement about removals', AOCW),
    'G05': ('not_found', 'a count of appointments by county and case type', 'the law says when a guardian is appointed and no count is published', 'how often a guardian is appointed', AOCW),
    'G06': ('not_found', 'a count of grievances, their outcomes, and complaints declined because a case was pending', 'the rules set times and no result is published', 'whether any court meets its times', LOCAL),
    'G07': ('not_found', 'who pays a guardian ad litem in a dependency case', 'the sections read do not say', 'any statement about who pays in those cases', 'county budgets and the state courts office'),
    'G08': ('not_found', 'what guardians were charged, ordered or paid', 'posted fees are not payments', 'any statement about money paid', 'county payment records'),
    'G09': ('not_found', 'an official number for any guardian', 'a name alone joins nothing', 'any join from a guardian to another record', 'the state bar, the health department and the business registry'),
    'G10': ('out_of_scope', 'guardianship cases under Title 11 RCW', "left out by Alexander's choice", 'any statement about those cases', 'a later part of this lane'),
    'G11': ('not_read', 'federal and state money to guardian and volunteer advocate programs', 'it was looked up once and not saved', 'any statement about program money', 'the federal spending site and the state budget'),
    'G12': ('not_checked', 'a comparison of the saved readings with the live pages by a person', 'the registry page changes', 'any statement about another day', 'the county site'),
    'G13': ('not_read', "what the state patrol's check reaches, and other law that could bar a person", 'the policy and the statutes point to it', 'any statement about who is barred', 'chapters 43.43 and 10.97 RCW'),
    'G14': ('not_read', 'who pays in guardianship cases', "the county's sentence covers them too", "any statement about the county's sentence in those cases", 'Title 11 RCW'),
    'G15': ('not_checked', 'the saved law and rule files against the live pages since December 23, 2026', 'law and rules change', 'any statement about the law on a later day', 'the legislature and state courts sites'),
    'G16': ('not_read', "the definition of 'guardian ad litem program' and court rule GR 29", "the county's rule leans on both", 'any statement about what either says', 'RCW 13.34.030 and the state court rules'),
    'G17': ('not_checked', 'whether RCW 11.88.090 is in force', 'the policy cites it', 'any statement about that section', 'the Revised Code of Washington'),
    'G18': ('not_in_files', "the policy's adoption date, a clean copy of its text, and the end of an unfinished sentence", "the county's file was made with text recognition", 'certainty about single words in the policy', CTYW),
    'G19': ('not_in_files', "where the local rules' pointer for minor guardianship leads", 'the numbers do not match', 'any statement about that appointment rule', CTYW),
    'G20': ('not_read', "Spokane's local rules", "the county's site answered with a robot check", 'any statement about Spokane, or about every court', 'the Spokane County Superior Court site, opened by a person'),
    'G21': ('not_checked', 'whether each hosted file is the rule in force today', 'the state site says it is not always told of changes', 'any statement about the rule in force', LOCAL),
    'G22': ('not_read', "counties' policies outside their local rules, except Whatcom's", 'the statewide rule lets a rule refer to policies', 'any statement that a court has no limit', LOCAL),
    'G23': ('not_built', 'who pays, registries, screening and background records compared across courts', 'only the complaint rules were compared', 'any comparison of those subjects', 'a later version of this packet'),
    'G24': ('not_checked', 'the machine reading of four files, beyond the pages checked by eye', 'those files are pictures of pages', 'certainty about words on the other pages', 'a person reading those pages'),
    'G25': ('not_read', 'the 31 rules files from cover to cover', 'only the complaint sections were read a second time', 'any statement about the rest of a file', 'a reader'),
    'G26': ('not_checked', "whether Whitman's 2025 rules are still in force", 'the other three county files print 2026', "any statement about Whitman's rule today", 'the Whitman County Superior Court'),
    'G27': ('not_read', 'the policies that the rules of Clallam, Island, King, Asotin/Columbia/Garfield and Pierce point to', 'the rule hands the complaint to another document', 'any statement about what those policies say', LOCAL),
}
need(list(GMETA) == list(WORDS['gaps']), 'gap texts and gap labels')
G = {}
for k, (typ, item, why, blocks, where) in GMETA.items():
    G[k] = b.gap(typ, item, why, blocks, where)
    b.gaps[-1]['named_as'] = WORDS['gaps'][k]
Gt = lambda k: f'[G:{S(G[k])}]'

# totals ----------------------------------------------------------------------------------------------------------------
GROUP = {1: ('The two case types', 'times the words stand in the section', BOTH), 2: ('The registry rule', 'yes, no, a number of days, or the words', (REGF, REGD)), 3: ('Who pays', 'yes, no, or times the words stand', (FAM, FEEF, *DEPS)),
         4: ('The background record', 'yes, no, or a count', BOTH), 5: ('The statewide grievance rule', 'yes, no, a number, or the words', ('GALR_1', 'GALR_7', DEP)), 6: ('The state courts office pages', 'yes, no, a count, or the words', AOC),
         7: ('Training', 'yes, no, or the words', ('RCW_2.56.030', REGF, REGD, 'AOC_2622', 'WEB456')), 8: ('The Whatcom County pages', 'pages, documents, bytes or sentences', ('RECEIPT_WEB', 'SECOND')), 9: ('The Whatcom County family law registry', 'people, columns or dollars as posted', ('WEB4432',)),
         10: ('Whatcom County, appointment and fees', 'yes, no, or a number', ('WEB455',)), 11: ('Whatcom County, the complaint page', 'yes, no, or a number', ('WEB460',)), 12: ('Whatcom County, the local rules', 'yes, no, a number, or the words', ('RULES', 'WEB460')),
         13: ('Whatcom County, the policy', 'yes, no, a number, or the words', ('POLICY',)), 14: ('Whatcom County, added at the second reading', 'yes, no, a number, or the words', ('POLICY', 'RULES', 'GALR_7', FAM, DEP)),
         15: ("The state site's list", 'courts, counties, files, or yes and no', ('LIST', 'KINGLIST')), 16: ('Word tests, one file', 'times the words stand in the file', ()), 17: ('The 27 courts of key version 0.4', 'courts, counties, files, pages or sentences', ('LIST',)),
         18: ('The county sites', 'files, yes and no, or the words', ('RECEIPT_county-sites', *CTYF)), 19: ('Word tests, one county-site file', 'times the words stand in the file', ()), 20: ('All 31 courts read', 'courts, counties, files, pages or sentences', ('LIST',)),
         21: ('Added after the second reading', 'PDF pages the sentences stand on', ())}


def packed(v):
    return [[k, packed(x)] for k, x in sorted(v.items())] if isinstance(v, dict) else [packed(x) for x in v] if isinstance(v, list) else v


def shown(v):
    """A value as the reports print it: yes and no, names with a colon, items parted by ' / '. 'none' for an empty list."""
    if isinstance(v, dict): return '; '.join(f'{SHOW.get(k, k.replace("_", " "))}: ' + (f'({shown(x)})' if isinstance(x, (dict, list)) else shown(x)) for k, x in sorted(v.items()))
    if isinstance(v, list): return ' / '.join(shown(x) for x in v) or 'none'
    return 'yes' if v is True else 'no' if v is False else f'{v:,}' if isinstance(v, int) else SHOW.get(v, v)


TOTPATH, PRINTED = [], {}
for g_, items in T.items():
    i = int(g_[1:3])
    label, unit, docs = GROUP[i]
    for j, (it, v) in enumerate(items.items(), 1):
        tid = f'T{i:02d}-{j:02d}'
        own = [FILEOF(it)] if i in (16, 19, 21) else list(docs)
        if i in (16, 19, 21) and it in PICTURES: own.append('OCR_' + it)
        carried = (g_, it) in CARRIED
        b.total(tid, f'{label}: {(SHOWF(it) if i in (16, 19, 21) else it.replace("_", " "))}', packed(v), 'sentences' if carried else unit,
                "carried from the key's second count, which checked this many sentences; not counted here" if carried else 'counted from the saved file by the builder, with the words or pattern written in its code', own)
        TOTPATH.append([tid, g_, it])
        PRINTED[tid] = shown(v)

# reports ---------------------------------------------------------------------------------------------------------------
MACHINE = 'Words quoted from Asotin/Columbia/Garfield, Chelan, Kittitas and Klickitat/Skamania were read by a machine from pictures of pages.'
need(names(PICTURES) in MACHINE, 'the four picture files')


def bullets(fid):
    """The finding's words, cut into lines at the ends of sentences and between courts. Joined with a space they are the words again. A cut never falls inside a quoted passage."""
    s, spans = W[fid]['says'], [(m.start(), m.end()) for m in SEG.finditer(W[fid]['says'])]
    cuts = [0] + [m.end() for m in re.finditer(r"(?:[.?!][')]{0,2}|\);) (?=[A-Z'\"*])", s) if not any(a < m.end() - 1 < z for a, z in spans)] + [len(s)]
    out = []
    for a, z in zip(cuts, cuts[1:]):
        if a == z: continue
        ids = list(dict.fromkeys(q for x, y, qs, _ in WQ[fid] if a <= x < z for q in qs))
        docs = list(dict.fromkeys(k for x, y, qs, ks in WQ[fid] if a <= x < z for k in ks)) if not ids else []
        out.append((s[a:z].strip(), ids, docs))
    need(' '.join(x[0] for x in out) == s, 'the lines of ' + fid + ' join to its words')
    return out


synopsis = ['# Washington: guardians ad litem', '', f"Draft for review. Scope: what the law, the statewide court rule, one county read closely, and the local rules of {V['courts']} superior courts say about guardians ad litem in family law and dependency cases. {D('GALR_7')} {D(FAM)} {D(DEP)}",
            f"Sources: {len(PINNED)} files saved by {READ}, each listed in report 01 with its address, size and sha256. {D('pinlist')}",
            f"Method: official sources only. The wording follows the answer key; every count is made from the saved files; every quoted passage was found in its source. {D('key')} {D('words')}", '', '## Read this first', '']
synopsis += [f'- {x} {D("key")}' for x in WORDS['cover']]
synopsis += [f"- {MACHINE} {D('OCR_Chelan')}", '', '## At a glance', '']
synopsis += [f"- {w['title']}. {F(k)}" for k, w in W.items()]
synopsis += ['', '## What is missing', ''] + [f'- {k}: {GMETA[k][1]}. {Gt(k)}' for k in G] + ['', '_This synopsis is sealed inside the bundle, ahead of the reports._']


def table(title, note, head, rows, src):
    return ['', f'## {title}', '', f'_{note}_', '', '| ' + ' | '.join(head) + f' | Record {src} |', '|' + '---|' * (len(head) + 1)] + ['| ' + ' | '.join(str(x) for x in r) + ' |' for r in rows]


o = ['# Report 01: the record']
o += table('The same word tests on every rules file read', "One row for each file, in alphabetical order. A zero means the tested words were not found in that file; it does not mean the court has no such rule or policy. A day count is counted only within 200 characters of 'complaint' or 'grievance'. Files marked 'machine' are pictures of pages.",
           ['Court', 'PDF pages', 'Words from', "'guardian ad litem'", "'grievance'", "'court visitor'", 'Decline sentence', "Decline with 'either'", "'case at bar'", 'Judge remains uninformed', '25 days', '60 days'],
           [[SHOWF(k), v['pages'], 'machine' if k in PICTURES else 'text'] + [f'{x:,}' for x in list(v.values())[2:]] + [R(REC['CT:' + k])] for k, v in sorted(FILES33.items(), key=lambda x: SHOWF(x[0]))], D('LIST'))
GR = [('Print the sentence that declines a complaint about a pending case', NINE), ('Of those, print a 25-day sentence too', DEC25), ('Of those, print no 25-day sentence', T20['prints_decline_and_no_25_day_sentence']), ('Say a judge remains uninformed', SEVEN),
      ('Print a 25-day sentence', T20['prints_a_25_day_sentence']), ('Print no 25-day sentence', NO25), ('Name a guardian ad litem, and neither 25 nor 60 days was found', T20['guardian_named_and_neither_25_nor_60_found'])]
o += ['', f"## The {V['courts']} courts, by what their rules files print", '', "_The groups overlap. They say which words are printed, not what any court does._", '', f"| What the file prints | Courts | Which | Source {D('LIST')} |", '|---|---|---|---|']
o += [f"| {a} | {len(ks)} | {names(ks) if len(ks) > 1 else SHOW[ks[0]]} | {D('pinlist')} |" for a, ks in GR]
o += table("The state courts site's list of superior courts", 'In the order of the page. A court marked as a link keeps its rules on the county site.', ['Court', 'Counties in its name', "Marked '**Link to Local Court'"],
           [[c['name'].replace('-', '/'), c['counties'], yn(c['out']), R(REC['LI:' + c['name'].replace('-', '/')])] for c in LISTED], D('LIST'))
o += ['', '## The Whatcom County family law registry, as posted', '', f"_Counts and posted fees only. No name, phone number or e-mail address from the page is carried. A posted fee is not what anyone was paid. Being listed, or being marked inactive, says nothing about wrongdoing. {D('WEB4432')}_", '',
      f"| What | As posted | Record {D('WEB4432')} |", '|---|---|---|']
o += [f"| {a} | {shown(v)} | {R(REC['SRC:WEB4432'])} |" for a, v in (('Page marked updated', t9['page_marked_updated']), ('People listed', REGN), ('Marked inactive', t9['marked_inactive']), ('Marked mentor', t9['marked_mentor']),
      ('Columns on the page', t9['columns']), ('Columns holding an official number', t9['columns_holding_an_official_number']), ('Posted private retainers, in dollars, in order of size', RETAIN), ('Posted private hourly rates, in dollars, in order of size', HOURLY))]
o += ['', '## Every counted value, for checking', '', "_One line for each item of the answer key's totals, as the grader reads them. Words in a value are copied from the source._", '', f"| What | Value | Unit | How | Source {D('pinlist')} |", '|---|---|---|---|---|']
o += [f"| {t['what']} ({t['id']}) | {PRINTED[t['id']]} | {t['count_unit']} | {t['rule']} | {' '.join(dict.fromkeys(f'[D:{S(x)}]' for x in t['doc_ids']))} |" for t in b.totals]
o += ['', '## The pinned sources', '', f"_{len(PINNED)} files. 'Whose' says who published the file; our own machine readings, receipts and reading records are marked as ours. {D('pinlist')}_", '', f"| File | Whose | Bytes | sha256 | Fetched (UTC) | Address | Document {D('pinlist')} |", '|---|---|---|---|---|---|---|']
o += [f"| {rel} | {kind_of(k, rel)[1]} | {PINNED[rel][1]:,} | {PINNED[rel][0]} | {ADDR[rel][1] or 'see the receipts'} | {ADDR[rel][0]} | {D(k)} |" for k, rel in sorted(SHORT.items(), key=lambda x: x[1])]

fin = ['# Report 02: findings', '', f"| Finding | Status | Edition | Count | {D('pinlist')} |", '|---|---|---|---|---|'] + [f"| {w['title']} | found | public | {fx[FID[k]]['count']} {fx[FID[k]]['count_unit']} | {F(k)} |" for k, w in W.items()]
for k, w in W.items():
    fin += ['', f"## {w['title']}", '', f'- Finding {k[1:]}. Status: found. {F(k)}', '', '### What the record shows', '']
    for t, ids, docs in bullets(k):
        by_machine = sorted({SHOW[QWHERE[q][0]] for q in ids if QWHERE[q][0] in PICTURES})
        mark = f" ({', '.join(by_machine)}: machine reading)" if by_machine else ''
        fin.append(f"- {t}{mark} {' '.join([f'[Q:{S(q)}]' for q in ids] + [D(x) for x in docs] + [F(k)])}")
    qs = list(dict.fromkeys(q for *_, ids, _ in WQ[k] for q in ids))
    if qs:
        fin += ['', '### Where the quoted words stand', ''] + [f'- {nice(QWHERE[q][0])}, {QWHERE[q][1]}: "{QWHERE[q][2]}" [Q:{S(q)}]' for q in qs]
    if SPEC[k][0]:
        fin += ['', '### The law and the statewide rule beside it', ''] + [f'- {Lq(c)}' for c in SPEC[k][0]]
    if w.get('machine_read_parts'):
        fin += ['', '### Read by machine from pictures of pages', ''] + [f'- {x}. {F(k)}' for x in w['machine_read_parts']]
    fin += ['', '### Not shown', '', f'- {NO_NAMES[0].upper() + NO_NAMES[1:]}. {F(k)}', f"- {w['does_not_show']} {F(k)}", '', '### Where this comes from', ''] + [f'- {x}. {F(k)}' for x in w['basis']]
    if w.get('see_also'): fin += [f"- See also: {w['see_also']}. {F(k)}"]

gap_ = ['# Report 03: gaps, and where the sources do not line up', '', '## What is missing', ''] + [f'- {k}. {WORDS["gaps"][k]} {Gt(k)}' for k in G]
gap_ += ['', '## Where the sources do not line up', '', f"- Whatcom County's rules decline a complaint about a pending case in one rule and give it 25 days in another (finding 13). {F('F13')}",
         f"- {V['W_decline25']} of the {V['w_decline']} courts that print the decline sentence print a 25-day sentence too (finding 22). {F('F22')}", f"- The county's policy prints two standards for a criminal record (finding 17). {F('F17')}",
         f"- Who removes a guardian from Whatcom County's registry is printed three ways (finding 19). {F('F19')}", f"- The state site's link for Whatcom ends 'Effective-September-2024' and carries the document number of the September 2025 file (finding 20). {F('F20')}"]
pk = ['# Report 04: findings packet', '', '## How to check this yourself', '', f"- Every source is listed in report 01 with its address, size and sha256, and in {os.path.basename(PINLIST)} in the key folder. {D('pinlist')}",
      f"- The answer key ({KEY_NAME}) and its second counts were merged before any builder code was written. The sentences follow the key's wording; the numbers in them are counted from the saved files. {D('key')} {D('words')}",
      f"- To check a quoted passage, open the source at the PDF page given under 'Where the quoted words stand' and read it there. {D('RULES')}", f"- {MACHINE} Check those by eye on the page. {D('OCR_Chelan')}",
      f"- {sum(1 for _ in CARRIED)} values in report 01 say how many sentences the key's second count checked. They are carried and marked, not counted here. {D('key')}", '', '## Each finding and its records', '']
for k in W:
    f = fx[FID[k]]
    pk.append(f"- {f['title']}: {f['count']} {f['count_unit']}, {len(f['record_ids'])} record{'s' * (len(f['record_ids']) != 1)}, {len(f['law_quote_ids'])} passages of law, {len(f['quote_ids'])} other quoted passages. {F(k)}")

res = b.write(OUT, {'report/00-synopsis.md': synopsis, 'report/01-record.md': o, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gap_, 'report/04-findings-packet.md': pk}, {
    'key': KEY_NAME, 'title': 'Washington: guardians ad litem', 'finding_ids': FID, 'finding_order': list(W), 'gap_ids': G, 'total_paths': TOTPATH, 'cover_lines': WORDS['cover'], 'privacy_rules': WORDS['privacy_rules'],
    'words_file': {'name': os.path.basename(WORDSP), 'sha256': bc.sha_f(WORDSP), 'what': "the wording of the findings, gaps and cover follows the answer key word for word; the numbers and lists of courts in braces are filled in from this builder's own counts"},
    'carried_not_counted': [[g_, it, v] for (g_, it), v in CARRIED.items()], 'machine_reading': MACHINE,
    'decided': "Alexander, 2027-01-02 (project chat): yes to building this packet. It is a draft for review and reaches nothing live.",
    'visibility_rule': 'Nothing in this part is held for the admin edition. Names of guardians stay out of every edition until Alexander confirms the named list.',
    'pinned_inputs': {'files': len(PINNED), 'bytes': sum(x[1] for x in PINNED.values()), 'list_sha256': PINLIST_SHA}, 'text_rules': TEXT_RULE,
}, extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
mp = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(mp)); meta['built_by'] = 'Claude (guardian ad litem lane)'
open(mp, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
