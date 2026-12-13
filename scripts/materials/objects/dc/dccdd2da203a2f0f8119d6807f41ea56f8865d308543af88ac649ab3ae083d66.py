raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import struct, json
from capstone import *
f = Path(_ptp_config.value('input_1252c842a6')).read_bytes()[192:]
cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)

def dump(start, end):
    print('\nSPAN', hex(start), hex(end))
    print('\n'.join((f'{i.address:08x} {i.bytes.hex()} {i.mnemonic:8} {i.op_str}' for i in cs.disasm(f[start:end], start))))
for a in range(0, 505772, 4):
    w = struct.unpack_from('<I', f, a)[0]
    if w >> 26 == 15 and w & 65535 in (168, 169, 170, 171, 173, 176, 177, 190, 191):
        dump(max(0, a - 32), min(a + 48, 505772))
for s, e in ((203844, 204640), (413428, 413952)):
    dump(s, e)
print('mapbytes', hex(513472 - 509616), 'count', struct.unpack_from('<I', f, 513472)[0], f[513472:513488].hex())
