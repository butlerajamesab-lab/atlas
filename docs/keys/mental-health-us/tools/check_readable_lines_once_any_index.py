# Check that every sealed report line (01-04) is printed in the readable HTML, and how often.
# Usage: python3 -I check_once.py <bundle> <view.html>
import html, re, sys, collections
B, H = sys.argv[1], sys.argv[2]
doc = open(H, encoding='utf-8').read()
doc = re.sub(r'<style>.*?</style>', '', doc, flags=re.S)
txt = html.unescape(re.sub(r'<[^>]+>', '', doc)).replace('"', '').replace('\u201c', '').replace('\u201d', '')
txt = re.sub(r'\s+', ' ', txt)
lines = []
for r in ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']:
    L = open(f'{B}/report/{r}', encoding='utf-8').read().split('\n')
    di = next((i for i, l in enumerate(L) if l in ('## 5. Document index', '## Document index')), None)
    for i, l in enumerate(L):
        if di is not None and i > di and not l.startswith('## ') and not any(L[j].startswith('## ') for j in range(di + 1, i)):
            continue
        s = l.rstrip()
        if not s or re.fullmatch(r'\|[\s\-|]+\|', s):
            continue
        if s.startswith('|'):
            s = ''.join(c.strip() for c in s.strip('|').split('|'))
        else:
            s = re.sub(r'^(#+ |- )', '', s)
            if s.startswith('_') and s.endswith('_'):
                s = s[1:-1]
        s = re.sub(r'\s+', ' ', s.replace('"', '')).strip()
        lines.append((r, i + 1, s))
exp = collections.Counter(s for _, _, s in lines)
missing = [(r, n, s) for r, n, s in lines if txt.count(s) == 0]
more = sorted({(s, txt.count(s), exp[s]) for _, _, s in lines if txt.count(s) > exp[s]}, key=lambda x: -x[1])
# A line sealed more than once must also print at least that often (Codex review on atlas PR 169).
fewer = sorted({(s, txt.count(s), exp[s]) for _, _, s in lines if 0 < txt.count(s) < exp[s]}, key=lambda x: x[1] - x[2])
print('sealed lines checked', len(lines), 'missing', len(missing), 'printed less often than sealed', len(fewer), 'printed more often than sealed', len(more))
for m in missing[:15]: print('MISSING', m[0], m[1], m[2][:160])
for m in fewer[:15]: print('FEWER', m[1], 'vs', m[2], m[0][:160])
for m in more[:15]: print('MORE', m[1], 'vs', m[2], m[0][:160])
