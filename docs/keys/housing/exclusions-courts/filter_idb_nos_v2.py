"""Cut the rows of one or more nature-of-suit codes out of the FJC Integrated Database civil file, unchanged.
Usage: python3 -I filter_idb_nos_v2.py <cv88on_0.zip> <member> <out_tsv> <meta_json> <code> [<code> ...]
Every line is first split on tabs. A line that does not give the header's column count is split again honouring
double quotes (the file quotes a few names that hold a tab); its NOS column is read from that split. Matching lines
are written byte for byte as read (Latin-1 in, UTF-8 out), with the header first."""
import sys, zipfile, io, json, csv, collections
zpath, member, out, meta, *codes = sys.argv[1:]
codes = set(codes)
n = kept = quoted_seen = quoted_kept = 0
with zipfile.ZipFile(zpath) as z, z.open(member) as fh, open(out, 'w', encoding='utf-8', newline='') as fo:
    txt = io.TextIOWrapper(fh, encoding='latin-1', newline='')
    header = txt.readline(); fo.write(header)
    cols = header.rstrip('\r\n').split('\t'); W = len(cols); i_nos = cols.index('NOS')
    for line in txt:
        n += 1
        p = line.rstrip('\r\n').split('\t')
        q = False
        if len(p) != W:
            p = next(csv.reader([line.rstrip('\r\n')], delimiter='\t', quotechar='"')); quoted_seen += 1; q = True
            if len(p) != W:
                raise SystemExit(f'line {n + 1}: {len(p)} columns after quote-aware split')
        if p[i_nos].strip() in codes:
            fo.write(line); kept += 1; quoted_kept += q
json.dump({'source_member': member, 'rows_read': n, 'rows_needing_quote_aware_split': quoted_seen, 'kept': kept,
           'kept_needing_quote_aware_split': quoted_kept, 'codes': sorted(codes)}, open(meta, 'w'), indent=1, sort_keys=True)
print(n, quoted_seen, kept, quoted_kept)
