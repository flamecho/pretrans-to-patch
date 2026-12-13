"""Find static A64 address materializations; print focused original-code windows."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import re
import struct
import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
HERE = Path(__file__).resolve().parent
IMAGE = (HERE / 'main.flat').read_bytes()
NSO = (HERE / 'main').read_bytes()
TEXT_START, TEXT_SIZE = struct.unpack_from('<II', NSO, 20)
MD = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def references():
    result = []
    for pc in range(TEXT_START, TEXT_START + TEXT_SIZE - 4, 4):
        word, = struct.unpack_from('<I', IMAGE, pc)
        if word & 2667577344 == 2415919104:
            value = word >> 29 & 3 | (word >> 5 & 524287) << 2
            if value & 1 << 20:
                value -= 1 << 21
            page = (pc & ~4095) + value * 4096
            register = word & 31
            for at in range(pc + 4, min(pc + 36, TEXT_START + TEXT_SIZE), 4):
                add, = struct.unpack_from('<I', IMAGE, at)
                if add & 4278190080 == 2432696320 and add >> 5 & 31 == register:
                    immediate = add >> 10 & 4095
                    if add & 1 << 22:
                        immediate <<= 12
                    result.append({'pc': pc, 'add': at, 'target': page + immediate, 'register': register})
        elif word & 2667577344 == 268435456:
            value = word >> 29 & 3 | (word >> 5 & 524287) << 2
            if value & 1 << 20:
                value -= 1 << 21
            result.append({'pc': pc, 'add': pc, 'target': pc + value, 'register': word & 31})
    return result

def disassemble(start, size):
    return '\n'.join((f'{i.address:08x} {i.mnemonic:8} {i.op_str}' for i in MD.disasm(IMAGE[start:start + size], start)))
if __name__ == '__main__':
    rows = references()
    (HERE / 'reports/native_address_references.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
    needles = [b'window/font/utf_msgfont.ffu', b'window/font/msgfont.ffu', b'window/font/sysfont.ffu', 'テキストの行数が多すぎです'.encode(), 'テキストの文字数が多すぎです'.encode(), b'script/%', b'script/10']
    text = []
    for needle in needles:
        positions = [m.start() for m in re.finditer(re.escape(needle), IMAGE)]
        for position in positions:
            refs = [row for row in rows if row['target'] == position]
            text.append(f'STRING {needle!r} {position:#x} REFS {refs}')
            for row in refs:
                start = max(0, row['pc'] - 80)
                text.append(disassemble(start, 260))
    report = '\n\n'.join(text)
    (HERE / 'reports/native_font_and_layout_xrefs.txt').write_text(report, encoding='utf-8')
    print(report)
