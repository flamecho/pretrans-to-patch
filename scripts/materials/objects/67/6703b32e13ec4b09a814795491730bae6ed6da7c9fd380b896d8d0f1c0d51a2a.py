"""Read-only ARM64 analysis of this exact source image; no game process."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import re
import sys
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
WORK = Path(__file__).resolve().parent
DATA = (WORK / 'main.flat').read_bytes()
RELOCATED = bytearray(DATA)
mod0 = struct.unpack_from('<I', DATA, 4)[0]
dynamic = mod0 + struct.unpack_from('<i', DATA, mod0 + 4)[0]
tags = {}
for off in range(dynamic, dynamic + 4096, 16):
    tag, value = struct.unpack_from('<QQ', DATA, off)
    if not tag:
        break
    tags[tag] = value
for off in range(tags[7], tags[7] + tags[8], 24):
    target, info, addend = struct.unpack_from('<QQq', DATA, off)
    if info & 4294967295 == 1027:
        struct.pack_into('<Q', RELOCATED, target, addend)
METHODS = {}
current_class = ''
last_rva = None
for line in (WORK / 'il2cpp_analysis/dump.cs').read_text(encoding='utf-8').splitlines():
    if re.search('^(public|private|internal).*\\bclass\\b', line):
        current_class = line.split('//')[0].strip()
    match = re.search('// RVA: 0x([0-9A-F]+) Offset:', line)
    if match:
        last_rva = int(match[1], 16)
    elif last_rva is not None and '(' in line and ('{' in line):
        METHODS[last_rva] = current_class + ' :: ' + line.strip()
        last_rva = None

def disasm(start, end):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    rows = []
    for ins in md.disasm(DATA[start:end], start):
        label = METHODS.get(ins.address)
        if label:
            rows.append('\n' + label)
        note = ''
        if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
            target = int(ins.op_str[1:], 16)
            note = METHODS.get(target, '')
        rows.append(f'{ins.address:08x}: {ins.mnemonic:8} {ins.op_str:35} {note}')
    return '\n'.join(rows)
if __name__ == '__main__':
    start = int(sys.argv[1], 16)
    end = int(sys.argv[2], 16)
    text = disasm(start, end)
    if len(sys.argv) > 3:
        (WORK / sys.argv[3]).write_text(text, encoding='utf-8')
    else:
        print(text)
