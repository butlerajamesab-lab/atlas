#!/usr/bin/env python3
"""Readable PDF of a sealed tribal health and ICWA bundle, in the shape of the elder-care v24 packet
(Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").

Order: cover (what this is, in short, the decision on tribally run programs, edition) -> the sealed synopsis without
its codes -> how to read this and how to check it -> reports 01 to 04, each finding on its own page.

Edition rule (the bundle's manifest, visibility_rule): public by default. In the public edition a line is left out
when it cites an item the bundle marks admin: an admin finding, an admin quote, or an admin record in
data/records_spine.json. The place is marked with how many lines were left out. Nothing else differs.
From packet v6 on, the admin edition holds a reading of the Federal Register list in force, made from its page pictures and
checked by no person. Every line of it cites the admin finding built on it, so the public edition prints none of it.
A cell of that reading keeps its printed lines: the line mark the bundle puts between them is printed, and the line breaks there.

Usage: python3 -I render_tribal_icwa_readable.py <bundle_dir> <out.pdf> public|admin
Writes the PDF and an .html beside it. The bundle is not changed; its seal is printed on the cover and in every footer.
Needs node with the playwright package.
"""
import datetime, html, json, os, re, subprocess, sys

B, OUT, EDITION = sys.argv[1], sys.argv[2], sys.argv[3]
assert EDITION in ('public', 'admin'), EDITION
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, quotes, finds, spine, gaps = J('manifest.json'), J('data/quotes.json'), J('data/findings.json'), J('data/records_spine.json'), J('data/gaps.json')
seal = json.load(open(os.path.join(B, 'export_meta.json')))['seal']
ADMIN = {'Q': {q['quote_id'] for q in quotes if q.get('visibility') == 'admin'},
         'F': {f['finding_id'] for f in finds if f.get('visibility') == 'admin'},
         'R': {r['record_id'] for r in spine if r.get('visibility') == 'admin'}}
T = {t['id']: t['value'] for t in man['totals']}
STATE = man['scope']['state']
TITLE = 'Washington: tribal health and ICWA duties, from public federal and state records'
ED = 'Public edition' if EDITION == 'public' else 'Admin edition'
KEYFILE = man.get('key', 'WA_TRIBAL_HEALTH_ICWA_KEY_v0.1.json')
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\])')
LONG = re.compile(r'[^\s<>&;]{24,}')   # a web or e-mail address too long for a table cell gets places where a line may break; its text is unchanged
FINDING_TITLES = set()
HELD = {'lines': 0, 'places': 0}
RD = ((man.get('agent_lists') or {}).get('list_in_force') or {}).get('reading')   # from key v0.6 on: the reading of the list in force (admin only)
LINE_MARK = RD['line_mark'] if RD else None


def breakable(m):
    """Places where a long address or fingerprint may break across lines. The text itself is unchanged."""
    w = m.group(0)
    if re.search(r'[/@._-]', w):
        return re.sub(r'([/@._-])', r'\1<wbr>', w)
    return '<wbr>'.join(w[i:i + 16] for i in range(0, len(w), 16))


def inline(s):
    out = []
    for part in TOK.split(s):
        if TOK.fullmatch(part or ''):
            out.append(f'<span class="tok">{html.escape(part)}</span>')
        else:
            out.append(LONG.sub(breakable, re.sub(r'&quot;(.+?)&quot;', r'<q>\1</q>', html.escape(part))))
    s = ''.join(out)
    return s.replace(LINE_MARK, LINE_MARK.rstrip() + '<br>') if LINE_MARK else s


def md(text):
    h, in_list, in_table = [], False, False
    for line in text.splitlines():
        s = line.rstrip()
        if s.startswith('|') and re.fullmatch(r'\|[\s\-|]+\|', s):
            continue
        if s.startswith('|'):
            cells = [c.strip() for c in s.strip('|').split('|')]
            if not in_table:
                h.append('<table><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in cells) + '</tr>'); in_table = True
            else:
                h.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in cells) + '</tr>')
            continue
        if in_table:
            h.append('</table>'); in_table = False
        if s.startswith('- '):
            if not in_list:
                h.append('<ul>'); in_list = True
            h.append(f'<li>{inline(s[2:])}</li>'); continue
        if in_list:
            h.append('</ul>'); in_list = False
        if s.startswith('### '):
            h.append(f'<h3>{inline(s[4:])}</h3>')
        elif s.startswith('## '):
            cls = ' class="finding"' if s[3:].strip() in FINDING_TITLES else ''
            h.append(f'<h2{cls}>{inline(s[3:])}</h2>')
        elif s.startswith('# '):
            h.append(f'<h1>{inline(s[2:])}</h1>')
        elif s.startswith('_') and s.endswith('_'):
            h.append(f'<p class="note">{inline(s[1:-1])}</p>')
        elif s:
            h.append(f'<p>{inline(s)}</p>')
    if in_list: h.append('</ul>')
    if in_table: h.append('</table>')
    return '\n'.join(h)


def is_held(line):
    if EDITION != 'public':
        return False
    for kind, ids in ADMIN.items():
        for x in re.findall(r'\[' + kind + r':([0-9a-f]+)\]', line):
            if any(a.startswith(x) for a in ids):
                return True
    return False


def note(n):
    one = n == 1
    return (f"_{n} {'line is' if one else 'lines are'} left out of this public edition here, because {'it rests' if one else 'they rest'} on an item the bundle "
            f"marks admin (a single piece of evidence). {'It is' if one else 'They are'} kept in the admin edition._")


def report(name, strip_codes=False):
    """The report's text for this edition. Public: held lines are dropped and counted. Rows held inside a table are counted
    after the table, so the table stays whole. A section whose every cited line is held prints its heading and one note."""
    lines = open(os.path.join(B, 'report', name), encoding='utf-8').read().split('\n')
    # split into sections at '## ' headings
    sections, cur = [], []
    for l in lines:
        if l.startswith('## ') and cur:
            sections.append(cur); cur = []
        cur.append(l)
    sections.append(cur)
    out = []
    for sec in sections:
        cited = [l for l in sec if TOK.search(l)]
        if EDITION == 'public' and cited and all(is_held(l) for l in cited) and sec[0].startswith('## '):
            HELD['lines'] += len(cited); HELD['places'] += 1
            FINDING_TITLES.discard(sec[0][3:].strip())
            out += [sec[0], '', f"_This part is left out of the public edition ({len(cited)} lines), because it rests on an item the bundle marks admin (a single piece of evidence). It is kept in the admin edition._", '']
            continue
        run = 0
        for l in sec:
            if is_held(l):
                run += 1
                continue
            if run and l.strip() and not l.startswith('|') and not l.startswith('- '):
                HELD['lines'] += run; HELD['places'] += 1
                out += ['', note(run), '']
                run = 0
            out.append(re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]', '', l).rstrip() if strip_codes else l)
        if run:
            HELD['lines'] += run; HELD['places'] += 1
            out += ['', note(run), '']
    return '\n'.join(out)


for l in open(os.path.join(B, 'report', '02-findings.md'), encoding='utf-8'):
    if l.startswith('| ') and '[F:' in l and not l.startswith('| Finding'):
        FINDING_TITLES.add(l.split('|')[1].strip())

css = """
@page { size: Letter; margin: 0.6in 0.55in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #1b1f24; }
h1 { font-size: 15pt; margin: 18pt 0 6pt; border-bottom: 1.5px solid #2b4a6f; padding-bottom: 3pt; page-break-before: always; }
h2 { font-size: 11.5pt; margin: 12pt 0 4pt; color: #2b4a6f; }
h2.finding { page-break-before: always; font-size: 13pt; border-bottom: 1px solid #c9d1da; padding-bottom: 2pt; }
h3 { font-size: 10pt; margin: 9pt 0 3pt; color: #3d4a57; }
ul { margin: 2pt 0 6pt 14pt; padding: 0; } li { margin: 0 0 3pt; }
.tok { font-size: 7pt; color: #7a8591; white-space: nowrap; }
q { font-style: italic; color: #333; }
p.note { color: #555; font-style: italic; }
table { border-collapse: collapse; width: 100%; font-size: 7.6pt; margin: 4pt 0 8pt; }
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; overflow-wrap: break-word; }
th { background: #eef2f6; }
tr { page-break-inside: avoid; }
.cover { page-break-after: always; padding-top: 4pt; }
.ctitle { font-size: 21pt; font-weight: 700; color: #2b4a6f; margin: 6pt 0; line-height: 1.2; }
.kicker { color: #5b6773; font-size: 10pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.sub { font-size: 13pt; color: #9a6b1f; margin: 0 0 12pt; font-weight: 600; }
.covermeta th { width: 22%; background: #f6f8fa; }
.covermeta td, .covermeta th { font-size: 9.4pt; padding: 3pt 6pt; }
.mono { font-family: monospace; font-size: 9pt; word-break: break-all; }
.cover h2 { margin: 8pt 0 3pt; }
.synopsis { font-size: 10.3pt; line-height: 1.45; margin: 0 0 4pt; }
.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 6pt 8pt; font-size: 8.6pt; margin: 5pt 0; }
.synopsispage { page-break-after: always; }
.synopsispage h1 { page-break-before: avoid; }
.synopsispage li { font-size: 9.6pt; line-height: 1.4; }
pre { font-size: 7.8pt; background: #f6f8fa; border: 1px solid #c9d1da; padding: 4pt 6pt; white-space: pre-wrap; }
"""

n_admin_f = len(ADMIN['F'])
what = ("This is a collection of public records about two things in Washington: what the law requires when a Native child is in a "
        "custody case, and what the record shows about IHS, tribal and urban Indian health facilities. The law is the federal Indian Child Welfare "
        "Act (ICWA), its federal rule, and Washington's own Indian Child Welfare Act. The record is the 2025 review that Washington's "
        "child welfare agency (DCYF) made of its own cases, with tribal partners, the hospital files the federal government (CMS) "
        "publishes, the Indian Health Service's own list of facilities, and the Bureau of Indian Affairs' listing of the agent each tribe has designated to receive ICWA notice. "
        "This record lays the law beside what DCYF's own review marked, question by question, and says for each measure "
        "whether it rests on a statute or on DCYF's own policy. Every fact comes from a public federal or state file and points back "
        "to it. No tribal-internal data is used. No score, rank or rating is given, and nothing here is an opinion.")
short = [
    f"DCYF reviewed {T['T01'][0]} randomly chosen cases ({T['T01'][1]} CPS and CPS/FAR, {T['T01'][2]} CFWS) against {T['T02'][0]} questions (T01, T02).",
    f"DCYF's reviewer's guide cites a statute for {T['T03'][0]} of those questions and only its own policies for the other {T['T03'][1]} (T03).",
    f"DCYF names statewide reviews in {', '.join(map(str, T['T04']))}; the longest gap is {T['T04G'][0]} years ({T['T04G'][1]} to {T['T04G'][2]}) (T04).",
    f"In {T['T02'][3]} questions the regional figures do not add up to the statewide figure DCYF prints; they are shown as printed (T02).",
    f"CMS lists {T['T05'][1]} hospitals under tribal ownership in one file and {T['T05'][2]} under tribal control in another; {T['T05'][3]} are in Washington (T05)."]
ALL_ROWS = 'T15C' in T   # from key v0.3 on, every Washington row of IHS's list is listed, with its contact
if ALL_ROWS:
    short.append(f"IHS's own facility list has {T['T15'][0]} active Washington rows ({T['T15'][1]} facility IDs) and {T['T15'][5]} hospitals. All {T['T15A'][5]} rows are listed as IHS prints them, "
                 f"with address, hours, phone and contact: {T['T15A'][1]} run by a tribe, {T['T15A'][0]} by IHS, {T['T15A'][2]} by an urban Indian organization, by IHS's three operator fields (T15).")
    short.append(f"Those three fields disagree in {T['T14A'][3]} of {T['T14'][0]:,} rows nationwide and in {T['T15A'][3]} of {T['T15'][0]} Washington rows; the Washington rows are shown as IHS prints them (T14, T15).")
elif 'T15' in T:
    short.append(f"IHS's own facility list has {T['T15'][0]} active Washington rows ({T['T15'][1]} facility IDs) and {T['T15'][5]} hospitals. {T['T15A'][5]} rows are listed, those that "
                 f"all three of IHS's operator fields say IHS ({T['T15A'][0]}) or an urban Indian organization ({T['T15A'][2]}) runs; the {T['T15A'][4]} rows any field marks as tribal are counted, not listed (T15).")
    short.append(f"Those three fields disagree in {T['T14A'][3]} of {T['T14'][0]:,} rows nationwide and in {T['T15A'][3]} of {T['T15'][0]} Washington rows; counts only (T14, T15).")
AG = man.get('agent_lists')   # from key v0.5 on: BIA's own listing of designated agents, and after it the superseded 2025 Federal Register list
if AG:
    bl, f25, inf = AG['bia_listing'], AG['fr_2025_list'], AG['list_in_force']
    short.append(f"BIA's own listing of designated ICWA agents has {bl['washington_rows']} rows with a Washington mailing address. Each is listed as BIA prints it, with the agent, title, address, "
                 f"phone and e-mail. Its data was last edited on {bl['data_last_edited'][:10]} and it was read on {bl['read_on']} (T19).")
    short.append(f"The last designated-agent list the Federal Register printed as text ({f25['citation']}, {f25['published']}) was {f25['status']}. Its {f25['washington_entries']} Washington entries "
                 f"are listed after BIA's listing, labeled superseded. The two tables are not matched to each other, and the list in force is page images"
                 + (" and is not read (T18, T09)." if not RD else ". A reading of its Washington entries, which no person has checked, is held in the admin edition; the public edition prints none of it (T18, T09)."))
    if RD and EDITION == 'admin':
        short.append(f"Admin edition only: the {RD['washington_entries']} Washington entries of the list in force ({inf['citation'].split(' (')[0]}), as read from its page pictures. Claude, an AI, typed {RD['cells']} cells and set them "
                     f"beside a machine reading, which has the same characters in {RD['cells_where_the_machine_reading_has_the_same_characters']}; both readings are printed for the other {RD['cells_where_it_differs']}. "
                     "No person has checked the reading. Before sending a notice, check the Federal Register page itself (T20).")
decision = ("<p class='edition'><b>Decided by Alexander, 2026-12-21.</b> Findings about a tribal government or its 638 program are held until a "
            "council-approval route exists, as with Recognition Atlas. This version lists no tribe-operated clinic in either edition: a row of IHS's facility list that "
            "any operator field marks as tribal is counted and never listed. "
            "Findings here are about federal and state duty-holders.</p>")
if ALL_ROWS:
    decision = ("<p class='edition'><b>Decided by Alexander, 2026-12-21.</b> Only the Recognition cards, taken from unrecognized tribes' own home pages, wait for tribal council "
                "approval. The rest of the tribal material is public, because it helps people in that lane. So this version lists every Washington row of IHS's facility list, "
                "tribally run clinics included, with the contact IHS prints. Names that a government document prints are not hidden. A finding about a tribe's own program "
                "would come to him first, and this version makes none. Findings here are about federal and state duty-holders."
                + (" At 11:58 UTC he allowed the two sites that BIA's listing of designated agents is read from." if AG else '') + "</p>")
if EDITION == 'public':
    ed_note = (f"<p class='edition'><b>Public edition.</b> {n_admin_f} findings and {len(ADMIN['R'])} records are left out, because each rests on a single piece of "
               "evidence: a single case, one read-only snapshot of Luminari's own directory, or a map colour read by eye"
               + (", or on a reading of page pictures that no person has checked (the Washington entries of the Federal Register list in force)" if RD else '') + ". Their places are marked with a count of the "
               "lines left out. When one region's figure for a question is a single case, that question's whole regional row is left out, so the single case can't be "
               "worked out from the others. They are kept in the admin edition. Everything else is the same in both editions.</p>")
else:
    ed_note = (f"<p class='edition'><b>Admin edition.</b> This edition also prints the {n_admin_f} findings and {len(ADMIN['R'])} records that rest on a single piece of "
               "evidence: a single case, one read-only snapshot of Luminari's own directory, or a map colour read by eye"
               + (", or on a reading of page pictures that no person has checked (the Washington entries of the Federal Register list in force)" if RD else '') + ". Treat each as a lead to check, not as an "
               "established fact. The public edition leaves them out and marks their places. Everything else is the same in both editions.</p>")
gap_names = ''.join(f"<li>{html.escape(g['required_item'])}</li>" for g in sorted(gaps, key=lambda g: g['required_item']))
cover = ("<div class='cover'><p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div><p class='sub'>{ED}</p><table class='covermeta'>"
         "<tr><th>Scope</th><td>Washington: ICWA notice, qualified expert witness and placement duties and the state's own monitoring duty, as DCYF's 2025 case review "
         "measured them; CMS's record of IHS and tribal hospitals; IHS's own list of IHS, tribal and urban Indian health facilities"
         + ("; each tribe's designated ICWA agent, as BIA's own listing prints it and as the 2025 Federal Register list printed it" if AG else '') + "</td></tr>"
         "<tr><th>Data as of</th><td>DCYF 2025 ICW case review (report dated 2026-01-16; practice from 2024-07-01); chapter 13.38 RCW certified 2024-07-12; "
         "25 CFR part 23 as of 2026-12-01; 25 U.S.C. chapter 21, 2023 edition; CMS Hospital General Information 2026-10-26 and Provider of Services Q3 2026"
         + (f"; IHS's facility list as last edited {man['ihs_list']['data_last_edited']} (fetched 2026-12-21) and its Excel file released June 2023" if 'ihs_list' in man else '')
         + (f"; BIA's listing of designated ICWA agents as last edited {AG['bia_listing']['data_last_edited'][:10]} (read {AG['bia_listing']['read_on']}); the 2025 Federal Register list of designated agents, "
            f"published {AG['fr_2025_list']['published']} and {AG['fr_2025_list']['status']}" if AG else '') + '. ' +
         "Each source is listed in report 01 with its address and fingerprint.</td></tr>"
         f"<tr><th>This view made</th><td>{datetime.datetime.now(datetime.timezone.utc).date().isoformat()}</td></tr>"
         f"<tr><th>Edition</th><td>{ED}</td></tr><tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
         "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr></table>"
         f"<h2>What this is</h2><p class='synopsis'>{html.escape(what)}</p>"
         "<h2>In short</h2><ul>" + ''.join(f'<li>{html.escape(x)}</li>' for x in short) + "</ul>" + decision + ed_note +
         "<h2>What is missing</h2><ul>" + gap_names + "</ul>"
         + ("<p class='note'>Agencies, offices and clinics are named as the government names them, and the contact IHS's list gives for a clinic is printed as IHS prints it. "
            "No child, parent, family member or reporter is named, and no figure is given by tribe. "
            + ("A designated agent is named only as BIA's own listing or the 2025 Federal Register list prints the name, each with its source and date. "
               + ("In this admin edition a name also appears as it was read from the page pictures of the list in force, labeled as an unchecked reading. " if RD and EDITION == 'admin' else '') + "The seal above" if AG else
               "No tribal leader or designated agent is listed by name in this version. The seal above") +
            ''
            if ALL_ROWS else
            "<p class='note'>Agencies and offices are named as the government names them. No child, parent, family member, reporter, tribal leader or tribal agent is named, "
            "and no figure is given by tribe. No contact name, e-mail address or phone number from IHS's list is carried. The seal above")
         + " names the exact sealed bundle this view was made from; anyone holding the bundle can recompute it from the bundle's own files.</p></div>")

parts = [cover]
parts.append('<div class="synopsispage">' + md(report('00-synopsis.md', strip_codes=True)) +
             "<p class='note'>This synopsis prints without its codes; each line's source is in report 00 of the sealed bundle, and every number in it "
             "comes from the reports that follow.</p></div>")
how = ("# How to read this, and how to check it\n\n"
       "- Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, G = gap. The first 12 characters of an ID are printed; the full ID is in the bundle's data files.\n"
       "- \"Fully achieved\" is DCYF's own mark on its own case file, and the percentage beside it is the one DCYF prints. It is not a court ruling that the law was broken in any case.\n"
       "- \"Law cited by DCYF\" means DCYF's reviewer's guide prints a statute under the question. \"DCYF policy only\" means it prints only DCYF's own policies. Where this record adds a law reference of its own, it says so.\n"
       "- \"found\" means the finding was computed from the files and checked. \"candidate\" means a piece is missing, and the line says which piece.\n"
       "- A number DCYF prints is shown as printed, even where DCYF's own tables do not add up; the mismatch is shown beside it and nothing is corrected.\n"
       + ("- IHS's facility list says who runs a site in three fields (ITU code, operated by, governance type). \"Run by\" is what all three say; where they differ the row says \"fields disagree\" and all three are printed. A row is a site or service line, so rows can outnumber facility IDs (ASUFAC).\n"
          "- Every value from IHS's list is printed as IHS prints it, spelling included. An empty cell is a field IHS left empty. The list is a directory, not a finding about any tribe, program or clinic.\n"
          if ALL_ROWS else
          "- IHS's facility list says who runs a site in three fields (ITU code, operated by, governance type). \"Run by\" is printed only where all three agree. A row is a site or service line, so rows can outnumber facility IDs (ASUFAC).\n") +
       "- IHS's live list and its 2023 Excel file are two files with different dates and row rules. They are printed as two sets of counts and nothing is said about when any row differed.\n"
       + ("- A tribe's designated ICWA agent is shown from two sources, one after the other. The first is BIA's own listing, the one bia.gov links as \"Find Agent\": a live view, printed as BIA prints it, with the date its data was last edited and the date it was read. "
          "The second is the last list the Federal Register printed as text (2025), which has been superseded; it is printed as it was printed and labeled superseded on every row.\n"
          "- The two tables are not matched to each other or to anything else, and nothing is said about any difference between them. The Federal Register list in force (2026) prints its entries as page images" + (" and is not read here. " if not RD else
          ". A reading of its Washington entries is held in the admin edition: Claude, an AI, typed it from the pictures and set it beside a machine reading, and no person has checked it. The public edition prints none of it. ") +
          "Before sending a notice, check the list in force or BIA's listing itself.\n" if AG else '') +
       ((f"- In the reading of the list in force, each entry is shown by its Federal Register page and its row on the page, cell by cell. The mark {LINE_MARK.strip()} shows where a printed line ends; lines are not joined. "
          "The right-hand column shows the machine reading where it differs from the typed one, and 'same' where it does not. The reading is matched to nothing, and nothing is said about whether it agrees with the other two tables.\n") if RD and EDITION == 'admin' else '') +
       "- Lists are in question, year, ID or printed order, never by size.\n")
parts.append(md(how))
IHS_RC = 'v3' if ALL_ROWS else 'v2'
parts.append("<h2>To recount the answer key from the same public files</h2>"
             "<pre>python3 -I tribal_icwa_key_recount_v1.py &lt;pinned_inputs_dir&gt; out.json\n"
             f"python3 -I compare_key_to_recount_v1.py {KEYFILE} out.json\n"
             + (f"python3 -I tribal_icwa_key_recount_{IHS_RC}_ihs.py &lt;ihs_download_dir&gt; out_ihs.json\npython3 -I compare_key_to_recount_{IHS_RC}_ihs.py {KEYFILE} out_ihs.json\n" if 'ihs_list' in man else '') +
             ("python3 -I tribal_icwa_key_recount_v4_agents.py &lt;pinned_inputs_dir&gt;/fr/2025-13018.pdf &gt; out_agents_2025.json\n"
                f"python3 -I compare_key_to_recount_v4_agents.py {KEYFILE} out_agents_2025.json\n"
                "python3 -I tribal_icwa_key_recount_v5_bia_agents.py &lt;bia_download_dir&gt; &gt; out_bia_agents.json\n"
                f"python3 -I compare_key_to_recount_v5_bia_agents.py {KEYFILE} out_bia_agents.json\n" if AG else '') +
             ("python3 -I tribal_icwa_key_recount_v6_list_in_force.py &lt;pinned_inputs_dir&gt;/fr26reading/fr_2026-10420_nw_machine_pages_200dpi.json &lt;pinned_inputs_dir&gt;/fr26reading/fr_2026-10420_wa_reading_by_claude.json out_list_in_force.json\n"
              f"python3 -I compare_key_to_recount_v6_list_in_force.py {KEYFILE} out_list_in_force.json\n" if RD else '') +
             f"python3 -I grade_tribal_icwa_key.py {KEYFILE} &lt;bundle_dir&gt; --inputs &lt;pinned_inputs_dir&gt; --public public.html --admin admin.html</pre>"
             "<p class='note'>The key and its recounts are in the Atlas repository under docs/keys/tribal-health-icwa/; the grader is beside the builder under "
             "scripts/lanes/tribal-icwa-2026-12/. The pinned input files are listed in report 01 with their sha256."
             + (" The IHS recount reads the whole IHS download, so that it can check every line of the download receipt: &lt;ihs_download_dir&gt; holds the 25 files "
                "listed in pinned_inputs_ihs_sha256.txt in the key folder. This bundle reads 10 of them, and those 10 are the ihs folder of &lt;pinned_inputs_dir&gt;." if 'ihs_list' in man else '')
             + (" &lt;bia_download_dir&gt; holds the 15 BIA files listed in pinned_inputs_bia_agents_sha256.txt with their receipt under its own name, RECEIPT.tsv; the bia folder of &lt;pinned_inputs_dir&gt; "
                "holds the same 15 files and the receipt as bia_agents_RECEIPT.tsv. Every file this bundle reads is listed in " + ("pinned_inputs_packet_v6_sha256.txt. The three reading files of the list in force are not in the repository, which is public: they are kept in the project with the pinned inputs, "
                "and the key holds their fingerprints. The second count shows how many Washington entries there are and where they sit; it does not check a letter of the reading." if RD else "pinned_inputs_packet_v5_sha256.txt.") if AG else '') + "</p>")
for r in ('01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md'):
    parts.append(md(report(r)))

doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>' + '\n'.join(parts) + '</body></html>'
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777;font-family:sans-serif">Draft, not a notice. {STATE} tribal health and ICWA, {ED.lower()}. '
          f'Seal {seal[:16]}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
# Page scale is set on purpose. Up to v3 the browser shrank every page to about 70% by itself, because one long address was wider than the page;
# long addresses can now break across lines, so nothing is shrunk by accident, and the pages are printed at 80% so that the wide tables fit and stay readable.
PDF_SCALE = '0.8'
js = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer, scale] = process.argv.slice(1); const PDF_SCALE = Number(scale);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + hp);
  await p.pdf({ path: out, format: 'Letter', printBackground: true, scale: PDF_SCALE, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.65in', left: '0.55in', right: '0.55in' } });
  await b.close(); })();"""
subprocess.run(['node', '-e', js, os.path.abspath(hp), os.path.abspath(OUT), footer, PDF_SCALE], check=True)
print(OUT, 'held lines:', HELD['lines'], 'in', HELD['places'], 'places')
