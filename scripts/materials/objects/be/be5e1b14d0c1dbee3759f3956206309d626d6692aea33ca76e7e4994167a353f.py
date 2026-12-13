"""Read only the decoded EBOOT; find and disassemble texture format readers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_fdbd0264e7 as _ptp_config
from pathlib import Path
import json
import struct
import sys
W = Path(__file__).resolve().parent
receipt = json.loads(Path(_ptp_config.value('input_a0d294ca99')).read_text('utf8'))
deps = next((Path(i['payload']) / 'deps' for i in receipt['entries'] if i['original'].endswith('work\\makai_adoration_ns_20261207')))
sys.path.insert(0, str(deps))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
raw = (W / 'eboot.elf').read_bytes()
offset, va = (224, 2164260864)
delta = va - offset
table = 16293720
lines = []
for pos in range(table - 24, table + 480, 12):
    lines.append(f'{pos:08x} / {pos + delta:08x}: ' + ' '.join((f'{v:08x}' for v in struct.unpack_from('<3I', raw, pos))))
targets = set()
for pos in range(table - 64, table + 480, 4):
    for address in (pos + delta, pos - offset):
        start = 0
        while True:
            found = raw.find(struct.pack('<I', address), start, offset + 17015584)
            if found < 0:
                break
            if found < 15728640:
                targets.add(found)
            start = found + 1
words = struct.unpack_from('<' + str((14680064 - offset) // 4) + 'I', raw, offset)
for i, word in enumerate(words):
    if word & 267386880 != 50331648:
        continue
    reg = word >> 12 & 15
    low = word >> 4 & 61440 | word & 4095
    for j in range(i + 1, min(i + 8, len(words))):
        highword = words[j]
        if highword & 267448320 != 54525952 | reg << 12:
            continue
        high = highword >> 4 & 61440 | highword & 4095
        value = high << 16 | low
        for k in range(j + 1, min(j + 8, len(words))):
            ins = words[k]
            address = offset + k * 4 + delta
            if value + address + 8 & 4294967295 in range(table + delta - 96, table + delta + 480):
                targets.add(offset + i * 4)
        if table + delta - 96 <= value <= table + delta + 480 or table - offset - 96 <= value <= table - offset + 480:
            targets.add(offset + i * 4)
lines.append('literal address xrefs ' + repr([hex(i) for i in sorted(targets)]))
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
for found in sorted(targets):
    lines.append(f'\nNEAR LITERAL {found:08x}')
    begin = max(offset, found - 96) // 4 * 4
    for ins in md.disasm(raw[begin:found + 320], begin + delta):
        lines.append(f'{ins.address - delta:08x} {ins.address:08x}: {ins.mnemonic:8} {ins.op_str}')
(W / 'native-texture-trace.txt').write_text('\n'.join(lines), 'utf8')
print('\n'.join(lines[:48]))
print('xrefs', len(targets), 'trace saved')
