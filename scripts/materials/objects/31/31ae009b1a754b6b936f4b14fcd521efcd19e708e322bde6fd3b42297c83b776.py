raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
import capstone
import struct
import re
memory = (WORK / 'main.bin').read_bytes()
engine = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
engine.detail = True
dump = json.loads((WORK / 'native_dump/script.json').read_text(encoding='utf-8'))
methods = {r['Address']: r['Name'] for r in dump['ScriptMethod']}
literals = {r['Address']: r['Value'] for r in dump['ScriptString']}
sections = []
for start, size, label in ((1050768, 1472, 'getText CSR softbreaks/name macros'), (1168464, 1088, 'talkRun font/geometry'), (1624336, 7504, 'makeItemTable structured labels'), (1631840, 320, 'OHLib.Split language columns'), (1182512, 1712, 'AlbumMain.onListChanged')):
    lines = [f'\n{label}']
    for inst in engine.disasm(memory[start:start + size], start):
        extra = ''
        if inst.mnemonic == 'bl':
            extra = methods.get(inst.operands[0].imm, '')
        lines.append(f'{inst.address:08x} {inst.mnemonic:9} {inst.op_str:36} {extra}')
    sections.append('\n'.join(lines))
out = DURABLE / '原生显示取证.txt'
out.write_text('\n'.join(sections), encoding='utf-8')
print(out)
print('Native control strings', [(hex(a), v) for a, v in literals.items() if v in (';', ',', '\x01', '\n', '＠', '@', 'アリア')])
