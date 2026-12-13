raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import struct, re, sys
w = Path(__file__).parent
d = (w / 'EBOOT.elf').read_bytes()
for o in [1061632, 1061812, 1062400, 1062464, 2160320, 2160384, 2160544]:
    print('HEX', hex(o))
    for p in range(o, o + 128, 16):
        print(f'{p:08x}', d[p:p + 16].hex(' '), repr(d[p:p + 16]))
print('libs', d[1008232:1008732])
for low, high in [(1040384, 1062912), (2285568, len(d))]:
    print('CP932', hex(low), hex(high))
    for m in re.finditer(b'[^\\x00-\\x08\\x0b-\\x1f]{4,}', d[low:high]):
        try:
            s = m.group().decode('cp932')
        except:
            continue
        if re.search('[ぁ-ヿ一-鿿]', s):
            print(hex(low + m.start()), s[:180])
for off in [1062464, 2160384, 2160544]:
    va = off + 142622720 - 84
    print('pointers', hex(off), hex(va), [hex(m.start()) for m in re.finditer(re.escape(struct.pack('<I', va)), d)])
