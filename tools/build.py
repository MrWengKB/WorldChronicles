"""Build data/events.csv from curated sources (src/*.txt + vr.tsv) and harvested data (harvest/*.tsv)."""
import csv, glob, json, os
here = os.path.dirname(os.path.abspath(__file__))
titles = json.load(open(f'{here}/titles.json'))
vr = [l.rstrip('\n').split('\t') for l in open(f'{here}/vr.tsv', encoding='utf8')]
assert len(vr) == len(titles)
OVERRIDE = {'Kansei Reforms': ('Matsudaira Sadanobu', '松平定信')}
link = {}
for t, (canon, zh) in zip(titles, vr):
    link[t] = (canon or t, zh)
link.update(OVERRIDE)
rows = []
for f in sorted(glob.glob(f'{here}/src/*.txt')):
    region = os.path.basename(f)[:-4]
    for line in open(f, encoding='utf8'):
        p = line.rstrip('\n').split('|')
        if len(p) < 5: continue
        year, name_en, name_zh, desc_en, desc_zh = p[:5]
        t = (p[5] if len(p) == 6 and p[5] else name_en).strip()
        en, zh = link[t]
        rows.append([region, int(year), name_zh, name_en, desc_zh, desc_en, zh, en, 'curated'])
# harvested events (tab-separated: region year name_zh name_en desc_zh desc_en wiki_zh wiki_en source)
for f in sorted(glob.glob(f'{here}/harvest/*.tsv')):
    for line in open(f, encoding='utf8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 9 or not p[1].lstrip('-').isdigit(): continue
        rows.append([p[0], int(p[1])] + p[2:9])
rows.sort(key=lambda r: (r[1], r[0]))
os.makedirs(f'{here}/../data', exist_ok=True)
with open(f'{here}/../data/events.csv', 'w', newline='', encoding='utf8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['region', 'year', 'name_zh', 'name_en', 'desc_zh', 'desc_en', 'wiki_zh', 'wiki_en', 'source'])
    w.writerows(rows)
print(len(rows), 'events')
