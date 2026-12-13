"""Static native consumer evidence from recovered image, without launching it."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import struct
import json
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
WORK = Path(__file__).resolve().parent
REPORT = WORK.parent / '解析报告/GrimmDC_PC_汉化_20261206'
raw = (WORK / 'static-image-progress.bin').read_bytes()
BASE = 4194304
md = Cs(CS_ARCH_X86, CS_MODE_32)

def u32(address):
    return struct.unpack_from('<I', raw, address - BASE)[0]

def cstr(address):
    offset = address - BASE
    return raw[offset:raw.index(0, offset)].decode('ascii', errors='replace')

def disasm(address, size):
    print('\nFUNCTION', hex(address), size)
    for ins in md.disasm(raw[address - BASE:address - BASE + size], address):
        print(f'{ins.address:08x} {ins.bytes.hex():20} {ins.mnemonic:8} {ins.op_str}')
if len(sys.argv) > 1:
    for item in sys.argv[1:]:
        if item.startswith('refs:'):
            address = int(item[5:], 16)
            needle = struct.pack('<I', address)
            offset = 0
            while (offset := raw.find(needle, offset)) >= 0:
                print('REF', hex(BASE + offset), raw[offset - 6:offset + 10].hex())
                offset += 1
        elif item.startswith('calls:'):
            target = int(item[6:], 16)
            for offset in range(4096, 1441792 - 5):
                if raw[offset] == 232 and BASE + offset + 5 + struct.unpack_from('<i', raw, offset + 1)[0] == target:
                    disasm(BASE + offset - 36, 56)
        elif item == 'progress':
            sys.path.insert(0, str(WORK))
            from intake_grimmdc import progress
            progress(_ptp_config.value('text_data_7f63a3ad57'))
        else:
            address, size = (int(x, 16) for x in item.split(':'))
            disasm(address, size)
    sys.exit(0)
opt = BASE + u32(BASE + 60) + 24
imports_rva = 1544156
while True:
    previous = BASE + imports_rva - 20
    name = u32(previous + 12)
    if not 1507328 <= name < 1572864:
        break
    imports_rva -= 20
print('IMPORT_DIRECTORY', hex(imports_rva))
cursor = BASE + imports_rva
imports = []
while u32(cursor + 12):
    original, stamp, forward, name_rva, thunk = struct.unpack_from('<5I', raw, cursor - BASE)
    module = cstr(BASE + name_rva)
    print('MODULE', module, hex(original), hex(thunk))
    if original:
        index = 0
        while (key := u32(BASE + original + 4 * index)):
            symbol = f'#{key & 65535}' if key & 2147483648 else cstr(BASE + key + 2)
            imports.append({'module': module, 'symbol': symbol, 'iat': hex(BASE + thunk + 4 * index), 'resolved': hex(u32(BASE + thunk + 4 * index))})
            index += 1
    cursor += 20
(REPORT / 'native-recovered-imports.json').write_text(json.dumps(imports, indent=2), encoding='utf8')
for row in imports:
    if any((word in row['symbol'].lower() for word in ['font', 'glyph', 'text', 'dib', 'path', 'resource'])):
        print(row)
for text in ['CreateFontIndirectW', 'GetGlyphOutlineA', 'GetGlyphOutlineW', 'GetTextMetricsW', 'GetCharABCWidthsW', 'TextOutW']:
    offset = raw.find(text.encode())
    if offset >= 0:
        print('IMPORT NAME', text, hex(BASE + offset), raw[offset - 16:offset + len(text) + 8].hex())
for address in range(5640832, 5641028, 4):
    value = u32(address)
    print('GDI_IAT', hex(address), hex(value))
for name in ['gdi32.dll', 'GDI32.dll', 'GDI32.DLL']:
    offset = 0
    while (offset := raw.find(name.encode() + b'\x00', offset)) >= 0:
        print('DLL_NAME', name, hex(BASE + offset))
        needle = struct.pack('<I', offset)
        start = 0
        while (start := raw.find(needle, start)) >= 0:
            print('DLL_RVA_REF', hex(BASE + start), raw[start - 12:start + 12].hex())
            start += 1
        offset += 1
for address, size in [(4372480, 1024), (4373504, 768)]:
    disasm(address, size)
