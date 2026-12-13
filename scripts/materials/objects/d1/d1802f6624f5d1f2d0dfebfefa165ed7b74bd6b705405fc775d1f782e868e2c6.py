raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, collections, sys
exec(open('walk.py').read().split('if __name__')[0])
terms = collections.Counter()
for name in ['DATA_ORG.BIN', 'DATA_PK.BIN']:
    c = CDAR(f'romfs/{name}')
    for idx in range(c.count):
        try:
            d = c.data(idx)
        except Exception:
            continue
        if d[:4] == b'GT1G':
            continue
        if b'\x1e\x8b\x05$"' not in d:
            continue
        ins = walk(d)
        for k in range(1, len(ins)):
            off, op, val, txt = ins[k]
            if txt is None:
                continue
            prev = ins[k - 1]
            if prev[1] == 30 and prev[2] == 339346510:
                t = txt.rstrip(b'\x00').decode('cp932', errors='replace')
                terms[t] += 1
with open('terms.pkl', 'wb') as f:
    import pickle
    pickle.dump(terms, f)
print(f'共 {len(terms)} 个不同用語, 总 {sum(terms.values())} 次')
for t, n in terms.most_common(40):
    print(f'   {t!r} x{n}')
