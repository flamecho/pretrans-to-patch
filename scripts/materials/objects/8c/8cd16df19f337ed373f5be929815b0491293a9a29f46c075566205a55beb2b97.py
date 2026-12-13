raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, struct, re, json, collections
sys.path.insert(0, _ptp_config.value('input_e05262da04'))
sys.path.insert(0, _ptp_config.value('input_c235a645e1'))
from capstone import *
from PIL import Image
import fontTools
w = Path(__file__).parent
d = (w / 'EBOOT.elf').read_bytes()
o = 1062464
end, nr, entries, pixels = struct.unpack_from('<4I', d, o + 16)
f = d[o:o + end]
(w / 'font_original.uf').write_bytes(f)
print('font', len(f), 'header', f[:32].hex(), 'ranges', struct.unpack_from('<H', f, 2)[0], 'glyphs', struct.unpack_from('<I', f, 4)[0])
for i in [0, 1, 2, 95, 94, 100, 300, 3593]:
    g = struct.unpack_from('<BBHI', f, entries + i * 8)
    print('glyph', i, g, 'hex', f[pixels + g[3]:pixels + g[3] + min(g[2], 60)].hex())
print('footer gap', d[o + end:o + end + 160].hex(' '))
cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 + CS_MODE_LITTLE_ENDIAN)
cs.skipdata = True
ins = list(cs.disasm(d[84:1006300], 142622720))
print('ins', len(ins))
for k, i in enumerate(ins):
    if '0x75ec' in i.op_str:
        print('REFERENCE', hex(i.address))
        for j in ins[max(0, k - 7):k + 10]:
            print(hex(j.address), j.mnemonic, j.op_str)
out = '\n'.join((f'{i.address:08x}: {i.mnemonic:9} {i.op_str}' for i in ins))
(w / 'EBOOT.mips.txt').write_text(out, encoding='utf8')
print('imports PIL', Image.__version__, 'fontTools', fontTools.__version__)
