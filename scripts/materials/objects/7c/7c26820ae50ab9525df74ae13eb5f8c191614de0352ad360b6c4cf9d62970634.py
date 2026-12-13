"""搜索 13 个锚点 desc 条目的 u32 哈希是否聚集。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
ANCH = [305, 464, 37, 181, 92, 153, 157, 169, 33, 502, 274, 221, 137]
hmap = {hashes[e]: e for e in ANCH}
pats = {struct.pack('<I', h): e for h, e in hmap.items()}
for i in range(c.count):
    o, ds, s = c.entries[i]
    if ds > 4000000:
        continue
    try:
        dd = c.data(i)
    except Exception:
        continue
    pos = []
    for p, e in pats.items():
        st = 0
        while True:
            j = dd.find(p, st)
            if j < 0:
                break
            pos.append((j, e))
            st = j + 1
    if len(set((e for _, e in pos))) >= 6:
        pos.sort()
        print(f'entry {i}: matches={len(pos)} distinct={len(set((e for _, e in pos)))}')
        print('   ', [(hex(o), e) for o, e in pos][:20])
print('done')
