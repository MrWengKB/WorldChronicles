import sys,json
# print unique en titles for files given
seen=[]
for f in sys.argv[1:]:
    for line in open(f,encoding='utf8'):
        line=line.rstrip('\n')
        if not line.strip(): continue
        p=line.split('|')
        assert len(p) in (5,6), (f,line)
        t=(p[5] if len(p)==6 and p[5] else p[1]).strip()
        if t.startswith('zh:') or t=='-': continue
        if t not in seen: seen.append(t)
print(json.dumps(seen,ensure_ascii=False,separators=(',',':')))
