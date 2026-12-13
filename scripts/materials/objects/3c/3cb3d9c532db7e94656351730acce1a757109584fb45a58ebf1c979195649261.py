raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import struct
from collections import Counter
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from bws_ffu_font import read_uf
root = Path(__file__).resolve().parents[1]
for name in ('bws', 'ghp'):
    w = root / (_ptp_config.value('input_599cd0f656') + name)
    p = w / 'fonts' / ('msgfont.ffu' if name == 'bws' else 'advfont.ffu')
    b = p.read_bytes()
    f = read_uf(b)
    print(name, 'HEADER', b[:40].hex(), 'LITERAL', repr(b[:16]), 'FOOTER', f.footer)
    print('GLYPHS', f.glyphs[0][:2], Counter((h for width, h, px in f.glyphs)))
    native = (w / 'main.flat').read_bytes()
    nso = (w / 'main').read_bytes()
    size = struct.unpack_from('<I', nso, 24)[0]
    c = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for pos in range(0, size, 4):
        word = struct.unpack_from('<I', native, pos)[0]
        if word & 2139095040 != 1384120320:
            continue
        value = word >> 5 & 65535
        if value not in (18005, 21830, 18004, 21574):
            continue
        print('MAGIC', hex(pos), hex(value))
        for i in c.disasm(native[max(0, pos - 24):pos + 140], max(0, pos - 24)):
            print(hex(i.address), i.mnemonic, i.op_str)
