"""Child placing agencies on DCYF's contact page. Args: page, output csv.
Reading 1: every line in a section that is not a label, a phone, a link, a note in brackets or a contact person, is an agency's name.
Reading 2: the first email label after each name starts an entry, counted again after another entry's phone line. Both lists were then read by eye."""
import re, html, sys, csv, collections
t = open(sys.argv[1], encoding='utf-8').read(); m = re.search(r'(?is)<main.*?</main>', t); t = m[0] if m else t
L = [re.sub(r'\s+', ' ', l).strip() for l in html.unescape(re.sub(r'<[^>]+>', '\n', t)).replace('\xa0', ' ').split('\n')]; L = [l for l in L if l]
LABEL = re.compile(r'(?i)^(contacts?\s*:|(office |general )?e-?mail|(office |cell )?phone|website|services include|or$|\()|@|://|www\.|website:$|^\d|^\S+\.(org|com|net)$')
S = collections.OrderedDict(); cur = None
for l in L:
    h = re.match(r'^(Adoption-Only )?Child Placing Agencies Serving Region (\d)$', l)
    if h: cur = ('adoption only' if h[1] else 'foster care', h[2]); S[cur] = []
    elif cur: S[cur].append(l)
n = lambda x: re.sub(r'\s+', ' ', re.sub(r'\(.*?\)', '', x)).strip().upper(); out = []; tot = collections.Counter()
for k, v in S.items():
    one = [(i, l) for i, l in enumerate(v) if not LABEL.search(l)]; one = [l for j, (i, l) in enumerate(one) if not (j and one[j - 1][0] == i - 1)]  # a contact's name printed right under an agency's
    two = 0; seen_phone = True
    for i, l in enumerate(v):
        if re.match(r'(?i)^(office )?phone', l): seen_phone = True
        elif re.match(r'(?i)^(office )?e-?mail', l) and seen_phone:
            back = i - 1
            while back >= 0 and re.match(r'(?i)^(contacts?\s*:|\()', v[back]): back -= 1
            two += not re.match(r'(?i)^(office )?phone', v[back]); seen_phone = False
    print(k, len(one), two, 'AGREE' if len(one) == two else 'DIFFER'); out += [(x, *k) for x in one]; tot[k[0]] += len(one)
print(dict(tot), {g: len({n(x) for x, a, _ in out if a == g}) for g in tot})
w = csv.writer(open(sys.argv[2], 'w', newline='')); w.writerow(['agency_name_as_printed', 'heading', 'region']); w.writerows(out)
