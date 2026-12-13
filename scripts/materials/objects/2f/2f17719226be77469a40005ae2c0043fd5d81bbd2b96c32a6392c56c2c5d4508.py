"""Read-only scan of the recovered image for native font/data consumers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import re
import struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
WORK = Path(__file__).resolve().parent
raw = (WORK / 'static-image-progress.bin').read_bytes()
base = 4194304
md = Cs(CS_ARCH_X86, CS_MODE_32)

def hits(needle):
    pos = 0
    result = []
    while (pos := raw.find(needle, pos)) >= 0:
        result.append(base + pos)
        pos += 1
    return result
for text in ['CreateFontIndirectW', 'CreateFontW', 'GetGlyphOutlineW', 'GetTextMetricsW', 'SystemFont', 'FontSize', 'ＭＳ Ｐゴシック', 'ＭＳ 明朝', 'メイリオ', 'ＭＳ ゴシック', 'fontface', 'fontname', 'exec.dat', 'EXEC']:
    for encoding in ['utf-16-le', 'cp932']:
        locations = hits(text.encode(encoding))
        if not locations:
            continue
        print(text, encoding, [hex(x) for x in locations[:40]], 'total', len(locations))
        for location in locations[:4]:
            refs = hits(struct.pack('<I', location))
            print(' references', [hex(x) for x in refs[:30]])
            for ref in refs[:4]:
                start = ref - base - 16
                print('  bytes', raw[start:start + 50].hex())
                for ins in md.disasm(raw[start:start + 50], ref - 16):
                    print(' ', hex(ins.address), ins.mnemonic, ins.op_str)
print('First code bytes', raw[4096:4160].hex())
