"""Clean the English-timeline harvest: fix day-number misparses, pick a primary link, write en_clean.json."""
import json, re, os
here = os.path.dirname(os.path.abspath(__file__))
HE = json.load(open(f'{here}/raw/en_harvest.json'))
PAGES = {
 'south_asia': ['Indian', 'Pakistani', 'Bangladeshi', 'Nepalese', 'Sri Lankan'],
 'latin_america': ['Argentine', 'Brazilian', 'Chilean', 'Colombian', 'Cuban', 'Haitian', 'Mexican', 'Paraguayan', 'Peruvian'],
 'oceania': ['Australian', 'Fijian', 'Tongan'],
 'central_asia': ['Afghan', 'Mongolian', 'Tajikistani'],
 'southeast_asia': ['Burmese', 'Cambodian', 'Indonesian', 'Malaysian', 'Singaporean', 'Vietnamese'],
 'africa': ['Ghanaian', 'Nigerian', 'Rwandan', 'Sudanese', 'Tanzanian'],
 'west_asia': ['Armenian', 'Iranian', 'Israeli', 'Lebanese', 'Syrian', 'Yemeni'],
 'north_america': ['pre–United States', 'North American pre'],
}
STRONG = re.compile(r'\b(Battle|War|Treaty|Dynasty|dynasty|Empire|Revolution|Act|Kingdom|Rebellion|Revolt|Massacre|election|Election|Independence|Constitution|Coup|coup|Siege|Uprising|Agreement|Accord|Conference|Declaration|Partition|Mutiny|Movement|Incident|Crisis|Invasion|invasion|Conquest|conquest|Republic|Sultanate|Earthquake|earthquake|Cyclone|tsunami|Olympics|Games|Bombing|bombing|attack|Assassination|assassination|culture|Civilisation|Civilization|Company|Federation)\b')
out = []
for region, names in PAGES.items():
    for n in names:
        page = next(p for p in HE if p.startswith(f'Timeline of {n}'))
        prev = None
        for e in HE[page]:
            y = e['y']
            if 0 < y <= 31 and prev and prev > 100:
                y = prev
            prev = y
            if y > 2026 or y < -12000 or y == 0:
                continue
            t = re.sub(r'\[\d+\]|\[citation needed\]', '', e['t']).strip()
            t = re.sub(r'\s+', ' ', t)
            # first sentence, capped
            m = re.match(r'(.{20,}?[.;!?])(\s+[A-Z“"]|$)', t)
            s = m.group(1) if m else t
            if len(s) > 220:
                s = s[:217].rsplit(' ', 1)[0] + '…'
            s = s.rstrip('.;')
            if len(s) < 8:
                continue
            links = [l for l in e['l'] if l and not re.match(r'^\d', l)]
            prim = next((l for l in links if STRONG.search(l)), links[0] if links else None)
            out.append({'r': region, 'y': y, 't': s, 'p': prim, 'src': page})
# sign fix: a positive year sandwiched between BCE years in the same page is BCE
k = 1
while k < len(out) - 1:
    if out[k]['y'] > 0 and out[k - 1]['y'] < 0:
        j = k
        while j < len(out) and out[j]['y'] > 0 and out[j]['src'] == out[k]['src'] and j - k < 4: j += 1
        if j < len(out) and j - k <= 3 and out[j]['y'] < 0 and out[j]['src'] == out[k - 1]['src'] == out[k]['src']:
            for m in range(k, j): out[m]['y'] = -out[m]['y']
        k = j if j > k else k + 1
    else:
        k += 1
# dedupe same region/year/text
seen = set(); res = []
for e in out:
    k = (e['r'], e['y'], e['t'].lower())
    if k in seen: continue
    seen.add(k); res.append(e)
for i, e in enumerate(res): e['i'] = i
json.dump(res, open(f'{here}/raw/en_clean.json', 'w'), ensure_ascii=False)
links = sorted({e['p'] for e in res if e['p']})
json.dump(links, open(f'{here}/raw/en_links_todo.json', 'w'), ensure_ascii=False)
print(len(res), 'entries', len(links), 'links', sum(1 for e in res if not e['p']), 'without link')
