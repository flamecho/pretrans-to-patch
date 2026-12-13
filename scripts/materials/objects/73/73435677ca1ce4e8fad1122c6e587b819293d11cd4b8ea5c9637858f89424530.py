raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from capstone import *
from a64_refs import signed
import struct
im = (WORK / 'main.flat').read_bytes()
sz = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
ws = struct.unpack_from('<%dI' % (sz // 4), im)
r = []
for i, w in enumerate(ws):
    if w & 2667577344 != 2415919104:
        continue
    page = (i * 4 & ~4095) + (signed((w >> 5 & 524287) << 2 | w >> 29 & 3, 21) << 12)
    rd = w & 31
    for j in range(i + 1, min(i + 9, len(ws))):
        n = ws[j]
        if n & 989855744 == 956301312 and n >> 5 & 31 == rd:
            address = page + ((n >> 10 & 4095) << (n >> 30 & 3))
            if 3026944 <= address <= 3027968:
                r.append((j * 4, address))
        if n & 31 == rd and n & 520093696 not in (335544320, 469762048):
            break
print([(hex(a), hex(b)) for a, b in r])
dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for site, addr in r:
    print('GLOBAL', hex(addr))
    for ins in dis.disasm(im[max(0, site - 32):site + 116], max(0, site - 32)):
        print(hex(ins.address), ins.mnemonic, ins.op_str)
save(WORK / 'surface_discovery/table_global_refs.json', r)
