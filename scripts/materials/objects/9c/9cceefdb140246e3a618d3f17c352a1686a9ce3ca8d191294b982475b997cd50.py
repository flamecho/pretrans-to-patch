raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import struct, json, sys
from capstone import *
W = Path(_ptp_config.value('input_38d2033eca')).read_bytes()[192:]
F = Path(_ptp_config.value('input_071fa27997'))
F = Path(_ptp_config.value('input_07f298d35b')).read_bytes()[192:]
fw = list(struct.unpack_from('<%dI' % (505772 // 4), F))
ww = list(struct.unpack_from('<%dI' % (len(W) // 4), W))

def norm(w):
    op = w >> 26
    if op in (2, 3):
        return w & 4227858432
    if op == 0:
        return w
    return w & 4294901760
fn = [norm(x) for x in fw]
wn = [norm(x) for x in ww]
addresses = {'name_helper': 4828, 'font_init': 94028, 'font_lookup': 257128, 'page_calculation': 257748, 'font_draw': 262068, 'native_metrics': 418900, 'advance': 258892, 'default_getter': 103976, 'common_loader': 337824}
cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
results = {}
for name, addr in addresses.items():
    best = []
    for n in (32, 24, 16, 12, 8):
        pattern = wn[addr // 4:addr // 4 + n]
        matches = [i * 4 for i in range(len(fn) - n) if fn[i:i + n] == pattern]
        if len(matches) == 1:
            break
    results[name] = {'wind': hex(addr), 'fire_matches': [hex(x) for x in matches[:30]], 'length': n}
    if len(matches) == 1:
        a = matches[0]
        print(name, hex(a), n)
        print('\n'.join((f'{x.address:08x} {x.mnemonic:8} {x.op_str}' for x in cs.disasm(F[a:a + min(700, n * 4 + 200)], a))))
print(json.dumps(results, indent=2))
Path(_ptp_config.value('input_26c8b86c61')).write_text(json.dumps(results, indent=2))
