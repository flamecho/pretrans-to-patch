raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
c = CDAR('romfs/DATA_ORG.BIN')
descs = []
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    if len(dd) > 4000 or len(dd) < 20:
        continue
    if not dd.endswith(TAIL):
        continue
    ins = walk_safe(dd)
    texts = [x[3].rstrip(b'\x00').decode('cp932', errors='replace') for x in ins if x[3] is not None]
    if len(texts) == 1:
        descs.append(i)
ent_of = {e: n for n, e in enumerate(descs)}

def slot(e):
    return ent_of.get(e, -1)
KNOWN = [(1, 305, 'ダリウス'), (2, 464, 'コハク'), (17, 37, '怨霊'), (22, 181, '龍脈'), (48, 92, '白龍'), (210, 153, '名所焼き'), (224, 157, '妙齢'), (268, 169, '試用期間'), (277, 33, '黄泉比良坂'), (279, 502, '参謀総長'), (282, 274, 'アイスクリン'), (381, 221, '及第点'), (386, 137, '朔')]
print('pairs: id, eIdx, slot, termRecOff, descFileOff')
info = []
for tid, e, nm in KNOWN:
    toff = 102336 + (tid - 1) * 64
    doff = c.entries[e][0] if e < c.count else -1
    s = slot(e)
    info.append((tid, e, s, toff, doff))
    print(f'  {nm:10s} id={tid:4d} e={e:4d} slot={s:4d} toff={hex(toff)} doff={(hex(doff) if doff >= 0 else -1)}')

def enc_variants(vals):
    """vals = 行内数值元组, 尝试多种编码"""
    out = []
    if len(vals) == 2:
        a, b = vals
        out.append(('2x u16LE', struct.pack('<HH', a, b)))
        out.append(('2x u16BE', struct.pack('>HH', a, b)))
        out.append(('2x u32LE', struct.pack('<II', a, b)))
        out.append(('2x u32BE', struct.pack('>II', a, b)))
        if a < 256 and b < 256:
            out.append(('2x u8', bytes([a, b])))
    return out
chunks = []
for (i1, e1, s1, t1, d1), (i2, e2, s2, t2, d2) in zip(info, info[1:]):
    for fmt, row1 in enc_variants((i1, e1)):
        pass
    for key1, vals1 in [('id,e', (i1, e1)), ('e,id', (e1, i1)), ('id,slot', (i1, s1)), ('slot,id', (s1, i1)), ('toff,doff', (t1, d1)), ('doff,toff', (d1, t1))]:
        for key2, vals2 in [('id,e', (i2, e2)), ('e,id', (e2, i2)), ('id,slot', (i2, s2)), ('slot,id', (s2, i2)), ('toff,doff', (t2, d2)), ('doff,toff', (d2, t2))]:
            if key1 != key2:
                continue
            if 'off' in key1 and (vals1[0] < 0 or vals2[0] < 0):
                continue
            for f1, b1 in enc_variants(vals1):
                for f2, b2 in enc_variants(vals2):
                    if f1 != f2:
                        continue
                    chunks.append((f'{key1}/{f1}', b1 + b2))
print(f'\nchunk 数: {len(chunks)}')
for name in ['romfs/DATA_ORG.BIN', 'upd_romfs/DATA_PK.BIN']:
    cc = CDAR(name)
    print(f'==== {name}')
    for i in range(cc.count):
        try:
            d = cc.data(i)
        except Exception:
            continue
        if len(d) < 8 or len(d) > 3000000:
            continue
        if d[:4] == b'GT1G':
            continue
        for label, pat in chunks:
            k = d.find(pat)
            if k >= 0:
                print(f'   HIT e{i} [{label}] @{hex(k)}: {d[max(0, k - 8):k + len(pat) + 8].hex()}')
