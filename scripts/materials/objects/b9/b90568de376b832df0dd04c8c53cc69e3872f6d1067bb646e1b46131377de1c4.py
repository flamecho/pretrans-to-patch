raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
import capstone
memory = (WORK / 'main.bin').read_bytes()
engine = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
engine.detail = True
dump = json.loads((WORK / 'native_dump/script.json').read_text(encoding='utf-8'))
methods = {r['Address']: r['Name'] for r in dump['ScriptMethod']}
sections = []
for start, size, label in ((1223216, 1392, 'GameManager.callKeyboard(int maxlen, string defname, string nowname)'), (1594656, 1664, 'LogScrollCtrl setup/update actual per-line items'), (1593152, 1312, 'LogMain.Start enumerator')):
    lines = [f'\n{label}']
    for inst in engine.disasm(memory[start:start + size], start):
        extra = methods.get(inst.operands[0].imm, '') if inst.mnemonic == 'bl' else ''
        lines.append(f'{inst.address:08x} {inst.mnemonic:9} {inst.op_str:36} {extra}')
    sections.append('\n'.join(lines))
(DURABLE / '姓名输入与回看取证.txt').write_text('\n'.join(sections), encoding='utf-8')
print('\n'.join(sections))
