import json,glob
seen=[]
for f in sorted(glob.glob('src/*.txt')):
    for line in open(f,encoding='utf8'):
        p=line.rstrip('\n').split('|')
        if len(p)<5: continue
        t=(p[5] if len(p)==6 and p[5] else p[1]).strip()
        if t and t not in seen: seen.append(t)
json.dump(seen,open('titles.json','w'),ensure_ascii=False)
print(len(seen))
