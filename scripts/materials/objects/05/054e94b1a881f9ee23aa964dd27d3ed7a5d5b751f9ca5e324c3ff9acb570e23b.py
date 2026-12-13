raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from build_bws_patch import CPK
im = (WORK / 'main.flat').read_bytes()
from capstone import *
d = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for ins in d.disasm(im[418560:418840], 418560):
    print(hex(ins.address), ins.mnemonic, ins.op_str)
a = CPK(str(BASE / 'SYSTEM.CPK'))
print('SYSTEM_FILES', [e['name'] for e in a.entries])
a.f.close()
print('UI_01', [(r['file'], r['bytes']) for r in load(WORK / 'surface_discovery/resource_inventory.json') if r['archive'] == 'GAME_01.CPK'])
