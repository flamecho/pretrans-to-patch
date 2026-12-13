raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys
names = ['八神', '藤原', '支倉', '久我', '諏訪', '桜井', '小日向', 'ストライド', 'ハイネ', '陸', '尊', '奈々', 'ギャラリー']
root = sys.argv[1]
files = []
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        if os.path.getsize(p) < 100:
            continue
        files.append(p)
for p in files:
    d = open(p, 'rb').read()
    res = []
    for n in names:
        for enc, tag in (('cp932', 'sjis'), ('utf-16-le', 'u16')):
            b = n.encode(enc)
            c = d.count(b)
            if c:
                res.append(f'{n}[{tag}]={c}')
    if res:
        print(os.path.basename(p), len(d), ' '.join(res))
