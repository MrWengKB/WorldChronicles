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
HEAD = ['region', 'year', 'name_zh', 'name_en', 'desc_zh', 'desc_en', 'wiki_zh', 'wiki_en', 'source']
def write(path, rs):
    with open(path, 'w', newline='', encoding='utf8') as fh:
        w = csv.writer(fh, lineterminator='\n'); w.writerow(HEAD); w.writerows(rs)
# master copy (used by build_harvest.py for dedupe; not loaded by the site)
write(f'{here}/events_all.csv', rows)

# ---- the site loads one file per 500 years (per 100 years from 1500, per 50 years from 1900): data/events/<start>.csv
# Row keys follow js/app.js: before 3000 BCE 500-year bands, 3000-1001 BCE 100-year bands, then single years.
def band(y):
    if y < -3000: return (y // 500) * 500
    if y < -1000: return (y // 100) * 100
    return y
out = f'{here}/../data/events'
os.makedirs(out, exist_ok=True)
for f in glob.glob(f'{out}/*.csv'): os.remove(f)
chunks = {}
for r in rows:
    if r[1] == 0: continue
    chunks.setdefault((r[1] // 50) * 50 if r[1] >= 1900 else (r[1] // 100) * 100 if r[1] >= 1500 else (r[1] // 500) * 500, []).append(r)
for c, rs in chunks.items(): write(f'{out}/{c}.csv', rs)
# empty-row index: every row key between the first and last event that has no event in any region
keys = sorted({band(r[1]) for r in rows if r[1] != 0})
lo, hi = keys[0], keys[-1]
allk, y = [], lo
while y <= hi:
    allk.append(y)
    y = y + 500 if y < -3000 else y + 100 if y < -1000 else (1 if y == -1 else y + 1)
have = set(keys)
idx = {'min': lo, 'max': hi, 'total': sum(len(v) for v in chunks.values()),
       'chunks': {str(c): len(v) for c, v in sorted(chunks.items())},
       'empty': [k for k in allk if k not in have]}
json.dump(idx, open(f'{here}/../data/index.json', 'w'), separators=(',', ':'))
print(len(rows), 'events,', len(chunks), 'files,', len(idx['empty']), 'empty rows')
