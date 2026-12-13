"""Turn raw harvested timeline entries into harvest/*.tsv rows for build.py.

Inputs: raw/zh_entries.json + raw/zh_links.json (Chinese Wikipedia timelines),
        raw/en_clean.json + raw/en_links.json (English Wikipedia timelines),
        tr/*.txt translations ("i|text" for zh->en, "e<i>|text" for en->zh,
        optional "i|region|text" to set the region of a world-history entry,
        optional "e<i>|@year|text" to fix a misparsed year; negative = BCE).
"""
import json, glob, os, re, csv
here = os.path.dirname(os.path.abspath(__file__))
R = lambda p: json.load(open(f'{here}/{p}', encoding='utf8'))

# ---- translations
tr_en, tr_zh, tr_region, tr_year, tr_year_zh, tr_zhfix = {}, {}, {}, {}, {}, {}
for f in sorted(glob.glob(f'{here}/tr/*.txt')):
    for line in open(f, encoding='utf8'):
        line = line.rstrip('\n')
        if '|' not in line: continue
        p = line.split('|')
        if p[0].startswith('e'):
            if len(p) >= 3 and re.fullmatch(r'@-?\d+', p[1]):
                tr_year[int(p[0][1:])] = int(p[1][1:])
            tr_zh[int(p[0][1:])] = p[-1].strip()
        elif p[0].isdigit():
            if len(p) >= 3 and re.fullmatch(r'[a-z_]+', p[1]):
                tr_region[int(p[0])] = p[1]
            if len(p) >= 3 and re.fullmatch(r'@-?\d+', p[1]):
                tr_year_zh[int(p[0])] = int(p[1][1:])
            if len(p) >= 3 and p[1].startswith('='):
                tr_zhfix[int(p[0])] = p[1][1:].strip()
            tr_en[int(p[0])] = p[-1].strip()

def first_sents(text, n, cap, zh):
    text = re.sub(r'\s+', ' ' if not zh else '', (text or '').strip()) if zh else re.sub(r'\s+', ' ', (text or '').strip())
    text = re.sub(r'（[^（）]*）|\([^()]*\)', '', text) if zh else re.sub(r' ?\([^()]*\)', '', text)
    parts = re.split(r'(?<=[。！？])' if zh else r'(?<=[.!?])\s+(?=[A-Z])', text)
    out = ''
    for s in parts[:n]:
        if out and len(out) + len(s) > cap: break
        out += s if zh else (' ' if out else '') + s
    if len(out) > cap:
        out = out[:cap - 1] + '…'
    return out.strip()

# ---- curated rows (for dedupe)
cur = []
with open(f'{here}/events_all.csv', encoding='utf8') as fh:
    for r in csv.DictReader(fh):
        if r['source'] == 'curated': cur.append(r)
cur_zh = {}; cur_en = {}
for r in cur:
    y = int(r['year'])
    if r['wiki_zh']: cur_zh.setdefault((r['region'], r['wiki_zh']), []).append(y)
    if r['wiki_en']: cur_en.setdefault((r['region'], r['wiki_en']), []).append(y)
cur_names = {}
for r in cur:
    if len(r['name_zh']) >= 3: cur_names.setdefault(r['region'], []).append((int(r['year']), r['name_zh'].rstrip('。')))
def band(y): return y // 500 * 500 if y < -3000 else (y // 100 * 100 if y < -1000 else y)
def name_dup(region, y, text):
    return any(n in text and (abs(y - cy) <= 1 or band(y) == band(cy)) for cy, n in cur_names.get(region, []))
near = lambda d, k, y: any(abs(y - x) <= 1 for x in d.get(k, []))

# ---- region classifier for world-history entries
KW = {
 'china': 'China|Chinese|清廷|清政府|清军|中华民国|民国|Qing|Ming dynasty|Tang dynasty|Song dynasty|Han dynasty|Mongol Yuan|Beijing|Taiwan|Hong Kong|中国|清朝|明朝|唐朝|宋朝|汉朝|元朝|北京|台湾|香港',
 'japan': 'Japan|Japanese|Tokyo|Edo|Kyoto|日本|江户|东京|京都',
 'south_asia': 'India|Indian|Pakistan|Bangladesh|Sri Lanka|Nepal|Mughal|Delhi|Bengal|印度|巴基斯坦|孟加拉|斯里兰卡|尼泊尔|莫卧儿',
 'southeast_asia': 'Vietnam|Thailand|Siam|Burma|Myanmar|Cambodia|Khmer|Laos|Malaysia|Malacca|Indonesia|Java|Philippines|Singapore|越南|泰国|暹罗|缅甸|柬埔寨|老挝|马来|印尼|印度尼西亚|爪哇|菲律宾|新加坡',
 'central_asia': 'Mongolia|Kazakh|Uzbek|Turkmen|Kyrgyz|Tajik|Afghanistan|Samarkand|Timur|蒙古|哈萨克|乌兹别克|土库曼|吉尔吉斯|塔吉克|阿富汗|撒马尔罕|帖木儿',
 'west_asia': 'Ottoman|Persia|Iran|Iraq|Syria|Israel|Palestin|Jerusalem|Arab|Caliphate|Turkey|Anatolia|Lebanon|Jordan|Saudi|Yemen|Babylon|Assyria|Mesopotamia|Baghdad|奥斯曼|波斯|伊朗|伊拉克|叙利亚|以色列|巴勒斯坦|耶路撒冷|阿拉伯|哈里发|土耳其|黎巴嫩|约旦|沙特|也门|巴比伦|亚述|美索不达米亚|巴格达',
 'africa': 'Africa|Egypt|Ethiopia|Nigeria|Congo|Kenya|Morocco|Algeria|Tunisia|Carthage|Sudan|Ghana|Mali|Zulu|Libya|非洲|埃及|埃塞俄比亚|尼日利亚|刚果|肯尼亚|摩洛哥|阿尔及利亚|突尼斯|迦太基|苏丹|加纳|马里|利比亚|南非',
 'north_america': 'United States|American|Canada|Washington|New York|美国|加拿大|华盛顿|纽约',
 'latin_america': 'Mexico|Brazil|Argentina|Peru|Chile|Colombia|Cuba|Haiti|Venezuela|Aztec|Inca|Maya|Bolivia|墨西哥|巴西|阿根廷|秘鲁|智利|哥伦比亚|古巴|海地|委内瑞拉|阿兹特克|印加|玛雅|玻利维亚',
 'oceania': 'Australia|New Zealand|Fiji|Tonga|Samoa|Hawaii|Papua|澳大利亚|澳洲|新西兰|斐济|汤加|萨摩亚|夏威夷',
 'europe': 'Europe|England|English|Britain|British|France|French|Germany|German|Italy|Italian|Spain|Spanish|Portugal|Russia|Russian|Poland|Austria|Habsburg|Holy Roman|Netherlands|Dutch|Sweden|Denmark|Norway|Greece|Greek|Rome|Roman|Byzantine|Pope|Papal|Hungary|Bohemia|Prussia|Soviet|Ireland|Scotland|欧洲|英格兰|英国|法国|法兰西|德国|德意志|意大利|西班牙|葡萄牙|俄罗斯|俄国|波兰|奥地利|哈布斯堡|神圣罗马|荷兰|瑞典|丹麦|挪威|希腊|罗马|拜占庭|教宗|教皇|匈牙利|波希米亚|普鲁士|苏联|爱尔兰|苏格兰',
}
KWR = {k: re.compile(v) for k, v in KW.items()}
def classify(*texts):
    best, score = None, 0
    for i, t in enumerate(texts):
        if not t: continue
        w = 3 if i == 0 else 1
        for k, rx in KWR.items():
            n = len(rx.findall(t)) * w
            if n > score: best, score = k, n
        if best and i == 0: return best
    return best

def clean_zh(t):
    t = re.sub(r'（(?:英语|英語|拉丁语|拉丁語|法语|法語|德语|德語|希腊语|希臘語|意大利语|西班牙语|葡萄牙语|俄语|阿拉伯语|波斯语|土耳其语|日语|日語|荷兰语)[：:][^（）]*）', '', t)
    t = re.sub(r'\[\d+\]|\[注 ?\d+\]', '', t)
    return t.strip()

PLACE_EN = re.compile(r'^[^.]{0,200}?\b(is|was) (a|an|the)( \w+){0,4} (country|city|town|village|state|province|region|island|archipelago|river|lake|mountain|district|municipality|county|capital|port|peninsula|sea|ocean|continent|nation|territory|prefecture|commune|suburb|neighbourhood|neighborhood)\b')
PLACE_ZH = re.compile(r'^[^。]{0,80}?(是[^。]{0,30}(国家|城市|首都|首府|省份|行政区|岛屿|群岛|河流|湖泊|山脉|地区|半岛|大洲|海域|港口|县|市|省|州|邦|区)[，。、]|位于[^。]{0,40}(国家|城市|岛))')
BROAD_EN = re.compile(r'^[^.]{0,200}?\b(is|was|were|are) (a|an|the) (?:(?!of\b|in\b|for\b|and\b)[\w-]+ ){0,3}(civili[sz]ation|empire|kingdom|dynasty|period|era|culture|republic|polity|caliphate|sultanate|khanate|confederation|confederacy|people|ethnic group|state|region|monarchy|principality|duchy|realm)\b')
BROAD_ZH = re.compile(r'^[^。]{0,60}?是[^。，、]{0,16}(文明|帝国|王国|王朝|朝代|时期|时代|文化|共和国|政权|哈里发国|苏丹国|汗国|民族|国家|地区|公国)[，。）]')
POLITY_EVT_ZH = re.compile(r'兴盛|出现|形成|称帝|国号|史称|即位|建立|建国|灭亡|成立|统一|分裂|灭|亡|开始|结束|时期|时代|兴起|衰落|独立|崩溃|瓦解|改国号|定都|迁都')
POLITY_EVT_EN = re.compile(r'\b(flourish\w*|emerge\w*|develop\w*|arriv\w*|migrat\w*|found|founds|foundation|founded|establish\w*|fall|falls|fell|collapse\w*|ends?|ended|begins?|beginning|began|starts?|started|rises?|rose|declines?|unif\w+|splits?|independen\w+|dynasty|era|period|culture|civili[sz]ation)\b', re.I)
ROLE_ZH = re.compile(r'^[一-鿿·]{1,8}?(数学家|哲学家|思想家|科学家|历史学家|史学家|剧作家|诗人|作家|画家|艺术家|雕刻家|学者|医生|医学家|天文学家|僧人|高僧|政治家|将领|将军|统治者|国王|皇帝|女王|王子|公主|苏丹|哈里发|商人|探险家|传教士|音乐家|作曲家|建筑师|发明家|教育家|军事家|旅行家)')
def broad_off_topic(text, ex, zx, zh, title='', anchor=''):
    # the first link points at a whole polity/civilisation/era while the event is about something more specific
    if not ((ex and BROAD_EN.search(ex[:300])) or (zx and BROAD_ZH.search(zx[:120]))): return False
    core = re.sub(r'[（(][^）)]*[）)]', '', text).lstrip('－— ')
    t0 = re.sub(r'\s*[（(].*', '', title)
    if re.search(r'(之战|之戰|战役|戰役|之乱|之亂|事件|条约|條約|运动|運動|会议|會議|起义|起義|革命|战争|戰爭|政变|政變)$', t0): return False
    if re.search(r'\b(War|Battle|Revolt|Rebellion|Treaty|Massacre|Uprising|Revolution|Crisis|Incident|Siege|Conquest|Invasion|Movement)s?\b', t0): return False
    if not zh and t0 and t0.lower() in core.lower(): return False
    if zh:
        if ROLE_ZH.match(core): return True          # "古希腊数学家毕达哥拉斯…" – the polity only qualifies the subject
        starts = core[:1] and core[:1] in (title[:1], anchor[:1])
        return len(core) > 14 and not starts and not POLITY_EVT_ZH.search(core)
    tw = re.sub(r'\s*\(.*', '', title).split()
    starts = bool(tw) and tw[0].lower() in [w.lower() for w in core.split()[:3]]
    return len(core) > 45 and not starts and not POLITY_EVT_EN.search(core)

def is_place(ex, zx):
    return bool((ex and PLACE_EN.search(ex)) or (zx and PLACE_ZH.search(zx)))

# Dynasty-table rows that only list an emperor's name -> accession events
EMP = {}
for ln in open('emperors.tsv', encoding='utf-8'):
    if ln.startswith('#') or not ln.strip(): continue
    y0, title, zh, en = ln.rstrip('\n').split('\t')
    ny = None
    if zh.startswith('@'): ny, zh = zh[1:].split('|', 1)
    EMP[(int(y0), title)] = (int(ny) if ny else None, zh, en)
EMP_RE = re.compile(r'^(?:[\d ]*)(?:[\u4e00-\u9fff]{2,4} )?([\u4e00-\u9fff·]{1,8}?(?:帝|宗|祖|王|主|汗|后|皇))\s*(?:[(（][^)）]*[)）])?\s*$')

# Non-event entries: image/map captions, and fragments that only make sense after the previous sentence
CAPTION = re.compile(r'^的(?!黎波里)|插图$|木版画|[（(][^）)]*绘[，,][^）)]*[）)]|(疆域|形势|的十字军国家)$')
FRAGMENT = re.compile(r'^(之后|之间|他|她|这将是|此举|此为|此次|此时|该|但|”|在承认上述条件后|与毛泽东|和约签订|与会的代表们|在此次战役中|美国在中东的盟国|中东多国警告)')
def junk_zh(t):
    if CAPTION.search(t) or FRAGMENT.search(t): return True
    if not t or (t.endswith('…') and len(t) < 22): return True
    return False
def tidy_zh(t):
    t = re.sub(r'\d\. \S+(?: \d\. \S+)*$', '', t)   # trailing map legend "1. 圣墓教堂 2. ..."
    t = re.sub(r'^[，、；。]+|^[－—-]\s*', '', t)
    if '◎' in t:   # Japanese Sengoku table: "◎event(3.18) ◎event(5.11)"
        t = re.sub(r'\((?:闰)?\d{1,2}(?:\.\d{1,2})?\)|\(\d{1,2}月\)', '', t)
        t = '；'.join(p.strip() for p in t.split('◎') if p.strip())
    t = re.sub(r'^[（(][^）)]{0,30}年[^）)]{0,20}[）)][：:]\s*', '', t)   # leading era label "（清康熙32年）："
    t = re.sub(r'^(?:至|起，?)?\d{1,2}(?:月\d{1,2})?日(?:至\d{1,2}日)?[，,：:、]\s*|^\d{1,2}时[，,]\s*', '', t)   # leading "至28日，" / "24时，" clause dates
    return t.strip()
junk_count = 0
broad_count = 0
BROAD_LOG = []
need_en = []

rows = []
# ---- zh timelines
E = R('raw/zh_entries.json'); L = R('raw/zh_links.json')
seen = set()
skipped = {'world_unclassified': 0, 'dup': 0}
for e in E:
    o = L.get(e['z']) if e.get('z') else None
    ok = o and o.get('c') and not o.get('dis') and not is_place(o.get('ex', ''), o.get('zx', ''))
    if ok and broad_off_topic(e['t'], o.get('ex', ''), o.get('zx', ''), True, o['c'], e.get('z') or ''):
        ok = False; broad_count += 1; BROAD_LOG.append(e['t'][:60] + ' -> ' + o['c'])
    wzh = o['c'] if ok else ''
    wen = (o.get('en') or '') if ok and not o.get('endis') else ''
    region = e['r']
    if region == 'world':
        region = tr_region.get(e['i']) or classify(e['t'], (o or {}).get('zd', ''), (o or {}).get('ed', ''), (o or {}).get('ex', '')[:300])
        if not region:
            skipped['world_unclassified'] += 1; continue
    y = tr_year_zh.get(e['i'], e['y'])
    k = (region, y, e['t'])
    if k in seen or (wzh and near(cur_zh, (region, wzh), y)) or name_dup(region, y, e['t']):
        skipped['dup'] += 1; continue
    seen.add(k)
    dz = first_sents(o.get('zx', ''), 2, 110, True) if ok else ''
    de = first_sents(o.get('ex', ''), 2, 260, False) if ok and wen else ''
    if tr_en.get(e['i']) == '-': continue
    nz, ne = tidy_zh(clean_zh(e['t'])), tr_en.get(e['i'], '')
    nz = tr_zhfix.get(e['i'], nz)
    if junk_zh(nz):
        junk_count += 1; continue
    m = EMP_RE.match(nz) if region == 'china' else None
    if m and (y, m.group(1).lstrip('元')) in EMP:
        ny, nz, ne = EMP[(y, m.group(1).lstrip('元'))]
        if ny: y = ny
    rows.append([region, y, nz, ne, dz, de, wzh, wen, 'zh:' + e['src']])
    if not ne: need_en.append((e['i'], e['r'], y, nz, wzh or ''))

# ---- en timelines
EN = R('raw/en_clean.json'); LE = R('raw/en_links.json') if os.path.exists(f'{here}/raw/en_links.json') else {}
have_en = {}
for r in rows:
    if r[7]: have_en.setdefault((r[0], r[7]), []).append(r[1])
MONTHS = r'(January|February|March|April|May|June|July|August|September|October|November|December)'
for e in EN:
    if re.match(r'\d{1,2} .*(century|millennium|BCE)', e['t']) and len(e['t']) < 40: continue
    if re.fullmatch(r'\d{1,2} ' + MONTHS + r'.{0,6}|' + MONTHS + r' \d{1,2}.{0,6}', e['t']): continue
    if re.match(r'(\d{1,2} ' + MONTHS + r'|' + MONTHS + r' \d{1,2})\b', e['t']): continue
    e = dict(e); e['t'] = re.sub(r'^\d{2,4}: ?', '', e['t']); e['t'] = re.sub(r'\.?\s*\[[^\]]*\]', '', e['t']).strip()
    o = LE.get(e['p']) if e.get('p') else None
    # trust an explicit year in the text or link title when it is close to the parsed one
    for src_t in (e['t'], e.get('p') or ''):
        m = re.match(r'^(\d{4}) ', src_t) or re.search(r'\((\d{4})\)', src_t)
        if m and 0 < abs(int(m.group(1)) - e['y']) <= 10 and e['y'] > 0:
            e['y'] = int(m.group(1)); break
    ok = o and o.get('c') and not o.get('dis') and not is_place(o.get('ex', ''), ((o.get('zx') or {}).get('zx', '')))
    if ok and broad_off_topic(e['t'], o.get('ex', ''), (o.get('zx') or {}).get('zx', ''), False, o['c']):
        ok = False; broad_count += 1; BROAD_LOG.append(e['t'][:60] + ' -> ' + o['c'])
    wen = o['c'] if ok else ''
    z = (o.get('zh') or '') if ok else ''
    zo = (o.get('zx') or {}) if ok else {}
    wzh = (zo.get('c') or '') if z and zo else (z if z else '')
    if e['i'] in tr_year: e['y'] = tr_year[e['i']]
    region, y = e['r'], e['y']
    if wen and (near(cur_en, (region, wen), y) or near(have_en, (region, wen), y)):
        skipped['dup'] += 1; continue
    de = first_sents(o.get('ex', ''), 2, 260, False) if ok else ''
    dz = first_sents(zo.get('zx', ''), 2, 110, True) if wzh else ''
    if tr_zh.get(e['i']) == '-': continue
    rows.append([region, y, tr_zh.get(e['i'], ''), e['t'], dz, de, wzh, wen, 'en:' + e['src']])

os.makedirs(f'{here}/harvest', exist_ok=True)
with open(f'{here}/harvest/harvest.tsv', 'w', encoding='utf8') as fh:
    for r in rows:
        fh.write('\t'.join(str(x).replace('\t', ' ').replace('\n', ' ') for x in r) + '\n')
print('off-topic broad links removed', broad_count); open('/tmp/broad.txt','w').write('\n'.join(BROAD_LOG))
print('junk zh rows dropped', junk_count); print(len(rows), 'harvested rows', skipped, 'zh->en translated', sum(1 for r in rows if r[3] and r[8].startswith('zh')),
      'en->zh translated', sum(1 for r in rows if r[2] and r[8].startswith('en')))

import os
if os.environ.get('NEED_EN'):
    with open(os.environ['NEED_EN'], 'w', encoding='utf-8') as fh:
        for i, r, y, t, w in need_en: fh.write(f'{i}|{r}|{y}|{t}|{w}\n')
