raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys, zlib, re

def jp(s):
    return sum((1 for c in s if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' or c in '、。「」『』ー？！'))
root = sys.argv[1]
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        try:
            d = open(p, 'rb').read()
        except:
            continue
        found = 0
        for m in re.finditer(b'\\x78[\\x01\\x9c\\xda\\x5e]', d):
            i = m.start()
            try:
                o = zlib.decompressobj()
                dec = o.decompress(d[i:])
                if len(dec) < 50:
                    continue
                try:
                    t = dec.decode('cp932')
                except:
                    t = dec.decode('latin1')
                j = jp(t)
                if j > 30:
                    print(p, 'at', hex(i), 'declen', len(dec), 'jp', j)
                    print('   ', repr(t[:300]))
                    found += 1
                    if found >= 3:
                        break
            except Exception:
                pass
