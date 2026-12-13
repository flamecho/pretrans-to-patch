"""试探 romfs 起点：打印 IVFC 各级 offset 与各候选起点的 romfs 头。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import switch_nca as S
import xci_romfs as B
path = sys.argv[1]
keys = S.load_keys(B.KEYSET)
_p, ents = B.open_xci(path)
name, (off, size) = max(((n, v) for n, v in ents.items() if n.endswith('.nca')), key=lambda x: x[1][1])
n = B.Nca(path, off, size, keys)
print('nca', name, 'romfs(lv5 base)=0x%x' % n.romfs)
lv = [struct.unpack_from('<QQII', n.hdr, 1560 + 24 * i) for i in range(6)]
for i, (o, s, bl, _r) in enumerate(lv):
    print('  lv%d off=0x%-10x size=0x%-12x blocklog2=%d' % (i, o, s, bl))
for cand in [0] + [x[0] for x in lv]:
    n2 = n
    n2.romfs = n.sec_off + cand
    try:
        d = n2.read(0, 80)
    except Exception as e:
        print('%-10x ERR %r' % (cand, e))
        continue
    v = struct.unpack('<10Q', d)
    print('base 0x%-10x head=%s v0=0x%x dm=0x%x/0x%x fm=0x%x/0x%x' % (cand, d[:8].hex(), v[0], v[3], v[4], v[7], v[8]))
