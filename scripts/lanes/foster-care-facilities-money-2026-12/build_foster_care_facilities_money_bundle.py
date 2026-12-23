#!/usr/bin/env python3
"""Sealed bundle for the foster care lane, second part: Washington agencies, facilities and money.

Built on the shared core (export-format/tools/bundle_core.py), in the shape of the courts packet of this lane: cover,
cited synopsis, one section per finding with the law, public and admin editions. Nothing in the shared tools is changed.

It reads the 79 pinned files (each checked against its sha256) and the receipt of where each came from. It reads no
total, finding, gap or trap from the answer key: the key file is registered as a document and nothing in it is used.
Every number below is counted here from the pinned files.

No child, parent, foster parent, relative caregiver, family member or reporter is named. The state's contract files
hold contractor names under many descriptions; this builder writes a contractor's name only when its row carries one
of the seven placement descriptions, and writes no date or amount of a child-specific contract beside a name.

Usage: python3 -I build_foster_care_facilities_money_bundle.py WA <pinned_inputs_dir> <export-format tools dir> <bundle_dir> <key.json>
"""
import collections, csv, decimal, glob, html, json, os, re, sys

STATE, IN, TOOLS, OUT, KEYP = sys.argv[1:6]
assert STATE == 'WA', 'only Washington has a source table so far'
sys.path.insert(0, TOOLS)
import bundle_core as bc   # noqa: E402

BUILDER_VERSION = '0.1.0'
NAME = 'wa-foster-care-facilities-money-2026-12-v1'
KEY_NAME = 'WA_FOSTER_CARE_FACILITIES_MONEY_KEY_v0.2.json'
KEY_SHA = '0fc82fe86e19b95d1bd60396138f40a9534e78aa4c966563e62aa14df1da1f27'
RECEIPT_SHA = '2dfc49d286e94328ba5830385c715e0848073188f716b45cea20cc4b9f3c78d1'
READ = '2026-12-23'
P = lambda *a: os.path.join(IN, *a)
S = bc.S

# PINNED-BEGIN (the 79 input files and their sha256, as in docs/keys/foster-care/pinned_inputs_facilities_money_sha256.txt)
PINNED = {
    'dcyf/LIC_0030_Region_1.pdf': 'b166d77fec0b9b557951bcaee6a39bb5d6fb9e5308b393dad7663d6454074960',
    'dcyf/LIC_0030_Region_2.pdf': 'dda85bd7d17778f516aa895933aeb7cc181268669d820c9faa5195bfa38d0c07',
    'dcyf/LIC_0030_Region_3.pdf': '439e2c96e7dd621665b2b693833f1c2dbf807f31162d61bafb4e5158249b3f34',
    'dcyf/LIC_0030_Region_4.pdf': 'c288368f89ba310f288f032ad1b94f0a1012ca29dacc53427bf3abfd3c446cfc',
    'dcyf/LIC_0030_Region_5.pdf': '4156741217544e731dece21ebd5bd7b5fe6e1cd1799e899063e38cdf7da84e83',
    'dcyf/LIC_0030_Region_6.pdf': '10f56b6b6be903e6d3f0cd7f5fc845bb853a8a65a45131d78253b9972ce9986f',
    'dcyf/LIC_0147.pdf': '6d2e9b75a592a5a4248463044e3ccfac098bbf0a50953588c06b6467971bb4cd',
    'dcyf/child-placing-agencies.html': '8a7de414711d014f32141446b323a73d020f6c9843eef567a7bb601e1d9c42d3',
    'dcyf/cpa-contacts.html': 'e5345d9c200e30b98d27e2c12216518668c6b24e33c95ab6eb3a896ed9b2828f',
    'dcyf/group-care.html': '5d64ad1fba85a70ba60c6fee61983de6bc97bed4e2b3ea0f44e13f633e814bd6',
    'des/agency_contracts_fy2021_buf8-6px9_view.json': 'd76647449e3503eb12b703a65dabbd2a6ff826d451100bd444c6f262c0da50f2',
    'des/agency_contracts_fy2022_pwse-3zea_agency307.csv': '3b6cca100fd40818c4d2c8162687df1ac28c56aa5d9148fbfd0ba8b4adbb29ce',
    'des/agency_contracts_fy2022_pwse-3zea_view.json': 'f1f4d8b0cbbfff687689c344e73fd16f2338eaa0d771fd6df815bcd348828305',
    'des/agency_contracts_fy2023_mz6y-pfem_agency307.csv': 'b402ace57e99f5353ca92e96b1e3985d415363ecc01d8d6afdd53f2094051c3f',
    'des/agency_contracts_fy2023_mz6y-pfem_view.json': '66b54a1452a7aa9f2124c19848c33d7d958ceba12e43bc15dbe10594abe7def3',
    'des/agency_contracts_fy2024_s8d5-pj78_agency307.csv': '3e353d590006b82632ca3d90bf223324f85b15ce92ee96a20681364b3519f7f6',
    'des/agency_contracts_fy2024_s8d5-pj78_view.json': '6afbc8589b6a280196e469ed38fb3a330d45e984887a0ac4317974f8231b568b',
    'des/agency_contracts_fy2025_6fx9-ncas_agency307.csv': '2af1406ac33bfa2fc73cc062d0cf979575be26eebd53262174123ddaee2afa4a',
    'des/agency_contracts_fy2025_6fx9-ncas_view.json': 'bcfb47b79dddd7c8e4e2cdc6dccd6373c96d103f69a98b21d5c005d3b1389650',
    'law/rcw_13.34.030.htm': '5545e96a8df82f6eb26cf756e0bbba1b00938dce7f142069396c8eeca8b556ae',
    'law/rcw_26.44.030.htm': '287a35265e903700a3b09fbc119fd6ce5871e295d85aa95863f0fee2c44423c0',
    'law/rcw_43.06A.030.htm': '0d65cf598c601a94351a276327611c5e33f185251a2dd515e72d1f78afd677e0',
    'law/rcw_74.13.031.htm': '97a94fc4fe3bdbd1c2fc6dfe1670b112e0b90f1b8dda5f7a4d251c9d0b6fc8b4',
    'law/rcw_74.13.0311.htm': '758f6896c09916ab8d67da4cba9a3de41c09fed5cdcf67be516623aa8ae2d680',
    'law/rcw_74.13.035.htm': 'd4f3f98ab6a2bfd55ddc25b77dc77899fd97c3f426d467638ba44713fad8ba97',
    'law/rcw_74.13B.010.htm': 'a2151ddfcec5d2e45880941d2d71358caa3e028e748e34cae678b7abf9022a60',
    'law/rcw_74.13B.020.htm': '923b7b4132b17c46a5306d2971b2bdf84333578999a636a492af56f3d0159815',
    'law/rcw_74.15.010.htm': '0862150c341d63b08e2b7d2128addc0157d594fefd302211f5ef4428798eb8d3',
    'law/rcw_74.15.020.htm': 'bbe0463e2fcc4df92ee862614e9d7969a25738f457118a2c7feca08305cfb0b1',
    'law/rcw_74.15.030.htm': '7b9ec0469df9976530f25688a3e3fdb5d923447aa3712b83cd0c7ae49e2d78d8',
    'law/rcw_74.15.038.htm': '5cf5e174d5676543fb90367587ad4c1942a50b51c41a0023337730547fc0502f',
    'law/rcw_74.15.040.htm': '2bef06be56ca1d7fcc4ed637e6864bb1f7cce76fe9dfc8ce6cbdd1fd7606a5d4',
    'law/rcw_74.15.050.htm': 'b84566980855ac60e83fd6a9a77187c9f25ec383b5f7c4e057284964bada56ea',
    'law/rcw_74.15.060.htm': 'a69ef59d49de55791ccb571a793b4819cbe241e03837d3b1037c94b26b7bf0ab',
    'law/rcw_74.15.070.htm': 'c6645ca2b2ce778acda42d12225eaa39b336fde83e81b41827f2e9b89ddf5716',
    'law/rcw_74.15.080.htm': '71f6d2fa4cfbf4aced0b3dc5d519331679a998087f2134dc22106e248537e1ff',
    'law/rcw_74.15.090.htm': 'c0299a4de0bb754a101895f3efa0803d353c3723877523b4b80c2c33dafa66ed',
    'law/rcw_74.15.100.htm': 'ddaf88d7cade1b37711bfc5523e087add63825567c016880c33cbac0aebce7c1',
    'law/rcw_74.15.110.htm': '9b28e2b34375f5bd7a061c66f43e3a701556115fec8a0b60bdb8862ee7a40c20',
    'law/rcw_74.15.120.htm': '9d5a7de2c6778a6dd6daaedb3f476568870090f3ae7fc9c7c9c5e929de6f83cb',
    'law/rcw_74.15.125.htm': '6c77fb6753c4022778b02cc8d1425193c9edc53d75ccca83634fe9862b4a8680',
    'law/rcw_74.15.127.htm': '3497776b9e37b79cddaf7144abcea9378ba0a06fb01206d4b090bc77de6f63b3',
    'law/rcw_74.15.130.htm': '3573beb396423162632edf9fd27e55de97f9cf757d39004252319241d277e417',
    'law/rcw_74.15.132.htm': '7ae648dec84997ecc02ece14fca07f2e56526e25ce03dd302bdc8b455ed43dd4',
    'law/rcw_74.15.134.htm': 'c77ecdc7303afdf0dab3ec7826d5a7f290226bba12660f8bf366af3b6f21d7ae',
    'law/rcw_74.15.140.htm': '25a2be049856376c86a7d897fef3d8f0a0476385a3e10cf7b97c8af3c369264c',
    'law/rcw_74.15.150.htm': 'c34d95c68863418dd195d7523b8317505153688fec5cdad3d8b512cf7c0f208c',
    'law/rcw_74.15.160.htm': 'd22f0b76c511f8e2d07bb6f03f8ec1e9b7720935d302e76b571a650f865c28b1',
    'law/rcw_74.15.170.htm': '9fea950b7d25ef3b8a6fffccbb81e0ebd717bf31dfce8c4c4710b003d825f0b1',
    'law/rcw_74.15.180.htm': 'ac80f5cab86b0f197faf1fec4b93b9432efafc341b18c6f66037c0ac74a375d0',
    'law/rcw_74.15.190.htm': 'ce226c2e8eb17c90065e2682ca3598fdaba70d19ca34341fdca4e130cb208b02',
    'law/rcw_74.15.200.htm': '4e163b09e16f392a1e9e3752a8a2a20eeff5eaf40430268da32b1926333e3aea',
    'law/rcw_74.15.210.htm': '3a42f59604a4bdfb110b03e5c85dc7cb6dccd0ab52d5790a074eb6b55a5d0c48',
    'law/rcw_74.15.230.htm': '17c00b2ff8f4c68542397ebf65e314386e022bfb6efd51e3f959312b70d667d3',
    'law/rcw_74.15.240.htm': 'f727611540f97e75b7cf39aa23b097274652533381d64a71cfbd42f298810a4b',
    'law/rcw_74.15.250.htm': '641ca5ece6bb31d9f4052b3683b641608f1bfd16b35ead0cd1b728b91d2881d1',
    'law/rcw_74.15.255.htm': 'eee85a57cf37b8dbf34ea68de15338d540791735314b08f4ed2efb765407e438',
    'law/rcw_74.15.280.htm': 'dec03041dbea236bdf8bd3e6a530e72c164638ffdba5f5233e49d70e3ad83fb0',
    'law/rcw_74.15.300.htm': '9cc62eb997eecbac24d9539febb19c78a3db0f2c14ebb572a67ab1ba60a6a040',
    'law/rcw_74.15.311.htm': '9f354dda7ace4e785930b12831ada1f765bb4e782f17c397b5b1868b5ca5e927',
    'law/rcw_74.15.315.htm': 'a58dd27407e0ae820fdb2fd4bf32240f292946a7ac4babebee0a64d793fec026',
    'law/rcw_74.15.325.htm': 'bf4ad09544bc4d12ca0d4a19914885dd0374c29e2cd68be4e02201e38f410d71',
    'law/rcw_74.15.900.htm': '4fd2a4d8af761af0c7daf0c085d8288c5e98e329c93a249cd753d516a4d45b1c',
    'law/rcw_74.15.901.htm': '8e635365958a54b56e476e9b11b1eba1accd27d1e5a98562fd8112a9f8de9085',
    'law/rcw_74.15.902.htm': '8f7a864ed193e7c4341c4119e08ba0918f57483ae45ab9d62f4c9965e27ec3a2',
    'law/rcw_74.15.903.htm': 'd9ed40363dad557c28e981c79b12e5f282e9d139b46dbbb0cdf557c43602b7c8',
    'law/rcw_74.15_chapter.htm': '4f151e59f7cf4eb3b500899b4ff761d4ea30f3024e43a0ece7a8ce589290af95',
    'opendata/4g8r-4ydu_rows.csv': 'f05b740c725d472dbf7c05b14993c28db44574758c84b190cd3c37cf641f7c6c',
    'opendata/4g8r-4ydu_view.json': '6887d5dca50842dec13476c40a09622c231a90aa9bec86aeff4f322824ba56a7',
    'opendata/642c-ux29_rows.csv': 'b5911bc082f3f21db98fd35cd52252edae3f9ca90010457f2bd25c69b292c2c0',
    'opendata/642c-ux29_view.json': 'bf6e16ac3aeacf5771bee4644504a95a543315fc102ced4d5ee95485655b0c0a',
    'opendata/dmt8-quzg_rows.csv': 'ef27da885bede007cc87afd48e5527184bc51bc70f7dbe9e33552b87c7dc45d1',
    'opendata/dmt8-quzg_view.json': '2db0c49039b66d49946a0515d74cbfd56c5762a7f908d6f16be67d00fd46c0f5',
    'opendata/dzfe-8ekk_rows.csv': '39312b722c654b0309428afdb8b247022196e96d57d3898b54add3c9573ee0cf',
    'opendata/dzfe-8ekk_view.json': '135fb2ff8498427e7db191d98e6f507118b66bef2d8ff0431cdd51d945bae5bd',
    'opendata/jdqv-4fu8_rows.csv': '89233f2518ca0be582b957a62186e29be032c78542f76218dc87a0b14ed988b6',
    'opendata/jdqv-4fu8_view.json': '313434f650e364fdaee89573efc6ef359a139a9faee674a832f99ff46d8f954a',
    'opendata/jq8n-5me2_rows.csv': '02d7426bfba96f01eba18eb1b1009bd3c2655421101f4663b87c11fc5db964c8',
    'opendata/jq8n-5me2_view.json': 'e6ea6b29786370095ddf0d98014ed967d33bf900b43b1fac3abc2d4ca887aeb4',
}
# PINNED-END

b = bc.Bundle(NAME, os.path.abspath(__file__), 'foster_care_facilities_money_lane_builder', BUILDER_VERSION,
              {'state': STATE, 'lane': 'foster care and child welfare', 'part': 'agencies, facilities and money',
               'not_in_this_part': ['courts and mandated reporting law (the courts packet of this lane)', 'guardians ad litem (their own lane)',
                                    'the department\'s timeliness records', 'owners, officers and tax returns', 'every other state'],
               'sources_pinned_on': READ})

# documents ------------------------------------------------------------------------------------------------
LANE = 'Luminari, foster care lane (not a government file)'
DCYF = 'Washington State Department of Children, Youth, and Families'
PARTY = {'law': ('statute', 'Washington State Legislature, Office of the Code Reviser', 'Revised Code of Washington, as published on the read date'),
         'dcyf': ('agency_page_or_form', DCYF, 'page or form as published on the read date'),
         'des': ('state_contract_list', 'Washington State Department of Enterprise Services, on data.wa.gov',
                 "Agency Contracts file for one fiscal year, the department's rows (agency 307), as served on the read date"),
         'opendata': ('agency_open_data', DCYF + ', on data.wa.gov', 'dataset as served on the read date')}
receipt = list(csv.DictReader(open(P('RECEIPT.tsv'), encoding='utf-8'), delimiter='\t'))
if bc.sha_f(P('RECEIPT.tsv')) != RECEIPT_SHA:
    raise bc.BuildError('the receipt is not the pinned receipt')
if sorted(r['path'] for r in receipt) != sorted(PINNED):
    raise bc.BuildError('the receipt and the pinned list do not name the same files')
INPUT_BYTES = 0
for r in sorted(receipt, key=lambda r: r['path']):
    rel = r['path']
    if os.path.getsize(P(rel)) != int(r['bytes']) or r['sha256'] != PINNED[rel]:
        raise bc.BuildError('receipt row differs from the pinned file: ' + rel)
    typ, party, release = PARTY[os.path.dirname(rel)]
    b.doc(rel, P(rel), typ, party, r['url'], release, r['fetched_utc'][:10], expect_sha=PINNED[rel])
    INPUT_BYTES += int(r['bytes'])
FETCHED = sorted(r['fetched_utc'] for r in receipt)
b.doc('receipt', P('RECEIPT.tsv'), 'download_receipt', LANE, 'project files, foster-care-lane/wa-facilities-money-2026-12-v1/inputs/RECEIPT.tsv (not published)',
      'written while the inputs were fetched, 2026-12-23', READ, expect_sha=RECEIPT_SHA)
b.doc('key', KEYP, 'answer_key', LANE, 'Atlas repository, docs/keys/foster-care/' + KEY_NAME, 'answer key v0.2, 2026-12-23', READ, expect_sha=KEY_SHA)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'
R = lambda rid: f'[R:{S(rid)}]'
c_ = lambda v: f'{v:,}'


def fv(v):
    """A value as the reports print it: whole numbers with commas, a list joined by ' / '."""
    if isinstance(v, list):
        return ' / '.join(fv(x) for x in v)
    return f'{v:,}' if isinstance(v, int) and not isinstance(v, bool) else str(v)


def dollars(cents):
    return ('-' if cents < 0 else '') + f'${abs(cents) // 100:,}.{abs(cents) % 100:02d}'


# source texts -----------------------------------------------------------------------------------------------
def squash(t):
    t = t.replace('\xa0', ' ').replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    return re.sub(r'\s+', ' ', t).strip()


HTM_RULE = ("text of the saved page: script and style blocks removed, tags replaced by a space, entities unescaped, curly quotes and non-breaking spaces made plain, "
            "whitespace collapsed, and a space left before a comma, semicolon or period (where a link tag stood) removed; the quote must be in that text, character for character")
NOTE_RULE = "the description field of the saved view file, curly quotes and non-breaking spaces made plain, whitespace collapsed; the quote must be in that text, character for character"
_text = {}


def text(rel):
    if rel not in _text:
        t = open(P(rel), encoding='utf-8-sig', errors='replace').read()
        t = re.sub(r'<(script|style).*?</\1>', ' ', t, flags=re.S | re.I)
        _text[rel] = re.sub(r' ([,;.])', r'\1', squash(html.unescape(re.sub(r'<[^>]+>', ' ', t))))
    return _text[rel]


def take(src, phrase):
    p = squash(phrase)
    i = src.lower().find(p.lower())
    if i < 0:
        raise bc.BuildError('phrase not in its source: ' + p[:90])
    return src[i:i + len(p)]


LAWTXT = {}
RCWF = lambda c: f'law/rcw_{c}.htm'


def law(cite, sec, loc, phrase):
    src = text(RCWF(sec))
    q = take(src, phrase)
    LAWTXT[cite] = q
    return b.law_row(cite, RCWF(sec), loc, q, src, READ, HTM_RULE)


Q = lambda cite: f'[Q:{S(b.law_qid(cite))}]'
Qd = lambda qid: f'[Q:{S(qid)}]'
LQ = lambda cite: f'{cite}: "{LAWTXT[cite]}" {Q(cite)}'

law('RCW 74.15.090', '74.15.090', 'the section',
    'it shall hereafter be unlawful for any agency to receive children, expectant mothers or developmentally disabled persons for supervision or care, '
    'or arrange for the placement of such persons, unless such agency is licensed as provided in chapter 74.15 RCW')
law('RCW 74.15.130(1)', '74.15.130', 'subsection (1)',
    'An agency may be denied a license, or any license issued pursuant to chapter 74.15 RCW and RCW 74.13.031 may be suspended, revoked, modified, or not renewed by the secretary upon proof')
law('RCW 74.15.030(2)', '74.15.030', 'subsection (2)', 'to adopt and publish minimum requirements for licensing applicable to each of the various categories of agencies to be licensed')
law('RCW 74.15.040', '74.15.040', 'the section', 'The department shall maintain a list of applicants through which placement may be undertaken.')
law('RCW 74.15.325', '74.15.325', 'subsection (1)', 'examination of comparable criteria as listed in subsection (2) of this section')
law('RCW 74.15.125', '74.15.125', 'the section', 'for up to six months')
law('RCW 26.44.030', '26.44.030', 'subsection (1)(a)',
    'When any member of the clergy, practitioner, county coroner or medical examiner, law enforcement officer, professional school personnel, registered or licensed nurse, '
    'social service counselor, psychologist, pharmacist, employee of the department of children, youth, and families')

# chapter 74.15 RCW: every section the chapter's own list names ---------------------------------------------------
CH = 'law/rcw_74.15_chapter.htm'
LISTED = sorted(set(re.findall(r'74\.15\.(\d+[A-Z]?)\b', text(CH))))
HAVE = sorted(k[len('law/rcw_74.15.'):-len('.htm')] for k in PINNED if re.fullmatch(r'law/rcw_74\.15\.\d+[A-Z]?\.htm', k))
OWN = {s: text(RCWF('74.15.' + s)).split(' NOTES:')[0] for s in LISTED if s in HAVE}
WORDS = [('roster', r'\broster'), ('directory', r'\bdirectory'), ('website or web site', r'\bwebsite|\bweb site'), ('publish', r'\bpublish'), ('list', r'\blist'), ('public', r'\bpublic')]
WORD_RULE = ("in each section's own text (the saved page up to where its notes begin), the times a word beginning with these letters appears, without regard to case")
WC = {s: {w: len(re.findall(p, t, re.I)) for w, p in WORDS} for s, t in OWN.items()}
WSUM = {w: sum(WC[s][w] for s in WC) for w, _ in WORDS}
WSEC = {w: sorted(s for s in WC if WC[s][w]) for w, _ in WORDS}
PROB = [{'six': 6}[x] for x in re.findall(r'for up to (six) months', OWN['125']) + re.findall(r'an additional (six) months', OWN['125'])]

# the department's contact page of child placing agencies -----------------------------------------------------------
CP = 'dcyf/cpa-contacts.html'
ws = lambda t: ' '.join(t.replace('\xa0', ' ').split())
_raw = open(P(CP), encoding='utf-8', errors='replace').read()
HEADINGS = [ws(html.unescape(re.sub(r'<[^>]+>', ' ', m.group(2)))) for m in re.finditer(r'(?is)<h([34])\b[^>]*>(.*?)</h\1\s*>', _raw)]
REGION = re.compile(r'^(Adoption-Only )?Child Placing Agencies Serving Region (\d)$')
SECTIONS, _cur = collections.OrderedDict(), None
for h in HEADINGS:
    m = REGION.match(h)
    if m:
        _cur = ('adoption-only' if m.group(1) else 'foster care', m.group(2))
        SECTIONS[_cur] = []
    elif _cur and h:
        SECTIONS[_cur].append(h)
plain = lambda n: ws(re.sub(r'\(.*?\)', '', n)).upper()
FOS = [n for (k, _), v in SECTIONS.items() if k == 'foster care' for n in v]
ADO = [n for (k, _), v in SECTIONS.items() if k == 'adoption-only' for n in v]
TRIBAL_CPA = [n for n in FOS + ADO if '(TRIBAL CPA)' in n.upper()]
TRIBAL_ANY = [n for n in FOS + ADO if re.search(r'\([^)]*tribal[^)]*\)', n, re.I)]
LICNO = len(re.findall(r'license number|license #|capacity', html.unescape(re.sub(r'<[^>]+>', ' ', _raw)), re.I))
AG = collections.OrderedDict()
for (kind, reg), names in SECTIONS.items():
    for n in names:
        a = AG.setdefault(plain(n), {'printed': [], 'foster care': [], 'adoption-only': [], 'entries': 0})
        if n not in a['printed']:
            a['printed'].append(n)
        a[kind].append(reg)
        a['entries'] += 1
CP_RULE = ("the saved page's h3 and h4 headings, in page order: a heading that reads '[Adoption-Only ]Child Placing Agencies Serving Region N' opens a section, "
           "and every other heading under it is one entry; a name is made plain by dropping text in brackets and using upper case")

# the state's contract list, the department's rows ------------------------------------------------------------------
ORG = re.compile(r"\b(INC|LLC|PLLC|PS|CORP|CORPORATION|COMPANY|CO|LTD|LLP|PC|DBA|SERVICES|SERVICE|CENTER|CENTRE|ASSOCIATION|FOUNDATION|TRIBE|TRIBES|TRIBAL|NATION|COUNTY|CITY|UNIVERSITY|COLLEGE|SCHOOL|SCHOOLS|DISTRICT|YMCA|YWCA|COUNCIL|HOUSE|HOME|HOMES|MINISTRIES|CHURCH|CLINIC|HEALTH|HOSPITAL|COUNSELING|THERAPY|FAMILY|FAMILIES|CHILDREN|CHILDRENS|YOUTH|COMMUNITY|ALLIANCE|PROGRAM|PROGRAMS|GROUP|PARTNERS|SOLUTIONS|INSTITUTE|NETWORK|CONSULTING|ASSOCIATES|DEPARTMENT|OFFICE|STATE|WASHINGTON|SOCIETY|PROJECT|RANCH|ACADEMY|MISSION|COALITION|CONNECTIONS|RESOURCES|ACTION|VILLAGE|CLUB|LEARNING|EDUCATION|EDUCATIONAL|BEHAVIORAL|TREATMENT|RECOVERY|FOSTER|FOSTERING|CARE|SUPPORT|LEGAL|LAW|EVALUATIONS|PSYCHOLOGICAL|PSYCHOLOGY)\b")
MONEY_RULE = ('an amount cell is read exactly, in cents: a plain number, a number with a dollar sign and commas, a number in brackets (a decrease, read as negative) '
              'or a number written with E; an empty cell is 0; any other cell is counted as not read and taken as 0')
NB_RULE = "rows whose purpose begins 'NB ' (NB - Payments to Providers for Direct Client Services)"


def cents(cell, unread):
    t = (cell or '').replace('$', '').replace(',', '').replace(' ', '')
    if not t:
        return 0
    neg = t.startswith('(') and t.endswith(')')
    t = t[1:-1] if neg else t
    if not re.fullmatch(r'-?\d+(\.\d+)?(E\d+)?', t):
        unread.append(1)
        return 0
    v = int((decimal.Decimal(t) * 100).to_integral_value(rounding=decimal.ROUND_HALF_UP))
    return -v if neg else v


YEARS = ['2022', '2023', '2024', '2025']
CON, CONF, NBROWS = {}, {}, {}
for fy in YEARS:
    hit = sorted(k for k in PINNED if re.fullmatch(rf'des/agency_contracts_fy{fy}_[a-z0-9-]+_agency307\.csv', k))
    assert len(hit) == 1, fy
    CONF[fy] = hit[0]
    rows = list(csv.DictReader(open(P(hit[0]), encoding='utf-8')))
    assert all(r['agency_number_agency_name'].startswith('307') for r in rows)
    nb = [r for r in rows if r['purpose_of_the_contract'].startswith('NB ')]
    NBROWS[fy] = nb
    unread = []
    names = {r['contractor_name_search_for'].strip() for r in nb}
    notorg = {n for n in names if not ORG.search(n.upper().replace("'", '').replace('.', ''))}
    CON[fy] = {'rows': len(rows), 'described': sum(1 for r in rows if r.get('purpose_of_the_contract_1', '').strip()),
               'vendor': sum(1 for r in rows if r.get('statewide_vendor_number', '').strip()), 'nb': len(nb), 'names': len(names),
               'net': sum(cents(r['cost_of_contract'], unread) for r in nb), 'federal': sum(cents(r['federal_amount'], unread) for r in nb),
               'state': sum(cents(r['state_amount'], unread) for r in nb), 'other': sum(cents(r['other_amount'], unread) for r in nb)}
    CON[fy]['zero'] = sum(1 for r in nb if cents(r['cost_of_contract'], []) == 0)
    CON[fy]['unread'] = len(unread)
    CON[fy]['notorg'] = len(notorg)
    CON[fy]['notorg_rows'] = sum(1 for r in nb if r['contractor_name_search_for'].strip() in notorg)
    del rows, names, notorg

SEVEN = ['Behavior Rehabilitation Services', 'Child Placing Agency (CPA)', 'Special CPA Group Receiving Care', 'Emergent Placement Services',
         'Medically Fragile Youth Services', 'In-State Intensive Residential Child Specific', 'Out of State Intensive Residential Child Specific']
CHILD_SPECIFIC = SEVEN[5:]
NB24 = NBROWS['2024']
DESCRIPTIONS_24 = len({r['purpose_of_the_contract_1'].strip() for r in NB24})
PL, PL_UNREAD = collections.OrderedDict(), []
for d in SEVEN:
    rs = [r for r in NB24 if r['purpose_of_the_contract_1'].strip() == d]
    PL[d] = {'rows': len(rs), 'names': len({r['contractor_name_search_for'].strip() for r in rs}), 'net': sum(cents(r['cost_of_contract'], PL_UNREAD) for r in rs),
             'zero': sum(1 for r in rs if cents(r['cost_of_contract'], []) == 0)}
PLROWS = [r for r in NB24 if r['purpose_of_the_contract_1'].strip() in SEVEN]
# a contractor is carried by name only from these rows; a child-specific row adds the description to the name and nothing else
CTR = collections.OrderedDict()
for r in sorted(PLROWS, key=lambda r: (r['contractor_name_search_for'].strip().upper(), r['purpose_of_the_contract_1'].strip())):
    n, d = r['contractor_name_search_for'].strip(), r['purpose_of_the_contract_1'].strip()
    c = CTR.setdefault(n, {'descriptions': [], 'rows': collections.OrderedDict(), 'zero': collections.OrderedDict()})
    if d not in c['descriptions']:
        c['descriptions'].append(d)
    if d not in CHILD_SPECIFIC:
        c['rows'][d] = c['rows'].get(d, 0) + 1
        c['zero'][d] = c['zero'].get(d, 0) + (1 if cents(r['cost_of_contract'], []) == 0 else 0)
del NBROWS

# the name-only match (admin) ----------------------------------------------------------------------------------------
DROP = ('INC', 'LLC', 'THE', 'SPC', 'PS')
MATCH_RULE = 'upper case; text in brackets dropped; & read as AND; punctuation dropped; the words INC, LLC, THE, SPC and PS dropped; then equal as a whole'
simple = lambda n: ' '.join(w for w in re.sub(r'[^A-Z0-9 ]', '', re.sub(r'\(.*?\)', '', n).upper().replace('&', ' AND ')).split() if w not in DROP)
PAGE_SIMPLE, ROW_SIMPLE = collections.OrderedDict(), collections.OrderedDict()
for n in FOS + ADO:
    PAGE_SIMPLE.setdefault(simple(n), [])
    if n not in PAGE_SIMPLE[simple(n)]:
        PAGE_SIMPLE[simple(n)].append(n)
for n in CTR:
    ROW_SIMPLE.setdefault(simple(n), []).append(n)
BOTH = sorted(set(PAGE_SIMPLE) & set(ROW_SIMPLE))

# reports by kind of reporter; children in out-of-home care --------------------------------------------------------
IK, IKV = 'opendata/jdqv-4fu8_rows.csv', 'opendata/jdqv-4fu8_view.json'
IR = list(csv.DictReader(open(P(IK), encoding='utf-8')))
ILAST, IFIRST = max(r['intake_year'] for r in IR), min(r['intake_year'] for r in IR)
ISEL = [r for r in IR if r['county'] == 'STATEWIDE' and r['age_group'] == 'Under 18' and r['intake_year'] == ILAST]
BYTYPE = collections.OrderedDict()
for t in sorted({r['referent_type'] for r in ISEL}):
    d = {r['decision']: r['child_count'] for r in ISEL if r['referent_type'] == t}
    BYTYPE[t] = [int(d['Screen In']), int(d['Screen Out'])]
IN_N = {'rows': len(IR), 'blank': sum(1 for r in IR if not r['child_count'].strip()), 'counties': len({r['county'] for r in IR}), 'types': len({r['referent_type'] for r in IR}),
        'sum_in': sum(v[0] for v in BYTYPE.values()), 'sum_out': sum(v[1] for v in BYTYPE.values())}
del IR
INOTE = squash(json.load(open(P(IKV), encoding='utf-8')).get('description') or '')
ITITLE = json.load(open(P(IKV), encoding='utf-8')).get('name') or ''
Q_NOTE_89 = b.quote(IKV, 'description of the dataset', take(INOTE, 'CPS intakes involving over 89,000 children statewide'), 'document_text', INOTE, NOTE_RULE)
Q_NOTE_46 = b.quote(IKV, 'description of the dataset', take(INOTE, '46,000 total children in intakes screened in for a CPS response'), 'document_text', INOTE, NOTE_RULE)
OK_, OKV = 'opendata/4g8r-4ydu_rows.csv', 'opendata/4g8r-4ydu_view.json'
OOH = sorted(csv.DictReader(open(P(OK_), encoding='utf-8')), key=lambda r: r['state_fiscal_year'])
OTITLE = json.load(open(P(OKV), encoding='utf-8')).get('name') or ''

# records ------------------------------------------------------------------------------------------------------------
spine = []


def rec(stream, release, entity, id_system, name, fields, doc_key, admin=None):
    rid = b.record(stream, release, entity, id_system, name, fields, doc_key)
    r = b.rec_by_id[rid]
    row = {'record_id': rid, 'doc_id': r['doc_id'], 'entity_id': r['entity_id'], 'stream': r['stream'], 'release': r['release'], 'fields': r['fields'],
           'visibility': 'admin' if admin else 'public'}
    if admin:
        row['visibility_reason'] = admin
    if rid not in {x['record_id'] for x in spine}:
        spine.append(row)
    return rid


LAW_REL = f'chapter 74.15 RCW as published and read on {READ}'
SREC = collections.OrderedDict()
for s in OWN:
    f = {'Citation': 'RCW 74.15.' + s}
    f.update({f"Times A Word Beginning '{w}' Appears": str(WC[s][w]) for w, _ in WORDS})
    f['How It Was Counted'] = WORD_RULE
    SREC[s] = rec('rcw_74_15_section_word_counts', LAW_REL, 'wa-law:RCW 74.15.' + s, 'washington_law_citation', 'RCW 74.15.' + s, f, RCWF('74.15.' + s))
CP_REL = f"the department's CPA Contacts page as shown on {READ}"
AREC = collections.OrderedDict()
for k, a in AG.items():
    AREC[k] = rec('dcyf_child_placing_agency_contact_page', CP_REL, 'dcyf-cpa-contact-page:' + k, 'agency_name_as_printed_made_plain', a['printed'][0],
                  {'Agency (as the page prints it)': '; '.join(a['printed']), 'Regions Under The Foster Care Headings': ', '.join(a['foster care']) or 'none',
                   'Regions Under The Adoption-Only Headings': ', '.join(a['adoption-only']) or 'none', 'Entries On The Page': str(a['entries']),
                   'Marked (Tribal CPA)': 'yes' if any('(TRIBAL CPA)' in p.upper() for p in a['printed']) else 'no',
                   'Brackets Hold The Word Tribal': 'yes' if any(re.search(r'\([^)]*tribal[^)]*\)', p, re.I) for p in a['printed']) else 'no'}, CP)
YREC = collections.OrderedDict()
for fy in YEARS:
    c = CON[fy]
    f = {'Fiscal Year': fy, 'Rows': str(c['rows']), 'Rows With A Description': str(c['described']), 'Rows With A Statewide Vendor Number': str(c['vendor']),
         'Provider-Payment Rows': str(c['nb']), 'Distinct Contractor Names On Those Rows': str(c['names']), 'Net Listed Amount (dollars)': dollars(c['net']),
         'Federal Amount (dollars)': dollars(c['federal']), 'State Amount (dollars)': dollars(c['state']), 'Other Amount (dollars)': dollars(c['other']),
         'Provider-Payment Rows Listed At $0': str(c['zero']), 'Amount Cells Not Read As A Number': str(c['unread'])}
    YREC[fy] = rec('des_agency_contracts_dcyf_by_fiscal_year', f"Agency Contracts files, the department's rows (agency 307), read {READ}", 'des-agency-contracts:agency-307:fy' + fy,
                   'state_agency_number_and_fiscal_year', f'Agency 307, fiscal year {fy}', f, CONF[fy])
C24 = CONF['2024']
PL_REL = f"Agency Contracts file for fiscal year 2024, the department's provider-payment rows, read {READ}"
DREC = collections.OrderedDict()
for d, v in PL.items():
    DREC[d] = rec('des_agency_contracts_fy2024_placement_description', PL_REL, 'des-agency-contracts:fy2024:description:' + d, 'contract_description_as_printed', d,
                  {'Description (as the file prints it)': d, 'Rows': str(v['rows']), 'Distinct Contractor Names': str(v['names']), 'Net Listed Amount (dollars)': dollars(v['net']),
                   'Rows Listed At $0': str(v['zero']), 'Child-Specific (shown as totals only)': 'yes' if d in CHILD_SPECIFIC else 'no'}, C24)
KREC = collections.OrderedDict()
for n, c in CTR.items():
    KREC[n] = rec('des_agency_contracts_fy2024_placement_contractor', PL_REL, 'des-agency-contracts:fy2024:placement-contractor:' + n, 'contractor_name_as_printed', n,
                  {'Contractor (as the file prints it)': n, 'Descriptions Its Rows Carry': '; '.join(c['descriptions']),
                   'Rows By Description (child-specific rows are not counted beside a name)': '; '.join(f'{d}: {k}' for d, k in c['rows'].items()) or 'not shown',
                   'Rows Listed At $0 By Description': '; '.join(f'{d}: {k}' for d, k in c['zero'].items()) or 'not shown'}, C24)
TREC = collections.OrderedDict()
for t, (a, z) in BYTYPE.items():
    TREC[t] = rec('dcyf_children_in_cps_intakes_by_kind_of_reporter', f'{ITITLE}, read {READ}', f'dcyf-cps-intakes:{ILAST}:statewide:under-18:' + t, 'kind_of_reporter_as_printed', t,
                  {'Kind Of Reporter (as the file prints it)': t, 'Year': ILAST, 'Area': 'STATEWIDE', 'Age Group': 'Under 18',
                   'Children In Screened-In Intakes': str(a), 'Children In Screened-Out Intakes': str(z)}, IK)
OREC = collections.OrderedDict()
for r in OOH:
    OREC[r['state_fiscal_year']] = rec('dcyf_children_in_out_of_home_care_point_in_time', f'{OTITLE}, read {READ}', 'dcyf-out-of-home-care:fy' + r['state_fiscal_year'],
                                       'state_fiscal_year', 'State fiscal year ' + r['state_fiscal_year'],
                                       {'State Fiscal Year': r['state_fiscal_year'], 'Children In Out-Of-Home Care On The Last Day': r['point_in_time_children_in']}, OK_)
MREC = collections.OrderedDict()
for k in BOTH:
    MREC[k] = rec('name_only_match_contact_page_and_fy2024_placement_contract', f'{CP_REL}; {PL_REL}', 'name-only-match:' + k, 'name_made_simple_for_matching', k,
                  {'Name After Simplifying': k, 'On The Contact Page As': '; '.join(PAGE_SIMPLE[k]), 'On The Contract List As': '; '.join(ROW_SIMPLE[k]),
                   'Descriptions On The Contract Rows': '; '.join(sorted({d for n in ROW_SIMPLE[k] for d in CTR[n]['descriptions']})), 'Joined By': 'name alone', 'Rule': MATCH_RULE},
                  C24, admin='name_only')

# totals -----------------------------------------------------------------------------------------------------------
T = {}


def tot(tid, what, value, unit, rule, keys):
    b.total(tid, what, value, unit, rule, keys)
    T[tid] = value


SEC_LABEL = lambda k: f'Region {k[1]}, {k[0]}'
by_fy = lambda key: [[fy, CON[fy][key]] for fy in YEARS]
by_d = lambda key: [[d, PL[d][key]] for d in SEVEN]
CONDOCS = [CONF[fy] for fy in YEARS]
tot('T01A', 'Contact page: entries under each region heading', [[SEC_LABEL(k), len(v)] for k, v in SECTIONS.items()], 'entries', CP_RULE, [CP])
tot('T01B', 'Contact page: entries under the foster care headings and under the adoption-only headings', [len(FOS), len(ADO)], 'entries (foster care, adoption-only)', CP_RULE, [CP])
tot('T01C', 'Contact page: distinct agency names', [len({plain(n) for n in FOS}), len({plain(n) for n in ADO}), len(AG)], 'names (foster care headings, adoption-only headings, whole page)', CP_RULE, [CP])
tot('T01D', 'Contact page: entries and names marked (Tribal CPA), and entries and names whose brackets hold the word Tribal',
    [len(TRIBAL_CPA), len({plain(n) for n in TRIBAL_CPA}), len(TRIBAL_ANY), len({plain(n) for n in TRIBAL_ANY})], 'entries, names, entries, names', CP_RULE, [CP])
tot('T01E', "Contact page: times 'license number', 'license #' or 'capacity' appear", LICNO, 'times', "counted in the saved page's text, without regard to case", [CP])
tot('T01F', 'Contact page: regions with a heading', sorted({k[1] for k in SECTIONS}), 'region numbers', CP_RULE, [CP])
tot('T02A', "Contract list: the department's rows", by_fy('rows'), 'rows, by fiscal year', 'rows of the saved file (agency 307)', CONDOCS)
tot('T02B', 'Contract list: rows with a description', by_fy('described'), 'rows, by fiscal year', 'rows whose second purpose column is not blank', CONDOCS)
tot('T02C', 'Contract list: rows with a statewide vendor number', by_fy('vendor'), 'rows, by fiscal year', 'rows whose vendor number column is not blank', CONDOCS)
tot('T02D', 'Contract list: provider-payment rows', by_fy('nb'), 'rows, by fiscal year', NB_RULE, CONDOCS)
tot('T02E', 'Contract list: distinct contractor names on provider-payment rows', by_fy('names'), 'names, by fiscal year', 'the contractor name column, with leading and trailing spaces removed', CONDOCS)
tot('T02F', 'Contract list: net listed amount on provider-payment rows', by_fy('net'), 'cents, by fiscal year', MONEY_RULE, CONDOCS)
tot('T02G', 'Contract list: federal amount on provider-payment rows', by_fy('federal'), 'cents, by fiscal year', MONEY_RULE, CONDOCS)
tot('T02H', 'Contract list: state amount on provider-payment rows', by_fy('state'), 'cents, by fiscal year', MONEY_RULE, CONDOCS)
tot('T02I', 'Contract list: other amount on provider-payment rows', by_fy('other'), 'cents, by fiscal year', MONEY_RULE, CONDOCS)
tot('T02J', 'Contract list: provider-payment rows listed at $0', by_fy('zero'), 'rows, by fiscal year', 'rows whose cost cell reads as 0', CONDOCS)
tot('T02K', 'Contract list: amount cells not read as a number', by_fy('unread'), 'cells, by fiscal year', MONEY_RULE, CONDOCS)
tot('T02L', 'Contract list, fiscal year 2025: contractor names a word list does not mark as an organization, and the rows on those names',
    [CON['2025']['notorg'], CON['2025']['notorg_rows']], 'names, rows',
    'a name is marked when it holds one of a fixed list of organization words (INC, LLC, SERVICES, TRIBE, SCHOOL and the like; the list is in the builder); the names are counted and never written', [CONF['2025']])
tot('T02M', 'Fiscal year 2024 placement descriptions: rows', by_d('rows'), 'rows, by description', "provider-payment rows whose description is exactly the one named", [C24])
tot('T02N', 'Fiscal year 2024 placement descriptions: distinct contractor names', by_d('names'), 'names, by description', 'the contractor name column, with leading and trailing spaces removed', [C24])
tot('T02O', 'Fiscal year 2024 placement descriptions: net listed amount', by_d('net'), 'cents, by description', MONEY_RULE, [C24])
tot('T02P', 'Fiscal year 2024 placement descriptions: rows listed at $0', by_d('zero'), 'rows, by description', 'rows whose cost cell reads as 0', [C24])
tot('T02Q', 'Fiscal year 2024: rows under the seven descriptions, distinct contractor names under them, distinct descriptions on all provider-payment rows, amount cells not read',
    [len(PLROWS), len(CTR), DESCRIPTIONS_24, len(PL_UNREAD)], 'rows, names, descriptions, cells', NB_RULE, [C24])
S15 = [RCWF('74.15.' + s) for s in OWN]
tot('T03A', "Chapter 74.15 RCW: sections in the chapter's own list, and sections pinned and read", [len(LISTED), len(OWN)], 'sections (listed, read)', "section numbers on the saved chapter page", [CH] + S15)
tot('T03B', "Chapter 74.15 RCW: times each word appears in the sections' own text", [[w, WSUM[w]] for w, _ in WORDS], 'times, by word', WORD_RULE, S15)
tot('T03C', 'Chapter 74.15 RCW: the sections that hold each word', [[w, ', '.join(WSEC[w]) or 'none'] for w, _ in WORDS], 'section numbers, by word', WORD_RULE, S15)
tot('T03D', 'RCW 74.15.125: months of a probationary license, and of its extension', PROB, 'months (first period, additional period)', "the numbers written as words in the section's two sentences", [RCWF('74.15.125')])
tot('T04A', 'Reports by kind of reporter: rows in the file, rows with a blank count, county values, kinds of reporter', [IN_N['rows'], IN_N['blank'], IN_N['counties'], IN_N['types']],
    'rows, rows, values, kinds', 'rows and distinct values of the saved file', [IK])
tot('T04B', 'Reports by kind of reporter: first and last year in the file', [IFIRST, ILAST], 'years', 'the smallest and largest intake year', [IK])
tot('T04C', f'Children in screened-in and screened-out intakes, statewide, under 18, {ILAST}, by kind of reporter', [[t, v] for t, v in BYTYPE.items()],
    'children (screened in / screened out), by kind of reporter; never added together', "rows whose county is STATEWIDE, age group is Under 18 and year is the last year", [IK])
tot('T04D', 'What those rows add to (shown only to say they are not a count of children)', [IN_N['sum_in'], IN_N['sum_out']], 'row sums (screened in, screened out); not a count of children',
    'the nine rows added, to set beside the department\'s own note', [IK, IKV])
tot('T05A', 'Children in out-of-home care: rows, first and last fiscal year in the file', [len(OOH), OOH[0]['state_fiscal_year'], OOH[-1]['state_fiscal_year']], 'rows, year, year', 'rows of the saved file', [OK_])
tot('T05B', 'Children in out-of-home care on the last day of the state fiscal year, last three years in the file', [[r['state_fiscal_year'], int(r['point_in_time_children_in'])] for r in OOH[-3:]],
    'children, by state fiscal year', 'the cells of the saved file', [OK_])
tot('T06A', 'Name-only match: contact page names after simplifying, fiscal year 2024 placement contractor names after simplifying, names on both', [len(PAGE_SIMPLE), len(ROW_SIMPLE), len(BOTH)],
    'names, names, names', MATCH_RULE, [CP, C24])
tot('T07A', 'Pinned input files, and files that do not match their sha256', [len(PINNED), 0], 'files, files', 'each file is checked against the pinned list and the receipt before anything is read', ['receipt'])
ADMIN_TOTALS = {'T06A'}

# gaps -------------------------------------------------------------------------------------------------------------------
G, GTEXT = collections.OrderedDict(), {}


def gap(k, gtype, text_, item, why, blocks, where):
    G[k] = b.gap(gtype, item, why, blocks, where)
    b.gaps[-1]['named_as'] = text_
    GTEXT[k] = text_


Gt = lambda k: f'[G:{S(G[k])}]'
DEPT = 'a records request to the Department of Children, Youth, and Families'
gap('G01', 'not_in_files', "No public roster of licensed group care facilities was found: not on the department's group care page and not in the state's open data catalog (searched 2026-12-23). "
    "Names, addresses, license type, capacity and license status of group care facilities are a records request to the department.",
    'a roster of licensed group care facilities', 'the law requires a license, and no public file shows who holds one', 'any statement about which group care facilities are licensed', DEPT)
gap('G02', 'not_in_files', "What the department pays under Behavior Rehabilitation Services, child placing agency and emergent placement contracts is not in the public contract list: "
    "every such row in fiscal year 2024 is listed at $0. Payments by provider are a records request, or a question to the state's fiscal office.",
    'payments by provider under placement contracts', 'the contract list holds no amount for these contracts', 'any figure for what an agency or facility was paid', DEPT + ", or a question to the state's fiscal office")
gap('G03', 'not_in_files', "How many children are in group care, in a child placing agency's foster home, in a hotel or office, or placed out of state, by month, is not in the pinned files.",
    'children by kind of placement, by month', 'the out-of-home care file is one number a year', 'any figure by kind of placement', "the department's placement data")
gap('G04', 'not_in_files', 'Counts of license denials, suspensions, revocations and probationary licenses for group care facilities and child placing agencies were not found in any public file.',
    'counts of license actions', 'the law lets the secretary act on a license, and no public file counts how often', 'any figure on license actions', DEPT)
gap('G05', 'not_in_files', 'Inspection and complaint findings for group care facilities were not found in any public file.',
    'inspection and complaint findings for group care facilities', 'nothing pinned shows what an inspection or a complaint found', 'any statement about conditions in a facility', DEPT)
gap('G06', 'not_read', "Not read: the department's licensing rules (chapters 110-145 and 110-147 WAC), the law or instruction that sets what an agency must enter in the state's contract list, "
    "the Public Records Act, and federal law on group care (42 U.S.C. 672(k), 675a).",
    'the licensing rules, the contract list instructions, the Public Records Act and federal group care law', 'the word counts cover 39 sections of one chapter',
    'any statement about what the rules or other law require', 'the Washington Administrative Code, the Revised Code of Washington and the United States Code')
gap('G07', 'not_in_files', "The fiscal year 2025 contract list has no description on any of the department's rows, so that year's placement contracts cannot be told apart from its other contracts.",
    "a description on the department's fiscal year 2025 contract rows", 'without it the newest year cannot be read by kind of contract', 'any fiscal year 2025 figure for placement contracts',
    'the Department of Enterprise Services and the department')
gap('G08', 'not_joined', 'Owners, officers and board members of the agencies and facilities are not joined: no Secretary of State record and no tax return is pinned in this version.',
    'owners, officers and board members of the agencies and facilities', 'who owns and runs a provider is not in the pinned files', 'any statement about ownership or control',
    "the Secretary of State's corporations records and Internal Revenue Service filings")
gap('G09', 'not_joined', 'Federal foster care dollars are not traced to a provider: the contract list has one federal column per row and the federal award record names only the department.',
    'federal foster care dollars by provider', 'the federal award names only the department', 'any statement about federal dollars reaching a provider', 'federal award records and the department')
gap('G10', 'not_in_files', 'The file of reports by kind of reporter ends at 2022, leaves small cells blank, and does not say why an intake was screened out.',
    'reports by kind of reporter after 2022, with reasons for screening out', 'the newest years and the reasons are not published', 'any current figure or any reason for a screening decision', 'the department')
gap('G11', 'not_checked', "The two facilities named on out-of-state child-specific contracts are not checked against their own states' licensing records.",
    "the licensing records of two out-of-state facilities", 'their home states license them, and those records are not pinned', 'any statement about those facilities\' licenses', "the licensing agencies of the facilities' own states")
gap('G12', 'not_built', 'Every other state: nothing here has been done outside Washington yet.', 'the same work for every other state', 'work done for one state has to reach every state',
    'any statement about another state', "each state's child welfare agency, contract list and licensing law")

# findings ---------------------------------------------------------------------------------------------------------------
FID, FS = collections.OrderedDict(), collections.OrderedDict()
CW = ['child_welfare']
NO_NAMES = 'which children, parents, foster parents, relative caregivers, families and reporters: none is named in what is carried here'


def finding(k, title, key_kind, duty, def_id, status, kinds, domains, statement, cites, rids, count, unit, not_shown, facts, says, admin=None):
    extra = {'title': title, 'kind_in_the_answer_key': key_kind, 'duty_holder': duty, 'edition': 'admin' if admin else 'public'}
    if admin:
        extra.update({'visibility': 'admin', 'visibility_reason': admin})
    FID[k] = b.finding(def_id, '1', status, kinds, domains, statement, [b.law_qid(c) for c in cites], rids, count, unit, not_shown, extra=extra)
    FS[k] = {'title': title, 'key_kind': key_kind, 'duty': duty, 'status': status, 'statement': statement, 'cites': cites, 'facts': facts, 'says': says, 'not_shown': not_shown, 'admin': admin,
             'count': count, 'unit': unit, 'rids': rids}


F = lambda k: f'[F:{S(FID[k])}]'
fact = lambda label, v, toks: (f'{label}: {fv(v)}', toks)
some = lambda d, n=6: ' '.join(R(x) for x in list(d.values())[:n])

finding('F01', 'A license is required; the licensing chapter does not provide for a public list', 'law against the record', 'Department of Children, Youth, and Families (the secretary)',
        'fostercare.facilities.license_required_no_public_list_in_chapter', 'found', ['legislative_gap', 'accountability_gap'], CW,
        f"RCW 74.15.090 makes it unlawful for an agency to receive children or arrange their placement unless it is licensed. In the {len(OWN)} sections of chapter 74.15 RCW, "
        f"'roster', 'directory' and 'website' appear {WSUM['roster'] + WSUM['directory'] + WSUM['website or web site']} times, 'publish' {WSUM['publish']} time, "
        f"a word beginning 'list' {WSUM['list']} times and 'public' {WSUM['public']} times; none of those uses provides for a public list of who is licensed.",
        ['RCW 74.15.090', 'RCW 74.15.130(1)', 'RCW 74.15.030(2)', 'RCW 74.15.040', 'RCW 74.15.325'], list(SREC.values()), len(SREC), 'sections of chapter 74.15 RCW read',
        [NO_NAMES, 'law outside chapter 74.15 RCW: the licensing rules, the Public Records Act and other chapters are not read', 'any facility or agency by name'],
        [fact("sections of chapter 74.15 RCW in the chapter's own list, all read", len(OWN), f"{D(CH)} {some(SREC, 3)}"),
         fact("times 'roster', 'directory' or 'website' appear in those sections' own text", WSUM['roster'] + WSUM['directory'] + WSUM['website or web site'], some(SREC, 3)),
         fact("times 'publish' appears", WSUM['publish'], R(SREC['030'])),
         fact("times a word beginning 'list' appears", WSUM['list'], f"{R(SREC['040'])} {R(SREC['325'])}"),
         fact("times 'public' appears", WSUM['public'], ' '.join(R(SREC[s]) for s in WSEC['public']))],
        [('RCW 74.15.090 says it is unlawful for an agency to receive children or arrange their placement unless it is licensed', Q('RCW 74.15.090')),
         ('RCW 74.15.130(1) says a license may be suspended, revoked, modified or not renewed by the secretary; the word is may', Q('RCW 74.15.130(1)')),
         ("the one use of 'publish' is in RCW 74.15.030(2): the secretary is to adopt and publish minimum requirements for licensing; it is about the rules, not about a list of who is licensed", Q('RCW 74.15.030(2)')),
         (f"the count covers the {len(OWN)} sections of chapter 74.15 RCW and nothing else: the department's rules (chapters 110-145 and 110-147 WAC), the Public Records Act and other chapters are not read (G06)", 'G06'),
         (f"no public roster of licensed group care facilities was found on the department's group care page or in the state's open data catalog on {READ} (G01); that is a statement about where this lane looked, not that none exists", 'G01'),
         ("a word beginning 'list' appears twice: RCW 74.15.040 says the department shall maintain a list of applicants through which placement may be undertaken, "
          "which is a list of people applying to be a foster family home, and the section does not say the list is public; RCW 74.15.325 says criteria 'as listed in subsection (2)', which is about accreditation criteria",
          f"{Q('RCW 74.15.040')} {Q('RCW 74.15.325')}"),
         ("the five uses of 'public' are about public and private facilities, public agencies and public high schools; none is about making a record public", ' '.join(R(SREC[s]) for s in WSEC['public']))])

NF, NA = len({plain(n) for n in FOS}), len({plain(n) for n in ADO})
finding('F02', "The department's contact page of child placing agencies", 'the record', 'Department of Children, Youth, and Families',
        'fostercare.facilities.child_placing_agency_contact_page', 'found', ['accountability_gap'], CW,
        f"The department's contact page lists {len(FOS)} entries under its foster care headings ({NF} distinct agency names) and {len(ADO)} under its adoption-only headings, across {len({k[1] for k in SECTIONS})} regions. "
        f"It prints no license number, license status or capacity.",
        ['RCW 74.15.090'], list(AREC.values()), len(AREC), 'agency names on the contact page',
        [NO_NAMES, 'contact staff, phone numbers and e-mail addresses: they stay in the saved page', 'whether any agency on the page is licensed, and whether any licensed agency is missing from it'],
        [fact('regions on the page', len({k[1] for k in SECTIONS}), D(CP)),
         fact('entries under the foster care headings', len(FOS), D(CP)),
         fact('distinct agency names under those headings', NF, some(AREC, 4)),
         fact('entries under the adoption-only headings', len(ADO), D(CP)),
         fact('distinct agency names on the whole page', len(AG), some(AREC, 4)),
         fact('entries marked (Tribal CPA)', len(TRIBAL_CPA), ' '.join(R(AREC[plain(n)]) for n in TRIBAL_CPA)),
         fact('entries whose brackets hold the word Tribal', len(TRIBAL_ANY), ' '.join(sorted({R(AREC[plain(n)]) for n in TRIBAL_ANY}))),
         fact('times a license number or a capacity is printed', LICNO, D(CP))],
        [('the page is a contact list for families choosing an agency; it prints no license number, license status or capacity', D(CP)),
         (f'an agency can be listed in more than one region, so entries are more than agencies: {len(FOS)} entries, {NF} distinct names', D(CP)),
         ('an entry is a heading under a region heading, as the page marks it; the page marks one agency as a region-level heading and one region heading as an agency-level heading, and both are read for what they say', D(CP)),
         ('agencies are named as the page prints them; the page also prints contact staff, phone numbers and e-mail addresses, which stay in the saved page and are not carried here', D(CP)),
         ('the page shows the agencies the department lists on the day it was saved; it is not stated to be every licensed agency', D(CP))])

finding('F03', "What the state's contract list says each contract is for, year by year", 'the record', 'Department of Children, Youth, and Families; Department of Enterprise Services (publisher)',
        'fostercare.money.contract_list_descriptions_by_year', 'found', ['accountability_gap', 'documented_anomaly'], CW,
        f"In the state's Agency Contracts file for fiscal year 2025, the description column is blank on all {c_(CON['2025']['rows'])} of the department's rows. In the fiscal year 2024 file it is filled on all {c_(CON['2024']['rows'])}. "
        f"No row in any of the four years has a statewide vendor number.",
        [], list(YREC.values()), len(YREC), 'fiscal-year files',
        [NO_NAMES, 'any contractor by name', 'what the law or instruction requires an agency to enter in the file (G06)'],
        [fact('fiscal year 2022: rows with a description, of rows', [CON['2022']['described'], CON['2022']['rows']], R(YREC['2022'])),
         fact('fiscal year 2023', [CON['2023']['described'], CON['2023']['rows']], R(YREC['2023'])),
         fact('fiscal year 2024', [CON['2024']['described'], CON['2024']['rows']], R(YREC['2024'])),
         fact('fiscal year 2025', [CON['2025']['described'], CON['2025']['rows']], R(YREC['2025'])),
         fact('rows with a statewide vendor number, any of the four years', sum(CON[fy]['vendor'] for fy in YEARS), some(YREC))],
        [(f"these are the department's rows (agency 307) in the Department of Enterprise Services' Agency Contracts files on data.wa.gov, as saved on {READ}", ' '.join(D(CONF[fy]) for fy in YEARS)),
         (f"in the fiscal year 2025 file the description column is blank on all {c_(CON['2025']['rows'])} of the department's rows; in the fiscal year 2024 file it is filled on all {c_(CON['2024']['rows'])}", f"{R(YREC['2025'])} {R(YREC['2024'])}"),
         ('without a description or a vendor number, the fiscal year 2025 file names who holds a contract but not what the contract is for', R(YREC['2025'])),
         ('which law or instruction sets what an agency must enter in that file is not read (G06)', 'G06')])

ZERO5 = SEVEN[:5]
f4 = lambda d, *ks: [PL[d][k] for k in ks]
finding('F04', 'Placement contracts in fiscal year 2024: who is listed, and at what amount', 'the record', 'Department of Children, Youth, and Families',
        'fostercare.money.placement_contracts_fy2024_listed_amounts', 'found', ['accountability_gap', 'documented_anomaly'], CW,
        f"In the fiscal year 2024 contract list, {len(PLROWS)} of the department's rows carry one of seven placement descriptions, under {len(CTR)} contractor names. "
        f"All {sum(PL[d]['rows'] for d in ZERO5)} rows under five of the descriptions are listed at $0. The two child-specific descriptions carry {dollars(PL[CHILD_SPECIFIC[0]]['net'])} and {dollars(PL[CHILD_SPECIFIC[1]]['net'])} in listed amounts.",
        [], list(KREC.values()), len(KREC), 'contractor names under the seven placement descriptions',
        [NO_NAMES, "a child-specific contract's own dates or amount beside any facility: those rows are shown as totals only", 'what was paid under any contract (G02)'],
        [fact('Behavior Rehabilitation Services: rows, distinct contractor names, rows listed at $0', f4(SEVEN[0], 'rows', 'names', 'zero'), R(DREC[SEVEN[0]])),
         fact('Child Placing Agency (CPA)', f4(SEVEN[1], 'rows', 'names', 'zero'), R(DREC[SEVEN[1]])),
         fact('Special CPA Group Receiving Care', f4(SEVEN[2], 'rows', 'names', 'zero'), R(DREC[SEVEN[2]])),
         fact('Emergent Placement Services', f4(SEVEN[3], 'rows', 'names', 'zero'), R(DREC[SEVEN[3]])),
         fact('Medically Fragile Youth Services', f4(SEVEN[4], 'rows', 'names', 'zero'), R(DREC[SEVEN[4]])),
         fact('In-State Intensive Residential Child Specific: rows, distinct contractor names, net listed amount in cents', f4(SEVEN[5], 'rows', 'names', 'net'), R(DREC[SEVEN[5]])),
         fact('Out of State Intensive Residential Child Specific', f4(SEVEN[6], 'rows', 'names', 'net'), R(DREC[SEVEN[6]])),
         fact('rows under the seven descriptions', len(PLROWS), ' '.join(R(x) for x in DREC.values())),
         fact('distinct contractor names under them', len(CTR), some(KREC, 4))],
        [('every row under Behavior Rehabilitation Services, Child Placing Agency (CPA), Special CPA Group Receiving Care, Emergent Placement Services and Medically Fragile Youth Services is listed at $0', ' '.join(R(DREC[d]) for d in ZERO5)),
         ('a row listed at $0 is a contract with no amount entered in this file; it does not mean nothing was paid, and what was paid under those contracts is not in the file (G02)', 'G02'),
         (f"the two child-specific descriptions carry amounts: {dollars(PL[SEVEN[5]]['net'])} in state on {PL[SEVEN[5]]['rows']} rows and {dollars(PL[SEVEN[6]]['net'])} out of state on {PL[SEVEN[6]]['rows']} rows; these are listed contract amounts, not payments",
          f"{R(DREC[SEVEN[5]])} {R(DREC[SEVEN[6]])}"),
         ("child-specific rows are shown as totals only: no row's dates or amount is printed beside a facility (privacy rule 3)", f"{R(DREC[SEVEN[5]])} {R(DREC[SEVEN[6]])}"),
         ('contractors under the seven descriptions are agencies and facilities and are named as the file prints them; a row is a contract or an amendment, so rows are more than contractors', D(C24)),
         ('a contractor being absent from this list does not mean it is unlicensed, and being on it does not show its license status', D(C24))])

f5 = lambda fy: [CON[fy]['nb'], CON[fy]['names'], CON[fy]['net']]
finding('F05', "The department's provider-payment contracts as listed, fiscal years 2022 to 2025", 'the record', 'Department of Children, Youth, and Families',
        'fostercare.money.provider_payment_contracts_as_listed', 'found', ['accountability_gap'], CW,
        f"The department's provider-payment rows in the state's contract list carry a net listed amount of {dollars(CON['2022']['net'])} in the fiscal year 2022 file, {dollars(CON['2023']['net'])} in 2023, "
        f"{dollars(CON['2024']['net'])} in 2024 and {dollars(CON['2025']['net'])} in 2025. These are amounts listed for contracts and amendments of every kind of client service, shown side by side.",
        [], list(YREC.values()), len(YREC), 'fiscal-year files',
        [NO_NAMES, 'any contractor by name from these rows', 'what the department spent in any year'],
        [fact('fiscal year 2022: rows, distinct contractor names, net listed amount in cents', f5('2022'), R(YREC['2022'])),
         fact('fiscal year 2023', f5('2023'), R(YREC['2023'])),
         fact('fiscal year 2024', f5('2024'), R(YREC['2024'])),
         fact('fiscal year 2025', f5('2025'), R(YREC['2025'])),
         fact('fiscal year 2025: federal, state and other amounts in cents', [CON['2025']['federal'], CON['2025']['state'], CON['2025']['other']], R(YREC['2025'])),
         fact('fiscal year 2025: rows listed at $0', CON['2025']['zero'], R(YREC['2025'])),
         fact('fiscal year 2025: amount cells that are not a number', CON['2025']['unread'], R(YREC['2025']))],
        [("these are rows the file marks 'NB - Payments to Providers for Direct Client Services'; they cover every kind of client service the department contracts for, early learning included, not foster care alone", some(YREC)),
         ('an amount here is the amount listed for a contract or an amendment, with decreases read as negative; it is not what was spent in that year', some(YREC)),
         ('the four files differ in how many rows the department entered and how it filled them, so the years are shown side by side and not as a trend', some(YREC)),
         ('no contractor is named from these rows unless its row carries one of the seven placement descriptions (privacy rule 2)', D(C24))])

finding('F06', f'Children in reports to child protective services, by the kind of person who reported, {ILAST}', 'the record', 'Department of Children, Youth, and Families',
        'fostercare.reports.children_in_intakes_by_kind_of_reporter', 'found', ['accountability_gap'], CW,
        f"The department's open data counts children in child protective services intakes by the kind of person who reported, for {IFIRST} to {ILAST}. "
        f"For {ILAST}, statewide and under 18, the file shows each kind's children in screened-in and in screened-out intakes. The rows are shown one by one and never added together.",
        ['RCW 26.44.030'], list(TREC.values()), len(TREC), 'kinds of reporter in the file',
        [NO_NAMES, 'any person who made a report: the file has none, and none is described', 'why any intake was screened out', 'any county, and any year after ' + ILAST],
        [fact('kinds of reporter in the file', IN_N['types'], some(TREC, 3)), fact('years in the file', [IFIRST, ILAST], D(IK)), fact('rows', IN_N['rows'], D(IK)), fact('rows with a blank count', IN_N['blank'], D(IK)),
         fact('Educator: children in screened-in and screened-out intakes, statewide, under 18', BYTYPE['Educator'], R(TREC['Educator']))] +
        [fact(t, BYTYPE[t], R(TREC[t])) for t in ('Medical Professional', 'Mental Health Professional', 'Law Enforcement/Corrections', 'Social Service Professional', 'Foster or Child Care Provider',
                                                  'Parent /Guardian', 'Other Relative/Friend/Neighbor', 'Other/Anonymous')],
        [('the file counts children by the kind of reporter; it names no reporter, and no person who reports is named or described anywhere in this packet', D(IK)),
         (f"a child can be counted under more than one kind of reporter and under both decisions: the rows add to {c_(IN_N['sum_in'])} screened in and {c_(IN_N['sum_out'])} screened out, while the department's own note on the file says "
          f"over 89,000 children were in intakes in {ILAST} and 46,000 in screened-in intakes; the rows are never added together and no percentage is taken from them", f"{Qd(Q_NOTE_89)} {Qd(Q_NOTE_46)}"),
         ("the department's note calls a screened-in intake one screened in for a CPS response; the file does not say why an intake was screened out, and no reason is supplied here", Qd(Q_NOTE_46)),
         (f"the file ends at {ILAST}, and {c_(IN_N['blank'])} of its {c_(IN_N['rows'])} rows have a blank count; statewide rows for all children under 18 are used", D(IK)),
         ("RCW 26.44.030 lists who must report; the file's nine kinds are the department's own grouping, and this packet does not map them onto the statute's list", Q('RCW 26.44.030'))])

L3 = OOH[-3:]
finding('F07', 'Children in out-of-home care on the last day of the state fiscal year', 'the record', 'Department of Children, Youth, and Families',
        'fostercare.placements.children_in_out_of_home_care_point_in_time', 'found', ['accountability_gap'], CW,
        f"The department's own point-in-time count shows {c_(int(L3[-1]['point_in_time_children_in']))} children in out-of-home care on the last day of state fiscal year {L3[-1]['state_fiscal_year']}, "
        f"the last year in the file. The file does not say where those children were placed.",
        [], list(OREC.values()), len(OREC), 'state fiscal years in the file',
        [NO_NAMES, 'how many of those children were in group care, in an agency foster home or out of state (G03)', 'any year after ' + L3[-1]['state_fiscal_year']],
        [fact('fiscal year ' + r['state_fiscal_year'], int(r['point_in_time_children_in']), R(OREC[r['state_fiscal_year']])) for r in L3] +
        [fact('last fiscal year in the file', L3[-1]['state_fiscal_year'], D(OK_))],
        [(f"these are the department's own point-in-time counts; the file ends at fiscal year {L3[-1]['state_fiscal_year']}", D(OK_)),
         ("the file does not say how many of those children were in group care, with a child placing agency's foster home, or out of state (G03)", 'G03')])

finding('F08', 'The same agency name on the contact page and on a fiscal year 2024 placement contract', 'a name-only match', 'Department of Children, Youth, and Families',
        'fostercare.facilities.name_only_match_contact_page_and_placement_contract', 'candidate', ['documented_anomaly'], CW,
        f"After simplifying, {len(BOTH)} names are on both the department's contact page ({len(PAGE_SIMPLE)} names) and the fiscal year 2024 placement rows of the contract list ({len(ROW_SIMPLE)} names). "
        "The match is by name alone. The missing piece is a license number, a vendor number or an address on both lists.",
        [], list(MREC.values()), len(MREC), 'names on both lists',
        [NO_NAMES, 'a license number, vendor number or address joining the two lists: neither list prints one', 'whether a matched name is the same legal entity on both lists'],
        [fact('contact page names after simplifying', len(PAGE_SIMPLE), D(CP)), fact('fiscal year 2024 placement contractor names after simplifying', len(ROW_SIMPLE), D(C24)),
         fact('names on both', len(BOTH), some(MREC, 4))],
        [('the match is by name alone: no license number, vendor number or address joins the two lists, so it is held for the admin edition', some(MREC, 2)),
         ('the rule: ' + MATCH_RULE, some(MREC, 2)),
         ('a name on one list and not the other shows nothing about either list: the two were made for different purposes and at different times', f'{D(CP)} {D(C24)}')],
        admin='name_only')

# reports ------------------------------------------------------------------------------------------------------------------
fx = {f['finding_id']: f for f in b.findings}
tok = lambda t: Gt(t) if re.fullmatch(r'G\d\d', t) else t
PUBLIC_F = [k for k in FS if not FS[k]['admin']]
ONE_LINE = {
    'F01': f"An agency needs a license to take children in. The {len(OWN)} sections of the licensing chapter do not provide for a public list of who holds one.",
    'F02': f"The department's contact page lists {len(FOS)} foster care entries for {NF} child placing agencies. It prints no license number, status or capacity.",
    'F03': f"The state's fiscal year 2025 contract list has no description on any of the department's {c_(CON['2025']['rows'])} rows. The 2024 list has one on every row.",
    'F04': f"In fiscal year 2024, all {sum(PL[d]['rows'] for d in ZERO5)} rows for group care, child placing agency and emergent placement contracts are listed at $0. What was paid is not in the file.",
    'F05': f"The department's provider-payment contracts are listed at {dollars(CON['2025']['net'])} in the fiscal year 2025 file. That is a listed amount for every kind of client service. It is not a year's spending.",
    'F06': f"The department counts children in reports by the kind of person who reported, through {ILAST}. No reporter is named, and the rows are never added together.",
    'F07': f"The department counted {c_(int(L3[-1]['point_in_time_children_in']))} children in out-of-home care on the last day of fiscal year {L3[-1]['state_fiscal_year']}. The file does not say where they were placed.",
}
synopsis = [
    '# Washington: foster care agencies, facilities and money, what public records show', '',
    f"Scope: who Washington lists as a child placing agency, what the state's contract list shows for placement contracts, what the licensing chapter says about a public list, "
    f"and the department's own counts of reports and of children in out-of-home care. {D(CP)} {D(C24)} {D(CH)} {D(IK)}",
    f"This is the second part of the foster care lane. Courts and mandated reporting law are in the first part. Guardians ad litem are their own lane. {D('receipt')}",
    f"Sources: {len(PINNED)} files pinned on {READ} ({c_(INPUT_BYTES)} bytes), each listed in report 01 with its address, size and sha256. {D('receipt')}",
    f"Method: official sources only; each count is made from the pinned file and printed with what it is a count of; no child, parent, foster parent, relative caregiver, family member or reporter is named; "
    f"a contractor is named only where the state's file marks it as a placement agency or facility; a listed amount is never called spending. {D('receipt')}", '',
    '## At a glance', '']
synopsis += [f"- {ONE_LINE[k]} {F(k)}" for k in PUBLIC_F]
synopsis += ['', '## Held for the admin edition', '',
             f"- Agency names that appear on both the contact page and the fiscal year 2024 placement contracts, matched by name alone. {F('F08')}", '',
             "## What public files can't show", '']
synopsis += [f"- {GTEXT[k]} {Gt(k)}" for k in G]
synopsis += ['', '_This synopsis is sealed inside the bundle, ahead of the reports._']


def shown(v):
    """The value cell of the totals table: pairs as 'a: b; c: d', a list joined by ' / ', whole numbers with commas."""
    if isinstance(v, list) and v and all(isinstance(x, list) and len(x) == 2 for x in v):
        return '; '.join(f'{a}: {shown(c)}' for a, c in v)
    return fv(v)


rec_ = ['# Report 01: the record', '', '## The record in numbers', '', f"| What | Value | Unit | How counted | Source {D('receipt')} |", '|---|---|---|---|---|']
for t in b.totals:
    held = ' ' + F('F08') if t['id'] in ADMIN_TOTALS else ''
    rec_.append(f"| {t['what']} ({t['id']}) | {shown(t['value'])} | {t['count_unit']} | {t['rule']} | {' '.join(sorted({f'[D:{S(x)}]' for x in t['doc_ids']})[:8])}{held} |")
rec_ += ['', "## Child placing agencies on the department's contact page", '',
         f"_Agency names as the page prints them, with the regions whose headings they stand under. The page is a contact list: it prints no license number, license status or capacity, "
         f"and it is not stated to be every licensed agency. Contact staff, phone numbers and e-mail addresses stay in the saved page. {D(CP)}_", '',
         f"| Agency (as the page prints it) | Regions, foster care headings | Regions, adoption-only headings | Entries | Marked (Tribal CPA) | Record {D(CP)} |", '|---|---|---|---|---|---|']
for k in sorted(AG):
    f = b.rec_by_id[AREC[k]]['fields']
    rec_.append(f"| {f['Agency (as the page prints it)']} | {f['Regions Under The Foster Care Headings']} | {f['Regions Under The Adoption-Only Headings']} | {f['Entries On The Page']} | {f['Marked (Tribal CPA)']} | {R(AREC[k])} |")
rec_ += ['', "## The state's contract list, the department's rows, year by year", '',
         f"_An amount is the amount listed for a contract or an amendment, with decreases read as negative. It is not what was spent. The four files differ in how they were filled, so the years stand side by side and are not a trend. "
         f"No contractor is named from these rows. {' '.join(D(CONF[fy]) for fy in YEARS)}_", '',
         f"| Fiscal year | Rows | Rows with a description | Rows with a vendor number | Provider-payment rows | Distinct contractor names | Net listed amount | Federal | State | Other | Rows listed at $0 | Record {D(C24)} |", '|---|---|---|---|---|---|---|---|---|---|---|---|']
for fy in YEARS:
    c = CON[fy]
    rec_.append(f"| {fy} | {c['rows']:,} | {c['described']:,} | {c['vendor']:,} | {c['nb']:,} | {c['names']:,} | {dollars(c['net'])} | {dollars(c['federal'])} | {dollars(c['state'])} | {dollars(c['other'])} | {c['zero']:,} | {R(YREC[fy])} |")
rec_ += ['', '## Placement contracts in the fiscal year 2024 contract list, by description', '',
         f"_Seven descriptions, as the file prints them. A row listed at $0 has no amount entered in this file; what was paid is not in the file. Child-specific contracts are shown as totals only. {D(C24)}_", '',
         f"| Description (as the file prints it) | Rows | Distinct contractor names | Net listed amount | Rows listed at $0 | Record {D(C24)} |", '|---|---|---|---|---|---|']
for d in SEVEN:
    v = PL[d]
    rec_.append(f"| {d} | {v['rows']} | {v['names']} | {dollars(v['net'])} | {v['zero']} | {R(DREC[d])} |")
rec_ += ['', '## Contractors named under the seven placement descriptions, fiscal year 2024', '',
         f"_Names as the file prints them. The seven descriptions each name a kind of agency or facility. A row is a contract or an amendment. "
         f"A child-specific row adds its description to the name and nothing else: no count, date or amount of a child-specific contract stands beside a name. "
         f"Being on this list does not show a license status, and being absent does not mean unlicensed. {D(C24)}_", '',
         f"| Contractor (as the file prints it) | Descriptions its rows carry | Rows by description | Rows listed at $0 by description | Record {D(C24)} |", '|---|---|---|---|---|']
for n in CTR:
    f = b.rec_by_id[KREC[n]]['fields']
    rec_.append(f"| {n} | {f['Descriptions Its Rows Carry']} | {f['Rows By Description (child-specific rows are not counted beside a name)']} | {f['Rows Listed At $0 By Description']} | {R(KREC[n])} |")
rec_ += ['', f'## Children in reports to child protective services, by kind of reporter, {ILAST}', '',
         f"_{ITITLE}. Statewide rows for all children under 18. A child can be counted under more than one kind of reporter and under both decisions, so the rows are not added together and no percentage is taken. "
         f"The file names no reporter. {D(IK)}_", '',
         f"| Kind of reporter (as the file prints it) | Children in screened-in intakes | Children in screened-out intakes | Record {D(IK)} |", '|---|---|---|---|']
rec_ += [f"| {t} | {a:,} | {z:,} | {R(TREC[t])} |" for t, (a, z) in BYTYPE.items()]
rec_ += ['', '## Children in out-of-home care on the last day of each state fiscal year', '', f"_{OTITLE}. {D(OK_)}_", '',
         f"| State fiscal year | Children | Record {D(OK_)} |", '|---|---|---|']
rec_ += [f"| {r['state_fiscal_year']} | {int(r['point_in_time_children_in']):,} | {R(OREC[r['state_fiscal_year']])} |" for r in OOH]
rec_ += ['', '## Chapter 74.15 RCW, section by section', '',
         f"_{WORD_RULE[0].upper() + WORD_RULE[1:]}. A count says a word is or is not there. It says nothing about law outside these {len(OWN)} sections. {D(CH)}_", '',
         f"| Section | {' | '.join(w for w, _ in WORDS)} | Record {D(CH)} |", '|---|---|---|---|---|---|---|---|']
rec_ += [f"| RCW 74.15.{s} | {' | '.join(str(WC[s][w]) for w, _ in WORDS)} | {R(SREC[s])} |" for s in OWN]
rec_ += ['', '## The same name on both lists (admin edition)', '',
         f"_A match by name alone. {MATCH_RULE[0].upper() + MATCH_RULE[1:]}. No license number, vendor number or address joins the two lists. {F('F08')}_", '',
         f"| Name after simplifying | On the contact page as | On the contract list as | Descriptions on the contract rows | Record {F('F08')} |", '|---|---|---|---|---|']
for k in BOTH:
    f = b.rec_by_id[MREC[k]]['fields']
    rec_.append(f"| {k} | {f['On The Contact Page As']} | {f['On The Contract List As']} | {f['Descriptions On The Contract Rows']} | {R(MREC[k])} {F('F08')} |")
rec_ += ['', '## The pinned sources', '',
         f"_{len(PINNED)} files, {c_(INPUT_BYTES)} bytes, fetched between {FETCHED[0]} and {FETCHED[-1]} (UTC). The address and time of each fetch are in the receipt. "
         f"The contract files are public records and are pinned whole; they are kept out of the public code repository, and no contractor name from outside the seven placement descriptions is in this bundle. {D('receipt')}_", '',
         f"| File | Bytes | sha256 | Fetched (UTC) | Address | Document {D('receipt')} |", '|---|---|---|---|---|---|']
for r in sorted(receipt, key=lambda r: r['path']):
    rec_.append(f"| {r['path']} | {int(r['bytes']):,} | {r['sha256']} | {r['fetched_utc']} | {r['url']} | {D(r['path'])} |")
rec_.append(f"| RECEIPT.tsv (the receipt itself; not a government file) | {os.path.getsize(P('RECEIPT.tsv')):,} | {RECEIPT_SHA} |  | project files | {D('receipt')} |")
rec_.append(f"| {KEY_NAME} (the answer key; nothing in it is read by the builder; not a government file) | {os.path.getsize(KEYP):,} | {KEY_SHA} |  | Atlas repository | {D('key')} |")

fin = ['# Report 02: findings', '', f"| Finding | Kind | Status | Who holds the duty | Edition | Count | {D('receipt')} |", '|---|---|---|---|---|---|---|']
for k in FS:
    s = FS[k]
    fin.append(f"| {s['title']} | {s['key_kind']} | {s['status']} | {s['duty']} | {'admin' if s['admin'] else 'public'} | {s['count']} {s['unit']} | {F(k)} |")
for k in FS:
    s = FS[k]
    adm = ' ' + F(k) if s['admin'] else ''
    fin += ['', f"## {s['title']}", '',
            f"- Finding {k[1:]} ({s['key_kind']}). Who holds the duty: {s['duty']}. Status: {s['status']}. {F(k)}",
            f"- {s['statement']} {F(k)}", '', '### What the law says', '']
    fin += [f"- {LQ(c)}{adm}" for c in s['cites']] or [f"- No section of law is quoted for this finding. {F(k)}"]
    fin += ['', '### What the record shows', '']
    fin += [f"- {a}. {tok(t)}{adm}" for a, t in s['facts']]
    fin += ['', '### What this does and does not say', '']
    fin += [f"- {a}. {tok(t)}{adm}" for a, t in s['says']]
    fin += ['', '### Not shown', '']
    fin += [f"- {a}. {F(k)}" for a in s['not_shown']]

gap_ = ['# Report 03: gaps and conflicts', '', '## What is missing', '']
gap_ += [f"- {k}. {GTEXT[k]} {Gt(k)}" for k in G]
gap_ += ['', '## Where the sources do not line up', '',
         f"- The dataset of reports by kind of reporter is titled '{ITITLE}', and its rows run from {IFIRST} to {ILAST}. Both are shown as the files give them. {D(IKV)} {D(IK)}",
         f"- The contact page's own markup is not uniform: one agency stands as a region-level heading and one region heading as an agency-level heading. Each is read for what it says. {D(CP)}",
         f"- The fiscal year 2024 contract list fills the description on every one of the department's rows and the fiscal year 2025 list on none. {R(YREC['2024'])} {R(YREC['2025'])}"]

pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Every source is listed in report 01 with its address, size and sha256; the same {len(PINNED)} files are fingerprinted in the answer key folder's pinned_inputs_facilities_money_sha256.txt. {D('receipt')}",
      f"- The answer key ({KEY_NAME}) and its second count were committed before any builder code. The builder reads nothing from the key. {D('key')}",
      f"- Each law quote names its section and was found character for character in the pinned page, read as the check rule on the quote says. {D(RCWF('74.15.090'))}",
      f"- The contact page counts can be made again from the saved page's h3 and h4 headings. {D(CP)}",
      f"- The contract figures can be made again from the saved files' purpose, description, contractor name, vendor number and amount columns. Outside the seven placement descriptions no contractor name is written out. {D(C24)}",
      f"- The word counts say how they were counted, in the record for each section. {R(SREC['040'])}",
      '', '## Each finding and its records', '']
for k in FS:
    f = fx[FID[k]]
    pk.append(f"- {FS[k]['title']}: {f['count']} {f['count_unit']}, {len(f['record_ids'])} record{'' if len(f['record_ids']) == 1 else 's'}, {len(f['law_quote_ids'])} law quote{'' if len(f['law_quote_ids']) == 1 else 's'}. {F(k)}")

reports = {'report/00-synopsis.md': synopsis, 'report/01-record.md': rec_, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gap_, 'report/04-findings-packet.md': pk}
res = b.write(OUT, reports, {
    'key': KEY_NAME,
    'title': 'Washington: foster care agencies, facilities and money',
    'finding_ids': FID, 'gap_ids': G,
    'finding_titles': {k: FS[k]['title'] for k in FS},
    'decided': "Alexander, 2026-12-23: 04:22 UTC (decision card) scope approved, courts first, facilities and money to follow; 07:25 UTC (decision card) merge the answer key v0.1 for this part (Atlas pull request 215). "
               "Key v0.2 corrects v0.1's contact page counts and widens one word test; it was written before this builder and is not merged yet. "
               "The packet was built under his standing rule that steps which can be undone go ahead on the recommended option; it reaches nothing live.",
    'visibility_rule': "public by default; admin where an item rests on a single piece of evidence (Alexander, 2026-12-19 09:21 UTC): here, a match between two lists by name alone, reason name_only_match.",
    'names_rule': 'no child, parent, foster parent, relative caregiver, family member or reporter is named; agencies and facilities are named as official sources print them; a contractor is named only when its row carries one of '
                  'the seven placement descriptions; contact staff, phone numbers and e-mail addresses on the contact page are not carried',
    'pinned_inputs': {'files': len(PINNED), 'bytes': INPUT_BYTES, 'pinned_on': READ, 'first_fetch_utc': FETCHED[0], 'last_fetch_utc': FETCHED[-1], 'receipt_sha256': RECEIPT_SHA,
                      'list': 'report/01-record.md, The pinned sources; docs/keys/foster-care/pinned_inputs_facilities_money_sha256.txt'},
    'contract_files': {'columns_read': ['agency_number_agency_name', 'purpose_of_the_contract', 'purpose_of_the_contract_1', 'contractor_name_search_for (written only from rows under the seven placement descriptions)',
                                        'statewide_vendor_number', 'cost_of_contract', 'federal_amount', 'state_amount', 'other_amount'],
                       'seven_placement_descriptions': SEVEN, 'child_specific_descriptions_shown_as_totals_only': CHILD_SPECIFIC, 'kept_out_of_the_public_repository': True},
    'text_rules': {'htm': HTM_RULE, 'dataset_note': NOTE_RULE, 'contact_page': CP_RULE, 'money': MONEY_RULE, 'words': WORD_RULE, 'name_match': MATCH_RULE},
    'beyond_key': ['each agency name on the contact page is carried with its regions (the key holds the counts)',
                   'each contractor name under the seven placement descriptions is carried with its descriptions (the key holds the counts)',
                   'the word counts are carried for each of the 39 sections (the key holds the chapter totals)',
                   'the out-of-home care count is carried for every fiscal year in the file (the key holds the last three)',
                   'RCW 74.15.125 and RCW 74.15.325 are quoted'],
    'not_in_this_part': ['courts and mandated reporting law', 'guardians ad litem', "the department's timeliness records", 'owners, officers and tax returns', 'federal dollars by provider', 'every other state'],
}, extra_files={'data/records_spine.json': sorted(spine, key=lambda x: x['record_id'])})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (foster care lane)'
open(meta_p, 'w').write(bc.canon(meta))
print(json.dumps(res, indent=1))
