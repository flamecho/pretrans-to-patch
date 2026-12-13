"""Bounded static Thumb decode, no executable launch or modification."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from pathlib import Path
import json
import re
import struct
import sys
W = Path(__file__).resolve().parent
receipt = json.loads(Path(_ptp_config.value('input_47421700e1')).read_text('utf8'))
deps = next((Path(i['payload']) / 'deps' for i in receipt['entries'] if i['original'].endswith('work\\makai_adoration_ns_20261207')))
sys.path.insert(0, str(deps))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
raw = (W / 'eboot.elf').read_bytes()
delta = 2164260864 - 224
start, end = (224, 14483456)
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.skipdata = True
last = {}
refs = []
target_offsets = list(range(16293708, 16294400, 4))
targets = {i + delta for i in target_offsets} | {i - 224 for i in target_offsets}
for address, size, mnem, op in md.disasm_lite(raw[start:end], start + delta):
    if mnem in ('movw', 'movt'):
        match = re.fullmatch('(r\\d+|ip|sb|sl|fp), #(?:0x([0-9a-f]+)|(\\d+))', op)
        if not match:
            continue
        reg = match[1]
        value = int(match[2], 16) if match[2] else int(match[3])
        if mnem == 'movw':
            last[reg] = (address, value)
        elif reg in last and address - last[reg][0] <= 32:
            origin, low = last[reg]
            value = value << 16 | low
            if value in targets:
                refs.append(dict(origin=origin - delta, end=address - delta, value=hex(value), kind='absolute or unrelocated'))
            last[reg] = (origin, value)
    elif mnem.startswith('add') and 'pc' in op:
        reg = op.split(',')[0]
        if reg in last and address - last[reg][0] <= 48:
            origin, value = last[reg]
            target = value + (address + 4 & ~3) & 4294967295
            if target in targets:
                refs.append(dict(origin=origin - delta, end=address - delta, value=hex(target), kind='PCrelative'))
lines = [json.dumps(refs, indent=2)]
for ref in refs:
    origin = ref['origin']
    lines.append(f"\n--- REFERENCE {origin:08x} {ref['value']} ---")
    for address, size, mnem, op in md.disasm_lite(raw[origin - 24:origin + 300], origin - 24 + delta):
        lines.append(f'{address - delta:08x} {address:08x}: {mnem:9s} {op}')
(W / 'native-texture-thumb-trace.txt').write_text('\n'.join(lines), 'utf8')
(W / 'native-texture-thumb-refs.json').write_text(json.dumps(refs, indent=2), 'utf8')
print('Refs', len(refs))
print(json.dumps(refs[:20], indent=2))
